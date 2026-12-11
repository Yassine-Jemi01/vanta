from __future__ import annotations

import logging
import os
import sqlite3
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .settings import SettingsStore
from .xdg import config_home, state_home

LOGGER = logging.getLogger(__name__)
_MAX_CLIPBOARD_CHARS = 12_000
_MAX_HISTORY_ITEMS = 80


@dataclass(frozen=True, slots=True)
class ClipboardEntry:
    identifier: int
    text: str
    created_at: str


class ClipboardHistoryStore:
    """Small local text-only clipboard history database."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path is not None else state_home() / "vanta" / "clipboard.sqlite3"

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=3)
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA busy_timeout = 3000")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS clipboard_entries ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "text TEXT NOT NULL, "
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        return connection

    def add(self, text: str) -> bool:
        if not isinstance(text, str) or not text.strip():
            return False
        if len(text) > _MAX_CLIPBOARD_CHARS or "\x00" in text:
            return False

        with self._connect() as connection:
            connection.execute(
                "DELETE FROM clipboard_entries WHERE text = ?",
                (text,),
            )
            connection.execute(
                "INSERT INTO clipboard_entries(text) VALUES (?)",
                (text,),
            )
            connection.execute(
                "DELETE FROM clipboard_entries WHERE id NOT IN "
                "(SELECT id FROM clipboard_entries ORDER BY id DESC LIMIT ?)",
                (_MAX_HISTORY_ITEMS,),
            )
        return True

    def recent(self, query: str = "", limit: int = 25) -> list[ClipboardEntry]:
        if limit <= 0:
            return []
        needle = query.casefold()
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, text, created_at FROM clipboard_entries "
                "ORDER BY id DESC LIMIT ?",
                (_MAX_HISTORY_ITEMS,),
            ).fetchall()
        results = [
            ClipboardEntry(int(identifier), text, created_at)
            for identifier, text, created_at in rows
            if not needle or needle in text.casefold()
        ]
        return results[: min(limit, _MAX_HISTORY_ITEMS)]

    def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM clipboard_entries")


def _desktop_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def set_clipboard_autostart(
    enabled: bool,
    *,
    environ: Mapping[str, str] | None = None,
    executable: str | None = None,
) -> Path:
    """Create or remove the optional XDG session autostart entry."""
    path = config_home(environ) / "autostart" / "vanta-clipboard.desktop"
    if enabled:
        path.parent.mkdir(parents=True, exist_ok=True)
        interpreter = executable or sys.executable
        content = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Vanta Clipboard History\n"
            "Comment=Keep a local text clipboard history for Vanta\n"
            f"Exec={_desktop_quote(interpreter)} -m vanta --clipboard-daemon\n"
            "Terminal=false\n"
            "X-GNOME-Autostart-enabled=true\n"
        )
        temporary = path.with_suffix(".desktop.tmp")
        temporary.write_text(content, encoding="utf-8")
        os.replace(temporary, path)
    else:
        path.unlink(missing_ok=True)
    return path


def run_clipboard_daemon() -> int:
    """Run the opt-in Qt clipboard monitor until the setting is disabled."""
    from PyQt5.QtCore import QLockFile, QObject, QTimer
    from PyQt5.QtWidgets import QApplication

    runtime = os.environ.get("XDG_RUNTIME_DIR")
    lock_dir = Path(runtime) if runtime and Path(runtime).is_absolute() else config_home() / "vanta"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(lock_dir / "clipboard-monitor.lock"))
    if not lock.tryLock(0):
        return 0

    application = QApplication(["vanta-clipboard"])
    application.setApplicationName("Vanta Clipboard History")
    application.setQuitOnLastWindowClosed(False)
    if not SettingsStore().load()["clipboard_history_enabled"]:
        return 0

    class Monitor(QObject):
        def __init__(self, parent=None) -> None:
            super().__init__(parent)
            self.store = ClipboardHistoryStore()
            self.clipboard = application.clipboard()
            self.clipboard.dataChanged.connect(self.capture)
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.check_enabled)
            self.timer.start(1500)

        def capture(self) -> None:
            try:
                self.store.add(self.clipboard.text())
            except (OSError, sqlite3.Error):
                LOGGER.exception("Could not save clipboard text")

        def check_enabled(self) -> None:
            if not SettingsStore().load()["clipboard_history_enabled"]:
                application.quit()

    Monitor(application)
    return application.exec_()
