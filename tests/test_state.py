from pathlib import Path

from vanta.core.models import DesktopApplication
from vanta.core.settings import SettingsStore
from vanta.core.state import LauncherState


def make_app(app_id, name):
    return DesktopApplication(
        desktop_id=app_id,
        name=name,
        exec_line="/usr/bin/true",
        desktop_file=Path("/tmp") / app_id,
    )


def test_favorite_toggle_and_recent_order(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    state = LauncherState(store)
    state.set_applications([make_app("a.desktop", "Alpha"), make_app("b.desktop", "Beta")])

    assert state.toggle_favorite("a.desktop") is True
    assert state.toggle_favorite("a.desktop") is False
    state.record_launch("a.desktop")
    state.record_launch("b.desktop")

    assert state.recent == ["b.desktop", "a.desktop"]
    assert store.load()["recent"] == ["b.desktop", "a.desktop"]


def test_unknown_application_is_ignored(tmp_path):
    state = LauncherState(SettingsStore(tmp_path / "settings.json"))
    assert state.toggle_favorite("missing.desktop") is False
    state.record_launch("missing.desktop")
    assert state.recent == []


def test_favorites_survive_when_application_is_temporarily_uninstalled(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    store.save(["future.desktop"], [])
    state = LauncherState(store)
    state.set_applications([make_app("other.desktop", "Other")])
    assert state.favorites == ["future.desktop"]
    assert state.favorite_applications() == []


def test_recent_list_is_capped(tmp_path):
    state = LauncherState(SettingsStore(tmp_path / "settings.json"))
    apps = [make_app(f"{index}.desktop", f"App {index}") for index in range(20)]
    state.set_applications(apps)
    for item in apps:
        state.record_launch(item.desktop_id)

    assert len(state.recent) == LauncherState.MAX_RECENT
    assert state.recent[0] == "19.desktop"
    assert state.recent[-1] == "8.desktop"


def test_settings_write_failure_does_not_crash(monkeypatch, tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    state = LauncherState(store)
    state.set_applications([make_app("a.desktop", "Alpha")])

    def fail(*_args):
        raise OSError("read-only")

    monkeypatch.setattr(store, "save", fail)
    assert state.toggle_favorite("a.desktop") is True


def test_recent_launches_boost_matching_application_rank(tmp_path):
    state = LauncherState(SettingsStore(tmp_path / "settings.json"))
    first = make_app("terminal.desktop", "Terminal")
    second = make_app("termite.desktop", "Termite")
    state.set_applications([first, second])

    assert {item.application.name for item in state.search("term")} == {"Terminal", "Termite"}
    state.record_launch("terminal.desktop")
    assert next(item.application.name for item in state.search("term")) == "Terminal"


def test_theme_preference_is_persisted(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    state = LauncherState(store)
    assert state.theme == "system"
    assert state.set_theme("light") is True
    assert state.set_theme("light") is False
    assert SettingsStore(store.path).load()["theme"] == "light"


def test_clipboard_history_preference_is_persisted(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    state = LauncherState(store)

    assert state.clipboard_history_enabled is False
    assert state.set_clipboard_history_enabled(True) is True
    assert state.set_clipboard_history_enabled(True) is False
    assert SettingsStore(store.path).load()["clipboard_history_enabled"] is True
    assert state.set_clipboard_history_enabled(False) is True
    assert SettingsStore(store.path).load()["clipboard_history_enabled"] is False
