from pathlib import Path

from vanta.core.file_search import search_files


def test_search_finds_files_and_directories(tmp_path):
    folder = tmp_path / "Documents"
    folder.mkdir()
    target = folder / "Project-Notes.txt"
    target.write_text("hello", encoding="utf-8")
    (tmp_path / "Project Archive").mkdir()

    matches, truncated = search_files(tmp_path, "project")

    assert not truncated
    assert {match.path for match in matches} == {
        target,
        tmp_path / "Project Archive",
    }


def test_search_skips_hidden_and_generated_directories(tmp_path):
    hidden = tmp_path / ".private"
    hidden.mkdir()
    (hidden / "secret-notes.txt").write_text("secret", encoding="utf-8")
    generated = tmp_path / "node_modules"
    generated.mkdir()
    (generated / "package-notes.txt").write_text("generated", encoding="utf-8")

    matches, _truncated = search_files(tmp_path, "notes")

    assert matches == []


def test_search_does_not_follow_symlinks(tmp_path):
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.mkdir()
    (outside / "secret-notes.txt").write_text("secret", encoding="utf-8")
    link = tmp_path / "linked"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        return

    matches, _truncated = search_files(tmp_path, "secret")

    assert matches == []


def test_scan_budget_is_bounded_and_reported(tmp_path):
    for name in ("first.txt", "second.txt", "third.txt"):
        (tmp_path / name).write_text("", encoding="utf-8")

    matches, truncated = search_files(tmp_path, "txt", max_entries=1)

    assert truncated
    assert len(matches) <= 1


def test_short_queries_and_cancelled_searches_do_no_work(tmp_path):
    (tmp_path / "something.txt").write_text("", encoding="utf-8")
    assert search_files(tmp_path, "x") == ([], False)
    assert search_files(tmp_path, "something", cancelled=lambda: True) == ([], False)
