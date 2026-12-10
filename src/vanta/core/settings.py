from __future__ import annotations

import json
import logging
import os
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import TypedDict

from .xdg import config_home

LOGGER = logging.getLogger(__name__)

THEME_MODES = frozenset({"system", "dark", "light"})


class SettingsData(TypedDict):
    version: int
    favorites: list[str]
    recent: list[str]
    theme: str


class SettingsStore:
    """Atomic local persistence for launcher preferences and app history."""

    VERSION = 2

    def __init__(
        self,
        path: Path | None = None,
        environ: Mapping[str, str] | None = None,
    ):
        self.path = (
            Path(path) if path is not None else config_home(environ) / "vanta" / "settings.json"
        )

    def load(self) -> SettingsData:
        if not self.path.exists():
            return self._defaults()

        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            LOGGER.warning("Cannot read Vanta settings at %s: %s", self.path, exc)
            return self._defaults()

        # Version 1 had no appearance preference. Preserve its existing data.
        if not isinstance(raw, dict) or raw.get("version") not in {1, self.VERSION}:
            LOGGER.warning("Unsupported Vanta settings format at %s", self.path)
            return self._defaults()

        favorites = raw.get("favorites")
        recent = raw.get("recent")
        theme = raw.get("theme")
        return {
            "version": self.VERSION,
            "favorites": self._valid_ids(favorites if isinstance(favorites, list) else []),
            "recent": self._valid_ids(recent if isinstance(recent, list) else []),
            "theme": theme if isinstance(theme, str) and theme in THEME_MODES else "system",
        }

    def save(
        self,
        favorites: Iterable[str],
        recent: Iterable[str],
        theme: str = "system",
    ) -> None:
        payload: SettingsData = {
            "version": self.VERSION,
            "favorites": self._valid_ids(favorites),
            "recent": self._valid_ids(recent),
            "theme": theme if isinstance(theme, str) and theme in THEME_MODES else "system",
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None

        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=".settings-",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_path = Path(handle.name)
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())

            os.replace(temporary_path, self.path)
            temporary_path = None
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    @classmethod
    def _defaults(cls) -> SettingsData:
        return {
            "version": cls.VERSION,
            "favorites": [],
            "recent": [],
            "theme": "system",
        }

    @staticmethod
    def _valid_ids(values: Iterable[object]) -> list[str]:
        unique: dict[str, None] = {}
        for value in values:
            if isinstance(value, str):
                value = value.strip()
                if value:
                    unique.setdefault(value, None)
        return list(unique)
