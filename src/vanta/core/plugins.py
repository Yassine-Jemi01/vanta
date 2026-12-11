from __future__ import annotations

import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass
from importlib.metadata import entry_points
from typing import Any, Protocol

LOGGER = logging.getLogger(__name__)
ENTRY_POINT_GROUP = "vanta.search_providers"
_PREFIX_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")


@dataclass(frozen=True, slots=True)
class PluginResult:
    """One result returned by an installed Vanta search provider."""

    title: str
    subtitle: str = ""
    value: Any = None


class SearchProvider(Protocol):
    name: str
    prefix: str

    def search(self, query: str) -> Iterable[PluginResult]: ...

    def activate(self, result: PluginResult) -> None: ...


@dataclass(frozen=True, slots=True)
class PluginMatch:
    provider: SearchProvider
    result: PluginResult


class PluginManager:
    """Loads trusted third-party providers from Python package entry points."""

    def __init__(self) -> None:
        self._loaded = False
        self._providers: dict[str, SearchProvider] = {}

    def _load(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        discovered = entry_points()
        selected = (
            discovered.select(group=ENTRY_POINT_GROUP)
            if hasattr(discovered, "select")
            else discovered.get(ENTRY_POINT_GROUP, ())
        )
        for entry_point in selected:
            try:
                factory = entry_point.load()
                provider = factory() if callable(factory) else factory
                prefix = getattr(provider, "prefix", "")
                if (
                    not isinstance(prefix, str)
                    or not _PREFIX_RE.fullmatch(prefix)
                    or not callable(getattr(provider, "search", None))
                    or not callable(getattr(provider, "activate", None))
                    or not isinstance(getattr(provider, "name", None), str)
                ):
                    LOGGER.warning("Ignoring invalid Vanta provider %s", entry_point.name)
                    continue
                self._providers.setdefault(prefix, provider)
            except Exception:
                LOGGER.exception("Could not load Vanta provider %s", entry_point.name)

    def prefixes(self) -> tuple[str, ...]:
        self._load()
        return tuple(sorted(self._providers))

    def search(self, prefix: str, query: str, limit: int = 20) -> list[PluginMatch]:
        self._load()
        provider = self._providers.get(prefix)
        if provider is None:
            return []
        try:
            results = provider.search(query)
            matches = [
                PluginMatch(provider, result)
                for result in results
                if isinstance(result, PluginResult) and result.title.strip()
            ]
        except Exception:
            LOGGER.exception("Vanta provider %s failed during search", prefix)
            return []
        return matches[: max(0, limit)]

    @staticmethod
    def activate(match: PluginMatch) -> None:
        match.provider.activate(match.result)
