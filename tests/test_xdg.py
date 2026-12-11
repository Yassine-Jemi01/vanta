from pathlib import Path

from vanta.core import xdg


def test_empty_data_dirs_uses_xdg_defaults():
    assert xdg.data_dirs({"XDG_DATA_DIRS": ""}) == (
        Path("/usr/local/share"),
        Path("/usr/share"),
    )


def test_data_dirs_filters_relative_and_duplicate_entries():
    result = xdg.data_dirs({"XDG_DATA_DIRS": "/opt/share:relative:/opt/share:/usr/share"})
    assert result == (Path("/opt/share"), Path("/usr/share"))


def test_relative_xdg_directories_are_ignored():
    env = {
        "HOME": "/home/tester",
        "XDG_CONFIG_HOME": "relative",
        "XDG_DATA_HOME": "relative",
        "XDG_STATE_HOME": "relative",
    }
    assert xdg.config_home(env) == Path("/home/tester/.config")
    assert xdg.data_home(env) == Path("/home/tester/.local/share")
    assert xdg.state_home(env) == Path("/home/tester/.local/state")


def test_explicit_state_home_must_be_absolute():
    env = {
        "HOME": "/home/tester",
        "XDG_STATE_HOME": "/var/tmp/state",
    }
    assert xdg.state_home(env) == Path("/var/tmp/state")


def test_application_dirs_prefers_user_data():
    env = {
        "HOME": "/home/tester",
        "XDG_DATA_DIRS": "/usr/share",
    }
    assert xdg.application_dirs(env) == (
        Path("/home/tester/.local/share/applications"),
        Path("/usr/share/applications"),
    )


def test_current_desktops_splits_and_trims():
    assert xdg.current_desktops({"XDG_CURRENT_DESKTOP": "GNOME: KDE "}) == ("GNOME", "KDE")
