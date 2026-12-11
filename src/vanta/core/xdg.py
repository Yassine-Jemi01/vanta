from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path


def _home(environ: Mapping[str, str]) -> Path:
    configured = environ.get("HOME")
    return Path(configured) if configured else Path.home()


def data_home(environ: Mapping[str, str] | None = None) -> Path:
    env = os.environ if environ is None else environ
    configured = env.get("XDG_DATA_HOME")
    if configured and Path(configured).is_absolute():
        return Path(configured).expanduser()
    return _home(env) / ".local" / "share"


def data_dirs(environ: Mapping[str, str] | None = None) -> tuple[Path, ...]:
    env = os.environ if environ is None else environ
    raw = env.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    paths: list[Path] = []
    for part in raw.split(":"):
        if not part:
            continue
        path = Path(part).expanduser()
        if path.is_absolute() and path not in paths:
            paths.append(path)
    return tuple(paths)


def application_dirs(
    environ: Mapping[str, str] | None = None,
) -> tuple[Path, ...]:
    env = os.environ if environ is None else environ
    candidates = [data_home(env) / "applications"]
    candidates.extend(path / "applications" for path in data_dirs(env))
    result: list[Path] = []
    for path in candidates:
        if path not in result:
            result.append(path)
    return tuple(result)


def config_home(environ: Mapping[str, str] | None = None) -> Path:
    env = os.environ if environ is None else environ
    configured = env.get("XDG_CONFIG_HOME")
    if configured and Path(configured).is_absolute():
        return Path(configured).expanduser()
    return _home(env) / ".config"


def state_home(environ: Mapping[str, str] | None = None) -> Path:
    env = os.environ if environ is None else environ
    configured = env.get("XDG_STATE_HOME")
    if configured and Path(configured).is_absolute():
        return Path(configured).expanduser()
    return _home(env) / ".local" / "state"


def current_desktops(
    environ: Mapping[str, str] | None = None,
) -> tuple[str, ...]:
    env = os.environ if environ is None else environ
    raw = env.get("XDG_CURRENT_DESKTOP", "")
    return tuple(part.strip() for part in raw.split(":") if part.strip())
