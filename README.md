# Vanta

Vanta is a lightweight, native Linux application launcher built with **Python and PyQt5**.
Version **1.1.0** expands the launcher into a small local command palette while keeping
application discovery and ordinary search fast.

- Native Qt Widgets; no WebView, HTML, JavaScript, telemetry, or network requests from the core launcher.
- XDG application discovery with fuzzy matching, typo tolerance, and usage ranking.
- Favorites, recent applications, desktop-entry actions, and direct application launch.
- Inline arithmetic calculator with a restricted parser; no `eval()` or shell execution.
- Optional file search, limited to the home directory and executed in a cancellable worker.
- Desktop-aware lock, suspend, restart, shutdown, and logout actions when the required command exists.
- Optional, text-only clipboard history with local SQLite storage.
- Third-party search providers through Python package entry points.
- Follow-system, Dark, Black, and Light appearance modes, plus optional custom Qt Style Sheets.

## Requirements

- Linux desktop session
- Python 3.10+
- PyQt5 5.15+

Regular applications launch directly from their desktop-entry `Exec` field.
D-Bus-activatable and terminal applications retain their desktop-integration launch path.

## Install and run

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m vanta
```

Check the installed version with `vanta --version`.

For Fish:

```fish
source .venv/bin/activate.fish
```

Or install directly from the repository with `pip install .`, then run `vanta`.

## Search providers

Vanta supports the following built-in prefixes:

| Query | Function |
| --- | --- |
| `25 * 4` | Calculate arithmetic expressions |
| `file: report` | Search file and directory names under your home folder |
| `clip: meeting` | Filter saved clipboard text |
| `>` or `>lock` | Show or filter system actions |
| `action: restart` | Alternative syntax for system actions |
| `weather: Tunis` | Example syntax for an installed third-party provider |

File search checks names only. It skips hidden and common generated/cache directories,
does not follow symbolic links, and has a bounded scan budget. Results open with the
desktop's default file handler.

System actions are only shown when their desktop command is available. Logout is
provided for supported GNOME, Xfce, and KDE/Plasma sessions. Vanta does not use
`sudo` or construct shell commands for these actions.

### Calculator

Type an arithmetic expression directly into the search field:

- `25 * 4` → `100`
- `(12 + 8) / 4` → `5`
- `2 ** 10` → `1024`

Press **Enter** to copy the result. The calculator supports basic arithmetic,
parentheses, floor division, remainder, powers, and unary `+` / `-`. It rejects
names, function calls, imports, and unsupported syntax.

### Clipboard

When clipboard history is enabled, matching saved text appears under a **CLIPBOARD**
heading alongside application results. Selecting an entry copies it back to the
clipboard. Type `clip:` to browse the complete saved history, or add text such as
`clip: meeting` to filter it.

Clipboard monitoring must be enabled in Settings to capture new copies.

## Clipboard history and privacy

Clipboard monitoring is **off by default**. Enable **Settings → Enable clipboard history**
to start the optional background monitor and add an XDG autostart entry for later sessions.
Only text is saved; images and other clipboard formats are ignored.

The local history is bounded to 80 entries and 12,000 characters per entry. Its database
is stored at:

```text
$XDG_STATE_HOME/vanta/clipboard.sqlite3
```

When `XDG_STATE_HOME` is not set, Vanta uses `~/.local/state/vanta/clipboard.sqlite3`.
Clipboard text can contain passwords or other sensitive data, so enable this feature only
when comfortable retaining copied text locally. Saved entries are only mixed into ordinary
search results while monitoring is enabled; `clip:` still lets you browse existing entries
after monitoring is turned off. Use **Settings → Clear clipboard history** to delete saved
entries. Turning monitoring off removes the autostart entry and the monitor exits after
noticing the preference change; it does not automatically erase existing history.

## Keyboard controls

| Key | Action |
| --- | --- |
| `Enter` | Launch the highlighted result, or copy a calculation or clipboard entry |
| `↑` / `↓` | Move the highlight between results |
| `Ctrl+B` | Add or remove the highlighted application from favorites |
| `Esc` | Clear the query; press again to close |
| `Ctrl+Q` | Close Vanta |

The first actionable result is highlighted automatically as you type, so Enter always has
a visible target. Click or use the arrow keys to choose another result.

Right-click an application to toggle its favorite status. Standard desktop-entry
actions are available in the application's context menu.

On GNOME, open **Settings → Enable global shortcut** in Vanta's menu once to register
`Ctrl+Alt+Space` as a system-wide shortcut. Other desktop environments can configure
a shortcut for the installed **Vanta** application from their Keyboard Shortcuts settings.

## Favorites, recent apps, and settings

Favorites, recent launches, appearance, and clipboard-monitoring preference are stored in:

```text
$XDG_CONFIG_HOME/vanta/settings.json
```

When `XDG_CONFIG_HOME` is not set, this defaults to `~/.config/vanta/settings.json`.
Settings versions 1 and 2 are migrated to version 3 while preserving existing favorites,
recent launches, and appearance preferences.

## Appearance and custom styling

Choose **Settings → Appearance** to select **Follow system**, **Dark**, **Black**, or
**Light**. Follow system reads the XDG Desktop Portal appearance preference when the portal
is available, and otherwise keeps the native Qt desktop palette. The current Qt highlight
color is used as Vanta's accent.

Choose **Settings → Edit custom style** to create and open:

```text
$XDG_CONFIG_HOME/vanta/style.qss
```

The file is only created when you first edit it. It uses **Qt Style Sheets (QSS)** to
style native Qt widgets; it is not a web page and does not load browser CSS or JavaScript.
Custom rules are layered over the active theme, and the palette follows the surface color
declared by `QFrame#surface` so text stays readable in either light or dark custom styles.
Use **Settings → Reload custom style** after saving changes.

## Third-party providers

Vanta discovers trusted Python packages that register an entry point in
`vanta.search_providers`. Provider authors can read [the provider API guide](docs/plugins.md).

Providers execute in the Vanta process and are **not sandboxed**. Install only providers
you trust. Provider search functions should return quickly because they run in the
launcher process.

## Fedora

A pip-installed PyQt5 wheel is sufficient on most systems. If you prefer the distribution
package, install `python3-qt5` and run Vanta with the matching system Python environment.

## Development

```bash
python -m pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
```

Search, XDG discovery, desktop-entry parsing, settings persistence and migration, calculator
safety, file search bounds, clipboard storage, provider loading, style loading, and
`Exec` expansion have unit tests. Clipboard daemon and GUI behavior should also be checked
in a real desktop session.

## Project structure

```text
vanta/
├── .github/workflows/tests.yml
├── docs/
│   └── plugins.md
├── share/applications/vanta.desktop
├── src/vanta/
│   ├── core/
│   │   ├── actions.py
│   │   ├── calculator.py
│   │   ├── clipboard.py
│   │   ├── discovery.py
│   │   ├── file_search.py
│   │   ├── launcher.py
│   │   ├── plugins.py
│   │   ├── search.py
│   │   ├── settings.py
│   │   ├── shortcuts.py
│   │   ├── state.py
│   │   └── xdg.py
│   └── ui/
│       ├── file_search_worker.py
│       ├── main_window.py
│       └── ...
└── tests/
```

Vanta is licensed under **GNU GPL-3.0-only**.
