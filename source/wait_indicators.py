"""Small GUI-only activity indicators; no guessed progress or job ownership."""
from time import monotonic
from PySide6.QtCore import QEvent, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QLabel, QProgressDialog, QPushButton, QSizePolicy


class WaitIndicator(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.started = None
        self.running = False
        self.stage = ''
        self.angle = 0
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setContentsMargins(24, 0, 0, 0)
        self.setMinimumHeight(20)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setStyleSheet('color:#45524d; background:transparent; border:0;')
        self.timer = QTimer(self)
        self.timer.setInterval(80)
        self.timer.timeout.connect(self._tick)
        self.hide()

    @property
    def elapsed_seconds(self):
        return max(0, int(monotonic() - self.started)) if self.started is not None else 0

    def start(self, stage, *, started=None, restart=False):
        if started is not None:
            self.started = started
        elif restart or not self.running:
            self.started = monotonic()
        self.stage = stage
        self.running = True
        self._refresh_text()
        self.show()
        if self.isVisible() and not self.timer.isActive():
            self.timer.start()

    def stop(self, *, hide=True):
        self.running = False
        self.timer.stop()
        if hide:
            self.hide()
        self.update()

    def _refresh_text(self):
        text = f'{self.stage} · {self.elapsed_seconds} 秒'
        if self.text() != text:
            self.setText(text)
            self.setAccessibleName(text)

    def _tick(self):
        self.angle = (self.angle + 24) % 360
        self._refresh_text()
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.running:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(3, (self.height() - 14) / 2, 14, 14)
        painter.setPen(QPen(QColor('#dcdfd9'), 2))
        painter.drawEllipse(rect)
        painter.setPen(QPen(QColor('#55635c'), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(rect, -self.angle * 16, 260 * 16)

    def showEvent(self, event):
        super().showEvent(event)
        if self.running:
            self._refresh_text()
            self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)


class WaitingProgressDialog(QProgressDialog):
    """Real page-count progress whose cancellation stays visible until settled."""
    cancelRequested = Signal()

    def __init__(self, title, count, parent=None):
        super().__init__('', '取消', 0, count, parent)
        self.setWindowTitle(title)
        self.setWindowModality(Qt.WindowModality.NonModal)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAutoClose(False)
        self.setAutoReset(False)
        self.setMinimumDuration(0)
        self.setMinimumWidth(340)
        self.cancel_requested = False
        self.indicator = WaitIndicator(self)
        self.setLabel(self.indicator)
        # Keep the native layout, but don't let Qt hide/reset progress on cancel.
        self.cancel_button = self.findChild(QPushButton)
        self.cancel_button.clicked.disconnect()
        self.cancel_button.clicked.connect(self.request_cancel)
        self.setValue(0)
        self.indicator.start('正在识别')

    def update_stage(self, value, stage):
        if not self.cancel_requested:
            self.setValue(value)
            self.indicator.start(stage)

    def request_cancel(self):
        if self.cancel_requested:
            return
        self.cancel_requested = True
        self.cancel_button.setEnabled(False)
        self.indicator.start('正在取消识别')
        self.cancelRequested.emit()

    def cancel(self):
        self.request_cancel()

    def closeEvent(self, event):
        self.request_cancel()
        event.ignore()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.request_cancel()
            event.accept()
            return
        super().keyPressEvent(event)

    def event(self, event):
        if event.type() == QEvent.Type.ShortcutOverride and event.key() == Qt.Key.Key_Escape:
            # QProgressDialog installs its own Escape shortcut that otherwise
            # bypasses keyPressEvent and hides/reset the dialog immediately.
            event.accept()
            return True
        return super().event(event)

    def finish_wait(self):
        self.indicator.stop()
        self.hide()
