from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SystemAction:
    identifier: str
    title: str
    description: str
    command: tuple[str, ...]


class SystemActionError(RuntimeError):
    """Raised when a desktop action cannot be started."""


def available_system_actions(
    environ: Mapping[str, str] | None = None,
) -> tuple[SystemAction, ...]:
    """Return only actions whose desktop integration command is available."""
    env = os.environ if environ is None else environ
    desktops = {
        part.strip().casefold()
        for part in env.get("XDG_CURRENT_DESKTOP", "").split(":")
        if part.strip()
    }

    candidates = [
        SystemAction("lock", "Lock screen", "Lock the current desktop session", ("loginctl", "lock-session")),
        SystemAction("suspend", "Suspend", "Put the computer into sleep mode", ("systemctl", "suspend")),
        SystemAction("reboot", "Restart", "Restart the computer", ("systemctl", "reboot")),
        SystemAction("poweroff", "Shut down", "Power off the computer", ("systemctl", "poweroff")),
    ]

    logout: SystemAction | None = None
    if "gnome" in desktops:
        logout = SystemAction(
            "logout", "Log out", "End the current GNOME session",
            ("gnome-session-quit", "--logout", "--no-prompt"),
        )
    elif "xfce" in desktops:
        logout = SystemAction(
            "logout", "Log out", "End the current Xfce session",
            ("xfce4-session-logout", "--logout"),
        )
    elif "kde" in desktops or "plasma" in desktops:
        command = "qdbus6" if shutil.which("qdbus6") else "qdbus"
        logout = SystemAction(
            "logout", "Log out", "End the current Plasma session",
            (command, "org.kde.ksmserver", "/KSMServer", "logout", "0", "0", "0"),
        )
    if logout is not None:
        candidates.append(logout)

    return tuple(
        action for action in candidates
        if shutil.which(action.command[0]) is not None
    )


def launch_system_action(action: SystemAction) -> None:
    """Start a fixed desktop action without a shell or user-supplied command."""
    if not action.command or shutil.which(action.command[0]) is None:
        raise SystemActionError(f"The command for {action.title} is unavailable.")
    try:
        subprocess.Popen(
            list(action.command),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
        )
    except OSError as exc:
        raise SystemActionError(f"Could not start {action.title}: {exc}") from exc
