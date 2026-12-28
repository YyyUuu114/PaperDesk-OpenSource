"""PaperDesk — a local, PowerPoint-style PDF workspace."""
from __future__ import annotations
import html
import json
import os
from pathlib import Path
import sys
import tempfile
import traceback
import time
from collections import OrderedDict
from dataclasses import dataclass, replace

import pymupdf as fitz
from PySide6.QtCore import Qt, Signal, QThread, QTimer, QSize, QRectF, QPointF, QPoint, QEvent, QBuffer, QIODevice, QSettings, QUrl
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QImage, QPixmap, QKeySequence, QGuiApplication, QTextCursor, QInputMethodEvent
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QToolButton, QTabWidget, QFrame, QFileDialog,
    QInputDialog, QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox,
    QComboBox, QCheckBox, QSplitter, QListWidget, QListWidgetItem,
    QDockWidget, QTextBrowser, QMenu, QProgressDialog, QSizePolicy, QScrollArea, QAbstractItemView,
)
from note_dialog import note_text
from engine import PDFEngine, PdfAccessError, SavePathError
from pdf_password_ui import choose_pdf_access
from ocr import OCRError, recognize_png
from ai_process_service import AiProcessService
from ai_ocr import AIOCRConfig, load_ocr_config, save_ocr_config
from ai_ocr_controller import AIOCRController
from ai_ocr_ui import edit_ocr_config
from ai_pricing import TokenRates, pricing_for_model
from ai_usage import CacheStats, estimate_request_cost, format_cache_stats, usage_summary
from ai_session import ReadingSession, PROVIDERS, MODEL_OPTIONS, MODEL_CAPABILITIES, planned_cost, billing_identity, estimate_input
from api_credentials import edit_api_key
from credential_store import delete_key, has_key
from xiaomi_local import get_session, shutdown_local
from ai_reading import (
    PAGE_EXPLANATION_MAX_OUTPUT_TOKENS, READING_SYSTEM, TRANSLATION_MAX_OUTPUT_TOKENS,
    format_page_explanation, format_translation, page_explanation_prompt, prepare_translation_messages,
)
from ai_reading_ui import TranslationPopup
from ai_math_view import AiMathBrowser, MAX_MESSAGE, MAX_TRANSCRIPT
from ai_output_panel import AiOutputPanel
from agent_sidebar import AgentSidebar, AddModelDialog
from wait_indicators import WaitIndicator, WaitingProgressDialog
from branding import TITLE_BAR_COLOR, application_icon
from canvas import PageView
from history_feedback import HistoryFeedback
from formula_controller import FormulaController
from formula_quick_edit import FormulaQuickEdit
from ocr_popup import OCRPopup
from ocr_region import render_region_png, validate_ocr_region
from page_thumbnails import PageList
from page_navigation import PageWheelNavigator
from sidebars import COMPACT_WIDTH, SidebarController, SidebarDock, SidebarPane
from ribbon_controls import RibbonButton, RibbonTabBar, SectionTabBar, attach_marker_menu, command_style, primary_style
from feedback_ui import install_tooltips, notify, confirm_at, choose_modal
from scrollbar_style import SCROLLBAR_STYLE
from ribbon_icons import configure_mode_button, ribbon_icon
from startup_ui import configure_interface_font
from version import VERSION
from render_service import RenderService
from text_geometry import PageTextGeometry, utf16_length
from text_format_bar import TextFormatBar
from text_style import DEFAULT as DEFAULT_TEXT_STYLE, normalize_runs, normalize_style
from window_chrome import WindowChrome
from component_integrity import ComponentIntegrity
from recovery_ui import RecoveryController, background, default_recovery_root


_DEFAULT_AI_BUDGET = .50


STYLE = """
QMainWindow, QWidget { color:#333b3c; }
QMainWindow { background:#e8e6e0; }
QMenuBar { background:#faf9f6; padding:4px; }
QTabWidget::pane { border:0; background:#faf9f6; }
QTabBar::tab { padding:5px 15px; background:transparent; color:#555d58; }
QTabBar::tab:hover { background:#efeee8; }
QTabBar::tab:selected { color:#333b3c; font-weight:500; }
QPushButton, QToolButton { padding:5px 9px; }
QLineEdit, QPlainTextEdit, QTextBrowser, QSpinBox, QDoubleSpinBox, QComboBox {
    background:#fffefa; border:1px solid #d9d8cf; border-radius:6px; padding:6px;
    selection-background-color:#d9e0d8; selection-color:#242e27;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextBrowser:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QComboBox:focus { border-color:#53625c; }
QLineEdit#documentSearch, QPlainTextEdit#selectedPageText {
    background:#f0efe9; border:1px solid #e5e3db; border-top-color:#d6d4cb;
    border-bottom-color:#fffefa; border-radius:9px;
}
QLineEdit#documentSearch:focus, QPlainTextEdit#selectedPageText:focus { border-color:#53625c; }
QPushButton#applySelection {
    background:#e1e4e0; color:#333b3c; border:1px solid transparent;
    border-radius:8px; font-weight:500;
}
QPushButton#applySelection:hover { background:#d8ddd7; }
QPushButton#applySelection:pressed { background:#cbd3ca; }
QPushButton#applySelection:focus { border-color:#53625c; }
QPushButton#applySelection:disabled { background:#efeee8; color:#827f77; }
QListWidget { background:#f3f1eb; border:0; outline:0; padding:8px; }
QListWidget::item { padding:8px; margin:3px; border:1px solid transparent; border-radius:7px; }
QListWidget::item:selected { background:#e1e4e0; color:#333b3c; }
QListWidget::item:focus { border-color:#53625c; }
QDockWidget { background:#faf9f6; }
QDockWidget::title { background:#f1efe9; padding:10px; font-weight:500; }
QStatusBar { background:#f1efe9; color:#545d57; }
QLabel#muted { color:#5c635d; font-size:12px; }
QLabel#heading { font-size:14px; font-weight:500; }
QSplitter::handle { background:#dedcd3; width:1px; }
QWidget#actionBar, QWidget#ribbonPage, QWidget#editorPanel { background:#faf9f6; }
QWidget#actionBar { border-bottom:1px solid #e3e1d9; }
"""
STYLE += SCROLLBAR_STYLE + """
QScrollBar, QScrollBar::sub-line, QScrollBar::add-line { background:#efeee8; }
QScrollBar::handle { background:#b9bdb4; }
QScrollBar::handle:hover { background:#a3aca1; }
QScrollBar::handle:pressed { background:#899789; }
"""
STYLE += command_style('QPushButton') + command_style('QToolButton')
STYLE += command_style('QAbstractButton[flatCommand="true"]')
STYLE += primary_style('QPushButton#primary')
STYLE += primary_style('QDialogButtonBox QPushButton:default')


def button(text, fn, primary=False, *, flat=False, icon=None):
    b = QPushButton(text)
    if primary:
        b.setObjectName('primary')
    if flat:
        b.setProperty('flatCommand', True)
    if icon:
        b.setIcon(ribbon_icon(icon))
        b.setIconSize(QSize(16, 16))
    b.clicked.connect(lambda _=False: fn())
    return b


def label(text, muted=False):
    w = QLabel(text)
    w.setWordWrap(True)
    if muted:
        w.setObjectName('muted')
    return w


def pixmap(pm):
    fmt = QImage.Format.Format_RGBA8888 if pm.alpha else QImage.Format.Format_RGB888
    return QPixmap.fromImage(QImage(pm.samples, pm.width, pm.height, pm.stride, fmt).copy())


def has_math_risk(spans):
    """Flag extracted text that cannot safely represent the original glyphs.

    Some Office PDFs contain correct embedded mathematical glyphs but broken
    ToUnicode maps. MuPDF may then return unrelated Syriac/Hangul characters
    rather than U+FFFD, so checking the text alone is insufficient.
    """
    font_tokens = ('math', 'symbol', 'wingdings', 'dingbat', 'cmsy', 'cmmi',
                   'cmex', 'msam', 'msbm', 'stix')
    for span in spans:
        if span.get('recovered_math') or any(token in span.get('font', '').lower() for token in font_tokens):
            return True
        text = span.get('text', '')
        if any(ord(c) == 0xFFFD or 0xE000 <= ord(c) <= 0xF8FF or
               0xF0000 <= ord(c) <= 0x10FFFD or 0xD800 <= ord(c) <= 0xDFFF
               for c in text):
            return True
        if span.get('flags', 0) & 1:  # Superscript formatting is not plain text.
            return True
        # This combination commonly exposes fallback glyph IDs from malformed
        # math encodings. Ordinary Arabic/Chinese/English text is not flagged.
        suspicious = any(0x0700 <= ord(c) <= 0x08FF for c in text)
        latin_or_hangul = any('A' <= c <= 'Z' or 'a' <= c <= 'z' or
                              0xAC00 <= ord(c) <= 0xD7AF for c in text)
        if suspicious and latin_or_hangul:
            return True
    return False


def selection_rectangles(page, bounds, payload):
    """Map the editor's UTF-16 selection back to glyph rectangles, not words."""
    paragraph=payload.get('paragraph','')
    selected=payload.get('text','')
    encoded=paragraph.encode('utf-16-le')
    start=len(encoded[:payload.get('start',0)*2].decode('utf-16-le',errors='ignore'))
    end=len(encoded[:payload.get('end',0)*2].decode('utf-16-le',errors='ignore'))
    clean=lambda s:''.join(c for c in s if not c.isspace())
    glyphs=[]
    line_id=0
    for block in page.get_text('rawdict',clip=bounds)['blocks']:
        for line in block.get('lines',[]):
            line_id+=1
            for span in line['spans']:
                for ch in span['chars']:
                    if not ch['c'].isspace():
                        glyphs.append((ch['c'],fitz.Rect(ch['bbox']),line_id))
    whole=''.join(c for c,_,_ in glyphs)
    base=whole.find(clean(paragraph))
    if base<0 or start>=end or clean(paragraph[start:end])!=clean(selected):
        hits=page.search_for(selected,clip=bounds)
        return hits if len(hits)==1 else []
    lo=base+len(clean(paragraph[:start]))
    hi=base+len(clean(paragraph[:end]))
    grouped={}
    for _,rect,line in glyphs[lo:hi]:
        grouped[line]=(grouped[line]|rect) if line in grouped else rect
    return list(grouped.values())


class Worker(QThread):
    progress = Signal(int, str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.cancelled = False
        self.result_value = None
        self.error_text = None
        self.error_usage_unknown = False
        self.on_done = None

    def run(self):
        try:
            self.result_value = self.fn(self)
        except Exception as e:
            self.error_text = ('内存不足，任务已停止；请关闭占用较大的程序后重试。'
                               if isinstance(e, MemoryError) else str(e) or type(e).__name__)
            self.error_usage_unknown = getattr(e,'usage_unknown',False)


@dataclass(frozen=True)
class RegionOCRRequest:
    epoch: int
    document: fitz.Document
    revision: int
    page: int
    bounds: tuple[float, float, float, float]
    clip: tuple[float, float, float, float]
    snapshot: bytes
    image_edge: int


class MainWindow(QMainWindow):
    _WRITE_COMMANDS = {
        'file_save', 'file_save_as', 'file_save_copy', 'undo', 'redo', 'show_edit', 'edit_panel',
        'insert_image', 'insert_formula', 'edit_formula', 'marker', 'highlight_text', 'note',
        'page_up', 'page_down', 'page_delete', 'page_merge', 'page_blank', 'section', 'rotate',
        'extract', 'ocr_windows', 'ocr_xiaomi',
    }
    _COPY_COMMANDS = {'export_text', 'parallel_read', 'show_ai', 'ai_panel'}
    _WRITE_SHORTCUTS = {'Ctrl+S', 'Ctrl+Shift+S', 'Ctrl+Shift+N', 'Ctrl+Z', 'Ctrl+Y'}

    @property
    def selection(self):
        return self._selection

    @selection.setter
    def selection(self, value):
        self._selection = value
        if hasattr(self, 'convert_formula_button'):
            self.convert_formula_button.setVisible(bool(value and value.get('formula_ocr')))
        if hasattr(self, 'image_selection_button'):
            selecting_image = bool(value and value.get('kind') == 'image')
            self.text_edit.setVisible(not selecting_image)
            self.apply_selection_button.setVisible(not selecting_image)
            self.delete_note_button.setVisible(not selecting_image)
            primary_name = 'primary' if selecting_image else ''
            if self.image_selection_button.objectName() != primary_name:
                self.image_selection_button.setObjectName(primary_name)
                self.image_selection_button.setProperty('flatCommand', not selecting_image)
                style = self.image_selection_button.style()
                style.unpolish(self.image_selection_button)
                style.polish(self.image_selection_button)
                self.image_selection_button.update()

    def __init__(self, recovery_root=None):
        super().__init__()
        self.recovery = None
        self.integrity = ComponentIntegrity.from_executable(expected_version=VERSION)
        self._integrity_job = None
        self.engine = PDFEngine()
        self.index = 0
        self.selection = None
        self.inline_context = None
        self._text_box_target = None
        self._image_object_target = None
        self._image_selection_mark = None
        self._text_geometry_cache = None
        self._last_selected_text = ""
        self.ocr_lines = {}
        self._text_defaults_override = {}
        self._page_text_style = DEFAULT_TEXT_STYLE
        self._text_profile_pending = None
        self._text_profile_failed = set()
        self._text_profile_timer = QTimer(self)
        self._text_profile_timer.setSingleShot(True)
        self._text_profile_timer.setInterval(150)
        self._text_profile_timer.timeout.connect(self._request_page_text_profile)
        self._view_rotation = None
        self._view_source_identity = None
        self._pending_image_activation = None
        self._sidebar_style_delta = {}
        self.worker = None
        self.busy = False
        self.progress_dialog = None
        self._close_after_ocr = False
        self._base_mode = 'select'
        self._region_epoch = 0
        self._pending_region = None
        self._active_region = None
        self._cloud_region = None
        self.ocr_config = load_ocr_config()
        self._local_ocr_worker = None
        self._local_ocr_session = None
        self._local_ocr_warm_requested = False
        self._local_ocr_reset = False
        self._local_ocr_closing = False
        self._local_ocr_used = False
        self._local_ocr_cancel_worker = None
        self._local_ocr_cancel_epoch = None
        self._ai_request_context = None
        self._ai_pending_billing = None
        self.ai_busy = False
        self._ai_active = None
        self._ai_epoch = 0
        self._render_source = None
        self.ai_service = AiProcessService(self)
        self.ai_service.prepared.connect(self._ai_prepared)
        self.ai_service.settled.connect(self._ai_settled)
        self.ai_service.stateChanged.connect(self._ai_state_changed)
        self._ai_timer = QTimer(self)
        self._ai_timer.setInterval(250)
        self._ai_timer.timeout.connect(self._refresh_ai_progress)
        self._ai_closing = False
        self._ai_close_retry = QTimer(self)
        self._ai_close_retry.setSingleShot(True)
        self._ai_close_retry.timeout.connect(self.close)
        self.reading_session = ReadingSession()
        self.ai_accounts = {}
        self.ai_rate_overrides = {}
        self.ai_provider_index = 0
        self.ai_ledger = {}
        self.ai_cache_stats = {}
        self.ai_ocr = AIOCRController(self, account=self._ai_account,
                                     check_budget=self._check_ocr_budget)
        self.ai_ocr.stateChanged.connect(self._cloud_ocr_state_changed)
        self.ai_ocr.settled.connect(self._cloud_ocr_settled)
        self.search_hits = []
        self.search_pos = -1
        self.renderer = RenderService(self)
        self._presentation = None
        self._render_revision = None
        self._render_files = tempfile.TemporaryDirectory(prefix='PaperDesk-preview-')
        self._thumb_cache = OrderedDict()
        self._thumb_versions = {}
        self._thumb_document = None
        self._thumb_requested = set()
        self._thumb_epoch = 0
        self.setWindowTitle('PaperDesk')
        if QApplication.windowIcon().isNull():
            self.setWindowIcon(application_icon())
        self.resize(1440, 810)
        self.setMinimumSize(420, 300)
        self._compact_workspace = False
        self._short_window = False
        self._small_tabs = False
        self.setAcceptDrops(True)
        self.formulas = FormulaController(self)
        self.build_ui()
        from parallel_workspace import ParallelWorkspace
        self.parallel = ParallelWorkspace(self, self.parallel_reader)
        install_tooltips(self)
        self._page_selection_epoch = 0
        self.pages.itemSelectionChanged.connect(self._page_selection_changed)
        self.shortcuts()
        self._set_tool_mode('select')
        self.ribbon.currentChanged.connect(self._ribbon_changed)
        self.thumb_timer = QTimer(self)
        self.thumb_timer.setSingleShot(True)
        self.thumb_timer.timeout.connect(self.render_thumbnails)
        self.pages.verticalScrollBar().valueChanged.connect(self.schedule_thumbnails)
        self.pages.viewportChanged.connect(self.schedule_thumbnails)
        self.renderer.failed.connect(self._preview_error)
        QApplication.instance().aboutToQuit.connect(self.renderer.shutdown)
        QApplication.instance().aboutToQuit.connect(self.ai_service.shutdown)
        QApplication.instance().aboutToQuit.connect(self.ai_ocr.shutdown)
        self.refresh()
        self.wheel_navigation = PageWheelNavigator(self)
        from continuous_navigation import ContinuousNavigation
        self.view.continuous = ContinuousNavigation(self)
        self._link_page_key = None
        self._page_links = ()
        self.view.link_at = self._pdf_link_at
        self.view.linkActivated.connect(self._follow_pdf_link)
        self.view.continuous.previewReady.connect(self.parallel.source_preview)
        self.view.continuous.modeChanged.connect(self.parallel_reader.set_continuous)
        self.continuous_button.clicked.connect(self.view.continuous.toggle)
        if recovery_root is not None:
            self.recovery = RecoveryController(self, recovery_root)

    def build_ui(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.top_chrome = QWidget()
        self.top_chrome.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        top_layout = QVBoxLayout(self.top_chrome)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(0)
        header = self.header_bar = QWidget()
        header.setStyleSheet(f'background:{TITLE_BAR_COLOR}; color:#faf9f6;')
        h = QHBoxLayout(header)
        h.setContentsMargins(16, 0, 0, 0)
        self.header_logo = QLabel()
        self.header_logo.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.header_logo.setPixmap(self.windowIcon().pixmap(QSize(24, 24), self.devicePixelRatioF()))
        h.addWidget(self.header_logo)
        title = QLabel(f'PaperDesk {VERSION}')
        title.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        title.setStyleSheet('font-size:16px; font-weight:500; color:#faf9f6;')
        h.addWidget(title)
        self.doc_label = QLabel()
        self.doc_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.doc_label.setStyleSheet('color:#e3e7ea;')
        self.doc_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        h.addSpacing(22)
        h.addWidget(self.doc_label, 1)
        self.window_chrome = WindowChrome(self, header)
        h.addWidget(self.window_chrome.controls)
        top_layout.addWidget(header)
        self.ribbon = QTabWidget()
        self.ribbon.setTabBar(RibbonTabBar(self.ribbon))
        self._tab_style = self.ribbon.tabBar().styleSheet()
        self.ribbon.setFixedHeight(72)
        top_layout.addWidget(self.ribbon)
        self.add_ribbon('开始', [
            ('文件', [('file_open', self.open_file), ('file_new', self.new_file), ('file_save', self.save_file), ('file_save_as',self.save_as), ('file_save_copy',self.save_copy)]),
            ('历史', [('undo', self.undo_action), ('redo', self.redo_action)]),
            ('视图', [('view_fit', lambda: self.view.fit_page()), ('view_zoom_in', lambda: self.view.zoom(1.25)), ('view_zoom_out', lambda: self.view.zoom(.8))]),
            ('侧边栏', [('show_edit', lambda: self.show_panel(0)), ('show_ai', lambda: self.show_panel(1))]),
        ])
        self.mode_buttons = {}
        self.add_ribbon('编辑与批注', [
            ('内容', [('insert_image', lambda: self.mode('image'), 'image')]),
            ('公式', [('insert_formula', lambda: self.formulas.activate(), 'formula'),
                     ('edit_formula', lambda: self.formulas.activate(region=True), 'formula_region')]),
            ('标注', [('marker', lambda: self.mode('highlight'), 'highlight'), ('highlight_text', lambda: self.mode('highlight_text'), 'highlight_text'), ('note', lambda: self.mode('note'), 'note')]),
            ('查看', [('edit_panel', lambda: self.show_panel(0))]),
        ])
        self.add_ribbon('页面与分节', [
            ('页面顺序', [('page_up', lambda: self.move_page(-1)), ('page_down', lambda: self.move_page(1)), ('page_delete', self.delete_selected)]),
            ('插入', [('page_merge', self.merge_files), ('page_blank', self.blank_page)]),
            ('组织', [('section', self.section), ('rotate', self.rotate_selected), ('extract', self.extract_pages)]),
        ])
        self.add_ribbon('识别与阅读', [
            ('文字识别', [('ocr_windows', self.start_ocr), ('ocr_xiaomi', self.open_region_ocr),
                         ('ocr_config', self.configure_ocr),
                         ('export_text', self.export_text)]),
            ('辅助阅读', [('parallel_read', self.toggle_parallel_reader), ('ai_panel', lambda: self.show_panel(1))]),
        ])
        self.add_ribbon('软件', [('版本与维护',[('update',self.show_updates),
            ('verify_install', self.check_installation), ('recovery', self.show_recovery)])])
        self.add_ribbon('视图与放映', [
            ('窗口', [('view_fullscreen', self.toggle_fullscreen)]),
            ('放映', [('present_first', lambda: self.start_presentation(from_start=True)),
                      ('present_current', self.start_presentation)]),
        ])
        self.fullscreen_button = self.ribbon.findChild(RibbonButton, 'ribbon_view_fullscreen')
        self.parallel_button = self.ribbon.findChild(RibbonButton, 'ribbon_parallel_read')
        self.parallel_button.setCheckable(True)
        self.fullscreen_button.setCheckable(True)
        search = self.action_bar = QWidget()
        search.setObjectName('actionBar')
        sh = QHBoxLayout(search)
        sh.setContentsMargins(12, 3, 12, 3)
        self.base_mode_buttons = {}
        for mode in ('pan', 'select', 'region_select'):
            control = button('', lambda name=mode: self.set_base_mode(name))
            configure_mode_button(control, mode)
            self.base_mode_buttons[mode] = control
            sh.addWidget(control)
        self.mode_buttons.update(self.base_mode_buttons)
        text_button = RibbonButton('insert_text', lambda: self.mode('text'), temporary=True)
        text_button.setToolTip('文本框')
        text_button.setAccessibleName('文本框')
        text_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        text_button.setFixedSize(32, 30)
        self.mode_buttons['text'] = text_button
        sh.addWidget(text_button)
        self.mode_label = label('')
        self.mode_label.setWordWrap(False)
        self.mode_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        sh.addWidget(self.mode_label, 1)
        self.exit_tool_button = button('取消', self.escape_action, flat=True)
        sh.addWidget(self.exit_tool_button)
        self.text_format = TextFormatBar(font_families=self.engine.available_font_families())
        self.text_format.styleChanged.connect(self.update_inline_style)
        self._show_text_format(self._new_text_style())
        sh.addWidget(self.text_format)
        self.search = QLineEdit()
        self.search.setObjectName('documentSearch')
        self.search.setPlaceholderText('搜索文档')
        self.search.setMaximumWidth(260)
        self.search.setMinimumWidth(112)
        self.search.returnPressed.connect(self.find_next)
        sh.addWidget(self.search)
        self.search_count = QLabel()
        self.search_count.setAccessibleName('搜索匹配序号')
        self.search_count.hide()
        self.search.textChanged.connect(self.search_count.hide)
        sh.addWidget(self.search_count)
        sh.addWidget(button('查找下一处', self.find_next, flat=True))
        self.ribbon_toggle = QToolButton()
        self.ribbon_toggle.setAutoRaise(True)
        self.ribbon_toggle.setCheckable(True)
        self.ribbon_toggle.setFixedSize(28, 28)
        self.ribbon_toggle.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.ribbon_toggle.setProperty('flatCommand', True)
        self.ribbon_toggle.setStyleSheet('QToolButton {padding:2px;}')
        self.ribbon_toggle.toggled.connect(self._set_ribbon_collapsed)
        self._set_ribbon_collapsed(False)
        self.action_scroll = self._scroll_panel(search)
        self.action_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.action_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.action_scroll.viewport().setStyleSheet('background:#faf9f6;')
        self.action_scroll.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        sh.setContentsMargins(12, 3, 0, 3)
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 12, 0)
        actions.addWidget(self.action_scroll, 1)
        actions.addWidget(self.ribbon_toggle)
        top_layout.addLayout(actions)
        splitter = self.workspace_splitter = QSplitter()
        splitter.setChildrenCollapsible(False)
        self.pages = PageList()
        self.pages.currentRowChanged.connect(self.goto_page)
        self.pages.apply_order = self._apply_thumbnail_order
        self.view = PageView()
        self.history_feedback = HistoryFeedback(self.view)
        self.ocr_popup = OCRPopup(self.view)
        self.ocr_popup.cancelRequested.connect(self.cancel_region_ocr)
        self.ocr_popup.closeRequested.connect(self.view.clear_region_selection)
        self.ocr_popup.retryRequested.connect(self.start_region_ocr)
        self.ocr_popup.settingsRequested.connect(self.configure_ocr)
        self.ocr_popup.copyRequested.connect(lambda _: self.status.setText('已复制选区结果。'))
        self.ocr_popup.exportRequested.connect(self.export_region_ocr)
        self.view.installEventFilter(self)
        self.view.picked.connect(self.pick)
        self.view.imageChoiceRequested.connect(self.choose_image_at)
        self.view.textBoxClicked.connect(self.text_box_clicked)
        self.view.region.connect(self.draw_region)
        self.view.regionSelected.connect(self._region_changed)
        self.view.regionAction.connect(self._apply_region_action)
        self.view.tagLocationAction.connect(self._agent_location_action)
        self.view.strokeFinished.connect(self.draw_stroke)
        self.view.markerRectDrawn.connect(self._draw_marker_rect)
        self.view.inlineCommit.connect(lambda payload: self.commit_inline())
        self.view.inlineStyleChanged.connect(self._show_text_format)
        self.view.inlineCancel.connect(self.escape_action)
        self.view.outsideClick.connect(self.commit_inline)
        self.view.selectionAction.connect(self.selection_action)
        self.view.originalSelectionChanged.connect(self.original_selection_changed)
        self.view.originalSelectionAction.connect(self.selection_action)
        self.view.originalEditRequested.connect(self.edit_original_selection)
        self.view.originalSelectionCancelled.connect(self.escape_action)
        self.view.originalTextBoxTransformed.connect(self.transform_selected_text_box)
        self.view.imagePasteRequested.connect(self.insert_clipboard_image)
        self.view.imageObjectTransformed.connect(self.transform_selected_image)
        self.view.imageSelectionCancelled.connect(self._clear_image_target)
        self.view.objectDeleteRequested.connect(self.delete_canvas_object)
        self.view.renderFailed.connect(self._preview_error)
        self.view.renderFinished.connect(self._text_profile_timer.start)
        self.view.renderBusy.connect(lambda busy: self._text_profile_timer.stop() if busy else None)
        self.view.renderFinished.connect(self._activate_pending_image)
        self.empty = QLabel('打开或拖入 PDF')
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setStyleSheet('font-size:16px; color:#5d645d; background:#e8e6e0;')
        from PySide6.QtWidgets import QStackedWidget
        self.center = QStackedWidget()
        self.center.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.center.addWidget(self.empty)
        from parallel_reader import ParallelReader
        self.parallel_reader = ParallelReader(self.view, self.center, page_count=lambda: self.engine.page_count)
        self.center.addWidget(self.parallel_reader)
        pages_content = QWidget()
        pages_layout = QVBoxLayout(pages_content)
        pages_layout.setContentsMargins(0, 0, 0, 0)
        pages_layout.setSpacing(0)
        pages_title = QLabel('页面')
        pages_title.setStyleSheet('padding:8px 10px; background:#f3f1eb; color:#555d58; font-weight:500;')
        pages_header = QHBoxLayout()
        pages_header.setContentsMargins(0, 0, 4, 0)
        pages_header.addWidget(pages_title, 1)
        self.add_page_button = QToolButton()
        self.add_page_button.setProperty('flatCommand', True)
        self.add_page_button.setText('＋')
        self.add_page_button.setAccessibleName('新建空白页')
        self.add_page_button.setToolTip('在当前页后新建空白页 · Ctrl+Shift+N')
        self.add_page_button.setFixedSize(28, 28)
        self.add_page_button.clicked.connect(self.blank_page)
        pages_header.addWidget(self.add_page_button)
        pages_layout.addLayout(pages_header)
        pages_layout.addWidget(self.pages, 1)
        self.left_sidebar_pane = SidebarPane(pages_content, 'left')
        self.left_sidebar_button = self.left_sidebar_pane.toggle_button
        splitter.addWidget(self.left_sidebar_pane)
        splitter.addWidget(self.center)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([224, 950])
        layout.addWidget(splitter, 1)
        self.setCentralWidget(root)
        self.setMenuWidget(self.top_chrome)
        attach_marker_menu(self.mode_buttons['highlight'], self._choose_marker_shape)
        self.dock = SidebarDock('内容与阅读', self)
        self.panel = QTabWidget()
        self.panel.setTabBar(SectionTabBar(self.panel))
        self.editor_panel_scroll = self._scroll_panel(self.editor_panel())
        self.ai_panel_scroll = self._scroll_panel(self.ai_panel())
        self.ai_panel_scroll.setObjectName('aiPanelScroll')
        self.ai_panel_scroll.viewport().setObjectName('aiPanelViewport')
        self.ai_panel_scroll.setStyleSheet('''
            QScrollArea#aiPanelScroll, QWidget#aiPanelViewport { background:#faf9f6; }
        ''')
        self.panel.addTab(self.editor_panel_scroll, '编辑')
        self.panel.addTab(self.ai_panel_scroll, 'AI 助手')
        self.panel.currentChanged.connect(self._reading_panel_changed)
        panel_content = QWidget()
        panel_layout = QVBoxLayout(panel_content)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)
        panel_layout.addWidget(self.panel, 1)
        self.right_sidebar_pane = SidebarPane(panel_content, 'right')
        self.right_sidebar_button = self.right_sidebar_pane.toggle_button
        self.dock.setWidget(self.right_sidebar_pane)
        self.text_edit.textChanged.connect(self.sidebar_text_changed)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
        self.left_sidebar = SidebarController(self.left_sidebar_pane, splitter=splitter, parent=self)
        self.right_sidebar = SidebarController(self.right_sidebar_pane, dock=self.dock, window=self,
                                                minimum=290, maximum=420, default=350, parent=self)
        self.right_sidebar.expandedChanged.connect(self._agent_sidebar_expanded)
        self.left_sidebar.opening.connect(lambda: self._make_sidebar_room(self.right_sidebar))
        self.right_sidebar.opening.connect(lambda: self._make_sidebar_room(self.left_sidebar))
        for sidebar in (self.left_sidebar, self.right_sidebar):
            sidebar.animationActiveChanged.connect(self._sidebar_animation_changed)
        self.status = QLabel('就绪')
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.statusBar().addWidget(self.status, 1)
        self.ocr_warm_indicator = WaitIndicator(self)
        self.ocr_warm_indicator.setFixedWidth(300)
        self.ocr_warm_indicator.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.statusBar().addPermanentWidget(self.ocr_warm_indicator)
        self.ocr_warm_cancel = button('取消 OCR', self.cancel_region_ocr)
        self.ocr_warm_cancel.hide()
        self.statusBar().addPermanentWidget(self.ocr_warm_cancel)
        self.render_status = QLabel('')
        self.statusBar().addPermanentWidget(self.render_status)
        self.view.renderBusy.connect(lambda busy:self.render_status.setText('正在绘制页面…' if busy else ''))
        self.counter = QLabel('0 / 0')
        self.continuous_button = QPushButton('连续滚动')
        self.continuous_button.setProperty('flatCommand', True)
        self.continuous_button.setCheckable(True)
        self.continuous_button.setChecked(True)
        self.statusBar().addPermanentWidget(self.continuous_button)
        self.statusBar().addPermanentWidget(button('‹', lambda: self.pages.setCurrentRow(max(0, self.index - 1)), flat=True))
        self.statusBar().addPermanentWidget(self.counter)
        self.statusBar().addPermanentWidget(button('›', lambda: self.pages.setCurrentRow(min(self.engine.page_count - 1, self.index + 1)), flat=True))

    def _make_sidebar_room(self, other):
        if self._compact_workspace and (other.expanded or other.animating):
            other.settle(False)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, 'right_sidebar'):
            return
        width = event.size().width()
        compact = width < (COMPACT_WIDTH + 40 if self._compact_workspace else COMPACT_WIDTH)
        if compact != self._compact_workspace:
            self._compact_workspace = compact
            self.left_sidebar.set_compact(compact)
            self.right_sidebar.set_compact(compact)
        # A compact launch on a small display still needs its commands.
        # Auto-fold only when an existing workspace shrinks into a short zone.
        short = (not self.isFullScreen() and event.size().height() < (420 if self._short_window else 390)
                 and (self._short_window or event.oldSize().height() >= 390))
        if short != self._short_window:
            self._short_window = short
            if short:
                self._wide_ribbon_collapsed = self.ribbon_toggle.isChecked()
                self.ribbon_toggle.setChecked(True)
            else:
                self.ribbon_toggle.setChecked(self._wide_ribbon_collapsed)
        if (width < 540) != self._small_tabs:
            self._small_tabs = width < 540
            padding = 'QTabBar::tab { padding:5px 6px; }' if self._small_tabs else ''
            self.ribbon.tabBar().setStyleSheet(self._tab_style + padding)
        extent = self.action_scroll.horizontalScrollBar().sizeHint().height()
        self.ribbon.setFixedHeight(72 + (extent if width < 1040 else 0))
        toolbar = self.action_bar.sizeHint().height()
        self.action_scroll.setFixedHeight(toolbar + (extent if width < 960 else 0))
        self.render_status.setVisible(width >= 690)
        self.ocr_warm_indicator.setFixedWidth(max(126, min(300, width - 310)))

    def nativeEvent(self, event_type, message):
        if self.recovery is not None:
            handled, result = self.recovery.native_event(event_type, message)
            if handled:
                return True, result
        chrome = getattr(self, 'window_chrome', None)
        if chrome is not None:
            handled, result = chrome.native_event(event_type, message)
            if handled:
                return True, result
        return super().nativeEvent(event_type, message)

    def _sidebar_animation_changed(self, *_):
        active = self.left_sidebar.animating or self.right_sidebar.animating
        setter = getattr(self.view, 'set_layout_animation_active', None)
        if setter is not None:
            setter(active)

    def event(self, event):
        result = super().event(event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, 'fullscreen_button'):
            fullscreen = self.isFullScreen()
            self.header_bar.setVisible(not fullscreen)
            application = QApplication.instance()
            if fullscreen:
                application.installEventFilter(self)
            else:
                application.removeEventFilter(self)
            self.fullscreen_button.setChecked(fullscreen)
            title = '退出编辑全屏' if fullscreen else '编辑全屏'
            self.fullscreen_button.setText('退出全屏' if fullscreen else '编辑全屏')
            self.fullscreen_button.setToolTip(title + ' (F11)')
            self.fullscreen_button.setAccessibleName(title)
        if event.type()==QEvent.Type.DevicePixelRatioChange and hasattr(self,'thumb_timer'):
            # Moving to a different-DPI monitor must not clear the edit draft.
            self.header_logo.setPixmap(self.windowIcon().pixmap(QSize(24, 24), self.devicePixelRatioF()))
            self.invalidate_thumbnails()
            self.schedule_thumbnails()
        return result

    def eventFilter(self, watched, event):
        if (event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress)
                and event.key() == Qt.Key.Key_Escape and self.isFullScreen()
                and self._presentation is None and QApplication.activeWindow() is self
                and QApplication.activePopupWidget() is None):
            event.accept()
            if event.type() == QEvent.Type.KeyPress:
                if not self.pages.cancel_drag():
                    self.toggle_fullscreen()
            return True
        if (watched is getattr(self, 'view', None) and event.type() == QEvent.Type.KeyPress
                and event.key() == Qt.Key.Key_Escape and self.view.mode in ('pan', 'region', 'region_select')):
            self.escape_action()
            return True
        if (watched is getattr(self, 'view', None) and self.engine.read_only
                and event.type() == QEvent.Type.KeyPress and event.matches(QKeySequence.StandardKey.Paste)):
            event.accept()
            return True
        return super().eventFilter(watched, event)

    @staticmethod
    def _scroll_panel(content):
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        return scroll

    def add_ribbon(self, name, groups):
        page = QWidget()
        page.setObjectName('ribbonPage')
        row = QHBoxLayout(page)
        row.setContentsMargins(12, 3, 12, 3)
        row.setSpacing(8)
        for index, (caption, entries) in enumerate(groups):
            if index:
                line = QFrame()
                line.setFixedSize(1, 14)
                line.setStyleSheet('background:#e1ded5; border:0;')
                row.addWidget(line, 0, Qt.AlignmentFlag.AlignVCenter)
            group = QWidget()
            group.setAccessibleName(caption)
            r = QHBoxLayout(group)
            r.setContentsMargins(0, 0, 0, 0)
            r.setSpacing(2)
            for entry in entries:
                command_id, fn = entry[:2]
                control = RibbonButton(command_id, fn, temporary=len(entry) == 3)
                if len(entry) == 3:
                    self.mode_buttons[entry[2]] = control
                r.addWidget(control)
            row.addWidget(group, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch()
        scroll = QScrollArea()
        scroll.setObjectName('ribbonScroll')
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(page)
        self.ribbon.addTab(scroll, name)

    def editor_panel(self):
        w = QWidget()
        w.setObjectName('editorPanel')
        w.setStyleSheet('''
            QWidget#editorPanel QPushButton { padding:4px 6px; }
            QWidget#editorPanel QDoubleSpinBox { padding:4px; }
        ''')
        v = QVBoxLayout(w)
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(6)
        self.selection_label = label('', True)
        v.addWidget(self.selection_label)
        self.convert_formula_button = button('一键转换公式', lambda: self.formulas.convert_selection(),
                                             flat=True, icon='formula')
        self.convert_formula_button.setToolTip('用 AI OCR 识别原图并编辑 LaTeX')
        self.convert_formula_button.hide()
        v.addWidget(self.convert_formula_button)
        self.text_edit = QPlainTextEdit()
        self.text_edit.setObjectName('selectedPageText')
        display_font = self.text_edit.font()
        display_font.setFamilies(list(dict.fromkeys((*display_font.families(), 'Cambria Math', 'Segoe UI Symbol'))))
        self.text_edit.setFont(display_font)
        self.text_edit.setAccessibleName('页面文字与批注')
        self.text_edit.setMinimumHeight(156)
        self.text_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.text_edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        v.addWidget(self.text_edit, 1)
        self.apply_selection_button = button('应用文字 / 批注', self.apply_selection)
        self.apply_selection_button.setObjectName('applySelection')
        v.addWidget(self.apply_selection_button)
        secondary_actions = QHBoxLayout()
        secondary_actions.setSpacing(6)
        self.image_selection_button = button('替换图片', self.replace_selected_image, flat=True, icon='image')
        self.delete_note_button = button('删除批注', self.delete_annotation, flat=True, icon='delete')
        secondary_actions.addWidget(self.image_selection_button, 1)
        secondary_actions.addWidget(self.delete_note_button, 1)
        v.addLayout(secondary_actions)
        self.formula_quick_edit = FormulaQuickEdit(self.formulas)
        v.addWidget(self.formula_quick_edit)
        self.formulas.quickSessionStarted.connect(self._show_formula_sidebar)
        self.formulas.quickFocusRequested.connect(self._show_formula_sidebar)
        v.addSpacing(2)
        v.addWidget(label('OCR 结果', False))
        self.ocr_python = self.ocr_config.python_path
        self.ocr_model_path = self.ocr_config.model_path
        self.ocr_image_edge = self.ocr_config.image_edge
        ocr_actions = QHBoxLayout()
        self.windows_ocr_btn = button('Windows OCR', self.start_ocr, flat=True, icon='ocr')
        self.windows_ocr_btn.setToolTip('识别当前页或全部页面的文字和位置')
        ocr_actions.addWidget(self.windows_ocr_btn, 1)
        ocr_actions.addWidget(button('AI OCR 配置', self.configure_ocr, flat=True))
        v.addLayout(ocr_actions)
        self.ocr_list = QListWidget()
        self.ocr_list.setObjectName('ocrResults')
        self.ocr_list.setStyleSheet('''
            QListWidget#ocrResults { padding:0; }
            QListWidget#ocrResults::item { margin:0; padding:3px 6px; }
        ''')
        self.ocr_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.ocr_list.hide()
        self.ocr_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.ocr_list.itemClicked.connect(self.pick_ocr)
        v.addWidget(self.ocr_list)
        self.ocr_layer_btn = button('加入搜索层', self.apply_ocr, primary=True)
        self.ocr_layer_btn.setEnabled(False)
        self.ocr_layer_btn.hide()
        self.ocr_layer_btn.setToolTip('先点击 Windows OCR，获取当前页识别结果')
        v.addWidget(self.ocr_layer_btn)
        return w

    def configure_ocr(self):
        config = edit_ocr_config(self, self.ocr_config, cloud=self.ai_ocr,
            check_local=self._before_ocr_local_validation,
            check_cloud=self._before_ocr_cloud_validation)
        self.refresh_api_key_status()
        if config is not None:
            try:
                save_ocr_config(config)
            except OCRError as exc:
                notify(self, '保存未完成', str(exc), level='alert')
                return
            self.set_ocr_config(config)

    def _before_ocr_cloud_validation(self):
        if not self.check_component('ai'):
            raise OCRError('AI 组件不完整，请检查安装文件。')

    def _before_ocr_local_validation(self):
        if (self._local_ocr_worker is not None or self._local_ocr_cancel_worker is not None
                or self._pending_region is not None or self._active_region is not None
                or self._local_ocr_reset or self._local_ocr_closing or self._local_ocr_warm_requested
                or self.formulas._ocr_pending is not None or self.formulas._ocr_active is not None):
            raise OCRError('请先等待当前 OCR 完成，或取消后再验证。')
        if not self.check_component('xiaomi_ocr'):
            raise OCRError('AI OCR 组件不完整，请检查安装文件。')
        self._local_ocr_session = None
        # The validation thread drains the shared idle session before loading
        # its own model, including when cancellation arrives immediately.
        return shutdown_local

    def set_ocr_settings(self, python_path, model_path, image_edge):
        self.set_ocr_config(replace(self.ocr_config, python_path=python_path,
                                   model_path=model_path, image_edge=image_edge))

    def set_ocr_config(self, config):
        config.validate()
        if config == self.ocr_config:
            return
        runtime_changed = ((config.python_path, config.model_path) !=
                           (self.ocr_python, self.ocr_model_path))
        self.ocr_config = config
        self.ocr_python, self.ocr_model_path = config.python_path, config.model_path
        self.ocr_image_edge = config.image_edge
        self.cancel_region_ocr()
        self.formulas.invalidate_ocr()
        self.view.clear_region_selection()
        if (runtime_changed or config.backend == 'cloud') and self._local_ocr_used:
            self._reset_local_ocr()
        if self.view.mode == 'region':
            self._request_local_ocr_warmup()

    def _check_ocr_budget(self, url, currency, estimate):
        if self.ai_busy or self.ai_service.busy:
            raise OCRError('请等待当前 AI 阅读请求完成，或先取消。')
        provider = next((i for i, item in enumerate(PROVIDERS)
                         if billing_identity(item[1]) == billing_identity(url)), None)
        if provider is None:
            raise OCRError('请选择支持的模型服务。')
        budget = (self.ai_budget.value() if provider == self.ai_provider_index else
                  self.ai_accounts.get(provider, (None, _DEFAULT_AI_BUDGET, True))[1])
        account = self._ai_account(url, currency)
        if budget and (account['unknown'] or account['cost'] + estimate > budget):
            raise OCRError('预计费用超过当前服务的运行额度，请在 AI 服务设置中核对。')

    def ai_panel(self):
        from agent_context import CustomModels

        self.custom_models = CustomModels(self._ai_preferences_store().value('custom_models', ''))
        self._agent = None
        self._agent_document_token = object()
        self._agent_bound_token = None
        self._agent_displayed = None
        self._located_tag = None
        self._agent_messages = []
        self._agent_history_end = None
        self._agent_history_back = []
        self._agent_history_start = None
        w = QWidget()
        w.setObjectName('aiAssistantPanel')
        w.setStyleSheet('''
            QWidget#aiAssistantPanel, QWidget#aiChatPage, QWidget#aiTranslationPage,
            QWidget#aiSettingsPage, QWidget#aiSettingsViewport, QTabBar#aiReadingTabBar,
            QTabWidget#aiReadingTabs::pane { background:#faf9f6; }
            QScrollArea#aiSettingsScroll, QTextBrowser#aiTranslationHistory { background:#faf9f6; }
            QWidget#aiAssistantPanel QComboBox,
            QWidget#aiAssistantPanel QSpinBox,
            QWidget#aiAssistantPanel QDoubleSpinBox { padding:4px; }
            QWidget#aiAssistantPanel QPushButton { padding:4px 6px; }
        ''')
        v = QVBoxLayout(w)
        v.setContentsMargins(8, 10, 8, 10)
        v.setSpacing(6)
        self.api_provider = QComboBox()
        self.api_provider.addItems([p[0] for p in PROVIDERS])
        self.api_provider.setAccessibleName('AI 服务商')
        self.api_provider.setToolTip('AI 服务商')
        self.connection_options = QWidget()
        options = QVBoxLayout(self.connection_options)
        options.setContentsMargins(4, 6, 4, 6)
        options.setSpacing(6)
        options.addWidget(self.api_provider)
        self.api_url = QComboBox()
        self.api_url.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.api_url.setMinimumContentsLength(0)
        self.api_url.setMinimumWidth(0)
        self.api_url.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.api_url.setAccessibleName('官方 API 地址')
        for provider in PROVIDERS:
            self.api_url.addItem(provider[1],provider[1])
        options.addWidget(self.api_url)
        self.api_model = QComboBox()
        self.api_model.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.api_model.setMinimumContentsLength(0)
        self.api_model.setMinimumWidth(55)
        self.api_model.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.api_model.setAccessibleName('AI 模型')
        for caption,model in self._ai_model_options(0):
            self.api_model.addItem(caption,model)
        self.ai_model_hint = label('', True)
        options.addWidget(self.ai_model_hint)
        self.api_key_status = label('API 密钥', True)
        self.api_key_button = button('添加密钥', self.configure_api_key)
        self.api_delete_key_button = button('删除密钥', self.remove_api_key)
        self.api_delete_key_button.hide()
        keys = QHBoxLayout()
        keys.addWidget(self.api_key_button)
        keys.addWidget(self.api_delete_key_button)
        keys.addStretch(1)
        options.addLayout(keys)
        self.ai_context_limit = QSpinBox()
        self.ai_context_limit.setRange(16000,128000)
        self.ai_context_limit.setSingleStep(8000)
        self.ai_context_limit.setValue(32000)
        self.ai_context_limit.setPrefix('上下文预算 ')
        options.addWidget(self.ai_context_limit)
        self.ai_budget = QDoubleSpinBox()
        self.ai_budget.setDecimals(2)
        self.ai_budget.setRange(0,100)
        self.ai_budget.setValue(_DEFAULT_AI_BUDGET)
        self.ai_budget.setPrefix('本次运行额度 ')
        self.ai_budget.setToolTip('按当前服务币种设置。0 表示关闭。DeepSeek 公开价预检按高峰价估算。')
        options.addWidget(self.ai_budget)
        self.ai_cache = QCheckBox('OpenAI 自动缓存（30 分钟）')
        self.ai_cache.setChecked(True)
        self.ai_cache.setToolTip('控制缓存请求方式。服务端缓存命中及留存由服务商决定。')
        self.ai_cache.toggled.connect(self._refresh_ai_usage)
        options.addWidget(self.ai_cache)
        self.ai_pricing_label = label('', True)
        options.addWidget(self.ai_pricing_label)
        self.ai_manual_rates = QCheckBox('手动设置单价')
        options.addWidget(self.ai_manual_rates)
        self.ai_deepseek_auto = QCheckBox('按北京时间自动估算峰谷')
        self.ai_deepseek_auto.setChecked(True)
        self.ai_deepseek_auto.setToolTip('时段不明或跨越峰谷边界时按公开高峰价估算。')
        options.addWidget(self.ai_deepseek_auto)
        self.ai_rates = []
        self.ai_rate_cells = []
        for caption in ('未缓存输入', '缓存读取', '缓存写入 30 分钟', '缓存写入 12 小时', '输出'):
            cell = QWidget()
            field_layout = QHBoxLayout(cell)
            field_layout.setContentsMargins(0, 0, 0, 0)
            field_layout.setSpacing(6)
            rate = QDoubleSpinBox()
            rate.setDecimals(4)
            rate.setRange(0, 1000)
            rate.setAccessibleName(caption)
            rate.setSingleStep(.01)
            field_layout.addWidget(label(caption, True), 1)
            field_layout.addWidget(rate)
            self.ai_rates.append(rate)
            self.ai_rate_cells.append(cell)
            options.addWidget(cell)
        options.addWidget(label('密钥由 Windows 凭据管理器保存。费用以服务商账单为准。', True))
        self.connection_scroll = QScrollArea()
        self.connection_scroll.setObjectName('aiSettingsScroll')
        self.connection_scroll.viewport().setObjectName('aiSettingsViewport')
        self.connection_options.setObjectName('aiSettingsPage')
        self.connection_scroll.setWidgetResizable(True)
        self.connection_scroll.setWidget(self.connection_options)
        self.connection_scroll.setMaximumHeight(180)
        self.connection_scroll.setMinimumHeight(120)
        self.ai_settings_button = button('API', self._toggle_ai_settings)
        self.ai_settings_button.setAccessibleName('API 设置')
        self.ai_settings_button.setCheckable(True)
        self.ai_settings_button.setToolTip('API 设置')
        self.ai_test_button = button('测试连接', self.test_ai_connection)
        self.ai_test_button.setToolTip('测试连接（不发送 PDF）')
        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        status_row.addWidget(self.api_key_status, 1)
        status_row.addWidget(self.ai_test_button)
        options.insertLayout(2, status_row)
        v.addWidget(self.connection_scroll)
        self.connection_scroll.hide()
        self.ai_usage_label = label('尚无用量', True)
        self.ai_tabs = QTabWidget()
        self.ai_tabs.setObjectName('aiReadingTabs')
        # QTextBrowser's preferred height must not force the entire sidebar to
        # scroll in a short window; the result views have their own scrollbars.
        self.ai_tabs.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        self.ai_tabs.setMinimumHeight(215)
        page_tab = QWidget()
        self.ai_tabs.tabBar().setObjectName('aiReadingTabBar')
        page_tab.setObjectName('aiChatPage')
        page_layout = QVBoxLayout(page_tab)
        page_layout.setContentsMargins(6, 8, 6, 6)
        page_layout.setSpacing(6)
        self.include_image = QCheckBox('当前页画面')
        self.include_image.setToolTip('发送当前页画面')
        self.include_image.setChecked(True)
        self.include_text = QCheckBox('选中文字')
        self.include_text.setToolTip('发送选中文字')
        self.include_text.setChecked(True)
        options.addWidget(self.include_image)
        options.addWidget(self.include_text)
        self.chat_view = AiMathBrowser()
        self.chat_view.setOpenExternalLinks(False)
        self.chat_view.setMinimumHeight(80)
        self.chat_view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.ai_output_panel = AiOutputPanel(self.chat_view, page_tab)
        self.ai_prompt = QPlainTextEdit()
        self.ai_prompt.setFixedHeight(58)
        output_row = QHBoxLayout()
        output_row.addWidget(label('输出上限'))
        self.ai_output_limit = QSpinBox()
        self.ai_output_limit.setRange(256, PAGE_EXPLANATION_MAX_OUTPUT_TOKENS)
        self.ai_output_limit.setValue(PAGE_EXPLANATION_MAX_OUTPUT_TOKENS)
        self.ai_output_limit.setSuffix(' tokens')
        output_row.addWidget(self.ai_output_limit, 1)
        options.insertLayout(3, output_row)
        self.send_btn = button('发送', self._send_agent, True)
        self.agent_sidebar = AgentSidebar(
            self.ai_output_panel, self.ai_prompt, self.send_btn, self.api_model,
            self.ai_settings_button, self.ai_usage_label, page_tab)
        from agent_privacy import install_privacy_menu
        self.agent_privacy = install_privacy_menu(self)
        from agent_edit_host import AgentEditHost
        self.agent_edits = AgentEditHost(self, self.agent_sidebar)
        self.agent_sidebar.localOcrRequested.connect(self.start_ocr)
        self.agent_sidebar.localFormulaRequested.connect(self._agent_formula_region)
        self.agent_sidebar.newRequested.connect(lambda: self._agent_controller().new())
        self.agent_sidebar.importRequested.connect(lambda: self._agent_controller().import_chat())
        self.agent_sidebar.addModelRequested.connect(self._add_agent_model)
        self.agent_sidebar.modelRequested.connect(self._select_agent_model)
        self.agent_sidebar.tagRemoved.connect(self._remove_pending_agent_tag)
        self.agent_sidebar.tagActivated.connect(lambda index: self._locate_agent_tag(-1, index))
        self.chat_view.tagActivated.connect(self._locate_agent_tag)
        self.ai_load_older = button('较早消息', self._agent_load_older)
        self.ai_load_newer = button('较新消息', self._agent_load_newer)
        self.ai_load_older.hide()
        self.ai_load_newer.hide()
        self.ai_history_nav = QWidget(page_tab)
        history_actions = QHBoxLayout(self.ai_history_nav)
        history_actions.setContentsMargins(0, 0, 0, 0)
        history_actions.addWidget(self.ai_load_older)
        history_actions.addWidget(self.ai_load_newer)
        history_actions.addStretch(1)
        self.ai_history_nav.hide()
        page_layout.addWidget(self.ai_history_nav)
        page_layout.addWidget(self.agent_sidebar, 1)
        self.ai_tabs.addTab(page_tab, '聊天')
        translation_tab = QWidget()
        translation_tab.setObjectName('aiTranslationPage')
        translation_layout = QVBoxLayout(translation_tab)
        translation_layout.setContentsMargins(6, 8, 6, 6)
        translation_layout.setSpacing(6)
        translation_layout.addWidget(label('AI 释义会发送选词及所在段落。', True))
        self.translation_history = QTextBrowser()
        self.translation_history.setObjectName('aiTranslationHistory')
        self.translation_history.setOpenExternalLinks(False)
        self.translation_history.document().setMaximumBlockCount(60)
        self.translation_history.setMinimumHeight(80)
        translation_layout.addWidget(self.translation_history, 1)
        translation_layout.addWidget(button('清空释义历史', self.clear_translation_history))
        self.ai_tabs.addTab(translation_tab, '选词释义')
        v.addWidget(self.ai_tabs, 1)
        ai_progress = QHBoxLayout()
        self.ai_progress_label = WaitIndicator(self)
        self.ai_progress_label.setWordWrap(True)
        ai_progress.addWidget(self.ai_progress_label, 1)
        self.ai_cancel_button = button('取消 AI', self.cancel_ai)
        ai_progress.addWidget(self.ai_cancel_button)
        self.ai_cancel_button.hide()
        self.ai_progress_label.hide()
        v.addLayout(ai_progress)
        self.api_provider.currentIndexChanged.connect(self.switch_ai_provider)
        self.api_url.currentIndexChanged.connect(self.ai_endpoint_changed)
        self.api_model.currentIndexChanged.connect(self.ai_model_changed)
        self.ai_manual_rates.toggled.connect(self._toggle_ai_rate_override)
        for rate in self.ai_rates:
            rate.valueChanged.connect(self._remember_ai_rate_override)
        for control in (self.include_image, self.include_text, self.ai_cache):
            control.toggled.connect(lambda _: self.clear_chat())
        self.ai_model_changed()
        self._restore_ai_preferences()
        for control in (self.api_provider, self.api_url, self.api_model):
            control.activated.connect(self._save_ai_preferences)
        for control in (self.ai_context_limit, self.ai_output_limit, self.ai_budget, *self.ai_rates):
            control.editingFinished.connect(self._save_ai_preferences)
        for control in (self.include_image, self.include_text, self.ai_cache,
                        self.ai_manual_rates, self.ai_deepseek_auto):
            control.clicked.connect(self._save_ai_preferences)
        return w

    def _agent_controller(self):
        if self._agent is None:
            from agent_chat import AgentChat

            self._agent = AgentChat(self)
        if self._agent_bound_token is not self._agent_document_token:
            self._agent.bind(self.engine.path)
            self._agent_bound_token = self._agent_document_token
        return self._agent

    def _agent_rebind(self):
        self.agent_edits.reset()
        self._clear_agent_location()
        if self._ai_active and self._ai_active['kind'] == 'agent_chat':
            self._invalidate_ai('已切换文档，AI 请求已取消。')
        token = self._agent_document_token = object()
        self._agent_displayed = None
        self._agent_messages = []
        self._agent_history_end = None
        self._agent_history_back.clear()
        self._agent_history_start = None
        self.agent_sidebar.show_session(False)
        self.ai_history_nav.hide()
        self.ai_load_older.hide()
        self.ai_load_newer.hide()
        self.chat_view.clear()
        self.agent_tags_clear()
        self.agent_sidebar.set_attachment(None)
        self.ai_prompt.clear()
        def discover():
            if self._agent_document_token is token and self._document_can_copy():
                agent = self._agent_controller()
                if self.panel.currentIndex() == 1 and self.dock.isVisible() and self.right_sidebar.expanded:
                    agent.opened()
        QTimer.singleShot(80, self, discover)

    def agent_show(self, messages, has_session):
        if self._agent is not None:
            self.agent_edits.session_changed(self._agent.generation, has_session)
        if self._located_tag and (not has_session or self._agent.generation != self._located_tag[0]):
            self._clear_agent_location()
        if not has_session or list(messages[:len(self._agent_messages)]) != self._agent_messages:
            self._agent_history_end = None
            self._agent_history_back.clear()
            self._agent_history_start = None
        self._agent_messages = list(messages)
        self.agent_sidebar.show_session(has_session)
        self._render_agent_messages()

    def _agent_load_older(self):
        self._agent_history_back.append(self._agent_history_end)
        self._agent_history_end = self._agent_history_start
        self._agent_history_start = None
        self._render_agent_messages()
        self.chat_view.verticalScrollBar().setValue(0)

    def _agent_load_newer(self):
        self._agent_history_end = self._agent_history_back.pop()
        self._agent_history_start = None
        self._render_agent_messages()

    def _render_agent_messages(self):
        messages = self._agent_messages
        end = self._agent_history_end
        if end is None:
            end = len(messages)
        start = self._agent_history_start
        def display_length(item):
            return min(MAX_MESSAGE, len(item['content'])) + 300
        if (start is None or end - start > 36
                or sum(display_length(item) for item in messages[start:end]) > MAX_TRANSCRIPT):
            start, chars = end, 0
            while start > 0 and end - start < 24:
                chars += display_length(messages[start - 1])
                if chars > MAX_TRANSCRIPT:
                    break
                start -= 1
        self._agent_history_start = start
        self.ai_load_older.setVisible(start > 0)
        self.ai_load_newer.setVisible(bool(self._agent_history_back))
        self.ai_history_nav.setVisible(start > 0 or bool(self._agent_history_back))
        attachments = {'page': '本页', 'pdf': '整个 PDF', 'md': '纯文字 MD'}
        displayed = []
        notes_offset = int(bool(messages and messages[0]['role'] == 'notes'))
        for index, item in enumerate(messages[start:end], start):
            title = '导入的笔记' if item['role'] == 'notes' else ''
            names = []
            targets = []
            if item.get('attachment') in attachments:
                label = attachments[item['attachment']]
                if item['attachment'] == 'pdf' and item.get('provider') == 'deepseek':
                    label = 'PDF（仅文字）'
                names.append({'text': 'PDF（仅文字）', 'index': '文字摘录',
                              'blocked': '附件未发送'}.get(item.get('delivery'), label))
                targets.append(None)
            for pos, tag in enumerate(item.get('tags', ())):
                text = ' '.join(tag['text'].split())
                snippet = text[:12] + ('…' if len(text) > 12 else '')
                if tag.get('kind') == 'region':
                    label = f'区域 {pos + 1}'
                else:
                    label = f'{pos + 1} · {snippet}' if len(item['tags']) > 1 else snippet
                names.append(f'第 {tag["page"]} 页 · {label}')
                targets.append((index - notes_offset, pos))
            displayed.append((title, item['content'], item['role'], tuple(names), tuple(targets)))
        previous = self._agent_displayed
        if previous is None or displayed[:len(previous)] != previous:
            self.chat_view.clear()
            previous = []
        for title, content, role, tags, targets in displayed[len(previous):]:
            self.chat_view.append_message(title, content, role=role, tags=tags, tag_targets=targets)
        self._agent_displayed = displayed

    def agent_tag_added(self, label):
        self.agent_sidebar.add_tag(label)

    def agent_tags_clear(self):
        self.agent_sidebar.clear_tags()
        if self._located_tag and self._located_tag[1] == -1:
            self._clear_agent_location()

    def _clear_agent_location(self):
        self._located_tag = None
        self.view.clear_tag_location()

    def _remove_pending_agent_tag(self, index):
        if self._located_tag and self._located_tag[1] == -1 and index <= self._located_tag[2]:
            self._clear_agent_location()
        self._agent_controller().remove_tag(index)

    @staticmethod
    def _tag_at(agent, message, index):
        if message == -1:
            tags = agent.tags
        elif agent.session and 0 <= message < len(agent.session.messages):
            tags = agent.session.messages[message].get('tags', ())
        else:
            return None
        return tags[index] if 0 <= index < len(tags) else None

    def _locate_agent_tag(self, message, index):
        if not self._allow_document_copy() or not self.require_doc(commit=False):
            return
        agent = self._agent_controller()
        location = agent.locate_tag(message, index)
        self._clear_agent_location()
        if not location:
            self.status.setText('未找到此选区的原位置。')
            return
        row, rects = location
        if self.index != row:
            if self.view.has_inline or self._sidebar_text_draft():
                self.status.setText('请先完成当前文字编辑，再跳转到其他页。')
                return
            self.pages.setCurrentRow(row)
        if self._view_source_identity != (id(self.engine.doc), row):
            return
        matrix = self.engine.doc[row].rotation_matrix
        boxes = [fitz.Rect(rect) * matrix for rect in rects]
        if self.view.show_tag_location([QRectF(r.x0, r.y0, r.width, r.height) for r in boxes],
                                       allow_note=not self.engine.read_only):
            self._located_tag = (agent.generation, message, index, self._tag_at(agent, message, index),
                                 row, rects[0], self.engine.revision)

    def _agent_location_action(self, action):
        target = self._located_tag
        if (not target or not self._allow_document_copy() or not self.require_doc(commit=False)
                or (action == 'note' and not self._allow_document_write())):
            return
        generation, message, index, tag, row, rect, revision = target
        agent = self._agent_controller()
        if (generation != agent.generation or self.index != row or revision != self.engine.revision
                or tag is not self._tag_at(agent, message, index)):
            self._clear_agent_location()
            return
        if action == 'delete':
            if agent.delete_tag(message, index):
                self._clear_agent_location()
        elif action == 'note':
            if self.view.has_inline or self._sidebar_text_draft():
                self.status.setText('请先完成当前文字编辑，再添加批注。')
                return
            text, ok = note_text(self)
            if (ok and text.strip() and self._located_tag is target and self.engine.revision == revision
                    and generation == agent.generation and tag is self._tag_at(agent, message, index)):
                if self.edit(lambda: self.engine.add_note(row, rect[:2], text.strip()),
                             preserve_view=True, annotation_only=True, annotation_page=row):
                    self._locate_agent_tag(message, index)

    def _agent_formula_region(self):
        if self.busy or self.ai_busy or not self._require_writable_doc():
            return
        if self.ocr_config.backend == 'cloud':
            notify(self, '当前使用云端识别', '请在 OCR 设置中切换到本地识别，再框选公式。',
                   level='alert', actions=[('OCR 设置', self.configure_ocr)])
            return
        self.formulas.activate(region=True)

    def _send_agent(self):
        if self.busy or self.ai_busy or not self._allow_document_copy():
            return
        question = self.ai_prompt.toPlainText()
        attachment = self.agent_sidebar.attachment
        if self.agent_edits.send(self._agent_controller(), question, attachment):
            self.ai_prompt.clear()
            self.agent_sidebar.set_attachment(None)

    def agent_pdf_tools_enabled(self):
        return self.agent_edits.enabled()

    def agent_pdf_tool_proposed(self, proposal):
        return self.agent_edits.proposed(proposal)

    def _ai_model_options(self, provider):
        return (*MODEL_OPTIONS[provider], *self.custom_models.options(provider))

    def _select_agent_model(self, provider, model):
        if not any(value == model for _, value in self._ai_model_options(provider)):
            return
        if self.api_provider.currentIndex() != provider:
            self.api_provider.setCurrentIndex(provider)
        self.api_model.setCurrentIndex(self.api_model.findData(model))
        self._save_ai_preferences()

    def _add_agent_model(self):
        provider = self.api_provider.currentIndex()
        name, _, default_model, protocol = PROVIDERS[provider]
        dialog = AddModelDialog(name, pricing_for_model(default_model).currency,
                                pdf_supported=protocol == 'responses', save=self._register_agent_model,
                                parent=self)
        dialog.exec()

    def _register_agent_model(self, model, vision, pdf, rates):
        provider = self.api_provider.currentIndex()
        if self.custom_models.contains(provider, model):
            raise ValueError('此模型已添加。')
        self.custom_models.add(provider, model, vision=vision, pdf=pdf)
        if rates is not None:
            input_rate, cached, output = rates
            self.ai_rate_overrides[self._custom_rate_key(provider, model)] = TokenRates(
                input_rate, cached, None, None, output)
        self._ai_preferences_store().setValue('custom_models', self.custom_models.dump())
        self.switch_ai_provider(provider)
        self.api_model.setCurrentIndex(self.api_model.findData(model))
        self._save_ai_preferences()

    @staticmethod
    def _custom_rate_key(provider, model):
        return PROVIDERS[provider][1] + '/' + model

    def agent_capabilities(self):
        provider, model = self.api_provider.currentIndex(), self.api_model.currentData()
        if self.custom_models.contains(provider, model):
            return self.custom_models.capabilities(provider, model)
        capabilities = dict(MODEL_CAPABILITIES.get(model, {}))
        capabilities['pdf'] = bool(provider == 0 and capabilities.get('vision'))
        return capabilities

    def _ai_preferences_store(self):
        return QSettings('PaperDesk', 'AI Assistant')

    def _restore_ai_preferences(self):
        try:
            saved = json.loads(self._ai_preferences_store().value('config', '{}'))
            if not isinstance(saved, dict):
                saved = {}
        except (ValueError, TypeError):
            saved = {}
        accounts = {}
        for index, provider in enumerate(PROVIDERS):
            record = saved.get('accounts', {}).get(provider[1], {}) if isinstance(saved.get('accounts'), dict) else {}
            if not isinstance(record, dict):
                continue
            model = record.get('model', provider[2])
            if model not in {item[1] for item in self._ai_model_options(index)}:
                model = provider[2]
            budget = record.get('budget', _DEFAULT_AI_BUDGET)
            if type(budget) not in (int, float) or not 0 <= budget <= 100:
                budget = _DEFAULT_AI_BUDGET
            auto = record.get('deepseek_auto', True)
            accounts[index] = (model, budget, auto if type(auto) is bool else True)
        index = next((i for i, p in enumerate(PROVIDERS) if p[1] == saved.get('provider')), 1)
        self.api_provider.setCurrentIndex(index)
        self.ai_accounts = accounts
        model, budget, auto = accounts.get(index, (PROVIDERS[index][2], _DEFAULT_AI_BUDGET, True))
        self.api_model.setCurrentIndex(max(0, self.api_model.findData(model)))
        self.ai_budget.setValue(budget)
        self.ai_deepseek_auto.setChecked(auto)
        for key, control in (('context_limit', self.ai_context_limit), ('output_limit', self.ai_output_limit)):
            value = saved.get(key)
            if type(value) is int and control.minimum() <= value <= control.maximum():
                control.setValue(value)
        for key, control in (('include_image', self.include_image), ('include_text', self.include_text), ('cache', self.ai_cache)):
            if type(saved.get(key)) is bool and control.isEnabled():
                control.setChecked(saved[key])
        rates = saved.get('rates', {})
        if isinstance(rates, dict):
            for model, values in rates.items():
                preset = pricing_for_model(model)
                custom = any(model == self._custom_rate_key(index, item[1])
                             for index in range(len(PROVIDERS)) for item in self.custom_models.options(index))
                if custom and isinstance(values, list) and len(values) == 5:
                    if values[2:4] == [None, None] and all(
                            type(v) in (int, float) and 0 <= v <= 1000 for v in (values[0], values[1], values[4])):
                        self.ai_rate_overrides[model] = TokenRates(*values)
                elif preset is not None and isinstance(values, list) and len(values) == 5:
                    if all((v is None if d is None else type(v) in (int, float) and 0 <= v <= 1000)
                           for v, d in zip(values, preset.rates)):
                        self.ai_rate_overrides[model] = TokenRates(*values)
        self._refresh_ai_pricing()
        self._refresh_ai_usage()

    def _save_ai_preferences(self, *_):
        accounts = dict(self.ai_accounts)
        accounts[self.ai_provider_index] = (self.api_model.currentData(), self.ai_budget.value(),
                                            self.ai_deepseek_auto.isChecked())
        data = dict(provider=PROVIDERS[self.ai_provider_index][1],
                    accounts={PROVIDERS[i][1]: dict(model=v[0], budget=v[1], deepseek_auto=v[2])
                              for i, v in accounts.items()},
                    context_limit=self.ai_context_limit.value(), output_limit=self.ai_output_limit.value(),
                    include_image=self.include_image.isChecked(), include_text=self.include_text.isChecked(),
                    cache=self.ai_cache.isChecked(), rates={k: list(v) for k, v in self.ai_rate_overrides.items()})
        settings = self._ai_preferences_store()
        settings.setValue('config', json.dumps(data, ensure_ascii=False))
        settings.sync()
        if settings.status() != QSettings.Status.NoError:
            notify(self, '保存未完成', '无法保存 AI 助手配置，请检查当前用户的设置写入权限。', level='alert')

    def _toggle_ai_settings(self):
        visible = self.connection_scroll.isHidden()
        self.connection_scroll.setVisible(visible)
        self.ai_settings_button.setChecked(visible)

    def _show_ai_connection_settings(self, control):
        self.show_panel(1)
        self.connection_scroll.show()
        self.ai_settings_button.setChecked(True)
        if self.connection_options.isAncestorOf(control):
            self.connection_scroll.ensureWidgetVisible(control)
        control.setFocus()

    def _open_translation_key_settings(self):
        popup = self.sender()
        if isinstance(popup, TranslationPopup):
            popup.close()
        self._show_ai_connection_settings(self.api_key_button)

    def ai_model_changed(self, *_, clear_history=True):
        if clear_history:
            self.agent_edits.toggled(False)
            self.clear_chat()
        model = self.api_model.currentData()
        # The adjacent provider already names DeepSeek. Keep compact labels in
        # the selector while preserving API IDs and complete names in tooltips.
        captions = {value: caption for entries in MODEL_OPTIONS.values() for caption, value in entries}
        for index in range(self.api_model.count()):
            value = self.api_model.itemData(index)
            caption = captions.get(value)
            if caption is not None:
                compact = caption.removeprefix('DeepSeek ').removeprefix('GPT-').split('（', 1)[0]
                self.api_model.setItemText(index, compact)
                self.api_model.setItemData(index, f'{caption}\n{value}', Qt.ItemDataRole.ToolTipRole)
        capabilities = self.agent_capabilities()
        vision = capabilities.get('vision', False)
        if not vision:
            self.include_image.setChecked(False)
        elif not self.include_image.isEnabled():
            self.include_image.setChecked(True)
        self.include_image.setEnabled(vision)
        self._refresh_ai_controls()
        self.agent_sidebar.set_capabilities(capabilities)
        self.agent_sidebar.set_model_choices(
            [(index, provider[0], self._ai_model_options(index)) for index, provider in enumerate(PROVIDERS)],
            self.api_provider.currentIndex(), model)
        self.ai_model_hint.setText('此模型仅支持文字。' if not vision else '')
        self.ai_model_hint.setVisible(not vision)
        self.api_model.setToolTip(f'{captions[model]}\n{model}' if model in captions else str(model or ''))
        self._refresh_ai_pricing()
        self._refresh_ai_usage()

    def _refresh_ai_pricing(self):
        model = self.api_model.currentData()
        provider = self.api_provider.currentIndex()
        if self.custom_models.contains(provider, model):
            key = self._custom_rate_key(provider, model)
            rates = self.ai_rate_overrides.get(key)
            previous = self.ai_manual_rates.blockSignals(True)
            self.ai_manual_rates.setChecked(rates is not None)
            self.ai_manual_rates.blockSignals(previous)
            self.ai_manual_rates.setEnabled(True)
            self.ai_cache.hide()
            self.ai_deepseek_auto.hide()
            currency = pricing_for_model(PROVIDERS[provider][2]).currency
            self.ai_budget.setSuffix(f' {currency}')
            self.ai_pricing_label.setText(
                f'手动单价 · {currency} / 百万 tokens' if rates else '尚未设置单价')
            self.ai_pricing_label.setToolTip('')
            values = rates or TokenRates(0., 0., None, None, 0.)
            for cell, field, value in zip(self.ai_rate_cells, self.ai_rates, values):
                cell.setVisible(value is not None and rates is not None)
                field.setReadOnly(False)
                previous = field.blockSignals(True)
                field.setValue(value if value is not None else 0.)
                field.blockSignals(previous)
            return
        preset = pricing_for_model(model)
        override = self.ai_rate_overrides.get(model)
        manual = override is not None
        previous = self.ai_manual_rates.blockSignals(True)
        self.ai_manual_rates.setChecked(manual)
        self.ai_manual_rates.blockSignals(previous)
        self.ai_manual_rates.setEnabled(preset is not None)
        deepseek = preset is not None and preset.off_peak_rates is not None
        self.ai_cache.setVisible(preset is not None and not deepseek)
        self.ai_deepseek_auto.setVisible(deepseek)
        self.ai_deepseek_auto.setEnabled(deepseek and not manual)
        if preset is None:
            self.ai_pricing_label.setText('当前模型暂无公开单价')
            self.ai_pricing_label.setToolTip('')
            self.ai_budget.setSuffix('')
            for cell in self.ai_rate_cells:
                cell.hide()
            return
        self.ai_budget.setSuffix(f' {preset.currency}')
        source = '手动单价' if manual else preset.pricing_label
        self.ai_pricing_label.setText(f'{source} · {preset.currency} / 百万 tokens\n公开价于 {preset.checked_on} 核对')
        self.ai_pricing_label.setToolTip(preset.source_url)
        rates = preset.rates if override is None else override
        for cell, field, value in zip(self.ai_rate_cells, self.ai_rates, rates):
            cell.setVisible(value is not None)
            field.setReadOnly(not manual)
            previous = field.blockSignals(True)
            field.setValue(value if value is not None else 0.)
            field.blockSignals(previous)

    def _toggle_ai_rate_override(self, enabled):
        model = self.api_model.currentData()
        provider = self.api_provider.currentIndex()
        if self.custom_models.contains(provider, model):
            key = self._custom_rate_key(provider, model)
            if enabled:
                self.ai_rate_overrides.setdefault(key, TokenRates(0., 0., None, None, 0.))
            else:
                self.ai_rate_overrides.pop(key, None)
            self._refresh_ai_pricing()
            return
        preset = pricing_for_model(model)
        if enabled and preset is not None:
            self.ai_rate_overrides.setdefault(model, preset.rates)
        else:
            self.ai_rate_overrides.pop(model, None)
        self._refresh_ai_pricing()

    def _remember_ai_rate_override(self, *_):
        if not self.ai_manual_rates.isChecked():
            return
        model = self.api_model.currentData()
        provider = self.api_provider.currentIndex()
        if self.custom_models.contains(provider, model):
            key = self._custom_rate_key(provider, model)
            self.ai_rate_overrides[key] = TokenRates(self.ai_rates[0].value(), self.ai_rates[1].value(),
                                                    None, None, self.ai_rates[4].value())
            return
        preset = pricing_for_model(model)
        if preset is not None:
            self.ai_rate_overrides[model] = TokenRates(*(field.value() if default is not None else None
                                                       for field, default in zip(self.ai_rates, preset.rates)))

    def ai_endpoint_changed(self):
        for index,provider in enumerate(PROVIDERS):
            if self.api_url.currentData() == provider[1]:
                if self.api_provider.currentIndex() != index:
                    self.api_provider.setCurrentIndex(index)
                return
        self.clear_chat()
        self.refresh_api_key_status()

    def _reading_panel_changed(self, index):
        if index == 1 and self._document_can_copy():
            self.refresh_api_key_status()
            self._agent_controller().opened()

    def _agent_sidebar_expanded(self, expanded):
        if expanded and self.panel.currentIndex() == 1:
            self._reading_panel_changed(1)

    def refresh_api_key_status(self):
        try:
            url, _, _ = self.ai_request_settings()
            configured = has_key(url)
        except Exception:
            self.api_key_status.setText('无法检查密钥')
            configured = False
        else:
            self.api_key_status.setText('密钥已配置' if configured else '尚未添加密钥')
        self.api_key_button.setText('更换密钥' if configured else '添加密钥')
        self.api_delete_key_button.setVisible(configured)
        return configured

    def configure_api_key(self):
        try:
            url, _, _ = self.ai_request_settings()
            if edit_api_key(self, url, configured=self.refresh_api_key_status()):
                self.refresh_api_key_status()
                self.status.setText('密钥已保存。')
        except Exception as exc:
            self.error(exc)

    def remove_api_key(self):
        try:
            url, _, _ = self.ai_request_settings()
            delete_key(url)
            self.refresh_api_key_status()
            self.status.setText('密钥已删除。')
        except Exception as exc:
            self.error(exc)

    def switch_ai_provider(self, index):
        if not 0 <= index < len(PROVIDERS):
            return
        self.ai_accounts[self.ai_provider_index] = (self.api_model.currentData(), self.ai_budget.value(),
                                                   self.ai_deepseek_auto.isChecked())
        _,url,default_model,_ = PROVIDERS[index]
        model, budget, deepseek_auto = self.ai_accounts.get(index, (default_model, _DEFAULT_AI_BUDGET, True))
        self.api_url.blockSignals(True)
        self.api_model.blockSignals(True)
        self.api_url.setCurrentIndex(self.api_url.findData(url))
        self.api_model.clear()
        for caption,value in self._ai_model_options(index):
            self.api_model.addItem(caption,value)
        self.api_model.setCurrentIndex(max(0,self.api_model.findData(model)))
        self.api_url.blockSignals(False)
        self.api_model.blockSignals(False)
        self.ai_budget.setValue(budget)
        self.ai_deepseek_auto.setChecked(deepseek_auto)
        self.ai_provider_index = index
        self.ai_model_changed()
        self.refresh_api_key_status()

    def shortcuts(self):
        self._write_shortcuts = []
        for shortcut, fn in [('Ctrl+O', self.open_file), ('Ctrl+N', self.new_file), ('Ctrl+Shift+S', self.save_as),
                             ('Ctrl+S', self.save_file), ('Ctrl+Shift+N', self.blank_page), ('Ctrl+Z', self.undo_action),
                             ('Ctrl+Y', self.redo_action), ('Ctrl+F', self._focus_search),
                             ('F11', self.toggle_fullscreen),
                             ('F5', lambda: self.start_presentation(from_start=True)),
                             ('Shift+F5', self.start_presentation),
                             ('Escape', lambda: self.toggle_fullscreen() if self.isFullScreen()
                              else self.escape_action())]:
            a = QAction(self)
            a.setShortcut(QKeySequence(shortcut))
            a.triggered.connect(lambda _=False, f=fn: f())
            self.addAction(a)
            if shortcut in self._WRITE_SHORTCUTS:
                self._write_shortcuts.append(a)

    def toggle_fullscreen(self):
        self.window_chrome.set_edit_fullscreen(not self.isFullScreen())

    def start_presentation(self, from_start=False):
        if self._presentation is not None:
            self._presentation.raise_()
            self._presentation.activateWindow()
            return
        if not self.require_doc(commit=False) or not self.check_component('render'):
            return
        from presentation_view import PresentationView
        document = self.engine.doc
        revision = self.engine.revision
        try:
            if self._render_revision != revision:
                self.sync_render_document()
            source = self._render_source
            if not source or source[2:] != (id(document), revision):
                raise ValueError('页面尚未准备好，请稍后放映。')
            path, password = source[:2]
            if path == self.engine.source_path:
                try:
                    changed = self.engine._stat_identity(os.stat(path)) != self.engine._source_fingerprint[:4]
                except OSError:
                    changed = True
                if changed:
                    self.sync_render_document(force_snapshot=True)
                    path, password = self._render_source[:2]
            def page_size(index):
                rect = document[index].rect
                return rect.width, rect.height

            show = PresentationView(parent=self, path=path, password=password,
                                    page_count=len(document), start_page=0 if from_start else self.index,
                                    page_size=page_size)
            self._presentation = show
            show.closed.connect(lambda: self._finish_presentation(show, document, revision))
            show.start()
        except Exception as error:
            self._close_presentation()
            self.status.setText('无法开始放映：' + str(error))

    def _finish_presentation(self, show, document, revision):
        if self._presentation is not show:
            return
        self._presentation = None
        if document is not self.engine.doc or revision != self.engine.revision:
            return
        if self.view.has_inline:
            self.view.inline_editor.setFocus()
            return
        if self.formulas.dialog is not None or self._sidebar_style_delta:
            return
        if self.selection and self.selection.get('kind') in {'text','newtext','ocr','annotation'}:
            if self.text_edit.toPlainText() != self.selection.get('text', ''):
                return
        if show.page_index != self.index:
            self.pages.setCurrentRow(show.page_index)

    def _close_presentation(self):
        show, self._presentation = self._presentation, None
        if show is not None and not show.close():
            self._presentation = show
            return False
        return True

    def error(self, exc):
        message = '内存不足，操作未完成；请保存已有修改后重试。' if isinstance(exc, MemoryError) else str(exc) or type(exc).__name__
        notify(self, '操作未完成', message, level='alert')

    def _preview_retry_actions(self):
        document, revision, page = self.engine.doc, self.engine.revision, self.index
        def retry():
            if self.engine.doc is document and self.engine.revision == revision and self.index == page:
                try:
                    self._resume_save_preview(force_snapshot=True)
                except Exception as exc:
                    self._preview_error(str(exc))
        return [('重试预览', retry)] if document and not self.view.page_rect.isEmpty() else ()

    def _preview_error(self, message):
        notify(self, '预览失败', str(message), level='alert', actions=self._preview_retry_actions())

    def _document_locked(self):
        return self._local_ocr_closing or (self.busy and self.progress_dialog is None)

    def _page_ready_for_edit(self):
        if (self.view.page_transition_pending
                or (self.engine.page_count and self.view.page_rect.isEmpty())):
            self.status.setText('页面正在显示，请稍后编辑。')
            return False
        return True

    def _document_can_copy(self):
        return (not self.engine.read_only
                or bool(self.engine.doc.permissions & fitz.PDF_PERM_COPY))

    def _allow_document_copy(self):
        if self._document_can_copy():
            return True
        self.status.setText('此 PDF 不允许复制或导出内容。')
        return False

    def _allow_document_write(self):
        if not self.engine.read_only:
            return True
        self.status.setText('当前 PDF 已以只读模式打开。')
        return False

    def _sync_document_mode(self):
        read_only, can_copy = self.engine.read_only, self._document_can_copy()
        previous = getattr(self, '_document_mode', None)
        current = (read_only, can_copy)
        if previous == current:
            return
        self._document_mode = current
        if read_only or (previous and previous[0]):
            self.escape_action()
            self.ocr_popup.set_region(None)
        for control in self.ribbon.findChildren(RibbonButton):
            command = control.objectName().removeprefix('ribbon_')
            if command in self._WRITE_COMMANDS:
                control.setEnabled(not read_only)
            elif command in self._COPY_COMMANDS:
                control.setEnabled(can_copy)
        for action in self._write_shortcuts:
            action.setEnabled(not read_only)
        for mode in ('region_select', 'text'):
            self.mode_buttons[mode].setEnabled(not read_only)
        self.text_format.setEnabled(not read_only)
        self.add_page_button.setEnabled(not read_only and not self._document_locked())
        drag_mode = QAbstractItemView.DragDropMode
        self.pages.setDragDropMode(drag_mode.NoDragDrop if read_only else drag_mode.InternalMove)
        self.text_edit.setReadOnly(read_only)
        self.panel.setTabEnabled(0, not read_only)
        self.panel.setTabEnabled(1, can_copy)
        if not can_copy:
            self.right_sidebar.set_expanded(False)
        self._refresh_ai_controls()

    def _set_workspace_enabled(self, enabled):
        # Window controls remain usable while a task locks document actions.
        self.ribbon.setEnabled(enabled)
        self.action_bar.setEnabled(enabled)
        self.ribbon_toggle.setEnabled(enabled)
        self.pages.setEnabled(enabled)
        self.add_page_button.setEnabled(enabled and not self.engine.read_only)
        self.center.setEnabled(enabled)
        self.panel.setEnabled(enabled)

    def require_doc(self, commit=True):
        if self._document_locked():
            self.status.setText('请等待当前任务完成。')
            return False
        if not self.engine.doc:
            self.status.setText('请先打开或新建 PDF。')
            return False
        return self.commit_inline() if commit else True

    def _require_writable_doc(self, commit=True):
        return self._allow_document_write() and self.require_doc(commit=commit)

    def _apply_thumbnail_order(self, order):
        def reorder():
            target = order.index(self.index)
            self.engine.reorder(order)
            self.index = target
        return self.edit(reorder)

    def edit(self, fn, preserve_view=False, annotation_only=False, annotation_page=None, changed_pages=None):
        if not self._require_writable_doc():
            return False
        try:
            before = (id(self.engine.doc), self.engine.revision)
            fn()
            if annotation_only and self._agent:
                self._agent.annotations_changed(before)
            if annotation_only and self.parallel.document is not None:
                self.parallel.annotated(annotation_only, self.index if annotation_page is None else annotation_page)
            self.ocr_lines.clear()
            self._clear_search_results()
            if preserve_view and changed_pages is None:
                changed_pages = {self.index if annotation_page is None else annotation_page}
            self.refresh(preserve_view=preserve_view, changed_pages=changed_pages)
            return True
        except Exception as e:
            self.error(e)
            return False

    def unsaved(self):
        if self.formula_quick_edit.has_draft():
            choice = choose_modal(self, '公式尚未应用', '放弃侧栏中的公式草稿？',
                                  [('discard', '放弃草稿'), ('cancel', '继续编辑')],
                                  default='cancel', cancel='cancel')
            if choice != 'discard':
                return False
        if not self.commit_inline():
            return False
        if self._document_locked():
            self.status.setText('请等待后台任务完成。')
            return False
        if not self.engine.dirty:
            return True
        choice = choose_modal(self, '尚未保存', '是否保存当前修改？',
                              [('save','保存'),('discard','放弃修改'),('cancel','取消')],
                              default='save', cancel='cancel')
        if choice == 'save':
            # A copy preserves the active document and its dirty state.
            return self.save_file() and not self.engine.dirty
        return choice == 'discard'

    def open_file(self, path=None):
        path = path or QFileDialog.getOpenFileName(self, '打开 PDF', '', 'PDF 文件 (*.pdf)')[0]
        if not path:
            return
        try:
            with fitz.open(path) as probe:
                encrypted = bool(probe.needs_pass or ((probe.metadata or {}).get('encryption')
                                 and not (probe.permissions & fitz.PDF_PERM_MODIFY)))
            preserve_draft = None
            access_error = ''
            while True:
                mode, password = choose_pdf_access(self, error=access_error) if encrypted else ('edit', '')
                if mode == 'cancel':
                    return
                try:
                    # Validate before saving or checkpointing the current document.
                    # The engine authenticates its own fresh copy again on open.
                    if encrypted:
                        with fitz.open(path) as probe:
                            self.engine.authenticate_access(probe, password, read_only=mode == 'read_only')
                    if preserve_draft is None:
                        if not self.unsaved():
                            return
                        preserve_draft = self.recovery.before_document_change() if self.recovery else False
                    if mode == 'read_only':
                        self.engine.open(path, password, read_only=True)
                    else:
                        self.engine.open(path, password)
                    break
                except PdfAccessError as error:
                    encrypted = True
                    access_error = str(error)
        except (fitz.FileNotFoundError, FileNotFoundError, fitz.FileDataError) as error:
            if isinstance(error, (fitz.FileNotFoundError, FileNotFoundError)):
                detail = '找不到文件，可能已被移动或删除。'
            else:
                try:
                    with open(path, 'rb') as source:
                        source.read(1)
                except OSError as access_error:
                    self.error(access_error)
                    return
                detail = '文件为空、已损坏或不是有效的 PDF。'
            document, revision = self.engine.doc, self.engine.revision
            used = False
            def open_other():
                nonlocal used
                if not used and self.engine.doc is document and self.engine.revision == revision:
                    used = True
                    self.open_file()
            notify(self, '无法打开 PDF', detail, level='alert', actions=[('打开其他 PDF…', open_other)])
            return
        except Exception as e:
            self.error(e)
            return
        try:
            if self.recovery:
                self.recovery.reset(discard=not preserve_draft)
            self.index = 0
            self._reset_formula_sidebar()
            self.ocr_lines.clear()
            self.clear_chat()
            self._agent_rebind()
            self.translation_history.clear()
            self.refresh()
        except Exception as e:
            self.error(e)

    def new_file(self):
        if self.unsaved():
            try:
                preserve_draft = self.recovery.before_document_change() if self.recovery else False
            except Exception as error:
                self.error(error)
                return
            self.engine.new()
            self._reset_formula_sidebar()
            if self.recovery:
                self.recovery.reset(discard=not preserve_draft)
            self.index = 0
            self.ocr_lines.clear()
            self.clear_chat()
            self._agent_rebind()
            self.translation_history.clear()
            self.refresh()

    def save_file(self):
        if not self._allow_document_write():
            return False
        if not self.engine.path:
            return self.save_as()
        if not self.require_doc():
            return False
        return self._save_document(self.engine.path)

    def save_as(self):
        return self._choose_save_path(copy=False)

    def save_copy(self):
        return self._choose_save_path(copy=True)

    def _choose_save_path(self, copy=False):
        if not self._require_writable_doc(commit=False):
            return False
        path = self._prompt_save_path(copy)
        return bool(path and self._require_writable_doc() and self._save_document(path, copy=copy))

    def _prompt_save_path(self, copy):
        current = Path(self.engine.path) if self.engine.path else None
        suggested = str(current.with_name(current.stem + ('_副本.pdf' if copy else '_另存.pdf'))) if current else '新文档.pdf'
        path = QFileDialog.getSaveFileName(self, '保存 PDF 副本' if copy else '另存为 PDF', suggested, 'PDF 文件 (*.pdf)')[0]
        if not path:
            return None
        if not path.lower().endswith('.pdf'):
            path += '.pdf'
        return path

    def _save_error_choice(self, error):
        choice = choose_modal(self, '保存未完成', str(error),
                              [('as','另存为…'),('copy','保存副本…'),('keep','继续编辑')],
                              default='keep', cancel='keep')
        return choice if choice in ('as','copy') else None

    def _save_document(self, path, copy=False):
        if not self._allow_document_write():
            return False
        while True:
            try:
                return self._try_save_document(path, copy)
            except SavePathError as error:
                action = self._save_error_choice(error)
            if action is None:
                return False
            copy = action == 'copy'
            path = self._prompt_save_path(copy)
            if not path:
                return False

    def _try_save_document(self, path, copy):
        if not self._allow_document_write():
            return False
        previous_path = self.engine.path
        released = False
        try:
            if not copy:
                self.thumb_timer.stop()
                self._render_revision = None
                released = True
                self.view.continuous.release_worker_for_save()
                self.renderer.release_document()
            saved = self.engine.save_copy(path) if copy else self.engine.save(path)
        except Exception as e:
            if released:
                try:
                    self._resume_save_preview(force_snapshot=True)
                except Exception as restore_error:
                    self._preview_error(str(restore_error))
            if isinstance(e, SavePathError):
                raise
            self.error(e)
            return False
        finally:
            self.schedule_thumbnails()

        title = '已保存副本' if copy else '已保存'
        warnings = []
        actions = ()
        self.refresh_title()
        if released:
            if self.engine.path != previous_path:
                # Save As can switch the write target without changing the PDF object or revision.
                self.agent_edits.reset()
                if self._ai_active and self._ai_active['plan'].get('pdf_tools'):
                    self._invalidate_ai('保存目标已更改，请重新发送编辑请求。')
            if self._agent is not None:
                self._agent_controller().saved_as(self.engine.path)
            if self.recovery:
                try:
                    self.recovery.saved()
                except Exception as error:
                    warnings.append('恢复记录未更新：' + str(error))
            try:
                self._resume_save_preview()
            except Exception as error:
                warnings.append('预览未能刷新：' + str(error))
                actions = self._preview_retry_actions()
        notify(self, title, '\n'.join([str(saved), *warnings]), level='alert' if warnings else 'toast',
               actions=actions, save_success=not warnings)
        return True

    def _resume_save_preview(self, force_snapshot=False):
        # Releasing the worker does not change pages. Keep current selections,
        # zoom and unapplied sidebar drafts while restoring its render requests.
        self.sync_render_document(force_snapshot=force_snapshot)
        page = self.index
        if not self.view.page_rect.isEmpty():
            self.view.replace_page_renderer(
                lambda scale, clip, done: self.renderer.request_render(page, scale, clip, done),
                async_renderer=True, preview_context=(id(self.engine.doc), self.engine.revision, page))
            self.view.continuous.layout()

    def show_updates(self):
        if self.busy:
            self.status.setText('请等待当前任务完成。')
            return
        from update_ui import UpdateDialog
        try:
            dialog = UpdateDialog(self)
            dialog.exec()
            if dialog.restart_requested and self.unsaved():
                import subprocess
                subprocess.Popen([str(dialog.install_root/'PaperDesk.exe')],
                                 creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                self._update_close_approved = True
                self.close()
        except Exception as exc:
            self.error(exc)

    def show_recovery(self):
        if self.recovery:
            self.recovery.show_records()

    def check_component(self, feature):
        if self.integrity is None:
            return True
        report = self.integrity.check(feature)
        if report.ok:
            return True
        message = report.message()
        lines = message.splitlines()
        self.status.setText(lines[1] if len(lines) > 1 else message)
        self.status.setToolTip(message)
        return False

    def check_installation(self):
        if self.integrity is None:
            self.status.setText('请在安装版中检查安装文件。')
            return
        if self._integrity_job is not None:
            return
        self.status.setText('正在校验安装文件…')
        self._integrity_job = background(lambda: self.integrity.check('all', full_hash=True))
        def finished():
            if not self._integrity_job.done():
                QTimer.singleShot(100, finished)
                return
            job, self._integrity_job = self._integrity_job, None
            if self.status.text() == '正在校验安装文件…':
                self.status.clear()
            try:
                report = job.result()
                notify(self, '安装文件检查', report.message(), level='toast' if report.ok else 'alert')
            except Exception as error:
                self.error(error)
        QTimer.singleShot(100, finished)

    def refresh_title(self):
        name = Path(self.engine.path).name if self.engine.path else '未命名文档'
        state = '只读' if self.engine.read_only else ('未保存' if self.engine.dirty else '')
        self.doc_label.setText(name + (f'  ·  {state}' if state else ''))
        mark = '（只读）' if self.engine.read_only else ''
        self.setWindowTitle(f'{"* " if self.engine.dirty else ""}{name}{mark} — PaperDesk {VERSION}')

    def _append_thumbnail(self, row, section=''):
        caption = (section + '\n' if section else '') + f'{row + 1:02d}'
        item = QListWidgetItem(caption)
        item.setData(Qt.ItemDataRole.UserRole, row)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        rect = self.engine.doc[row].rect
        self.pages.set_page_size(item, rect.width, rect.height)
        page_title = f'第 {row + 1} 页'
        item.setToolTip(f'{page_title} · {section}' if section else page_title)
        self.pages.addItem(item)

    def rebind_inline_revision(self):
        """The inline draft still belongs to the identical original page after a rollback or append."""
        revision = self.engine.revision
        for context in (self.inline_context, self.selection):
            if context is not None and context.get('page') == self.index:
                context['revision'] = revision
                if context.get('owned_text'):
                    context['owned_text'] = dict(context['owned_text'], revision=revision)

    def formula_page_appended_with_inline(self):
        """Append-only PDF edit: keep the original page's live editor and selection."""
        self.rebind_inline_revision()
        self._append_thumbnail(self.engine.page_count - 1)
        self.counter.setText(f'{self.index + 1} / {self.engine.page_count}')
        self.refresh_title()
        self.status.setText(f'公式已插入第 {self.engine.page_count} 页，可继续编辑当前文字。')
        try:
            self.sync_render_document()
            self.view.continuous.layout()
            self.schedule_thumbnails()
        except Exception as error:
            self._preview_error(str(error))

    def refresh(self, preserve_view=False, *, changed_pages=None):
        self._sync_document_mode()
        self.agent_edits.sync()
        self.agent_sidebar.set_local_recognition_available(self.engine.doc is not None and not self.engine.read_only)
        n = self.engine.page_count
        keep_items = (preserve_view and self._thumb_document is self.engine.doc
                      and self.pages.count() == n)
        try:
            self.sync_render_document()
        except Exception as error:
            self._preview_error(str(error))
        self.refresh_title()
        self.index = max(0, min(self.index, n - 1))
        if not keep_items:
            # Page identity/order may have changed. A structural refresh or a
            # new document must never inherit another page's old thumbnail.
            self.invalidate_thumbnails(clear_images=True)
            blocked = self.pages.blockSignals(True)
            try:
                self.pages.clear()
                sections = self.engine.sections() if n else {}
                for i in range(n):
                    self._append_thumbnail(i, sections.get(i, ''))
                self.pages.setCurrentRow(self.index if n else -1)
            finally:
                self.pages.blockSignals(blocked)
        # Content-only changes keep the exact list items, multi-selection and
        # scrollbar position. Old icons remain readable until workers replace
        # them; unchanged revisions (e.g. cancelling text selection) do no work.
        self.center.setCurrentIndex(1 if n else 0)
        self.schedule_thumbnails()
        self.goto_page(self.index if n else -1, preserve_view=keep_items,
                       changed_pages=changed_pages if keep_items else None)

    def sync_render_document(self, force_snapshot=False):
        """Transfer a document only after an edit, never during zoom/scroll."""
        self.formulas.invalidate_ocr()
        if getattr(self, '_search_scope', None) != (id(self.engine.doc), self.engine.revision):
            self._clear_search_results()
        if self.parallel.document is not None and (self.parallel.document is not self.engine.doc
                or self.parallel.revision != self.engine.revision):
            self.parallel.close()
        active = self._ai_active
        if active and active['document'] != (id(self.engine.doc), self.engine.revision):
            self._invalidate_ai('文档已更改，AI 请求已取消。')
        if not self.engine.page_count or (self._render_revision == self.engine.revision and not force_snapshot):
            return
        revision = self.engine.revision
        if self.engine.source_path and not self.engine.dirty and not force_snapshot:
            path, password = self.engine.source_path, self.engine._password
        else:
            path = str(Path(self._render_files.name) / f'revision-{revision}-{time.monotonic_ns()}.pdf')
            self.engine.doc.save(path, encryption=fitz.PDF_ENCRYPT_KEEP)
            password = self.engine._password
        if self.recovery and not self.engine.read_only:
            self.recovery.snapshot(path, revision)
        if not self.check_component('render'):
            return
        self.renderer.set_document(path, password, generation=revision)
        self._render_source = (path, password, id(self.engine.doc), revision)
        self._render_revision = revision
        new_document = self._thumb_document is not self.engine.doc
        self._thumb_document = self.engine.doc
        self.invalidate_thumbnails(clear_images=new_document)
        # The previous worker may be exiting; locked files are retried next edit.
        for old in Path(self._render_files.name).glob('revision-*.pdf'):
            if str(old) != path:
                try:
                    old.unlink()
                except OSError:
                    pass

    def invalidate_thumbnails(self, clear_images=False):
        self._thumb_epoch += 1
        self.renderer.cancel_pending(priority='thumbnail')
        self._thumb_requested.clear()
        self._thumb_versions.clear()
        if not clear_images:
            return
        for row in self._thumb_cache:
            if self.pages.item(row):
                self.pages.item(row).setIcon(QIcon())
        self._thumb_cache.clear()

    def schedule_thumbnails(self, *_):
        if not self._document_locked() and hasattr(self, 'thumb_timer'):
            self.thumb_timer.start(120)

    def render_thumbnails(self):
        if self._document_locked():
            return
        if not self.engine.page_count:
            return
        viewport = self.pages.viewport()
        visible = {self.pages.indexAt(QPoint(viewport.width()//2, y)).row()
                   for y in range(0, viewport.height(), 24)} - {-1}
        if not visible:
            return
        # At most the viewport plus one neighboring page; do not scan the file.
        wanted = range(max(0, min(visible)-1), min(self.engine.page_count, max(visible)+2))
        self.renderer.cancel_pending(priority='thumbnail')
        self._thumb_requested.clear()
        epoch, revision = self._thumb_epoch, self.engine.revision
        dpr = self.pages.devicePixelRatioF()
        for i in wanted:
            size_key = self.pages.thumbnail_key(i, dpr)
            if i in self._thumb_cache and self._thumb_versions.get(i) == (revision, size_key):
                self._thumb_cache.move_to_end(i)
                continue
            if len(self._thumb_requested) >= 8:
                break
            self._thumb_requested.add(i)
            scale = self.pages.thumbnail_scale(i, dpr)

            def done(result, row=i, expected_epoch=epoch, expected_revision=revision,
                     expected_size=size_key, ratio=dpr):
                if expected_epoch != self._thumb_epoch or expected_revision != self.engine.revision:
                    return
                if not self.pages.item(row) or self.pages.thumbnail_key(row) != expected_size:
                    return
                self._thumb_requested.discard(row)
                if result.get('error'):
                    return
                img = QImage(result['samples'], result['width'], result['height'],
                             result['stride'], QImage.Format.Format_RGB888).copy()
                pm = QPixmap.fromImage(img)
                pm.setDevicePixelRatio(ratio)
                icon = QIcon(pm)
                self.pages.item(row).setIcon(icon)
                self._thumb_cache[row] = icon
                self._thumb_versions[row] = (expected_revision, expected_size)
                if row == self.index and self.view.page_transition_pending:
                    self.view.set_page_preview(pm, preview_context=(id(self.engine.doc), expected_revision, row))
                self._thumb_cache.move_to_end(row)
                while len(self._thumb_cache) > 48:
                    old_row, _ = self._thumb_cache.popitem(last=False)
                    self._thumb_versions.pop(old_row, None)
                    if self.pages.item(old_row):
                        self.pages.item(old_row).setIcon(QIcon())
            self.renderer.request_render(i, scale, None, done, priority='thumbnail')

    def _pdf_link_at(self, point):
        doc = self.engine.doc
        if (doc is None or self._document_locked() or self.view.page_transition_pending
                or self._view_source_identity != (id(doc), self.index)):
            return None
        key = (id(doc), self.engine.revision, self.index)
        if key != self._link_page_key:
            from pdf_links import page_links
            self._page_links = page_links(doc, self.index)
            self._link_page_key = key
        pos = fitz.Point(point.x(), point.y()) if isinstance(point, QPointF) else fitz.Point(point)
        return next((link for link in self._page_links if pos in fitz.Rect(link['rect'])), None)

    def _follow_pdf_link(self, point):
        link = self._pdf_link_at(point)
        if link is None:
            return
        key = self._link_page_key
        if link['kind'] == 'uri':
            url = QUrl(link['uri'], QUrl.ParsingMode.StrictMode)
            if not url.isValid() or url.scheme().lower() not in ('http', 'https') or not url.host():
                return
            choice = choose_modal(self, '打开外部链接？', url.toString(QUrl.ComponentFormattingOption.FullyEncoded),
                                  [('cancel', '取消'), ('open', '在浏览器中打开')], default='cancel', cancel='cancel')
            if choice == 'open' and key == (id(self.engine.doc), self.engine.revision, self.index):
                if not QDesktopServices.openUrl(url):
                    self.error('无法启动默认浏览器。请检查系统的默认浏览器设置。')
            return
        row = link['page']
        if row != self.index:
            if self.view.has_inline or self._sidebar_text_draft():
                self.status.setText('请先完成当前文字编辑，再跳转到其他页。')
                return
            self.pages.setCurrentRow(row)
        if self._view_source_identity != (key[0], row):
            return
        page = self.view.page_rect
        visible = self.view.mapToScene(self.view.viewport().rect()).boundingRect()
        x, y = link['point'] or (page.left(), page.top())
        # Leave room to read the lines following the destination. Keep the
        # viewport center on the target page in continuous scrolling mode.
        def axis(position, start, length, span):
            if span >= length:
                return start + length / 2
            return max(start + span / 2, min(start + length - span / 2, position + .38 * span))
        self.view.centerOn(axis(x, page.left(), page.width(), visible.width()),
                           axis(y, page.top(), page.height(), visible.height()))
        self.view.flush_render()

    def current_page_preview(self, row):
        source = self._render_source
        if not source or source[2:] != (id(self.engine.doc), self.engine.revision):
            return None
        nav = self.view.continuous
        preview = nav.current_preview(row)
        if preview is not None:
            return preview
        if self._thumb_versions.get(row, ())[:1] == (self.engine.revision,):
            icon = self._thumb_cache.get(row)
            sizes = icon.availableSizes() if icon is not None else ()
            if sizes:
                image = icon.pixmap(sizes[-1])
                image.setDevicePixelRatio(1)
                return image
        return None

    def goto_page(self, row, preserve_view=False, *, changed_pages=None):
        self.history_feedback.clear()
        if row != self.index and hasattr(self, 'agent_edits'):
            self.agent_edits.toggled(False)
        self._clear_agent_location()
        self._text_profile_timer.stop()
        if self.view.has_inline and not self.commit_inline(refresh=False):
            self.pages.blockSignals(True)
            self.pages.setCurrentRow(self.index)
            self.pages.blockSignals(False)
            return
        self.view.finish_original_selection()
        self._text_box_target = None
        self._clear_image_target()
        self._pending_image_activation = None
        self.view.clear_region_selection()
        if row < 0 or row >= self.engine.page_count:
            self.formulas.quick_context_changed()
            self.counter.setText('0 / 0')
            self.view.clear_page()
            if getattr(self.view, 'continuous', None):
                self.view.continuous.shutdown()
            self._view_source_identity = None
            self.update_ocr_list()
            return
        self.index = row
        self.formulas.quick_context_changed()
        self.formulas.invalidate_ocr()
        if self._view_source_identity != (id(self.engine.doc), row):
            if self._view_source_identity and self._view_source_identity[0] != id(self.engine.doc):
                self.view.clear_page()
                self._view_source_identity = None
            preserve_view = False
        self._page_text_style = self.engine.page_text_defaults(row, cached_only=True)
        self._set_tool_mode(self._base_mode)
        self.selection = None
        self._sidebar_style_delta.clear()
        self._show_text_format(self._new_text_style())
        self._last_selected_text = ''
        self.text_edit.clear()
        self.selection_label.clear()
        try:
            self.sync_render_document()
            if not self.check_component('render'):
                self.view.clear_page()
                self._view_source_identity = None
                return
            p = self.engine.doc[row]
            render = lambda scale,clip,done,page_index=row: self.renderer.request_render(page_index,scale,clip,done)
            if (preserve_view and self._view_rotation == p.rotation
                    and self.view.page_rect == QRectF(0,0,p.rect.width,p.rect.height)):
                if self.view.mark is not None:
                    mark, self.view.mark = self.view.mark, None
                    self.view.scene().removeItem(mark)
                self.view.replace_page_renderer(render, async_renderer=True,
                    preview_context=(id(self.engine.doc), self.engine.revision, row))
            else:
                self.view.set_page_source((0,0,p.rect.width,p.rect.height), render, async_renderer=True,
                    preview_context=(id(self.engine.doc), self.engine.revision, row),
                    initial_preview=self.current_page_preview(row))
            self._view_rotation = p.rotation
            self._view_source_identity = (id(self.engine.doc), row)
            self.view.continuous.layout(changed_pages=changed_pages)
            self.schedule_thumbnails()
            self.counter.setText(f'{row + 1} / {self.engine.page_count}')
            self.status.setText('就绪')
            self.update_ocr_list()
        except Exception as e:
            self.view.clear_page()
            self._view_source_identity = None
            self.error(e)
            return
        self.parallel.source_page(row)

    def _request_page_text_profile(self):
        if (self.engine.read_only or not self.engine.page_count or self.view.page_transition_pending or self.view.page_rect.isEmpty()
                or self._local_ocr_closing):
            return
        if self.renderer.busy or self.renderer.queued or self.view.render_busy or self.view.start is not None:
            self._text_profile_timer.start()
            return
        document, revision, row = self.engine.doc, self.engine.revision, self.index
        if self.renderer.generation != revision:
            return
        key = (id(document), revision, row)
        if (key in self._text_profile_failed
                or (self._text_profile_pending and self._text_profile_pending[0] == key)
                or self.engine.cached_text_profile(row) is not None):
            return
        pending = (key, object())
        self._text_profile_pending = pending

        def done(result):
            if self._text_profile_pending is pending:
                self._text_profile_pending = None
            if result.get('error') and not result.get('cancelled'):
                self._text_profile_failed.add(key)
                if len(self._text_profile_failed) > 32:
                    self._text_profile_failed = {key}
            if (self.engine.doc is not document or self.engine.revision != revision
                    or self.index != row or result.get('generation') != revision or result.get('error')):
                return
            try:
                accepted = self.engine.accept_text_profile(
                    row, result['profile'], expected_document=document, expected_revision=revision)
            except (ValueError, TypeError, KeyError):
                return
            if accepted:
                self._page_text_style = self.engine.page_text_defaults(row, cached_only=True)
                if (not self.view.has_inline and not self.selection
                        and not self._text_defaults_override and not self.text_edit.toPlainText()):
                    self._show_text_format(self._new_text_style())

        self.renderer.request_text_profile(row, done)

    def update_ocr_list(self):
        self.ocr_list.clear()
        for line in self.ocr_lines.get(self.index, []):
            self.ocr_list.addItem(line['text'])
        rows = self.ocr_list.count()
        has_results = bool(rows)
        self.ocr_list.setVisible(has_results)
        if rows:
            row_height = max(self.ocr_list.sizeHintForRow(0), self.ocr_list.fontMetrics().height())
            self.ocr_list.setFixedHeight(min(rows, 3) * row_height + 2 * self.ocr_list.frameWidth())
        self.ocr_layer_btn.setEnabled(has_results)
        self.ocr_layer_btn.setVisible(has_results)
        self.ocr_layer_btn.setToolTip(
            '将本页识别结果加入 PDF，保留原有画面' if has_results
            else '先点击 Windows OCR，获取当前页识别结果')

    def _region_changed(self, bounds):
        if bounds is not None and not self._allow_document_write():
            return
        self.ocr_popup.set_region(bounds)
        if bounds is None:
            if self._pending_region is not None:
                self.cancel_region_ocr()
            else:
                self._discard_region_request()
        else:
            self.start_region_ocr()

    def _apply_region_action(self, action, bounds):
        if (self.view.mode != 'region_select' or not self._page_ready_for_edit()
                or not self._require_writable_doc(commit=False)):
            return
        if self._sidebar_text_draft() or self.view.has_inline:
            self.status.setText('请先完成或取消文字编辑。')
            return
        page = self.engine.doc[self.index]
        display = fitz.Rect(bounds) & page.rect
        if display.is_empty:
            return
        rect = display * page.derotation_matrix
        if action == 'highlight':
            self.edit(lambda: self.engine.highlight_region(self.index, rect),
                      preserve_view=True, annotation_only=True)
        elif action == 'formula':
            self.formulas.open_selected_region(rect)
        elif action == 'agent_tag' and self._agent_controller().tag_region(self.index, rect):
            self.view.mark_region_tagged()
            self.show_panel(1)
            self.ai_tabs.setCurrentIndex(0)
            self.ai_prompt.setFocus(Qt.FocusReason.OtherFocusReason)

    def toggle_parallel_reader(self):
        if self.parallel.document is not None:
            self.parallel.close()
            return
        self.parallel_button.setChecked(False)
        if not self._allow_document_copy() or not self.require_doc(commit=False):
            return
        if self.view.has_inline or self._sidebar_text_draft():
            self.status.setText('请先完成或取消文字编辑。')
            return
        if self.ai_busy or self.ai_ocr.busy:
            self.status.setText('请先结束当前 AI 请求。')
            return
        try:
            settings = self.ai_request_settings()
            model = settings[1]
            count = self.engine.page_count
            source = (self.engine.doc, self.engine.revision, count, self.index)
            decision = choose_modal(self, '同屏翻译',
                f'将向 {model} 发送页面文字，按 API 用量计费。逐页翻译只处理翻到的页面；'
                f'全文翻译会依次处理整份 PDF（共 {count} 页），可能消耗较多额度。',
                [('page', '逐页翻译'), ('full', '全文翻译'), ('cancel', '取消')],
                default='cancel', cancel='cancel')
            if decision in ('page', 'full'):
                if getattr(self, 'send_guard', None):
                    if (source != (self.engine.doc, self.engine.revision, self.engine.page_count, self.index)
                            or settings != self.ai_request_settings()):
                        raise ValueError('文档或模型已切换，请重新开始同屏翻译。')
                    self.send_guard.parallel(settings, decision)
                self.parallel.start(decision)
                self.parallel_button.setChecked(True)
        except Exception as error:
            self.error(error)

    def _reset_formula_sidebar(self):
        self.formulas.quick_context_changed()
        self.formula_quick_edit.clear_draft()

    def _show_formula_sidebar(self, *_):
        self.show_panel(0)
        self.formula_quick_edit.toggle_button.setChecked(True)
        source = self.formula_quick_edit.source_edit
        self.editor_panel_scroll.widget().layout().activate()
        self.editor_panel_scroll.ensureWidgetVisible(source, 0, 6)
        source.setFocus(Qt.FocusReason.OtherFocusReason)

    def show_panel(self, tab):
        if tab == 0 and not self._allow_document_write():
            return
        if tab == 1 and not self._allow_document_copy():
            return
        self.dock.show()
        self.right_sidebar.set_expanded(True)
        self.panel.setCurrentIndex(tab)

    def undo_action(self):
        if not self._allow_document_write():
            return
        self.view.clear_stroke_previews()
        if self.view.has_inline:
            self.view.inline_editor.undo()
        else:
            self._navigate_history(redo=False)

    def redo_action(self):
        if not self._allow_document_write():
            return
        self.view.clear_stroke_previews()
        if self.view.has_inline:
            self.view.inline_editor.redo()
        else:
            self._navigate_history(redo=True)

    def _navigate_history(self, *, redo):
        engine = self.engine
        available = engine.can_redo if redo else engine.can_undo
        keep = (self.parallel.document is not None and available
                and (self.parallel.redo_pages if redo else self.parallel.undo_pages))
        before = engine.visual_revision
        row = self.index
        previous = self.history_feedback.capture() if available else None
        page_xref = engine.doc.page_xref(row) if previous else None
        mode = 'redo' if redo else 'undo'
        if self.edit(engine.redo if redo else engine.undo, annotation_only=mode if keep else False):
            if (previous and before != engine.visual_revision and row == self.index
                    and row < engine.page_count and page_xref == engine.doc.page_xref(row)):
                self.history_feedback.expect(previous)
            self.agent_edits.history_changed(before, engine.visual_revision, redo=redo)

    def escape_action(self):
        if self.pages.cancel_drag():
            return
        if self.formula_quick_edit.cancel_session():
            return
        self._clear_agent_location()
        self._base_mode = 'select'
        self._text_box_target = None
        self._clear_image_target()
        if self.view.has_inline:
            self.cancel_inline()
        else:
            self.status.setText('就绪')
        self.view.finish_original_selection()
        self.view.clear_region_selection()
        self._last_selected_text = ''
        self.selection = None
        self._sidebar_style_delta.clear()
        self._show_text_format(self._new_text_style())
        self.selection_label.clear()
        self.text_edit.clear()
        self._set_tool_mode('select')

    def start_inline(self, selection, *, restored=None):
        if not self._allow_document_write() or self.view.has_inline or not self._page_ready_for_edit():
            return
        p = self.engine.doc[self.index]
        if selection['kind']=='text' and (selection.get('orientation_risk') or
                                           (p.rotation and not selection.get('owned_text'))):
            self.status.setText('旋转文字无法直接编辑，可插入文本框。')
            return
        if selection['kind'] == 'text' and selection.get('math_risk'):
            self.status.setText('此处含公式或特殊字形，请使用公式工具。')
            return
        if selection.get('unknown_font'):
            self.status.setText('原字体无法嵌入，请先在格式栏明确选择字体。')
            return
        self.view.finish_original_selection()
        self.view.clear_region_selection()
        if self.view.mark is not None:
            mark, self.view.mark = self.view.mark, None
            self.view.scene().removeItem(mark)
        context = dict(selection)
        style = self._selection_text_style(selection)
        context.update(page=self.index, revision=self.engine.revision, style=style,
                       original_size=style['size'], original_color=tuple(style['color']))
        context['default_size_pending'] = bool(selection['kind'] == 'newtext' and restored is None
            and not selection.get('text') and not selection.get('runs')
            and 'size' not in self._text_defaults_override and 'size' not in self._sidebar_style_delta)
        self.inline_context = context
        r = (fitz.Rect(restored['rect']) if restored else
             fitz.Rect(selection['rect']) * p.rotation_matrix)
        native_text = selection['kind'] == 'text' and 'owned_text' not in selection
        if selection['kind']=='text':
            self.view.replace_page_renderer(
                lambda scale,clip,done,page_index=self.index,rect=tuple(selection['rect']):
                    self.renderer.request_render(page_index,scale,clip,done,hide_rect=rect), async_renderer=True)
        draft = restored or selection
        editor = self.view.begin_inline(list(r), draft.get('text',''), style=draft.get('style') or style,
                                        runs=draft.get('runs'), auto_grow=True, page=self.index,
                                        wait_for_render=selection['kind']=='text',
                                        geometry_editable=not native_text, preserve_lines=native_text)
        if editor is None:
            self.inline_context = None
            return
        self._set_tool_mode('select')
        context['initial_rect'] = list(restored['initial_rect'] if restored else self.view.inline_rect())
        # QTextDocument normalizes NBSP to ordinary spaces in toPlainText().
        # Opening an editor and leaving it unchanged must never rewrite a PDF.
        context['initial_text'] = restored['initial_text'] if restored else self.view.inline_text()
        context['initial_runs'] = ([{**run, 'style': {**run['style'], 'color': tuple(run['style']['color'])}}
                                    for run in restored['initial_runs']] if restored else
                                   [] if selection.get('font_conversion') else self.view.inline_runs())
        context['initial_style'] = ({**restored['initial_style'], 'color': tuple(restored['initial_style']['color'])}
                                    if restored else
                                    self._inline_document_style(context['initial_runs'], style))
        self.view.inline_editor.textChanged.connect(self.inline_text_changed)
        self.view.inline_editor.selectionChanged.connect(self.inline_selection_changed)
        self.status.clear()

    def resume_inline_draft(self, draft):
        if self.view.has_inline or self.formulas.dialog is not None or self._document_locked():
            self.status.setText('请先完成或取消当前编辑。')
            return False
        index = draft['page']
        if not 0 <= index < self.engine.page_count:
            self.status.setText('草稿所在页已不存在。')
            return False
        style = normalize_style(draft['style'])
        runs = normalize_runs(draft['text'], style, draft['runs'])
        source = fitz.Rect(draft['source_rect'])
        owned_id = draft.get('owned_id')
        owned = next((item for item in self.engine.owned_objects(index)
                      if item['id'] == owned_id and item['kind'] == 'text' and item['supported']), None) if owned_id else None
        if owned_id and (owned is None or fitz.Rect(owned['rect']) != source):
            self.status.setText('原文本框已变化，草稿仍可复制。')
            return False
        self.pages.setCurrentRow(index)
        if self.index != index:
            return False
        if not self._page_ready_for_edit():
            self.status.setText('正在显示草稿所在页。请稍后点击「继续编辑」。')
            return False
        selection = dict(kind=draft['selection_kind'], rect=list(source), text=draft['initial_text'],
                         style=draft['initial_style'], rotate=draft.get('rotate', 0),
                         page=index, revision=self.engine.revision, label='恢复的文字草稿')
        if owned is not None:
            selection['owned_text'] = owned
        self.mark_selection(selection)
        self.start_inline(selection, restored={**draft, 'style': style, 'runs': runs})
        if not self.view.has_inline:
            return False
        editor = self.view.inline_editor
        cursor = editor.textCursor()
        limit = editor.document().characterCount() - 1
        cursor.setPosition(min(limit, max(0, draft.get('cursor_anchor', 0))))
        cursor.setPosition(min(limit, max(0, draft.get('cursor_position', 0))), QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        self.inline_text_changed()
        return True

    def original_selection_changed(self, payload):
        self._last_selected_text = payload.get('text', '')
        if self.selection and (payload.get('multi_block') or self.selection.get('kind') == 'text_range'):
            if self.selection.get('kind') == 'text':
                self.selection = {key: self.selection[key] for key in ('revision', 'page')}
                self.selection['kind'] = 'text_range'
                self._text_box_target = None
                self._sidebar_style_delta.clear()
                self.selection_label.setText('跨段选字')
                self.text_edit.clear()
            self.status.clear()
            return
        if self.selection and self.selection.get('kind') == 'text' and not self.view.has_inline:
            text = self.selection['text']
            start, end = (self._codepoint_offset(text, payload.get(key, 0)) for key in ('start', 'end'))
            runs = self.selection.get('runs') or []
            active = [run['style'] for run in runs if run['start'] < end and run['end'] > start]
            if start == end:
                active = [run['style'] for run in runs if run['start'] <= start < run['end']] or [
                    run['style'] for run in runs[-1:]]
            if active:
                styles = [{**style, **self._sidebar_style_delta} for style in active]
                mixed = {key for key, value in styles[0].items()
                         if any(style[key] != value for style in styles[1:])}
                self._show_text_format({'style': styles[0], 'mixed': mixed})
        self.status.clear()

    def edit_original_selection(self, payload):
        if not self._allow_document_write() or not self._page_ready_for_edit():
            return
        selection = self.selection
        if not selection or selection.get('kind') != 'text' or self._document_locked():
            return
        if selection.get('revision') != self.engine.revision:
            self.view.finish_original_selection()
            return
        if selection.get('math_risk'):
            self.status.setText('此处含公式或特殊字形；可按原位置选择与高亮，改写请使用右侧面板确认。')
            return
        if selection.get('orientation_risk') or (self.engine.doc[self.index].rotation and not selection.get('owned_text')):
            self.status.setText('此处文字带旋转；可按原位置选择与高亮，新增文字可使用文本框。')
            return
        operation = payload.get('operation')
        if operation not in ('insert', 'paste', 'backspace', 'delete', 'ime'):
            return
        editor = self._open_original_inline(selection, payload)
        if editor is None:
            return
        cursor = editor.textCursor()
        if operation == 'ime':
            event = QInputMethodEvent(payload.get('preedit_text', ''), payload.get('ime_attributes', []))
            event.setCommitString(payload.get('insert_text', ''), int(payload.get('replacement_start', 0)),
                                  int(payload.get('replacement_length', 0)))
            QApplication.sendEvent(editor, event)
        else:
            if operation in ('insert', 'paste'):
                cursor.insertText(payload.get('insert_text', ''))
            elif operation == 'backspace':
                cursor.deletePreviousChar()
            else:
                cursor.deleteChar()
            editor.setTextCursor(cursor)
        editor.setFocus(Qt.FocusReason.OtherFocusReason)

    def _open_original_inline(self, selection, payload):
        start_offset = 0
        owned = self.engine.object_at(self.index, selection['rect'])
        if owned is not None:
            if owned['kind'] != 'text' or not owned['supported']:
                self.status.setText(owned['reason'] or '请使用公式工具编辑此对象。')
                return
            source = owned['source']['text'].replace('\r\n', '\n').replace('\r', '\n')
            normalized = source.replace('\xa0', ' ')
            paragraph = selection['text'].replace('\xa0', ' ')
            begin = normalized.find(paragraph)
            if begin < 0 or normalized.find(paragraph, begin + 1) != -1:
                self.status.setText('请通过「文本框」在编辑面板修改完整文字。')
                return
            start_offset = utf16_length(source[:begin])
            selection = self._owned_text_selection(owned)
            self.mark_selection(selection)
        self.start_inline(dict(selection))
        if not self.view.has_inline:
            return None
        editor = self.view.inline_editor
        cursor = editor.textCursor()
        limit = editor.document().characterCount() - 1
        cursor.setPosition(max(0, min(limit, start_offset + int(payload.get('anchor', 0)))))
        cursor.setPosition(max(0, min(limit, start_offset + int(payload.get('position', 0)))),
                           QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        return editor

    def inline_text_changed(self):
        if not self.view.has_inline:
            return
        self.view.clear_region_selection()
        text = self.view.inline_text()
        context = self.inline_context
        if context and context.get('default_size_pending') and text.strip():
            context['default_size_pending'] = False
            style = self.view.inline_style()['style']
            suggested = self.engine.suggest_text_style(self.index, text, style=style)
            if suggested is not None:
                editor = self.view.inline_editor
                cursor = editor.textCursor()
                editor.selectAll()
                self.view.apply_inline_style({'size': suggested['size']})
                editor.setTextCursor(cursor)
                context['style'] = suggested
        if self.text_edit.toPlainText() != text:
            self.text_edit.blockSignals(True)
            self.text_edit.setPlainText(text)
            self.text_edit.blockSignals(False)

    def inline_selection_changed(self):
        if self.view.has_inline:
            self._last_selected_text = self.view.inline_editor.textCursor().selectedText().replace('\u2029','\n')

    def sidebar_text_changed(self):
        if not self.view.has_inline:
            return
        old, new = self.view.inline_text(), self.text_edit.toPlainText()
        if old == new:
            return
        # Mirror only the edited span. Resetting the document would erase runs.
        start, old_end, new_end = self._text_edit_span(old, new)
        editor = self.view.inline_editor
        cursor = editor.textCursor()
        cursor.setPosition(utf16_length(old[:start]))
        cursor.setPosition(utf16_length(old[:old_end]), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(new[start:new_end])

    @staticmethod
    def _text_edit_span(old, new):
        limit = min(len(old), len(new))
        start = 0
        while start < limit and old[start] == new[start]:
            start += 1
        tail = 0
        while tail < limit - start and old[-tail-1] == new[-tail-1]:
            tail += 1
        return start, len(old)-tail, len(new)-tail

    @staticmethod
    def _codepoint_offset(text, utf16_offset):
        return len(text.encode('utf-16-le')[:max(0, utf16_offset)*2].decode('utf-16-le', errors='ignore'))

    def _new_text_style(self):
        base = self._page_text_style if self.engine.page_count else DEFAULT_TEXT_STYLE
        return {**base, **self._text_defaults_override}

    def _selection_text_style(self, selection):
        base = selection.get('style') or self._new_text_style()
        return {**base, **self._sidebar_style_delta}

    def _show_text_format(self, payload):
        self.text_format.set_style(payload)
        style = payload.get('style', payload)
        capability = self.engine.font_style_capabilities(style['font_family'])
        for key, caption, other in (('bold', '粗体', 'italic'), ('italic', '斜体', 'bold')):
            control = self.text_format.buttons[key]
            supported = capability['bold_italic' if style.get(other) else key]
            control.setEnabled(supported or style.get(key, False))
            control.setToolTip(caption if supported else capability['reason'])

    def _selected_inline_styles(self):
        editor = self.view.inline_editor
        cursor = editor.textCursor()
        if not cursor.hasSelection():
            return [self.view.inline_style()['style']]
        text = editor.toPlainText()
        start, end = (self._codepoint_offset(text, p) for p in (cursor.selectionStart(), cursor.selectionEnd()))
        return [run['style'] for run in self.view.inline_runs()
                if run['start'] < end and run['end'] > start] or [self.view.inline_style()['style']]

    @staticmethod
    def _inline_document_style(runs, default):
        return dict(runs[0]['style'] if runs else default)

    def update_inline_style(self, changes):
        if not self._allow_document_write():
            return
        inline = self.view.has_inline
        opening_with_fallback = False
        if inline and 'size' in changes and self.inline_context is not None:
            self.inline_context['default_size_pending'] = False
        selection = self.selection if self.selection and self.selection.get('kind') in ('text', 'newtext') else None
        if not inline and selection and selection['kind'] == 'text':
            if self._document_locked() or selection.get('revision') != self.engine.revision:
                self.status.setText('文档已变化，请重新选择文字。')
                return
            if (selection.get('math_risk') or selection.get('orientation_risk')
                    or (self.engine.doc[self.index].rotation and not selection.get('owned_text'))):
                self._show_text_format(self._selection_text_style(selection))
                self.status.setText('此处含公式、特殊字形或旋转文字，无法直接设置格式。')
                return
            if selection.get('unknown_font'):
                family = changes.get('font_family')
                paragraph = selection.get('paragraph')
                if not family or paragraph is None:
                    self._show_text_format(self._selection_text_style(selection))
                    self.status.setText('原字体无法嵌入，请先在格式栏明确选择字体。')
                    return
                style, runs = self._original_text_format(paragraph, font_family=family)
                if style is None:
                    self.status.setText('选定字体无法用于此段文字。')
                    return
                selection = {**selection, 'style': style, 'runs': runs,
                             'unknown_font': False, 'font_conversion': True}
                opening_with_fallback = True
            payload = self.view.original_selection_payload()
            sidebar_text = self.text_edit.toPlainText()
            if sidebar_text != selection.get('text', ''):
                if opening_with_fallback:
                    self.selection = selection
                    self._show_text_format(self._selection_text_style(selection))
                    self.status.clear()
                    return
                self.status.setText('请先应用或取消侧栏文字草稿。')
                self._show_text_format(self._selection_text_style(selection))
                return
            if payload is not None:
                if self._open_original_inline(selection, payload) is None:
                    return
            else:
                self.start_inline(selection)
                if not self.view.has_inline:
                    return
                self.view.inline_editor.selectAll()
            inline = True
        current = self.view.inline_style() if inline else (
            self._selection_text_style(selection) if selection else self._new_text_style())
        styles = self._selected_inline_styles() if inline else [current]
        changes = dict(changes)
        if 'font_family' in changes:
            capability = self.engine.font_style_capabilities(changes['font_family'])
            for key in ('bold', 'italic'):
                if not capability[key]:
                    changes[key] = False
            if not capability['bold_italic'] and any(
                    changes.get('bold', style['bold']) and changes.get('italic', style['italic']) for style in styles):
                changes['italic'] = False
        try:
            for style in styles:
                normalize_style(changes, style)
        except ValueError as error:
            self._show_text_format(current)
            self.status.setText(str(error))
            return
        if inline:
            if not opening_with_fallback and self.inline_context is not None and any(
                    style[key] != value for style in styles for key, value in changes.items()):
                self.inline_context['format_edited'] = True
            self.view.apply_inline_style(changes)
            self.view.inline_editor.setFocus(Qt.FocusReason.OtherFocusReason)
        elif selection:
            self._sidebar_style_delta.update(changes)
            self._show_text_format(self._selection_text_style(selection))
        else:
            self._text_defaults_override.update(changes)
            self._show_text_format(self._new_text_style())

    def commit_inline(self, refresh=True):
        if not hasattr(self,'view') or not self.view.has_inline:
            return True
        if not self._allow_document_write():
            return False
        s = self.inline_context
        if not s or self._document_locked():
            return False
        text = self.view.inline_text()
        excerpt = self.view.inline_editor.textCursor().selectedText().replace('\u2029','\n')
        page = self.engine.doc[s['page']]
        display_rect = fitz.Rect(self.view.inline_rect())
        geometry_changed = max(abs(a-b) for a,b in zip(display_rect,s['initial_rect'])) >= .05
        r = display_rect * page.derotation_matrix if geometry_changed else fitz.Rect(s['rect'])
        original = fitz.Rect(s['rect'])
        same_rect = max(abs(a-b) for a,b in zip(r,original)) < .05
        runs = self.view.inline_runs()
        style = self._inline_document_style(runs, s['style'])
        unchanged = (text == s['initial_text'] and same_rect
                     and style == s['initial_style'] and runs == s['initial_runs'])
        revision = self.engine.revision
        owned = s.get('owned_text')
        local_edit = (owned is None and s['kind'] == 'text' and not geometry_changed
                      and not s.get('format_edited') and text != s['initial_text'])
        try:
            if not unchanged:
                if self.view.inline_overflow and text.strip():
                    self.status.setText('文字超出页边界，草稿已保留。请扩大文本框或缩短内容。')
                    return False
                if owned is not None:
                    owned = self.engine.edit_owned_text(owned, text, style=style, runs=runs, target_rect=r)
                elif s['kind']=='text':
                    source = {'original_text': s['initial_text']} if local_edit else {}
                    owned = self.engine.replace_text_at(s['page'], original, r, text, rotate=s.get('rotate',0),
                                                        style=style, runs=runs,
                                                        expected_revision=s['revision'],
                                                        **source)
                elif text.strip():
                    owned = self.engine.add_text(s['page'], r, text, rotate=s.get('rotate',0), style=style, runs=runs)
                self.ocr_lines.clear()
                self._clear_search_results()
        except Exception as e:
            self.status.setText('替换未能保留原排版，草稿已保留。' if local_edit else
                                '文字尚未提交：可扩大文本框、缩小字号，或按 Esc 取消。')
            self.error(e)
            return False
        self.view.finish_inline(restore_base=True)
        self.inline_context=None
        self._set_tool_mode(self._base_mode)
        if refresh:
            if self.engine.revision != revision:
                self.refresh(preserve_view=True, changed_pages={self.index})
            else:
                self.goto_page(self.index, preserve_view=True)
        if owned is not None:
            s = self._owned_text_selection(owned)
        elif local_edit:
            # Local edits preserve the PDF content instead of creating an
            # owned box. Rebuild selection offsets from the new native glyphs.
            self.selection = None
            if refresh and (point := s.get('pick_point')) and (paragraph := self._paragraph_at(point)):
                self._pick_paragraph(paragraph, point)
            else:
                self.selection_label.clear()
                self.text_edit.clear()
            return True
        elif not text.strip():
            self.selection = None
            self.selection_label.clear()
            return True
        else:
            s.update(kind='text', rect=list(r), text=text, style=style, runs=runs)
        self.selection=s
        self._sidebar_style_delta.clear()
        self._show_text_format(self._selection_text_style(s))
        self._last_selected_text=excerpt
        self.text_edit.blockSignals(True)
        self.text_edit.setPlainText(text)
        self.text_edit.blockSignals(False)
        return True

    def cancel_inline(self):
        if not self.view.has_inline:
            return
        self.view.finish_inline(restore_base=True)
        self.inline_context=None
        self._set_tool_mode(self._base_mode)
        self.goto_page(self.index, preserve_view=True)
        self.status.setText('已取消文字修改。')

    def _choose_marker_shape(self, shape):
        if not self._allow_document_write():
            return False
        if self.view.has_inline or self._sidebar_text_draft():
            self.status.setText('请先完成或取消文字编辑。')
            return False
        self.view.set_marker_shape(shape)
        self._set_tool_mode('highlight')
        self.view.setFocus(Qt.FocusReason.OtherFocusReason)
        return True

    def _draw_marker_rect(self, bounds):
        if (self.view.mode != 'highlight' or self.view.marker_shape != 'rect'
                or not self._page_ready_for_edit() or not self._require_writable_doc()):
            return
        page = self.engine.doc[self.index]
        display = fitz.Rect(bounds) & page.rect
        if display.is_empty:
            return
        rect = display * page.derotation_matrix
        self._set_tool_mode(self._base_mode)
        self.edit(lambda: self.engine.highlight_region(self.index, rect),
                  preserve_view=True, annotation_only=True)

    def draw_stroke(self, points):
        if not self._page_ready_for_edit() or not self._require_writable_doc():
            return
        if len(points)<2:
            self.status.setText('未绘制笔迹。')
            return
        matrix=self.engine.doc[self.index].derotation_matrix
        mapped=[list(fitz.Point(*xy)*matrix) for xy in points]
        straight = self.view.marker_shape == 'line'
        self._set_tool_mode(self._base_mode)
        token = self.view.claim_stroke_preview()
        def commit():
            self.engine.add_highlighter_stroke(self.index, mapped, straight=straight)
            self.view.commit_stroke_preview(token, (id(self.engine.doc), self.engine.revision, self.index))
        if not self.edit(commit, preserve_view=True, annotation_only=True):
            self.view.discard_stroke_preview(token)

    def selection_action(self, action, payload):
        if action in ('copy', 'agent_tag', 'ai_translate'):
            if not self._allow_document_copy():
                return
        elif not self._allow_document_write():
            return
        if not self._page_ready_for_edit():
            return
        text=payload.get('text','')
        if not text:
            return
        self._last_selected_text=text
        if action == 'formula':
            self.formulas.convert_text_selection(payload)
        elif action=='copy':
            QApplication.clipboard().setText(text)
            self.status.setText('已复制选中的文字。')
        elif action=='ai_translate':
            self.translate_with_ai(payload)
        elif action == 'agent_tag':
            reference = dict(payload)
            if reference.get('page') is None:
                reference['page'] = self.index
            if self._agent_controller().tag(reference):
                self.show_panel(1)
                self.ai_tabs.setCurrentIndex(0)
        elif action == 'text_box':
            self.select_text_box()
        elif action=='highlight':
            context=dict(self.inline_context or self.selection or {})
            if not context or not self.commit_inline():
                return
            page=self.engine.doc[context.get('page',self.index)]
            if payload.get('source') == 'pdf':
                if context.get('revision') != self.engine.revision:
                    self.status.setText('文档已更新，请重新选择文字。')
                    return
                quads = []
                for value in payload.get('quads', []):
                    points = [value[i:i+2] for i in range(0, 8, 2)] if len(value) == 8 else value
                    quads.append(fitz.Quad(points))
                self.view.finish_original_selection()
            else:
                bounds=fitz.Rect(self.selection['rect'])
                quads=[r.quad for r in selection_rectangles(page,bounds,payload)]
            if not quads:
                self._set_tool_mode('highlight_text')
                self.view.setFocus(Qt.FocusReason.OtherFocusReason)
                self.status.setText('请选择要高亮的文字。')
                return
            self.edit(lambda:self.engine.highlight_quads(context.get('page',self.index),quads), preserve_view=True, annotation_only=True)

    def mode(self, mode):
        if mode not in ('pan', 'select') and not self._allow_document_write():
            return
        if mode in self.base_mode_buttons:
            self.set_base_mode(mode)
            return
        if self.view.has_inline or (mode == 'text' and self._sidebar_text_draft()):
            self.status.setText('请先完成或取消文字编辑。')
            self._sync_tool_state()
            return
        if mode == 'text' and self._text_box_target is not None:
            self.set_base_mode(self._base_mode)
            return
        target = self._base_mode if mode == self.view.mode else mode
        self._set_tool_mode(target)
        self.view.setFocus(Qt.FocusReason.OtherFocusReason)

    def _sidebar_text_draft(self):
        return self.selection and self.selection.get('kind') in ('text', 'newtext', 'ocr', 'annotation') and (
            self.text_edit.document().isModified() or self._sidebar_style_delta)

    def set_base_mode(self, mode):
        if mode not in ('pan', 'select') and not self._allow_document_write():
            return
        self._base_mode = mode
        if self._text_box_target is not None:
            self._text_box_target = None
            self.selection = None
            self.selection_label.clear()
            self.text_edit.clear()
        self.view.clear_original_text_box()
        self._set_tool_mode(mode)
        self.view.setFocus(Qt.FocusReason.OtherFocusReason)
        if mode == 'select' and self.view.has_inline:
            self.view.inline_editor.setFocus(Qt.FocusReason.OtherFocusReason)
        elif mode == 'region':
            self._request_local_ocr_warmup()

    def _set_tool_mode(self, mode):
        if self.engine.read_only and mode not in ('select', 'pan'):
            mode = 'select'
        self.formulas.quick_mode_changed(mode)
        if mode != 'text' and self._text_box_target is not None:
            self.view.clear_original_text_box()
            self._text_box_target = None
        if mode != 'select' and self._image_object_target is not None:
            self._clear_image_target()
        if mode != 'region' and self.view.mode == 'region':
            self._local_ocr_warm_requested = False
            self.view.clear_region_selection()
            if self._local_ocr_cancel_worker is None:
                self.ocr_warm_indicator.stop()
                self.ocr_warm_cancel.hide()
        self.view.set_interaction_mode(mode)
        self._sync_tool_state()

    def _ribbon_changed(self, *_):
        if self.view.mode not in self.base_mode_buttons:
            self._set_tool_mode(self._base_mode)

    def _set_ribbon_collapsed(self, collapsed):
        self.ribbon.setVisible(not collapsed)
        tip = '展开功能区' if collapsed else '收起功能区'
        self.ribbon_toggle.setToolTip(tip)
        self.ribbon_toggle.setAccessibleName(tip)
        self.ribbon_toggle.setIcon(ribbon_icon('expand_ribbon' if collapsed else 'collapse_ribbon'))

    def _sync_tool_state(self):
        mode = self.view.mode
        adjusting = self._text_box_target is not None
        for name, control in self.mode_buttons.items():
            control.setChecked(name == mode)
        editing = self.view.has_inline
        self.mode_label.setText('只读' if self.engine.read_only else
                                ('正在编辑文字' if editing and mode == 'select' else ''))
        active = mode != 'select' or editing or adjusting
        self.mode_label.setStyleSheet('color:#4d5d52; font-weight:500;' if active else '')
        self.exit_tool_button.setText('取消编辑' if editing else '取消')
        self.exit_tool_button.setVisible(active)

    def mark_selection(self, sel):
        self.selection = sel
        self._sidebar_style_delta.clear()
        self._last_selected_text = ''
        if sel['kind'] not in ('text', 'text_range'):
            self.view.select_rect(fitz.Rect(sel['rect']) * self.engine.doc[self.index].rotation_matrix)
        elif self.view.mark is not None:
            mark, self.view.mark = self.view.mark, None
            self.view.scene().removeItem(mark)
        self.selection_label.setText(sel['label'])
        self.text_edit.setPlainText(sel.get('text', ''))
        if sel['kind'] in ('text', 'newtext'):
            self._show_text_format(self._selection_text_style(sel))
        if sel['kind'] not in ('text','newtext','text_range'):
            self.show_panel(0)

    def pick(self, pos):
        if not self._page_ready_for_edit() or not self.require_doc(commit=False):
            return
        if self.engine.read_only:
            paragraph = self._paragraph_at(pos)
            if paragraph is not None:
                actions = ('copy', 'ai_translate', 'agent_tag') if self._document_can_copy() else ()
                self.view.begin_original_selection(paragraph, self._text_geometry_cache[1], actions=actions)
            return
        self._text_box_target = None
        self._sync_tool_state()
        self._clear_image_target()
        p = self.engine.doc[self.index]
        point = fitz.Point(*pos) * p.derotation_matrix
        images = self.engine.images_at(self.index, point)
        if len(images) > 1:
            self._show_image_choices(pos, images)
            return
        if images and images[0]['kind'] == 'image':
            self._activate_image(images[0])
            return
        for a in p.annots() or []:
            if point in a.rect and (a.type[0]==0 or QApplication.keyboardModifiers() & Qt.KeyboardModifier.AltModifier):
                self.mark_selection({'kind':'annotation','rect':list(a.rect),'xref':a.xref,'text':a.info.get('content',''),'label':'已选批注'})
                return
        if self.formulas.pick(point):
            return
        paragraph = self._paragraph_at(pos)
        if paragraph is not None:
            self._pick_paragraph(paragraph, point)
            return
        image = images[0] if images else self.engine.image_at(self.index, point)
        if image is not None:
            if image['supported']:
                self._activate_image(image)
            else:
                self.selection = None
                self.selection_label.clear()
                self.text_edit.clear()
                self.status.setText(image['reason'])
            return
        self.status.setText('此处没有可编辑文字。扫描件请先 OCR，或添加文本框。')

    def choose_image_at(self, pos):
        if not self._page_ready_for_edit() or not self._require_writable_doc(commit=False) or self._sidebar_text_draft():
            return
        point = fitz.Point(pos) * self.engine.doc[self.index].derotation_matrix
        images = self.engine.images_at(self.index, point)
        if images:
            self._show_image_choices(pos, images)

    def _show_image_choices(self, pos, images):
        menu = QMenu(self.view)
        menu.aboutToHide.connect(menu.deleteLater)
        document = self.engine.doc

        def select(image):
            if (document is self.engine.doc and (image['page'], image['revision']) == (self.index, self.engine.revision)
                    and self.view.mode == 'select' and not self.view.has_inline and not self._sidebar_text_draft()):
                self._activate_image(image)

        for index, image in enumerate(images):
            rect = fitz.Rect(image['rect'])
            layer = '（最上层）' if index == 0 and len(images) > 1 else ''
            label = f'选择图片 {index + 1}{layer} · {rect.width:.0f} × {rect.height:.0f} pt'
            menu.addAction(label).triggered.connect(lambda checked=False, item=image: select(item))
        point = self.view.mapFromScene(QPointF(*pos))
        menu.popup(self.view.viewport().mapToGlobal(point))

    def _paragraph_at(self, pos):
        key = (self.engine.revision, self.index)
        if self._text_geometry_cache is None or self._text_geometry_cache[0] != key:
            self._text_geometry_cache = (key, PageTextGeometry.from_page(self.engine.doc[self.index]))
        return self._text_geometry_cache[1].paragraph_at(pos)

    def _pick_paragraph(self, paragraph, point, *, adjust=False):
        if paragraph.partial_block:
            self.mark_selection({'kind': 'text_range', 'rect': paragraph.source_bbox,
                                 'pick_point': tuple(point),
                                 'label': '已选文字', 'page': self.index,
                                 'formula_ocr': has_math_risk(paragraph.spans) or '�' in paragraph.text,
                                 'revision': self.engine.revision})
            self.view.begin_original_selection(paragraph, self._text_geometry_cache[1])
            if self.selection.get('formula_ocr'):
                self.show_panel(0)
            return
        spans = paragraph.spans
        owned = self.engine.object_at(self.index, paragraph.source_bbox)
        owned_text = owned if owned and owned['kind'] == 'text' and owned['supported'] else None
        # Authored text has validated source metadata, including symbols
        # carried by the normal Segoe UI Symbol fallback font.
        math_risk = owned_text is None and has_math_risk(spans)
        orientation_risk = any(abs(d[0]-1) > .01 or abs(d[1]) > .01 for d in paragraph.line_directions)
        selection_label = ('公式文字以页面为准。直接替换会丢失排版。'
                           if math_risk else '已选原文')
        style, runs = self._original_text_format(paragraph)
        if owned_text is not None and style is None:
            style = self._owned_text_selection(owned_text)['style']
        self.mark_selection({'kind':'text','rect':paragraph.source_bbox,'text':paragraph.text,
            'pick_point':tuple(point),
            'style':style, 'runs':runs,
            'unknown_font': style is None, 'paragraph': paragraph,
            'formula_ocr': owned_text is None and (math_risk or '�' in paragraph.text),
            'math_risk':math_risk, 'orientation_risk':orientation_risk,
            'font':spans[0].get('font','') if spans else '', 'label':selection_label,
            'page':self.index, 'revision':self.engine.revision, 'block_index':paragraph.block_index})
        if adjust:
            self.select_text_box()
            return
        self.view.begin_original_selection(paragraph, self._text_geometry_cache[1])
        if self.selection and self.selection.get('formula_ocr'):
            self.show_panel(0)

    def _text_tool_objects(self, rect):
        # Pictures have separate placement handles. A picture crossing a word
        # or an authored box does not identify that word as part of the image.
        return [item for item in self.engine.owned_objects(self.index)
                if item['kind'] != 'image' and fitz.Rect(item['rect']).intersects(rect)]

    def text_box_clicked(self, pos):
        if not self._page_ready_for_edit() or not self._require_writable_doc(commit=False) or self.view.has_inline:
            return
        if self._sidebar_text_draft():
            self.status.setText('请先完成或取消文字编辑。')
            return
        self._text_box_target = None
        self.view.clear_original_text_box()
        self._sync_tool_state()
        page = self.engine.doc[self.index]
        point = fitz.Point(pos) * page.derotation_matrix
        objects = self._text_tool_objects(fitz.Rect(point.x-.1, point.y-.1, point.x+.1, point.y+.1))
        if len(objects) > 1:
            self.status.setText('此处有多个文字或公式对象，请点击目标的其他位置。')
            return
        if objects:
            owned = objects[0]
            if owned['kind'] == 'text' and owned['supported']:
                self._activate_owned_text_box(owned)
            else:
                self.status.setText(owned.get('reason') or '请选择文字或在空白处新建文本框。')
            return
        paragraph = self._paragraph_at(pos)
        if paragraph is not None:
            if paragraph.partial_block:
                self.status.setText('此段与其他文字共用文本块，无法单独调整。')
                return
            self._pick_paragraph(paragraph, point, adjust=True)
            return
        width, height = min(200., page.rect.width), min(48., page.rect.height)
        x, y = min(pos[0], page.rect.x1-width), min(pos[1], page.rect.y1-height)
        self.draw_region((x, y, x+width, y+height))

    def _original_text_format(self, paragraph, *, font_family=None):
        styles = {}
        runs = []
        offsets = {}
        unit = 0
        for index, char in enumerate(paragraph.text):
            offsets[unit] = index
            unit += 1 + (ord(char) > 0xffff)
        offsets[unit] = len(paragraph.text)
        capability = self.engine.font_style_capabilities(font_family) if font_family else None
        for glyph in paragraph.glyphs:
            key = id(glyph.style)
            if key not in styles:
                try:
                    span = glyph.style
                    if capability is not None:
                        flags = span.get('flags', 0)
                        if not capability['bold']:
                            flags &= ~16
                        if not capability['italic'] or (flags & 16 and not capability['bold_italic']):
                            flags &= ~2
                        span = {**span, 'font': font_family, 'flags': flags}
                    styles[key] = self.engine.style_for_text_span(span)
                except ValueError:
                    return None, []
            style = styles[key]
            start, end = offsets[glyph.start], offsets[glyph.end]
            if runs and runs[-1]['end'] == start and runs[-1]['style'] == style:
                runs[-1]['end'] = end
            else:
                runs.append(dict(start=start, end=end, style=style))
        return (runs[0]['style'], runs) if runs else (None, [])

    @staticmethod
    def _owned_text_selection(owned):
        source = owned['source']
        return {'kind': 'text', 'owned_text': owned, 'label': '已选文本框',
                'page': owned['page'], 'revision': owned['revision'], 'rect': owned['rect'],
                'text': source['text'], 'style': source.get('style') or normalize_style({
                    'font_family': source['fontname'], 'size': source['size'], 'color': source['color']}),
                'runs': source.get('runs'),
                'rotate': source['rotate']}

    def select_text_box(self):
        if not self._page_ready_for_edit():
            return
        if self._sidebar_text_draft():
            self.status.setText('请先完成或取消文字编辑。')
            return
        selection = self.selection
        if (not selection or selection['kind'] != 'text' or self.view.has_inline
                or not self._require_writable_doc(commit=False)):
            return
        revision = self.engine.revision
        if selection.get('revision') != revision or selection.get('page') != self.index:
            self.status.setText('文档已变化，请重新选择文字。')
            return
        source_rect = selection['rect']
        objects = self._text_tool_objects(fitz.Rect(source_rect))
        if len(objects) > 1:
            self.status.setText('此处有多个文字或公式对象，请点击目标的其他位置。')
            return
        if objects:
            owned = objects[0]
            if not owned['supported'] or owned['kind'] != 'text':
                self.status.setText(owned['reason'] or '请使用公式工具选择该公式。')
                return
            shown = ''.join(selection['text'].split())
            source = ''.join(owned['source']['text'].split())
            if not shown or shown not in source:
                self.status.setText('文字与独立对象重叠，无法安全选择文本框。')
                return
            self._activate_owned_text_box(owned)
            return
        if selection.get('math_risk'):
            self.status.setText('此处含公式，无法安全调整文本框。')
            return
        capability = self.engine.text_block_capability(self.index, selection['block_index'], source_rect, revision)
        if not capability['supported']:
            self.status.setText(capability['reason'])
            return
        target = {'page': self.index, 'revision': revision, 'source_rect': source_rect,
                  'block_index': selection['block_index'], 'selection': selection}
        if self._show_text_box(target, capability['rect'], keep_aspect=False):
            self.selection_label.setText('已选原文文本框')

    def _activate_owned_text_box(self, owned):
        target = {'page': owned['page'], 'revision': owned['revision'], 'handle': owned}
        if self._show_text_box(target, owned['rect'], keep_aspect=False):
            self.mark_selection(self._owned_text_selection(owned))
            self.show_panel(0)

    def _show_text_box(self, target, rect, *, keep_aspect):
        if self.view.mode != 'text':
            self._set_tool_mode('text')
        display = fitz.Rect(rect) * self.engine.doc[self.index].rotation_matrix
        if not self.view.show_original_text_box(tuple(display), keep_aspect=keep_aspect):
            return False
        self._text_box_target = target
        self._sync_tool_state()
        self._last_selected_text = ''
        self.view.setFocus(Qt.FocusReason.OtherFocusReason)
        self.status.clear()
        return True

    def transform_selected_text_box(self, display_bounds):
        if not self._page_ready_for_edit():
            return
        target = self._text_box_target
        if not target or not self._require_writable_doc(commit=False):
            return
        if self._sidebar_text_draft():
            self.status.setText('请先完成或取消文字编辑。')
            return
        if target['revision'] != self.engine.revision or target['page'] != self.index:
            self._text_box_target = None
            self.view.clear_original_text_box()
            self.status.setText('文档已变化，请重新选择文本框。')
            return
        rect = fitz.Rect(display_bounds) * self.engine.doc[self.index].derotation_matrix
        try:
            owned = target.get('handle')
            if owned is not None:
                owned = self.engine.transform_object(owned, rect, expected_revision=target['revision'])
            else:
                selection = target['selection']
                result = self.engine.transform_text_block(self.index, target['block_index'], target['source_rect'], rect,
                            expected_revision=target['revision'], style=selection.get('style'), runs=selection.get('runs'))
                if isinstance(result, dict):
                    owned = result
        except Exception as exc:
            self._text_box_target = None
            self.view.clear_original_text_box()
            self.refresh(preserve_view=True)
            self.error(exc)
            return
        self.ocr_lines.clear()
        self._clear_search_results()
        self.refresh(preserve_view=True, changed_pages={self.index})
        self._set_tool_mode('text')
        if owned is not None:
            self._activate_owned_text_box(owned)
        else:
            self.status.setText('已调整文本框。')

    def draw_region(self, coords):
        if not self._page_ready_for_edit() or not self._require_writable_doc():
            return
        if self.formulas.drawn(coords):
            return
        p = self.engine.doc[self.index]
        r = fitz.Rect(coords) * p.derotation_matrix
        mode = self.view.mode
        if mode == 'note':
            self._set_tool_mode(self._base_mode)
            text, ok = note_text(self)
            if ok and text.strip():
                self.edit(lambda: self.engine.add_note(self.index, (r.x0, r.y0), text), preserve_view=True)
        elif r.width < 5 or r.height < 5:
            self.status.setText('请拖出一个更大的区域。')
        elif mode == 'highlight_text':
            self._set_tool_mode(self._base_mode)
            self.edit(lambda: self.engine.highlight(self.index, r), preserve_view=True, annotation_only=True)
        elif mode == 'image':
            self._set_tool_mode(self._base_mode)
            path = QFileDialog.getOpenFileName(self, '插入图片', '', '图片 (*.png *.jpg *.jpeg *.bmp)')[0]
            if path:
                self._insert_image(r, path=path)
        elif mode == 'text':
            if self._sidebar_text_draft():
                self.status.setText('请先完成或取消文字编辑。')
                return
            self._text_box_target = None
            self.mark_selection({'kind':'newtext','rect':list(r),'label':'文本框', 'rotate':p.rotation})
            self.start_inline(self.selection)

    def _clear_image_target(self):
        self._image_object_target = None
        self._pending_image_activation = None
        self.view.clear_image_object()
        mark, self._image_selection_mark = self._image_selection_mark, None
        if mark is not None and self.view.mark is mark:
            self.view.mark = None
            self.view.scene().removeItem(mark)
        if self.selection and self.selection['kind'] == 'image':
            self.selection = None
            self.selection_label.clear()

    def _activate_image(self, image):
        if not self._allow_document_write():
            return
        if self.view.page_transition_pending:
            self._pending_image_activation = (self.engine.doc, self.engine.revision, self.index, image)
            return
        self._image_object_target = image
        self._text_box_target = None
        self.mark_selection({'kind':'image', 'rect':image['rect'], 'image_handle':image,
                             'label':'已选图片'})
        self._image_selection_mark = self.view.mark
        display = fitz.Rect(image['rect']) * self.engine.doc[self.index].rotation_matrix
        self.view.show_image_object(tuple(display), object_id=image['id'])

    def _activate_pending_image(self):
        pending, self._pending_image_activation = self._pending_image_activation, None
        if (pending is not None and pending[0] is self.engine.doc
                and pending[1:3] == (self.engine.revision, self.index)
                and not self.view.page_transition_pending and not self.selection):
            self._activate_image(pending[3])

    def _insert_image(self, rect, *, path=None, image_bytes=None):
        if not self._require_writable_doc():
            return
        try:
            owned = self.engine.insert_image(self.index, rect, path, image_bytes=image_bytes,
                                             expected_revision=self.engine.revision,
                                             image_rotation=self.engine.doc[self.index].rotation)
            self._set_tool_mode('select')
            self.refresh(preserve_view=True, changed_pages={self.index})
            self._activate_image(owned)
            self.view.setFocus(Qt.FocusReason.OtherFocusReason)
        except Exception as exc:
            self.error(exc)

    def insert_clipboard_image(self, image):
        if self._document_locked() or image.isNull() or not self._page_ready_for_edit():
            return
        if self.engine.doc is None:
            self.new_file()
        if not self._require_writable_doc():
            return
        if image.width()*image.height() > 16_000_000:
            self.status.setText('图片过大，请裁剪或缩小至 1600 万像素以内。')
            return
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not image.save(buffer, 'PNG'):
            self.status.setText('无法读取剪贴板图片。')
            return
        page = self.engine.doc[self.index]
        visible = page.rect
        scale = min(visible.width*.7/image.width(), visible.height*.7/image.height(), 1.0)
        width, height = image.width()*scale, image.height()*scale
        x, y = (visible.width-width)/2, (visible.height-height)/2
        rect = fitz.Rect(x,y,x+width,y+height) * page.derotation_matrix
        self._insert_image(rect, image_bytes=bytes(buffer.data()))

    def transform_selected_image(self, payload):
        if not self._page_ready_for_edit():
            return
        owned = self._image_object_target
        if not owned or not self._require_writable_doc(commit=False):
            return
        if (owned['id'] != payload.get('id') or owned['revision'] != self.engine.revision
                or owned['page'] != self.index):
            self._clear_image_target()
            return
        try:
            rect = fitz.Rect(payload['rect']) * self.engine.doc[self.index].derotation_matrix
            updated = self.engine.transform_image(owned, rect, expected_revision=owned['revision'])
            self.refresh(preserve_view=True, changed_pages={self.index})
            self._activate_image(updated)
        except Exception as exc:
            self.refresh(preserve_view=True)
            self.error(exc)

    def apply_selection(self, *, math_confirmed=False):
        if not self._allow_document_write() or not self._page_ready_for_edit():
            return
        if self.view.has_inline:
            self.commit_inline()
            return
        if not self._require_writable_doc() or not self.selection:
            self.status.setText('请先选择文字或拖出一个新文本框。')
            return
        s = self.selection
        text = self.text_edit.toPlainText()
        if s['kind'] in ('text', 'newtext'):
            if s.get('orientation_risk'):
                self.status.setText('此段文字带旋转或竖排；可批注或新增文本框，不能按普通段落替换。')
                return
            if text == s.get('text', '') and not self._sidebar_style_delta:
                return
            if s['kind'] == 'text' and s.get('math_risk') and not math_confirmed:
                warning = '按普通文字替换会改变分式、上下标和字形。独立绘制的线条会保留在原位。'
                document, revision, page = self.engine.doc, self.engine.revision, self.index
                draft_revision = self.text_edit.document().revision()
                style = dict(self._sidebar_style_delta)
                def apply_confirmed():
                    if (self.engine.doc is not document or self.engine.revision != revision or self.index != page
                            or self.selection is not s or self.view.has_inline
                            or self.text_edit.document().revision() != draft_revision
                            or self._sidebar_style_delta != style):
                        self.status.setText('选区或草稿已变化，请重新确认。')
                        return
                    self.apply_selection(math_confirmed=True)
                confirm_at(self, self.apply_selection_button, '替换公式 / 特殊符号', warning,
                           '按普通文字替换', apply_confirmed, danger=True)
                return
            if s.get('unknown_font'):
                self.status.setText('原字体无法嵌入，请先在格式栏明确选择字体。')
                return
            style = self._selection_text_style(s)
            runs = self._sidebar_text_runs(s, text)
            if s.get('owned_text') is not None:
                self.edit(lambda: self.engine.edit_owned_text(s['owned_text'], text, style=style, runs=runs),
                          preserve_view=True)
            elif s['kind'] == 'text':
                local_edit = not self._sidebar_style_delta and not math_confirmed
                self.edit(lambda: self.engine.replace_text_at(self.index, s['rect'], s['rect'], text,
                          rotate=s.get('rotate',0), style=style, runs=runs, expected_revision=s['revision'],
                          original_text=s['text'] if local_edit else None),
                          preserve_view=local_edit)
            elif text.strip():
                self.edit(lambda: self.engine.add_text(self.index, s['rect'], text,
                          rotate=s.get('rotate',0), style=style, runs=runs))
        elif s['kind'] == 'annotation':
            self.edit(lambda: self.engine.update_annotation_content(self.index,s['xref'],text), preserve_view=True)
        elif s['kind'] == 'ocr':
            s['line']['text'] = text
            item = self.ocr_list.currentItem()
            if item:
                item.setText(text)
            self.status.setText('已校对 OCR 文字，加入搜索层后生效；原扫描画面保持不变。')
        else:
            self.status.setText('图片请使用「替换选中的图片」。')

    def _sidebar_text_runs(self, selection, text):
        old = selection.get('text', '')
        start, old_end, new_end = self._text_edit_span(old, text)
        shift = new_end - old_end
        runs = []
        for run in selection.get('runs') or []:
            lo, hi = run['start'], run['end']
            style = {**run['style'], **self._sidebar_style_delta}
            if lo < start:
                runs.append(dict(start=lo, end=min(hi, start), style=style))
            if hi > old_end:
                runs.append(dict(start=max(lo, old_end)+shift, end=hi+shift, style=style))
        return runs

    def replace_selected_image(self):
        if not self._allow_document_write():
            return
        if not self.selection or self.selection['kind'] != 'image':
            self.status.setText('请先选中图片。')
            return
        handle = self.selection.get('image_handle')
        if not handle or handle['revision'] != self.engine.revision or handle['page'] != self.index:
            self.status.setText('文档已变化，请重新选择图片。')
            return
        path = QFileDialog.getOpenFileName(self, '替换图片', '', '图片 (*.png *.jpg *.jpeg *.bmp)')[0]
        if path:
            if handle['kind'] == 'image':
                self.edit(lambda: self.engine.replace_owned_image(handle, path), preserve_view=True)
            else:
                self.edit(lambda: self.engine.replace_image(self.index, handle['rect'], path, handle), preserve_view=True)

    def delete_canvas_object(self):
        if (self.view.has_inline or self.view.has_original_selection or not self._page_ready_for_edit()
                or not self._require_writable_doc(commit=False)):
            return
        if self._sidebar_text_draft():
            self.status.setText('请先完成或取消文字编辑。')
            return
        text_box = self._text_box_target
        target = self._image_object_target or text_box
        if target is None:
            return
        revision = self.engine.revision
        if (target['page'], target['revision']) != (self.index, revision):
            self.escape_action()
            self.status.setText('文档已变化，请重新选择对象。')
            return
        if target is text_box:
            handle = target.get('handle')
        else:
            handle = target
        document = self.engine.doc
        try:
            if handle is not None:
                self.engine.delete_object(handle)
            else:
                self.engine.delete_text_block(
                    self.index, target['block_index'], target['source_rect'], expected_revision=revision)
        except Exception as exc:
            if self.engine.doc is not document or self.engine.revision != revision:
                self.refresh(preserve_view=True)
            self.error(exc)
            return
        self.ocr_lines.clear()
        self._clear_search_results()
        self.refresh(preserve_view=True, changed_pages={self.index})
        notify(self, '已删除对象')

    def delete_annotation(self):
        if self.selection and self.selection['kind'] == 'annotation':
            xref = self.selection['xref']
            def remove():
                p = self.engine.doc[self.index]
                p.delete_annot(p.load_annot(xref))
            self.edit(lambda: self.engine.mutate(remove), preserve_view=True)

    def selected_pages(self):
        return sorted(i.row() for i in self.pages.selectedIndexes()) or [self.index]

    def _page_selection_changed(self):
        self._page_selection_epoch += 1

    def move_page(self, delta):
        if not self._require_writable_doc(commit=False):
            return
        chosen = set(self.selected_pages())
        original = list(range(self.engine.page_count))
        order = original.copy()
        steps = range(1, len(order)) if delta < 0 else range(len(order)-2,-1,-1)
        for i in steps:
            j = i + delta
            if order[i] in chosen and order[j] not in chosen:
                order[i], order[j] = order[j], order[i]
        if order == original:
            if len(order) == 1:
                hint = '添加其他页面后可调整顺序。'
            elif len(chosen) == len(order):
                hint = '按住 Ctrl 单击缩略图，取消选择部分页面后再移动。'
            elif delta < 0:
                hint = '所选页面已在开头，可以下移。'
            else:
                hint = '所选页面已在末尾，可以上移。'
            self.status.setText(hint)
            return
        target = order.index(self.index)

        def reorder():
            self.engine.reorder(order)
            self.index = target

        if self.edit(reorder):
            self.pages.clearSelection()
            for row, old_row in enumerate(order):
                if old_row in chosen:
                    self.pages.item(row).setSelected(True)

    def delete_selected(self):
        if not self._require_writable_doc(commit=False):
            return
        indices = tuple(self.selected_pages())
        page = self.index
        document, revision = self.engine.doc, self.engine.revision
        epoch = self._page_selection_epoch
        def draft_state():
            editor = self.view.inline_editor if self.view.has_inline else None
            return (editor, editor.document().revision() if editor else None,
                    self.text_edit.document().revision(), dict(self._sidebar_style_delta))
        draft = draft_state()
        only_page = self.engine.page_count == 1
        if only_page:
            detail = 'PDF 至少保留一页。可先新建空白页，再删除原页。'
            accept = '新建空白页'
        elif len(indices) == self.engine.page_count:
            detail = f'保留当前第 {page + 1} 页，删除其余 {len(indices) - 1} 页？可撤销。'
            accept = '保留当前页并删除其余页'
        else:
            detail = f'删除选中的 {len(indices)} 页？可撤销。'
            accept = '删除'

        def apply():
            if (self.engine.doc is not document or self.engine.revision != revision or self.index != page
                    or self._page_selection_epoch != epoch or tuple(self.selected_pages()) != indices
                    or draft_state() != draft or self._document_locked()):
                self.status.setText('文档或选区已变化，请重新确认。')
                return
            if only_page:
                self.blank_page()
                return
            remove = [i for i in indices if i != page] if len(indices) == self.engine.page_count else list(indices)
            if self.edit(lambda: self.engine.delete_pages(remove)):
                notify(self, f'已删除 {len(remove)} 页')
        anchor = self.ribbon.findChild(RibbonButton, 'ribbon_page_delete')
        confirm_at(self, anchor if anchor and anchor.isVisible() else self.pages, '删除页面',
                   detail, accept, apply, danger=not only_page)

    def rotate_selected(self):
        indices = self.selected_pages()

        def rotate():
            self.engine.rotate(indices, 90)
            for index in indices:
                rect = self.engine.doc[index].rect
                self.pages.set_page_size(self.pages.item(index), rect.width, rect.height)

        self.edit(rotate, preserve_view=True, changed_pages=set(indices))

    def merge_files(self):
        if not self._require_writable_doc():
            return
        paths = QFileDialog.getOpenFileNames(self, '插入 PDF（按所选顺序，插到当前页之后）', '', 'PDF 文件 (*.pdf)')[0]
        at = self.index + 1
        for path in paths:
            try:
                before = self.engine.page_count
                self.engine.insert_pdf(path, at)
                self.index = at
                at += self.engine.page_count - before
                self.ocr_lines.clear()
            except Exception as e:
                self.error(e)
                break
        self.refresh()

    def blank_page(self):
        if self._document_locked():
            return
        if self.engine.doc is None:
            self.new_file()
            return
        if not self._require_writable_doc():
            return
        at = self.index + 1
        try:
            self.engine.add_blank(at, reference_index=self.index)
            self.ocr_lines.clear()
            self._clear_search_results()
            self.index = at
            self.refresh()
            self.pages.setCurrentRow(at)
            self.status.setText('已新建空白页。')
        except Exception as exc:
            self.error(exc)

    def section(self):
        if not self._require_writable_doc():
            return
        title, ok = QInputDialog.getText(self, '设置分节', '从当前页开始的新分节名称（留空删除本页分节）', text=self.engine.sections().get(self.index,''))
        if ok:
            self.edit(lambda: self.engine.set_section(self.index, title.strip()))

    def extract_pages(self):
        if not self._require_writable_doc():
            return
        default = ','.join(str(i+1) for i in self.selected_pages())
        text, ok = QInputDialog.getText(self, '提取 / 拆分 PDF', '输入页码，例如 1-3,5,8（支持指定顺序）', text=default)
        if not ok:
            return
        try:
            indices = parse_pages(text, self.engine.page_count)
            path = QFileDialog.getSaveFileName(self, '导出所选页面', '提取页面.pdf', 'PDF 文件 (*.pdf)')[0]
            if path:
                self.engine.export_pages(indices, path if path.lower().endswith('.pdf') else path+'.pdf')
                self.status.setText(f'已提取 {len(indices)} 页。')
        except Exception as e:
            self.error(e)

    def _clear_search_results(self):
        self.search_hits.clear()
        self._search_scope = (id(self.engine.doc), self.engine.revision)
        self.search_count.hide()

    def _focus_search(self):
        bar = self.action_scroll.horizontalScrollBar()
        bar.setValue(bar.maximum())
        self.search.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def find_next(self):
        if not self.require_doc() or not self.search.text().strip():
            return
        query = self.search.text().strip()
        if not self.search_hits or getattr(self, 'last_query', '') != query:
            self.search_hits = [(i, r) for i in range(self.engine.page_count) for r in self.engine.doc[i].search_for(query)]
            self.search_pos = -1
            self.last_query = query
        if not self.search_hits:
            self.search_count.setText('0 / 0')
            self.search_count.show()
            self.status.setText('未找到文字；扫描件需要先加入 OCR 搜索层。')
            return
        self.search_pos = (self.search_pos + 1) % len(self.search_hits)
        self.search_count.setText(f'{self.search_pos + 1} / {len(self.search_hits)}')
        self.search_count.show()
        i, r = self.search_hits[self.search_pos]
        self.pages.setCurrentRow(i)
        self.view.select_rect(r * self.engine.doc[i].rotation_matrix)
        self.status.setText(f'搜索结果 {self.search_pos + 1} / {len(self.search_hits)}')

    def start_ocr(self):
        if self.busy or not self._require_writable_doc():
            return
        if not self.check_component('windows_ocr'):
            return
        choice = choose_modal(self, 'Windows OCR', '选择识别范围。',
                              [('page','仅当前页'),('all','全部页面'),('cancel','取消')],
                              default='page', cancel='cancel')
        if choice not in ('page','all'):
            return
        document = self.engine.doc
        revision = self.engine.revision
        indices = [self.index] if choice == 'page' else range(self.engine.page_count)
        try:
            data = document.tobytes(encryption=fitz.PDF_ENCRYPT_KEEP)
        except Exception as exc:
            self.error(exc)
            return
        password = self.engine._password

        def run(worker):
            out = {}
            with fitz.open(stream=data, filetype='pdf') as doc, tempfile.TemporaryDirectory(prefix='paperdesk-ocr-') as tmp:
                if doc.needs_pass and not doc.authenticate(password):
                    raise ValueError('无法读取 OCR 文档。')
                for count, index in enumerate(indices, 1):
                    if worker.cancelled:
                        break
                    worker.progress.emit(count - 1, f'正在识别第 {index + 1} 页（{count - 1}/{len(indices)} 已完成）')
                    page = doc[index]
                    scale = min(2.5, 2400 / max(page.rect.width, page.rect.height))
                    pm = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                    image = str(Path(tmp) / 'page.png')
                    pm.save(image)
                    try:
                        result = recognize_png(image, cancelled=lambda: worker.cancelled)
                    except OCRError:
                        if worker.cancelled:
                            break
                        raise
                    to_page = fitz.Matrix(1 / scale, 1 / scale) * page.derotation_matrix
                    out[index] = [
                        {'text': line['text'], 'rect': list(fitz.Rect(line['rect']) * to_page),
                         'rotate': page.rotation}
                        for line in result['lines']
                    ]
                    worker.progress.emit(count, f'已识别第 {index + 1} 页')
            return out

        def done(result):
            if document is not self.engine.doc or revision != self.engine.revision:
                self.status.setText('文档已变化，请重新识别。')
                return
            self.ocr_lines.update(result)
            if self.index in result and self.selection and self.selection.get('kind') == 'ocr':
                self.selection = None
                self.selection_label.clear()
                self.text_edit.clear()
                if self.view.mark is not None:
                    mark, self.view.mark = self.view.mark, None
                    self.view.scene().removeItem(mark)
            self.update_ocr_list()
            if result:
                self.show_panel(0)
            status = '识别已取消。' if self.worker.cancelled else '识别完成。'
            self.status.setText(f'{status} 已识别 {len(result)} 页，可校对后加入搜索层。')

        self.begin_worker(run, done, progress=('Windows OCR', len(indices)))

    def open_region_ocr(self):
        if self._require_writable_doc(commit=False):
            self.set_base_mode('region')

    def _discard_region_request(self):
        self._region_epoch += 1
        self._pending_region = None
        if self._cloud_region is not None:
            self.ai_ocr.cancel(self._cloud_region[0])
        if self._active_region is not None:
            self._local_ocr_worker.cancelled = True
            self._show_local_ocr_cancelling(self._local_ocr_worker)

    def _show_local_ocr_cancelling(self, worker):
        self._local_ocr_cancel_worker = worker
        self._local_ocr_cancel_epoch = self._region_epoch
        self.ocr_warm_indicator.start('AI OCR · 正在取消')
        self.ocr_warm_cancel.setEnabled(False)
        self.ocr_warm_cancel.show()

    def _finish_local_ocr_cancelling(self, worker):
        if self._local_ocr_cancel_worker is not worker:
            return
        self._local_ocr_cancel_worker = None
        self.ocr_warm_indicator.stop()
        self.ocr_warm_cancel.hide()
        cleanup_error = getattr(worker, 'cancel_cleanup_error', None)
        if cleanup_error:
            self.status.setText('AI OCR 取消未完成，请重试。')
        if (self._region_epoch == self._local_ocr_cancel_epoch
                and self.ocr_popup._state == 'cancelling'):
            self.ocr_popup.set_state('error' if cleanup_error else 'cancelled',
                                     message=cleanup_error or '')

    def cancel_region_ocr(self):
        self._discard_region_request()
        self._local_ocr_warm_requested = False
        worker = self._local_ocr_worker
        if worker is not None and not self._local_ocr_reset:
            worker.cancelled = True
            self._show_local_ocr_cancelling(worker)
        else:
            self.ocr_warm_indicator.stop()
            self.ocr_warm_cancel.hide()
        if self.view.selected_region() is not None:
            self.ocr_popup.set_state('cancelling' if worker is not None or self._cloud_region else 'cancelled')

    def start_region_ocr(self):
        if not self._allow_document_write() or not self._page_ready_for_edit():
            return
        bounds = self.view.selected_region()
        if self._local_ocr_closing or self.view.mode != 'region' or bounds is None:
            return
        if not self.engine.page_count:
            return
        self._discard_region_request()
        if self.view.has_inline:
            self.ocr_popup.set_state('error', message='请先完成或取消文字编辑。')
            return
        document = self.engine.doc
        page_index = self.index
        try:
            clip = tuple(validate_ocr_region(document[page_index], bounds))
            with fitz.open() as snapshot:
                snapshot.insert_pdf(document, from_page=page_index, to_page=page_index)
                data = snapshot.tobytes()
        except Exception as exc:
            self.ocr_popup.set_state('error', message=str(exc))
            return

        self._pending_region = RegionOCRRequest(
            self._region_epoch, document, self.engine.revision, page_index, bounds, clip,
            data, self.ocr_image_edge)
        started = (self.ocr_warm_indicator.started
                   if self.ocr_warm_indicator.running and self._local_ocr_cancel_worker is None else None)
        self.ocr_popup.set_state('preparing' if self.ocr_config.backend == 'cloud' else 'warming',
                                 started=started, restart=True)
        self._pump_local_ocr()

    def _is_current_region(self, request):
        return (not self.engine.read_only and (self.ocr_config.backend == 'cloud' or not self._local_ocr_reset)
                and not self._local_ocr_closing
                and request.epoch == self._region_epoch
                and request.document is self.engine.doc
                and request.revision == self.engine.revision
                and request.page == self.index
                and request.bounds == self.view.selected_region()
                and self.view.mode == 'region')

    def _request_local_ocr_warmup(self):
        if self.engine.read_only or self.ocr_config.backend == 'cloud':
            return
        if not self.check_component('xiaomi_ocr'):
            return
        self._local_ocr_warm_requested = True
        if self._active_region is None and self._local_ocr_cancel_worker is None:
            self.ocr_warm_indicator.start('AI OCR · 正在启动服务')
            self.ocr_warm_cancel.setEnabled(True)
            self.ocr_warm_cancel.show()
        self._pump_local_ocr()

    def _pump_local_ocr(self):
        if self._local_ocr_worker is not None:
            return
        if self._local_ocr_reset:
            self._launch_local_ocr(lambda _: shutdown_local(), self._local_ocr_shutdown_finished)
            return
        if self._local_ocr_closing:
            return
        request = self._pending_region
        if request is not None and not self._is_current_region(request):
            self._pending_region = request = None
        if request is None and not self._local_ocr_warm_requested:
            return
        self._local_ocr_warm_requested = False
        if self.ocr_config.backend == 'cloud':
            if request is not None and not self.ai_ocr.busy:
                self._pending_region = None
                self._recognize_cloud_region(request)
            return
        session = self._local_ocr_session
        if session is not None and request is not None:
            self._pending_region = None
            self._recognize_region(session, request)
            return

        python_path, model_path = self.ocr_python, self.ocr_model_path
        self._local_ocr_used = True

        def warmup(worker):
            current = session or get_session(python_path, model_path)
            self._prepare_local_ocr_session(current, worker)
            return current

        self._launch_local_ocr(warmup, self._local_ocr_warmup_finished)

    @staticmethod
    def _prepare_local_ocr_session(session, worker):
        # Runs only in the owning OCR worker. Atomic loading-only cancellation
        # must finish before the GUI reports cancellation as settled.
        try:
            if not worker.cancelled and session.status()['state'] != 'ready':
                session.warmup(cancelled=lambda: worker.cancelled)
        finally:
            if worker.cancelled:
                try:
                    session.cancel_warmup()
                except Exception as error:
                    worker.cancel_cleanup_error = str(error)
                    raise

    def _launch_local_ocr(self, fn, done, *, progress=None):
        worker = Worker(fn)
        self._local_ocr_worker = worker

        def finished():
            self._local_ocr_worker = None
            try:
                done(worker)
            finally:
                self._finish_local_ocr_cancelling(worker)
                worker.deleteLater()
                self._pump_local_ocr()

        worker.finished.connect(finished)
        if progress is not None:
            worker.progress.connect(progress)
        worker.start()

    def _local_ocr_warmup_finished(self, worker):
        if self._local_ocr_cancel_worker is not worker:
            self.ocr_warm_indicator.stop()
            self.ocr_warm_cancel.hide()
        if worker.cancelled or self._local_ocr_reset:
            return
        if worker.error_text is None:
            self._local_ocr_session = worker.result_value
            if self._pending_region is None and self.view.mode == 'region':
                self.status.setText('AI OCR 已就绪')
            return
        self._local_ocr_session = None
        self._local_ocr_warm_requested = False
        request, self._pending_region = self._pending_region, None
        if request is not None and self._is_current_region(request):
            self.ocr_popup.set_state('error', message=worker.error_text, offer_settings=True)
        elif self.view.mode == 'region':
            self.status.setText('AI OCR 未能启动，请检查识别配置。')

    def _recognize_region(self, session, request):
        self._active_region = request

        def recognize(worker):
            self._prepare_local_ocr_session(session, worker)
            if worker.cancelled:
                return None
            worker.progress.emit(0, 'recognizing')
            temporary_root = session.temporary_root
            temporary_root.mkdir(parents=True, exist_ok=True)
            with fitz.open(stream=request.snapshot, filetype='pdf') as snapshot, tempfile.TemporaryDirectory(
                    prefix='paperdesk-region-ocr-', dir=temporary_root) as tmp:
                image = Path(tmp) / 'region.png'
                image.write_bytes(render_region_png(snapshot[0], request.clip, image_edge=request.image_edge))
                if worker.cancelled:
                    return None
                return session.recognize(image, request_id=f'region-{id(self)}-{request.epoch}',
                                         cancelled=lambda: worker.cancelled)

        def progress(_value, state):
            if self._active_region is request and self._is_current_region(request):
                self.ocr_popup.set_state(state)

        def done(worker):
            self._active_region = None
            if worker.cancelled or not self._is_current_region(request):
                return
            if worker.error_text is not None:
                self.ocr_popup.set_state('error', message=worker.error_text)
                return
            result = worker.result_value
            message = '输出已截断，可缩小范围重新识别。' if result.get('truncated') else ''
            self.ocr_popup.set_state('done', text=result['text'], message=message)

        self._launch_local_ocr(recognize, done, progress=progress)

    def _recognize_cloud_region(self, request):
        config = self.ocr_config
        if not self.check_component('ai'):
            self.ocr_popup.set_state('error', message='云端识别组件不可用，可切换到本地识别。',
                                     offer_settings=True)
            return
        try:
            if not self.ai_ocr.resume():
                raise OCRError('上一项 AI OCR 正在结束，请稍后重试。')
            request_id = self.ai_ocr.start_region(config, request.snapshot, request.clip,
                is_current=lambda: self.ocr_config == config and self._is_current_region(request))
            self._cloud_region = (request_id, request, config)
        except OCRError as error:
            if self._is_current_region(request):
                self.ocr_popup.set_state('error', message=str(error))

    def _cloud_ocr_state_changed(self, request_id, state):
        active = self._cloud_region
        if active and active[0] == request_id and self._is_current_region(active[1]):
            self.ocr_popup.set_state(state)

    def _cloud_ocr_settled(self, request_id, outcome):
        self._refresh_ai_usage()
        if outcome.get('fee') and not self._ai_closing:
            self.status.setText('AI OCR · ' + outcome['fee'])
        active = self._cloud_region
        if active and active[0] == request_id:
            self._cloud_region = None
            request, config = active[1:]
            if self.ocr_config == config and self._is_current_region(request):
                if outcome['status'] == 'ok':
                    self.ocr_popup.set_state('done', text=outcome['result']['text'],
                                             message=outcome.get('fee', ''))
                elif outcome['status'] == 'cancelled':
                    self.ocr_popup.set_state('cancelled', message=outcome.get('fee', ''))
                else:
                    self.ocr_popup.set_state('error', message='\n'.join(filter(None,
                        (outcome['error'], outcome.get('fee', '')))),
                        offer_settings=outcome.get('error_code') == 'missing_api_key')
            elif self._pending_region is None and self.ocr_popup._state == 'cancelling':
                self.ocr_popup.set_state('cancelled', message=outcome.get('fee', ''))
        QTimer.singleShot(0, self._pump_local_ocr)

    def _reset_local_ocr(self):
        self._local_ocr_reset = True
        self._local_ocr_session = None
        if self._local_ocr_worker is not None:
            self._local_ocr_worker.cancelled = True
            self._show_local_ocr_cancelling(self._local_ocr_worker)
        self._pump_local_ocr()

    def _local_ocr_shutdown_finished(self, worker):
        self._local_ocr_reset = False
        self._local_ocr_used = worker.error_text is not None
        if worker.error_text is not None:
            self._local_ocr_warm_requested = False
            request, self._pending_region = self._pending_region, None
            if self._local_ocr_closing:
                self._local_ocr_closing = False
                self._update_close_approved = False
                self._set_workspace_enabled(True)
                self.schedule_thumbnails()
            if request is not None and self._is_current_region(request):
                self.ocr_popup.set_state('error', message=worker.error_text)
            self.status.setText('AI OCR 未能关闭，请重试。')
            return
        if self._local_ocr_closing:
            QTimer.singleShot(0, self.close)

    def begin_worker(self, fn, done, *, progress=None):
        if self.busy:
            self.status.setText('已有任务正在运行。')
            return False
        self.busy = True
        self.send_btn.setEnabled(False)
        worker = Worker(fn)
        worker.on_done = done
        self.worker = worker
        worker.finished.connect(lambda: self.worker_finished(worker))
        if progress is None:
            self.thumb_timer.stop()
            self._set_workspace_enabled(False)
            self.statusBar().setEnabled(False)
        else:
            title, count = progress
            dialog = WaitingProgressDialog(title, count, self)
            self.progress_dialog = dialog

            def update_progress(value, message):
                if not worker.cancelled:
                    dialog.update_stage(value, message)

            def cancel():
                worker.cancelled = True
                self.status.setText('正在取消识别…')

            worker.progress.connect(update_progress)
            dialog.cancelRequested.connect(cancel)
            self.status.setText('正在识别…')
            dialog.show()
        self._sync_tool_state()
        worker.start()
        return True

    def worker_error(self, text):
        if self.worker and getattr(self.worker, 'cancelled', False):
            self.status.setText('识别已取消。')
            return
        pending = getattr(self, '_ai_pending_billing', None)
        fee = ''
        if pending:
            self.status.setText('AI 请求未完成。')
            if self.worker and self.worker.error_usage_unknown:
                # The provider may have billed a timed-out request.
                fee = self.record_ai_usage({}, pending)
            else:
                fee = f'本次未收到计费用量（{pending["currency"]}）'
                self._ai_account(pending['url'], pending['currency'])['last'] = fee
                self._refresh_ai_usage()
        self._ai_pending_billing = None
        self._ai_request_context = None
        popup = getattr(self, '_translation_popup', None)
        if popup:
            popup.set_error(text, fee=fee)
            self._translation_popup = None
        else:
            self.error(text)

    def worker_finished(self, worker=None):
        worker = worker or self.worker
        if worker is None or worker is not self.worker:
            return
        # Resolve the result after the thread stops, before releasing its reference.
        try:
            if worker.error_text is not None:
                self.worker_error(worker.error_text)
            elif worker.on_done:
                worker.on_done(worker.result_value)
        except Exception as exc:
            self.worker_error(str(exc))
        finally:
            if self.progress_dialog is not None:
                dialog, self.progress_dialog = self.progress_dialog, None
                dialog.finish_wait()
                dialog.deleteLater()
            self.busy = False
            self._set_workspace_enabled(True)
            self.statusBar().setEnabled(True)
            self.ai_model_changed(clear_history=False)
            self._sync_tool_state()
            self.worker = None
            worker.deleteLater()
            self.schedule_thumbnails()
            if self._close_after_ocr:
                self._close_after_ocr = False
                QTimer.singleShot(0, self.close)

    def pick_ocr(self, item):
        if not self._require_writable_doc():
            return
        row = self.ocr_list.row(item)
        lines = self.ocr_lines.get(self.index, [])
        if not 0 <= row < len(lines):
            return
        # Qt's QVariant conversion copies Python dictionaries. Resolve the
        # canonical line by row so proofreading updates the eventual PDF layer.
        line = lines[row]
        self.mark_selection({'kind':'ocr','rect':line['rect'],'text':line['text'],'line':line,'label':'OCR 识别结果 · 校对后加入搜索层'})

    def apply_ocr(self):
        if not self._page_ready_for_edit() or not self._require_writable_doc():
            return
        if not self.ocr_lines.get(self.index):
            self.status.setText('请先识别当前页。')
            return
        index = self.index
        try:
            self.engine.add_ocr_layer(index, self.ocr_lines[index])
            # Committing this page consumes only its pending OCR result. Keep
            # the other pages available after a whole-document recognition job.
            self.ocr_lines.pop(index, None)
            self._clear_search_results()
            self.refresh(preserve_view=True, changed_pages={index})
            self.status.setText(f'已将第 {index + 1} 页识别结果加入搜索层，可撤销。')
        except Exception as exc:
            self.error(exc)

    def export_text(self):
        if not self._allow_document_copy() or not self.require_doc(commit=False):
            return
        from PySide6.QtCore import QSaveFile
        document, revision = self.engine.doc, self.engine.revision

        def still_current():
            return (self.engine.doc is document and self.engine.revision == revision
                    and self._allow_document_copy())

        stem = Path(self.engine.path).stem if self.engine.path else '未命名文档'
        path, kind = QFileDialog.getSaveFileName(self, '导出文字', stem,
            'Markdown 全文 (*.md);;文本文件（当前页） (*.txt)')
        if not path or not still_current():
            return
        markdown = kind.startswith('Markdown')
        suffix = '.md' if markdown else '.txt'
        target = Path(path)
        if target.suffix.lower() != suffix:
            target = Path(path + suffix)
            if target.exists() and choose_modal(self, '覆盖文件', f'覆盖 {target.name}？',
                                               [('replace','覆盖'),('cancel','取消')],
                                               default='cancel', cancel='cancel') != 'replace':
                return
        output = QSaveFile(str(target))
        progress = None
        try:
            if not output.open(QIODevice.OpenModeFlag.WriteOnly):
                raise OSError(output.errorString())
            pages = range(self.engine.page_count) if markdown else (self.index,)
            if markdown:
                progress = QProgressDialog('正在导出 Markdown…', '取消', 0, len(pages), self)
                progress.setWindowModality(Qt.WindowModality.WindowModal)
            for page in pages:
                if progress:
                    progress.setValue(page)
                    if progress.wasCanceled() or not still_current():
                        return
                lines = self.ocr_lines.get(page)
                if markdown:
                    from markdown_export import markdown_page_text
                    body = markdown_page_text(self.engine.doc[page], ocr_lines=lines)
                    body = f'## 第 {page + 1} 页\n\n' + (body.strip() or '（本页无可提取文字）') + '\n\n'
                else:
                    body = '\n'.join(line['text'] for line in lines) if lines else self.engine.extract_text(page)
                data = body.encode('utf-8')
                if output.write(data) != len(data):
                    raise OSError(output.errorString())
            if progress:
                QApplication.processEvents()
                if progress.wasCanceled() or not still_current():
                    return
            if not output.commit():
                raise OSError(output.errorString())
        except Exception as error:
            self.error(error)
        finally:
            if output.isOpen():
                output.cancelWriting()
            if progress:
                progress.close()
                progress.deleteLater()

    def export_region_ocr(self, text):
        if not self._allow_document_copy():
            return
        self._export_text_file(text, '导出选区结果',
                               f'第{self.index+1}页-选区.md', 'Markdown (*.md)')

    def _export_text_file(self, text, title, suggested, file_filter):
        path = QFileDialog.getSaveFileName(self, title, suggested, file_filter)[0]
        if path:
            try:
                Path(path).write_text(text, encoding='utf-8')
            except Exception as e:
                self.error(e)

    def clear_chat(self):
        if not self._ai_active or self._ai_active['kind'] != 'agent_chat':
            self._invalidate_ai('阅读设置已更改，AI 请求已取消。')
        self.reading_session.clear()
        if hasattr(self, 'chat_view') and not self.agent_sidebar.has_session:
            self.chat_view.clear()
            self.agent_sidebar.show_session(False)

    def clear_translation_history(self):
        self._invalidate_ai('释义历史已清空，AI 请求已取消。')
        self.translation_history.clear()

    def say(self, who, text):
        self.agent_sidebar.stack.setCurrentIndex(1)
        self._append_ai_message(self.chat_view, who, text)

    @staticmethod
    def _append_ai_message(view, title, text):
        if hasattr(view, 'append_message'):
            view.append_message(title, text)
            return
        view.append('<p><b>' + html.escape(title) + '</b><br>' +
                    html.escape(text).replace('\n', '<br>') + '</p>')

    def ai_request_settings(self):
        provider = self.api_provider.currentIndex()
        url, model = self.api_url.currentData(), self.api_model.currentData()
        if (provider not in MODEL_OPTIONS or url != PROVIDERS[provider][1]
                or model not in {item[1] for item in self._ai_model_options(provider)}):
            raise ValueError('请选择当前服务对应的官方 API 地址和模型。')
        return url, model, PROVIDERS[provider][3]

    def preflight_ai(self, messages, model, output_limit, url):
        provider = next((i for i, p in enumerate(PROVIDERS) if p[1] == url), -1)
        custom = provider >= 0 and self.custom_models.contains(provider, model)
        preset = pricing_for_model(PROVIDERS[provider][2] if custom else model)
        if preset is None or provider < 0:
            raise ValueError('此模型暂无可用的计费预设。')
        currency = preset.currency
        account = self._ai_account(url, currency)
        rates = self.ai_rate_overrides.get(self._custom_rate_key(provider, model) if custom else model)
        billing = {'url': url, 'model': model, 'currency': currency, 'rates': rates, 'custom': custom,
                   'output_limit': output_limit, 'deepseek_auto': self.ai_deepseek_auto.isChecked()}
        forecast = self._ai_forecast(messages, billing)
        budget = self.ai_budget.value()
        if budget and account['unknown']:
            raise ValueError('上次请求缺少可核验计费用量。请先核对服务商账单；关闭本地额度限制才可继续。')
        if budget and forecast is None:
            raise ValueError('此模型尚无已核验单价，请在连接与成本设置填写每百万 tokens 单价，或将本地额度设为 0。')
        if budget and account['cost'] + forecast > budget:
            raise ValueError('预计本次请求将超过本次运行额度。请降低输出/上下文上限或调整额度。')
        return {**billing, 'estimate': forecast, 'budget': budget}

    @staticmethod
    def _ai_forecast(messages, billing):
        rates = billing['rates']
        if billing.get('custom'):
            if rates is None:
                return None
            input_rate = max(rates.input, rates.cached_read)
            return (estimate_input(messages) * input_rate + billing['output_limit'] * rates.output) / 1_000_000
        return planned_cost(billing['model'], messages, billing['output_limit'], rates)

    def _refresh_ai_controls(self):
        idle = not self.busy and not self.ai_busy
        self.send_btn.setEnabled(idle and self._document_can_copy())
        self.ai_test_button.setEnabled(idle)
        self.ai_cancel_button.setVisible(self.ai_busy)
        self.ai_progress_label.setVisible(self.ai_busy)
        if not self.ai_busy:
            self.ai_progress_label.stop()

    def _refresh_ai_progress(self):
        active = self._ai_active
        if active is None:
            return
        phase = {'preparing': '正在准备页面与上下文', 'awaiting_grant': '正在检查额度',
                 'requesting': '正在等待模型响应', 'cancelling': '正在取消请求'}.get(active['phase'], '正在处理')
        stage = phase if active['kind'] == 'agent_chat' else active['caption'] + '\n' + phase
        self.ai_progress_label.start(stage, started=active['started'])
        self.ai_progress_label.setToolTip(active['caption'])
        popup = active['details'].get('popup')
        if popup:
            popup.set_progress(phase, active['started'])

    def _ai_state_changed(self, request_id, phase):
        if self._ai_active and self._ai_active['id'] == request_id:
            self._ai_active['phase'] = phase
            self._refresh_ai_progress()

    def _invalidate_ai(self, reason):
        self._ai_epoch += 1
        self.cancel_ai(reason=reason)

    def cancel_ai(self, _checked=False, *, reason='AI 请求已取消。'):
        if getattr(self, 'parallel', None) is not None and self.parallel.document is not None:
            self.parallel.translation.cancel(cancel_request=False)
        active = self._ai_active
        if active is not None:
            active['cancel_reason'] = reason
            active['phase'] = 'cancelling'
            self._refresh_ai_progress()
            self.ai_service.cancel(active['id'], reason=reason)

    def _start_ai(self, settings, messages, billing, *, kind, caption, details=None,
                  source=None, page=None, image_slot=None, source_lease=None, agent=None, pdf_tools=None):
        if kind != 'connection' and not self._document_can_copy():
            if source_lease is not None:
                source_lease.close()
            raise ValueError('此 PDF 不允许复制或导出内容。')
        if self.ai_ocr.busy:
            if source_lease is not None:
                source_lease.close()
            raise ValueError('请等待当前 AI OCR 完成，或先取消识别。')
        if self._ai_closing:
            self._ai_closing = False
            self._ai_close_approved = False
            self._ai_close_retry.stop()
        if not self.ai_service.resume():
            if source_lease is not None:
                source_lease.close()
            raise ValueError('上一项 AI 请求正在结束，请稍后重试。')
        if self.integrity is not None:
            report = self.integrity.check('ai')
            if not report.ok:
                if source_lease is not None:
                    source_lease.close()
                raise ValueError(report.message())
        url, model, protocol = settings
        cache_mode = 'explicit' if billing.get('custom') and protocol == 'responses' else self._ai_cache_mode(protocol)
        billing = {**billing, 'cache_mode': cache_mode, 'kind': kind}
        plan = dict(url=url, model=model, protocol=protocol, messages=messages,
                    output_limit=billing['output_limit'],
                    cache_mode=cache_mode if protocol == 'responses' else 'explicit',
                    reasoning='none', source=source, page=page, image_slot=image_slot)
        if agent is not None:
            plan['agent'] = agent
        if pdf_tools is not None:
            if kind != 'agent_chat' or not self.agent_pdf_tools_enabled():
                if source_lease is not None:
                    source_lease.close()
                raise ValueError('请先开启编辑工具。')
            plan['pdf_tools'] = pdf_tools
        active = dict(id=None, epoch=self._ai_epoch, document=(id(self.engine.doc), self.engine.revision),
                      started=time.monotonic(), phase='preparing', kind=kind, caption=caption,
                      messages=messages, billing=billing, details=details or {}, plan=plan)
        guard = getattr(self, 'send_guard', None)
        if guard:
            try:
                guard.check(active)
                if (active['document'] != (id(self.engine.doc), self.engine.revision)
                        or active['epoch'] != self._ai_epoch or self.ai_busy or self._ai_closing):
                    raise ValueError('文档或设置已变化，请重新发送。')
            except Exception:
                if source_lease is not None:
                    source_lease.close()
                raise
        request_id = self.ai_service.start(plan, source_lease=source_lease)
        active['id'] = request_id
        self._ai_active = active
        self.ai_busy = True
        self._ai_timer.start()
        self._refresh_ai_controls()
        self._refresh_ai_progress()

    def _ai_prepared(self, request_id, payload):
        active = self._ai_active
        if active is None or active['id'] != request_id:
            return
        if ((active['kind'] != 'connection' and not self._document_can_copy())
                or active['epoch'] != self._ai_epoch or
                active['document'] != (id(self.engine.doc), self.engine.revision)):
            self.cancel_ai(reason='文档或设置已更改，AI 请求已取消。')
            return
        try:
            if active['plan'].get('agent') is not None:
                from agent_context import apply_prepared

                apply_prepared(active['messages'], payload, limit=active['plan']['agent']['limit'])
                if payload.get('agent_delivery') == 'index':
                    active['details']['indexed'] = True
            slot = active['plan']['image_slot']
            if slot is not None:
                data = payload.get('image_data_url')
                if not isinstance(data, str) or not data.startswith('data:image/'):
                    raise ValueError('AI 页面图像准备失败。')
                active['messages'][slot[0]]['content'][slot[1]]['image_url']['url'] = data
            billing = active['billing']
            cost_messages = active['messages']
            if active['plan'].get('pdf_tools'):
                from agent_context import pdf_tool_billing_messages
                if not self.agent_pdf_tools_enabled() or not self._agent_controller().pdf_tools_request_current(active['details']):
                    raise ValueError('编辑授权已变化，请重新发送。')
                cost_messages = pdf_tool_billing_messages(cost_messages, active['plan']['pdf_tools'])
            forecast = self._ai_forecast(cost_messages, billing)
            account = self._ai_account(billing['url'], billing['currency'])
            if billing['budget'] and (account['unknown'] or forecast is None or
                                      account['cost'] + forecast > billing['budget']):
                raise ValueError('页面准备后预计费用超过额度，或上次请求费用未知。请核对额度和账单。')
            billing['estimate'] = forecast
        except Exception as exc:
            self.cancel_ai(reason=str(exc))
            return
        active['phase'] = 'requesting'
        self._refresh_ai_progress()
        self.ai_service.grant(request_id)

    def _ai_settled(self, request_id, outcome):
        active = self._ai_active
        if active is None or active['id'] != request_id:
            return
        self._ai_active = None
        self.ai_busy = False
        self._ai_timer.stop()
        self._refresh_ai_controls()
        popup = active['details'].get('popup')
        if getattr(self, '_translation_popup', None) is popup:
            self._translation_popup = None
        try:
            self._finish_ai_outcome(active, outcome)
        except Exception:
            message = 'AI 结果处理失败。请核对服务商用量后重试。'
            if not active.get('usage_recorded') and (outcome.get('status') == 'ok' or outcome.get('usage_unknown')):
                billing = active['billing']
                account = self._ai_account(billing['url'], billing['currency'])
                account['unknown'] = True
                account['last'] = f'本次费用未知（{billing["currency"]}）'
                self._refresh_ai_usage()
            self.status.setText(message)
            if popup:
                popup.set_error(message)

    def _finish_ai_outcome(self, active, outcome):
        billing = active['billing']
        result = outcome.get('result')
        fee = ''
        if outcome.get('status') == 'ok' and isinstance(result, dict):
            fee = self.record_ai_usage(result, billing)
            active['usage_recorded'] = True
        elif outcome.get('usage_unknown'):
            fee = self.record_ai_usage({}, billing)
            active['usage_recorded'] = True
        valid = (active['epoch'] == self._ai_epoch and
                 active['document'] == (id(self.engine.doc), self.engine.revision))
        if active['kind'] == 'parallel_translation':
            active['details']['coordinator'].settle(active, outcome, valid)
            return
        if active['kind'] == 'agent_chat':
            agent = self._agent_controller()
            details = active['details']
            answer = result.get('content') if isinstance(result, dict) else None
            has_proposal = bool(active['plan'].get('pdf_tools') and isinstance(result, dict)
                                and isinstance(result.get('edit_action'), dict))
            failure = (outcome.get('status') != 'ok' or (not has_proposal and not (isinstance(answer, str) and answer.strip()))
                       or result.get('status') in ('cancelled', 'failed'))
            restore_attachment = (valid and details['generation'] == agent.generation and failure
                                  and not self.ai_prompt.toPlainText().strip()
                                  and self.agent_sidebar.attachment is None)
            agent.completed(active, outcome, valid)
            if active['plan'].get('pdf_tools'):
                self.agent_edits.settled(valid and not failure and not active.get('cancel_reason'))
            if restore_attachment:
                self.agent_sidebar.set_attachment(details.get('attachment'))
            if (valid and details['generation'] == agent.generation
                    and outcome.get('error_code') in ('agent_scan_text', 'agent_scan_limit')):
                notify(self, '附件未发送', outcome['error'], level='alert')
            if valid and outcome.get('error_code') == 'missing_api_key' and self.panel.currentIndex() == 1:
                self._show_ai_connection_settings(self.api_key_button)
            return
        popup = active['details'].get('popup')
        if outcome.get('status') != 'ok' or not valid:
            message = active.get('cancel_reason') or outcome.get('error') or 'AI 请求已停止。'
            if not valid:
                message = active.get('cancel_reason') or '文档或设置已更改，结果已丢弃。'
            missing_key = valid and outcome.get('error_code') == 'missing_api_key'
            if popup:
                popup.set_error(message, fee=fee, offer_settings=missing_key)
            elif missing_key and self.dock.isVisible() and self.panel.currentIndex() == 1:
                self._show_ai_connection_settings(self.api_key_button)
            if valid:
                self.say(active['caption'], message + ('\n' + fee if fee else ''))
            self.status.setText(message)
            return
        if result.get('status') in ('failed', 'cancelled'):
            message = '服务未完成响应，请检查服务状态和用量。'
            if popup:
                popup.set_error(message, fee=fee)
            else:
                self.say(active['caption'], message + '\n' + fee)
            self.status.setText(message)
            return
        if active['kind'] == 'translation':
            meanings = format_translation(result)
            popup.set_result(meanings, fee=fee)
            selected = active['details']['selected']
            self._agent_controller().remember_translation(active['details'].get('page', self.index), selected, meanings)
            term = selected if len(selected) <= 80 else selected[:79] + '…'
            self._append_ai_message(self.translation_history, term,
                f'基本释义：{meanings["basic"]}\n语境释义：{meanings["context"]}\n{fee}')
        elif active['kind'] == 'connection':
            content = result.get('content') or '响应已返回，但没有正文。'
            self.say('连接测试', f'已收到模型响应。此测试未发送 PDF、选区或阅读历史。\n{content}\n{fee}')
        else:
            details = active['details']
            submitted = details['submitted']
            self.chat_view.append_message('', submitted.strip() or active['caption'], role='user')
            if details['dropped']:
                self.say('上下文', f'为控制用量，已移除最早 {details["dropped"]} 轮对话。')
            if self.ai_prompt.toPlainText() == submitted:
                self.ai_prompt.clear()
            text = format_page_explanation(result)
            self.say(active['caption'], text + '\n' + fee)
            if result.get('status') == 'incomplete':
                self.say('输出提示', '回答可能不完整。')
            self.reading_session.commit(details['pending'], text)
        self.status.setText(active['caption'] + '完成。')

    def translate_with_ai(self, payload):
        if not self._allow_document_copy():
            return
        if self.busy or self.ai_busy:
            self.status.setText('请等待当前任务完成，或取消 AI 请求。')
            return
        selected = payload.get('text', '')
        if not selected.strip():
            return
        popup = None
        try:
            settings = self.ai_request_settings()
            messages = prepare_translation_messages(selected, payload.get('paragraph', ''),
                                                     limit=self.ai_context_limit.value())
            billing = self.preflight_ai(messages, settings[1], TRANSLATION_MAX_OUTPUT_TOKENS, settings[0])
            popup = TranslationPopup(self)
            self._translation_popup = popup
            popup.cancelRequested.connect(self.cancel_ai)
            popup.settingsRequested.connect(self._open_translation_key_settings)
            popup.show_pending(selected)
            self._start_ai(settings, messages, billing, kind='translation', caption='AI 释义',
                           details=dict(popup=popup, selected=selected, page=self.index))
        except Exception as exc:
            if popup:
                popup.set_error(str(exc))
            self.status.setText(str(exc))

    def _ai_account(self, url, currency):
        key = (billing_identity(url), currency)
        return self.ai_ledger.setdefault(key, {'cost': 0., 'unknown': False, 'requests': 0, 'last': ''})

    def _ai_cache_mode(self, protocol):
        if protocol != 'responses':
            return 'provider'
        return 'implicit' if self.ai_cache.isChecked() else 'explicit'

    @staticmethod
    def _ai_amount(amount, currency):
        if 0 < amount < .000001:
            return f'低于 0.000001 {currency}'
        value = f'{amount:.6f}'.rstrip('0').rstrip('.')
        return f'{value} {currency}'

    def _refresh_ai_usage(self, *_):
        model = self.api_model.currentData()
        provider = self.api_provider.currentIndex()
        custom = self.custom_models.contains(provider, model)
        preset = pricing_for_model(PROVIDERS[provider][2] if custom else model)
        if preset is None:
            self.ai_usage_label.setText('尚无用量')
            return
        currency = preset.currency
        url = PROVIDERS[self.ai_provider_index][1]
        identity = billing_identity(url)
        account = self.ai_ledger.get((identity, currency))
        if not account or not account['last']:
            self.ai_usage_label.setText(f'尚无用量 · {currency}')
            return
        if account['unknown'] and not account['cost']:
            total = f'累计费用未知（{currency}）'
        elif account['unknown']:
            total = f'已知累计估算 {self._ai_amount(account["cost"], currency)}，另有未知费用'
        else:
            total = f'累计估算 {self._ai_amount(account["cost"], currency)}'
        self.ai_usage_label.setText(f'{account["last"]}\n{total}')

    def record_ai_usage(self, result, context):
        self._ai_pending_billing = None
        currency = context['currency']
        account = self._ai_account(context['url'], currency)
        usage = result.get('usage')
        if 'kind' in context:
            key = (billing_identity(context['url']), context['model'], context['kind'], context['cache_mode'])
            self.ai_cache_stats.setdefault(key, CacheStats()).record(usage)
        summary = usage_summary(usage)
        amount = None
        if context.get('custom'):
            rates = context['rates']
            if rates is not None and summary is not None and summary['cache_breakdown_known']:
                uncached = summary['input_tokens'] - summary['cached_read_tokens']
                amount = (uncached * rates.input + summary['cached_read_tokens'] * rates.cached_read
                          + summary['output_tokens'] * rates.output) / 1_000_000
                label = '手动单价'
        else:
            estimate = estimate_request_cost(
                context['model'], usage, result.get('service_tier', 'default'), rates=context['rates'],
                deepseek_auto=context['deepseek_auto'], started_at=result.get('started_at'),
                finished_at=result.get('finished_at'),
            )
            if estimate is not None:
                amount, label = estimate.amount, estimate.pricing_label
        account['requests'] += 1
        if amount is None:
            account['unknown'] = True
            fee = f'本次费用未知（{currency}）'
        else:
            account['cost'] += amount
            fee = f'本次估算 {self._ai_amount(amount, currency)}（{label}）'
        parts = []
        if summary is not None:
            details = usage.get('input_tokens_details', usage.get('prompt_tokens_details')) or {}
            parts.append(f'输入 {summary["input_tokens"]}')
            if 'cached_tokens' in details or 'prompt_cache_hit_tokens' in usage:
                ratio = (f'{summary["cached_read_tokens"] / summary["input_tokens"]:.1%}'
                         if summary['input_tokens'] else '—')
                parts.append(f'缓存读 {summary["cached_read_tokens"]}（{ratio}）')
            if ('cache_write_tokens' in details or
                    (isinstance(details.get('cache_write_tokens_details'), dict) and summary['cache_breakdown_known'])):
                parts.append(f'缓存写 {summary["cache_write_tokens"]}')
            parts.append(f'输出 {summary["output_tokens"]}')
        account['last'] = (' · '.join(parts) + '\n' if parts else '') + fee
        self._refresh_ai_usage()
        return fee

    def test_ai_connection(self):
        if self.busy or self.ai_busy:
            return
        try:
            settings = self.ai_request_settings()
            messages = [{'role': 'user', 'content': 'Reply with OK only.'}]
            billing = self.preflight_ai(messages, settings[1], 256, settings[0])
            self._start_ai(settings, messages, billing, kind='connection', caption='连接测试')
        except Exception as exc:
            self.status.setText(str(exc))

    def send_ai(self):
        if self.busy or self.ai_busy or not self._allow_document_copy() or not self.require_doc(commit=False):
            return
        if not self.agent_capabilities().get('vision', False):
            self.show_panel(1)
            self.agent_sidebar.model_button.setFocus()
            self.status.setText('此模型仅支持文字。请切换到支持页面画面的模型。')
            return
        if not self.include_image.isChecked():
            self.status.setText('整页解释需要发送当前页画面。')
            self.include_image.setFocus()
            return
        source_lease = None
        try:
            submitted = self.ai_prompt.toPlainText()
            page_index = self.index
            context = f'当前页：第 {page_index + 1} 页。'
            selected = self._last_selected_text if self.include_text.isChecked() else ''
            if selected and self.selection and self.selection.get('math_risk'):
                context += '选中文字中的公式可能有提取错误，请以页面画面为准。'
            settings = self.ai_request_settings()
            messages, pending, dropped = self.reading_session.prepare(
                READING_SYSTEM, context, page_explanation_prompt(submitted.strip()), selected=selected,
                page_key=(id(self.engine.doc), self.engine.revision, page_index),
                image_supplier=lambda: 'paperdesk:pending-image', limit=self.ai_context_limit.value(),
                scope=(id(self.engine.doc), settings[0], settings[1]))
            billing = self.preflight_ai(messages, settings[1], self.ai_output_limit.value(), settings[0])
            slot = next(([mi, pi] for mi, message in enumerate(messages)
                         if isinstance(message.get('content'), list)
                         for pi, part in enumerate(message['content'])
                         if part.get('type') == 'image_url' and
                         part['image_url']['url'] == 'paperdesk:pending-image'), None)
            source = None
            if slot is not None:
                snapshot = self._render_source
                if not snapshot or snapshot[2:] != (id(self.engine.doc), self.engine.revision):
                    raise ValueError('页面尚未准备好，请稍后重试。')
                path, password = snapshot[:2]
                clean = bool(self.engine.source_path and not self.engine.dirty and path == self.engine.source_path)
                fingerprint = self.engine._source_fingerprint
                source = dict(path=path, password=password,
                              expected_fingerprint=[*fingerprint[:4], fingerprint[4].hex()] if clean else None)
                if not clean:
                    source_lease = open(path, 'rb')
            self._start_ai(settings, messages, billing, kind='page', caption=f'第 {page_index + 1} 页解释',
                           details=dict(pending=pending, submitted=submitted, dropped=dropped),
                           source=source, page=page_index if slot is not None else None,
                           image_slot=slot, source_lease=source_lease)
            source_lease = None
        except Exception as exc:
            if source_lease is not None:
                source_lease.close()
            self.status.setText(str(exc))

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith('.pdf') for u in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        for u in event.mimeData().urls():
            if u.toLocalFile().lower().endswith('.pdf'):
                self.open_file(u.toLocalFile())
                break

    def _ai_close_edit_state(self):
        inline = None
        if self.view.has_inline:
            inline = (id(self.inline_context), self.view.inline_text(), tuple(self.view.inline_rect()),
                      self.view.inline_runs())
        sidebar = None
        if self.selection and self.selection.get('kind') in {'text', 'newtext', 'annotation', 'ocr'}:
            sidebar = (id(self.selection), self.text_edit.toPlainText(), dict(self._sidebar_style_delta))
        formula = self.formulas.dialog.draft() if self.formulas.dialog is not None else None
        return inline, sidebar, formula, self.formula_quick_edit.draft_state()

    def _shutdown_ai_for_close(self, event):
        self.parallel.close(closing=True)
        self._text_profile_timer.stop()
        self._invalidate_ai('窗口已关闭，AI 请求已取消。')
        self._discard_region_request()
        reading_stopped = self.ai_service.shutdown(total_ms=0 if self._ai_closing else 250)
        ocr_stopped = self.ai_ocr.shutdown(total_ms=0 if self._ai_closing else 250)
        if reading_stopped and ocr_stopped:
            self._ai_closing = False
            self._ai_close_retry.stop()
            return True
        self._ai_closing = True
        self._ai_close_approved = True
        self._ai_close_document = (id(self.engine.doc), self.engine.revision)
        self._ai_close_edits = self._ai_close_edit_state()
        self.status.setText('正在结束 AI 请求…')
        self._ai_close_retry.start(100)
        event.ignore()
        return False

    def closeEvent(self, event):
        if not self._close_presentation():
            event.ignore()
            return
        if (self._ai_closing and getattr(self, '_ai_close_approved', False)
                and not (self.recovery and self.recovery.ending)
                and self._ai_close_edits != self._ai_close_edit_state()):
            self._ai_close_approved = False
            self._ai_close_retry.stop()
            self.status.setText('编辑状态已变化，已停止自动关闭。请完成或取消草稿后再关闭。')
            event.ignore()
            return
        if (self._ai_closing and getattr(self, '_ai_close_document', None)
                != (id(self.engine.doc), self.engine.revision)):
            self._ai_close_approved = False
        if self.recovery and self.recovery.ending:
            # Windows is ending this session. Do not commit drafts, ask modal
            # questions, or wait for a busy network/model worker to finish.
            if not self._shutdown_ai_for_close(event):
                return
            self.recovery.about_to_quit()
            self.ai_output_panel.shutdown()
            self.thumb_timer.stop()
            event.accept()
            return
        if self._local_ocr_closing:
            if self._local_ocr_worker is not None:
                event.ignore()
                return
        elif self.busy:
            if self.progress_dialog is not None:
                self._close_after_ocr = True
                self.worker.cancelled = True
                self.progress_dialog.request_cancel()
                self.view.clear_region_selection()
                self.status.setText('正在取消识别…')
            else:
                self.status.setText('请等待当前任务完成。')
            event.ignore()
            return
        elif not (getattr(self, '_update_close_approved', False)
                  or getattr(self, '_ai_close_approved', False) or self.unsaved()):
            event.ignore()
            return
        elif self._local_ocr_used:
            self._local_ocr_closing = True
            self.view.clear_region_selection()
            self._set_workspace_enabled(False)
            self.status.setText('正在关闭 OCR…')
            self._reset_local_ocr()
            event.ignore()
            return
        self._ai_close_approved = True
        if self.recovery:
            try:
                self.recovery.before_document_change()
            except Exception as error:
                self._ai_close_approved = False
                self._ai_close_retry.stop()
                self.error(error)
                event.ignore()
                return
        if not self._shutdown_ai_for_close(event):
            return
        self.agent_edits.reset()
        self.ai_output_panel.shutdown()
        self.chat_view.shutdown()
        if self.recovery:
            self.recovery.normal_close()
        self.thumb_timer.stop()
        self.formulas.shutdown()
        self.view.clear_page()
        self.view.continuous.shutdown()
        self.renderer.shutdown()
        try:
            self._render_files.cleanup()
        except PermissionError:
            # A bounded recovery flush may still hold its immutable snapshot.
            # Keep that temporary file rather than disrupting Windows logout.
            pass
        event.accept()


def parse_pages(text, count):
    result = []
    for part in text.replace('，',',').split(','):
        if '-' in part:
            a,b = map(int,part.strip().split('-'))
            values = range(a,b+1) if a<=b else range(a,b-1,-1)
        else:
            values = [int(part.strip())]
        for p in values:
            if not 1<=p<=count:
                raise ValueError(f'页码 {p} 超出范围 1–{count}。')
            if p-1 not in result:
                result.append(p-1)
    if not result:
        raise ValueError('请选择至少一页。')
    return result


def main(*, startup=None):
    global has_key
    smoke = len(sys.argv)>2 and sys.argv[1]=='--smoke-test'
    if smoke:
        os.environ['QT_QPA_PLATFORM']='offscreen'
        has_key = lambda _url: False
    if startup is None:
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
        app = QApplication(sys.argv)
    else:
        app = startup.app
        startup.stage('正在准备主窗口…')
    app.setApplicationName('PaperDesk')
    app.setApplicationVersion(VERSION)
    app.setWindowIcon(application_icon())
    app.setStyle('Fusion')
    if smoke:
        from PySide6.QtGui import QFontDatabase
        QFontDatabase.addApplicationFont(str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/msyh.ttc'))
    if startup is None:
        configure_interface_font(app)
    app.setStyleSheet(STYLE)
    window = MainWindow(recovery_root=None if smoke else default_recovery_root())
    if not smoke:
        from ai_privacy import install_send_guard
        install_send_guard(window)
    from PySide6.QtGui import QCursor
    from window_chrome import place_startup_window
    screen = app.screenAt(QCursor.pos()) or app.primaryScreen()
    if screen is not None:
        place_startup_window(window, screen)
    window.show()
    if startup is not None:
        QTimer.singleShot(0, startup.close)
    if smoke:
        report_path = Path(sys.argv[2]).resolve()
        report_path.parent.mkdir(parents=True,exist_ok=True)
        def wait_preview():
            deadline = time.monotonic() + 20
            window.view.flush_render()
            while window.view.render_scale <= 0 or window.view.render_busy:
                if time.monotonic() >= deadline:
                    raise TimeoutError('Background PDF preview did not finish')
                app.processEvents()
                time.sleep(.005)
        try:
            window.engine.new()
            window.engine.add_text(0,(40,50,550,150),'PaperDesk 中文验证 α β ∑ ∫ ∞ 𝑥',size=18)
            window.engine.highlight(0,(40,50,550,150))
            window.refresh()
            app.processEvents()
            wait_preview()
            window.grab().save(str(report_path.with_suffix('.png')))
            window.toggle_fullscreen()
            assert window.isFullScreen()
            window.toggle_fullscreen()
            assert not window.isFullScreen()
            # Exercise both Snap-sized and full toolbar layouts. Offscreen
            # Qt's virtual monitor can itself be smaller than a desktop.
            window.resize(640, 450)
            app.processEvents()
            assert window.size() == QSize(640, 450) and window._compact_workspace
            window.resize(1280, 720)
            app.processEvents()
            assert not window._compact_workspace and window.view.isVisible()
            window.start_presentation()
            slide = window._presentation
            assert slide is not None and slide.page_index == 0
            deadline = time.monotonic() + 20
            while slide._image is None and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(.005)
            assert slide._image is not None and not slide._image.isNull()
            assert slide.close() and window._presentation is None
            text = window.engine.extract_text(0)
            assert '中文验证' in text and '𝑥' in text
            window.engine.undo()
            window.engine.redo()
            window.mode('text')
            window.draw_region((40,200,500,280))
            assert window.view.has_inline
            window.view.inline_editor.setPlainText('Inline voltage selection')
            window.view.inline_editor.selectAll()
            toolbar = window.view._inline.selection_toolbar.widget()
            sigma = next(b for b in toolbar.findChildren(QPushButton)
                         if b.property('selectionAction') == 'formula')
            sigma.click()
            formula_draft = window.formulas.dialog
            assert formula_draft and formula_draft.draft()['text'] == 'Inline voltage selection'
            deadline = time.monotonic() + 20
            while not formula_draft.commit_button.isEnabled() and time.monotonic() < deadline:
                app.processEvents()
                time.sleep(.005)
            assert formula_draft.commit_button.text() == '原文替换' and formula_draft.commit_button.isEnabled()
            assert formula_draft.append_button.isVisible() and formula_draft.append_button.text() == '新建插入'
            formula_draft.reject()
            assert window.view.has_inline and window.view.inline_editor.textCursor().hasSelection()
            assert window.commit_inline()
            assert 'Inline voltage selection' in window.engine.extract_text(0)
            window.view.flush_render()
            wait_preview()
            raster_item = window.view._raster_item
            raster_key = raster_item.pixmap().cacheKey()
            block = next(b for b in window.engine.doc[0].get_text('blocks')
                         if 'Inline voltage selection' in b[4].replace('\xa0',' '))
            window.pick((block[0]+5,(block[1]+block[3])/2))
            assert window.view.has_original_selection and not window.view.has_inline
            assert window.view._raster_item is raster_item and raster_item.pixmap().cacheKey() == raster_key
            payload = window.view.original_selection_payload()
            payload.update(operation='insert', insert_text='X')
            window.edit_original_selection(payload)
            assert window.view.has_inline and window.view.inline_text().startswith('X')
            window.cancel_inline()
            assert not window.view.has_inline and not window.view.has_original_selection
            assert window.view._raster_item is raster_item
            assert raster_item.pixmap().cacheKey() == raster_key
            window.ribbon.setCurrentIndex(1)
            window.mode_buttons['highlight'].click()
            assert window.view.mode == 'highlight'
            assert window.mode_buttons['highlight'].isChecked()
            window.escape_action()
            assert window.view.mode == 'select' and window.mode_buttons['select'].isChecked()
            window.ribbon.setCurrentIndex(0)
            ribbon_controls = window.top_chrome.findChildren(RibbonButton)
            assert len(ribbon_controls) == 40 and window.ribbon.count() == 6
            assert window.ribbon.height() == 72
            for control in ribbon_controls:
                assert control.toolTip() and control.accessibleName()
                pixmap = control.icon().pixmap(QSize(18, 18), 1.5)
                assert pixmap.size() == QSize(27, 27) and pixmap.devicePixelRatioF() == 1.5
                pixels = pixmap.toImage()
                assert any(pixels.pixelColor(x, y).alpha() for x in range(27) for y in range(27))
            wait_preview()
            assert window.view.render_scale >= window.view.transform().m11()*window.view.devicePixelRatioF()
            icon = window.windowIcon()
            icon_dpr_sizes = [icon.pixmap(QSize(24, 24), dpr).width() for dpr in (1.0, 2.0)]
            assert not app.windowIcon().isNull() and not icon.isNull() and icon_dpr_sizes == [24, 48]
            assert not window.header_logo.pixmap().isNull()
            from branding import asset_path
            for direction in ('up', 'down', 'left', 'right'):
                image = QImage(str(asset_path('scrollbars') / (direction + '.png')))
                assert not image.isNull() and image.hasAlphaChannel()
            from color_picker import choose_color
            QTimer.singleShot(0, lambda: app.activeModalWidget().accept())
            assert choose_color(QColor('#2463c2'), window, '文字颜色').name() == '#2463c2'
            assert window.windowFlags() & Qt.WindowType.FramelessWindowHint
            assert window.header_bar.height() == 34
            assert window.window_chrome.controls.isVisible()
            window._set_workspace_enabled(False)
            assert window.window_chrome.close_button.isEnabled()
            assert not window.ribbon.isEnabled() and not window.action_bar.isEnabled()
            window._set_workspace_enabled(True)
            from formula_service import FormulaService
            formula_service = FormulaService(window)
            rendered, formula_errors = [], []
            formula_service.ready.connect(lambda _, value: rendered.append(value))
            formula_service.failed.connect(lambda _, value: formula_errors.append(value))
            try:
                for fmt, source in [('latex', r'\frac{x^2}{2}'),
                                    ('mathml', '<math><msqrt><mi>α</mi></msqrt></math>'),
                                    ('unicodemath', '(a+b)/c')]:
                    count = len(rendered)
                    formula_service.render({'format':fmt,'text':source,'size':24,'color':'#000000'})
                    deadline = time.monotonic()+15
                    while len(rendered) == count and not formula_errors:
                        if time.monotonic() > deadline:
                            raise TimeoutError('Formula worker did not finish')
                        app.processEvents()
                        time.sleep(.005)
                    assert not formula_errors, formula_errors
                equation = rendered[0]
                handle = window.engine.insert_formula(0,(40,350,40+equation.width,350+equation.height),
                                                       equation.pdf_bytes,equation.source,window.engine.revision)
                assert handle['supported']
                window.engine.undo()
                window.engine.redo()
                with tempfile.TemporaryDirectory(prefix='paperdesk-formula-smoke-') as directory:
                    copy_path = Path(directory)/'formula.pdf'
                    window.engine.save_copy(copy_path)
                    check = PDFEngine()
                    check.open(copy_path)
                    try:
                        assert any(o['kind']=='formula' and o['supported'] for o in check.owned_objects(0))
                    finally:
                        check.doc.close()
            finally:
                formula_service.shutdown()
            # Exercise the packaged layout/navigation path without touching
            # user documents, credentials, or an external model service.
            from PySide6.QtGui import QWheelEvent
            def wheel(delta):
                viewport = window.view.viewport()
                point = viewport.rect().center()
                event = QWheelEvent(QPointF(point), QPointF(viewport.mapToGlobal(point)),
                    QPoint(), QPoint(0, delta), Qt.MouseButton.NoButton,
                    Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
                app.sendEvent(viewport, event)
                app.processEvents()
            window.engine.add_blank(window.engine.page_count)
            window.refresh()
            window.view.fit_page()
            wait_preview()
            revision = window.engine.revision
            nav = window.view.continuous
            assert nav.enabled and 1 in nav.pages
            window.view.centerOn(window.view.page_rect.center().x(), window.view.page_rect.bottom()+8)
            app.processEvents()
            visible = window.view.mapToScene(window.view.viewport().rect()).boundingRect()
            assert visible.intersects(window.view.page_rect) and visible.intersects(nav.pages[1])
            wheel(-120)
            assert window.index == 1 and window.pages.currentRow() == 1
            wheel(120)
            if window.index == 1:
                wheel(120)
            assert window.index == 0 and window.engine.revision == revision
            wait_preview()
            window.mode('text')
            window.draw_region((40,600,450,680))
            window.view.inline_editor.setPlainText('Sidebar animation draft')
            editor = window.view.inline_editor
            before_width = window.view.viewport().width()
            for expanded in (False, True):
                window.left_sidebar.set_expanded(expanded)
                window.right_sidebar.set_expanded(expanded)
                deadline = time.monotonic()+4
                while window.left_sidebar.animating or window.right_sidebar.animating:
                    if time.monotonic() > deadline:
                        raise TimeoutError('Sidebar animation did not finish')
                    app.processEvents()
                    time.sleep(.005)
                app.processEvents()
                assert window.view.inline_editor is editor
                assert window.view.inline_text() == 'Sidebar animation draft'
                assert window.engine.revision == revision
                if not expanded:
                    assert window.view.viewport().width() > before_width
                    assert window.left_sidebar_button.isVisible() and window.right_sidebar_button.isVisible()
            wheel(-120)
            assert window.index == 0 and window.view.has_inline
            window.cancel_inline()
            wait_preview()
            # Exercise the real AI subprocess and page preparation. Deliberately
            # replace the GRANT handler: smoke never reads a saved key or sends HTTP.
            ai_images = []
            def cancel_prepared_ai(request_id, payload):
                ai_images.append(payload)
                window.cancel_ai()
            window.ai_service.prepared.disconnect(window._ai_prepared)
            window.ai_service.prepared.connect(cancel_prepared_ai)
            window.send_ai()
            assert window.ai_busy and not window.busy
            assert window.center.isEnabled() and window.ribbon.isEnabled()
            deadline = time.monotonic()+20
            while window.ai_busy or window.ai_service._retired:
                if time.monotonic() > deadline:
                    raise TimeoutError('AI preparation/cancellation did not finish')
                app.processEvents()
                time.sleep(.005)
            assert len(ai_images) == 1 and ai_images[0]['image_data_url'].startswith('data:image/png;base64,')
            assert not any(account['requests'] for account in window.ai_ledger.values())
            assert not window.reading_session.turns
            window.ai_service.prepared.disconnect(cancel_prepared_ai)
            window.ai_service.prepared.connect(window._ai_prepared)
            # Verify the distinct frozen OCR worker and its native preparation
            # boundary. Never grant access to saved credentials or the network.
            cloud_prepared, cloud_outcomes = [], []
            cloud_process = window.ai_ocr._process
            cloud_process.prepared.disconnect(window.ai_ocr._grant)
            def cancel_prepared_ocr(request_id, payload):
                cloud_prepared.append(payload)
                window.ai_ocr.cancel()
            cloud_process.prepared.connect(cancel_prepared_ocr)
            window.ai_ocr.settled.connect(lambda _id, outcome: cloud_outcomes.append(outcome))
            with fitz.open() as snapshot:
                snapshot.insert_pdf(window.engine.doc, from_page=window.index, to_page=window.index)
                snapshot_data = snapshot.tobytes()
            window.ai_ocr.start_region(replace(window.ocr_config, backend='cloud'),
                                       snapshot_data, (40, 50, 300, 150))
            deadline = time.monotonic()+20
            while window.ai_ocr.busy or cloud_process._retired:
                if time.monotonic() > deadline:
                    raise TimeoutError('AI OCR preparation/cancellation did not finish')
                app.processEvents()
                time.sleep(.005)
            assert len(cloud_prepared) == len(cloud_outcomes) == 1
            assert cloud_outcomes[0]['status'] == 'cancelled'
            assert not cloud_outcomes[0]['may_have_billed'] and not cloud_outcomes[0]['usage_unknown']
            assert not any(account['requests'] for account in window.ai_ledger.values())
            cloud_process.prepared.disconnect(cancel_prepared_ocr)
            cloud_process.prepared.connect(window.ai_ocr._grant)
            # Offline packaged UI checks; no provider call or OS clipboard.
            window.chat_view.clear()
            math_reply = r'公式：\(x^2\)；\[\frac{a}{b}\]'
            window.say('AI', math_reply)
            deadline = time.monotonic()+20
            while window.chat_view._waiting or window.chat_view._active is not None:
                if time.monotonic() > deadline:
                    raise TimeoutError('AI formula rendering did not finish')
                app.processEvents()
                time.sleep(.005)
            assert len(window.chat_view._tokens)==2
            assert all(item['result'] is not None for item in window.chat_view._tokens.values())
            window.chat_view.selectAll()
            assert math_reply in window.chat_view._selected_source_text()
            window.show_panel(1)
            window.ai_output_panel.expand_button.click()
            floating = window.chat_view.window()
            assert floating is not window and floating.isVisible()
            window.say('AI', '悬浮窗期间收到的离线回复')
            floating.close()
            assert window.chat_view.parentWidget() is window.ai_output_panel and not floating.isVisible()
            assert '悬浮窗期间收到的离线回复' in window.chat_view.toPlainText()

            page_count = window.engine.page_count
            window.add_page_button.click()
            assert window.engine.page_count == page_count + 1 and window.index == 1
            window.undo_action()
            assert window.engine.page_count == page_count
            window.pages.setCurrentRow(0)
            wait_preview()
            synthetic_image = QImage(120, 60, QImage.Format.Format_RGB32)
            synthetic_image.fill(QColor('#315fd0'))
            window.insert_clipboard_image(synthetic_image)
            handle = window._image_object_target
            assert handle and handle['kind'] == 'image'
            source_rect = fitz.Rect(handle['rect'])
            target = source_rect + (20, 20, 20, 20)
            window.transform_selected_image({'id': handle['id'], 'rect': tuple(target)})
            assert window._image_object_target['rect'] == list(target)
            window.undo_action()
            assert window.engine.image_at(0, (source_rect.x0 + 5, source_rect.y0 + 5))['id'] == handle['id']
            window.undo_action()
            assert not any(item['kind'] == 'image' for item in window.engine.owned_objects(0))

            wait_preview()
            window.mode('text')
            window.draw_region((40, 460, 480, 540))
            assert window.view.has_inline
            editor = window.view.inline_editor
            window.update_inline_style({'font_family': 'Arial', 'size': 16.})
            editor.insertPlainText('Fixed size text')
            cursor = editor.textCursor()
            cursor.setPosition(0)
            cursor.setPosition(5, QTextCursor.MoveMode.KeepAnchor)
            editor.setTextCursor(cursor)
            window.update_inline_style({'bold': True})
            assert window.commit_inline()
            rich = window.selection['owned_text']
            assert {run['style']['size'] for run in rich['source']['runs']} == {16.}
            assert rich['source']['runs'][0]['style']['bold']
            narrowed = fitz.Rect(rich['rect'])
            narrowed.x1 = narrowed.x0 + 65
            resized = window.engine.transform_object(rich, narrowed)
            assert {run['style']['size'] for run in resized['source']['runs']} == {16.}
            assert resized['source']['text'] == 'Fixed size text'
            window.undo_action()
            window.undo_action()
            stats = CacheStats()
            stats.record(None)
            stats.record({'input_tokens': 100, 'output_tokens': 12, 'input_tokens_details': {'cached_tokens': 25}})
            assert (stats.request_count, stats.known_usage, stats.token_hit_rate) == (2, 1, .25)
            assert '25.0%' in format_cache_stats(stats)
            from formula_editor import FormulaEditorDialog
            from PySide6.QtCore import QMimeData
            draft_dialog = FormulaEditorDialog(window, draft={'text':'x=1'})
            image_pastes = []
            draft_dialog.sourcePasteRequested.connect(lambda value: image_pastes.append(value.hasImage()))
            clipboard_fixture = QMimeData()
            clipboard_fixture.setImageData(QImage(32,16,QImage.Format.Format_RGB32))
            draft_dialog.source_edit.insertFromMimeData(clipboard_fixture)
            assert image_pastes==[True] and draft_dialog.draft()['text']=='x=1'
            draft_dialog.set_ocr_state('warming')
            assert '正在启动服务' in draft_dialog.ocr_status.text()
            draft_dialog.set_ocr_state('recognizing')
            assert '正在识别' in draft_dialog.ocr_status.text()
            draft_dialog.set_ocr_state('done', '完成')
            assert not draft_dialog._ocr_timer.isActive()
            draft_dialog.reject()
            draft_dialog.deleteLater()
            progress_probe = WaitingProgressDialog('OCR smoke',3,window)
            progress_probe.show()
            first_angle = progress_probe.indicator.angle
            deadline = time.monotonic()+2
            while progress_probe.indicator.angle==first_angle:
                if time.monotonic()>deadline:
                    raise TimeoutError('Wait animation did not advance')
                app.processEvents()
                time.sleep(.005)
            progress_probe.request_cancel()
            assert progress_probe.isVisible() and progress_probe.value()==0
            progress_probe.finish_wait()
            assert not progress_probe.indicator.timer.isActive()
            progress_probe.deleteLater()
            wait_preview()
            resource_root = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
            assert (resource_root/'ocr_windows.ps1').is_file(), 'Windows OCR script missing'
            if getattr(sys, 'frozen', False):
                assert (resource_root/'ocr_runtime/runner.py').is_file(), 'Xiaomi OCR runner missing'
                if window.integrity is not None:
                    assert window.integrity.check('all', full_hash=True).ok, 'Release integrity failed'
            result = {'status':'pass','version':VERSION,'frozen':bool(getattr(sys,'frozen',False)), 'text':text,
                'formula_formats':['latex','mathml','unicodemath'],'formula_roundtrip':True,
                'inline_editor':True,'inline_raster_preserved':True,'tool_state':True,
                'original_glyph_selection':True,'first_input_preserved':True,
                'screen_dpr':window.view.devicePixelRatioF(),'render_scale':window.view.render_scale,
                'icon_dpr_sizes':icon_dpr_sizes,
                'ribbon_height':window.ribbon.height(),'integrated_window_controls':True,
                'animated_sidebars':True,'wheel_navigation':True,
                'flat_ribbon':True,'ribbon_commands':len(ribbon_controls),
                'ai_process_prepare_cancel':True,'ai_network_granted':False,
                'ai_ocr_prepare_cancel':True,'ai_ocr_network_granted':False,
                'animated_wait':True,'formula_image_paste':True,'ai_math_rendering':True,
                'image_objects':True,'blank_page':True,'ai_detached_output':True,
                'rich_text_fixed_size':True,'cache_usage_stats':True,
                'ocr_script':(Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/'ocr_windows.ps1').is_file()}
            report_path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            return
        except Exception:
            report_path.write_text(traceback.format_exc(),encoding='utf-8')
            raise
        finally:
            window.thumb_timer.stop()
            window._text_profile_timer.stop()
            window.ai_service.shutdown()
            window.ai_ocr.shutdown()
            window.ai_output_panel.shutdown()
            window.chat_view.shutdown()
            window.formulas.shutdown()
            window.view.continuous.shutdown()
            window.view.clear_page()
            window.renderer.shutdown()
            window._render_files.cleanup()
    if len(sys.argv)>1 and sys.argv[1].lower().endswith('.pdf'):
        QTimer.singleShot(0,lambda:window.open_file(sys.argv[1]))
    if window.recovery:
        QTimer.singleShot(300, lambda: window.recovery.show_records(automatic=True))
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
