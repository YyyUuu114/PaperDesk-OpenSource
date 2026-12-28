"""PaperDesk application artwork, shared by source and frozen distributions.

Package the repository's assets directory as ``assets`` in the bundle. Call
``application_icon`` after constructing QApplication (as required by QPixmap).
"""
from pathlib import Path
import sys


ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256, 512, 1024)
TITLE_BAR_COLOR = '#3e4b58'
CLOSE_HOVER_COLOR = '#bc2531'


def asset_path(name: str) -> Path:
    """Return an absolute path to one bundled asset, independent of the cwd."""
    if not name or name in {'.', '..'} or '/' in name or '\\' in name or ':' in name:
        raise ValueError('Asset name must be a single filename')
    root = (Path(sys._MEIPASS) if getattr(sys, 'frozen', False)
            else Path(__file__).resolve().parents[1])
    return root / 'assets' / name


def application_icon():
    """Build a multi-resolution Qt icon without requiring an SVG image plugin."""
    from PySide6.QtGui import QIcon, QPixmap

    icon = QIcon()
    for size in ICON_SIZES:
        path = asset_path(f'paperdesk-{size}.png')
        if path.is_file():
            # Load raster entries before Qt selects a device-pixel ratio.
            # Lazy addFile entries in the shipped Qt can retain a previous
            # high-DPI request's ratio and select a smaller raster afterward.
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                icon.addPixmap(pixmap)
    if icon.isNull():
        icon = QIcon(str(asset_path('paperdesk.ico')))
    return icon
