from __future__ import annotations

import os
from dataclasses import dataclass
from collections.abc import Callable
from pathlib import Path

_EXCLUDED_DIRECTORIES = frozenset(
    {
        ".cache",
        ".git",
        ".hg",
        ".svn",
        ".tox",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        "site-packages",
        "Trash",
    }
)
_DEFAULT_LIMIT = 30
_DEFAULT_MAX_ENTRIES = 30_000


@dataclass(frozen=True, slots=True)
class FileSearchMatch:
    path: Path
    is_directory: bool


def search_files(
    root: Path,
    query: str,
    *,
    limit: int = _DEFAULT_LIMIT,
    max_entries: int = _DEFAULT_MAX_ENTRIES,
    cancelled: Callable[[], bool] | None = None,
) -> tuple[list[FileSearchMatch], bool]:
    """Search names under a root with bounded work and no symlink traversal.

    Hidden directories and common generated/cache directories are skipped. The
    returned boolean indicates that the entry budget was reached.
    """
    needle = query.strip().casefold()
    if len(needle) < 2 or limit <= 0 or max_entries <= 0:
        return [], False

    root = Path(root).expanduser()
    if not root.is_dir():
        return [], False

    pending = [root]
    matches: list[FileSearchMatch] = []
    scanned = 0
    truncated = False

    while pending:
        if cancelled is not None and cancelled():
            break
        directory = pending.pop()
        child_directories: list[Path] = []
        try:
            iterator = os.scandir(directory)
        except OSError:
            continue

        with iterator:
            for entry in iterator:
                if cancelled is not None and cancelled():
                    return _rank(matches, needle, limit), False
                if scanned >= max_entries:
                    truncated = True
                    pending.clear()
                    child_directories.clear()
                    break
                scanned += 1

                name = entry.name
                try:
                    if entry.is_symlink():
                        continue
                    is_directory = entry.is_dir(follow_symlinks=False)
                except OSError:
                    continue

                if is_directory:
                    if name.startswith(".") or name in _EXCLUDED_DIRECTORIES:
                        continue
                    child_directories.append(Path(entry.path))

                if needle in name.casefold():
                    matches.append(FileSearchMatch(Path(entry.path), is_directory))

        if truncated:
            break
        # Reverse so the stack visits directories in the iterator's order.
        pending.extend(reversed(child_directories))

    return _rank(matches, needle, limit), truncated


def _rank(
    matches: list[FileSearchMatch],
    query: str,
    limit: int,
) -> list[FileSearchMatch]:
    def score(match: FileSearchMatch) -> tuple[int, str]:
        name = match.path.name.casefold()
        if name == query:
            rank = 0
        elif name.startswith(query):
            rank = 1
        else:
            rank = 2
        return rank, str(match.path).casefold()

    return sorted(matches, key=score)[:limit]
