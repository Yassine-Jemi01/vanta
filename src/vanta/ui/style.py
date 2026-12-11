from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from PyQt5.QtGui import QColor, QPalette

try:
    from PyQt5 import QtDBus
except ImportError:
    QtDBus = None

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

QToolButton#clipboardButton {
    color: #a5aab5;
    background: #171a21;
    border: 1px solid #303541;
    border-radius: 7px;
    padding: 8px 11px;
    font-size: 11px;
}

QToolButton#clipboardButton:hover,
QToolButton#clipboardButton:checked {
    color: #ffffff;
    background: #28334a;
    border-color: #58698a;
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


# Older releases created this exact starter file in the user's config directory.
# Continue treating it as a template so it cannot override the selected theme.
_PREVIOUS_DEFAULT_QSS = DEFAULT_QSS.replace(
    """
QToolButton#clipboardButton {
    color: #a5aab5;
    background: #171a21;
    border: 1px solid #303541;
    border-radius: 7px;
    padding: 8px 11px;
    font-size: 11px;
}

QToolButton#clipboardButton:hover,
QToolButton#clipboardButton:checked {
    color: #ffffff;
    background: #28334a;
    border-color: #58698a;
}

""",
    "\n",
)


def _portal_color_scheme() -> int | None:
    """Read the standardized desktop appearance preference, when available."""
    if QtDBus is None:
        return None

    connection = QtDBus.QDBusConnection.sessionBus()
    if not connection.isConnected():
        return None

    interface = QtDBus.QDBusInterface(
        "org.freedesktop.portal.Desktop",
        "/org/freedesktop/portal/desktop",
        "org.freedesktop.portal.Settings",
        connection,
    )
    if not interface.isValid():
        return None

    reply = interface.call(
        "Read",
        "org.freedesktop.appearance",
        "color-scheme",
    )
    if reply.type() == QtDBus.QDBusMessage.ErrorMessage:
        return None

    arguments = reply.arguments()
    if not arguments:
        return None

    value = arguments[0]
    if isinstance(value, QtDBus.QDBusVariant):
        value = value.variant()
    try:
        scheme = int(value)
    except (TypeError, ValueError):
        return None
    return scheme if scheme in {0, 1, 2} else 0


def _palette_for_scheme(scheme: str, accent: QColor) -> QPalette:
    palette = QPalette()
    if scheme == "black":
        colors = {
            QPalette.Window: "#050608",
            QPalette.WindowText: "#f4f6fa",
            QPalette.Base: "#000000",
            QPalette.AlternateBase: "#090b10",
            QPalette.Text: "#f4f6fa",
            QPalette.Button: "#101217",
            QPalette.ButtonText: "#f4f6fa",
            QPalette.ToolTipBase: "#101217",
            QPalette.ToolTipText: "#f4f6fa",
            QPalette.PlaceholderText: "#858c99",
        }
        disabled = "#626b79"
    elif scheme == "dark":
        colors = {
            QPalette.Window: "#101116",
            QPalette.WindowText: "#edf0f5",
            QPalette.Base: "#0c0e13",
            QPalette.AlternateBase: "#171a21",
            QPalette.Text: "#edf0f5",
            QPalette.Button: "#171a21",
            QPalette.ButtonText: "#edf0f5",
            QPalette.ToolTipBase: "#171a21",
            QPalette.ToolTipText: "#edf0f5",
            QPalette.PlaceholderText: "#858c99",
        }
        disabled = "#777f8e"
    else:
        colors = {
            QPalette.Window: "#f3f4f7",
            QPalette.WindowText: "#20232b",
            QPalette.Base: "#ffffff",
            QPalette.AlternateBase: "#e9ebf0",
            QPalette.Text: "#20232b",
            QPalette.Button: "#e9ebf0",
            QPalette.ButtonText: "#20232b",
            QPalette.ToolTipBase: "#ffffff",
            QPalette.ToolTipText: "#20232b",
            QPalette.PlaceholderText: "#737986",
        }
        disabled = "#8b909b"

    for role, value in colors.items():
        palette.setColor(role, QColor(value))
    palette.setColor(QPalette.Highlight, accent)
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.Link, accent)
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(disabled))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(disabled))
    return palette


def apply_theme(application, mode: str, system_palette: QPalette | None = None) -> QPalette:
    """Apply a user-selected theme, using the XDG portal for system preference."""
    source = QPalette(system_palette if system_palette is not None else application.palette())
    if mode == "system":
        portal_scheme = _portal_color_scheme()
        if portal_scheme == 1:
            palette = _palette_for_scheme("dark", source.color(QPalette.Highlight))
        elif portal_scheme == 2:
            palette = _palette_for_scheme("light", source.color(QPalette.Highlight))
        else:
            palette = source
    elif mode in {"dark", "black", "light"}:
        palette = _palette_for_scheme(mode, source.color(QPalette.Highlight))
    else:
        palette = source

    application.setPalette(palette)
    return palette


def stylesheet_from_palette(palette: QPalette) -> str:
    """Build the native Qt stylesheet from the active application palette."""
    window = palette.color(QPalette.Window)
    surface = palette.color(QPalette.AlternateBase)
    base = palette.color(QPalette.Base)
    text = palette.color(QPalette.WindowText)
    muted = palette.color(QPalette.Disabled, QPalette.WindowText)
    placeholder = palette.color(QPalette.PlaceholderText)
    accent = palette.color(QPalette.Highlight)
    dark = window.lightness() < 128

    border = window.lighter(135) if dark else window.darker(112)
    hover = surface.lighter(120) if dark else surface.darker(104)

    selection = QColor(accent)
    selection.setAlpha(62)
    selection_css = (
        f"rgba({selection.red()}, {selection.green()}, "
        f"{selection.blue()}, {selection.alphaF():.2f})"
    )

    return f"""
QMainWindow {{
    background: transparent;
}}

QFrame#surface {{
    background: {surface.name()};
    border: 1px solid {border.name()};
    border-radius: 10px;
}}

QLineEdit#searchInput {{
    background: {base.name()};
    color: {text.name()};
    border: none;
    border-bottom: 1px solid {border.name()};
    padding: 17px 16px;
    selection-background-color: {accent.name()};
    font-size: 15px;
}}

QLineEdit#searchInput:focus {{
    border-bottom: 1px solid {accent.name()};
}}

QToolButton#menuButton {{
    color: {muted.name()};
    background: transparent;
    border: none;
    font-size: 20px;
}}

QToolButton#menuButton:hover {{
    color: {text.name()};
    background: {hover.name()};
    border-radius: 6px;
}}

QToolButton#clipboardButton {{
    color: {muted.name()};
    background: {surface.name()};
    border: 1px solid {border.name()};
    border-radius: 7px;
    padding: 8px 11px;
    font-size: 11px;
}}

QToolButton#clipboardButton:hover,
QToolButton#clipboardButton:checked {{
    color: {text.name()};
    background: {hover.name()};
    border-color: {accent.name()};
}}

QListView#results {{
    background: transparent;
    border: none;
    outline: none;
    padding: 3px 8px;
}}

QListView#results::item {{
    border: none;
    padding: 0;
}}

QListView#results::item:selected {{
    background: {selection_css};
    border-radius: 7px;
    border-left: 2px solid {accent.name()};
}}

QScrollBar:vertical {{
    background: transparent;
    width: 5px;
    margin: 4px 2px;
}}

QScrollBar::handle:vertical {{
    background: {border.name()};
    min-height: 22px;
    border-radius: 2px;
}}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {{
    height: 0;
}}

QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {{
    background: transparent;
}}

QMenu {{
    background: {surface.name()};
    color: {text.name()};
    border: 1px solid {border.name()};
    padding: 5px;
}}

QMenu::item {{
    padding: 7px 25px;
    border-radius: 5px;
}}

QMenu::item:selected {{
    background: {hover.name()};
}}

QFrame#footerSeparator {{
    background: {border.name()};
    border: none;
}}

QLabel#footer {{
    color: {placeholder.name() or muted.name()};
    background: transparent;
    font-size: 10px;
}}
""".strip()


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
    palette: QPalette | None = None,
) -> str:
    base = stylesheet_from_palette(palette) if palette is not None else DEFAULT_QSS
    path = stylesheet_path(environ)
    if not path.exists():
        return base
    try:
        custom = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return base
    if palette is None:
        return custom
    # The starter stylesheet mirrors the old built-in dark theme. Ignore it
    # until the user actually edits it so "Follow system" remains effective.
    if custom.strip() in {DEFAULT_QSS.strip(), _PREVIOUS_DEFAULT_QSS.strip()}:
        return base
    return f"{base}\n\n/* User custom overrides */\n{custom}"
