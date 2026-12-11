from PyQt5.QtGui import QColor, QPalette

from vanta.ui.style import (
    DEFAULT_QSS,
    ensure_user_stylesheet,
    load_stylesheet,
    stylesheet_from_palette,
    stylesheet_path,
    _palette_for_scheme,
    _PREVIOUS_DEFAULT_QSS,
)


def test_black_palette_uses_black_surfaces_and_readable_text():
    palette = _palette_for_scheme("black", QColor("#4d78c8"))

    assert palette.color(QPalette.Window).name() == "#050608"
    assert palette.color(QPalette.Base).name() == "#000000"
    assert palette.color(QPalette.WindowText).name() == "#f4f6fa"


def test_palette_stylesheet_includes_clipboard_button_states():
    stylesheet = stylesheet_from_palette(_palette_for_scheme("black", QColor("#4d78c8")))

    assert "QToolButton#clipboardButton" in stylesheet
    assert "QToolButton#clipboardButton:checked" in stylesheet


def test_stylesheet_is_lazy_and_never_overwrites(tmp_path):
    env = {"XDG_CONFIG_HOME": str(tmp_path)}
    path = stylesheet_path(env)

    assert path == tmp_path / "vanta" / "style.qss"
    assert load_stylesheet(env) == DEFAULT_QSS
    assert not path.exists()

    assert ensure_user_stylesheet(env) == path
    assert path.read_text(encoding="utf-8") == DEFAULT_QSS.strip() + "\n"

    path.write_text("QWidget { color: red; }\n", encoding="utf-8")
    assert ensure_user_stylesheet(env) == path
    assert load_stylesheet(env) == "QWidget { color: red; }\n"


def test_previous_starter_stylesheet_does_not_override_theme(tmp_path):
    env = {"XDG_CONFIG_HOME": str(tmp_path)}
    path = stylesheet_path(env)
    path.parent.mkdir(parents=True)
    path.write_text(_PREVIOUS_DEFAULT_QSS, encoding="utf-8")

    palette = _palette_for_scheme("black", QColor("#4d78c8"))
    assert load_stylesheet(env, palette) == stylesheet_from_palette(palette)


def test_palette_stylesheet_uses_native_colors():
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#ffffff"))
    palette.setColor(QPalette.AlternateBase, QColor("#eeeeee"))
    palette.setColor(QPalette.Base, QColor("#ffffff"))
    palette.setColor(QPalette.WindowText, QColor("#111111"))
    palette.setColor(QPalette.Highlight, QColor("#cc5500"))
    palette.setColor(QPalette.PlaceholderText, QColor("#777777"))

    stylesheet = stylesheet_from_palette(palette)
    assert "background: #eeeeee;" in stylesheet
    assert "color: #111111;" in stylesheet
    assert "border-left: 2px solid #cc5500;" in stylesheet
