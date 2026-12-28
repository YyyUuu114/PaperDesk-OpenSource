"""Caret and selection over original PDF glyphs, without laying out any text."""
from __future__ import annotations

import weakref
from bisect import bisect_left, bisect_right

from PySide6.QtCore import Qt, Signal, QObject, QRectF, QPointF, QSize, QSizeF, QTimer, QEvent
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QBrush, QPolygonF, QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QGraphicsObject, QGraphicsProxyWidget, QGraphicsItem,
    QWidget, QHBoxLayout, QLabel, QPushButton,
)
from ribbon_controls import paint_flat_menu, paint_popup_surface
from ribbon_icons import RibbonIconEngine, ribbon_icon


_ACTIONS = {
    'highlight': ('', '荧光笔', 'marker'),
    'copy': ('', '复制', 'copy'),
    'formula': ('', '转为公式', 'formula'),
    'ai_translate': ('', 'AI 释义', 'ai'),
    'agent_tag': ('', '添加到 AI 对话', 'agent_tag'),
    'text_box': ('', '文本框', 'edit_text'),
}


class _AgentTagIcon(RibbonIconEngine):
    def clone(self):
        return _AgentTagIcon(self.name)

    def paint(self, painter, rect, mode, state):
        side = min(rect.width(), rect.height())
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(rect.x() + (rect.width() - side) / 2,
                          rect.y() + (rect.height() - side) / 2)
        painter.scale(side / 24, side / 24)
        color = '#8a8e89' if mode == QIcon.Mode.Disabled else '#414b49'
        painter.setPen(QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        bubble = QPainterPath(QPointF(6, 3))
        bubble.lineTo(18, 3)
        bubble.quadTo(21, 3, 21, 6)
        bubble.lineTo(21, 14)
        bubble.quadTo(21, 17, 18, 17)
        bubble.lineTo(11, 17)
        bubble.lineTo(6, 21)
        bubble.lineTo(6, 17)
        bubble.quadTo(3, 17, 3, 14)
        bubble.lineTo(3, 6)
        bubble.quadTo(3, 3, 6, 3)
        bubble.closeSubpath()
        painter.drawPath(bubble)
        painter.drawLine(QPointF(8.5, 10), QPointF(15.5, 10))
        painter.drawLine(QPointF(12, 6.5), QPointF(12, 13.5))
        painter.restore()


_HOVER_DELAY_MS = 800
_HOVER_CANCEL_EVENTS = (QEvent.Type.KeyPress, QEvent.Type.ShortcutOverride,
                        QEvent.Type.MouseButtonPress, QEvent.Type.Wheel, QEvent.Type.WindowDeactivate)
_TOOLBAR_GAP = 9
_TOOLBAR_SIDES = ('below', 'above', 'right', 'left')
_OPPOSITE_SIDE = dict(below='above', above='below', right='left', left='right')


class _SelectionTag(QLabel):
    def paintEvent(self, event):
        with QPainter(self) as painter:
            paint_popup_surface(painter, self.rect(), colors=('#414b49', '#414b49'))
        super().paintEvent(event)


class _SelectionHoverLabel(QObject):
    def __init__(self, bar, buttons):
        super().__init__(bar)
        self.bar = bar
        self.buttons = set(buttons)
        self.button = None
        self.label = None
        self.placement = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(_HOVER_DELAY_MS)
        self.timer.timeout.connect(self._show)
        for button in self.buttons:
            button.setMouseTracking(True)
            button.installEventFilter(self)

    def eventFilter(self, obj, event):
        kind = event.type()
        # Zoom can keep the pointer over the same button even though its
        # placement changed. A subsequent move should arm the label again.
        hovering = (kind == QEvent.Type.Enter or
                    kind == QEvent.Type.MouseMove and event.buttons() == Qt.MouseButton.NoButton)
        if hovering and obj in self.buttons and obj.isEnabled() and obj is not self.button:
            self._cancel()
            self.button = obj
            QApplication.instance().installEventFilter(self)
            self.timer.start()
        elif self.button is not None and (kind in _HOVER_CANCEL_EVENTS
                or (kind == QEvent.Type.Leave and obj is self.button)
                or (kind == QEvent.Type.Hide and obj in (self.button, self.bar))):
            self._cancel()
        return False

    def _cancel(self):
        if self.button is not None:
            self.button = None
            QApplication.instance().removeEventFilter(self)
        self.timer.stop()
        label, self.label = self.label, None
        if label is not None:
            label.hide()
            label.deleteLater()

    def set_placement(self, placement):
        if placement != self.placement:
            self._cancel()
            self.placement = placement

    def _show(self):
        button = self.button
        proxy = self.bar.graphicsProxyWidget()
        if (button is None or not button.isVisible() or not button.isEnabled() or proxy is None
                or proxy.scene() is None or self.placement is None):
            self._cancel()
            return
        views = proxy.scene().views()
        if not views or not views[0].isVisible():
            self._cancel()
            return
        view = views[0]
        viewport = view.viewport()
        button_bounds = view.viewportTransform().mapRect(proxy.mapRectToScene(QRectF(button.geometry())))
        label = _SelectionTag(button.accessibleName(), viewport)
        self.label = label
        self.destroyed.connect(label.deleteLater)
        label.setObjectName('selectionHoverLabel')
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        label.setStyleSheet('''
            QLabel#selectionHoverLabel {
                background:transparent; color:white; padding:2px 8px 5px; font-size:11px;
            }
        ''')
        label.adjustSize()
        edge = QRectF(viewport.rect()).adjusted(2, 2, -2, -2)
        toolbar, side, frame, protected = self.placement
        position = _hover_label_position(edge, toolbar, button_bounds, QSizeF(label.size()), side, frame, protected)
        if position is None:
            self._cancel()
            return
        label.move(position.toPoint())
        label.show()
        label.raise_()


class _SelectionBar(QWidget):
    def paintEvent(self, event):
        with QPainter(self) as painter:
            paint_flat_menu(painter, self.rect())


def selection_action_bar(actions, activate, *, definitions=_ACTIONS, keyboard=False):
    """Build an action bar, keeping text selections focus-neutral by default."""
    bar = _SelectionBar()
    bar.setObjectName('selectionActions')
    bar.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    bar.setStyleSheet('''
        QPushButton#selectionAction {
            background:transparent; color:#333b3c; border:1px solid transparent; border-radius:5px;
            padding:1px 4px; font-size:11px;
        }
        QPushButton#selectionAction:hover { background:#eeede9; color:#333b3c; }
        QPushButton#selectionAction:focus { background:#eeede9; border-color:#53625c; }
        QPushButton#selectionAction:pressed { background:#e1e4e0; color:#303a38; }
        QPushButton#selectionAction:disabled { background:transparent; color:#858b84; }
    ''')
    row = QHBoxLayout(bar)
    row.setContentsMargins(4, 3, 4, 3)
    row.setSpacing(2)
    buttons = {}
    for action in actions:
        caption, accessible_name, icon = definitions[action]
        button = QPushButton(caption)
        button.setObjectName('selectionAction')
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus if keyboard else Qt.FocusPolicy.NoFocus)
        button.setAccessibleName(accessible_name)
        button.setProperty('selectionAction', action)
        button.setFixedHeight(23)
        button.setMinimumWidth(24)
        button.setIcon(QIcon(_AgentTagIcon(icon)) if action == 'agent_tag' else ribbon_icon(icon))
        button.setIconSize(QSize(14, 14))
        if not caption:
            button.setFixedWidth(25)
        button.clicked.connect(lambda _=False, name=action: activate(name))
        row.addWidget(button)
        buttons[action] = button
    row.setSizeConstraint(QHBoxLayout.SizeConstraint.SetFixedSize)
    if definitions is _ACTIONS:
        bar._hover_labels = _SelectionHoverLabel(bar, buttons.values())
    return bar, buttons


def _near_side(bounds, side, size, offset, gap):
    width, height = size.width(), size.height()
    if side == 'below':
        return QRectF(offset, bounds.bottom() + gap, width, height)
    if side == 'above':
        return QRectF(offset, bounds.top() - height - gap, width, height)
    if side == 'right':
        return QRectF(bounds.right() + gap, offset, width, height)
    return QRectF(bounds.left() - width - gap, offset, width, height)


def _overlap(rect, areas):
    intersections = (rect.intersected(area) for area in areas)
    return sum(part.width() * part.height() for part in intersections)


def _clamp_toolbar(rect, viewport):
    rect.moveTopLeft(QPointF(max(viewport.left(), min(rect.left(), viewport.right() - rect.width())),
                             max(viewport.top(), min(rect.top(), viewport.bottom() - rect.height()))))
    return rect


def _hover_label_position(viewport, toolbar, button, size, side, frame, protected):
    sides = (side, _OPPOSITE_SIDE[side], *(item for item in _TOOLBAR_SIDES
                                        if item not in (side, _OPPOSITE_SIDE[side])))
    positions = []
    for index, direction in enumerate(sides):
        vertical = direction in ('below', 'above')
        offset = (button.center().x() - size.width() / 2 if vertical
                  else button.center().y() - size.height() / 2)
        rect = _near_side(toolbar, direction, size, offset, 5)
        fitted = _clamp_toolbar(QRectF(rect), viewport)
        shifted = fitted.top() != rect.top() if vertical else fitted.left() != rect.left()
        if not shifted and viewport.contains(fitted) and not _overlap(fitted, protected):
            score = (_overlap(fitted, (frame,)), index)
            positions.append((score, fitted.topLeft()))
    return min(positions, key=lambda item: item[0])[1] if positions else None


def position_text_toolbar(view, toolbar, bounds, anchor, *, protected=(), other=(), avoid=None,
                          sides=_TOOLBAR_SIDES):
    """Place scene-owned actions at a constant viewport size, anchored to the text."""
    transform = view.viewportTransform()
    viewport = QRectF(view.viewport().rect()).adjusted(2, 2, -2, -2)
    zoom = view.transform().m11()
    frame = transform.mapRect(bounds)
    caret = transform.map(anchor)
    protected = tuple(transform.mapRect(rect) for rect in protected)
    other = tuple(transform.mapRect(rect) for rect in other)
    avoid = (transform.mapRect(avoid),) if avoid is not None else ()
    size = toolbar.size()
    if zoom <= 0 or size.isEmpty() or viewport.isEmpty():
        return toolbar.sceneBoundingRect()
    # The proxy stays in the scene for native mouse dispatch. Compensate for
    # PDF zoom so icons, labels and their hit areas use Qt logical pixels.
    fit = min(1., viewport.width() / size.width(), viewport.height() / size.height())
    scale = fit / zoom
    if abs(toolbar.scale() - scale) > 1e-9:
        toolbar.setScale(scale)
    size *= fit
    gap = _TOOLBAR_GAP
    side = sides[0]
    if not frame.intersects(viewport):
        # Leave the proxy with its selection when that selection scrolls away.
        rect = QRectF(-size.width() - 1, viewport.top(), size.width(), size.height())
    else:
        room = frame.adjusted(-gap, -gap, gap, gap)
        actions = tuple(rect.adjusted(-5, -5, 5, 5) for rect in other)
        candidates = []
        # If the whole frame occupies the viewport, keep the current text line
        # and resize handles reachable even if a toolbar must enter the frame.
        for base in (frame, *protected[:1], *avoid):
            for order, direction in enumerate(sides):
                vertical = direction in ('below', 'above')
                axis = caret.x() if vertical else caret.y()
                offsets = [axis]
                for area in actions:
                    offsets.extend((area.left() - size.width(), area.right()) if vertical
                                   else (area.top() - size.height(), area.bottom()))
                for offset in offsets:
                    candidate = _clamp_toolbar(_near_side(base, direction, size, offset, gap), viewport)
                    distance = abs((candidate.left() if vertical else candidate.top()) - axis)
                    score = (_overlap(candidate, protected), _overlap(candidate, actions),
                             _overlap(candidate, avoid), _overlap(candidate, (room,)), order, distance)
                    candidates.append((score, candidate, direction))
        _, rect, side = min(candidates, key=lambda item: item[0])
    parent = toolbar.parentItem()
    scene_pos = transform.inverted()[0].map(rect.topLeft())
    toolbar.setPos(parent.mapFromScene(scene_pos) if parent is not None else scene_pos)
    labels = getattr(toolbar.widget(), '_hover_labels', None)
    if labels is not None:
        label_frame = frame.united(avoid[0]) if avoid else frame
        labels.set_placement((rect, side, label_frame, (*protected, *other)))
    return toolbar.sceneBoundingRect()


def selection_toolbar_position(page, bounds, anchor, size):
    width, height = size.width(), size.height()
    x, y = anchor.x(), anchor.y()
    locations = ((x, y), (bounds.right() + 5, y), (x, bounds.bottom() + 5),
                 (x, bounds.top() - height - 5), (bounds.left() - width - 5, y))

    def toolbar_rect(position):
        left = max(page.left(), min(position[0], page.right() - width))
        top = max(page.top(), min(position[1], page.bottom() - height))
        return QRectF(left, top, width, height)

    def overlap(rect):
        intersection = bounds.intersected(rect)
        return intersection.width() * intersection.height()

    # The toolbar must not swallow the next drag from the start of a row.
    return min(map(toolbar_rect, locations), key=overlap).topLeft()


class PDFTextSelection(QGraphicsObject):
    """Use a TextParagraph's original glyph geometry for all interaction.

    Text/ranges use UTF-16 offsets to match QTextCursor. The model supplies
    hit_test, word_range, selection and caret; this item paints only selection
    polygons and the caret. Actual edits are handed to the host as value data.
    """

    selectionChanged = Signal(object)
    selectionAction = Signal(str, object)
    editRequested = Signal(object)
    cancelRequested = Signal()

    def __init__(self, view, model, geometry=None, *, actions=None):
        super().__init__()
        self._view_ref = weakref.ref(view)
        self.geometry = geometry
        self.origin = model
        self._excluded = set()
        self.model = model
        self.anchor = self.position = 0
        self._length = len(model.text.encode('utf-16-le')) // 2
        self._dragging = False
        self._caret_visible = True
        self._preferred_x = None
        self._disposed = False
        self._toolbar_bounds = QRectF()
        self._bounds = QRectF(model.bbox[0], model.bbox[1],
                              model.bbox[2] - model.bbox[0], model.bbox[3] - model.bbox[1])
        x0, y0, x1, y1 = model.hit_bbox
        self._hit_bounds = QRectF(x0, y0, x1 - x0, y1 - y0).adjusted(-2, -2, 2, 2)
        self.setZValue(20)
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable)
        self._editable = actions is None
        self._allowed_actions = tuple(_ACTIONS if self._editable else actions)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemAcceptsInputMethod, self._editable)
        self._caret_timer = QTimer(self)
        self._caret_timer.setInterval(max(200, QApplication.cursorFlashTime() // 2))
        self._caret_timer.timeout.connect(self._blink)
        self._caret_timer.start()

        bar, buttons = selection_action_bar(self._allowed_actions, self._activate_toolbar_action)
        self._text_box_button = buttons.get('text_box')
        if self._text_box_button is not None:
            self._text_box_button.setVisible(not getattr(model, 'partial_block', False))
        self.toolbar = QGraphicsProxyWidget(self)
        self.toolbar.setWidget(bar)
        self.toolbar.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsFocusable, False)
        self.toolbar.setZValue(30)
        self.toolbar.setVisible(False)

    def boundingRect(self):
        return self._hit_bounds

    def selection_payload(self):
        start, end = sorted((self.anchor, self.position))
        payload = dict(self.model.selection(start, end))
        payload.update(anchor=self.anchor, position=self.position, source='pdf',
                       block_index=self.model.block_index)
        if self.geometry is not None:
            payload['page'] = self.geometry.page_number
        if self.model is not self.origin:
            payload['multi_block'] = True
        return payload

    def set_selection(self, anchor, position):
        self.anchor = self.model.snap_offset(anchor)
        self.position = self.model.snap_offset(position)
        self._caret_visible = True
        self._caret_timer.start()
        payload = self.selection_payload()
        self._layout_toolbar(payload)
        self.update()
        self.selectionChanged.emit(payload)
        QGuiApplication.inputMethod().update(
            Qt.InputMethodQuery.ImCursorRectangle | Qt.InputMethodQuery.ImCursorPosition
            | Qt.InputMethodQuery.ImAnchorPosition | Qt.InputMethodQuery.ImCurrentSelection)

    def place_caret(self, point, extend=False):
        xy = (point.x(), point.y()) if hasattr(point, 'x') else point
        if extend and self.geometry and self.model is self.origin and not self.origin.contains(xy):
            target = self.geometry.paragraph_at(xy)
            if target is not None and target is not self.origin and target not in self._excluded:
                flow = self.geometry.selection_flow(self.origin, target)
                if flow is None:
                    self._excluded.add(target)
                else:
                    self.prepareGeometryChange()
                    self.model, anchor_offset = flow
                    if self._text_box_button is not None:
                        self._text_box_button.hide()
                    self.anchor += anchor_offset
                    self._length = self.model.utf16_length
                    x0, y0, x1, y1 = self.model.bbox
                    self._bounds = QRectF(x0, y0, x1 - x0, y1 - y0)
                    x0, y0, x1, y1 = self.model.hit_bbox
                    self._hit_bounds = QRectF(x0, y0, x1 - x0, y1 - y0).adjusted(-2, -2, 2, 2)
        position = self.model.hit_test(xy)
        self._preferred_x = None
        self.set_selection(self.anchor if extend else position, position)

    def _layout_toolbar(self, payload):
        visible = bool(self._allowed_actions and payload.get('text')) and self.anchor != self.position
        self.toolbar.setVisible(visible)
        if visible:
            bounds = QRectF()
            for x0, y0, x1, y1 in payload['display_rects']:
                bounds = bounds.united(QRectF(x0, y0, x1 - x0, y1 - y0))
            self._toolbar_bounds = bounds if not bounds.isEmpty() else self._bounds
            self.position_toolbar()

    def position_toolbar(self):
        view = self._view_ref()
        if view is None or not self.toolbar.isVisible():
            return
        first, second = self.model.caret(self.position)
        x, y = min(first[0], second[0]), min(first[1], second[1])
        width, height = abs(first[0] - second[0]), abs(first[1] - second[1])
        if height >= width:
            line = QRectF(self._bounds.left(), y, self._bounds.width(), max(1., height))
            sides = _TOOLBAR_SIDES
        else:
            line = QRectF(x, self._bounds.top(), max(1., width), self._bounds.height())
            sides = ('right', 'left', 'below', 'above')
        # Keep nearby original lines and their leading selection margin
        # reachable, especially when a fixed-size bar is taller at fit zoom.
        paragraph = self._bounds.adjusted(-6, 0, 6, 0)
        position_text_toolbar(view, self.toolbar, self._toolbar_bounds.united(line), QPointF(x, y),
                              protected=(line,), avoid=paragraph, sides=sides)

    def _activate_toolbar_action(self, action):
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self.activate_action(action)

    def activate_action(self, action):
        if action not in self._allowed_actions:
            return
        payload = self.selection_payload()
        if payload.get('text'):
            self.selectionAction.emit(str(action), payload)

    def _blink(self):
        if not self._disposed:
            self._caret_visible = not self._caret_visible
            self.update()

    def paint(self, painter, option, widget=None):
        if self._disposed:
            return
        if self.anchor != self.position:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(71, 133, 231, 78)))
            for quad in self.selection_payload().get('display_quads', []):
                points = [QPointF(*point) for point in quad]
                # MuPDF Quad order is upper-left, upper-right, lower-left,
                # lower-right. A polygon needs clockwise vertex order.
                painter.drawPolygon(QPolygonF([points[i] for i in (0, 1, 3, 2)]))
        elif self.hasFocus() and self._caret_visible:
            first, second = self.model.caret(self.position)
            pen = QPen(QColor('#2459b5'), 0)
            painter.setPen(pen)
            painter.drawLine(QPointF(*first), QPointF(*second))

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self._dragging = True
        self.place_caret(event.scenePos(), bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
        event.accept()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self.place_caret(event.scenePos(), extend=True)
            event.accept()
        else:
            event.ignore()

    def mouseReleaseEvent(self, event):
        if self._dragging:
            self.place_caret(event.scenePos(), extend=True)
            self._dragging = False
            event.accept()
        else:
            event.ignore()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            position = self.model.hit_test((event.scenePos().x(), event.scenePos().y()))
            self.set_selection(*self.model.word_range(position))
            self._dragging = False
            event.accept()
        else:
            event.ignore()

    def _step(self, direction):
        stops = self.model.cursor_offsets
        index = bisect_left(stops, self.position) - 1 if direction < 0 else bisect_right(stops, self.position)
        return stops[max(0, min(len(stops) - 1, index))]

    def _line_ranges(self):
        lines = {}
        for glyph in self.model.glyphs:
            group = lines.setdefault(glyph.line, [])
            group.append(glyph)
        return sorted(lines.values(), key=lambda group: min(g.start for g in group))

    def _current_line(self, lines):
        for index, group in enumerate(lines):
            if min(g.start for g in group) <= self.position <= max(g.end for g in group):
                return index
        return max(0, len(lines) - 1)

    def _vertical_step(self, direction):
        lines = self._line_ranges()
        if not lines:
            return self.position
        index = min(len(lines) - 1, max(0, self._current_line(lines) + direction))
        first, second = self.model.caret(self.position)
        if self._preferred_x is None:
            self._preferred_x = (first[0] + second[0]) / 2
        group = lines[index]
        y = (min(g.bbox[1] for g in group) + max(g.bbox[3] for g in group)) / 2
        return self.model.hit_test((self._preferred_x, y))

    def _request_edit(self, operation, insert_text='', **extra):
        if not self._editable:
            return
        payload = self.selection_payload()
        payload.update(operation=operation, insert_text=insert_text, **extra)
        self.editRequested.emit(payload)

    def keyPressEvent(self, event):
        key = event.key()
        modifiers = event.modifiers()
        control = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
        shift = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
        if key == Qt.Key.Key_Escape:
            self.cancelRequested.emit()
        elif control and key == Qt.Key.Key_A:
            self.set_selection(0, self._length)
        elif (control and key == Qt.Key.Key_C) or (control and key == Qt.Key.Key_Insert):
            self.activate_action('copy')
        elif (control and key == Qt.Key.Key_V) or (shift and key == Qt.Key.Key_Insert):
            if self._editable:
                self._request_edit('paste', QApplication.clipboard().text())
        elif control and key == Qt.Key.Key_X:
            if self._editable:
                self.activate_action('copy')
                if self.anchor != self.position:
                    self._request_edit('delete')
        elif key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            self._request_edit('backspace' if key == Qt.Key.Key_Backspace else 'delete')
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down,
                     Qt.Key.Key_Home, Qt.Key.Key_End):
            direction = -1 if key == Qt.Key.Key_Left else 1
            if key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
                self._preferred_x = None
                if self.anchor != self.position and not shift:
                    position = min(self.anchor, self.position) if direction < 0 else max(self.anchor, self.position)
                elif control:
                    word = self.model.word_range(max(0, self.position - 1) if direction < 0 else self.position)
                    position = word[0] if direction < 0 else word[1]
                else:
                    position = self._step(direction)
            elif key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                position = self._vertical_step(-1 if key == Qt.Key.Key_Up else 1)
            elif control:
                position = 0 if key == Qt.Key.Key_Home else self._length
            else:
                lines = self._line_ranges()
                group = lines[self._current_line(lines)] if lines else []
                position = (min(g.start for g in group) if key == Qt.Key.Key_Home
                            else max(g.end for g in group)) if group else self.position
            self.set_selection(self.anchor if shift else position, position)
        elif not (modifiers & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
                               | Qt.KeyboardModifier.MetaModifier)) and event.text():
            self._request_edit('insert', event.text())
        else:
            event.ignore()
            return
        event.accept()

    def event(self, event):
        if event.type() == QEvent.Type.ShortcutOverride:
            key, modifiers = event.key(), event.modifiers()
            if key in (Qt.Key.Key_Escape, Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up,
                       Qt.Key.Key_Down, Qt.Key.Key_Home, Qt.Key.Key_End, Qt.Key.Key_Backspace,
                       Qt.Key.Key_Delete) or (modifiers & Qt.KeyboardModifier.ControlModifier
                       and key in (Qt.Key.Key_A, Qt.Key.Key_C, Qt.Key.Key_V, Qt.Key.Key_X, Qt.Key.Key_Insert)):
                event.accept()
                return True
        return super().event(event)

    def inputMethodQuery(self, query):
        if query == Qt.InputMethodQuery.ImEnabled:
            return self._editable
        if not self._editable:
            return super().inputMethodQuery(query)
        if query == Qt.InputMethodQuery.ImCursorRectangle:
            first, second = self.model.caret(self.position)
            return QRectF(QPointF(*first), QPointF(*second)).normalized().adjusted(0, 0, 1, 0)
        if query == Qt.InputMethodQuery.ImSurroundingText:
            return self.model.text
        if query == Qt.InputMethodQuery.ImCursorPosition:
            return self.position
        if query == Qt.InputMethodQuery.ImAnchorPosition:
            return self.anchor
        if query == Qt.InputMethodQuery.ImCurrentSelection:
            return self.selection_payload().get('text', '')
        return super().inputMethodQuery(query)

    def inputMethodEvent(self, event):
        if event.commitString() or event.preeditString():
            self._request_edit('ime', event.commitString(), preedit_text=event.preeditString(),
                               replacement_start=event.replacementStart(),
                               replacement_length=event.replacementLength(),
                               ime_attributes=list(event.attributes()))
            event.accept()
        else:
            event.ignore()

    def dispose(self):
        self._disposed = True
        self._caret_timer.stop()
        self.setEnabled(False)
        self.clearFocus()
        self.toolbar.setVisible(False)
        # removeItem transfers ownership to Python. Keep a bound reference
        # until the current mouse/key dispatch has unwound; otherwise the last
        # Python reference can disappear before deleteLater is processed.
        QTimer.singleShot(0, self.deleteLater)
