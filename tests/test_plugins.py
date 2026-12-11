from vanta.core.plugins import PluginManager, PluginResult


class ExampleProvider:
    name = "Example"
    prefix = "example"

    def search(self, query):
        return [PluginResult(f"Result for {query}", "provider test", {"query": query})]

    def activate(self, result):
        self.activated = result


class FakeEntryPoint:
    name = "example"

    def load(self):
        return ExampleProvider


class FakeEntryPoints(list):
    def select(self, *, group):
        assert group == "vanta.search_providers"
        return self


def test_provider_entry_point_search_and_activation(monkeypatch):
    monkeypatch.setattr(
        "vanta.core.plugins.entry_points",
        lambda: FakeEntryPoints([FakeEntryPoint()]),
    )
    manager = PluginManager()

    matches = manager.search("example", "hello")
    assert matches[0].result.title == "Result for hello"
    assert manager.prefixes() == ("example",)

    manager.activate(matches[0])


def test_unknown_provider_returns_no_results(monkeypatch):
    monkeypatch.setattr(
        "vanta.core.plugins.entry_points",
        lambda: FakeEntryPoints([]),
    )
    manager = PluginManager()
    assert manager.search("missing", "query") == []
    assert manager.prefixes() == ()
