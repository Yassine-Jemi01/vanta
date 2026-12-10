from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from PyQt5.QtGui import QIcon

_ICON_EXTENSIONS = (".svg", ".svgz", ".png", ".xpm", ".jpg", ".jpeg")
_ICON_SUBDIRS = frozenset({"apps", "applications", "status", "devices", "places", "categories"})


def _icon_roots() -> tuple[Path, ...]:
    home = Path.home()
    roots = [
        home / ".local" / "share" / "icons",
        home / ".icons",
        Path("/usr/local/share/icons"),
        Path("/usr/share/icons"),
        Path("/usr/local/share/pixmaps"),
        Path("/usr/share/pixmaps"),
    ]
    xdg_data_home = os.environ.get("XDG_DATA_HOME")
    if xdg_data_home:
        roots.insert(0, Path(xdg_data_home).expanduser() / "icons")
    xdg_data_dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
    for directory in xdg_data_dirs.split(":"):
        if directory:
            roots.append(Path(directory).expanduser() / "icons")
            roots.append(Path(directory).expanduser() / "pixmaps")
    return tuple(dict.fromkeys(path for path in roots if path.is_dir()))


@lru_cache(maxsize=512)
def _resolve_icon_path(icon_name: str) -> str:
    candidate = Path(icon_name).expanduser()
    if candidate.is_absolute() and candidate.is_file():
        return str(candidate)

    name = candidate.name
    stem = Path(name).stem if Path(name).suffix else name
    requested_extension = Path(name).suffix.lower()
    if requested_extension in _ICON_EXTENSIONS:
        extensions = (requested_extension,)
    else:
        extensions = _ICON_EXTENSIONS

    for root in _icon_roots():
        for extension in extensions:
            direct = root / f"{stem}{extension}"
            if direct.is_file():
                return str(direct)

        try:
            # XDG themes use theme/size/category/icon.ext, including scalable/apps.
            for theme in root.iterdir():
                if not theme.is_dir():
                    continue
                for size_dir in theme.iterdir():
                    if not size_dir.is_dir():
                        continue
                    for category in size_dir.iterdir():
                        if not category.is_dir() or category.name not in _ICON_SUBDIRS:
                            continue
                        for extension in extensions:
                            match = category / f"{stem}{extension}"
                            if match.is_file():
                                return str(match)
        except OSError:
            continue

    return ""


@lru_cache(maxsize=512)
def _theme_icon(icon_name: str) -> QIcon:
    return QIcon.fromTheme(icon_name)


def application_icon(icon_name: str, fallback: QIcon | None = None) -> QIcon:
    """Resolve a desktop-entry icon through Qt themes and common XDG icon paths."""
    name = (icon_name or "").strip()
    if name:
        themed = _theme_icon(name)
        if not themed.isNull():
            return themed

        path = _resolve_icon_path(name)
        if path:
            icon = QIcon(path)
            if not icon.isNull():
                return icon

    return fallback if fallback is not None else QIcon()
