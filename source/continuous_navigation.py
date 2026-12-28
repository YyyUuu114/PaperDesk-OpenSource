"""Neighboring page previews in the active editor's PDF coordinate system."""
from bisect import bisect_right
from collections import OrderedDict
from PySide6.QtCore import QEvent, QObject, QRectF, QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QPen, QTransform
from PySide6.QtWidgets import QApplication, QGraphicsPixmapItem, QScrollBar
from canvas import MAX_PAGE_PREVIEW_DIMENSION, pixmap
from page_thumbnails import PAGE_GAP
from render_service import RenderService


class DocumentBar(QScrollBar):
    """The visible handle spans the book. Qt keeps its local three-page coordinates."""
    def __init__(self, navigation, view, reader=None):
        local = view.verticalScrollBar()
        super().__init__(Qt.Orientation.Vertical, local)
        self.nav, self.view, self.reader = navigation, view, reader
        self.setAccessibleName('文档滚动位置')
        self.setGeometry(local.rect())
        self.hide()
        self._sync = QTimer(self, singleShot=True, interval=0)
        self._sync.timeout.connect(self.refresh)
        self._drag = QTimer(self, singleShot=True, interval=35)
        self._drag.timeout.connect(self.seek)
        local.installEventFilter(self)
        local.valueChanged.connect(self.schedule)
        local.rangeChanged.connect(self.schedule)
        self.valueChanged.connect(self._changed)
        self.sliderReleased.connect(self.seek)

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.setGeometry(watched.rect())
            self.schedule()
        return False

    def schedule(self):
        if not self._sync.isActive():
            self._sync.start()

    def reset(self):
        self._drag.stop()
        self._sync.stop()
        with QSignalBlocker(self):
            self.setSliderDown(False)
        self.hide()

    def _metrics(self):
        host, view = self.nav.host, self.view
        if not hasattr(host.pages, 'page_offsets'):
            return None
        count = host.pages.count()
        if (not self.nav.enabled or count < 2 or view.page_rect.isEmpty()
                or count != host.engine.page_count):
            return None
        if self.reader and (not view.continuous or view.page_index is None):
            return None
        offsets = host.pages.page_offsets()
        scale = view.transform().m11()
        height = view.viewport().height()
        # A short first/last sheet must still reach the middle of the viewport.
        end = offsets[-1] - PAGE_GAP
        top = min(height / (2 * scale) - (14 if self.reader else 34),
                  (offsets[1] - PAGE_GAP) / 2)
        bottom = max(end - height / (2 * scale) + (14 if self.reader else 30),
                     (end + offsets[-2]) / 2)
        # Stay within Qt's signed integer slider range even for very tall books.
        units = min(scale, 2_000_000_000 / (bottom - top))
        return offsets, top, units, max(1, round((bottom - top) * units))

    def refresh(self):
        metrics = self._metrics()
        if not metrics:
            self.reset()
            return
        if self.isSliderDown() or self._drag.isActive():
            return
        offsets, top, units, maximum = metrics
        view = self.view
        row = view.page_index if self.reader else self.nav.host.index
        if not 0 <= row < len(offsets) - 1:
            return
        center = view.mapToScene(view.viewport().rect().center()).y()
        if self.reader and not view.has_current_image:
            center = view.pending_anchor.y() if view.pending_anchor is not None else 0.
        value = round((offsets[row] + center - top) * units)
        local = view.verticalScrollBar()
        if row == 0 and local.value() == local.minimum():
            value = 0
        elif row == len(offsets) - 2 and local.value() == local.maximum():
            value = maximum
        with QSignalBlocker(self):
            self.setRange(0, maximum)
            self.setPageStep(max(1, round(view.viewport().height() * units / view.transform().m11())))
            self.setSingleStep(max(1, local.singleStep()))
            self.setValue(value)
        self.show()

    def _changed(self):
        if self.isSliderDown():
            # Translation can request a new page from the provider. Commit
            # only the final thumb position while that workspace is open.
            if self.reader or self.nav.host.parallel_reader.panel_open:
                return
            if not self._drag.isActive():
                self._drag.start()
        else:
            self.seek()

    def seek(self):
        self._drag.stop()
        metrics = self._metrics()
        if metrics and self.nav.safe():
            offsets, top, units, maximum = metrics
            y = top + self.value() / max(1, self.maximum()) * maximum / units
            row = min(len(offsets) - 2, max(0, bisect_right(offsets, y + PAGE_GAP / 2) - 1))
            if self.reader:
                self.reader.seek_continuous(row, y - offsets[row])
            else:
                self.nav.seek(row, y - offsets[row])
        self.schedule()


class ContinuousNavigation(QObject):
    previewReady = Signal(int, object)
    modeChanged = Signal(bool)

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.view = host.view
        self.enabled = True
        self.worker = None
        self.source = None
        self._worker_source = None
        self.cache = OrderedDict()
        self._cache_document = None
        self._cache_revision = None
        self._cache_visual_revision = None
        self._previous_cache = None
        self._cache_page_count = 0
        self._cache_pages = {}
        self.items = []
        self.pages = {}
        self._page_images = {}
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.track_center)
        self.view.verticalScrollBar().valueChanged.connect(self.scrolled)
        self.document_bar = DocumentBar(self, self.view)
        reader = getattr(host, 'parallel_reader', None)
        if reader:
            reader.right_view.document_bar = DocumentBar(self, reader.right_view, reader)
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def scrolled(self):
        if self.enabled:
            self.timer.start(0)

    def safe(self):
        h, v = self.host, self.view
        return (not h.busy and not h._document_locked() and not v.has_inline
                and not h.wheel_navigation._has_sidebar_draft() and h.formulas.dialog is None
                and v.start is None and v._pan_position is None and v._stroke_item is None
                and v.scene().mouseGrabberItem() is None)

    def toggle(self, checked):
        if self.enabled == checked:
            return
        if not self.safe():
            self.host.continuous_button.setChecked(self.enabled)
            self.host.status.setText('请先完成或取消当前操作。')
            return
        self.set_enabled(checked)

    def set_enabled(self, checked, *, relayout=True):
        self.enabled = checked
        self.host.continuous_button.setChecked(checked)
        if not relayout:
            self.release_worker_for_save()
            self.clear()
            self.modeChanged.emit(checked)
            return
        self.layout()
        if not checked:
            self.release_worker_for_save()
            if self.view.fit_mode:
                self.view.fit_page()
            else:
                self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.modeChanged.emit(checked)

    def shutdown(self):
        self.document_bar.reset()
        self.release_worker_for_save()
        self.cache.clear()
        self._cache_pages.clear()
        self._cache_document = self._cache_revision = None
        self._cache_visual_revision = self._previous_cache = None
        self._cache_page_count = 0

    def release_worker_for_save(self):
        """Close file handles while keeping the current revision's page images."""
        self.timer.stop()
        self.source = None
        if self.worker is not None:
            self.worker.shutdown()
            self.worker.deleteLater()
            self.worker = None
        self._worker_source = None

    def clear(self):
        self.timer.stop()
        for item in self.items:
            self.view.scene().removeItem(item)
        self.items.clear()
        self.pages.clear()
        self._page_images.clear()

    def _page_identity(self, row):
        page = self.host.engine.doc[row]
        return page.xref, tuple(page.rect), page.rotation

    def _synchronize_cache(self, changed_pages):
        engine = self.host.engine
        document, revision, count = engine.doc, engine.revision, engine.page_count
        same_document = self._cache_document is document
        if same_document and self._cache_revision == revision:
            return
        visual_revision = engine.visual_revision
        same_visual = visual_revision is not None and self._cache_visual_revision == visual_revision
        previous = self._previous_cache
        restored = previous is not None and previous[0] == visual_revision
        if not same_visual:
            # The engine's exact visual token survives undo/redo and rollback,
            # although the live PDF instance and async job generation change.
            if (same_document or restored) and self.cache and self._cache_visual_revision is not None:
                self._previous_cache = (self._cache_visual_revision, self.cache.copy(), self._cache_pages.copy())
            else:
                self._previous_cache = None
            if restored:
                _, self.cache, self._cache_pages = previous
            else:
                keep_unchanged = (changed_pages is not None and same_document and count == self._cache_page_count
                                  and self._cache_revision is not None and revision == self._cache_revision + 1)
                for row in tuple(self.cache):
                    if (not keep_unchanged or row in changed_pages
                            or self._cache_pages[row] != self._page_identity(row)):
                        del self.cache[row]
                        del self._cache_pages[row]
        self._cache_visual_revision = visual_revision
        self._cache_document, self._cache_revision, self._cache_page_count = document, revision, count

    def current_preview(self, row):
        engine = self.host.engine
        visual_revision = engine.visual_revision
        if (visual_revision is not None and self._cache_visual_revision == visual_revision
                or self._cache_document is engine.doc and self._cache_revision == engine.revision):
            return self.cache.get(row)
        previous = self._previous_cache
        if previous is not None and previous[0] == visual_revision:
            return previous[1].get(row)
        return None

    def _remember(self, row, image):
        previous = self.cache.get(row)
        if (previous is None or image.width() * image.height() >= previous.width() * previous.height()):
            self.cache[row] = image
            self._cache_pages[row] = self._page_identity(row)
        self.cache.move_to_end(row)
        while len(self.cache) > 4:
            expired, _ = self.cache.popitem(last=False)
            del self._cache_pages[expired]
        return self.cache[row]

    def remember_current(self, image, context):
        engine = self.host.engine
        if (self._cache_document is engine.doc and self._cache_revision == engine.revision
                and context == (id(engine.doc), engine.revision, self.host.index)):
            self._remember(self.host.index, image)

    def layout(self, *, changed_pages=None):
        v, h = self.view, self.host
        self.clear()
        self.document_bar.schedule()
        if v.page_rect.isEmpty():
            return
        snapshot = h._render_source
        if self._cache_document is not h.engine.doc or self._cache_revision != h.engine.revision:
            self.document_bar.reset()
        if not snapshot or snapshot[2:] != (id(h.engine.doc), h.engine.revision):
            self.source = None
            self.update_bounds()
            return
        self.source = snapshot
        self._synchronize_cache(changed_pages)
        row = h.index
        if row in self.cache:
            v.set_page_preview(self.cache[row], preview_context=(*snapshot[2:], row))
        if self.enabled:
            center = v.mapToScene(v.viewport().rect().center())
            if h.engine.page_count == 1:
                if self.worker is not None:
                    self.release_worker_for_save()
                    self.source = snapshot
                self.update_bounds()
                return
            for neighbor in (row - 1, row + 1):
                if not 0 <= neighbor < h.engine.page_count:
                    continue
                r = h.engine.doc[neighbor].rect
                rect = QRectF((v.page_rect.width() - r.width) / 2,
                              -PAGE_GAP - r.height if neighbor < row else v.page_rect.height() + PAGE_GAP,
                              r.width, r.height)
                self.pages[neighbor] = rect
                item = v.scene().addRect(rect, QPen(Qt.PenStyle.NoPen), QBrush(QColor('white')))
                item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                item.setZValue(-101)
                self.items.append(item)
                self.preview(neighbor, rect)
            v.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.update_bounds()
        if self.enabled:
            v.centerOn(center)
            self.timer.stop()

    def update_bounds(self):
        v = self.view
        self.document_bar.schedule()
        bounds = QRectF(v.page_rect)
        for rect in self.pages.values():
            bounds = bounds.united(rect)
        bounds.adjust(-30, -34, 30, 30)
        if self.pages:
            # Short pages at low zoom still need to reach the viewport center.
            half_height = v.viewport().height() / (2 * v.transform().m11())
            for rect in (v.page_rect, *self.pages.values()):
                bounds.setTop(min(bounds.top(), rect.center().y() - half_height))
                bounds.setBottom(max(bounds.bottom(), rect.center().y() + half_height))
        v.scene().setSceneRect(bounds)

    def display(self, row, image, rect):
        item = self._page_images.get(row)
        if item is None:
            item = self.view.scene().addPixmap(image)
            item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            item.setZValue(-100)
            item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
            item.setShapeMode(QGraphicsPixmapItem.ShapeMode.BoundingRectShape)
            self.items.append(item)
            self._page_images[row] = item
        else:
            item.setPixmap(image)
        item.setPos(rect.topLeft())
        item.setTransform(QTransform.fromScale(rect.width() / image.width(), rect.height() / image.height()))

    def preview(self, row, rect):
        if row in self.cache:
            self.cache.move_to_end(row)
            self.display(row, self.cache[row], rect)
            return
        thumbnail = self.host.current_page_preview(row)
        if thumbnail is not None and not thumbnail.isNull():
            self.display(row, thumbnail, rect)
        self.request_preview(row, rect)

    def request_preview(self, row, rect):
        engine = self.host.engine
        snapshot = self.host._render_source
        if (not self.enabled or not snapshot or self.source != snapshot
                or snapshot[2:] != (id(engine.doc), engine.revision)
                or self._cache_document is not engine.doc or self._cache_revision != engine.revision):
            return
        if self.worker is None:
            self.worker = RenderService(self)
        worker = self.worker
        if self._worker_source != snapshot:
            self._worker_source = snapshot
            worker.set_document(*snapshot[:2], generation=engine.revision)
        if worker.has_thumbnail(row):
            return
        scale = min(self.view.transform().m11() * self.view.devicePixelRatioF(),
                    MAX_PAGE_PREVIEW_DIMENSION / max(rect.width(), rect.height()))

        def done(result):
            if (self.worker is not worker or self.source != snapshot or self.host._render_source != snapshot
                    or snapshot[2:] != (id(engine.doc), engine.revision) or result.get('error')):
                return
            image = pixmap(result)
            if image.isNull():
                return
            image = self._remember(row, image)
            if row in self.pages:
                self.display(row, image, self.pages[row])
            elif row == self.host.index:
                self.view.set_page_preview(image, preview_context=(*snapshot[2:], row))
            self.previewReady.emit(row, image)

        worker.request_render(row, scale, None, done, priority='thumbnail')

    def track_center(self):
        self.activate(self.view.mapToScene(self.view.viewport().rect().center()))

    def seek(self, row, y):
        v, h = self.view, self.host
        transform = v.transform()
        dx = v.mapToScene(v.viewport().rect().center()).x() - v.page_rect.center().x()
        if row != h.index:
            h.pages.setCurrentRow(row)
            if h.index != row or v.page_rect.isEmpty():
                return
            v.setTransform(transform)
            self.update_bounds()
        v.centerOn(v.page_rect.center().x() + dx, y)
        self.timer.stop()
        v.schedule_render()

    def activate(self, position, *, clicked=False):
        for row, rect in self.pages.items():
            if rect.top() <= position.y() <= rect.bottom() and (not clicked or rect.contains(position)):
                if not self.safe():
                    return False
                v = self.view
                anchor = v.mapToScene(v.viewport().rect().center()) - rect.topLeft()
                transform = v.transform()
                self.host.pages.setCurrentRow(row)
                if self.host.index == row:
                    v.setTransform(transform)
                    self.update_bounds()
                    v.centerOn(anchor)
                    self.timer.stop()
                    v.schedule_render()
                return True
        return False
