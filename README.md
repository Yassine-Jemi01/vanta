# Vanta

A native Linux application launcher built with Python and PyQt5.

- Native Qt Widgets UI; no HTML, WebView, JavaScript, or browser runtime.
- No telemetry, analytics, automatic crash reports, or network requests.
- Local XDG `.desktop` discovery, fuzzy search, favorites, and recent apps.
- Optional local Qt Style Sheet (`~/.config/vanta/style.qss`).
- GNU GPL version 3 (GPL-3.0-only).

## Source archive

Download `vanta-0.2.0.zip` from this repository and extract it.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m vanta
```

For Fish, use `source .venv/bin/activate.fish`.

See the archive's README.md for keyboard shortcuts, configuration paths, and development tests.
