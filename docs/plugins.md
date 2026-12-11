# Vanta Search Provider API

Vanta discovers third-party providers through the Python package entry-point group
`vanta.search_providers`. A provider adds a query prefix, returns results, and handles
activation when a result is chosen.

## Provider implementation

Create a Python package that depends on `vanta-launcher` and implements a provider class:

```python
from vanta.core.plugins import PluginResult


class ExampleProvider:
    name = "Example provider"
    prefix = "example"

    def search(self, query: str) -> list[PluginResult]:
        if not query:
            return []
        return [
            PluginResult(
                title=f"Search for {query}",
                subtitle="Example provider result",
                value={"query": query},
            )
        ]

    def activate(self, result: PluginResult) -> None:
        query = result.value["query"]
        print(f"Activated provider result: {query}")
```

Register the class as an entry point in the plugin package's `pyproject.toml`:

```toml
[project.entry-points."vanta.search_providers"]
example = "my_vanta_provider:ExampleProvider"
```

After installing the package in the same Python environment as Vanta, enter:

```text
example:hello
```

Vanta passes `hello` to `search()`. Selecting a result and pressing Enter calls
`activate(result)`.

## API contract

- `name`: a display name for the provider.
- `prefix`: a unique, lowercase prefix containing letters, numbers, underscores, or hyphens.
- `search(query)`: returns an iterable of `PluginResult` objects.
- `activate(result)`: performs the selected result's action.
- `PluginResult.title`: required visible title.
- `PluginResult.subtitle`: optional detail shown as a tooltip.
- `PluginResult.value`: optional provider-owned payload passed back to `activate()`.

Reserved prefixes are `file`, `clip`, and `action`. Prefixes are limited to 32 characters.
If multiple installed packages register the same prefix, the first discovered provider wins.

## Safety and performance

Providers execute as Python code inside the Vanta process. They are not sandboxed and
can access the same permissions as the user running Vanta. Install only providers you
trust.

Provider `search()` runs in the launcher process and should be fast, local, and non-blocking.
Do not perform long network requests or expensive scans directly in `search()`. A provider
that needs asynchronous work should manage its own worker and return cached results.
