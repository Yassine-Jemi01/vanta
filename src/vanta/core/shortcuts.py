from __future__ import annotations

import ast
import os
import shlex
import shutil
import subprocess
import sys


SHORTCUT = "<Control><Alt>space"
_ROOT = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
_LIST_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
_ENTRY_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"


class ShortcutError(RuntimeError):
    """Raised when a desktop-wide keyboard shortcut cannot be configured."""


def _gsettings(*arguments: str) -> str:
    try:
        result = subprocess.run(
            ["gsettings", *arguments],
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except FileNotFoundError as exc:
        raise ShortcutError("GNOME Settings (gsettings) is not installed.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise ShortcutError(detail or "GNOME rejected the shortcut setting.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ShortcutError("GNOME Settings did not respond in time.") from exc
    return result.stdout.strip()


def _custom_paths() -> list[str]:
    raw = _gsettings("get", _LIST_SCHEMA, "custom-keybindings")
    if raw.startswith("@as "):
        raw = raw[4:]
    try:
        values = ast.literal_eval(raw)
    except (SyntaxError, ValueError) as exc:
        raise ShortcutError("Could not read the existing GNOME custom shortcuts.") from exc
    if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
        raise ShortcutError("GNOME returned an invalid custom shortcut list.")
    return values


def configure_gnome_shortcut() -> str:
    """Register Ctrl+Alt+Space to open this Vanta installation on GNOME."""
    desktops = os.environ.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
    if "GNOME" not in desktops:
        raise ShortcutError(
            "Automatic shortcut setup is currently supported on GNOME. "
            "Use your desktop's Keyboard Shortcuts settings on other desktops."
        )

    if not shutil.which("gsettings"):
        raise ShortcutError("GNOME Settings (gsettings) is not installed.")

    paths = _custom_paths()
    selected = None
    for path in paths:
        schema = f"{_ENTRY_SCHEMA}:{path}"
        try:
            name = _gsettings("get", schema, "name").strip("'")
            command = _gsettings("get", schema, "command").strip("'")
        except ShortcutError:
            continue
        if name == "Vanta" or " -m vanta" in command:
            selected = path
            break

    if selected is None:
        index = 0
        while f"{_ROOT}custom{index}/" in paths:
            index += 1
        selected = f"{_ROOT}custom{index}/"

    schema = f"{_ENTRY_SCHEMA}:{selected}"
    command = shlex.join([sys.executable, "-m", "vanta"])
    _gsettings("set", schema, "name", "'Vanta'")
    _gsettings("set", schema, "command", shlex.quote(command))
    _gsettings("set", schema, "binding", f"'{SHORTCUT}'")

    if selected not in paths:
        paths.append(selected)
        serialized = "[" + ", ".join(repr(path) for path in paths) + "]"
        _gsettings("set", _LIST_SCHEMA, "custom-keybindings", serialized)

    return "Ctrl+Alt+Space"
