"""Move one AI output browser between the sidebar and a modeless tool window."""
from PySide6.QtCore import QEvent, QPoint, Qt, Signal
from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout, QWidget

from ai_action_buttons import action_button, set_action_label


class _OutputWindow(QDialog):
    returnRequested = Signal()

    def eventFilter(self, watched, event):
        if (event.type() == QEvent.Type.ShortcutOverride
                and event.key() == Qt.Key.Key_Escape and not event.modifiers()):
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def done(self, result):
        # Capture the browser before the native window hides and loses focus.
        self.returnRequested.emit()
        super().done(result)


class AiOutputPanel(QWidget):
    def __init__(self, browser, parent=None):
        super().__init__(parent)
        self.setObjectName('agentOutputPanel')
        self.setStyleSheet('QWidget#agentOutputPanel { background:#faf9f6; }')
        self.browser = browser
        browser.setObjectName('agentChatHistory')
        browser.setStyleSheet(browser.styleSheet() + '\nQTextBrowser#agentChatHistory { border-radius: 12px; }')
        self._dialog = None
        self._detached = False
        self._closed = False
        self._browser_margins = browser.viewportMargins()

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self.expand_button = action_button('展开输出', 'expand_output', icon_only=True, parent=self)
        self.expand_button.setFixedSize(24, 24)
        self.expand_button.clicked.connect(self.detach)
        self._layout.addWidget(browser, 1)
        # Reserve a footer inside the browser frame, outside the text viewport.
        self._reserve_footer(True)
        browser.installEventFilter(self)
        browser.viewport().installEventFilter(self)

        self._placeholder = QLabel('输出已展开', self)
        self._placeholder.setObjectName('muted')
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setMinimumHeight(browser.minimumHeight())
        self._layout.addWidget(self._placeholder, 1)
        self._placeholder.hide()

    def _reserve_footer(self, enabled):
        margins = self._browser_margins
        self.browser.setViewportMargins(margins.left(), margins.top(), margins.right(),
                                        margins.bottom() + (30 if enabled else 0))

    def _position_button(self):
        if self._detached:
            area = self._placeholder.geometry().adjusted(4, 4, -4, -4)
            self.expand_button.move(area.right() - 23, area.bottom() - 23)
        else:
            viewport = self.browser.viewport()
            origin = viewport.mapTo(self, QPoint())
            self.expand_button.move(origin.x() + viewport.width() - 24,
                                    origin.y() + viewport.height() + 3)
        self.expand_button.raise_()

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.Show):
            self._position_button()
        return super().eventFilter(watched, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position_button()

    def _set_button_label(self, text):
        set_action_label(self.expand_button, text, 'expand_output')

    def _create_dialog(self):
        flags = (Qt.WindowType.Tool | Qt.WindowType.WindowTitleHint |
                 Qt.WindowType.WindowSystemMenuHint | Qt.WindowType.WindowCloseButtonHint)
        dialog = _OutputWindow(self, flags)
        dialog.setObjectName('agentFloatingOutput')
        dialog.setStyleSheet('QDialog#agentFloatingOutput { background:#faf9f6; color:#333b3c; }')
        dialog.setWindowTitle('AI 对话')
        dialog.setWindowModality(Qt.WindowModality.NonModal)
        dialog.setMinimumSize(380, 260)
        dialog.setSizeGripEnabled(True)
        dialog.installEventFilter(dialog)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(10, 10, 10, 10)
        available = self.screen().availableGeometry()
        dialog.resize(min(680, available.width() - 48), min(520, available.height() - 64))
        dialog.move(available.center() - QPoint(dialog.width() // 2, dialog.height() // 2))
        dialog.returnRequested.connect(self.attach)
        return dialog

    def _capture_view(self):
        selection = self.browser.textCursor()
        bar = self.browser.verticalScrollBar()
        if bar.maximum() > bar.minimum() and bar.value() == bar.maximum():
            return selection, None, 0
        # Keep the same text in view when the output wraps at a new width.
        anchor = self.browser.cursorForPosition(QPoint(0, 0))
        return selection, anchor, self.browser.cursorRect(anchor).top()

    def _restore_view(self, state):
        selection, anchor, offset = state
        # Reparenting a focused QTextBrowser can collapse its selection.
        current = self.browser.textCursor()
        if (current.position(), current.anchor()) != (selection.position(), selection.anchor()):
            self.browser.setTextCursor(selection)
        bar = self.browser.verticalScrollBar()
        if anchor is None:
            bar.setValue(bar.maximum())
        else:
            bar.setValue(bar.value() + self.browser.cursorRect(anchor).top() - offset)

    def detach(self):
        """Show the shared browser in a resizable, nonmodal tool window."""
        if self._closed:
            return
        if self._dialog is None:
            self._dialog = self._create_dialog()
        state = None
        if not self._detached:
            state = self._capture_view()
            self._detached = True
            self._reserve_footer(False)
            self._layout.removeWidget(self.browser)
            self._placeholder.show()
            self._set_button_label('查看悬浮窗')
            self._dialog.layout().addWidget(self.browser)
            self.browser.installEventFilter(self._dialog)
            self._dialog.show()
            self.browser.show()
            self._dialog.layout().activate()
            self._position_button()
        self._dialog.raise_()
        self._dialog.activateWindow()
        self.browser.setFocus(Qt.FocusReason.OtherFocusReason)
        if state is not None:
            self._restore_view(state)

    def attach(self):
        """Return the browser to its original sidebar without closing it."""
        if not self._detached:
            return
        state = self._capture_view()
        self._detached = False
        self._reserve_footer(True)
        self.browser.removeEventFilter(self._dialog)
        self._dialog.layout().removeWidget(self.browser)
        self._placeholder.hide()
        self._set_button_label('展开输出')
        self._layout.insertWidget(0, self.browser, 1)
        self._dialog.hide()
        self.browser.show()
        self._layout.activate()
        self._position_button()
        if not self._closed:
            if self.isVisible():
                self.browser.setFocus(Qt.FocusReason.OtherFocusReason)
            self._restore_view(state)

    def shutdown(self):
        """Release the floating window. The host still owns browser shutdown."""
        if self._closed:
            return
        self._closed = True
        self.attach()
        self.expand_button.setEnabled(False)
        if self._dialog is not None:
            self._dialog.deleteLater()
            self._dialog = None
