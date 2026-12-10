from vanta.ui.style import (
    DEFAULT_QSS,
    ensure_user_stylesheet,
    load_stylesheet,
    stylesheet_path,
)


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
