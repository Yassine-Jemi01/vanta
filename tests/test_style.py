from PyQt5.QtGui import QColor, QPalette

from vanta.ui.style import (
    _BASE_DEFAULT_QSS,
    _PREVIOUS_DEFAULT_QSS,
    DEFAULT_QSS,
    _palette_for_scheme,
    custom_stylesheet,
    custom_surface_color,
    ensure_user_stylesheet,
    load_stylesheet,
    palette_for_custom_stylesheet,
    stylesheet_from_palette,
    stylesheet_path,
)


def test_black_palette_uses_black_surfaces_and_readable_text():
    palette = _palette_for_scheme("black", QColor("#4d78c8"))

    assert palette.color(QPalette.Window).name() == "#050608"
    assert palette.color(QPalette.Base).name() == "#000000"
    assert palette.color(QPalette.WindowText).name() == "#f4f6fa"
    assert palette.color(QPalette.Disabled, QPalette.WindowText).name() == "#626b79"


def test_palette_stylesheet_has_readable_selection_and_menu_details():
    light = _palette_for_scheme("light", QColor("#4d78c8"))
    light_stylesheet = stylesheet_from_palette(light)
    dark = _palette_for_scheme("dark", QColor("#4d78c8"))
    dark_stylesheet = stylesheet_from_palette(dark)

    assert "selection-color:" in light_stylesheet
    assert "QMenu::separator" in light_stylesheet
    assert "QToolTip" in light_stylesheet
    assert "clipboardButton" not in light_stylesheet
    assert light.color(QPalette.HighlightedText).lightness() < 128
    assert dark.color(QPalette.HighlightedText).lightness() > 128
    assert dark_stylesheet.count("QMenu::separator") == 1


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


def test_bundled_starter_stylesheets_are_not_custom(tmp_path):
    env = {"XDG_CONFIG_HOME": str(tmp_path)}
    path = stylesheet_path(env)
    path.parent.mkdir(parents=True)

    for starter in (DEFAULT_QSS, _BASE_DEFAULT_QSS, _PREVIOUS_DEFAULT_QSS):
        path.write_text(starter, encoding="utf-8")
        assert custom_stylesheet(env) is None


def test_previous_starter_stylesheet_does_not_override_theme(tmp_path):
    env = {"XDG_CONFIG_HOME": str(tmp_path)}
    path = stylesheet_path(env)
    path.parent.mkdir(parents=True)
    palette = _palette_for_scheme("black", QColor("#4d78c8"))

    for starter in (_BASE_DEFAULT_QSS, _PREVIOUS_DEFAULT_QSS):
        path.write_text(starter, encoding="utf-8")
        assert load_stylesheet(env, palette) == stylesheet_from_palette(palette)


def test_custom_surface_color_reads_hex_and_rgb():
    assert custom_surface_color("QFrame #surface { background: #123456; }").name() == "#123456"
    assert (
        custom_surface_color("QFrame#surface { background: rgba(18, 52, 86, 0.8); }").name()
        == "#123456"
    )
    assert custom_surface_color("QFrame#surface { background: transparent; }") is None
    assert custom_surface_color("QWidget { color: red; }") is None


def test_custom_dark_stylesheet_keeps_text_readable_in_light_theme(tmp_path):
    env = {"XDG_CONFIG_HOME": str(tmp_path)}
    path = stylesheet_path(env)
    path.parent.mkdir(parents=True)
    path.write_text("QFrame#surface { background: #1e1e2e; }\n", encoding="utf-8")

    light = _palette_for_scheme("light", QColor("#4d78c8"))
    custom = custom_stylesheet(env)
    adapted = palette_for_custom_stylesheet(light, custom)

    assert adapted.color(QPalette.AlternateBase).name() == "#1e1e2e"
    assert adapted.color(QPalette.WindowText).lightness() > 128
    assert adapted.color(QPalette.HighlightedText).lightness() > 128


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
