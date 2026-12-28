"""Formula draft UI. The host owns rendering, stale-job filtering and PDF writes.

All setters must run on the GUI thread. A successful commit is acknowledged by
the host calling accept(); commitRequested never closes the draft itself.
"""
from __future__ import annotations

from time import monotonic

from PySide6.QtCore import QRectF, QSignalBlocker, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QKeySequence, QPainter, QPen, QPixmap, QShortcut, QTextCursor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QGroupBox,
    QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QPushButton, QSizePolicy, QSplitter,
    QVBoxLayout, QWidget,
)

from color_picker import choose_color
from formula_image import has_office_formula
from ribbon_icons import ribbon_icon


TEMPLATES = (
    ('分式', r'\frac{', '}{b}', 'a'),
    ('上标', '{', '}^{2}', 'x'),
    ('下标', '{', '}_{i}', 'x'),
    ('根式', r'\sqrt{', '}', 'x'),
    ('积分', r'\int_{a}^{b} ', r'\,dx', 'f(x)'),
    ('求和', r'\sum_{i=1}^{n} ', '', 'a_i'),
    ('矩阵', r'\begin{pmatrix}', r' & b \\ c & d\end{pmatrix}', 'a'),
    ('分段', r'\begin{cases}', r' & x>0 \\ 0 & x\leq 0\end{cases}', 'x'),
    ('希腊字母 α', '', '', r'\alpha'),
    ('无穷 ∞', '', '', r'\infty'),
)


class _FormulaPreview(QWidget):
    """Fit vector output to logical widget coordinates; never change the draft."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.renderer = QSvgRenderer(self)
        self.image = QImage()
        self.setMinimumSize(180, 120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName('公式预览')

    def set_svg(self, data):
        self.image = QImage()
        valid = self.renderer.load(bytes(data))
        self.update()
        return valid

    def clear(self):
        self.renderer.load(b'')
        self.image = QImage()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor('white'))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(16, 16, -16, -16)
        if not self.image.isNull():
            width, height = self.image.width(), self.image.height()
        elif self.renderer.isValid():
            box = self.renderer.viewBoxF()
            width, height = box.width(), box.height()
        else:
            painter.setPen(QColor('#68736e'))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, '暂无预览')
            return
        if width <= 0 or height <= 0 or area.isEmpty():
            return
        scale = min(area.width() / width, area.height() / height)
        target = QRectF(0, 0, width * scale, height * scale)
        target.moveCenter(area.center())
        if self.image.isNull():
            self.renderer.render(painter, target)
        else:
            painter.drawImage(target, self.image)


class _FormulaSourceEdit(QPlainTextEdit):
    specialPasteRequested = Signal(object)

    def canInsertFromMimeData(self, source):
        return source is not None and (
            source.hasImage() or has_office_formula(source) or super().canInsertFromMimeData(source))

    def insertFromMimeData(self, source):
        if source is None:
            return
        if source.hasImage() or has_office_formula(source):
            self.specialPasteRequested.emit(source)
        else:
            super().insertFromMimeData(source)


class FormulaEditorDialog(QDialog):
    draftChanged = Signal(dict)
    draftEdited = Signal()
    commitRequested = Signal(object)
    appendRequested = Signal(object)
    cancelRequested = Signal()
    pasteRequested = Signal()
    sourcePasteRequested = Signal(object)
    ocrCancelRequested = Signal()

    def __init__(self, parent=None, *, draft=None, operation='insert',
                 original_image=None, description=''):
        super().__init__(parent)
        if operation not in ('insert', 'edit', 'replace', 'append'):
            raise ValueError('Unknown formula operation')
        self._conversion = operation in ('replace', 'append')
        self._replace_reason = ''
        self._pending_action = None
        self.setWindowTitle('公式编辑')
        self.setObjectName('formulaEditor')
        self.setStyleSheet("""
            QDialog#formulaEditor {background:#faf9f6;}
            QGroupBox {background:white; border:0; border-top:1px solid #e1e4e0;
                       margin-top:12px; padding:10px 4px 4px;}
            QGroupBox::title {subcontrol-origin:margin; subcontrol-position:top left;
                              padding-right:8px; color:#333b3c; font-weight:500;}
            QPushButton[formulaReplace="true"] {background:#53625c; color:white; border:1px solid #53625c;}
            QPushButton[formulaReplace="true"]:hover {background:#45534d;}
            QPushButton[formulaReplace="true"]:pressed {background:#39453f;}
            QPushButton[formulaReplace="true"]:focus {border-color:#cdd6cc;}
            QPushButton[formulaReplace="true"]:disabled {background:#e1e4e0; border-color:#e1e4e0; color:#68736e;}
            QPushButton#formulaAppend {background:white; color:#333b3c; border:1px solid #b0b8b1; border-radius:3px;}
            QPushButton#formulaAppend:hover {background:#edefeb;}
            QPushButton#formulaAppend:pressed {background:#e1e4e0;}
            QPushButton#formulaAppend:focus {border-color:#53625c;}
            QPushButton#formulaAppend:disabled {background:#edefeb; color:#8a948e; border-color:#e1e4e0;}
        """)
        self.resize(860, 580)
        self._loading = False
        self._ended = False
        self._result = None
        self._requested_draft = None
        self._color = '#000000'
        self._ocr_format_edit = None
        self._ocr_started = None
        self._ocr_caption = ''
        self._ocr_in_progress = False
        self._ocr_timer = QTimer(self)
        self._ocr_timer.setInterval(250)
        self._ocr_timer.timeout.connect(self._refresh_ocr_status)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.request_preview)

        layout = QVBoxLayout(self)
        self.description_label = QLabel(description or (
            '替换选区，或保留原文并插入新页。' if self._conversion else ''))
        self.description_label.setTextFormat(Qt.TextFormat.PlainText)
        self.description_label.setWordWrap(True)
        layout.addWidget(self.description_label)
        self.description_label.setVisible(bool(self.description_label.text()))

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(self.splitter, 1)
        source_box = QGroupBox('公式源')
        source_layout = QVBoxLayout(source_box)
        controls = QHBoxLayout()
        self.format_combo = QComboBox()
        for label, value in (('LaTeX', 'latex'), ('MathML', 'mathml'),
                             ('UnicodeMath', 'unicodemath')):
            self.format_combo.addItem(label, value)
        self.format_combo.setAccessibleName('输入格式')
        controls.addWidget(self.format_combo, 1)
        self.paste_button = QPushButton('粘贴公式或图片')
        self.paste_button.setIcon(ribbon_icon('copy'))
        self.paste_button.clicked.connect(self.pasteRequested)
        controls.addWidget(self.paste_button)
        source_layout.addLayout(controls)
        templates = QHBoxLayout()
        self.template_combo = QComboBox()
        self.template_combo.addItems([item[0] for item in TEMPLATES])
        self.template_combo.setAccessibleName('LaTeX 结构模板')
        templates.addWidget(self.template_combo, 1)
        self.template_button = QPushButton('插入模板')
        self.template_button.setIcon(ribbon_icon('formula'))
        self.template_button.clicked.connect(self.insert_template)
        templates.addWidget(self.template_button)
        source_layout.addLayout(templates)
        self.source_edit = _FormulaSourceEdit()
        self.source_edit.specialPasteRequested.connect(self.sourcePasteRequested)
        self.source_edit.setAccessibleName('公式源代码')
        self.source_edit.setPlaceholderText(r'例如：\frac{a}{b} = x^2')
        self.source_edit.setMinimumSize(200, 110)
        source_layout.addWidget(self.source_edit, 1)
        form = QFormLayout()
        self.size_spin = QDoubleSpinBox()
        self.size_spin.setRange(6, 144)
        self.size_spin.setDecimals(1)
        self.size_spin.setSuffix(' pt')
        self.size_spin.setValue(24)
        form.addRow('字号', self.size_spin)
        self.color_button = QPushButton('#000000')
        self.color_button.setIconSize(QSize(18, 18))
        self.color_button.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.color_button.setAccessibleName('公式颜色')
        self.color_button.clicked.connect(self.choose_color)
        form.addRow('颜色', self.color_button)
        source_layout.addLayout(form)
        self.splitter.addWidget(source_box)

        preview_box = QGroupBox('实时预览')
        preview_layout = QVBoxLayout(preview_box)
        self.original_preview = _FormulaPreview()
        self.original_label = QLabel('原区域（参考）')
        self.original_preview.setAccessibleName('原公式区域')
        preview_layout.addWidget(self.original_label)
        preview_layout.addWidget(self.original_preview, 1)
        self.preview = _FormulaPreview()
        preview_layout.addWidget(self.preview, 2)
        self.dimensions_label = QLabel('')
        self.dimensions_label.setWordWrap(True)
        preview_layout.addWidget(self.dimensions_label)
        self.splitter.addWidget(preview_box)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setSizes([430, 400])
        self.set_original_image(original_image)

        self.ocr_row = QWidget()
        ocr_layout = QHBoxLayout(self.ocr_row)
        ocr_layout.setContentsMargins(0, 0, 0, 0)
        self.ocr_activity = QProgressBar()
        self.ocr_activity.setRange(0, 0)
        self.ocr_activity.setTextVisible(False)
        self.ocr_activity.setFixedSize(56, 6)
        self.ocr_activity.setAccessibleName('公式识别进度')
        ocr_layout.addWidget(self.ocr_activity)
        self.ocr_status = QLabel()
        self.ocr_status.setTextFormat(Qt.TextFormat.PlainText)
        self.ocr_status.setWordWrap(True)
        self.ocr_status.setAccessibleName('公式识别状态')
        ocr_layout.addWidget(self.ocr_status, 1)
        self.ocr_cancel_button = QPushButton('取消识别')
        self.ocr_cancel_button.clicked.connect(self.ocrCancelRequested)
        ocr_layout.addWidget(self.ocr_cancel_button)
        self.ocr_row.hide()
        layout.addWidget(self.ocr_row)

        self.status_label = QLabel()
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        self.status_label.setWordWrap(True)
        self.status_label.setAccessibleName('公式状态')
        layout.addWidget(self.status_label)
        buttons = QHBoxLayout()
        self.render_button = QPushButton('更新预览')
        self.render_button.setIcon(ribbon_icon('update'))
        self.render_button.clicked.connect(self.request_preview)
        buttons.addWidget(self.render_button)
        buttons.addStretch(1)
        self.cancel_button = QPushButton('取消')
        self.cancel_button.clicked.connect(self.reject)
        buttons.addWidget(self.cancel_button)
        self.append_button = QPushButton('新建插入')
        self.append_button.setObjectName('formulaAppend')
        self.append_button.setToolTip('保留原文，将公式插入新页')
        self.append_button.setVisible(self._conversion)
        self.append_button.clicked.connect(self.request_append)
        buttons.addWidget(self.append_button)
        self.commit_button = QPushButton('原文替换' if self._conversion else
                                         {'insert':'插入公式', 'edit':'应用修改'}[operation])
        self.commit_button.setProperty('formulaReplace', self._conversion)
        self.commit_button.setObjectName('primary')
        self.commit_button.clicked.connect(self.request_commit)
        buttons.addWidget(self.commit_button)
        layout.addLayout(buttons)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
            button.setDefault(False)
        for key in ('Ctrl+Return', 'Ctrl+Enter'):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(self.request_commit)
        self.source_edit.textChanged.connect(self._source_changed)
        self.source_edit.document().undoCommandAdded.connect(self._undo_command_added)
        self.format_combo.currentIndexChanged.connect(self._format_changed)
        self.size_spin.valueChanged.connect(self._draft_changed)
        self.set_draft(draft or {'format': 'latex', 'text': '', 'size': 24, 'color': '#000000'})
        if operation == 'append':
            self.set_replace_unavailable('当前选区需要保留原文。')

    def draft(self):
        return {'format': self.format_combo.currentData(),
                'text': self.source_edit.toPlainText(),
                'size': self.size_spin.value(), 'color': self._color}

    def set_draft(self, draft):
        index = self.format_combo.findData(draft.get('format', 'latex'))
        if index < 0:
            raise ValueError('Unsupported formula input format')
        self._loading = True
        try:
            self._ocr_format_edit = None
            self.format_combo.setCurrentIndex(index)
            self.source_edit.setPlainText(draft.get('text', ''))
            self.size_spin.setValue(float(draft.get('size', 24)))
            color = QColor(draft.get('color', '#000000'))
            if not color.isValid():
                raise ValueError('Invalid formula color')
            self._set_color(color)
        finally:
            self._loading = False
        self._draft_changed()

    def apply_clipboard(self, format, text):
        value = self.draft()
        value.update(format=format, text=text)
        self.set_draft(value)
        self.source_edit.setFocus()

    def apply_recognized_latex(self, text):
        old_format = self.format_combo.currentData()
        document = self.source_edit.document()
        before = (document.availableUndoSteps(), self.source_edit.toPlainText(), old_format)
        self._loading = True
        try:
            self.format_combo.setCurrentIndex(self.format_combo.findData('latex'))
            cursor = self.source_edit.textCursor()
            cursor.beginEditBlock()
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.insertText(text)
            # Qt can merge the next keystroke with a trailing text insertion
            # even after endEditBlock(). End the OCR group with a format
            # command that reapplies the same block format.
            cursor.setBlockFormat(cursor.blockFormat())
            cursor.endEditBlock()
            self.source_edit.setTextCursor(cursor)
        finally:
            self._loading = False
        if old_format != 'latex':
            self._ocr_format_edit = (before, (document.availableUndoSteps(), text, 'latex'))
        self._draft_changed()
        self.source_edit.setFocus()

    def _source_changed(self):
        if self._ocr_format_edit is not None and not self._loading:
            before, after = self._ocr_format_edit
            document = self.source_edit.document()
            current = (document.availableUndoSteps(), self.source_edit.toPlainText())
            if current == after[:2] or (current == before[:2] and document.isRedoAvailable()):
                format = after[2] if current == after[:2] else before[2]
                with QSignalBlocker(self.format_combo):
                    self.format_combo.setCurrentIndex(self.format_combo.findData(format))
        self._draft_changed()

    def _format_changed(self, *_):
        if not self._loading:
            self._ocr_format_edit = None
        self._draft_changed()

    def _undo_command_added(self):
        # Editing after Undo replaces that redo branch with ordinary source text.
        if not self._loading and self._ocr_format_edit is not None:
            previous_format = self._ocr_format_edit[0][2]
            if self.format_combo.currentData() == previous_format:
                self._ocr_format_edit = None

    def set_original_image(self, image, *, pasted=False):
        valid = isinstance(image, QImage) and not image.isNull()
        self.original_preview.image = QImage(image) if valid else QImage()
        self.original_label.setText('剪贴板图片（参考）' if pasted else '原区域（参考）')
        self.original_preview.setVisible(valid)
        self.original_label.setVisible(valid)
        self.original_preview.update()

    def set_ocr_state(self, state, message='', *, restart=False, cancellable=True):
        if self._ended:
            return
        captions = {'queued': '等待 AI OCR', 'preparing': '正在准备图片', 'warming': '正在启动服务',
                    'recognizing': '正在识别', 'cancelling': '正在取消'}
        busy = state in captions
        self._ocr_in_progress = busy
        self._sync_actions()
        self.ocr_row.show()
        self.ocr_activity.setVisible(busy)
        self.ocr_cancel_button.setVisible(busy)
        self.ocr_cancel_button.setEnabled(cancellable)
        if busy:
            if self._ocr_started is None or restart:
                self._ocr_started = monotonic()
            self._ocr_caption = captions[state]
            self._ocr_timer.start()
            self._refresh_ocr_status()
        else:
            self._ocr_timer.stop()
            self._ocr_started = None
            self.ocr_status.setText(message)

    def _refresh_ocr_status(self):
        if self._ocr_started is not None:
            elapsed = int(monotonic() - self._ocr_started)
            self.ocr_status.setText(f'{self._ocr_caption} · {elapsed} 秒')

    def choose_color(self):
        color = choose_color(QColor(self._color), self, '公式颜色')
        if color.isValid() and color.name() != self._color:
            self._set_color(color)
            self._draft_changed()

    def _set_color(self, color):
        self._color = color.name()
        swatch = QPixmap(54, 54)
        swatch.setDevicePixelRatio(3)
        swatch.fill(Qt.GlobalColor.transparent)
        painter = QPainter(swatch)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor('#68736e'), 1))
        painter.setBrush(color)
        painter.drawEllipse(QRectF(2, 2, 14, 14))
        painter.end()
        self.color_button.setIcon(QIcon(swatch))
        self.color_button.setText(self._color.upper())
        self.color_button.setAccessibleDescription(self._color)

    def _draft_changed(self, *_):
        if self._loading or self._ended:
            return
        self.draftEdited.emit()
        self._result = None
        self._requested_draft = None
        self._sync_actions()
        self.preview.clear()
        self.dimensions_label.clear()
        latex = self.format_combo.currentData() == 'latex'
        self.template_button.setEnabled(latex)
        self.template_combo.setEnabled(latex)
        nonempty = bool(self.source_edit.toPlainText().strip())
        self.render_button.setEnabled(nonempty)
        self._set_preview_status('待更新预览…' if nonempty else '')
        self._timer.stop()
        if nonempty:
            self._timer.start()

    def insert_template(self):
        if self.format_combo.currentData() != 'latex':
            return
        _, prefix, suffix, fallback = TEMPLATES[self.template_combo.currentIndex()]
        cursor = self.source_edit.textCursor()
        start = cursor.selectionStart()
        text = cursor.selectedText().replace('\u2029', '\n') or fallback
        cursor.beginEditBlock()
        cursor.insertText(prefix + text + suffix)
        cursor.endEditBlock()
        # QTextCursor uses UTF-16 offsets, including mathematical letters beyond
        # the BMP (e.g. 𝑎). Python len() would split those characters.
        prefix_units = len(prefix.encode('utf-16-le')) // 2
        text_units = len(text.encode('utf-16-le')) // 2
        cursor.setPosition(start + prefix_units)
        cursor.setPosition(start + prefix_units + text_units, cursor.MoveMode.KeepAnchor)
        self.source_edit.setTextCursor(cursor)
        self.source_edit.setFocus()

    def request_preview(self):
        self._timer.stop()
        if self._ended or self._pending_action or not self.source_edit.toPlainText().strip():
            return
        self._result = None
        self._sync_actions()
        self._requested_draft = self.draft()
        self._set_preview_status('正在生成预览…')
        self.draftChanged.emit(dict(self._requested_draft))

    def set_render_result(self, result):
        if self._ended or self._pending_action or self._requested_draft != self.draft():
            return False
        # Controller MUST filter session/sequence. Source comparison additionally
        # prevents a late result for a different draft becoming committable.
        source = getattr(result, 'source', {})
        expected = self.draft()
        # The render boundary trims only outer whitespace. Keep the editor's
        # original source intact while accepting that equivalent render result.
        expected['text'] = expected['text'].strip()
        if not isinstance(source, dict) or any(
                (source.get(key, '').strip() if key == 'text' else source.get(key)) != value
                for key, value in expected.items()):
            return False
        if not self.preview.set_svg(result.svg_bytes):
            self.set_render_error('无法显示预览，请检查公式后重试。')
            return False
        self._result = result
        self._sync_actions()
        self.dimensions_label.setText(f'{result.width:.1f} × {result.height:.1f} pt')
        self._set_preview_status('预览已更新。')
        return True

    def set_render_error(self, message):
        if self._ended:
            return
        self._result = None
        self._pending_action = None
        self._sync_actions()
        self.preview.clear()
        self.dimensions_label.clear()
        self._set_preview_status(str(message), alert=True)

    def _set_preview_status(self, text, *, alert=False):
        style = ('background:#fffcf5; color:#333b3c; font-weight:500; '
                 'border-left:3px solid #d6b981; border-radius:8px; padding:5px 7px;') if alert else ''
        if self.status_label.styleSheet() != style:
            self.status_label.setStyleSheet(style)
        self.status_label.setText(text)

    def _sync_actions(self):
        ready = self._result is not None and not (self._ended or self._ocr_in_progress or self._pending_action)
        self.commit_button.setEnabled(ready and not self._replace_reason)
        self.append_button.setEnabled(ready and self._conversion)

    def set_replace_unavailable(self, reason):
        if not self._conversion or self._ended:
            return
        self._replace_reason = reason or '当前选区需要保留原文。'
        self.description_label.setText(self._replace_reason + ' 可选择「新建插入」将公式插入新页。')
        self.commit_button.setToolTip(self._replace_reason)
        if self._pending_action == 'commit':
            self._pending_action = None
            self._set_preview_status('原文已保留。')
        self._sync_actions()

    def request_commit(self):
        if self.commit_button.isEnabled():
            self._submit('commit', self.commitRequested)

    def request_append(self):
        if self.append_button.isEnabled():
            self._submit('append', self.appendRequested)

    def _submit(self, action, signal):
        self._pending_action = action
        self._sync_actions()
        self._timer.stop()
        self._set_preview_status('正在应用公式…')
        signal.emit(self._result)

    def done(self, result):
        if not self._ended:
            self._ended = True
            self._timer.stop()
            self._ocr_timer.stop()
            self._result = None
            self._sync_actions()
            if result != QDialog.DialogCode.Accepted:
                self.cancelRequested.emit()
        super().done(result)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'splitter'):
            self.splitter.setOrientation(Qt.Orientation.Vertical if self.width() < 700
                                         else Qt.Orientation.Horizontal)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.request_commit()
            event.accept()  # Plain Enter on other controls must not accept QDialog.
            return
        super().keyPressEvent(event)
