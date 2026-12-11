# Vanta

Vanta is a native Linux application launcher built with **Python and PyQt5**.
It reads installed `.desktop` entries, searches locally, keeps a small
favorites/recent list, and launches applications without invoking a shell.

- Native Qt Widgets; no WebView, HTML, JavaScript, or browser runtime.
- No telemetry, analytics, crash reporting, network requests, or background
  services.
- Favorites and recent launches stay in the user's local XDG config directory.
- Application discovery follows XDG application directories.
- Search covers names, generic names, keywords, categories, comments, and
  `Exec` lines, with bounded typo correction and subsequence matching.
- Arithmetic expressions are evaluated locally in the search field; results can
  be copied with Enter using a restricted parser (no `eval` or shell execution).
- Recent launches and favorites gently influence result ordering.
- Standard `.desktop` launch actions are available from an application's
  right-click menu.
- Appearance can follow the desktop theme or be set to Dark or Light.
- User styling is supported with a local Qt Style Sheet (`.qss`).
- Licensed under the GNU General Public License version 3 (GPL-3.0-only).

## Requirements

- Linux desktop session
- Python 3.10+
- PyQt5 5.15+
- Regular applications launch directly from their desktop-entry `Exec` field
  to avoid an unnecessary launcher-process delay. D-Bus-activatable and
  terminal applications retain their desktop-integration launch path.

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

## Fedora

A pip-installed PyQt5 wheel is sufficient on most systems. If you prefer the
distribution package, install `python3-qt5` and run Vanta with the matching
system Python environment.

## Keyboard controls

| Key | Action |
| --- | --- |
| `Enter` | Launch selected application or copy a calculator result |
| `↑` / `↓` | Move through selectable entries |
| `Ctrl+B` | Add or remove selected application from favorites |
| `Esc` | Clear the query; press again to close |
| `Ctrl+Q` | Close Vanta |

Right-click an application to toggle its favorite status.

On GNOME, open **Settings → Enable global shortcut** in Vanta's menu once to
register `Ctrl+Alt+Space` as a system-wide shortcut. Other desktop environments
can configure a shortcut for the installed **Vanta** application from their
Keyboard Shortcuts settings.

## Calculator

Type an arithmetic expression directly into the search field:

- `25 * 4` → `100`
- `(12 + 8) / 4` → `5`
- `2 ** 10` → `1024`

Select the calculation result and press **Enter** to copy it to the clipboard.
The calculator supports basic real-number arithmetic, parentheses, and unary
`+` / `-`. It uses a restricted Python expression parser and does not execute
function calls, names, imports, or shell commands.

## Favorites and recent apps

Vanta stores favorite desktop IDs, recently launched desktop IDs, and the
appearance preference in:

```text
$XDG_CONFIG_HOME/vanta/settings.json
```

When `XDG_CONFIG_HOME` is not set, this defaults to `~/.config/vanta/settings.json`.
No application names, keystrokes, search queries, timing data, or network
events are collected. Version 1 settings are migrated automatically when
Vanta next saves its settings.

## Appearance and custom styling

Choose **Settings → Appearance** to select **Follow system**, **Dark**, or
**Light**. Follow system reads the XDG Desktop Portal appearance preference
when the portal is available, and otherwise keeps the native Qt desktop
palette. The current Qt highlight color is used as Vanta's accent.

Choose **Settings → Edit custom style** to create and open:

```text
$XDG_CONFIG_HOME/vanta/style.qss
```

The file is only created when you first edit it, so the built-in style can
keep improving until you opt in to customization.
The file uses **Qt Style Sheets (QSS)**, which style native Qt widgets; it is
not a web page and does not load HTML, CSS in a browser, or JavaScript.
Custom rules are layered over the active theme, so explicit user overrides
take precedence. The untouched starter template does not disable system colors.
Use **Settings → Reload style** after saving changes.

The default style is intentionally small. The surface, search field, list,
selection, menu, and footer can be customized. Example:

```css
QFrame#surface {
    background: #101116;
    border: 1px solid #323744;
    border-radius: 10px;
}

QLineEdit#searchInput {
    background: #0d0f14;
    color: #edf0f5;
    border: none;
    selection-background-color: #58698a;
}

QListView#results {
    background: transparent;
    color: #edf0f5;
}

QListView#results::item:selected {
    background: #28334a;
}
```

## Development

```bash
python -m pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
```

Search, XDG discovery, desktop-entry parsing, settings persistence, style
loading, and `Exec` expansion have unit tests. GUI behavior should also be
checked in a real desktop session.

## Project structure

```text
vanta/
├── .github/
│   └── workflows/
│       └── tests.yml
├── LICENSE
├── README.md
├── pyproject.toml
├── requirements.txt
├── share/
│   └── applications/
│       └── vanta.desktop
├── src/
│   └── vanta/
│       ├── __init__.py
│       ├── __main__.py
│       ├── app.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── discovery.py
│       │   ├── launcher.py
│       │   ├── models.py
│       │   ├── search.py
│       │   ├── settings.py
│       │   ├── shortcuts.py
│       │   ├── state.py
│       │   └── xdg.py
│       └── ui/
│           ├── __init__.py
│           ├── delegate.py
│           ├── icons.py
│           ├── loader.py
│           ├── main_window.py
│           └── style.py
└── tests/
    ├── conftest.py
    ├── test_discovery.py
    ├── test_launcher.py
    ├── test_search.py
    ├── test_settings.py
    ├── test_state.py
    ├── test_style.py
    └── test_xdg.py
```
