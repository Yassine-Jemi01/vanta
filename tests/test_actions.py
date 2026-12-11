from vanta.core import actions


def test_available_actions_only_include_installed_commands(monkeypatch):
    available = {"loginctl", "systemctl", "gnome-session-quit"}
    monkeypatch.setattr(
        actions.shutil,
        "which",
        lambda command: command if command in available else None,
    )

    found = actions.available_system_actions({"XDG_CURRENT_DESKTOP": "GNOME"})
    assert {action.identifier for action in found} == {
        "lock",
        "suspend",
        "reboot",
        "poweroff",
        "logout",
    }


def test_desktop_logout_is_only_added_for_supported_desktops(monkeypatch):
    monkeypatch.setattr(
        actions.shutil,
        "which",
        lambda command: command if command == "systemctl" else None,
    )
    found = actions.available_system_actions({"XDG_CURRENT_DESKTOP": "Unknown"})
    assert "logout" not in {action.identifier for action in found}


def test_launch_system_action_uses_argument_vector_without_shell(monkeypatch):
    calls = []
    action = actions.SystemAction(
        "lock",
        "Lock screen",
        "Lock current session",
        ("loginctl", "lock-session"),
    )
    monkeypatch.setattr(actions.shutil, "which", lambda _command: "/usr/bin/loginctl")
    monkeypatch.setattr(
        actions.subprocess,
        "Popen",
        lambda argv, **kwargs: calls.append((argv, kwargs)),
    )

    actions.launch_system_action(action)

    assert calls[0][0] == ["loginctl", "lock-session"]
    assert calls[0][1]["start_new_session"] is True
    assert "shell" not in calls[0][1]
    assert calls[0][1]["stdin"] is actions.subprocess.DEVNULL


def test_launch_system_action_reports_missing_command(monkeypatch):
    monkeypatch.setattr(actions.shutil, "which", lambda _command: None)
    action = actions.SystemAction("lock", "Lock", "Lock", ("missing-command",))

    try:
        actions.launch_system_action(action)
    except actions.SystemActionError:
        pass
    else:
        raise AssertionError("Expected SystemActionError")
