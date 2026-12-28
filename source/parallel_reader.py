"""Read the original PDF beside a translated rendering of the same page."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QPointF, QRectF, QSize, QSizeF, Qt, QSignalBlocker, QTimer, Signal, QVariantAnimation
from PySide6.QtGui import QBrush, QColor, QIcon, QImage, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import (
    QApplication, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
    QSplitter, QStyle, QStyleOptionToolButton, QStylePainter, QToolButton, QVBoxLayout, QWidget,
)
from shiboken6 import isValid

from ai_action_buttons import action_button
from canvas import PAPER_DESK_COLOR, paint_paper_edges
from ribbon_controls import motion_enabled
from ribbon_icons import RibbonIconEngine


def _rect(values):
    if isinstance(values, QRectF):
        return QRectF(values)
    x0, y0, x1, y1 = values
    return QRectF(x0, y0, x1 - x0, y1 - y0)


def _button(text, *, checkable=False, parent=None):
    button = QPushButton(text, parent)
    button.setCheckable(checkable)
    button.setProperty('flatCommand', True)
    return button


class _SyncLockIcon(RibbonIconEngine):
    def __init__(self):
        super().__init__('parallel_sync')

    def clone(self):
        return _SyncLockIcon()

    def paint(self, painter, rect, mode, state):
        _paint_sync_lock(painter, rect, float(state == QIcon.State.On), mode == QIcon.Mode.Disabled)


def _paint_sync_lock(painter, rect, closed, disabled):
    opened_color = QColor('#53625c')
    closed_color = QColor('#333b3c')
    color = QColor('#8a948e') if disabled else QColor(*(
        round(start + (end - start) * closed)
        for start, end in zip(opened_color.getRgb()[:3], closed_color.getRgb()[:3])))
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    scale = min(rect.width(), rect.height()) / 24
    painter.translate(rect.x() + (rect.width() - 24 * scale) / 2,
                      rect.y() + (rect.height() - 24 * scale) / 2)
    painter.scale(scale, scale)
    painter.setPen(QPen(color, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    shackle = QPainterPath(QPointF(7, 6.5 + 4.5 * closed))
    shackle.lineTo(7, 6.5)
    shackle.cubicTo(7, 1.5, 17, 1.5, 17, 6.5)
    shackle.lineTo(17, 11)
    painter.drawPath(shackle)
    fill = QColor(color)
    fill.setAlphaF(closed)
    painter.setBrush(fill)
    painter.drawRoundedRect(QRectF(5, 11, 14, 10), 1.8, 1.8)
    if closed > 0:
        keyhole = QColor('#edefeb')
        keyhole.setAlphaF(closed)
        painter.setPen(QPen(keyhole, 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(12, 15), QPointF(12, 17))
    painter.restore()


class _SyncLockButton(QToolButton):
    def __init__(self, parent):
        super().__init__(parent)
        self._closed_fraction = 0.0
        self.transition = QVariantAnimation(self, duration=120)
        self.transition.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.transition.valueChanged.connect(self._set_fraction)
        self.toggled.connect(self._animate)

    def _set_fraction(self, value):
        self._closed_fraction = value
        self.update()

    def _animate(self, checked):
        start, end = self._closed_fraction, float(checked)
        self.transition.stop()
        if start == end or not self.isVisible() or not motion_enabled(self):
            self._set_fraction(end)
            return
        self.transition.setStartValue(start)
        self.transition.setEndValue(end)
        self.transition.start()

    def paintEvent(self, event):
        option = QStyleOptionToolButton()
        self.initStyleOption(option)
        option.icon = QIcon()
        painter = QStylePainter(self)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ToolButton, option)
        size = self.iconSize()
        rect = QRectF(0, 0, size.width(), size.height())
        rect.moveCenter(QRectF(self.rect()).center())
        _paint_sync_lock(painter, rect, self._closed_fraction, not self.isEnabled())

    def hideEvent(self, event):
        self.transition.stop()
        self._set_fraction(float(self.isChecked()))
        super().hideEvent(event)


def _overlay(scene, *, ink=False):
    pen = QPen(QColor('#f1c13c'), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    item = scene.addPath(QPainterPath(), pen if ink else QPen(Qt.PenStyle.NoPen),
                         QBrush(Qt.BrushStyle.NoBrush) if ink else QBrush(QColor(58, 131, 216, 75)))
    if ink:
        item.setOpacity(.45)
    item.setZValue(4)
    item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
    return item


class _TranslatedView(QGraphicsView):
    selectionRequested = Signal(object, object)
    strokeFinished = Signal(object)
    pageStepRequested = Signal(int)
    copyRequested = Signal()
    escapeRequested = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setBackgroundBrush(QColor(PAPER_DESK_COLOR))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setAccessibleName('译文页面')
        self.page_rect = QRectF()
        self.page_index = None
        self.displayed_page = None
        self.continuous = False
        self.previews = {}
        self.neighbor_rects = {}
        self.neighbor_items = []
        self.pending_anchor = None
        self.paper = self.scene().addRect(QRectF(), QPen(Qt.PenStyle.NoPen), QBrush(Qt.GlobalColor.white))
        self.paper.setZValue(-1)
        self.paper.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.image = self.scene().addPixmap(QPixmap())
        self.image.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.mark = _overlay(self.scene())
        self.stroke = _overlay(self.scene(), ink=True)
        self.pen_mode = False
        self.fit_whole = False
        self._start = None
        self._points = []

    def drawBackground(self, painter, exposed):
        super().drawBackground(painter, exposed)
        paint_paper_edges(painter, exposed, (self.page_rect, *self.neighbor_rects.values()))

    def reset(self):
        self.previews.clear()
        self.page_index = None
        self.pending_anchor = None
        self._clear_active()

    def _clear_active(self):
        self.cancel_gesture()
        self.displayed_page = None
        self.page_rect = QRectF()
        self.paper.setRect(self.page_rect)
        self.image.setPixmap(QPixmap())
        self.mark.setPath(QPainterPath())
        self._layout_pages()
        self.resetTransform()

    def set_continuous(self, enabled):
        self.continuous = enabled
        center = self.mapToScene(self.viewport().rect().center())
        if not enabled:
            self.previews.clear()
        self._layout_pages()
        self.centerOn(center)

    @property
    def has_current_image(self):
        return self.page_index is not None and self.displayed_page == self.page_index

    def switch_page(self, index):
        center = self.mapToScene(self.viewport().rect().center())
        old_box = self.neighbor_rects.get(index)
        anchor = center - old_box.topLeft() if old_box is not None and old_box.contains(center) else None
        self.cancel_gesture()
        self.mark.setPath(QPainterPath())
        if self.continuous and self.has_current_image:
            self.previews[self.displayed_page] = self.page_rect.size(), self.image.pixmap()
        self.page_index = index
        self.pending_anchor = anchor
        cached = self.previews.pop(index, None)
        self.previews = {page: item for page, item in self.previews.items() if abs(page - index) == 1}
        if cached is not None and not cached[1].isNull():
            self._set_pixmap(cached[1], cached[0], anchor)
        elif self.has_current_image:
            self._layout_pages()
            self.centerOn(center)
        elif self.image.pixmap().isNull():
            self._clear_active()
            if cached is not None:
                self._set_pixmap(cached[1], cached[0], anchor)
        # Until a target raster arrives, keep the last frame and its viewport.
        # Only the displayed page owns that raster, never the target index.

    def add_preview(self, index, size, image=None):
        previous = self.previews.get(index)
        pixmap = (QPixmap.fromImage(image) if image is not None else
                  previous[1] if previous is not None else QPixmap())
        self.previews[index] = size, pixmap
        if not self.has_current_image:
            return
        center = self.mapToScene(self.viewport().rect().center())
        self._layout_pages()
        self.centerOn(center)

    def neighbor_at_center(self):
        if not self.has_current_image:
            return None
        center = self.mapToScene(self.viewport().rect().center())
        return next((index for index, rect in self.neighbor_rects.items()
                     if rect.top() <= center.y() <= rect.bottom()), None)

    def _layout_pages(self):
        if hasattr(self, 'document_bar'):
            self.document_bar.schedule()
        for item in self.neighbor_items:
            self.scene().removeItem(item)
        self.neighbor_items.clear()
        self.neighbor_rects.clear()
        page = self.page_rect
        if page.isEmpty():
            self.scene().setSceneRect(QRectF(0, 0, 1, 1))
            return
        if self.continuous and (self.displayed_page is None or self.has_current_image):
            for index, (size, pixmap) in sorted(self.previews.items()):
                y = page.top() - size.height() - 16 if index < self.page_index else page.bottom() + 16
                rect = QRectF(QPointF(page.center().x() - size.width() / 2, y), size)
                self.neighbor_rects[index] = rect
                color = QColor('#e0e5ed') if pixmap.isNull() else QColor(Qt.GlobalColor.white)
                paper = self.scene().addRect(rect, QPen(Qt.PenStyle.NoPen), QBrush(color))
                paper.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                self.neighbor_items.append(paper)
                if not pixmap.isNull():
                    item = self.scene().addPixmap(pixmap)
                    item.setPos(rect.topLeft())
                    item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
                    item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                    self._scale_image(item, size)
                    self.neighbor_items.append(item)
        self._update_scene_bounds()

    def _update_scene_bounds(self):
        if hasattr(self, 'document_bar'):
            self.document_bar.schedule()
        bounds = self.page_rect.adjusted(-14, -14, 14, 14)
        half_height = self.viewport().height() / (2 * max(.001, self.transform().m11()))
        for rect in self.neighbor_rects.values():
            bounds = bounds.united(rect.adjusted(-14, -14, 14, 14))
            # A short adjacent page still has to be reachable at viewport center.
            bounds.setTop(min(bounds.top(), rect.center().y() - half_height - 2))
            bounds.setBottom(max(bounds.bottom(), rect.center().y() + half_height + 2))
        self.scene().setSceneRect(bounds)

    @staticmethod
    def _scale_image(item, size):
        bounds = item.boundingRect()
        item.setTransform(QTransform.fromScale(size.width() / bounds.width(), size.height() / bounds.height()))

    def cancel_gesture(self):
        self._start = None
        self._points.clear()
        self.stroke.setPath(QPainterPath())

    def set_image(self, image, page_size):
        center = (self.mapToScene(self.viewport().rect().center()) if self.has_current_image
                  else self.pending_anchor)
        self._set_pixmap(QPixmap.fromImage(image) if image is not None else QPixmap(), page_size, center)

    def _set_pixmap(self, pixmap, page_size, center):
        self.pending_anchor = center if pixmap.isNull() else None
        self.displayed_page = None if pixmap.isNull() else self.page_index
        self.page_rect = QRectF(QPointF(), page_size)
        self.paper.setRect(self.page_rect)
        self.paper.setBrush(QBrush(QColor('#e0e5ed') if pixmap.isNull() else QColor(Qt.GlobalColor.white)))
        self.image.setPixmap(pixmap)
        if not pixmap.isNull():
            self._scale_image(self.image, page_size)
        self._layout_pages()
        self.fit_page(center if center is not None else self.page_rect.topLeft())

    def fit_page(self, center):
        if not self.page_rect.isEmpty():
            scale = max(1, self.viewport().width() - 30) / self.page_rect.width()
            if self.fit_whole:
                scale = min(scale, max(1, self.viewport().height() - 30) / self.page_rect.height())
            self.setTransform(QTransform.fromScale(scale, scale))
            self._update_scene_bounds()
            self.centerOn(self.page_rect.center().x(), center.y())

    def resizeEvent(self, event):
        center = self.mapToScene(self.viewport().rect().center())
        super().resizeEvent(event)
        self.fit_page(center)

    def _clamp(self, point):
        rect = self.page_rect
        return QPointF(min(rect.right(), max(rect.left(), point.x())),
                       min(rect.bottom(), max(rect.top(), point.y())))

    def mousePressEvent(self, event):
        point = self.mapToScene(event.position().toPoint())
        if (not self.has_current_image or event.button() != Qt.MouseButton.LeftButton
                or not self.page_rect.contains(point)):
            super().mousePressEvent(event)
            return
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self._start = point
        if self.pen_mode:
            self._points = [point]
        event.accept()

    def mouseMoveEvent(self, event):
        if self._start is None:
            super().mouseMoveEvent(event)
            return
        if self.pen_mode:
            point = self._clamp(self.mapToScene(event.position().toPoint()))
            if point != self._points[-1]:
                path = self.stroke.path()
                if path.isEmpty():
                    path.moveTo(self._points[0])
                self._points.append(point)
                path.lineTo(point)
                self.stroke.setPath(path)
        event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._start is None:
            super().mouseReleaseEvent(event)
            return
        point = self._clamp(self.mapToScene(event.position().toPoint()))
        start, points = self._start, tuple(self._points)
        self.cancel_gesture()
        if self.pen_mode:
            if point != points[-1]:
                points += (point,)
            if len(points) > 1:
                self.strokeFinished.emit(tuple((p.x(), p.y()) for p in points))
        else:
            if (point - start).manhattanLength() * self.transform().m11() < QApplication.startDragDistance():
                point = start
            self.selectionRequested.emit(start, point)
        event.accept()

    def wheelEvent(self, event):
        if not self.has_current_image:
            event.accept()
            return
        bar = self.verticalScrollBar()
        delta = event.angleDelta().y() or event.pixelDelta().y()
        if (not self.continuous and delta and not event.modifiers() and not self.page_rect.isEmpty()
                and self._start is None and event.phase() != Qt.ScrollPhase.ScrollMomentum
                and bar.value() == (bar.minimum() if delta > 0 else bar.maximum())):
            self.pageStepRequested.emit(-1 if delta > 0 else 1)
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Copy):
            self.copyRequested.emit()
        elif event.key() == Qt.Key.Key_Escape:
            if self._start is not None:
                self.cancel_gesture()
            else:
                self.escapeRequested.emit()
        else:
            super().keyPressEvent(event)
            return
        event.accept()


class ParallelReader(QWidget):
    closeRequested = Signal()
    retryRequested = Signal(int)
    rightPageRequested = Signal(int)
    neighborPreviewRequested = Signal(int)
    sourcePageRequested = Signal(int)
    highlightRequested = Signal(int, object)
    strokeRequested = Signal(int, object)

    def __init__(self, view, parent=None, *, page_count=None):
        super().__init__(parent)
        self.source_view = view
        self.right_view = _TranslatedView(self)
        self.right_page = None
        self._source_page = None
        self._source_map = None
        self._right_map = None
        self._boxes = {}
        self._layout_boxes = {}
        self._records = {}
        self._translations = {}
        self._rendered = None
        self._render_pending = True
        self._selected = ()
        self._source_mark = None
        self._region = None
        self._region_gesture = None
        self._region_marks = {}
        self._scrolling = False
        self._neighbor_requests = set()
        self._has_current_render = False
        self._current_preview_requested = False
        self._right_navigation = None
        self._neighbor_timer = QTimer(self, singleShot=True, interval=0)
        self._neighbor_timer.timeout.connect(self._promote_neighbor)
        self._page_count = page_count
        self._count = 0
        self.panel_open = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(22)
        self.splitter.setStyleSheet('QSplitter::handle {background:#e1e4e0;}'
                                    'QSplitter::handle:hover {background:#d1d7d1;}')
        root.addWidget(self.splitter)
        self.splitter.addWidget(view)

        self.panel = QWidget()
        self.panel.setMinimumWidth(215)
        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        header = QHBoxLayout()
        header.setContentsMargins(9, 4, 5, 4)
        title = QLabel('译文')
        title.setStyleSheet('font-weight:500; color:#333b3c;')
        header.addWidget(title)
        header.addStretch(1)
        self.close_button = action_button('退出对照阅读', 'close', icon_only=True)
        self.close_button.clicked.connect(self.closeRequested)
        header.addWidget(self.close_button)
        layout.addLayout(header)

        status_row = QHBoxLayout()
        status_row.setContentsMargins(9, 1, 6, 3)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.setStyleSheet('color:#68736e;')
        status_row.addWidget(self.status, 1)
        self.retry_button = _button('重试')
        self.retry_button.clicked.connect(self._retry)
        status_row.addWidget(self.retry_button)
        layout.addLayout(status_row)
        layout.addWidget(self.right_view, 1)

        self.fallback = QWidget()
        fallback_layout = QVBoxLayout(self.fallback)
        fallback_layout.setContentsMargins(7, 4, 7, 3)
        fallback_layout.setSpacing(3)
        fallback_header = QHBoxLayout()
        fallback_header.addWidget(QLabel('选段译文'), 1)
        fallback_close = action_button('收起选段译文', 'close', icon_only=True)
        fallback_close.clicked.connect(self._hide_fallback)
        fallback_header.addWidget(fallback_close)
        fallback_layout.addLayout(fallback_header)
        self.fallback_text = QPlainTextEdit()
        self.fallback_text.setReadOnly(True)
        self.fallback_text.setAccessibleName('选段译文')
        self.fallback_text.setFixedHeight(76)
        fallback_layout.addWidget(self.fallback_text)
        layout.addWidget(self.fallback)
        self.fallback.hide()

        controls = QHBoxLayout()
        controls.setContentsMargins(5, 4, 5, 4)
        self.highlight_button = _button('高亮')
        self.highlight_button.clicked.connect(self._request_highlight)
        controls.addWidget(self.highlight_button)
        self.region_button = _button('框选', checkable=True)
        self.region_button.toggled.connect(self._region_changed)
        controls.addWidget(self.region_button)
        self.pen_button = _button('荧光笔', checkable=True)
        self.pen_button.toggled.connect(self._pen_changed)
        controls.addWidget(self.pen_button)
        controls.addStretch(1)
        self.previous = _button('‹')
        self.previous.setAccessibleName('译文上一页')
        self.previous.setToolTip('上一页')
        self.previous.clicked.connect(lambda: self._step(-1))
        controls.addWidget(self.previous)
        self.counter = QLabel('0 / 0')
        controls.addWidget(self.counter)
        self.next = _button('›')
        self.next.setAccessibleName('译文下一页')
        self.next.setToolTip('下一页')
        self.next.clicked.connect(lambda: self._step(1))
        controls.addWidget(self.next)
        layout.addLayout(controls)

        self.splitter.addWidget(self.panel)
        handle = self.splitter.handle(1)
        self.sync_button = _SyncLockButton(handle)
        self.sync_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.sync_button.setFixedSize(22, 25)
        self.sync_button.setIcon(QIcon(_SyncLockIcon()))
        self.sync_button.setIconSize(QSize(16, 16))
        self.sync_button.setCheckable(True)
        self.sync_button.setChecked(True)
        self.sync_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.sync_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sync_button.setAccessibleName('同步滚动')
        self.sync_button.setToolTip('同步滚动（已开启）')
        self.sync_button.setStyleSheet('QToolButton {background:transparent; border:1px solid transparent;'
                                       'border-radius:4px; padding:0;}'
                                       'QToolButton:hover {background:#d1d7d1;}'
                                       'QToolButton:focus {border-color:#53625c;}')
        self.sync_button.toggled.connect(self._sync_changed)
        handle_layout = QVBoxLayout(handle)
        handle_layout.setContentsMargins(0, 0, 0, 0)
        handle_layout.addWidget(self.sync_button, 0, Qt.AlignmentFlag.AlignCenter)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 1)
        view.verticalScrollBar().valueChanged.connect(self._source_scrolled)
        view.renderFinished.connect(self._source_rendered)
        view.originalSelectionChanged.connect(self._source_selection)
        view.originalSelectionCancelled.connect(lambda: self._mark(()) if self.panel_open else None)
        self.right_view.verticalScrollBar().valueChanged.connect(self._right_scrolled)
        self.right_view.pageStepRequested.connect(self._step)
        self.right_view.selectionRequested.connect(self._select_right)
        self.right_view.strokeFinished.connect(self._request_stroke)
        self.right_view.copyRequested.connect(self._copy_right)
        self.right_view.escapeRequested.connect(self._escape_right)
        for target in (view, view.viewport(), self.right_view, self.right_view.viewport(), self.region_button):
            target.installEventFilter(self)
        self.reset()
        self.panel.hide()
        self.sync_button.hide()

    def show_panel(self):
        if not self.panel_open:
            self.panel_open = True
            self.panel.show()
            self.sync_button.show()
            half = max(1, self.width() // 2)
            self.splitter.setSizes([half, half])
            self._source_rendered()

    def hide_panel(self):
        self.panel_open = False
        self.sync_button.hide()
        self.panel.hide()
        self.reset()

    def reset(self):
        self.right_page = None
        self._source_page = None
        self._source_map = None
        self._right_map = None
        self._neighbor_timer.stop()
        self._neighbor_requests.clear()
        self._has_current_render = False
        self._current_preview_requested = False
        self._right_navigation = None
        self._records.clear()
        self._boxes.clear()
        self._layout_boxes.clear()
        self._translations.clear()
        self._rendered = None
        self._render_pending = True
        with QSignalBlocker(self.right_view.verticalScrollBar()):
            self.right_view.reset()
        self._mark(())
        self.region_button.setChecked(False)
        self._clear_region()
        self.pen_button.setChecked(False)
        self.status.clear()
        self.retry_button.hide()
        self._update_page_controls()

    def set_continuous(self, enabled):
        """Toggle neighboring page previews without requesting any translation."""
        if self.right_view.continuous == enabled:
            return
        self._neighbor_timer.stop()
        self._neighbor_requests.clear()
        self._current_preview_requested = False
        if not enabled:
            self._right_navigation = None
        with QSignalBlocker(self.right_view.verticalScrollBar()):
            self.right_view.set_continuous(enabled)
        self._request_current_preview()
        self._request_neighbors()
        self._source_scrolled()

    def _request_current_preview(self):
        if (self.panel_open and self.right_page is not None and not self.right_view.has_current_image
                and not self._current_preview_requested):
            self._current_preview_requested = True
            self.neighborPreviewRequested.emit(self.right_page)

    def set_current_preview(self, index, size, image=None):
        """Keep the target page present while its full layout is being rendered."""
        if (not self.panel_open or index != self.right_page or self._has_current_render
                or self.right_view.has_current_image):
            return False
        size = size if isinstance(size, QSizeF) else QSizeF(*size)
        if size.isEmpty() or image is not None and image.isNull():
            return False
        if image is None and not self.right_view.image.pixmap().isNull():
            return False
        with QSignalBlocker(self.right_view.verticalScrollBar()):
            self.right_view.set_image(image, size)
        self._update_page_controls()
        self._draw_marks()
        self._source_scrolled()
        return True

    def _neighbor_indices(self):
        if not self.panel_open or not self.right_view.continuous or self.right_page is None:
            return set()
        return {page for page in (self.right_page - 1, self.right_page + 1)
                if 0 <= page < self._count_pages()}

    def _request_neighbors(self):
        neighbors = self._neighbor_indices()
        self._neighbor_requests.intersection_update(neighbors)
        self._neighbor_requests.update(self.right_view.previews.keys())
        for page in sorted(neighbors - self._neighbor_requests):
            self._neighbor_requests.add(page)
            self.neighborPreviewRequested.emit(page)

    def set_neighbor_preview(self, index, size, image=None):
        """Put an optional local raster into the current neighboring page window."""
        if index not in self._neighbor_indices():
            return False
        size = size if isinstance(size, QSizeF) else QSizeF(*size)
        if size.isEmpty() or image is not None and image.isNull():
            return False
        with QSignalBlocker(self.right_view.verticalScrollBar()):
            self.right_view.add_preview(index, size, image)
        if image is not None and self.right_view.neighbor_at_center() == index:
            self._neighbor_timer.start()
        return True

    def set_page_count(self, count):
        self._count = max(0, count)
        self._update_page_controls()

    def set_page(self, index, page_map):
        if self._right_navigation is not None and index != self._right_navigation:
            self._right_navigation = None
        self._source_page = index
        self._source_map = page_map
        if self.panel_open and self.sync_button.isChecked():
            self.set_right_page(index, page_map)
        else:
            self._draw_marks()

    def set_right_page(self, index, page_map):
        if index != self.right_page:
            self.right_page = index
            self._has_current_render = False
            self._current_preview_requested = False
            self._neighbor_timer.stop()
            if self._region_gesture is not None and self._region_gesture[0] is self.right_view:
                self._clear_region()
            with QSignalBlocker(self.right_view.verticalScrollBar()):
                self.right_view.switch_page(index)
            self._translations.clear()
            self._layout_boxes.clear()
            self._rendered = None
            self._render_pending = True
            self._mark(())
            self.set_state(index, 'pending')
        self._right_map = page_map
        self._records = {record['id']: record for record in page_map.segments} if page_map is not None else {}
        self._update_boxes()
        self._mark(key for key in self._selected if key in self._boxes)
        self._update_page_controls()
        self._request_current_preview()
        self._request_neighbors()
        if self.panel_open and self.sync_button.isChecked() and self._source_page != index:
            self.sourcePageRequested.emit(index)

    def set_translations(self, index, translations):
        if index == self.right_page and translations != self._translations:
            self._translations = dict(translations)
            self._render_pending = True

    def set_render(self, index, image, page_size, boxes=None, rendered_ids=None):
        if index != self.right_page:
            return False
        if isinstance(image, (bytes, bytearray)):
            image = QImage.fromData(bytes(image))
        size = QSizeF(*page_size) if not isinstance(page_size, QSizeF) else page_size
        if image is None or image.isNull() or size.isEmpty():
            return False
        self._has_current_render = True
        self.right_view.fit_whole = self.sync_button.isChecked() and self.source_view.fit_mode
        with QSignalBlocker(self.right_view.verticalScrollBar()):
            self.right_view.set_image(image, size)
        self._layout_boxes = {key: _rect(rect) for key, rect in (boxes or {}).items()}
        self._update_boxes()
        self._rendered = None if rendered_ids is None else frozenset(rendered_ids)
        self._render_pending = False
        self._update_page_controls()
        if self.status.property('state') == 'done':
            self.set_state(index, 'done')
        self._mark(key for key in self._selected if key in self._boxes)
        if self._right_navigation != index:
            self._source_scrolled()
        return True

    def _update_boxes(self):
        self._boxes = {key: self._layout_boxes.get(key) or _rect(record['display_rect'])
                       for key, record in self._records.items()}

    def set_state(self, index, state, error=''):
        if index != self.right_page:
            return
        messages = {
            'pending': '等待翻译', 'running': '正在翻译…',
            'rendering': '正在排版…', 'error': error or '翻译失败，请重试。',
            'cancelled': '翻译已取消',
            'done': self._completed_message() if state == 'done' else '',
        }
        self.status.setProperty('state', state)
        self.status.setText(messages[state])
        self.status.setVisible(bool(messages[state]))
        self.retry_button.setVisible(state in ('error', 'cancelled'))

    def _completed_message(self):
        if not self._records:
            return ('本页保留原图。可先添加 OCR 搜索层。'
                    if getattr(self._right_map, 'scanned', False) else '本页没有可翻译的文字。')
        if not self._right_map.translation_records():
            return '本页保留原版式。'
        if self._render_pending:
            return '正在排版…'
        if self._translations and self._rendered == frozenset():
            return '本页保留原版式。选中段落可查看译文。'
        return ''

    def _count_pages(self):
        return self._count if self._page_count is None else self._page_count()

    def _update_page_controls(self):
        count = self._count_pages()
        page = self.right_page
        ready = self.right_view.has_current_image
        self.counter.setText(f'前往第{page + 1}页' if page is not None and not ready
                             else f'{0 if page is None else page + 1} / {count}')
        self.region_button.setEnabled(ready)
        self.pen_button.setEnabled(ready)
        self.previous.setEnabled(page is not None and page > 0)
        self.next.setEnabled(page is not None and page + 1 < count)

    def _step(self, delta):
        if self.panel_open and self.right_page is not None:
            page = self.right_page + delta
            if 0 <= page < self._count_pages():
                self.rightPageRequested.emit(page)

    def _retry(self):
        if self.right_page is not None:
            self.retryRequested.emit(self.right_page)

    def _sync_changed(self, checked):
        self.sync_button.setToolTip('同步滚动（已开启）' if checked else '同步滚动（已关闭）')
        if not checked:
            self._right_navigation = None
        self._sync_zoom()
        if checked and self.panel_open:
            if self._source_page is not None and self.right_page != self._source_page:
                self.rightPageRequested.emit(self._source_page)
            self._source_scrolled()

    def _linked(self):
        return (self.panel_open and self.sync_button.isChecked() and not self._scrolling
                and self.right_page is not None and self.right_page == self._source_page
                and self.right_view.has_current_image and not self.source_view.page_rect.isEmpty()
                and not getattr(self.source_view, 'page_transition_pending', False))

    def _scroll_peer(self, origin, target):
        if not self._linked():
            return
        origin_rect, target_rect = origin.page_rect, target.page_rect
        center = origin.mapToScene(origin.viewport().rect().center())
        fraction = min(1., max(0., (center.y() - origin_rect.top()) / origin_rect.height()))
        peer_center = target.mapToScene(target.viewport().rect().center())
        self._scrolling = True
        try:
            target.centerOn(peer_center.x(), target_rect.top() + fraction * target_rect.height())
        finally:
            self._scrolling = False

    def _source_scrolled(self, *_):
        if self._right_navigation is not None:
            return
        self._scroll_peer(self.source_view, self.right_view)

    def _right_scrolled(self, *_):
        if self._scrolling:
            return
        if self.right_view.continuous and self.right_view.neighbor_at_center() is not None:
            self._neighbor_timer.start()
        else:
            self._scroll_peer(self.right_view, self.source_view)

    def seek_continuous(self, page, y):
        view = self.right_view
        if not self.panel_open or self._region_gesture is not None or view._start is not None:
            return
        self._neighbor_timer.stop()
        if self.sync_button.isChecked():
            self.source_view.continuous.seek(page, y)
        elif page != self.right_page:
            self.rightPageRequested.emit(page)
        if page != self.right_page:
            return
        if view.has_current_image:
            view.centerOn(view.page_rect.center().x(), y)
        else:
            view.pending_anchor = QPointF(0, y)

    def _promote_neighbor(self):
        page = self.right_view.neighbor_at_center()
        if (page is None or self._region_gesture is not None or self.right_view._start is not None
                or self.right_view.previews[page][1].isNull()):
            return
        if self.sync_button.isChecked():
            self._right_navigation = page
        self.rightPageRequested.emit(page)

    def _sync_zoom(self):
        right = self.right_view
        fit_whole = self.sync_button.isChecked() and self.source_view.fit_mode
        if right.fit_whole != fit_whole:
            right.fit_whole = fit_whole
            with QSignalBlocker(right.verticalScrollBar()):
                right.fit_page(right.mapToScene(right.viewport().rect().center()))

    def _source_rendered(self):
        self._sync_zoom()
        self._draw_marks()
        if self._right_navigation == self._source_page and self._linked():
            self._right_navigation = None
            self._scroll_peer(self.right_view, self.source_view)
        else:
            self._source_scrolled()

    def _source_selection(self, payload):
        if (self.panel_open and self._source_map is not None and self.right_page == self._source_page
                and self.right_view.has_current_image and payload
                and payload.get('page', self._source_page) == self._source_page):
            self._mark(self._source_map.ids_for_selection(payload))

    def _select_right(self, first, last):
        if not self.right_view.has_current_image:
            return
        if first == last:
            candidates = [key for key, rect in self._boxes.items() if rect.contains(first)]
            selected = min(candidates, key=lambda key: self._boxes[key].width() * self._boxes[key].height(),
                           default=None)
            ids = (selected,) if selected is not None else ()
        else:
            region = QRectF(first, last).normalized().adjusted(-1, -1, 1, 1)
            ids = tuple(key for key, rect in self._boxes.items() if rect.intersects(region))
        self._mark(ids)

    def _mark(self, ids):
        self._selected = tuple(key for key in ids if key in self._records)
        self.highlight_button.setEnabled(self.right_view.has_current_image and bool(self._selected))
        self._draw_marks()
        self._update_fallback()

    def _draw_marks(self):
        path = QPainterPath()
        for key in self._selected:
            box = self._boxes.get(key)
            if box is not None:
                path.addRect(box)
        self.right_view.mark.setPath(path)

        scene = self.source_view.scene()
        if self._source_mark is not None and not isValid(self._source_mark):
            self._source_mark = None
        source_path = QPainterPath()
        if self.panel_open and self.right_page is not None and self.right_page == self._source_page:
            for key in self._selected:
                for quad in self._records[key].get('display_quads', ()):
                    source_path.addPolygon(QPolygonF([QPointF(*quad[i]) for i in (0, 1, 3, 2)]))
        if self._source_mark is None and not source_path.isEmpty():
            self._source_mark = _overlay(scene)
        if self._source_mark is not None:
            self._source_mark.setPath(source_path)
        self._draw_regions()

    def _update_fallback(self):
        parts = [self._translations[key] for key in self._selected
                 if self._rendered is not None and key not in self._rendered and key in self._translations]
        summary = '\n\n'.join(parts)
        if not summary:
            self._hide_fallback()
            return
        if self.fallback_text.toPlainText() != summary:
            self.fallback_text.setPlainText(summary)
        with QSignalBlocker(self.right_view.verticalScrollBar()):
            self.fallback.show()
            self.panel.layout().activate()

    def _hide_fallback(self):
        with QSignalBlocker(self.right_view.verticalScrollBar()):
            self.fallback.hide()
            self.panel.layout().activate()

    def _region_changed(self, enabled):
        if enabled and self.source_view.has_inline:
            self.region_button.setChecked(False)
            return
        if enabled:
            self.pen_button.setChecked(False)
            self._mark(())
            for view in (self.source_view, self.right_view):
                view.viewport().setCursor(Qt.CursorShape.CrossCursor)
        else:
            self._clear_region()
            self.source_view._update_mode_cursor()
            self.right_view.viewport().setCursor(
                Qt.CursorShape.CrossCursor if self.right_view.pen_mode else Qt.CursorShape.ArrowCursor)

    def _clear_region(self):
        self._region_gesture = None
        self._region = None
        self._draw_regions()

    def _draw_regions(self):
        for view, index in ((self.source_view, self._source_page), (self.right_view, self.right_page)):
            item = self._region_marks.get(view)
            if item is not None and not isValid(item):
                item = None
                self._region_marks.pop(view)
            page = view.page_rect
            if (self._region is None or self._region[0] != index or page.isEmpty()
                    or view is self.right_view and not view.has_current_image):
                if item is not None:
                    item.hide()
                continue
            area = self._region[1]
            rect = QRectF(page.left() + area.x() * page.width(), page.top() + area.y() * page.height(),
                          area.width() * page.width(), area.height() * page.height())
            if item is None:
                pen = QPen(QColor('#286bbc'), 1.5, Qt.PenStyle.DashLine)
                pen.setCosmetic(True)
                item = view.scene().addRect(rect, pen, QBrush(QColor(43, 115, 214, 38)))
                item.setZValue(7)
                item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                self._region_marks[view] = item
            else:
                item.setRect(rect)
                item.show()

    def eventFilter(self, target, event):
        if not self.panel_open or not self.region_button.isEnabled() or not self.region_button.isChecked():
            return super().eventFilter(target, event)
        kind = event.type()
        if kind in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) and event.key() == Qt.Key.Key_Escape:
            if kind == QEvent.Type.KeyPress:
                self.region_button.setChecked(False)
            event.accept()
            return True
        if target is self.source_view.viewport():
            view, index = self.source_view, self._source_page
            if getattr(view, 'page_transition_pending', False):
                return False
        elif target is self.right_view.viewport():
            view, index = self.right_view, self.right_page
            if not view.has_current_image:
                return False
        else:
            return False
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            start = view.mapToScene(event.position().toPoint())
            self._clear_region()
            if index is not None and view.page_rect.contains(start):
                self._region_gesture = (view, index, start)
                view.setFocus(Qt.FocusReason.MouseFocusReason)
                return True
        elif self._region_gesture is not None and self._region_gesture[:2] == (view, index):
            moving = kind == QEvent.Type.MouseMove
            released = kind == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton
            if moving or released:
                page = view.page_rect
                point = view.mapToScene(event.position().toPoint())
                area = QRectF(self._region_gesture[2], point).normalized().intersected(page)
                if not area.isEmpty():
                    self._region = (index, QRectF(
                        (area.left() - page.left()) / page.width(),
                        (area.top() - page.top()) / page.height(),
                        area.width() / page.width(), area.height() / page.height()))
                else:
                    self._region = None
                if released:
                    self._region_gesture = None
                self._draw_regions()
                return True
        return super().eventFilter(target, event)

    def _request_highlight(self):
        if self.right_view.has_current_image and self._selected:
            self.highlightRequested.emit(self.right_page, self._selected)

    def _pen_changed(self, enabled):
        if enabled:
            self.region_button.setChecked(False)
        self.right_view.cancel_gesture()
        self.right_view.pen_mode = enabled
        if enabled:
            pen = self.right_view.stroke.pen()
            pen.setWidthF(self.source_view.highlight_width)
            pen.setColor(QColor.fromRgbF(*self.source_view.highlight_color))
            self.right_view.stroke.setPen(pen)
        self.right_view.viewport().setCursor(Qt.CursorShape.CrossCursor if enabled else Qt.CursorShape.ArrowCursor)

    def _request_stroke(self, points):
        if self.right_view.has_current_image:
            self.strokeRequested.emit(self.right_page, points)

    def _copy_right(self):
        if self.right_view.has_current_image and self._selected:
            text = []
            for key in self._selected:
                translated = self._rendered is None or key in self._rendered
                text.append(self._translations.get(key, self._records[key]['text']) if translated
                            else self._records[key]['text'])
            QApplication.clipboard().setText('\n\n'.join(text))

    def _escape_right(self):
        if self.pen_button.isChecked():
            self.pen_button.setChecked(False)
        elif self._selected:
            self._mark(())
        else:
            self.closeRequested.emit()
