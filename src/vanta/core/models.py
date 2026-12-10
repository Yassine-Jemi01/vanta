from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DesktopAction:
    action_id: str
    name: str
    exec_line: str
    icon: str = ""
    terminal: bool = False


@dataclass(frozen=True, slots=True)
class DesktopApplication:
    desktop_id: str
    name: str
    exec_line: str
    desktop_file: Path
    generic_name: str = ""
    comment: str = ""
    keywords: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    icon: str = ""
    terminal: bool = False
    dbus_activatable: bool = False
    working_directory: str = ""
    actions: tuple[DesktopAction, ...] = ()
