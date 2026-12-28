"""Flat scrollbars with independent arrow artwork and step-button hit areas."""
from PySide6.QtCore import QDir

from branding import asset_path


QDir.setSearchPaths('paperdeskScroll', [str(asset_path('scrollbars'))])

SCROLLBAR_STYLE = """
QScrollBar { background:#eeede9; border:0; }
QScrollBar:vertical { width:14px; margin:14px 0; }
QScrollBar:horizontal { height:14px; margin:0 14px; }
QScrollBar::handle { background:#c0c2bc; border-radius:4px; }
QScrollBar::handle:vertical { min-height:24px; margin:0 2px; }
QScrollBar::handle:horizontal { min-width:24px; margin:2px 0; }
QScrollBar::handle:hover { background:#a6aba4; }
QScrollBar::handle:pressed { background:#858e86; }
QScrollBar::sub-page, QScrollBar::add-page { background:transparent; }
QScrollBar::sub-line, QScrollBar::add-line { background:#eeede9; border:0; subcontrol-origin:margin; }
QScrollBar::sub-line:vertical { height:14px; subcontrol-position:top; }
QScrollBar::add-line:vertical { height:14px; subcontrol-position:bottom; }
QScrollBar::sub-line:horizontal { width:14px; subcontrol-position:left; }
QScrollBar::add-line:horizontal { width:14px; subcontrol-position:right; }
QScrollBar::up-arrow, QScrollBar::down-arrow, QScrollBar::left-arrow, QScrollBar::right-arrow {
    width:8px; height:8px;
}
QScrollBar::up-arrow { image:url(paperdeskScroll:up.png); }
QScrollBar::down-arrow { image:url(paperdeskScroll:down.png); }
QScrollBar::left-arrow { image:url(paperdeskScroll:left.png); }
QScrollBar::right-arrow { image:url(paperdeskScroll:right.png); }
"""
