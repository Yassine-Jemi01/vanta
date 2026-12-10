from __future__ import annotations

import configparser
import logging
import os
import re
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path

from .models import DesktopAction, DesktopApplication
from .xdg import application_dirs, current_desktops

LOGGER = logging.getLogger(__name__)

_ESCAPE_RE = re.compile(r"\\([sntr\\;])")
_ESCAPE_MAP = {
    "s": " ",
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "\\": "\\",
    ";": ";",
}


def _unescape(value: str) -> str:
    """Decode Desktop Entry escapes in a single pass."""
    if "\\" not in value:
        return value
    return _ESCAPE_RE.sub(lambda match: _ESCAPE_MAP[match.group(1)], value)


def _locale_candidates(
    language: str | None = None,
    environ: Mapping[str, str] | None = None,
) -> tuple[str, ...]:
    """Return localized key suffixes in Desktop Entry lookup order."""
    env = os.environ if environ is None else environ
    if language is not None:
        values = (language,)
    else:
        language_list = env.get("LANGUAGE", "")
        if language_list:
            values = tuple(part for part in language_list.split(":") if part)
        else:
            fallback = env.get("LC_ALL") or env.get("LC_MESSAGES") or env.get("LANG") or ""
            values = (fallback,) if fallback else ()

    candidates: list[str] = []
    for value in values:
        without_modifier, _, modifier = value.partition("@")
        locale = without_modifier.split(".", 1)[0]
        if not locale or locale.casefold() in {"c", "posix"}:
            continue

        if "_" in locale:
            language_part, _, country = locale.partition("_")
            if modifier:
                candidates.append(f"{language_part}_{country}@{modifier}")
            candidates.append(f"{language_part}_{country}")
            if modifier:
                candidates.append(f"{language_part}@{modifier}")
            candidates.append(language_part)
        else:
            if modifier:
                candidates.append(f"{locale}@{modifier}")
            candidates.append(locale)

    return tuple(dict.fromkeys(candidates))


def _localized_raw(
    section: configparser.SectionProxy,
    key: str,
    locales: Sequence[str],
) -> str:
    for locale in locales:
        candidate = f"{key}[{locale}]"
        if candidate in section:
            return section.get(candidate, "")
    return section.get(key, "")


def _localized(
    section: configparser.SectionProxy,
    key: str,
    locales: Sequence[str],
) -> str:
    return _unescape(_localized_raw(section, key, locales)).strip()


def _boolean(value: str | None) -> bool:
    return (value or "").strip().casefold() == "true"


def _semicolon_list(value: str | None) -> tuple[str, ...]:
    """Split a string list on unescaped semicolons and decode each item."""
    if not value:
        return ()

    parts: list[str] = []
    current: list[str] = []
    escaped = False
    for char in value:
        if escaped:
            current.extend(("\\", char))
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ";":
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    if escaped:
        current.append("\\")
    parts.append("".join(current))

    return tuple(item for item in (_unescape(part.strip()) for part in parts) if item)


def _try_exec_available(value: str) -> bool:
    candidate = value.strip()
    if not candidate:
        return True
    path = Path(candidate).expanduser()
    if path.is_absolute():
        return path.exists() and os.access(path, os.X_OK)
    return shutil.which(candidate) is not None


def _desktop_id(root: Path, path: Path) -> str:
    relative = path.relative_to(root)
    return "-".join(relative.parts)


class ApplicationDiscovery:
    """Read visible application entries from the user's XDG data directories."""

    def __init__(
        self,
        directories: Sequence[Path] | None = None,
        environ: Mapping[str, str] | None = None,
        language: str | None = None,
    ):
        self.environ = os.environ if environ is None else environ
        self.directories = tuple(
            Path(item).expanduser()
            for item in (directories if directories is not None else application_dirs(self.environ))
        )
        self.locales = _locale_candidates(language, self.environ)
        self.desktop_set = frozenset(current_desktops(self.environ))

    def discover(self) -> list[DesktopApplication]:
        found: dict[str, DesktopApplication] = {}
        masked: set[str] = set()

        for root in self.directories:
            if not root.is_dir():
                continue

            try:
                candidates = sorted(root.rglob("*.desktop"))
            except OSError as exc:
                LOGGER.warning("Cannot scan %s: %s", root, exc)
                continue

            for path in candidates:
                try:
                    desktop_id = _desktop_id(root, path)
                except ValueError:
                    continue

                if desktop_id in masked:
                    continue

                masked.add(desktop_id)
                application = self._parse(path, desktop_id)
                if application is not None:
                    found[desktop_id] = application

        return sorted(
            found.values(),
            key=lambda item: (item.name.casefold(), item.desktop_id),
        )

    def _desktop_actions(
        self,
        parser: configparser.ConfigParser,
        entry: configparser.SectionProxy,
    ) -> tuple[DesktopAction, ...]:
        actions: list[DesktopAction] = []
        for action_id in _semicolon_list(entry.get("Actions")):
            section_name = f"Desktop Action {action_id}"
            if not parser.has_section(section_name):
                continue

            section = parser[section_name]
            name = _localized(section, "Name", self.locales)
            exec_line = section.get("Exec", "").strip()
            if not name or not exec_line:
                continue

            actions.append(
                DesktopAction(
                    action_id=action_id,
                    name=name,
                    exec_line=exec_line,
                    icon=_unescape(section.get("Icon", "")).strip(),
                    terminal=_boolean(section.get("Terminal", entry.get("Terminal"))),
                )
            )
        return tuple(actions)

    def _parse(self, path: Path, desktop_id: str) -> DesktopApplication | None:
        parser = configparser.ConfigParser(
            interpolation=None,
            strict=False,
            delimiters=("=",),
            comment_prefixes=("#",),
            inline_comment_prefixes=None,
            empty_lines_in_values=False,
        )
        parser.optionxform = str

        try:
            with path.open("r", encoding="utf-8-sig") as handle:
                parser.read_file(handle)
        except (OSError, configparser.Error, UnicodeError) as exc:
            LOGGER.warning("Skipping invalid desktop file %s: %s", path, exc)
            return None

        if not parser.has_section("Desktop Entry"):
            return None

        entry = parser["Desktop Entry"]

        if entry.get("Type", "").strip() != "Application":
            return None
        if _boolean(entry.get("Hidden")) or _boolean(entry.get("NoDisplay")):
            return None

        only_show = _semicolon_list(entry.get("OnlyShowIn"))
        not_show = _semicolon_list(entry.get("NotShowIn"))

        if only_show and not self.desktop_set.intersection(only_show):
            return None
        if self.desktop_set.intersection(not_show):
            return None

        name = _localized(entry, "Name", self.locales)
        exec_line = entry.get("Exec", "").strip()
        dbus_activatable = _boolean(entry.get("DBusActivatable"))
        if not name or (not exec_line and not dbus_activatable):
            return None

        try_exec = _unescape(entry.get("TryExec", "")).strip()
        if try_exec and not _try_exec_available(try_exec):
            return None

        return DesktopApplication(
            desktop_id=desktop_id,
            name=name,
            exec_line=exec_line,
            desktop_file=path,
            generic_name=_localized(entry, "GenericName", self.locales),
            comment=_localized(entry, "Comment", self.locales),
            keywords=_semicolon_list(_localized_raw(entry, "Keywords", self.locales)),
            categories=_semicolon_list(entry.get("Categories")),
            icon=_unescape(entry.get("Icon", "")).strip(),
            terminal=_boolean(entry.get("Terminal")),
            dbus_activatable=dbus_activatable,
            working_directory=_unescape(entry.get("Path", "")).strip(),
            actions=self._desktop_actions(parser, entry),
        )
