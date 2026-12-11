from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path

from PyQt5.QtGui import QColor, QPalette

try:
    from PyQt5 import QtDBus
except ImportError:
    QtDBus = None

from vanta.core.xdg import config_home

_BASE_DEFAULT_QSS = r"""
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


# Older releases created these exact starter files in the user's config
# directory. Treat them as templates so they cannot override the selected theme.
_OLD_CLIPBOARD_BUTTON_QSS = """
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
"""

_PREVIOUS_DEFAULT_QSS = _BASE_DEFAULT_QSS.replace(
    "QListView#results {",
    _OLD_CLIPBOARD_BUTTON_QSS.strip() + "\n\nQListView#results {",
    1,
)

_DEFAULT_EXTRA_QSS = r"""
QMenu::separator {
    height: 1px;
    background: #303541;
    margin: 5px 8px;
}

QMenu::item:disabled {
    color: #777f8e;
}

QToolTip {
    color: #edf0f5;
    background: #171a21;
    border: 1px solid #343a47;
    padding: 5px 7px;
}
"""

DEFAULT_QSS = f"{_BASE_DEFAULT_QSS.strip()}\n\n{_DEFAULT_EXTRA_QSS.strip()}\n"

_BUNDLED_STYLESHEETS = frozenset(
    {
        DEFAULT_QSS.strip(),
        _BASE_DEFAULT_QSS.strip(),
        _PREVIOUS_DEFAULT_QSS.strip(),
    }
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


def _linear_channel(value: float) -> float:
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def _relative_luminance(color: QColor) -> float:
    return (
        0.2126 * _linear_channel(color.redF())
        + 0.7152 * _linear_channel(color.greenF())
        + 0.0722 * _linear_channel(color.blueF())
    )


def _contrast_text(background: QColor) -> QColor:
    """Pick dark or light text with enough contrast for a painted background."""
    return QColor("#101116") if _relative_luminance(background) > 0.179 else QColor("#ffffff")


def _blend(foreground: QColor, background: QColor, alpha: float) -> QColor:
    return QColor(
        round(foreground.red() * alpha + background.red() * (1.0 - alpha)),
        round(foreground.green() * alpha + background.green() * (1.0 - alpha)),
        round(foreground.blue() * alpha + background.blue() * (1.0 - alpha)),
    )


_SELECTION_ALPHA = 0.24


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
    selected = _blend(accent, palette.color(QPalette.AlternateBase), _SELECTION_ALPHA)
    palette.setColor(QPalette.Highlight, accent)
    palette.setColor(QPalette.HighlightedText, _contrast_text(selected))
    palette.setColor(QPalette.Link, accent)
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor(disabled))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(disabled))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(disabled))
    palette.setColor(QPalette.Disabled, QPalette.PlaceholderText, QColor(disabled))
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
    selection.setAlpha(round(_SELECTION_ALPHA * 255))
    selection_css = (
        f"rgba({selection.red()}, {selection.green()}, "
        f"{selection.blue()}, {selection.alphaF():.2f})"
    )
    search_selection_text = _contrast_text(accent)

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
    selection-color: {search_selection_text.name()};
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

QListView#results {{
    background: transparent;
    color: {text.name()};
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
    border-radius: 8px;
    padding: 5px;
}}

QMenu::item {{
    padding: 7px 25px;
    border-radius: 5px;
}}

QMenu::item:selected {{
    background: {hover.name()};
}}

QMenu::item:disabled {{
    color: {muted.name()};
}}

QMenu::separator {{
    height: 1px;
    background: {border.name()};
    margin: 5px 8px;
}}

QFrame#footerSeparator {{
    background: {border.name()};
    border: none;
}}

QLabel#footer {{
    color: {placeholder.name()};
    background: transparent;
    font-size: 10px;
}}

QToolTip {{
    color: {text.name()};
    background: {surface.name()};
    border: 1px solid {border.name()};
    padding: 5px 7px;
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


_SURFACE_RULE = re.compile(r"QFrame\s*#surface\s*\{([^}]*)\}", re.IGNORECASE | re.DOTALL)
_SURFACE_BACKGROUND = re.compile(r"background(?:-color)?\s*:\s*([^;]+)", re.IGNORECASE)
_CSS_RGB = re.compile(
    r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})"
    r"(?:\s*,\s*([\d.]+)\s*)?\)",
    re.IGNORECASE,
)


def custom_stylesheet(
    environ: Mapping[str, str] | None = None,
) -> str | None:
    """Return user overrides, ignoring bundled starter templates."""
    path = stylesheet_path(environ)
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    if content.strip() in _BUNDLED_STYLESHEETS:
        return None
    return content


def _parse_css_color(value: str) -> QColor:
    match = _CSS_RGB.fullmatch(value)
    if match is None:
        return QColor(value)
    red, green, blue, alpha = match.groups()
    color = QColor(int(red), int(green), int(blue))
    if alpha is not None:
        try:
            color.setAlphaF(max(0.0, min(1.0, float(alpha))))
        except ValueError:
            return QColor()
    return color


def custom_surface_color(stylesheet: str | None) -> QColor | None:
    """Read the surface color declared by a custom stylesheet."""
    if not stylesheet:
        return None
    rule = _SURFACE_RULE.search(stylesheet)
    if rule is None:
        return None
    background = _SURFACE_BACKGROUND.search(rule.group(1))
    if background is None:
        return None
    value = background.group(1).split("!important", 1)[0].strip()
    if value.casefold() in {"none", "transparent", "inherit"}:
        return None
    color = _parse_css_color(value)
    if not color.isValid() or color.alpha() == 0:
        return None
    return color


def palette_for_custom_stylesheet(palette: QPalette, stylesheet: str | None) -> QPalette:
    """Match palette text to the surface declared by a custom stylesheet."""
    surface = custom_surface_color(stylesheet)
    if surface is None:
        return palette
    scheme = "dark" if surface.lightness() < 128 else "light"
    adapted = _palette_for_scheme(scheme, palette.color(QPalette.Highlight))
    adapted.setColor(QPalette.AlternateBase, surface)
    adapted.setColor(
        QPalette.Window,
        surface.darker(108) if scheme == "dark" else surface.darker(104),
    )
    return adapted


def load_stylesheet(
    environ: Mapping[str, str] | None = None,
    palette: QPalette | None = None,
) -> str:
    base = stylesheet_from_palette(palette) if palette is not None else DEFAULT_QSS
    custom = custom_stylesheet(environ)
    if custom is None:
        return base
    if palette is None:
        return custom
    return f"{base}\n\n/* User custom overrides */\n{custom}"
