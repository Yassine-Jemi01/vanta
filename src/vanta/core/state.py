from __future__ import annotations

import logging
from collections.abc import Iterable

from .models import DesktopApplication
from .search import SearchEngine, SearchResult
from .settings import THEME_MODES, SettingsStore

LOGGER = logging.getLogger(__name__)


class LauncherState:
    """In-memory launcher state backed by a small local settings file."""

    MAX_RECENT = 12

    def __init__(self, store: SettingsStore):
        self.store = store
        persisted = store.load()
        self.favorites = persisted["favorites"]
        self.recent = persisted["recent"]
        self.theme = persisted["theme"]
        self.clipboard_history_enabled = persisted["clipboard_history_enabled"]
        self.applications: tuple[DesktopApplication, ...] = ()
        self.by_id: dict[str, DesktopApplication] = {}
        self.search_engine = SearchEngine()

    def set_applications(
        self,
        applications: Iterable[DesktopApplication],
    ) -> None:
        self.applications = tuple(applications)
        self.by_id = {app.desktop_id: app for app in self.applications}
        self.search_engine.set_applications(self.applications)

    def search(self, query: str, limit: int = 12) -> list[SearchResult]:
        """Search apps while gently preferring favorites and recent launches."""
        boosts: dict[str, float] = {}
        for rank, desktop_id in enumerate(self.recent):
            boosts[desktop_id] = max(boosts.get(desktop_id, 0.0), 30.0 - rank * 1.5)
        for desktop_id in self.favorites:
            boosts[desktop_id] = max(boosts.get(desktop_id, 0.0), 18.0)
        return self.search_engine.search(query, limit, boosts=boosts)

    def set_theme(self, theme: str) -> bool:
        if not isinstance(theme, str) or theme not in THEME_MODES or theme == self.theme:
            return False
        self.theme = theme
        self._save()
        return True

    def set_clipboard_history_enabled(self, enabled: bool) -> bool:
        value = enabled is True
        if value == self.clipboard_history_enabled:
            return False
        self.clipboard_history_enabled = value
        self._save()
        return True

    def toggle_favorite(self, desktop_id: str) -> bool:
        if desktop_id not in self.by_id:
            return False
        if desktop_id in self.favorites:
            self.favorites.remove(desktop_id)
            is_favorite = False
        else:
            self.favorites.insert(0, desktop_id)
            is_favorite = True
        self._save()
        return is_favorite

    def record_launch(self, desktop_id: str) -> None:
        if desktop_id not in self.by_id:
            return
        if desktop_id in self.recent:
            self.recent.remove(desktop_id)
        self.recent.insert(0, desktop_id)
        self.recent = self.recent[: self.MAX_RECENT]
        self._save()

    def favorite_applications(self) -> list[DesktopApplication]:
        return [self.by_id[item] for item in self.favorites if item in self.by_id]

    def suggested_applications(self, limit: int = 8) -> list[DesktopApplication]:
        result = [
            self.by_id[item]
            for item in self.recent
            if item in self.by_id and item not in self.favorites
        ]
        if not result:
            result = [app for app in self.applications if app.desktop_id not in self.favorites]
        return result[:limit]

    def _save(self) -> None:
        try:
            self.store.save(
                self.favorites,
                self.recent,
                self.theme,
                self.clipboard_history_enabled,
            )
        except OSError as exc:
            LOGGER.warning(
                "Cannot save Vanta settings at %s: %s",
                self.store.path,
                exc,
            )
