"""Aspect-aware thumbnail rows; no PDF access, rendering or image cache here.

Page dimensions are cached as rotated display dimensions in PAGE_SIZE_ROLE.
DecorationRole stays QIcon, UserRole stays the application's page identity.
"""
from __future__ import annotations

import math

from PySide6.QtCore import (QEasingCurve, QEvent, QItemSelection, QItemSelectionModel,
                            QPoint, QRect, QSize, QSizeF, Qt, QTimer, QVariantAnimation, Signal)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QListWidget, QStyle,
                             QStyledItemDelegate)
from ribbon_controls import motion_enabled


PAGE_SIZE_ROLE = int(Qt.ItemDataRole.UserRole) + 1
PAGE_GAP = 16.
_INSET = 14


def _dimensions(page_size):
    if isinstance(page_size, (QSize, QSizeF)):
        width, height = page_size.width(), page_size.height()
    else:
        width, height = page_size or (595., 842.)
    width, height = float(width), float(height)
    if not all(math.isfinite(v) and v > 0 for v in (width, height)):
        raise ValueError('Page dimensions must be finite and positive')
    return width, height


def thumbnail_size(page_size, available_width):
    """Logical image size inside a row of available_width logical pixels."""
    width, height = _dimensions(page_size)
    image_width = max(1, int(available_width) - 2*_INSET)
    return QSize(image_width, max(1, round(image_width * height / width)))


def _caption_lines(caption):
    lines = str(caption or '').splitlines()
    return [' '.join(lines[:-1]), lines[-1]] if len(lines) > 1 else lines or ['']


def row_size(page_size, available_width, caption, font_metrics):
    image = thumbnail_size(page_size, available_width)
    caption_height = font_metrics.height() * len(_caption_lines(caption)) + 9
    return QSize(max(1, int(available_width)), image.height() + caption_height + 2*_INSET)


class ThumbnailDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        view = self.parent()
        width = max(1, view.viewport().width() - 2*view.spacing())
        return row_size(index.data(PAGE_SIZE_ROLE), width,
                        index.data(Qt.ItemDataRole.DisplayRole), option.fontMetrics)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHints(painter.RenderHint.Antialiasing | painter.RenderHint.TextAntialiasing
                               | painter.RenderHint.SmoothPixmapTransform)
        row = option.rect
        card = row.adjusted(4, 3, -4, -3)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        current = index == self.parent().currentIndex()
        painter.setBrush(QColor('#e1e4e0' if selected else '#faf9f6'))
        painter.setPen(QPen(QColor('#cbd1c8' if current else '#e3dfd7'), 1))
        painter.drawRoundedRect(card, 6, 6)
        size = thumbnail_size(index.data(PAGE_SIZE_ROLE), row.width())
        image_rect = row.adjusted(_INSET, _INSET, -_INSET, 0)
        image_rect.setHeight(size.height())
        # Paint only the exposed edges, even for very tall page previews.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(48, 43, 31, 15), 2))
        painter.drawRect(image_rect.adjusted(-1, 1, 1, 2))
        painter.setPen(QPen(QColor(48, 43, 31, 35), 1))
        painter.drawRect(image_rect.adjusted(0, 0, 0, 1))
        painter.fillRect(image_rect, QColor('#ffffff'))
        icon = index.data(Qt.ItemDataRole.DecorationRole)
        if icon and not icon.isNull():
            # QIcon chooses a native-DPR raster; the logical destination keeps
            # the same geometry when moving between displays.
            icon.paint(painter, image_rect, Qt.AlignmentFlag.AlignCenter)
        font = QFont(option.font)
        font.setWeight(QFont.Weight.Medium if selected or current else QFont.Weight.Normal)
        metrics = QFontMetrics(font)
        painter.setFont(font)
        painter.setPen(QColor('#333b3c'))
        top = image_rect.bottom() + 5
        for line in _caption_lines(index.data(Qt.ItemDataRole.DisplayRole)):
            text = metrics.elidedText(line, Qt.TextElideMode.ElideMiddle, max(1,card.width()-12))
            rect = card.adjusted(6, 0, -6, 0)
            rect.setTop(top)
            rect.setHeight(metrics.height())
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
            top += metrics.height()
        if option.state & QStyle.StateFlag.State_HasFocus:
            painter.setPen(QPen(QColor('#53625c'), 1, Qt.PenStyle.DotLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(card.adjusted(3,3,-3,-3), 4, 4)
        painter.restore()


class PageList(QListWidget):
    reordered = Signal(list)
    viewportChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._offsets = [0.]
        model = self.model()
        model.modelReset.connect(self._reset_offsets)
        model.rowsMoved.connect(self._reset_offsets)
        model.rowsInserted.connect(self._invalidate_offsets)
        model.rowsRemoved.connect(self._invalidate_offsets)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setDropIndicatorShown(False)
        self.apply_order = None
        self._drag_rows = ()
        self._drag_cancelled = False
        self._drop_slot = None
        self._edge_timer = QTimer(self, interval=30)
        self._edge_timer.timeout.connect(self._scroll_drag)
        self._landing = QVariantAnimation(self)
        self._landing.setDuration(165)
        self._landing.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._landing.setStartValue(1.)
        self._landing.setEndValue(0.)
        self._landing.valueChanged.connect(self._update_landing)
        self._landing.finished.connect(self._finish_landing)
        self._landed_rows = ()
        self.model().modelReset.connect(self._clear_motion)
        self.setMinimumWidth(170)
        self.setMaximumWidth(270)
        self.setSpacing(3)
        self.setStyleSheet('QListWidget { background:#f4f1ec; border:0; outline:0; }')
        self.setUniformItemSizes(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setItemDelegate(ThumbnailDelegate(self))
        self._layout_timer = QTimer(self)
        self._layout_timer.setSingleShot(True)
        self._layout_timer.timeout.connect(self._relayout)

    def _reset_offsets(self):
        self._offsets = [0.]

    def _invalidate_offsets(self, parent, first, last):
        del self._offsets[first + 1:]

    def page_offsets(self):
        """Prefix distances in display points, with one trailing gap sentinel."""
        while len(self._offsets) <= self.count():
            item = self.item(len(self._offsets) - 1)
            height = _dimensions(item.data(PAGE_SIZE_ROLE))[1]
            self._offsets.append(self._offsets[-1] + height + PAGE_GAP)
        return self._offsets

    def set_page_size(self, item_or_row, width, height):
        item = self.item(item_or_row) if isinstance(item_or_row, int) else item_or_row
        if item is None:
            raise IndexError('Thumbnail row does not exist')
        value = _dimensions((width, height))
        previous = item.data(PAGE_SIZE_ROLE)
        if previous is None or tuple(previous) != value:
            if item.listWidget() is self:
                del self._offsets[self.row(item) + 1:]
            item.setData(PAGE_SIZE_ROLE, value)
            self._layout_timer.start(0)

    def thumbnail_size(self, row):
        item = self.item(row)
        if item is None:
            raise IndexError('Thumbnail row does not exist')
        return thumbnail_size(item.data(PAGE_SIZE_ROLE), self.viewport().width()-2*self.spacing())

    def thumbnail_scale(self, row, dpr=None):
        width, _ = _dimensions(self.item(row).data(PAGE_SIZE_ROLE))
        ratio = self.devicePixelRatioF() if dpr is None else float(dpr)
        return self.thumbnail_size(row).width() / width * ratio

    def thumbnail_key(self, row, dpr=None):
        size = self.thumbnail_size(row)
        return (size.width(), size.height(), self.devicePixelRatioF() if dpr is None else float(dpr))

    def _relayout(self):
        # Near the viewport height, showing a scrollbar narrows the previews
        # enough to hide the bar again. Keep its gutter for that exact case.
        width = self.contentsRect().width() - 2 * self.spacing()
        height = 0
        metrics = self.fontMetrics()
        policy = Qt.ScrollBarPolicy.ScrollBarAsNeeded
        for row in range(self.count()):
            item = self.item(row)
            height += row_size(item.data(PAGE_SIZE_ROLE), width, item.text(), metrics).height()
            height += 2 * self.spacing()
            if height > self.contentsRect().height():
                policy = Qt.ScrollBarPolicy.ScrollBarAlwaysOn
                break
        if self.verticalScrollBarPolicy() != policy:
            self.setVerticalScrollBarPolicy(policy)
        self.doItemsLayout()
        self.viewport().update()
        self.viewportChanged.emit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, '_layout_timer'):
            self._layout_timer.start(0)

    def event(self, event):
        if (event.type() == QEvent.Type.ShortcutOverride and event.key() == Qt.Key.Key_Escape
                and getattr(self, '_drag_rows', ())):
            event.accept()
            return True
        if event.type() in (QEvent.Type.WindowDeactivate, QEvent.Type.EnabledChange) and hasattr(self, '_edge_timer'):
            self._clear_motion()
        result = super().event(event)
        if event.type() in (QEvent.Type.DevicePixelRatioChange, QEvent.Type.ScreenChangeInternal):
            if hasattr(self, '_layout_timer'):
                self._layout_timer.start(0)
        return result

    def _clear_motion(self):
        if self._drag_rows:
            self._drag_cancelled = True
        self._landing.stop()
        self._update_landing()
        self._landed_rows = ()
        self._drag_rows = ()
        self._clear_slot()

    def startDrag(self, supported_actions):
        if not self.dragEnabled() or not supported_actions & Qt.DropAction.MoveAction:
            return
        self._clear_motion()
        self._drag_rows = tuple(sorted(index.row() for index in self.selectedIndexes()))
        # Keep the mouse grab inside this view. The host, not the list model,
        # owns the page transaction and rebuilds the rows once on success.
        self.stopAutoScroll()
        self.setState(self.State.NoState)

    def mousePressEvent(self, event):
        if self._drag_rows:
            self._clear_motion()
        self._drag_cancelled = False
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_cancelled and event.buttons() & Qt.MouseButton.LeftButton:
            event.accept()
            return
        if not self._drag_rows:
            super().mouseMoveEvent(event)
        if not self._drag_rows:
            return
        if not event.buttons() & Qt.MouseButton.LeftButton:
            self._clear_motion()
            return
        self._drag_pos = event.position().toPoint()
        if not self.viewport().rect().contains(self._drag_pos):
            self._clear_slot()
            return
        self._set_slot(self._drag_pos.y())
        margin = self.autoScrollMargin()
        if self.hasAutoScroll() and min(self._drag_pos.y(), self.viewport().height() - self._drag_pos.y()) < margin:
            if not self._edge_timer.isActive():
                self._edge_timer.start()
        else:
            self._edge_timer.stop()
        event.accept()

    def _scroll_drag(self):
        bar = self.verticalScrollBar()
        delta = -14 if self._drag_pos.y() < self.autoScrollMargin() else 14
        previous = bar.value()
        bar.setValue(bar.value() + delta)
        if bar.value() == previous:
            self._edge_timer.stop()
        self._set_slot(self._drag_pos.y())

    def _slot_at(self, y):
        # Search row midpoints, including the spaces between mixed-height rows.
        first, end = 0, self.count()
        while first < end:
            middle = (first + end) // 2
            if y < self.visualItemRect(self.item(middle)).center().y():
                end = middle
            else:
                first = middle + 1
        return first

    def _marker(self):
        slot = self._drop_slot
        if slot is None or not self.count():
            return QRect()
        if slot < self.count():
            y = self.visualItemRect(self.item(slot)).top() - self.spacing()
        else:
            y = self.visualItemRect(self.item(self.count()-1)).bottom() + self.spacing()
        return QRect(5, max(0, min(y - 4, self.viewport().height()-9)), self.viewport().width()-10, 9)

    def scrollContentsBy(self, dx, dy):
        if getattr(self, '_drop_slot', None) is None:
            super().scrollContentsBy(dx, dy)
            return
        old = self._marker()
        super().scrollContentsBy(dx, dy)
        self._drop_slot = self._slot_at(self._drag_pos.y())
        self.viewport().update(old.translated(dx, dy))
        self.viewport().update(self._marker())

    def _set_slot(self, y):
        slot = self._slot_at(y)
        if slot != self._drop_slot:
            self.viewport().update(self._marker())
            self._drop_slot = slot
            self.viewport().update(self._marker())

    def _clear_slot(self):
        self._edge_timer.stop()
        if self._drop_slot is not None:
            marker = self._marker()
            self._drop_slot = None
            self.viewport().update(marker)

    def cancel_drag(self):
        if not self._drag_rows:
            return False
        self._clear_motion()
        return True

    def keyPressEvent(self, event):
        if self.cancel_drag() and event.key() == Qt.Key.Key_Escape:
            event.accept()
            return
        super().keyPressEvent(event)

    def hideEvent(self, event):
        self._clear_motion()
        super().hideEvent(event)

    def mouseReleaseEvent(self, event):
        if self._drag_cancelled and event.button() == Qt.MouseButton.LeftButton:
            self._drag_cancelled = False
            event.accept()
            return
        if not self._drag_rows or event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        rows = self._drag_rows
        self._clear_motion()
        self._drag_cancelled = False
        event.accept()
        if (not self.viewport().rect().contains(event.position().toPoint())
                or not self.isEnabled() or self.dragDropMode() != self.DragDropMode.InternalMove):
            return
        slot = self._slot_at(event.position().toPoint().y())
        selected = set(rows)
        start = slot - sum(row < slot for row in rows)
        order = [row for row in range(self.count()) if row not in selected]
        order[start:start] = rows
        if order == list(range(self.count())):
            return
        scroll = self.verticalScrollBar().value()
        if self.apply_order is None:
            self.reordered.emit(order)
        elif not self.apply_order(order):
            return
        if self.count() != len(order):
            return
        end = start + len(rows) - 1
        selection = QItemSelection(self.model().index(start, 0), self.model().index(end, 0))
        self.selectionModel().select(selection, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.doItemsLayout()
        self.verticalScrollBar().setValue(scroll)
        self.scrollToItem(self.item(start), self.ScrollHint.EnsureVisible)
        if motion_enabled(self):
            self._landed_rows = (start, end)
            self._landing.start()

    def _landing_rect(self):
        first, last = self._landed_rows
        if last >= self.count():
            return QRect()
        return self.visualItemRect(self.item(first)).united(self.visualItemRect(self.item(last)))

    def _finish_landing(self):
        self._landed_rows = ()

    def _update_landing(self):
        if self._landed_rows:
            self.viewport().update(self._landing_rect())

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._drop_slot is None and not self._landed_rows:
            return
        with QPainter(self.viewport()) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self._drop_slot is not None:
                marker = self._marker()
                y = marker.center().y()
                painter.setPen(QPen(QColor('#52685b'), 3))
                painter.drawLine(marker.left()+4, y, marker.right()-4, y)
                painter.setBrush(QColor('#faf9f6'))
                for x in (marker.left()+4, marker.right()-4):
                    painter.drawEllipse(QPoint(x, y), 2, 2)
            if self._landed_rows:
                amount = self._landing.currentValue()
                painter.setPen(QPen(QColor(83, 106, 90, round(185 * amount)), 2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                inset = 4 + round(3 * amount)
                painter.drawRoundedRect(self._landing_rect().adjusted(inset, inset, -inset, -inset), 6, 6)
