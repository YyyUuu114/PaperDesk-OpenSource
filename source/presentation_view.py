"""Read-only, fullscreen PDF presentation using an independent raster worker."""
from PySide6.QtCore import QEvent, QRectF, QSizeF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from canvas import pixmap
from render_service import RenderService


class PresentationView(QWidget):
    closed = Signal()

    def __init__(self, parent, *, path, password, page_count, start_page, page_size):
        super().__init__(parent, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        if not 0 <= start_page < page_count:
            raise ValueError("请选择要放映的页面。")
        self.setWindowTitle("PDF 放映")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.path, self.password = path, password
        self.page_count, self.page_size, self.index = page_count, page_size, start_page
        self.renderer = RenderService(self)
        self._active = False
        self._closed = False
        self._serial = 0
        self._image = None
        self._size = QSizeF()
        self._message = ""
        self._failed = False
        self._wheel_delta = 0
        self._render_timer = QTimer(self, singleShot=True)
        self._render_timer.timeout.connect(self._render)
        self._loading_timer = QTimer(self, singleShot=True, interval=400)
        self._loading_timer.timeout.connect(self._show_loading)
        self._hide_timer = QTimer(self, singleShot=True, interval=2400)
        self._hide_timer.timeout.connect(self._hide_controls)

        self.controls = QFrame(self)
        self.controls.setStyleSheet(
            "QFrame { background: #202124; color: white; border: 0; }"
            "QPushButton { background: transparent; color: white; border: 0; border-radius: 0; padding: 5px 10px; }"
            "QPushButton:disabled { color: #939598; } QPushButton:hover { background: #484a4d; }"
            "QPushButton:pressed { background: #5a5d61; }")
        layout = QHBoxLayout(self.controls)
        layout.setContentsMargins(6, 4, 6, 4)
        self.previous = QPushButton("‹", self.controls)
        self.previous.setAccessibleName("上一页")
        self.next = QPushButton("›", self.controls)
        self.next.setAccessibleName("下一页")
        self.counter = QLabel(self.controls)
        leave = QPushButton("退出", self.controls)
        self.previous.clicked.connect(lambda: self.go(self.index - 1))
        self.next.clicked.connect(lambda: self.go(self.index + 1))
        leave.clicked.connect(self.close)
        for widget in (self.previous, self.counter, self.next, leave):
            widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            layout.addWidget(widget)
        self._update_controls()

    @property
    def page_index(self):
        return self.index

    def start(self):
        if self._active or self._closed:
            return
        self._active = True
        if self.parentWidget() is not None:
            self.setScreen(self.parentWidget().screen())
        self.showFullScreen()
        self.setFocus()
        self._show_controls()
        self._open_source()

    def _open_source(self):
        # Opening again resets RenderService's terminal document error and
        # launches a fresh worker when the previous worker could not open it.
        self._schedule_render()
        try:
            self.renderer.set_document(self.path, self.password)
        except (OSError, RuntimeError, ValueError):
            self._render_timer.stop()
            self._receive(self._serial, {"error": True})

    def _update_controls(self):
        self.previous.setEnabled(self.index > 0)
        self.next.setEnabled(self.index < self.page_count - 1)
        self.counter.setText(f"{self.index + 1} / {self.page_count}")
        self.controls.adjustSize()
        self.controls.move(max(0, self.width() - self.controls.width() - 12),
                           max(0, self.height() - self.controls.height() - 12))

    def _show_controls(self):
        self.controls.show()
        self._hide_timer.start()

    def _hide_controls(self):
        if self.controls.underMouse():
            self._hide_timer.start()
        else:
            self.controls.hide()

    def go(self, index):
        if self._active and 0 <= index < self.page_count and index != self.index:
            self.index = index
            self._image = None
            self._message = ""
            self._update_controls()
            self._schedule_render()
            self.update()

    def _schedule_render(self):
        if self._active:
            self._serial += 1
            self._failed = False
            self._message = ""
            if self._image is None:
                self._loading_timer.start()
            self.update()
            self._render_timer.start(0)

    def _show_loading(self):
        self._message = "正在显示…"
        self.update()

    def _render(self):
        serial = self._serial
        try:
            self._size = QSizeF(*self.page_size(self.index))
            if self._size.isEmpty():
                raise ValueError("页面尺寸无效。")
            ratio = self.devicePixelRatioF()
            # Stay below the worker's pixel budget on unusually large displays.
            scale = min(self.width() * ratio / self._size.width(),
                        self.height() * ratio / self._size.height(),
                        5400 / max(self._size.width(), self._size.height()), 64)
            self.renderer.request_render(self.index, scale, None,
                                        lambda result: self._receive(serial, result))
        except Exception:
            self._receive(serial, {"error": True})

    def _receive(self, serial, result):
        if not self._active or serial != self._serial:
            return
        self._loading_timer.stop()
        try:
            self._image = None if result.get("error") else pixmap(result)
        except (KeyError, TypeError, ValueError, MemoryError):
            self._image = None
        self._failed = self._image is None
        self._message = "此页未能显示。按 R 重试，或按 Esc 退出。" if self._failed else ""
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.black)
        if self._image is not None:
            size = self._size.scaled(QSizeF(self.size()), Qt.AspectRatioMode.KeepAspectRatio)
            target = QRectF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2,
                            size.width(), size.height())
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(target, self._image, QRectF(self._image.rect()))
        elif self._message:
            painter.setPen(QColor("white"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._message)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_controls()
        self._schedule_render()

    def event(self, event):
        if event.type() == QEvent.Type.ShortcutOverride:
            event.accept()
            return True
        if event.type() == QEvent.Type.DevicePixelRatioChange and getattr(self, "_active", False):
            self._schedule_render()
        return super().event(event)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.close()
        elif key == Qt.Key.Key_Home:
            self.go(0)
        elif key == Qt.Key.Key_End:
            self.go(self.page_count - 1)
        elif key in (Qt.Key.Key_Right, Qt.Key.Key_Down, Qt.Key.Key_PageDown, Qt.Key.Key_Space):
            self.go(self.index + 1)
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Up, Qt.Key.Key_PageUp, Qt.Key.Key_Backspace):
            self.go(self.index - 1)
        elif key == Qt.Key.Key_R and self._failed:
            self._open_source()
        else:
            return super().keyPressEvent(event)
        event.accept()

    def mouseMoveEvent(self, event):
        self._show_controls()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.go(self.index + 1)
        elif event.button() == Qt.MouseButton.RightButton:
            self.go(self.index - 1)
        else:
            return super().mousePressEvent(event)
        event.accept()

    def wheelEvent(self, event):
        pixel = event.pixelDelta()
        delta = pixel.y() if not pixel.isNull() else event.angleDelta().y()
        if event.phase() == Qt.ScrollPhase.ScrollBegin or delta * self._wheel_delta < 0:
            self._wheel_delta = 0
        self._wheel_delta += delta
        threshold = 60 if not pixel.isNull() else 120
        if abs(self._wheel_delta) >= threshold:
            self.go(self.index - (1 if self._wheel_delta > 0 else -1))
            self._wheel_delta = 0
        event.accept()

    def closeEvent(self, event):
        if self._closed:
            return super().closeEvent(event)
        self._active = False
        self._render_timer.stop()
        self._loading_timer.stop()
        self._hide_timer.stop()
        try:
            self.renderer.shutdown()
        except (OSError, RuntimeError):
            self._message = "放映进程尚未关闭。请再次按 Esc 退出。"
            self._image = None
            self.update()
            event.ignore()
            return
        self._closed = True
        self._image = None
        self.closed.emit()
        super().closeEvent(event)
