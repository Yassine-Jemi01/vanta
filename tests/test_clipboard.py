from vanta.core.clipboard import ClipboardHistoryStore, set_clipboard_autostart


def test_clipboard_history_round_trip_and_duplicate_moves_to_front(tmp_path):
    store = ClipboardHistoryStore(tmp_path / "clipboard.sqlite3")
    assert store.add("first")
    assert store.add("second")
    assert store.add("first")

    entries = store.recent()
    assert [entry.text for entry in entries] == ["first", "second"]
    assert entries[0].created_at


def test_clipboard_history_search_is_case_insensitive(tmp_path):
    store = ClipboardHistoryStore(tmp_path / "clipboard.sqlite3")
    store.add("Build Vanta")
    store.add("Write README")

    assert [entry.text for entry in store.recent("vanta")] == ["Build Vanta"]


def test_clipboard_history_rejects_empty_or_oversized_text(tmp_path):
    store = ClipboardHistoryStore(tmp_path / "clipboard.sqlite3")
    assert not store.add("  ")
    assert not store.add("x" * 12_001)
    assert not store.add("unsafe\x00text")
    assert store.recent() == []


def test_clipboard_history_is_bounded(tmp_path):
    store = ClipboardHistoryStore(tmp_path / "clipboard.sqlite3")
    for index in range(90):
        store.add(f"entry-{index}")

    entries = store.recent(limit=100)
    assert len(entries) == 80
    assert entries[0].text == "entry-89"
    assert entries[-1].text == "entry-10"


def test_clear_removes_saved_text(tmp_path):
    store = ClipboardHistoryStore(tmp_path / "clipboard.sqlite3")
    store.add("keep this locally")
    store.clear()
    assert store.recent() == []


def test_autostart_entry_is_created_and_removed(tmp_path):
    config = tmp_path / "config"
    path = set_clipboard_autostart(
        True,
        environ={"XDG_CONFIG_HOME": str(config)},
        executable="/opt/python with spaces",
    )

    assert path.is_file()
    assert 'Exec="/opt/python with spaces" -m vanta --clipboard-daemon' in path.read_text()
    set_clipboard_autostart(False, environ={"XDG_CONFIG_HOME": str(config)})
    assert not path.exists()
