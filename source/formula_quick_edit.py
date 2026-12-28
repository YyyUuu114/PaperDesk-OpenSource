"""Compact formula source, preview and confirmation in the editor sidebar."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QToolButton, QVBoxLayout, QWidget

from formula_render import normalize_input
from ribbon_icons import ribbon_icon


_DEFAULT_DRAFT = {'format': 'latex', 'text': '', 'size': 24.0, 'color': '#000000'}
_FORMATS = {'latex': 'LaTeX', 'mathml': 'MathML', 'unicodemath': 'UnicodeMath'}


class FormulaQuickEdit(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.setObjectName('formulaQuickEdit')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setAccessibleName('公式快捷编辑')
        self._controller = controller
        self._source_options = {key: value for key, value in _DEFAULT_DRAFT.items() if key != 'text'}
        self._operation = None
        self._original = None
        self._initial_insert = None
        self._alternate_draft = None
        self._requested_draft = None
        self._result = None
        self._preview = None
        self._loading = False
        self._cancelling = False
        self._preview_timer = QTimer(self, interval=180, singleShot=True)
        self._preview_timer.timeout.connect(self._request_preview)
        self.setStyleSheet('''
            QWidget#formulaQuickEdit { background:#faf9f6; }
            QToolButton#formulaQuickToggle, QPushButton { color:#333b3c; background:transparent;
                border:1px solid transparent; border-radius:5px; font-weight:400; }
            QToolButton#formulaQuickToggle { padding:3px 4px; text-align:left; font-weight:500; }
            QToolButton#formulaQuickToggle:hover, QPushButton:hover { background:#eeece7; }
            QToolButton#formulaQuickToggle:checked { background:#e1e4e0; }
            QToolButton#formulaQuickToggle:checked:hover, QToolButton#formulaQuickToggle:pressed,
            QPushButton:pressed { background:#d7ddd7; }
            QPushButton#formulaQuickInsert { color:#333b3c; background:#e1e4e0;
                border-color:#b5beb6; font-weight:500; }
            QPushButton#formulaQuickInsert:hover, QPushButton#formulaQuickInsert:pressed { background:#d7ddd7; }
            QToolButton#formulaQuickToggle:focus, QPushButton:focus, QPushButton#formulaQuickInsert:focus {
                border-color:#53625c; }
            QPushButton:disabled, QPushButton#formulaQuickInsert:disabled {
                background:transparent; border-color:transparent; color:#777d79; }
            QPlainTextEdit#formulaQuickSource { background:#faf9f6; color:#333b3c;
                border:1px solid #e8e6e0; border-radius:6px;
                selection-background-color:#e1e4e0; selection-color:#333b3c; }
            QPlainTextEdit#formulaQuickSource:focus { border-color:#53625c; }
            QLabel#formulaQuickError { color:#654b32; background:#faf2e7;
                border-left:2px solid #bc9764; border-radius:5px; padding:4px 6px; }
        ''')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.toggle_button = QToolButton(self)
        self.toggle_button.setObjectName('formulaQuickToggle')
        self.toggle_button.setText('公式快捷编辑')
        self.toggle_button.setIcon(ribbon_icon('chevron_right'))
        self.toggle_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle_button.setCheckable(True)
        self.toggle_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.toggle_button.toggled.connect(self._set_expanded)
        layout.addWidget(self.toggle_button, 0, Qt.AlignmentFlag.AlignLeft)

        self._body = QWidget(self)
        body = QVBoxLayout(self._body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(4)
        self._body_layout = body
        self._format_label = QLabel(self._body)
        self._format_label.setObjectName('muted')
        self._format_label.hide()
        body.addWidget(self._format_label)
        self.source_edit = QPlainTextEdit(self._body)
        self.source_edit.setObjectName('formulaQuickSource')
        self.source_edit.setAccessibleName('LaTeX 公式')
        self.source_edit.setPlaceholderText('LaTeX')
        self.source_edit.setTabChangesFocus(True)
        self.source_edit.setFixedHeight(50)
        body.addWidget(self.source_edit)
        actions = QHBoxLayout()
        actions.setSpacing(6)
        self.insert_button = QPushButton('插入公式', self._body)
        self.insert_button.setObjectName('formulaQuickInsert')
        self.insert_button.clicked.connect(self._insert)
        self.edit_button = QPushButton('编辑已有', self._body)
        self.edit_button.setObjectName('formulaQuickExisting')
        self.edit_button.setToolTip('选择 PaperDesk 公式。识别 PDF 原公式请用「框选公式」。')
        self.edit_button.clicked.connect(controller.edit_quick_formula)
        self.cancel_button = QPushButton('取消', self._body)
        self.cancel_button.setObjectName('formulaQuickCancel')
        self.cancel_button.clicked.connect(self.cancel_session)
        self.cancel_button.hide()
        actions.addWidget(self.insert_button, 1)
        actions.addWidget(self.edit_button, 1)
        actions.addWidget(self.cancel_button, 1)
        body.addLayout(actions)
        self._swap_button = QPushButton('切换草稿', self._body)
        self._swap_button.clicked.connect(self._swap_drafts)
        self._swap_button.hide()
        body.addWidget(self._swap_button)
        self._status = QLabel(self._body)
        self._status.setObjectName('muted')
        self._status.setTextFormat(Qt.TextFormat.PlainText)
        self._status.setWordWrap(True)
        self._status.hide()
        body.addWidget(self._status)
        self._error = QLabel(self._body)
        self._error.setObjectName('formulaQuickError')
        self._error.setTextFormat(Qt.TextFormat.PlainText)
        self._error.setWordWrap(True)
        self._error.hide()
        body.addWidget(self._error)
        layout.addWidget(self._body)
        self._body.hide()

        self.source_edit.textChanged.connect(self._source_changed)
        controller.quickStatusChanged.connect(self._show_status)
        controller.quickSessionStarted.connect(self._start_session)
        controller.quickSessionEnded.connect(self._end_session)
        controller.quickPreviewReady.connect(self._preview_ready)
        controller.quickPreviewFailed.connect(self._preview_failed)
        for key in ('Ctrl+Return', 'Ctrl+Enter'):
            shortcut = QShortcut(QKeySequence(key), self.source_edit)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(self._insert)
        self._sync_actions()

    def _set_expanded(self, expanded):
        self.toggle_button.setIcon(ribbon_icon('expand_ribbon' if expanded else 'chevron_right'))
        self._body.setVisible(expanded)

    def draft(self):
        return {**self._source_options, 'text': self.source_edit.toPlainText()}

    def _load_draft(self, draft):
        self._loading = True
        try:
            self._source_options = {key: draft.get(key, value)
                                    for key, value in _DEFAULT_DRAFT.items() if key != 'text'}
            self.source_edit.setPlainText(draft.get('text', ''))
            format_name = _FORMATS.get(self._source_options['format'], self._source_options['format'])
            self.source_edit.setAccessibleName(f'{format_name} 公式')
            self.source_edit.setPlaceholderText(format_name)
            self._format_label.setText(format_name)
            self._format_label.setVisible(self._operation == 'edit' or format_name != 'LaTeX')
        finally:
            self._loading = False

    def _sync_actions(self):
        active = self._operation is not None
        self.insert_button.setText('应用修改' if self._operation == 'edit' else '插入公式')
        self.insert_button.setEnabled(self._result is not None if active else bool(self.draft_text()))
        self.edit_button.setVisible(not active)
        self.edit_button.setEnabled(self._alternate_draft is None)
        self.cancel_button.setVisible(active)
        self._swap_button.setVisible(not active and self._alternate_draft is not None)

    def _source_changed(self):
        if not self._loading:
            self._controller.quick_draft_changed(self.draft())
            self._schedule_preview()

    def _insert(self):
        if self.insert_button.isEnabled():
            if self._operation is None:
                self._controller.insert_quick_formula(self.draft())
            else:
                self._controller.commit_quick_formula(self._result)

    def _show_status(self, message):
        self._status.setText(message)
        self._status.setVisible(bool(message))

    def _show_error(self, message):
        self._error.setText(message)
        self._error.setVisible(bool(message))

    def _start_session(self, operation, draft):
        # Import the SVG widgets only when the formula component is actually used.
        if self._preview is None:
            from formula_editor import _FormulaPreview
            self._preview = _FormulaPreview(self._body)
            self._preview.setMinimumWidth(0)
            self._preview.setFixedHeight(60)
            self._body_layout.insertWidget(2, self._preview)
        self._initial_insert = self.draft() if operation == 'edit' else None
        self._operation = operation
        self._load_draft(draft)
        self._original = self.draft()
        self.toggle_button.setChecked(True)
        self._preview.show()
        self._schedule_preview()
        self.source_edit.setFocus(Qt.FocusReason.OtherFocusReason)

    def _schedule_preview(self):
        self._preview_timer.stop()
        self._requested_draft = None
        self._result = None
        self._show_error('')
        self._sync_actions()
        if self._operation is not None:
            self._preview.clear()
            self._show_status('')
            if self.source_edit.toPlainText().strip():
                self._preview_timer.start()

    def _request_preview(self):
        self._requested_draft = self.draft()
        self._show_status('正在生成预览…')
        self._controller.preview_quick_formula(self._requested_draft)

    def _preview_ready(self, result):
        if self._operation is None or self._requested_draft != self.draft():
            return
        try:
            expected = normalize_input(self.draft())
            source = normalize_input(result.source)
        except (AttributeError, TypeError, ValueError):
            return
        if source != expected:
            return
        if not self._preview.set_svg(result.svg_bytes):
            self._preview_failed('无法显示公式预览。')
            return
        self._result = result
        self._show_status('')
        self._show_error('')
        self._sync_actions()

    def _preview_failed(self, message):
        if self._operation is None or self._requested_draft != self.draft():
            return
        self._result = None
        self._preview.clear()
        self._show_status('')
        self._show_error(str(message))
        self._sync_actions()

    def _end_session(self, committed):
        operation, self._operation = self._operation, None
        if operation is None:
            return
        self._preview_timer.stop()
        self._requested_draft = None
        self._result = None
        self._preview.clear()
        self._preview.hide()
        warning = ''
        if operation == 'edit':
            edited = self.draft()
            if committed or self._cancelling or edited == self._original or not edited['text'].strip():
                self._load_draft(self._initial_insert)
            else:
                if self._initial_insert['text'].strip():
                    self._alternate_draft = self._initial_insert
                warning = '公式位置已失效，修改已保留为草稿。'
                self._load_draft(edited)
        elif committed:
            self._load_draft(self._alternate_draft or _DEFAULT_DRAFT)
            self._alternate_draft = None
        self._initial_insert = self._original = None
        self._show_status(warning)
        self._show_error('')
        self._sync_actions()

    def _swap_drafts(self):
        other, self._alternate_draft = self._alternate_draft, self.draft()
        if not self._alternate_draft['text'].strip():
            self._alternate_draft = None
        self._load_draft(other)
        self._show_status('')
        self._sync_actions()

    def cancel_session(self):
        if self._operation is None:
            return False
        self._cancelling = True
        try:
            self._controller.cancel_quick_formula()
        finally:
            self._cancelling = False
        return True

    def draft_text(self):
        """Text for legacy callers. Use has_draft() for unsaved-change checks."""
        return next((text for text in self.draft_state() if text and text.strip()), '')

    def draft_state(self):
        text = self.source_edit.toPlainText()
        if self._operation == 'edit':
            return (self._initial_insert['text'], text if self.draft() != self._original else None)
        return (text, self._alternate_draft['text'] if self._alternate_draft is not None else None)

    def has_draft(self):
        insert, edit = self.draft_state()
        return bool(insert.strip()) or edit is not None

    def clear_draft(self):
        self.cancel_session()
        self._alternate_draft = None
        self._load_draft(_DEFAULT_DRAFT)
        self._controller.quick_draft_changed(self.draft())
        self._show_status('')
        self._show_error('')
        self._sync_actions()
