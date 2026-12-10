from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from PyQt5.QtGui import QColor, QPalette

from vanta.core.xdg import config_home

DEFAULT_QSS = r"""
QMainWindow {
    background: transparent;
}

QFrame#surface {
    background: #101116;
    border: 1px solid #303541;
    border-radius: 10px;
}

QLineEdit#searchInput {
    background: #0c0e13;
    color: #edf0f5;
    border: none;
    border-bottom: 1px solid #303541;
    padding: 17px 16px;
    selection-background-color: #58698a;
    font-size: 15px;
}

QLineEdit#searchInput:focus {
    border-bottom: 1px solid #46506a;
}

QToolButton#menuButton {
    color: #a5aab5;
    background: transparent;
    border: none;
    font-size: 20px;
}

QToolButton#menuButton:hover {
    color: #ffffff;
    background: #20242d;
    border-radius: 6px;
}

QListView#results {
    background: transparent;
    border: none;
    outline: none;
    padding: 3px 8px;
}

QListView#results::item {
    border: none;
    padding: 0;
}

QListView#results::item:selected {
    background: #28334a;
    border-radius: 7px;
    border-left: 2px solid #91a6d3;
}

QScrollBar:vertical {
    background: transparent;
    width: 5px;
    margin: 4px 2px;
}

QScrollBar::handle:vertical {
    background: #414958;
    min-height: 22px;
    border-radius: 2px;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    background: transparent;
}

QMenu {
    background: #171a21;
    color: #e7eaf0;
    border: 1px solid #343a47;
    padding: 5px;
}

QMenu::item {
    padding: 7px 25px;
    border-radius: 5px;
}

QMenu::item:selected {
    background: #28334a;
}

QFrame#footerSeparator {
    background: #303541;
    border: none;
}

QLabel#footer {
    color: #9399a5;
    background: transparent;
    font-size: 10px;
}
"""


def stylesheet_path(
    environ: Mapping[str, str] | None = None,
) -> Path:
    return config_home(environ) / "vanta" / "style.qss"


def ensure_user_stylesheet(
    environ: Mapping[str, str] | None = None,
) -> Path:
    path = stylesheet_path(environ)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        try:
            with path.open("x", encoding="utf-8") as handle:
                handle.write(DEFAULT_QSS.strip() + "\n")
        except FileExistsError:
            pass
    return path


def load_stylesheet(
    environ: Mapping[str, str] | None = None,
) -> str:
    path = stylesheet_path(environ)
    if not path.exists():
        return DEFAULT_QSS
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return DEFAULT_QSS


def apply_base_palette(application) -> None:
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#101116"))
    palette.setColor(QPalette.WindowText, QColor("#edf0f5"))
    palette.setColor(QPalette.Base, QColor("#0c0e13"))
    palette.setColor(QPalette.AlternateBase, QColor("#171a21"))
    palette.setColor(QPalette.Text, QColor("#edf0f5"))
    palette.setColor(QPalette.Button, QColor("#171a21"))
    palette.setColor(QPalette.ButtonText, QColor("#edf0f5"))
    palette.setColor(QPalette.Highlight, QColor("#28334a"))
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.PlaceholderText, QColor("#777f8e"))
    palette.setColor(QPalette.ToolTipBase, QColor("#171a21"))
    palette.setColor(QPalette.ToolTipText, QColor("#edf0f5"))
    palette.setColor(QPalette.Link, QColor("#91a6d3"))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor("#6b7280"))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#6b7280"))
    application.setPalette(palette)
