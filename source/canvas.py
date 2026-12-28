"""Interactive PDF canvas with native text cursors and freehand highlighting.

Canvas coordinates are displayed page points. Document mutation belongs to the
host window: these widgets only collect edits, and keep them until accepted.
"""
from __future__ import annotations

import math
import weakref
from shiboken6 import isValid
from pdf_selection import (PDFTextSelection, position_text_toolbar, selection_action_bar,
                           selection_toolbar_position)
from PySide6.QtCore import Qt, Signal, QRectF, QPoint, QPointF, QTimer, QEvent, QTranslator, QVariantAnimation
from ribbon_controls import motion_enabled
from PySide6.QtGui import (QColor, QFont, QImage, QPixmap, QPen, QBrush, QPainterPath,
                          QPainter, QMouseEvent, QTextCharFormat, QTextCursor, QTextFormat,
                          QKeySequence, QTransform)
from PySide6.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsObject, QGraphicsProxyWidget,
    QGraphicsPixmapItem, QGraphicsPathItem, QGraphicsItem, QPlainTextEdit, QWidget, QHBoxLayout, QPushButton,
    QFrame, QAbstractScrollArea, QApplication, QTextEdit,
)


STYLE_KEYS = ('font_family', 'size', 'color', 'bold', 'italic', 'underline', 'strikeout')
_PDF_SIZE = int(QTextFormat.Property.UserProperty) + 160
MAX_PAGE_PREVIEW_DIMENSION = 1600
PAPER_DESK_COLOR = '#e5e5df'
_PAPER_EDGE_LAYERS = (
    # Side and bottom offsets in viewport logical pixels, then shadow ink.
    (3.5, 4.5, QColor(48, 54, 47, 8)),
    (2.5, 3.5, QColor(48, 54, 47, 14)),
    (1.5, 2.5, QColor(48, 54, 47, 23)),
    (.5, 1.5, QColor(48, 54, 47, 34)),
)
_REGION_MODES = ('region', 'region_select')
_REGION_ACTIONS = {
    'highlight': ('矩形高亮', '矩形高亮', 'highlight_region'),
    'formula': ('公式转换', '公式转换', 'formula'),
    'agent_tag': ('发送 AI', '发送到 AI 对话', 'ai'),
}
_TAG_LOCATION_ACTIONS = {
    'note': ('批注', '批注', 'note'),
    'delete': ('删除标签', '删除标签', 'delete'),
}


def paint_paper_edges(painter, exposed, pages):
    """Draw only page perimeters behind the rasters, at a zoom-independent width."""
    unit = 1 / max(.001, painter.worldTransform().m11())
    painter.save()
    # Axis-aligned strips stay on the raster engine's rectangle fast path.
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    for page in pages:
        if (page.isEmpty() or page.contains(exposed)
                or not page.adjusted(-4*unit, -unit, 4*unit, 6*unit).intersects(exposed)):
            continue
        for side, bottom, color in _PAPER_EDGE_LAYERS:
            ring = page.adjusted(-side * unit, side * unit, side * unit, bottom * unit)
            half = .5 * unit
            painter.fillRect(QRectF(ring.left()-half, ring.top(), unit, ring.height()), color)
            painter.fillRect(QRectF(ring.right()-half, ring.top(), unit, ring.height()), color)
            painter.fillRect(QRectF(ring.left()-half, ring.bottom()-half, ring.width()+unit, unit), color)
        rim = QColor(48, 54, 47, 38)
        painter.fillRect(QRectF(page.left()-unit, page.top(), unit, page.height()), rim)
        painter.fillRect(QRectF(page.right(), page.top(), unit, page.height()), rim)
        painter.fillRect(QRectF(page.left()-unit, page.top()-unit, page.width()+2*unit, unit), rim)
        painter.fillRect(QRectF(page.left()-unit, page.bottom(), page.width()+2*unit, unit), rim)
    painter.restore()


def _utf16_position(text, position):
    return len(text[:position].encode('utf-16-le')) // 2


def _codepoint_position(text, position):
    return len(text.encode('utf-16-le')[:position * 2].decode('utf-16-le', errors='ignore'))


def pixmap(pm):
    # Worker processes return plain pixel records; legacy callers may still
    # supply a MuPDF Pixmap. Copy before the worker buffer can be released.
    if isinstance(pm, dict):
        samples, width, height, stride = (pm[name] for name in ('samples', 'width', 'height', 'stride'))
        alpha = pm.get('alpha', False)
    else:
        samples, width, height, stride = pm.samples, pm.width, pm.height, pm.stride
        alpha = pm.alpha
    channels = 4 if alpha else 3
    if width <= 0 or height <= 0 or stride < width * channels or len(samples) < stride * height:
        raise ValueError('Invalid page raster dimensions or pixel buffer')
    fmt = QImage.Format.Format_RGBA8888 if alpha else QImage.Format.Format_RGB888
    result = QPixmap.fromImage(QImage(samples, width, height, stride, fmt).copy())
    if result.isNull():
        raise ValueError('Cannot display page raster')
    return result


class InlineEditor(QPlainTextEdit):
    commit = Signal()
    cancel = Signal()

    def __init__(self):
        super().__init__()
        self.preview_pending = False
        self.preview_failed = False
        self.preview_caret_color = QColor('#263247')
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setContentsMargins(0, 0, 0, 0)
        self.document().setDocumentMargin(0)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setCursorWidth(1)
        self.setTabChangesFocus(False)
        self.setAutoFillBackground(False)
        self.viewport().setAutoFillBackground(False)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(1, 1)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.commit.emit()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.cancel.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def selected_glyph_rects(self, cursor):
        """Glyph runs in editor coordinates, including wrapped and bidirectional text."""
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        block = self.document().findBlock(start)
        viewport_offset = self.contentOffset() + QPointF(self.viewport().pos())
        while block.isValid() and block.position() < end:
            layout = block.layout()
            origin = self.blockBoundingGeometry(block).topLeft() + viewport_offset
            for row in range(layout.lineCount()):
                line = layout.lineAt(row)
                first = max(start - block.position(), line.textStart())
                last = min(end - block.position(), line.textStart() + line.textLength())
                if first < last:
                    for run in line.glyphRuns(first, last - first):
                        rect = run.boundingRect()
                        if not rect.isEmpty():
                            yield rect.translated(origin)
            block = block.next()

    def paintEvent(self, event):
        if self.preview_failed:
            # A failed hide-text render leaves the original PDF glyphs below
            # us. Use an opaque editing surface until a retry succeeds; this is
            # only widget paint and never changes the document or raster.
            painter = QPainter(self.viewport())
            painter.fillRect(event.rect(), QColor('#fffaf0'))
            painter.end()
        super().paintEvent(event)
        if self.preview_pending and self.hasFocus():
            # Until the worker removes the original PDF text, only show the
            # native selection and caret over that existing bitmap. The editor
            # already owns focus/input, so the first click and typing are kept.
            painter = QPainter(self.viewport())
            painter.fillRect(self.cursorRect(), self.preview_caret_color)

    def event(self, event):
        # Application-level document undo must not steal editing shortcuts.
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.ShortcutOverride:
            if event.key() == Qt.Key.Key_Escape or (event.modifiers() & Qt.KeyboardModifier.ControlModifier and
                    event.key() in (Qt.Key.Key_Z, Qt.Key.Key_Y, Qt.Key.Key_A,
                                    Qt.Key.Key_C, Qt.Key.Key_X, Qt.Key.Key_V,
                                    Qt.Key.Key_Return, Qt.Key.Key_Enter)):
                event.accept()
                return True
        return super().event(event)


class TextBoxControls(QGraphicsObject):
    """A scene-space frame with screen-sized move and resize hit targets."""

    changed = Signal(QRectF)
    finished = Signal(QRectF)

    HANDLES = {
        (-1, -1): Qt.CursorShape.SizeFDiagCursor, (0, -1): Qt.CursorShape.SizeVerCursor,
        (1, -1): Qt.CursorShape.SizeBDiagCursor, (-1, 0): Qt.CursorShape.SizeHorCursor,
        (1, 0): Qt.CursorShape.SizeHorCursor, (-1, 1): Qt.CursorShape.SizeBDiagCursor,
        (0, 1): Qt.CursorShape.SizeVerCursor, (1, 1): Qt.CursorShape.SizeFDiagCursor,
    }

    def __init__(self, view, rect, min_width, min_height, *, keep_aspect=False):
        super().__init__()
        self.view = view
        self.rect = QRectF(rect)
        self._minimum = (min_width, min_height)
        self._keep_aspect = keep_aspect
        self._unit = 1 / view.transform().m11()
        self._gesture = None
        self._hover_handle = None
        self.setZValue(25)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def set_view_scale(self, scale):
        unit = 1 / scale
        if self._unit != unit:
            self.prepareGeometryChange()
            self._unit = unit
            self.update()

    def _outline(self):
        gap = 10 * self._unit
        return self.rect.adjusted(-gap, -gap, gap, gap)

    def handle_centers(self):
        r = self._outline()
        x = {-1: r.left(), 0: r.center().x(), 1: r.right()}
        y = {-1: r.top(), 0: r.center().y(), 1: r.bottom()}
        return {direction: QPointF(x[direction[0]], y[direction[1]]) for direction in self.HANDLES}

    def _handle_rect(self, center, radius):
        r = radius * self._unit
        return QRectF(center.x() - r, center.y() - r, 2 * r, 2 * r)

    def boundingRect(self):
        hit = 5 * self._unit
        return self._outline().adjusted(-hit, -hit, hit, hit)

    def shape(self):
        line = self._outline()
        hit = 2.5 * self._unit
        outer, inner = QPainterPath(), QPainterPath()
        outer.addRect(line.adjusted(-hit, -hit, hit, hit))
        inner.addRect(line.adjusted(hit, hit, -hit, -hit))
        handles = QPainterPath()
        handles.setFillRule(Qt.FillRule.WindingFill)
        for center in self.handle_centers().values():
            handles.addRect(self._handle_rect(center, 5))
        return outer.subtracted(inner).united(handles)

    def paint(self, painter, option, widget=None):
        pen = QPen(QColor(54, 66, 58, 46), 1)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        outline = self._outline()
        painter.drawPolyline((outline.bottomLeft() + QPointF(0, self._unit * 2),
                              outline.bottomRight() + QPointF(self._unit * 2, self._unit * 2),
                              outline.topRight() + QPointF(self._unit * 2, self._unit)))
        pen.setColor(QColor('#53655b'))
        painter.setPen(pen)
        painter.drawRect(outline)
        for direction, center in self.handle_centers().items():
            pressed = self._gesture is not None and self._gesture[2] == direction
            hovered = self._hover_handle == direction
            painter.setBrush(QColor('#53655b' if pressed else '#d5ded5' if hovered else '#faf9f6'))
            painter.drawRect(self._handle_rect(center, 4.25 if hovered or pressed else 3.5))

    def _direction_at(self, point):
        return next((direction for direction, center in self.handle_centers().items()
                     if self._handle_rect(center, 5).contains(point)), (0, 0))

    def hoverMoveEvent(self, event):
        direction = self._direction_at(event.pos())
        if self._hover_handle != direction:
            self._hover_handle = direction
            self.update()
        self.setCursor(self.HANDLES.get(direction, Qt.CursorShape.SizeAllCursor))
        super().hoverMoveEvent(event)

    def hoverLeaveEvent(self, event):
        self._hover_handle = None
        self.update()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event):
        direction = self._direction_at(event.pos())
        self._gesture = event.scenePos(), QRectF(self.rect), direction
        self.update()
        self.setCursor(self.HANDLES.get(direction, Qt.CursorShape.SizeAllCursor))
        event.accept()

    def _drag_to(self, point):
        origin, original, direction = self._gesture
        delta = point - origin
        r = QRectF(original)
        page = self.view.page_rect
        if direction == (0, 0):
            r.translate(delta)
            r.moveLeft(min(page.right() - r.width(), max(page.left(), r.left())))
            r.moveTop(min(page.bottom() - r.height(), max(page.top(), r.top())))
        elif self._keep_aspect:
            r = self._scale_rect(r, delta, direction, page)
        else:
            dx, dy = direction
            min_w = min(r.width(), self._minimum[0])
            min_h = min(r.height(), self._minimum[1])
            if dx < 0:
                r.setLeft(max(page.left(), min(r.right() - min_w, r.left() + delta.x())))
            elif dx > 0:
                r.setRight(min(page.right(), max(r.left() + min_w, r.right() + delta.x())))
            if dy < 0:
                r.setTop(max(page.top(), min(r.bottom() - min_h, r.top() + delta.y())))
            elif dy > 0:
                r.setBottom(min(page.bottom(), max(r.top() + min_h, r.bottom() + delta.y())))
        self._set_rect(r)

    def _scale_rect(self, original, delta, direction, page):
        dx, dy = direction
        width, height = original.width(), original.height()
        change = max((dx * delta.x() / width, dy * delta.y() / height), key=abs)
        minimum = max(min(1, self._minimum[0] / width), min(1, self._minimum[1] / height))

        def axis(start, end, direction, low, high):
            if direction < 0:
                return end, end - low, 1.
            if direction > 0:
                return start, high - start, 0.
            center = (start + end) / 2
            return center, 2 * min(center - low, high - center), .5

        x, available_w, x_anchor = axis(original.left(), original.right(), dx, page.left(), page.right())
        y, available_h, y_anchor = axis(original.top(), original.bottom(), dy, page.top(), page.bottom())
        factor = min(max(minimum, 1 + change), available_w / width, available_h / height)
        width, height = width * factor, height * factor
        return QRectF(x - x_anchor * width, y - y_anchor * height, width, height)

    def _set_rect(self, rect):
        if self.rect != rect:
            self.prepareGeometryChange()
            self.rect = QRectF(rect)
            self.update()
            self.changed.emit(QRectF(rect))

    def mouseMoveEvent(self, event):
        if self._gesture is not None:
            self._drag_to(event.scenePos())
        event.accept()

    def mouseReleaseEvent(self, event):
        if self._gesture is not None:
            original = self._gesture[1]
            self._drag_to(event.scenePos())
            self._gesture = None
            self.update()
            if self.rect != original:
                self.finished.emit(QRectF(self.rect))
        event.accept()

    def cancel_drag(self):
        if self._gesture is not None:
            original = self._gesture[1]
            self._gesture = None
            self.update()
            self._set_rect(original)
            if self.scene() and self.scene().mouseGrabberItem() is self:
                self.ungrabMouse()


class ImageBoxControls(TextBoxControls):
    """Selected pictures can be moved by their body as well as their outline."""
    def shape(self):
        shape = super().shape()
        shape.addRect(self.rect)
        return shape


class InlineFrame(QGraphicsObject):
    def __init__(self, view, rect, text, size, color, font_family, *, style=None, runs=None,
                 auto_grow=True, preserve_lines=False, page=None):
        super().__init__()
        self.view = view
        self.page = page
        self.width = max(1., rect.width())
        self.height = max(1., rect.height())
        self.size = size
        self.color = color
        self.font_family = font_family
        self.base_style = dict(font_family=font_family, size=float(size), color=tuple(color),
                               bold=False, italic=False, underline=False, strikeout=False)
        self.base_style.update(style or {})
        self._minimum_height = self.height
        self._auto_grow = auto_grow and not preserve_lines
        self._preserve_lines = preserve_lines
        self._reflowing = False
        self.overflow = False
        self.setPos(rect.topLeft())
        self.setZValue(20)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.editor = InlineEditor()
        if preserve_lines:
            # These breaks were extracted from the PDF. A second wrap would
            # move rows into the next paragraph before the draft is submitted.
            self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.editor.setPlainText(text)
        self.proxy = QGraphicsProxyWidget(self)
        self.proxy.setWidget(self.editor)
        self.proxy.setCursor(Qt.CursorShape.IBeamCursor)
        self.proxy.setPos(0, 0)
        self.proxy.setZValue(2)
        self.editor.commit.connect(view.request_inline_commit)
        self.editor.cancel.connect(view.inlineCancel.emit)
        self.editor.selectionChanged.connect(self.selection_changed)
        self.editor.textChanged.connect(lambda: view.inlineChanged.emit(self.editor.toPlainText()))
        bar = QWidget()
        bar.setStyleSheet('QWidget { background: #ffffff; color:#25529e; }'
                         'QPushButton {font-size:11px; padding:3px 5px; border:1px solid #96b2df; border-radius:3px; background:#ffffff;}')
        row = QHBoxLayout(bar)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        done = QPushButton('完成')
        cancel = QPushButton('取消')
        done.clicked.connect(view.request_inline_commit)
        cancel.clicked.connect(lambda _=False: view.inlineCancel.emit())
        row.addWidget(done)
        row.addWidget(cancel)
        self.toolbar = QGraphicsProxyWidget(self)
        self.toolbar.setWidget(bar)
        self.toolbar.setZValue(5)
        selection_bar, _ = selection_action_bar(('highlight', 'copy', 'formula', 'ai_translate', 'agent_tag'),
                                                self.selection_action)
        self.selection_toolbar = QGraphicsProxyWidget(self)
        self.selection_toolbar.setWidget(selection_bar)
        self.selection_toolbar.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable, False)
        self.selection_toolbar.setZValue(30)
        self.selection_toolbar.setVisible(False)
        self.size = float(self.base_style['size'])
        self.color = tuple(self.base_style['color'])
        self.font_family = self.base_style['font_family']
        self.refresh_display_style()
        cursor = self.editor.textCursor()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.setCharFormat(self._char_format(self.base_style))
        for run in runs or []:
            cursor.setPosition(_utf16_position(text, run['start']))
            cursor.setPosition(_utf16_position(text, run['end']), QTextCursor.MoveMode.KeepAnchor)
            cursor.setCharFormat(self._char_format({**self.base_style, **run['style']}))
        cursor.clearSelection()
        cursor.setPosition(0)
        self.editor.setTextCursor(cursor)
        self.editor.document().clearUndoRedoStacks()
        self.editor.textChanged.connect(self.reflow)
        self.editor.cursorPositionChanged.connect(self.emit_style)
        self.editor.cursorPositionChanged.connect(self.position_toolbar)
        self.editor.verticalScrollBar().valueChanged.connect(self.position_toolbar)
        self.layout_children()

    def selection_changed(self):
        cursor = self.editor.textCursor()
        self.view.inlineSelectionChanged.emit(cursor.selectedText())
        self.emit_style()
        self.selection_toolbar.setVisible(cursor.hasSelection())
        self.position_toolbar()

    def selection_action(self, name):
        cursor = self.editor.textCursor()
        if cursor.hasSelection():
            self.editor.setFocus(Qt.FocusReason.OtherFocusReason)
            payload = {
                'text':cursor.selectedText().replace('\u2029','\n'),
                'paragraph':self.editor.toPlainText(),
                'start':cursor.selectionStart(), 'end':cursor.selectionEnd(),
            }
            if name in ('formula', 'agent_tag'):
                payload.update(source='inline', page=self.page)
                payload['display_rects'] = [self.proxy.mapRectToScene(rect).getCoords()
                                            for rect in self.editor.selected_glyph_rects(cursor)]
            self.view.selectionAction.emit(name, payload)

    def boundingRect(self):
        return QRectF(0, 0, self.width, self.height)

    def paint(self, painter, option, widget=None):
        pass

    def content_rect(self):
        return QRectF(self.pos().x(), self.pos().y(), self.width, self.height)

    def set_content_rect(self, rect):
        if self._reflowing:
            return
        page = self.view.page_rect
        width = min(max(1., rect.width()), page.width())
        height = min(max(1., rect.height()), page.height())
        x = min(max(page.left(), rect.x()), page.right() - width)
        y = min(max(page.top(), rect.y()), page.bottom() - height)
        self.prepareGeometryChange()
        self.width = width
        if abs(height - self.height) > .01:
            self._minimum_height = height
        self.height = height
        self.setPos(x, y)
        self.layout_children()
        self.update()

    def layout_children(self):
        self.proxy.resize(self.width, self.height)
        self.reflow()
        self.position_toolbar()

    def reflow(self):
        if self._reflowing or not (self._auto_grow or self._preserve_lines):
            return
        self._reflowing = True
        try:
            # QPlainTextDocumentLayout.documentSize().height() counts lines,
            # not pixels. Ask each laid-out block for its actual logical height.
            height = 2.
            width = 1.
            block = self.editor.document().begin()
            while block.isValid():
                height += self.editor.blockBoundingRect(block).height()
                if self._preserve_lines:
                    line = block.layout().lineAt(0)
                    if line.isValid():
                        width = max(width, line.naturalTextWidth() + 2.)
                block = block.next()
            if self._preserve_lines:
                # Font substitution can make the same source rows a little
                # wider or taller. Fit the widget preview, without editing
                # character formatting or enlarging the PDF replacement area.
                logical_width = math.ceil(min(max(self.width, width), self.width / .8))
                logical_height = math.ceil(min(max(self.height, height), self.height / .8))
                self.proxy.resize(logical_width, logical_height)
                self.proxy.setTransform(QTransform.fromScale(self.width / logical_width,
                                                             self.height / logical_height))
                self.editor.ensureCursorVisible()
                return
            available = max(1., self.view.page_rect.bottom() - self.pos().y())
            overflow = height > available + .01
            wanted = min(available, max(self._minimum_height, height))
            if abs(wanted - self.height) > .01:
                self.prepareGeometryChange()
                self.height = wanted
                self.proxy.resize(self.width, wanted)
                self.update()
            controls = self.view._text_box_controls
            if controls is not None and self.view._inline is self:
                controls._set_rect(self.content_rect())
            self.editor.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded if overflow
                                                   else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            if overflow != self.overflow:
                self.overflow = overflow
                self.view.inlineOverflowChanged.emit(overflow)
        finally:
            self._reflowing = False
        self.position_toolbar()

    def position_toolbar(self):
        viewport = self.editor.viewport()
        caret = self.editor.cursorRect().translated(viewport.pos())
        active_line = QRectF(viewport.x(), caret.y(), viewport.width(), caret.height()).intersected(
            QRectF(viewport.geometry()))
        protected = [] if active_line.isEmpty() else [self.proxy.mapRectToScene(active_line)]
        bounds = self.content_rect()
        controls = self.view._text_box_controls
        if controls is not None and self.view._inline is self:
            bounds = controls.sceneBoundingRect()
            protected.extend(controls.mapRectToScene(controls._handle_rect(center, 5))
                             for center in controls.handle_centers().values())
        edit_toolbar = position_text_toolbar(self.view, self.toolbar, bounds, self.content_rect().topLeft(),
                                             protected=protected, sides=('above', 'below', 'right', 'left'))
        if self.selection_toolbar.isVisible():
            anchor = self.proxy.mapToScene(QPointF(caret.bottomLeft()))
            position_text_toolbar(self.view, self.selection_toolbar, bounds, anchor,
                                  protected=protected, other=(edit_toolbar,))

    def set_style(self, size, color):
        self.apply_style({'size': float(size), 'color': tuple(color)})

    def _char_format(self, style):
        fmt = QTextCharFormat()
        if 'font_family' in style:
            fmt.setFontFamilies([style['font_family']])
        if 'size' in style:
            fmt.setProperty(_PDF_SIZE, float(style['size']))
            fmt.setFontPointSize(float(style['size']) * 72. / self.editor.logicalDpiY())
        if 'color' in style:
            fmt.setForeground(QColor.fromRgbF(*style['color']))
        if 'bold' in style:
            fmt.setFontWeight(QFont.Weight.Bold if style['bold'] else QFont.Weight.Normal)
        if 'italic' in style:
            fmt.setFontItalic(bool(style['italic']))
        if 'underline' in style:
            fmt.setFontUnderline(bool(style['underline']))
        if 'strikeout' in style:
            fmt.setFontStrikeOut(bool(style['strikeout']))
        return fmt

    def _format_style(self, fmt):
        families = fmt.fontFamilies()
        size = fmt.property(_PDF_SIZE) or (fmt.fontPointSize() * self.editor.logicalDpiY() / 72.)
        color = fmt.foreground().color() if fmt.hasProperty(QTextFormat.Property.ForegroundBrush) else QColor.fromRgbF(*self.color)
        return dict(font_family=families[0] if families else self.font_family,
                    size=float(size or self.size), color=(color.redF(), color.greenF(), color.blueF()),
                    bold=fmt.fontWeight() >= QFont.Weight.Bold, italic=fmt.fontItalic(),
                    underline=fmt.fontUnderline(), strikeout=fmt.fontStrikeOut())

    def runs(self):
        text = self.editor.toPlainText()
        positions = [0]
        for index, char in enumerate(text):
            if ord(char) > 0xffff:
                positions.append(index)
            positions.append(index + 1)
        result = []
        def append(start, end, style):
            if end <= start:
                return
            if result and result[-1]['end'] == start and result[-1]['style'] == style:
                result[-1]['end'] = end
            else:
                result.append(dict(start=start, end=end, style=style))
        block = self.editor.document().begin()
        while block.isValid():
            iterator = block.begin()
            while not iterator.atEnd():
                fragment = iterator.fragment()
                if fragment.isValid():
                    start = positions[fragment.position()]
                    end = positions[fragment.position() + fragment.length()]
                    append(start, end, self._format_style(fragment.charFormat()))
                iterator += 1
            if block.next().isValid():
                end = positions[block.position() + block.length() - 1]
                append(end, end + 1, self._format_style(block.next().charFormat()))
            block = block.next()
        return result

    def current_style(self):
        cursor = self.editor.textCursor()
        style = self._format_style(self.editor.currentCharFormat())
        mixed = set()
        if cursor.hasSelection():
            text = self.editor.toPlainText()
            lo, hi = (_codepoint_position(text, p) for p in (cursor.selectionStart(), cursor.selectionEnd()))
            selected = [run['style'] for run in self.runs() if run['end'] > lo and run['start'] < hi]
            if selected:
                style = selected[0]
                mixed = {key for key in STYLE_KEYS if any(s[key] != style[key] for s in selected[1:])}
        return {'style': style, 'mixed': mixed}

    def emit_style(self):
        if hasattr(self, 'selection_toolbar'):
            self.view.inlineStyleChanged.emit(self.current_style())

    def apply_style(self, changes):
        changes = {k: v for k, v in changes.items() if k in STYLE_KEYS}
        if 'size' in changes and (not math.isfinite(float(changes['size'])) or float(changes['size']) <= 0):
            raise ValueError('字号必须为正数')
        self.editor.mergeCurrentCharFormat(self._char_format(changes))
        current = self._format_style(self.editor.currentCharFormat())
        self.size, self.color, self.font_family = current['size'], current['color'], current['font_family']
        self.base_style.update(changes)
        self.reflow()
        self.position_toolbar()
        self.emit_style()

    def refresh_display_style(self):
        font = QFont(self.font_family)
        # Scene units are PDF points, but are painted as logical pixels before
        # the view transform. Keep fractional sizes rather than rounding to px.
        point_size = max(1., self.size) * 72. / self.editor.logicalDpiY()
        font.setPointSizeF(point_size)
        font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
        self.editor.setFont(font)
        self.editor.document().setDefaultFont(font)
        rgb = ','.join(str(max(0, min(255, round(v*255)))) for v in self.color)
        self.editor.preview_caret_color = QColor.fromRgbF(*self.color)
        foreground = 'transparent' if self.editor.preview_pending else f'rgb({rgb})'
        selected = 'transparent' if self.editor.preview_pending else '#17376c'
        self.editor.setStyleSheet(
            f'QPlainTextEdit {{font-family:"{self.font_family}"; font-size:{point_size:.8g}pt;'
            f'color:{foreground}; background:transparent; border:0; border-radius:0; padding:0; margin:0;'
            f'selection-background-color:#b9d5ff; selection-color:{selected};}}')
        self.editor.viewport().setAutoFillBackground(False)
        selections = []
        if self.editor.preview_pending:
            selection = QTextEdit.ExtraSelection()
            selection.cursor = self.editor.textCursor()
            selection.cursor.select(QTextCursor.SelectionType.Document)
            selection.format.setForeground(QColor(Qt.GlobalColor.transparent))
            selections.append(selection)
        self.editor.setExtraSelections(selections)

    def set_preview_pending(self, pending, failed=False):
        if self.editor.preview_pending != pending or self.editor.preview_failed != failed:
            self.editor.preview_pending = pending
            self.editor.preview_failed = failed
            self.refresh_display_style()
            self.editor.viewport().update()

class HighlighterStrokeItem(QGraphicsPathItem):
    """Preview the same transparent Multiply ink that is saved in the PDF."""
    def paint(self, painter, option, widget=None):
        painter.save()
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
        super().paint(painter, option, widget)
        painter.restore()


class ScrollBarChinese(QTranslator):
    _labels = dict(zip(
        ('Scroll here', 'Top', 'Bottom', 'Page up', 'Page down', 'Scroll up', 'Scroll down',
         'Left edge', 'Right edge', 'Page left', 'Page right', 'Scroll left', 'Scroll right'),
        ('滚动到此处', '顶部', '底部', '向上翻页', '向下翻页', '向上滚动', '向下滚动',
         '最左端', '最右端', '向左翻页', '向右翻页', '向左滚动', '向右滚动')))

    def isEmpty(self):
        return False

    def translate(self, context, sourceText, disambiguation=None, n=-1):
        return self._labels.get(sourceText) if context == 'QScrollBar' else None


class PageView(QGraphicsView):
    picked = Signal(object)
    imageChoiceRequested = Signal(object)
    textBoxClicked = Signal(object)
    region = Signal(object)
    regionSelected = Signal(object)
    regionAction = Signal(str, object)
    tagLocationAction = Signal(str)
    originalTextBoxTransformed = Signal(object)
    strokeFinished = Signal(object)
    markerRectDrawn = Signal(object)
    inlineCommit = Signal(object)
    inlineCancel = Signal()
    outsideClick = Signal()
    inlineChanged = Signal(str)
    inlineSelectionChanged = Signal(str)
    inlineStyleChanged = Signal(object)
    inlineOverflowChanged = Signal(bool)
    imagePasteRequested = Signal(object)
    imageObjectTransformed = Signal(object)
    imageSelectionCancelled = Signal()
    objectDeleteRequested = Signal()
    selectionAction = Signal(str, object)
    renderFailed = Signal(str)
    renderBusy = Signal(bool)
    renderFinished = Signal()
    originalSelectionChanged = Signal(object)
    originalSelectionAction = Signal(str, object)
    originalEditRequested = Signal(object)
    originalSelectionCancelled = Signal()
    linkActivated = Signal(object)
    pageStepRequested = Signal(int)

    def __init__(self):
        super().__init__()
        application = QApplication.instance()
        if not hasattr(application, '_paperdesk_scrollbar_translation'):
            translator = ScrollBarChinese(application)
            application.installTranslator(translator)
            application._paperdesk_scrollbar_translation = translator
        self.setScene(QGraphicsScene(self))
        self.setBackgroundBrush(QColor(PAPER_DESK_COLOR))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setRenderHints(QPainter.RenderHint.Antialiasing |
                            QPainter.RenderHint.TextAntialiasing |
                            QPainter.RenderHint.SmoothPixmapTransform)
        self.mode = 'select'
        self.start = None
        self.box = None
        self.mark = None
        self._region_item = None
        self._quick_region_item = None
        self._quick_region_bar = None
        self._quick_region_tagged = False
        self._tag_location_items = []
        self._tag_location_bar = None
        self._pan_position = None
        self.link_at = None
        self._link_press = None
        self._link_hover = False
        self.page_rect = QRectF()
        self.fit_mode = True
        self._inline = None
        self._text_box_controls = None
        self._image_controls = None
        self._image_preview = None
        self._image_info = None
        self._original_selection = None
        self._inline_base = None
        self._previous_renderer_raster = None
        self.marker_shape = 'free'
        self._stroke = []
        self._stroke_item = None
        self._stroke_preview_serial = 0
        self._released_stroke_token = None
        self._stroke_previews = {}
        self._render_preview_context = None
        self.highlight_width = 14.0
        self.highlight_color = (1., .84, .08)
        self.setMouseTracking(True)
        self._renderer = None
        self._async_renderer = False
        self._source_generation = 0
        self._render_generation = 0
        self._pending_render_key = None
        self._cancel_render = None
        self.render_busy = False
        self._page_transition_pending = False
        self._page_item = None
        self._page_preview_item = None
        self._page_preview_context = None
        self._raster_item = None
        self._last_render_key = None
        self._last_dpr = self.viewport().devicePixelRatioF()
        self._window_handle = None
        self.render_scale = 0.
        self.render_clip = None
        self.render_count = 0
        self._layout_animation_active = False
        self._turn_direction = 0
        self._turn_animation = QVariantAnimation(self)
        self._turn_animation.setDuration(120)
        self._turn_animation.setStartValue(1.)
        self._turn_animation.setEndValue(0.)
        self._turn_animation.valueChanged.connect(self._invalidate_turn_edge)
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(80)
        self._render_timer.timeout.connect(self.flush_render)
        self._wheel_direction = 0
        self._wheel_kind = None
        self._wheel_distance = 0
        self._wheel_turned = False
        self._wheel_idle = QTimer(self)
        self._wheel_idle.setSingleShot(True)
        self._wheel_idle.setInterval(220)
        self._wheel_idle.timeout.connect(self._reset_wheel_gesture)
        self.horizontalScrollBar().valueChanged.connect(self.schedule_render)
        self.verticalScrollBar().valueChanged.connect(self.schedule_render)

    @staticmethod
    def _as_rect(rect):
        if isinstance(rect, QRectF):
            return QRectF(rect)
        if hasattr(rect, 'x0'):
            return QRectF(rect.x0, rect.y0, rect.width, rect.height)
        return QRectF(rect[0], rect[1], rect[2]-rect[0], rect[3]-rect[1])

    def set_page_source(self, page_rect, renderer, async_renderer=False, *,
                        initial_preview=None, preview_context=None):
        """Display a precise page rectangle and adapt its raster to the screen.

        renderer(scale, clip) receives displayed PDF coordinates, and returns a
        MuPDF Pixmap whose x/y are the actual integer raster origin. With
        async_renderer=True, renderer(scale, clip, done) must submit work and
        return immediately. On the Qt thread, done receives a pixel record
        (samples, width, height, stride, x, y, alpha), a Pixmap, or {'error': str}.
        An optional returned callable cancels work; ordinary request IDs are
        ignored. Changing source clears an editor; refreshing resolution does
        not. Stale callbacks cannot replace the current page or zoom tile.
        """
        previous = self._render_preview_context
        self.clear_page()
        self.page_rect = self._as_rect(page_rect)
        if self.page_rect.isEmpty():
            return
        self._renderer = renderer
        self._async_renderer = bool(async_renderer)
        self._render_preview_context = preview_context
        self._page_transition_pending = True
        self._page_item = self.scene().addRect(self.page_rect, QPen(Qt.PenStyle.NoPen), self.backgroundBrush())
        self._page_item.setZValue(-100)
        self._page_preview_item = self.scene().addPixmap(QPixmap())
        self._page_preview_item.setZValue(-99.5)
        self._page_preview_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._page_preview_item.setShapeMode(QGraphicsPixmapItem.ShapeMode.BoundingRectShape)
        self._page_preview_item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        if initial_preview is not None:
            self.set_page_preview(initial_preview, preview_context=preview_context)
        # Keep the raster scene-owned rather than a clipped child item. Qt's
        # proxy-widget mouse dispatch can still hold scene item references when
        # a host commits a textbox and replaces the page in the same event.
        self._raster_item = self.scene().addPixmap(QPixmap())
        self._raster_item.setZValue(-99)
        self._raster_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._raster_item.setShapeMode(QGraphicsPixmapItem.ShapeMode.BoundingRectShape)
        self._raster_item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.scene().setSceneRect(self.page_rect.adjusted(-30, -34, 30, 30))
        if self.fit_mode:
            self.fit_page()
        self.flush_render()
        if (previous and preview_context and previous[:2] == preview_context[:2]
                and previous[2] != preview_context[2]
                and not getattr(getattr(self, 'continuous', None), 'enabled', False)
                and self.isVisible() and motion_enabled(self)):
            self._turn_direction = 1 if preview_context[2] > previous[2] else -1
            self._turn_animation.start()

    def set_page_preview(self, image, *, preview_context):
        """Install a full-page image underneath viewport tiles for the same source."""
        item = self._page_preview_item
        if item is None or preview_context != self._render_preview_context or image.isNull():
            return
        existing = item.pixmap()
        if (self._page_preview_context == preview_context and not existing.isNull()
                and existing.width() * existing.height() >= image.width() * image.height()):
            return
        image = QPixmap(image)
        image.setDevicePixelRatio(1.)
        item.setPixmap(image)
        item.setPos(self.page_rect.topLeft())
        item.setTransform(QTransform.fromScale(self.page_rect.width() / image.width(),
                                               self.page_rect.height() / image.height()))
        self._page_preview_context = preview_context
        item.show()

    def replace_page_renderer(self, renderer, async_renderer=False, *, preview_context=None):
        """Refresh the same page without clearing its bitmap or editing state.

        The caller must use set_page_source for another page or page geometry.
        This transition retains zoom, scroll, draft, and text selection.
        Region selections are invalidated because the document may have been revised.
        Its former source's delayed callbacks are invalidated immediately.
        """
        if self.page_rect.isEmpty() or self._raster_item is None:
            raise ValueError('No current page renderer to replace')
        self._link_press = None
        self._clear_link_hover()
        self.clear_region_selection()
        self.clear_quick_region()
        self.clear_tag_location()
        if not self.has_inline:
            self._previous_renderer_raster = self._snapshot_raster()
        self._render_timer.stop()
        self._source_generation += 1
        self._cancel_pending_render(notify=False)
        self._renderer = renderer
        self._async_renderer = bool(async_renderer)
        self._last_render_key = None
        self._render_preview_context = preview_context
        if preview_context is not None and preview_context != self._page_preview_context:
            self._page_preview_item.setPixmap(QPixmap())
        self._page_preview_item.setVisible(preview_context is not None)
        # An unrelated refresh (including undo) must not retain optimistic ink.
        for token, preview in list(self._stroke_previews.items()):
            if not self._preview_in_context(preview, preview_context):
                self.discard_stroke_preview(token)
        self.flush_render()

    @staticmethod
    def _preview_in_context(preview, context):
        committed = preview['context']
        return (committed is not None and context is not None
                and committed[0] == context[0] and committed[2] == context[2]
                and committed[1] <= context[1])

    def claim_stroke_preview(self):
        """Claim the current release, synchronously inside strokeFinished."""
        token = self._released_stroke_token
        preview = self._stroke_previews.get(token)
        if preview is None or preview['claimed']:
            return None
        preview['claimed'] = True
        return token

    def commit_stroke_preview(self, token, context):
        """Bind successful PDF mutation (document identity, revision, page).

        Call inside the host mutation, before refresh can deliver a frame.
        This display-only item never changes the document or its undo history.
        """
        preview = self._stroke_previews.get(token)
        if preview is None or not preview['claimed']:
            return False
        if (not isinstance(context, tuple) or len(context) != 3
                or not isinstance(context[1], int) or not isinstance(context[2], int)):
            raise ValueError('Stroke preview requires document/revision/page context')
        preview['context'] = context
        return True

    def discard_stroke_preview(self, token):
        preview = self._stroke_previews.pop(token, None)
        if preview is not None:
            item = preview['item']
            if item.scene() is self.scene():
                self.scene().removeItem(item)

    def clear_stroke_previews(self):
        """Discard display-only ink on undo, failed edits or document changes."""
        for token in list(self._stroke_previews):
            self.discard_stroke_preview(token)

    @property
    def page_transition_pending(self):
        """The new source has no accepted frame yet; host editing must wait."""
        return self._page_transition_pending

    def _snapshot_raster(self):
        if self._raster_item is None:
            return None
        return {
            'bitmap': QPixmap(self._raster_item.pixmap()),
            'scale': self._raster_item.scale(), 'pos': QPointF(self._raster_item.pos()),
            'render_scale': self.render_scale, 'clip': self.render_clip,
            'key': self._last_render_key, 'renderer': self._renderer,
            'async_renderer': self._async_renderer,
        }

    def _restore_raster(self, snapshot):
        if snapshot is None or self._raster_item is None:
            return
        self._render_timer.stop()
        self._source_generation += 1
        self._cancel_pending_render(notify=False)
        self._renderer = snapshot['renderer']
        self._async_renderer = snapshot['async_renderer']
        self._raster_item.setPixmap(snapshot['bitmap'])
        self._raster_item.setScale(snapshot['scale'])
        self._raster_item.setPos(snapshot['pos'])
        self.render_scale = snapshot['render_scale']
        self.render_clip = snapshot['clip']
        self._last_render_key = snapshot['key']
        self._set_render_busy(False)
        self.viewport().update()

    def set_layout_animation_active(self, active):
        """Defer new raster requests until the host's combined layout settles."""
        active = bool(active)
        if active == self._layout_animation_active:
            return
        self._layout_animation_active = active
        if active:
            self._render_timer.stop()
        else:
            self.schedule_render()

    def schedule_render(self, *_):
        if self._renderer is not None and not self._layout_animation_active:
            self._render_timer.start()

    def flush_render(self, force=False):
        """Request the visible tile; retain the editor, caret, and selection.

        Async renderers never rasterize in this method or wait for a worker.
        The previous tile remains visible while this same page is refreshing.
        """
        self._render_timer.stop()
        if self._layout_animation_active or self._renderer is None or self.page_rect.isEmpty():
            return
        transform = self.viewportTransform()
        view_scale = math.hypot(transform.m11(), transform.m12())
        dpr = max(.5, float(self.viewport().devicePixelRatioF()))
        self._last_dpr = dpr
        # Raster at physical display resolution plus modest supersampling.
        # The pixmap itself keeps DPR=1: scene scale handles its PDF geometry.
        target_scale = max(.1, view_scale * dpr * 1.5)
        target_scale = math.ceil(target_scale * 64.) / 64.
        visible = self.mapToScene(self.viewport().rect()).boundingRect()
        margin = 80. / max(.05, view_scale)
        clip = visible.adjusted(-margin, -margin, margin, margin).intersected(self.page_rect)
        if clip.isEmpty():
            return
        # One visible tile avoids allocating an entire huge zoomed page. Cap
        # only the tile's memory, not the underlying PDF or scene geometry.
        area = max(1., clip.width() * clip.height())
        target_scale = min(target_scale, 64., math.sqrt(24_000_000 / area))
        # Align the request outwards to the raster grid for stable tiny scrolls.
        clip = QRectF(QPointF(math.floor(clip.left()*target_scale)/target_scale,
                              math.floor(clip.top()*target_scale)/target_scale),
                      QPointF(math.ceil(clip.right()*target_scale)/target_scale,
                              math.ceil(clip.bottom()*target_scale)/target_scale)).intersected(self.page_rect)
        coords = (clip.left(), clip.top(), clip.right(), clip.bottom())
        key = (round(target_scale, 8), tuple(round(v, 7) for v in coords))
        if not force:
            if key == self._pending_render_key:
                return
            if key == self._last_render_key:
                # A zoom/scroll can return to the tile already displayed while
                # another request is in flight. Invalidate that older request.
                self._cancel_pending_render()
                return
        self._cancel_pending_render(notify=False)
        self._pending_render_key = key
        generation = self._render_generation
        source = self._source_generation
        self._set_render_busy(True)
        view_ref = weakref.ref(self)

        def done(result):
            view = view_ref()
            if view is not None and isValid(view):
                view._accept_render(result, target_scale, coords, key, source, generation)

        try:
            if self._async_renderer:
                cancel = self._renderer(target_scale, coords, done)
                # A renderer is allowed to complete synchronously (e.g. a
                # memory cache hit). Do not attach its cancellation afterward.
                if generation == self._render_generation and self._pending_render_key == key:
                    self._cancel_render = cancel if callable(cancel) else None
            else:
                done(self._renderer(target_scale, coords))
        except Exception as exc:
            done({'error': str(exc)})

    def _set_render_busy(self, busy):
        if self.render_busy != busy:
            self.render_busy = busy
            self.renderBusy.emit(busy)

    def _cancel_pending_render(self, notify=True):
        # Invalidate before cancellation: a cancellation function may itself
        # synchronously deliver its terminal callback.
        self._render_generation += 1
        self._pending_render_key = None
        cancel, self._cancel_render = self._cancel_render, None
        if cancel is not None:
            try:
                cancel()
            except Exception:
                pass
        if notify:
            self._set_render_busy(False)

    def _accept_render(self, pm, scale, coords, key, source, generation):
        if (source != self._source_generation or generation != self._render_generation
                or key != self._pending_render_key or self._raster_item is None):
            return
        self._pending_render_key = None
        self._cancel_render = None
        try:
            if isinstance(pm, Exception):
                raise pm
            if isinstance(pm, dict) and pm.get('error'):
                raise RuntimeError(pm['error'])
            bitmap = pixmap(pm)
            if bitmap.isNull():
                raise ValueError('页面预览为空，请重试。')
            bitmap.setDevicePixelRatio(1.)
            self._raster_item.setPixmap(bitmap)
            self._raster_item.setScale(1. / scale)
            x, y = (pm['x'], pm['y']) if isinstance(pm, dict) else (pm.x, pm.y)
            self._raster_item.setPos(x / scale, y / scale)
            self.render_scale = scale
            self.render_clip = coords
            self.render_count += 1
            self._last_render_key = key
            self._page_transition_pending = False
            self._page_item.setBrush(QBrush(Qt.GlobalColor.white))
            navigation = getattr(self, 'continuous', None)
            context = self._render_preview_context
            if (navigation is not None and context is not None
                    and self._as_rect(coords).contains(self.page_rect)):
                preview = bitmap
                if max(bitmap.width(), bitmap.height()) > MAX_PAGE_PREVIEW_DIMENSION:
                    preview = bitmap.scaled(MAX_PAGE_PREVIEW_DIMENSION, MAX_PAGE_PREVIEW_DIMENSION,
                                            Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation)
                self.set_page_preview(preview, preview_context=context)
                navigation.remember_current(preview, context)
            for token, preview in list(self._stroke_previews.items()):
                if self._preview_in_context(preview, self._render_preview_context):
                    self.discard_stroke_preview(token)
            self.viewport().update()
        except Exception as exc:
            self.clear_stroke_previews()
            self._finish_inline_preview_wait(failed=True)
            self._set_render_busy(False)
            self.renderFailed.emit(str(exc))
            return
        self._finish_inline_preview_wait()
        self._set_render_busy(False)
        self.renderFinished.emit()

    def _finish_inline_preview_wait(self, failed=False):
        if self._inline:
            self._inline.set_preview_pending(False, failed=bool(failed and self._inline_base is not None))

    def closeEvent(self, event):
        # Drop scene-item wrappers before Qt destroys their native scene. This
        # is also necessary for standalone views; a host window should clear
        # its child view when accepting closeEvent, before QApplication exits.
        self.clear_page()
        super().closeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        handle = self.window().windowHandle()
        if handle is not None and handle is not self._window_handle:
            if self._window_handle is not None:
                try:
                    self._window_handle.screenChanged.disconnect(self._on_screen_changed)
                except (RuntimeError, TypeError):
                    pass
            self._window_handle = handle
            handle.screenChanged.connect(self._on_screen_changed)
        self.schedule_render()

    def _on_screen_changed(self, _screen):
        self._position_text_toolbars()
        self.schedule_render()

    def event(self, event):
        if (event.type() == QEvent.Type.ShortcutOverride
                and event.key() == Qt.Key.Key_Escape
                and (getattr(self, 'mode', None) in ('pan', *_REGION_MODES)
                     or getattr(self, '_image_controls', None) or getattr(self, '_tag_location_items', None))):
            event.accept()
            return True
        result = super().event(event)
        if event.type() in (QEvent.Type.DevicePixelRatioChange, QEvent.Type.ScreenChangeInternal):
            if getattr(self, '_inline', None):
                self._inline.refresh_display_style()
            self._position_text_toolbars()
            self.schedule_render()
        return result

    def viewportEvent(self, event):
        # Some platforms deliver a DPR transition only to the backing viewport.
        if event.type() == QEvent.Type.DevicePixelRatioChange:
            self._position_text_toolbars()
            self.schedule_render()
        elif event.type() == QEvent.Type.Leave:
            self._clear_link_hover()
        elif event.type() == QEvent.Type.UngrabMouse:
            self._link_press = None
        return super().viewportEvent(event)

    def drawBackground(self, painter, exposed):
        super().drawBackground(painter, exposed)
        navigation = getattr(self, 'continuous', None)
        pages = (self.page_rect, *navigation.pages.values()) if navigation else (self.page_rect,)
        paint_paper_edges(painter, exposed, pages)
        if self._turn_direction and not (navigation and navigation.enabled):
            progress = self._turn_animation.currentValue()
            if progress and self._turn_band().intersects(exposed):
                unit = 1 / self.transform().m11()
                side = self._turn_direction
                edge = self.page_rect.right() if side > 0 else self.page_rect.left()
                offset = (2 + 5 * progress) * unit
                x = edge + side * offset
                painter.fillRect(QRectF(x, self.page_rect.top() + unit, 1.5 * unit,
                                        self.page_rect.height()), QColor(65, 75, 66, round(85 * progress)))

    def _turn_band(self):
        unit = 1 / self.transform().m11()
        x = self.page_rect.right() if self._turn_direction > 0 else self.page_rect.left() - 10 * unit
        return QRectF(x, self.page_rect.top(), 10 * unit, self.page_rect.height() + 2 * unit)

    def _invalidate_turn_edge(self, value):
        if self._turn_direction:
            self.viewport().update(self.mapFromScene(self._turn_band()).boundingRect().adjusted(-1, -1, 1, 1))
            if value == 0:
                self._turn_direction = 0

    def visible_page_raster(self):
        """Current rendered PDF tile and its displayed page bounds, without overlays."""
        item = self._raster_item
        if (self._last_render_key is None or item is None or not item.isVisible() or self.has_inline
                or (self._render_preview_context is None and not self._page_preview_item.isVisible())):
            return None
        bitmap = item.pixmap()
        return None if bitmap.isNull() else (bitmap, item.sceneBoundingRect())

    def paintEvent(self, event):
        # DPR can change without resize while moving between monitors. Do not
        # render in paintEvent; schedule one debounced raster replacement.
        if abs(self.viewport().devicePixelRatioF() - getattr(self, '_last_dpr', 1.)) > .001:
            self._last_dpr = self.viewport().devicePixelRatioF()
            self.schedule_render()
        super().paintEvent(event)

    @property
    def has_inline(self):
        return self._inline is not None

    @property
    def has_original_selection(self):
        return self._original_selection is not None

    def original_selection_payload(self):
        return self._original_selection.selection_payload() if self._original_selection else None

    def begin_original_selection(self, model, geometry=None, *, actions=None):
        """Select actual PDF glyphs; never replace the bitmap or layout text."""
        if self.page_transition_pending or self.has_inline:
            return None
        self.clear_image_object()
        self.finish_original_selection()
        item = PDFTextSelection(self, model, geometry, actions=actions)
        self._original_selection = item
        view_ref, item_ref = weakref.ref(self), weakref.ref(item)

        def forward(name):
            def deliver(*args):
                view, current = view_ref(), item_ref()
                if (view is not None and isValid(view) and current is not None
                        and view._original_selection is current):
                    getattr(view, name).emit(*args)
            return deliver

        def cancel():
            view, current = view_ref(), item_ref()
            if (view is not None and isValid(view) and current is not None
                    and view._original_selection is current):
                view.finish_original_selection()
                view.originalSelectionCancelled.emit()

        item.selectionChanged.connect(forward('originalSelectionChanged'))
        item.selectionAction.connect(forward('originalSelectionAction'))
        item.editRequested.connect(forward('originalEditRequested'))
        item.cancelRequested.connect(cancel)
        self.scene().addItem(item)
        item.setFocus(Qt.FocusReason.MouseFocusReason)
        return item

    def finish_original_selection(self):
        self.clear_original_text_box()
        item, self._original_selection = self._original_selection, None
        if item is not None:
            self.scene().removeItem(item)
            item.dispose()

    def show_original_text_box(self, bounds, *, keep_aspect=True):
        """Show a geometry preview for a host-validated, persisted object."""
        if self.page_transition_pending:
            return False
        rect = self._as_rect(bounds)
        if self.mode not in ('select', 'text') or self.has_inline or rect.isEmpty() or not self.page_rect.contains(rect):
            return False
        self.finish_original_selection()
        self.clear_image_object()
        controls = TextBoxControls(self, rect, 8, 8, keep_aspect=keep_aspect)
        self._text_box_controls = controls
        self.scene().addItem(controls)

        def finished(target):
            self.originalTextBoxTransformed.emit((target.left(), target.top(), target.right(), target.bottom()))
            if self._text_box_controls is controls:
                controls._set_rect(rect)

        controls.finished.connect(finished)
        return True

    def clear_original_text_box(self):
        if not self.has_inline:
            self._remove_text_box_controls()

    def show_image_object(self, bounds, object_id=None, preview=None):
        """Select a host-validated image. All rects use displayed page points."""
        if self.page_transition_pending:
            return False
        rect = self._as_rect(bounds)
        if self.mode != 'select' or self.has_inline or rect.isEmpty() or not self.page_rect.contains(rect):
            return False
        self.finish_original_selection()
        self.clear_image_object()
        controls = ImageBoxControls(self, rect, 8, 8, keep_aspect=True)
        self._image_controls = controls
        self._image_info = {'id': object_id, 'original_rect': (rect.left(), rect.top(), rect.right(), rect.bottom())}
        self.scene().addItem(controls)
        if preview is not None:
            pm = QPixmap.fromImage(preview) if isinstance(preview, QImage) else QPixmap(preview)
            if not pm.isNull():
                self._image_preview = QGraphicsPixmapItem(pm)
                self._image_preview.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
                self._image_preview.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                self._image_preview.setZValue(19)
                self.scene().addItem(self._image_preview)
                self._position_image_preview(rect)
                controls.changed.connect(self._position_image_preview)

        def finished(target):
            if self._image_controls is not controls:
                return
            self.imageObjectTransformed.emit({**self._image_info,
                'rect': (target.left(), target.top(), target.right(), target.bottom())})
            # The host owns validation/save and normally replaces this frame.
            # If it rejects or does not handle the signal, restore the preview.
            if self._image_controls is controls:
                controls._set_rect(rect)
        controls.finished.connect(finished)
        return True

    def _position_image_preview(self, rect):
        if self._image_preview is not None:
            from PySide6.QtGui import QTransform
            item = self._image_preview
            size = item.boundingRect()
            item.setPos(rect.topLeft())
            item.setTransform(QTransform.fromScale(rect.width() / size.width(), rect.height() / size.height()))

    def clear_image_object(self):
        controls, self._image_controls = self._image_controls, None
        preview, self._image_preview = self._image_preview, None
        self._image_info = None
        if controls is not None:
            controls.cancel_drag()
            self.scene().removeItem(controls)
            controls.deleteLater()
        if preview is not None:
            self.scene().removeItem(preview)

    @property
    def inline_editor(self):
        return self._inline.editor if self._inline else None

    def inline_rect(self):
        if not self._inline:
            return None
        r = self._inline.content_rect()
        return (r.left(), r.top(), r.right(), r.bottom())

    def inline_text(self):
        return self.inline_editor.toPlainText() if self.inline_editor else ''

    def begin_inline(self, rect, text, size=18, color=(0, 0, 0), font_family='Microsoft YaHei', rotation=0,
                     wait_for_render=False, geometry_editable=True, style=None, runs=None, auto_grow=None,
                     preserve_lines=False, page=None):
        if self.page_transition_pending:
            return None
        self.clear_image_object()
        self.finish_original_selection()
        base = (self._previous_renderer_raster or self._snapshot_raster()) if wait_for_render else None
        self.finish_inline()
        self._previous_renderer_raster = None
        if hasattr(rect, 'x0'):
            r = QRectF(rect.x0, rect.y0, rect.width, rect.height)
        elif isinstance(rect, QRectF):
            r = QRectF(rect)
        else:
            r = QRectF(rect[0], rect[1], rect[2]-rect[0], rect[3]-rect[1])
        r = r.normalized().intersected(self.page_rect)
        if r.isEmpty():
            return None
        self._inline_base = base
        self._inline = InlineFrame(self, r, text, size, color, font_family, style=style, runs=runs,
                                   auto_grow=geometry_editable if auto_grow is None else auto_grow,
                                   preserve_lines=preserve_lines, page=page)
        self._inline.set_preview_pending(bool(wait_for_render and self.render_busy))
        self.scene().addItem(self._inline)
        if geometry_editable:
            self._text_box_controls = TextBoxControls(self, self._inline.content_rect(), 35, 20)
            self._text_box_controls.changed.connect(self._inline.set_content_rect)
            self.scene().addItem(self._text_box_controls)
            self._text_box_controls.setVisible(self.mode == 'select')
        self._inline.position_toolbar()
        self._inline.editor.setFocus(Qt.FocusReason.MouseFocusReason)
        self._inline.editor.ensureCursorVisible()
        self._inline.emit_style()
        return self._inline.editor

    def set_inline_style(self, size, color):
        if self._inline:
            self._inline.set_style(size, color)

    def apply_inline_style(self, changes):
        if self._inline:
            self._inline.apply_style(changes)

    def inline_style(self):
        return self._inline.current_style() if self._inline else None

    def inline_runs(self):
        return self._inline.runs() if self._inline else []

    @property
    def inline_overflow(self):
        return bool(self._inline and self._inline.overflow)

    def close_selection_toolbar(self):
        if self._inline:
            self._inline.selection_toolbar.setVisible(False)
        if self._original_selection:
            self._original_selection.toolbar.setVisible(False)

    def request_inline_commit(self):
        if self._inline:
            self.inlineCommit.emit({'text': self.inline_text(), 'rect': self.inline_rect(),
                                    'size': self._inline.size, 'color': self._inline.color,
                                    'style': dict(self._inline.base_style), 'runs': self.inline_runs(),
                                    'overflow': self.inline_overflow})

    def finish_inline(self, restore_base=False):
        """End editing, optionally restoring the pre-edit raster atomically.

        Keeping its original PDF scale/position also works after a zoom. The
        host can then replace the renderer with the newly committed document;
        no blank paragraph is exposed while its next bitmap is in flight.
        """
        frame = self._inline
        self._inline = None
        base, self._inline_base = self._inline_base, None
        if frame:
            self._remove_text_box_controls()
            if restore_base:
                self._restore_raster(base)
            self.scene().removeItem(frame)
            frame.deleteLater()

    def _remove_text_box_controls(self):
        controls, self._text_box_controls = self._text_box_controls, None
        if controls is not None:
            self.scene().removeItem(controls)
            controls.deleteLater()

    def _update_text_box_scale(self):
        if self._image_controls is not None:
            self._image_controls.set_view_scale(self.transform().m11())
        if self._text_box_controls is not None:
            self._text_box_controls.set_view_scale(self.transform().m11())
        self._position_text_toolbars()

    def _position_text_toolbars(self):
        if getattr(self, '_inline', None) is not None:
            self._inline.position_toolbar()
        if getattr(self, '_original_selection', None) is not None:
            self._original_selection.position_toolbar()

    def set_marker_shape(self, shape):
        if shape not in ('free', 'line', 'rect'):
            raise ValueError(f'Unknown marker shape: {shape}')
        if self.mode == 'highlight' and shape != self.marker_shape:
            self.cancel_gesture()
        self.marker_shape = shape

    def set_interaction_mode(self, mode):
        """Switch tools without committing, cancelling, or replacing an edit draft.

        Drafts are suspended outside select and resume when select is restored.
        The host owns draft submission/cancellation and the return from a
        temporary tool to the last basic mode.
        """
        if mode not in ('pan', 'select', *_REGION_MODES, 'text', 'image', 'highlight',
                        'highlight_text', 'note', 'formula', 'formula_region'):
            raise ValueError(f'Unknown canvas interaction mode: {mode}')
        self.cancel_gesture()
        if mode != self.mode:
            self.clear_quick_region()
        if mode != 'select':
            self.finish_original_selection()
            self.clear_image_object()
        self.mode = mode
        self._update_mode_cursor()
        if self._inline is not None:
            # QGraphicsView.setFocus alone leaves its scene's proxy editor as
            # the keyboard/IME target. Disable the frame's interaction (not its
            # contents) while another tool owns the canvas, then restore the
            # same editor/caret when typing resumes. Canvas navigation and host
            # shortcuts still use the normal view event path.
            editing = mode == 'select'
            self._inline.setEnabled(editing)
            if self._text_box_controls is not None:
                self._text_box_controls.setVisible(editing)
            if editing:
                self._inline.editor.setFocus(Qt.FocusReason.OtherFocusReason)
            else:
                self._inline.editor.clearFocus()
                self.scene().clearFocus()
                self.setFocus(Qt.FocusReason.OtherFocusReason)

    def _update_mode_cursor(self):
        self._link_hover = False
        if self.mode == 'pan':
            cursor = (Qt.CursorShape.ClosedHandCursor if self._pan_position is not None
                      else Qt.CursorShape.OpenHandCursor)
        else:
            cursor = Qt.CursorShape.IBeamCursor if self.mode == 'select' else Qt.CursorShape.CrossCursor
        self.setCursor(cursor)
        self.viewport().setCursor(cursor)

    def selected_region(self):
        """Return (x0, y0, x1, y1) in displayed page points, or None.

        The normalized rectangle is clipped to page_rect and includes PDF page
        rotation, exactly like region. It is not in pixels or unrotated PDF
        coordinates; callers can apply page.derotation_matrix once if needed.
        Zoom/DPI refresh retains it; page/document/source replacement clears it.
        """
        if self._region_item is None:
            return None
        r = self._region_item.rect()
        return (r.left(), r.top(), r.right(), r.bottom())

    def clear_region_selection(self):
        """Clear the OCR range/gesture; emit None only if a saved range existed."""
        if self.mode == 'region':
            self.cancel_gesture()
        item, self._region_item = self._region_item, None
        if item is not None:
            self.scene().removeItem(item)
            self.regionSelected.emit(None)

    def clear_quick_region(self):
        if self.mode == 'region_select' and self.start is not None:
            self.cancel_gesture()
        item, self._quick_region_item = self._quick_region_item, None
        self._quick_region_tagged = False
        self._hide_box_action_bar(self._quick_region_bar)
        if item is not None:
            self.scene().removeItem(item)

    def mark_region_tagged(self):
        """Mark the active bounds after the host successfully adds an AI tag."""
        item = self._quick_region_item
        if item is None:
            return
        self._quick_region_tagged = True
        pen = item.pen()
        pen.setStyle(Qt.PenStyle.SolidLine)
        item.setPen(pen)
        item.setBrush(QBrush(QColor(125, 181, 247, 76)))
        self._hide_box_action_bar(self._quick_region_bar)

    def _hide_box_action_bar(self, bar):
        if bar is not None and not bar.isHidden():
            focus = QApplication.focusWidget()
            if focus is not None and bar.isAncestorOf(focus):
                self.setFocus(Qt.FocusReason.OtherFocusReason)
            bar.hide()

    def _box_action_bar(self, definitions, activate):
        bar, _ = selection_action_bar(definitions, activate, definitions=definitions, keyboard=True)
        bar.setParent(self.viewport())
        bar.adjustSize()
        return bar

    def _show_quick_region_actions(self):
        if self._quick_region_bar is None:
            self._quick_region_bar = self._box_action_bar(_REGION_ACTIONS, self._activate_quick_region)
        self._position_quick_region_bar()

    def _position_quick_region_bar(self):
        item = getattr(self, '_quick_region_item', None)
        if item is None or self._quick_region_tagged or self._quick_region_bar is None:
            return
        self._position_box_action_bar(self._quick_region_bar, (item.rect(),))

    def _position_box_action_bar(self, bar, rects):
        viewport = self.viewport().rect().adjusted(2, 2, -2, -2)
        scene_viewport = self.mapToScene(viewport).boundingRect()
        bounds = QRectF()
        for rect in rects:
            bounds = bounds.united(rect.intersected(scene_viewport))
        size = bar.size()
        if bounds.isEmpty() or viewport.width() < size.width() or viewport.height() < size.height():
            self._hide_box_action_bar(bar)
            return
        viewport = QRectF(viewport)
        bounds = QRectF(self.mapFromScene(bounds).boundingRect()).intersected(viewport)
        anchor = QPointF(bounds.right() - size.width(), bounds.bottom() + 5)
        bar.move(selection_toolbar_position(viewport, bounds, anchor, size).toPoint())
        bar.show()
        bar.raise_()

    def _activate_quick_region(self, action):
        item = self._quick_region_item
        if item is None or self._quick_region_tagged:
            return
        r = item.rect()
        bounds = (r.left(), r.top(), r.right(), r.bottom())
        if action != 'agent_tag':
            self.clear_quick_region()
        self.regionAction.emit(action, bounds)

    def show_tag_location(self, display_rects, *, allow_note=True):
        """Highlight and reveal current-page bounds in displayed PDF points."""
        self.clear_tag_location()
        rects = []
        for value in display_rects or ():
            try:
                rect = self._as_rect(value).normalized()
            except (TypeError, ValueError, IndexError):
                continue
            if not all(math.isfinite(v) for v in rect.getCoords()):
                continue
            rect = rect.intersected(self.page_rect)
            if not rect.isEmpty():
                rects.append(rect)
        if not rects:
            return False
        self.clear_quick_region()
        pen = QPen(QColor('#3776db'), 1, Qt.PenStyle.SolidLine)
        pen.setCosmetic(True)
        brush = QBrush(QColor(125, 181, 247, 76))
        bounds = QRectF()
        for rect in rects:
            item = self.scene().addRect(rect, pen, brush)
            item.setZValue(7)
            item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            self._tag_location_items.append(item)
            bounds = bounds.united(rect)
        if self._tag_location_bar is None:
            self._tag_location_bar = self._box_action_bar(_TAG_LOCATION_ACTIONS, self._activate_tag_location)
        bar = self._tag_location_bar
        note = next(button for button in bar.findChildren(QPushButton)
                    if button.property('selectionAction') == 'note')
        note.setVisible(allow_note)
        bar.adjustSize()
        target = bounds.center()
        visible = self.mapToScene(self.viewport().rect()).boundingRect()
        if bounds.width() > visible.width() or bounds.height() > visible.height():
            if len(rects) == 1:
                # Keep the beginning and outline visible without changing the reader's zoom.
                margin = 12 / self.transform().m11()
                if bounds.width() > visible.width():
                    target.setX(bounds.left() + max(0, visible.width() / 2 - margin))
                if bounds.height() > visible.height():
                    target.setY(bounds.top() + max(0, visible.height() / 2 - margin))
            elif not any(rect.contains(target) for rect in rects):
                # An oversized set of disjoint line ranges can have an empty center.
                target = min((rect.center() for rect in rects), key=lambda point: (point - target).manhattanLength())
        self.centerOn(target)
        navigation = getattr(self, 'continuous', None)
        if navigation is not None and navigation.enabled:
            navigation.timer.stop()
        self._position_tag_location_bar()
        return True

    def clear_tag_location(self):
        """Remove the current page's tag highlight and toolbar."""
        if not self._tag_location_items:
            return
        items, self._tag_location_items = self._tag_location_items, []
        bar = self._tag_location_bar
        for button in bar.findChildren(QPushButton):
            button.setDown(False)
        self._hide_box_action_bar(bar)
        for item in items:
            self.scene().removeItem(item)

    def _position_tag_location_bar(self):
        if getattr(self, '_tag_location_items', None):
            self._position_box_action_bar(self._tag_location_bar, (item.rect() for item in self._tag_location_items))

    def _activate_tag_location(self, action):
        if self._tag_location_items and self._tag_location_bar.isVisible():
            self.tagLocationAction.emit(action)

    def cancel_gesture(self):
        """Cancel an unfinished rubber band or pen stroke, retaining the draft."""
        box, stroke = self.box, self._stroke_item
        self.box = self._stroke_item = None
        self.start = None
        self._pan_position = None
        self._link_press = None
        self._stroke = []
        if self._text_box_controls is not None:
            self._text_box_controls.cancel_drag()
        if self._image_controls is not None:
            self._image_controls.cancel_drag()
        for item in (box, stroke):
            if item is not None:
                self.scene().removeItem(item)
        self._update_mode_cursor()
        self.viewport().update()

    def keyPressEvent(self, event):
        if self.page_transition_pending and event.matches(QKeySequence.StandardKey.Paste):
            event.accept()
            return
        if (event.key() == Qt.Key.Key_Delete and event.modifiers() in
                (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier)
                and not self.has_inline and not self.has_original_selection):
            controls = self._text_box_controls if self.mode == 'text' else self._image_controls
            if controls is not None and controls.isVisible():
                if (not event.isAutoRepeat() and not self.page_transition_pending
                        and self.start is None and self.scene().mouseGrabberItem() is None):
                    self.objectDeleteRequested.emit()
                event.accept()
                return
        if event.key() == Qt.Key.Key_Escape and self._image_controls is not None:
            if self._image_controls._gesture is not None:
                self._image_controls.cancel_drag()
            else:
                self.clear_image_object()
                self.imageSelectionCancelled.emit()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape and self._tag_location_items:
            self.clear_tag_location()
            event.accept()
            return
        if event.matches(QKeySequence.StandardKey.Paste) and not self.has_inline and not self.page_rect.isEmpty():
            mime = QApplication.clipboard().mimeData()
            if mime is not None and mime.hasImage():
                data = mime.imageData()
                image = data.toImage() if isinstance(data, QPixmap) else data
                if isinstance(image, QImage) and not image.isNull():
                    self.imagePasteRequested.emit(image.copy())
                    event.accept()
                    return
        if (event.key() == Qt.Key.Key_Escape and self.mode == 'highlight'
                and (self._stroke_item is not None or self.start is not None)):
            self.cancel_gesture()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape and self.mode in ('pan', *_REGION_MODES):
            self.cancel_gesture()
            self.clear_region_selection()
            self.clear_quick_region()
            event.accept()
            return
        super().keyPressEvent(event)

    def show_page(self, pm, scale):
        # Compatibility for callers holding a single pre-rendered bitmap. The
        # application's live PDF path uses set_page_source instead.
        self.clear_page()
        item = self.scene().addPixmap(pixmap(pm))
        item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        item.setScale(1 / scale)
        self.page_rect = item.sceneBoundingRect()
        self.scene().setSceneRect(self.page_rect.adjusted(-30, -34, 30, 30))
        if self.fit_mode:
            self.fit_page()

    def clear_page(self):
        self._turn_animation.stop()
        self._invalidate_turn_edge(0)
        if getattr(self, 'continuous', None):
            self.continuous.clear()
        self.cancel_gesture()
        self.clear_stroke_previews()
        self._render_preview_context = None
        self._page_preview_context = None
        self.clear_image_object()
        self.clear_region_selection()
        self.clear_quick_region()
        self.clear_tag_location()
        self._render_timer.stop()
        self._source_generation += 1
        self._cancel_pending_render()
        self._renderer = None
        self._async_renderer = False
        self._last_render_key = None
        self.finish_original_selection()
        self.finish_inline()
        self._previous_renderer_raster = None
        # Release wrappers before the scene destroys the native items. Retaining
        # raster/overlay wrappers across clear() can re-enter Shiboken cleanup
        # during a proxy-widget mouse event (outside-click textbox commit).
        self._page_item = self._page_preview_item = self._raster_item = None
        self.box = self.mark = self._stroke_item = None
        self.scene().clear()
        self._page_transition_pending = False
        self.render_scale = 0.
        self.render_clip = None
        self.start = None
        self._stroke = []
        self.page_rect = QRectF()

    def fit_page(self, *, clear_quick=True):
        self.fit_mode = True
        if getattr(self, '_fitting', False):
            return
        if clear_quick:
            self.clear_quick_region()
        self._fitting = True
        try:
            # AsNeeded scrollbars can repeatedly change the viewport size from
            # inside fitInView/resizeEvent, flooding Qt's event queue. Fit mode
            # has no scrolling: keep both policies fixed before measuring it.
            self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            continuous = getattr(self, 'continuous', None)
            multi = continuous and continuous.enabled
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn if multi else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            viewport = self.viewport()
            if (not self.page_rect.isEmpty() and viewport.width() > 4
                    and viewport.height() > 4):
                # Fit the actual scene including its page margins. Fitting a
                # smaller rectangle leaves overflow at near-matching aspects.
                target = self.page_rect.adjusted(-30,-34,30,30) if multi else self.sceneRect()
                self.fitInView(target, Qt.AspectRatioMode.KeepAspectRatio)
        finally:
            self._fitting = False
        self._update_text_box_scale()
        self._position_quick_region_bar()
        self._position_tag_location_bar()
        self.schedule_render()

    def zoom(self, factor):
        self.fit_mode = False
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        current = self.transform().m11()
        if .1 <= current * factor <= 8:
            if factor != 1:
                self.clear_quick_region()
            self.scale(factor, factor)
            if getattr(self, 'continuous', None) and self.continuous.enabled:
                self.continuous.update_bounds()
            self._update_text_box_scale()
            self.schedule_render()

    def scroll_to_page_edge(self, direction):
        """Position a successfully selected page, preserving its current zoom.

        The host validates page bounds and changes the source first. Previous
        pages (-1) open at the bottom, next pages (+1) open at the top.
        """
        if direction not in (-1, 1):
            raise ValueError('Page direction must be -1 or 1')
        generation = self._source_generation

        def position():
            if generation != self._source_generation or self.page_rect.isEmpty():
                return
            bar = self.verticalScrollBar()
            bar.setValue(bar.maximum() if direction < 0 else bar.minimum())
            self.schedule_render()

        position()
        # Scrollbar ranges can settle after queued viewport layout events.
        QTimer.singleShot(0, self, position)

    def _reset_wheel_gesture(self):
        self._wheel_idle.stop()
        self._wheel_direction = 0
        self._wheel_kind = None
        self._wheel_distance = 0
        self._wheel_turned = False

    def _prepare_wheel_gesture(self, direction, kind, *, fresh=False, phased=False):
        kind = (kind, phased)
        if fresh or direction != self._wheel_direction or kind != self._wheel_kind:
            self._reset_wheel_gesture()
            self._wheel_direction = direction
            self._wheel_kind = kind
        if not phased:
            self._wheel_idle.start()

    def wheelEvent(self, event):
        phase = event.phase()
        if phase in (Qt.ScrollPhase.ScrollBegin, Qt.ScrollPhase.ScrollEnd):
            self._reset_wheel_gesture()
        if phase == Qt.ScrollPhase.ScrollEnd:
            event.accept()
            return
        modifiers = event.modifiers()
        pixel = event.pixelDelta()
        delta = pixel if not pixel.isNull() else event.angleDelta()
        if delta.isNull():
            event.accept()
            return
        if modifiers & (Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier):
            self._reset_wheel_gesture()
            super().wheelEvent(event)
            return
        if (event.buttons() != Qt.MouseButton.NoButton or self.start is not None
                or self._pan_position is not None or self._stroke_item is not None
                or self.scene().mouseGrabberItem() is not None):
            self._reset_wheel_gesture()
            event.accept()
            return
        if (modifiers & Qt.KeyboardModifier.ShiftModifier
                or abs(delta.x()) >= abs(delta.y())):
            self._reset_wheel_gesture()
            if not pixel.isNull():
                bar = self.horizontalScrollBar()
                distance = pixel.y() if modifiers & Qt.KeyboardModifier.ShiftModifier else pixel.x()
                bar.setValue(bar.value() - distance)
                event.accept()
            else:
                super().wheelEvent(event)
            return
        if self.page_rect.isEmpty() or not delta.y():
            self._reset_wheel_gesture()
            event.accept()
            return
        direction = -1 if delta.y() > 0 else 1
        if modifiers & Qt.KeyboardModifier.ControlModifier:
            kind = 'zoom-angle' if pixel.isNull() else 'zoom-pixel'
            self._prepare_wheel_gesture(direction, kind, phased=phase != Qt.ScrollPhase.NoScrollPhase)
            self._wheel_distance += abs(delta.y())
            threshold = 120 if pixel.isNull() else 60
            steps = min(4, self._wheel_distance // threshold)
            if steps:
                self._wheel_distance %= threshold
                self.zoom(1.25 ** (-direction * steps))
            event.accept()
            return
        if getattr(self, 'continuous', None) and self.continuous.enabled:
            if self.continuous.safe():
                if pixel.isNull():
                    super().wheelEvent(event)
                else:
                    bar = self.verticalScrollBar()
                    bar.setValue(bar.value()-pixel.y())
            event.accept()
            return
        if self.has_inline:
            self._reset_wheel_gesture()
            super().wheelEvent(event)
            return
        detent = pixel.isNull() and phase == Qt.ScrollPhase.NoScrollPhase and abs(delta.y()) >= 120
        self._prepare_wheel_gesture(direction, 'angle' if pixel.isNull() else 'pixel',
                                    fresh=detent, phased=phase != Qt.ScrollPhase.NoScrollPhase)
        if self._wheel_turned:
            event.accept()
            return
        bar = self.verticalScrollBar()
        at_edge = bar.value() == (bar.minimum() if direction < 0 else bar.maximum())
        if not at_edge:
            self._wheel_distance = 0
            if pixel.isNull():
                super().wheelEvent(event)
            else:
                bar.setValue(bar.value() - pixel.y())
                event.accept()
            return
        if phase == Qt.ScrollPhase.ScrollMomentum:
            event.accept()
            return
        self._wheel_distance += abs(delta.y())
        threshold = 60 if not pixel.isNull() else 120
        if self._wheel_distance >= threshold:
            # Latch before emitting: the host may replace the page synchronously.
            self._wheel_turned = True
            self._wheel_distance = 0
            self.pageStepRequested.emit(direction)
        event.accept()

    def scrollContentsBy(self, dx, dy):
        super().scrollContentsBy(dx, dy)
        self._position_text_toolbars()
        self._position_quick_region_bar()
        self._position_tag_location_bar()

    def resizeEvent(self, event):
        navigation = getattr(self, 'continuous', None)
        continuous = navigation is not None and navigation.enabled and bool(navigation.pages)
        anchor = None
        if continuous and not self.fit_mode and event.oldSize().isValid():
            old_size = event.oldSize()
            anchor = self.mapToScene(old_size.width() // 2, old_size.height() // 2)
        super().resizeEvent(event)
        if self.fit_mode:
            self.fit_page(clear_quick=False)
        else:
            self.schedule_render()
            self._position_text_toolbars()
            self._position_quick_region_bar()
            self._position_tag_location_bar()
        if continuous:
            navigation.update_bounds()
            if self.fit_mode:
                self.centerOn(self.page_rect.center())
            elif anchor is not None:
                self.centerOn(anchor)
            # Resizing can move the scrollbar without any user navigation.
            navigation.timer.stop()

    def select_rect(self, rect):
        if self.mark:
            self.scene().removeItem(self.mark)
        if hasattr(rect, 'x0'):
            r = QRectF(rect.x0, rect.y0, rect.width, rect.height)
        else:
            r = QRectF(rect[0], rect[1], rect[2]-rect[0], rect[3]-rect[1])
        self.mark = self.scene().addRect(r, QPen(QColor('#3975de'), 1.2), QBrush(QColor(58, 118, 225, 25)))
        self.mark.setZValue(4)

    def _inside_inline(self, point):
        if not self._inline:
            return False
        if self._inline.sceneBoundingRect().contains(point):
            return True
        for item in self.scene().items(point):
            while item:
                if item is self._inline:
                    return True
                item = item.parentItem()
        return False

    def _forward_inline_line_start(self, event, point, handler):
        frame = self._inline
        if self.mode != 'select' or not frame or event.button() != Qt.MouseButton.LeftButton:
            return False
        left = self.viewportTransform().map(QPointF(frame.content_rect().left(), point.y())).x()
        if not left - 6 <= event.position().x() < left:
            return False
        for toolbar in (frame.toolbar, frame.selection_toolbar):
            if toolbar.isVisible() and toolbar.sceneBoundingRect().contains(point):
                return False
        editor = frame.editor
        viewport = editor.viewport()
        y = viewport.mapFrom(editor, QPoint(0, round(frame.proxy.mapFromScene(point).y()))).y()
        if not 0 <= y < viewport.height():
            return False
        caret = editor.cursorRect(editor.cursorForPosition(QPoint(0, y)))
        if not caret.top() <= y <= caret.bottom():
            return False
        # Qt must receive the press on the editor to retain its native mouse
        # grab, Shift selection, and subsequent real drag/release events.
        inside = QPointF(math.ceil(left), event.position().y())
        delta = inside - event.position()
        mapped = QMouseEvent(event.type(), inside, event.scenePosition() + delta,
                             event.globalPosition() + delta, event.button(), event.buttons(),
                             event.modifiers(), event.pointingDevice())
        handler(mapped)
        event.accept()
        return True

    def _inside_original_selection(self, point):
        if not self._original_selection:
            return False
        selection = self._original_selection
        xy = (point.x(), point.y())
        if selection.model is selection.origin and selection.model.contains(xy, include_line_starts=False):
            if selection.geometry is None or selection.geometry.paragraph_at(xy) is selection.origin:
                return True
        for item in self.scene().items(point):
            # The paragraph's bounding box can overlap another block or a
            # column gap. Only its real glyph lines and toolbar own the click.
            if item is self._original_selection:
                continue
            while item:
                if item is self._original_selection:
                    return True
                item = item.parentItem()
        return False

    def _text_toolbar_at(self, point):
        if self._inline is not None:
            toolbars = (self._inline.toolbar, self._inline.selection_toolbar)
        elif self._original_selection is not None:
            toolbars = (self._original_selection.toolbar,)
        else:
            return False
        return any(toolbar.isVisible() and toolbar.isEnabled() and toolbar.contains(toolbar.mapFromScene(point))
                   for toolbar in toolbars)

    def _reading_link_at(self, point):
        if (self.link_at is None or self.mode not in ('select', 'pan') or self.has_inline
                or self.page_transition_pending or not self.page_rect.contains(point)):
            return None
        protected = (self._text_box_controls, self._image_controls, self.mark, self._region_item,
                     self._quick_region_item, *self._tag_location_items)
        if any(item is not None and item.isVisible() and item.contains(item.mapFromScene(point))
               for item in protected) or self._text_toolbar_at(point):
            return None
        position = self.mapFromScene(point)
        if any(bar is not None and bar.isVisible() and bar.geometry().contains(position)
               for bar in (self._quick_region_bar, self._tag_location_bar)):
            return None
        return self.link_at(point)

    def _clear_link_hover(self):
        if getattr(self, '_link_hover', False):
            self._link_hover = False
            self.viewport().setCursor(self.cursor())

    def _resume_link_drag(self, event):
        press, _, generation = self._link_press
        if (event.position() - press.position()).manhattanLength() < QApplication.startDragDistance():
            return False
        self._link_press = None
        self._clear_link_hover()
        if generation == self._source_generation:
            # Replay the original press only when Qt's drag threshold is met.
            # The text caret / pan origin must use the original pointer position.
            self._page_press(press, allow_link=False)
        return True

    def _clamp(self, point):
        return QPointF(min(max(point.x(), self.page_rect.left()), self.page_rect.right()),
                       min(max(point.y(), self.page_rect.top()), self.page_rect.bottom()))

    def _append_stroke(self, point):
        endpoint = (point.x(), point.y())
        if self.marker_shape == 'line' and self._stroke:
            self._stroke[1:] = [endpoint] if math.dist(self._stroke[0], endpoint) >= .7 else []
        elif not self._stroke or math.dist(self._stroke[-1], endpoint) >= .7:
            self._stroke.append(endpoint)
        path = QPainterPath(QPointF(*self._stroke[0]))
        for p in self._stroke[1:]:
            path.lineTo(*p)
        if len(self._stroke) == 1:
            path.lineTo(point.x()+.1, point.y())
        self._stroke_item.setPath(path)

    def contextMenuEvent(self, event):
        point = self.mapToScene(event.pos())
        if (self.mode == 'select' and not self.has_inline and not self.page_transition_pending
                and self.page_rect.contains(point)):
            self.imageChoiceRequested.emit((point.x(), point.y()))
            event.accept()
            return
        super().contextMenuEvent(event)

    def mousePressEvent(self, event):
        self._link_press = None
        self._page_press(event, allow_link=True)

    def _page_press(self, event, *, allow_link):
        p = self.mapToScene(event.position().toPoint())
        if self.mode == 'region_select' and event.button() == Qt.MouseButton.LeftButton:
            self.clear_quick_region()
            self.clear_tag_location()
        # A page-sized image has its resize handles in the inter-page margin.
        # Give the active controls the press before navigating to another page.
        if (not self.page_transition_pending and event.button() == Qt.MouseButton.LeftButton
                and self.mode in ('select', 'text')
                and any(c is not None and c.isVisible() and c.contains(p)
                        for c in (self._text_box_controls, self._image_controls))):
            super().mousePressEvent(event)
            return
        if event.button() == Qt.MouseButton.LeftButton:
            # Deselect before links, page navigation, or a hit on new content.
            # The host may still have a pending target even without scene handles.
            self.clear_image_object()
            self.imageSelectionCancelled.emit()
        if getattr(self, 'continuous', None) and self.continuous.enabled:
            if not self.page_rect.contains(p):
                if (not self.page_transition_pending and event.button() == Qt.MouseButton.LeftButton
                        and self._text_toolbar_at(p)):
                    # A toolbar can occupy the viewport margin beside the active page.
                    super().mousePressEvent(event)
                else:
                    self.continuous.activate(p, clicked=True)
                    event.accept()
                return
        if self.page_transition_pending:
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and not self.page_rect.isEmpty():
            if allow_link and event.modifiers() == Qt.KeyboardModifier.NoModifier:
                link = self._reading_link_at(p)
                if link is not None:
                    self._link_press = (event.clone(), link.copy(), self._source_generation)
                    event.accept()
                    return
            if self.mode in ('pan', *_REGION_MODES):
                # These modes must never reach text items or outsideClick, even
                # if a host has not yet resolved its inline draft.
                self.setFocus(Qt.FocusReason.MouseFocusReason)
                if self.mode == 'pan':
                    self._pan_position = event.position().toPoint()
                    self._update_mode_cursor()
                elif self.page_rect.contains(p):
                    if self.mode == 'region':
                        self.clear_region_selection()
                    self.start = p
                    pen = QPen(QColor('#3776db'), 1, Qt.PenStyle.DashLine)
                    pen.setCosmetic(True)
                    self.box = self.scene().addRect(QRectF(p, p), pen,
                                                   QBrush(QColor(50, 110, 210, 35)))
                    self.box.setZValue(7)
                    self.box.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                event.accept()
                return
            if self.mode != 'text':
                self.clear_original_text_box()
            if self.has_original_selection:
                if self.mode == 'select' and self._inside_original_selection(p):
                    super().mousePressEvent(event)
                    return
                self.finish_original_selection()
            if self.has_inline:
                if self._forward_inline_line_start(event, p, super().mousePressEvent):
                    return
                if self._inside_inline(p):
                    super().mousePressEvent(event)
                    return
                self.outsideClick.emit()
                if self.has_inline:
                    event.accept()
                    return
            if self.page_rect.contains(p):
                if self.mode == 'select':
                    self.picked.emit((p.x(), p.y()))
                    # The host may synchronously create an editor on this exact
                    # press. Forward it to Qt instead of swallowing the click.
                    if self.has_inline or self.has_original_selection or self._image_controls is not None:
                        super().mousePressEvent(event)
                    else:
                        event.accept()
                elif self.mode == 'highlight':
                    color = QColor.fromRgbF(*self.highlight_color, .35)
                    if self.marker_shape == 'rect':
                        self.start = p
                        self.box = self.scene().addRect(QRectF(p, p), QPen(Qt.PenStyle.NoPen), QBrush(color))
                        self.box.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                        self.box.setZValue(6)
                    else:
                        self._stroke = []
                        pen = QPen(color, self.highlight_width, Qt.PenStyle.SolidLine,
                                   Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.RoundJoin)
                        self._stroke_item = HighlighterStrokeItem()
                        self._stroke_item.setPen(pen)
                        self.scene().addItem(self._stroke_item)
                        self._stroke_item.setZValue(6)
                        self._append_stroke(p)
                    event.accept()
                else:
                    self.start = p
                    self.box = self.scene().addRect(QRectF(p, p), QPen(QColor('#3776db'), 1), QBrush(QColor(50, 110, 210, 35)))
                    event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.page_transition_pending:
            event.accept()
            return
        if self._link_press is not None:
            if not event.buttons() & Qt.MouseButton.LeftButton:
                self._link_press = None
            elif not self._resume_link_drag(event):
                event.accept()
                return
        if self._pan_position is not None:
            position = event.position().toPoint()
            delta = position - self._pan_position
            self._pan_position = position
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            event.accept()
            return
        if self._stroke_item is not None:
            self._append_stroke(self._clamp(self.mapToScene(event.position().toPoint())))
            event.accept()
            return
        if self.start is not None:
            p = self.mapToScene(event.position().toPoint())
            self.box.setRect(QRectF(self.start, p).normalized().intersected(self.page_rect))
            event.accept()
            return
        point = self.mapToScene(event.position().toPoint())
        hover_link = not event.buttons() and self._reading_link_at(point) is not None
        if not hover_link:
            self._clear_link_hover()
        super().mouseMoveEvent(event)
        if hover_link:
            self._link_hover = True
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event):
        if self.page_transition_pending:
            self._link_press = None
            event.accept()
            return
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        if self._link_press is not None and not self._resume_link_drag(event):
            _, link, generation = self._link_press
            self._link_press = None
            point = self.mapToScene(event.position().toPoint())
            if (generation == self._source_generation
                    and event.modifiers() == Qt.KeyboardModifier.NoModifier
                    and self._reading_link_at(point) == link):
                self.linkActivated.emit(point)
            else:
                self._clear_link_hover()
            event.accept()
            return
        if self._pan_position is not None:
            self._pan_position = None
            self._update_mode_cursor()
            if getattr(self, 'continuous', None) and self.continuous.enabled:
                self.continuous.scrolled()
            event.accept()
            return
        if self._stroke_item is not None:
            self._append_stroke(self._clamp(self.mapToScene(event.position().toPoint())))
            points = self._stroke[:]
            item = self._stroke_item
            self._stroke_item = None
            self._stroke = []
            if self.marker_shape == 'line' and len(points) < 2:
                self.scene().removeItem(item)
                event.accept()
                return
            item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            self._stroke_preview_serial += 1
            token = self._stroke_preview_serial
            self._stroke_previews[token] = {'item': item, 'claimed': False, 'context': None}
            previous_token, self._released_stroke_token = self._released_stroke_token, token
            try:
                self.strokeFinished.emit(points)
            finally:
                self._released_stroke_token = previous_token
                preview = self._stroke_previews.get(token)
                if preview is not None and preview['context'] is None:
                    self.discard_stroke_preview(token)
            event.accept()
            return
        if self.start is not None:
            if self.mode == 'highlight':
                end = self._clamp(self.mapToScene(event.position().toPoint()))
                rect = QRectF(self.start, end).normalized()
                moved = (event.position().toPoint() - self.mapFromScene(self.start)).manhattanLength()
                self.scene().removeItem(self.box)
                self.box = self.start = None
                if min(rect.width(), rect.height()) >= 1 and moved >= QApplication.startDragDistance():
                    self.markerRectDrawn.emit(rect.getCoords())
                event.accept()
                return
            if self.mode in _REGION_MODES:
                end = self._clamp(self.mapToScene(event.position().toPoint()))
                r = QRectF(self.start, end).normalized().intersected(self.page_rect)
                drag_distance = (event.position().toPoint() - self.mapFromScene(self.start)).manhattanLength()
                item, self.box = self.box, None
                self.start = None
                if not r.isEmpty() and (self.mode == 'region' or drag_distance >= QApplication.startDragDistance()):
                    item.setRect(r)
                    if self.mode == 'region':
                        self._region_item = item
                        self.regionSelected.emit(self.selected_region())
                    else:
                        item.setBrush(QBrush(Qt.BrushStyle.NoBrush))
                        self._quick_region_item = item
                        self._show_quick_region_actions()
                else:
                    self.scene().removeItem(item)
                event.accept()
                return
            start = self.start
            click_text = (self.mode == 'text' and
                          (event.position().toPoint() - self.mapFromScene(start)).manhattanLength()
                          < QApplication.startDragDistance())
            r = self.box.rect()
            self.scene().removeItem(self.box)
            self.box = self.start = None
            bounds = (r.left(), r.top(), r.right(), r.bottom())
            if click_text:
                self.textBoxClicked.emit((start.x(), start.y()))
            else:
                self.region.emit(bounds)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        self._link_press = None
        if self.mode in ('pan', *_REGION_MODES):
            self._page_press(event, allow_link=False)
            return
        if self._forward_inline_line_start(event, self.mapToScene(event.position().toPoint()),
                                           super().mouseDoubleClickEvent):
            return
        # Native QTextEdit double-click selects a word; do not pick a PDF block.
        if self.has_inline or self.has_original_selection:
            super().mouseDoubleClickEvent(event)
        else:
            self._page_press(event, allow_link=False)
            if self.has_original_selection:
                super().mouseDoubleClickEvent(event)
