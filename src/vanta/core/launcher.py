from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

from .models import DesktopAction, DesktopApplication

_FIELD_CODE_RE = re.compile(r"%(.)")
_IGNORED_FIELD_CODES = frozenset("fFuUdDnNvVm")


class LaunchError(RuntimeError):
    """Raised when a desktop entry cannot be launched safely."""


def _expand_field_code(match: re.Match[str], application: DesktopApplication) -> str:
    code = match.group(1)
    if code == "%":
        return "%"
    if code == "c":
        return application.name
    if code == "k":
        return str(application.desktop_file)
    if code in _IGNORED_FIELD_CODES:
        return ""
    return match.group(0)


def build_argv(application: DesktopApplication) -> list[str]:
    """Expand Desktop Entry Exec field codes without invoking a shell."""
    exec_line = application.exec_line.strip()
    if not exec_line:
        raise LaunchError(
            "This desktop entry has no Exec command. "
            "Install gtk-launch or gio to start D-Bus-activatable applications."
        )
    try:
        tokens = shlex.split(exec_line, posix=True)
    except ValueError as exc:
        raise LaunchError(f"Invalid Exec line: {exc}") from exc

    argv: list[str] = []
    for token in tokens:
        if token == "%i":
            if application.icon:
                argv.extend(["--icon", application.icon])
            continue

        expanded = _FIELD_CODE_RE.sub(
            lambda match: _expand_field_code(match, application),
            token,
        )
        if expanded:
            argv.append(expanded)

    if not argv:
        raise LaunchError("The desktop entry has no executable command.")
    return argv


class ApplicationLauncher:
    """Start applications directly; use desktop launchers only when required."""

    def launch(self, application: DesktopApplication) -> int:
        # D-Bus entries may intentionally omit Exec. Keep the activation path
        # for those entries, but do not add gtk-launch overhead to normal apps.
        if application.dbus_activatable:
            gio = shutil.which("gio")
            if gio:
                return self._spawn(
                    [gio, "launch", str(application.desktop_file)],
                    application,
                )

        # Keep gtk-launch for entries whose semantics need desktop integration.
        if application.dbus_activatable or application.terminal:
            gtk_launch = shutil.which("gtk-launch")
            if gtk_launch:
                app_id = application.desktop_id.removesuffix(".desktop")
                return self._spawn([gtk_launch, app_id], application)

        return self._launch_exec(application)

    def launch_action(
        self,
        application: DesktopApplication,
        action: DesktopAction,
    ) -> int:
        """Run a Desktop Action's own Exec line, never the parent desktop entry."""
        target = replace(
            application,
            name=action.name,
            exec_line=action.exec_line,
            icon=action.icon or application.icon,
            terminal=action.terminal,
            dbus_activatable=False,
        )
        return self._launch_exec(target)

    def _launch_exec(self, application: DesktopApplication) -> int:
        argv = build_argv(application)

        if application.terminal:
            argv = self._wrap_terminal(argv)

        executable = argv[0]
        if not Path(executable).is_absolute() and shutil.which(executable) is None:
            raise LaunchError(
                f"Executable '{executable}' was not found. Install it or check the desktop entry."
            )

        return self._spawn(
            argv,
            application,
            cwd=application.working_directory or None,
        )

    @staticmethod
    def _spawn(
        argv: list[str],
        application: DesktopApplication,
        cwd: str | None = None,
    ) -> int:
        try:
            process = subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
                start_new_session=True,
                cwd=cwd,
            )
        except OSError as exc:
            raise LaunchError(f"Could not start {application.name}: {exc}") from exc
        return process.pid

    @staticmethod
    def _wrap_terminal(argv: list[str]) -> list[str]:
        configured = os.environ.get("TERMINAL", "").strip()
        try:
            terminal = shlex.split(configured) if configured else []
        except ValueError as exc:
            raise LaunchError(f"Invalid $TERMINAL value: {exc}") from exc
        if not terminal:
            raise LaunchError(
                "This application requires a terminal. Set $TERMINAL or install gtk-launch."
            )
        if terminal[-1] in {"-e", "--", "-x"}:
            return terminal + argv
        return [*terminal, "-e", *argv]
