# PaperDesk application icon

`paperdesk.svg` is the original vector master. The white P and ice-blue D
share their upper shoulder; the open lower return keeps the two forms distinct.
The midnight-blue tile uses transparent outer corners. No font or external
artwork is required.

- Tile: `#102D59`
- P: `#FFFFFF`
- D: `#92C9FF`
- PNG: 16, 20, 24, 32, 40, 48, 64, 128, 256, 512 and 1024 pixels.
- Windows ICO: 16 through 256 pixels from the same PNG resources.

Regenerate from the repository root using the existing development Python:

```powershell
.venv/Scripts/python.exe assets/generate_icons.py --contact-sheet .build/icon-contact-sheet.png
```

Runtime integration: construct `QApplication` before calling
`branding.application_icon()`. Set that icon on the application and use it for
windows as needed. `branding.asset_path(name)` resolves resources in the source
repository or in `sys._MEIPASS/assets` in a frozen bundle, independent of the
working directory. Bundle the SVG/PNG/ICO files under `assets`; use
`assets/paperdesk.ico` for the executable icon.

The PNG resources are loaded explicitly into `QIcon`: lazy file entries in the
current Qt runtime produced undersized images after consecutive DPI requests.
`source/tests_branding.py` exercises increasing and decreasing scale factors.
The contact sheet renders the real runtime icon on light/dark surfaces and at
100%, 125%, 150% and 200% scale; it is not a screenshot of the packaged app.
