"""Locate a visible undo/redo change using the two already rendered page tiles."""
import re

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QFrame

from ribbon_controls import motion_enabled


def _change_bounds(before, after):
    # Downsample in Qt. Ignore near-identical ink from raster rounding.
    size = after.size().boundedTo(before.size())
    if max(size.width(), size.height()) > 512:
        size.scale(512, 512, Qt.AspectRatioMode.KeepAspectRatio)
    if size.isEmpty():
        return None
    diff = QImage(size, QImage.Format.Format_RGB32)
    with QPainter(diff) as painter:
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(diff.rect(), before)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Difference)
        painter.drawPixmap(diff.rect(), after)
    gray = diff.convertToFormat(QImage.Format.Format_Grayscale8)
    data = bytes(gray.constBits())
    width, height, stride = gray.width(), gray.height(), gray.bytesPerLine()
    left, top, right, bottom = width, height, -1, -1
    for y in range(height):
        row = data[y * stride:y * stride + width]
        first = re.search(rb'[\x0c-\xff]', row)
        if first:
            left = min(left, first.start())
            right = max(right, width - re.search(rb'[\x0c-\xff]', row[::-1]).start())
            top, bottom = min(top, y), y + 1
    if right <= left or (right - left) * (bottom - top) > width * height * .65:
        return None
    return QRectF(left / width, top / height, (right - left) / width, (bottom - top) / height)


class HistoryFeedback(QFrame):
    def __init__(self, view):
        super().__init__(view.viewport())
        self.view = view
        self.pending = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setStyleSheet('QFrame { border:2px solid rgba(65,105,88,195);'
                           ' border-radius:5px; background:rgba(119,155,131,22); }')
        self.hide()
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self.clear)
        view.renderFinished.connect(self._rendered)
        view.renderFailed.connect(self.clear)
        view.viewport().installEventFilter(self)
        view.verticalScrollBar().valueChanged.connect(self.hide)
        view.horizontalScrollBar().valueChanged.connect(self.hide)

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.Resize, QEvent.Type.MouseButtonPress, QEvent.Type.Wheel,
                            QEvent.Type.Hide):
            self.clear()
        return False

    def clear(self):
        self.pending = None
        self.timer.stop()
        self.hide()

    def capture(self):
        self.clear()
        if self.view.isVisible() and motion_enabled(self.view):
            return self.view.visible_page_raster()

    def expect(self, previous):
        if previous:
            self.pending = previous
            self.timer.start(2000)

    def _rendered(self):
        previous = self.pending
        self.clear()
        if not previous or not motion_enabled(self.view):
            return
        current = self.view.visible_page_raster()
        if not current or current[1] != previous[1]:
            return
        bounds = _change_bounds(previous[0], current[0])
        if not bounds:
            return
        tile = self.view.viewportTransform().mapRect(current[1])
        rect = QRectF(tile.x() + tile.width() * bounds.x(), tile.y() + tile.height() * bounds.y(),
                      tile.width() * bounds.width(), tile.height() * bounds.height())
        if rect.intersects(QRectF(self.parentWidget().rect())):
            self.setGeometry(rect.adjusted(-5, -5, 5, 5).toAlignedRect())
            self.show()
            self.timer.start(600)
