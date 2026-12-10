from pathlib import Path

import pytest

from vanta.core import launcher as launcher_module
from vanta.core.launcher import ApplicationLauncher, LaunchError, build_argv
from vanta.core.models import DesktopAction, DesktopApplication


def make_app(exec_line, **overrides):
    values = {
        "desktop_id": "test.desktop",
        "name": "Test App",
        "exec_line": exec_line,
        "desktop_file": Path("/tmp/test.desktop"),
        "icon": "test-icon",
    }
    values.update(overrides)
    return DesktopApplication(**values)


def test_expands_application_name_and_desktop_file():
    argv = build_argv(make_app("/usr/bin/test --title=%c --desktop=%k"))
    assert argv == [
        "/usr/bin/test",
        "--title=Test App",
        "--desktop=/tmp/test.desktop",
    ]


def test_icon_field_code():
    assert build_argv(make_app("/usr/bin/test %i")) == ["/usr/bin/test", "--icon", "test-icon"]


def test_file_and_uri_field_codes_are_removed():
    assert build_argv(make_app("/usr/bin/test %f %U")) == ["/usr/bin/test"]


def test_shell_is_not_interpreted():
    argv = build_argv(make_app("/usr/bin/test '$(touch /tmp/vanta-test)'"))
    assert argv == ["/usr/bin/test", "$(touch /tmp/vanta-test)"]


def test_invalid_exec_raises():
    with pytest.raises(LaunchError):
        build_argv(make_app("'unterminated"))


def test_dbus_entry_without_exec_has_clear_fallback_error():
    application = DesktopApplication(
        desktop_id="dbus.desktop",
        name="DBus App",
        exec_line="",
        desktop_file=Path("/tmp/dbus.desktop"),
        dbus_activatable=True,
    )
    with pytest.raises(LaunchError, match="gtk-launch"):
        build_argv(application)


def test_literal_percent_and_unknown_codes_are_preserved():
    assert build_argv(make_app("/usr/bin/test --percent=100%% --unknown=%x")) == [
        "/usr/bin/test",
        "--percent=100%",
        "--unknown=%x",
    ]


def test_field_code_expands_to_a_single_argument():
    assert build_argv(make_app("/usr/bin/test --title=%c")) == [
        "/usr/bin/test",
        "--title=Test App",
    ]


def test_terminal_accepts_its_own_execute_flag(monkeypatch):
    monkeypatch.setenv("TERMINAL", "xterm -e")
    assert ApplicationLauncher._wrap_terminal(["app"]) == ["xterm", "-e", "app"]

    monkeypatch.setenv("TERMINAL", "gnome-terminal --")
    assert ApplicationLauncher._wrap_terminal(["app"]) == [
        "gnome-terminal",
        "--",
        "app",
    ]


def test_invalid_terminal_value_is_reported(monkeypatch):
    monkeypatch.setenv("TERMINAL", "'unterminated")
    with pytest.raises(LaunchError, match="TERMINAL"):
        ApplicationLauncher._wrap_terminal(["app"])


def test_dbus_application_uses_gio_without_gtk_launch(monkeypatch):
    application = DesktopApplication(
        desktop_id="dbus.desktop",
        name="DBus App",
        exec_line="",
        desktop_file=Path("/tmp/dbus.desktop"),
        dbus_activatable=True,
    )
    monkeypatch.setattr(
        launcher_module.shutil,
        "which",
        lambda name: "/usr/bin/gio" if name == "gio" else None,
    )
    calls = {}

    class Process:
        pid = 4321

    def spawn(argv, **kwargs):
        calls["argv"] = argv
        calls["kwargs"] = kwargs
        return Process()

    monkeypatch.setattr(launcher_module.subprocess, "Popen", spawn)
    assert ApplicationLauncher().launch(application) == 4321
    assert calls["argv"] == ["/usr/bin/gio", "launch", "/tmp/dbus.desktop"]


def test_working_directory_is_passed_to_direct_launch(monkeypatch):
    application = make_app("/usr/bin/true", working_directory="/opt/work")
    monkeypatch.setattr(launcher_module.shutil, "which", lambda _name: None)
    captured = {}

    class Process:
        pid = 7

    def spawn(argv, **kwargs):
        captured["argv"] = argv
        captured["kwargs"] = kwargs
        return Process()

    monkeypatch.setattr(launcher_module.subprocess, "Popen", spawn)
    ApplicationLauncher().launch(application)
    assert captured["kwargs"]["cwd"] == "/opt/work"


def test_regular_application_bypasses_gtk_launch(monkeypatch):
    application = make_app("/usr/bin/example-app")
    calls = {}

    class Process:
        pid = 9876

    def spawn(argv, **kwargs):
        calls["argv"] = argv
        return Process()

    monkeypatch.setattr(launcher_module.subprocess, "Popen", spawn)
    monkeypatch.setattr(
        launcher_module.shutil,
        "which",
        lambda name: "/usr/bin/gtk-launch" if name == "gtk-launch" else None,
    )

    assert ApplicationLauncher().launch(application) == 9876
    assert calls["argv"] == ["/usr/bin/example-app"]


def test_desktop_action_runs_its_own_exec_instead_of_gtk_launch(monkeypatch):
    application = make_app("/usr/bin/firefox")
    action = DesktopAction(
        action_id="NewWindow",
        name="New Window",
        exec_line="/usr/bin/firefox --new-window",
        terminal=True,
    )
    monkeypatch.setenv("TERMINAL", "xterm -e")
    calls = {"which": [], "argv": None}

    class Process:
        pid = 1234

    def which(name):
        calls["which"].append(name)
        return {
            "gtk-launch": "/usr/bin/gtk-launch",
            "xterm": "/usr/bin/xterm",
        }.get(name)

    def spawn(argv, **_kwargs):
        calls["argv"] = argv
        return Process()

    monkeypatch.setattr(launcher_module.shutil, "which", which)
    monkeypatch.setattr(launcher_module.subprocess, "Popen", spawn)

    assert ApplicationLauncher().launch_action(application, action) == 1234
    assert calls["argv"] == ["xterm", "-e", "/usr/bin/firefox", "--new-window"]
    assert "gtk-launch" not in calls["which"]
