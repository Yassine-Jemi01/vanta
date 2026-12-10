# Vanta

A native Linux application launcher built with Python and PyQt5.

- Native Qt Widgets interface. No HTML, WebView, JavaScript, or browser runtime.
- No telemetry, analytics, automatic crash reports, background reporting, or network requests.
- Local XDG `.desktop` discovery, fuzzy search, favorites, and recent apps.
- Optional local Qt Style Sheet at `~/.config/vanta/style.qss`.
- GNU GPL version 3, GPL-3.0-only.

## Source archive

The complete 0.2.0 source archive is distributed separately as `vanta-0.2.0.zip` with the project delivery. This repository currently serves as the public project home; the archive contains the complete source tree, license, and tests.

## Build and run

From the extracted archive:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m vanta
```

For Fish, activate with `source .venv/bin/activate.fish`.

See the archive's README.md for keyboard shortcuts, configuration paths, and development tests.
