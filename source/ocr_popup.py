"""Non-modal, plain-text OCR results anchored to displayed PDF coordinates.

This widget never starts OCR or modifies a document. The application owns job
identity/cancellation and calls set_state only for the current selection.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout,
                             QLabel, QPlainTextEdit, QScrollArea,
                             QSizePolicy, QVBoxLayout, QWidget)
from ai_action_buttons import action_button, set_action_emphasis
from wait_indicators import WaitIndicator


_MESSAGE_ALERT = ('background:#fffcf5; color:#333b3c; font-weight:500; '
                  'border-left:3px solid #d6b981; border-radius:8px; padding:5px 7px;')


class OCRPopup(QFrame):
    retryRequested = Signal()
    settingsRequested = Signal()
    cancelRequested = Signal()
    closeRequested = Signal()
    copyRequested = Signal(str)
    exportRequested = Signal(str)

    def __init__(self, view):
        super().__init__(view.viewport())
        self.view = view
        self._region = None
        self._active = False
        self._state = 'warming'
        self._last_signature = None
        self.setObjectName('ocrPopup')
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setStyleSheet('''
            QFrame#ocrPopup { background:#faf9f6; border:1px solid #b0b8b1; border-radius:7px; }
            QFrame#ocrPopup QWidget { color:#333b3c; font-size:12px; }
            QFrame#ocrPopup QLabel { background:transparent; border:0; }
            QFrame#ocrPopup QPlainTextEdit { background:#ffffff; border:1px solid #e1e4e0;
                border-radius:4px; padding:5px; selection-background-color:#cbdcff; }
            QFrame#ocrPopup QScrollArea { background:#ffffff; border:0; }
        ''')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 10)
        layout.setSpacing(7)
        header = QHBoxLayout()
        self.status_label = QLabel()
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        self.status_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.status_label.setStyleSheet('font-weight:500; color:#333b3c;')
        header.addWidget(self.status_label, 1)
        self.wait_indicator = WaitIndicator(self)
        header.addWidget(self.wait_indicator, 1)
        self.close_button = action_button('关闭', 'close', icon_only=True)
        self.close_button.clicked.connect(self._close_requested)
        header.addWidget(self.close_button)
        layout.addLayout(header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setMinimumSize(0, 0)
        self.body = QWidget()
        body_layout = QVBoxLayout(self.body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(7)
        self.message_label = QLabel()
        self.message_label.setTextFormat(Qt.TextFormat.PlainText)
        self.message_label.setWordWrap(True)
        self.message_label.setMinimumWidth(0)
        self.message_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        body_layout.addWidget(self.message_label)
        self.text_edit = QPlainTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.text_edit.setMinimumSize(0, 112)
        self.text_edit.setMaximumHeight(190)
        self.text_edit.setPlaceholderText('未识别到文字')
        body_layout.addWidget(self.text_edit, 1)
        actions = QHBoxLayout()
        actions.setSpacing(4)
        self.copy_button = action_button('复制', 'copy', primary=True)
        self.export_button = action_button('导出', 'export')
        self.retry_button = action_button('重新识别', 'rotate')
        self.settings_button = action_button('AI OCR 配置', 'settings', primary=True)
        self.cancel_button = action_button('取消', 'stop')
        actions.addWidget(self.copy_button)
        actions.addWidget(self.export_button)
        actions.addStretch()
        for button in (self.settings_button, self.retry_button, self.cancel_button):
            actions.addWidget(button)
        body_layout.addLayout(actions)
        self.copy_button.clicked.connect(self._copy)
        self.export_button.clicked.connect(lambda: self.exportRequested.emit(self.result_text))
        self.retry_button.clicked.connect(self.retryRequested)
        self.settings_button.clicked.connect(self.settingsRequested)
        self.cancel_button.clicked.connect(self.cancelRequested)
        self.scroll.setWidget(self.body)
        layout.addWidget(self.scroll, 1)
        self._position_timer = QTimer(self)
        self._position_timer.setSingleShot(True)
        self._position_timer.timeout.connect(self.reposition)
        view.viewport().installEventFilter(self)
        view.installEventFilter(self)
        view.horizontalScrollBar().valueChanged.connect(self._queue_position)
        view.verticalScrollBar().valueChanged.connect(self._queue_position)
        self.set_state('warming')
        self.hide()

    @property
    def result_text(self):
        return self.text_edit.toPlainText()

    def set_region(self, bounds):
        """Anchor to (x0,y0,x1,y1) in the view's displayed page coordinates."""
        if bounds is None:
            self.hide_popup()
            self._region = None
            return
        if isinstance(bounds, QRectF):
            rect = QRectF(bounds)
        else:
            x0, y0, x1, y1 = map(float, bounds)
            rect = QRectF(x0, y0, x1-x0, y1-y0)
        if not rect.isValid():
            self.hide_popup()
            self._region = None
            return
        self._region = rect
        self._active = True
        self.reposition()

    def set_state(self, state, text='', message='', *, started=None, restart=False, offer_settings=False):
        labels = {'warming':'正在启动服务', 'preparing':'正在准备图片', 'recognizing':'正在识别', 'cancelling':'正在取消',
                  'done':'识别完成', 'error':'识别失败', 'cancelled':'已取消'}
        if state not in labels:
            raise ValueError(f'Unknown OCR popup state: {state}')
        self._state = state
        self.status_label.setText(labels[state])
        self.message_label.setText(message)
        self.message_label.setVisible(bool(message))
        alert = _MESSAGE_ALERT if state == 'error' else ''
        if self.message_label.styleSheet() != alert:
            self.message_label.setStyleSheet(alert)
        complete = state == 'done'
        busy = state in ('warming', 'preparing', 'recognizing', 'cancelling')
        if busy:
            self.wait_indicator.start(labels[state], started=started, restart=restart)
        else:
            self.wait_indicator.stop()
        self.status_label.setVisible(not busy)
        self.text_edit.setPlainText(text if complete else '')
        self.text_edit.setVisible(complete)
        self._has_result = complete and bool(text)
        self.copy_button.setEnabled(self._has_result)
        self.export_button.setEnabled(self._has_result)
        self.copy_button.setVisible(self._has_result)
        self.export_button.setVisible(self._has_result)
        self.retry_button.setVisible(not busy)
        self.settings_button.setVisible(state == 'error' and offer_settings)
        set_action_emphasis(self.retry_button, not (busy or self._has_result or (state == 'error' and offer_settings)))
        self.cancel_button.setVisible(busy)
        self.cancel_button.setEnabled(state != 'cancelling')
        self.scroll.verticalScrollBar().setValue(0)
        if self._active:
            self.reposition()

    def hide_popup(self):
        self._active = False
        self.wait_indicator.stop()
        self._position_timer.stop()
        self.hide()

    def _copy(self):
        text = self.result_text
        QApplication.clipboard().setText(text)
        self.copyRequested.emit(text)

    def _close_requested(self):
        self.hide_popup()
        self.closeRequested.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._close_requested()
            event.accept()
            return
        super().keyPressEvent(event)

    def _signature(self):
        t = self.view.viewportTransform()
        viewport = self.view.viewport()
        return (t.m11(), t.m12(), t.m21(), t.m22(), t.dx(), t.dy(),
                viewport.width(), viewport.height(), viewport.devicePixelRatioF())

    def _queue_position(self, *_):
        if self._active and not self._position_timer.isActive():
            self._position_timer.start(0)

    def eventFilter(self, watched, event):
        if self._active:
            if event.type() in (QEvent.Type.Resize, QEvent.Type.Show,
                                QEvent.Type.DevicePixelRatioChange, QEvent.Type.ScreenChangeInternal):
                self._queue_position()
            elif event.type() == QEvent.Type.Paint and watched is self.view.viewport():
                if self._signature() != self._last_signature:
                    self._queue_position()
        return False

    def reposition(self):
        if not self._active or self._region is None:
            return
        viewport = self.view.viewport()
        available = viewport.rect().adjusted(7, 7, -7, -7)
        anchor = self.view.mapFromScene(self._region).boundingRect()
        self._last_signature = self._signature()
        if available.width() < 80 or available.height() < 70 or not anchor.intersects(available):
            self.hide()
            return
        anchor = anchor.intersected(available)
        width = min(330, available.width())
        compact = width < 250
        icon = Qt.ToolButtonStyle.ToolButtonIconOnly
        labeled = Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        for button in (self.copy_button, self.export_button, self.settings_button, self.cancel_button):
            button.setToolButtonStyle(icon if compact else labeled)
        self.retry_button.setToolButtonStyle(icon if compact or self._has_result else labeled)
        height = min(290 if self._state == 'done' else (160 if self.message_label.text() else 112), available.height())
        gap = 9
        # Prefer side-by-side reading. If every candidate overlaps, choose the
        # least overlap after clamping, while keeping all controls scrollable.
        candidates = [(anchor.right()+gap, anchor.top()),
                      (anchor.left()-gap-width, anchor.top()),
                      (anchor.left(), anchor.bottom()+gap),
                      (anchor.left(), anchor.top()-gap-height)]
        placements = []
        for order, (x, y) in enumerate(candidates):
            x = max(available.left(), min(x, available.right()-width+1))
            y = max(available.top(), min(y, available.bottom()-height+1))
            rect = QRect(x, y, width, height)
            overlap = rect.intersected(anchor)
            placements.append((max(0, overlap.width()) * max(0, overlap.height()), order, rect))
        target = min(placements, key=lambda item: item[:2])[2]
        self.setGeometry(target)
        self.show()
        self.raise_()
