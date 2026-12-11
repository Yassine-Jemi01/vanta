from vanta.ui.main_window import MainWindow


class FakeState:
    def __init__(self, enabled: bool):
        self.clipboard_history_enabled = enabled


class FakeStore:
    def __init__(self, entries):
        self.entries = entries
        self.queries = []

    def recent(self, query: str, limit: int = 25):
        self.queries.append((query, limit))
        return self.entries[:limit]


class FakeWindow:
    MIN_CLIPBOARD_QUERY = MainWindow.MIN_CLIPBOARD_QUERY
    MAX_CLIPBOARD_RESULTS = MainWindow.MAX_CLIPBOARD_RESULTS
    _clipboard_matches = MainWindow._clipboard_matches

    def __init__(self, enabled: bool, entries=()):
        self.state = FakeState(enabled)
        self.clipboard_store = FakeStore(list(entries))


def test_clipboard_is_not_searched_while_monitoring_is_disabled():
    window = FakeWindow(False, ["meeting notes"])

    assert window._clipboard_matches("meeting") == []
    assert window.clipboard_store.queries == []


def test_short_queries_do_not_expose_clipboard_history():
    window = FakeWindow(True, ["secret"])

    assert window._clipboard_matches("s") == []
    assert window.clipboard_store.queries == []


def test_enabled_clipboard_matches_are_limited():
    entries = [object(), object(), object(), object(), object()]
    window = FakeWindow(True, entries)

    assert window._clipboard_matches("meet") == entries[: MainWindow.MAX_CLIPBOARD_RESULTS]
    assert window.clipboard_store.queries == [
        ("meet", MainWindow.MAX_CLIPBOARD_RESULTS),
    ]
