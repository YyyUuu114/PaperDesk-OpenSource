"""Bind the bilingual reader to the active PDF, its undo history and AI account."""
from collections import OrderedDict, deque
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import pymupdf as fitz
from PySide6.QtCore import QObject, QProcess, QRectF, QTimer
from PySide6.QtGui import QImage
from shiboken6 import isValid

from parallel_segments import extract_page_segments
from parallel_layout_cache import LayoutCache
from parallel_translation import ParallelTranslation


class ParallelWorkspace(QObject):
    def __init__(self, host, reader):
        super().__init__(host)
        self.host, self.reader = host, reader
        self.document = None
        self.scope_mode = None
        self.source_index = None
        self.maps = OrderedDict()
        self.cache = LayoutCache(host._render_files.name)
        self.translation = ParallelTranslation(host, self.records)
        self.translation.pageChanged.connect(self.changed)
        self.layout_key = None
        self.decode_token = None
        self._session = 0
        self.visible_page = None
        self.process = None
        self.layout_failed = False
        self.layout_queue = QTimer(self, singleShot=True, interval=40)
        self.layout_queue.timeout.connect(self.compose)
        reader.rightPageRequested.connect(self.right_page)
        reader.neighborPreviewRequested.connect(self.neighbor_preview)
        reader.sourcePageRequested.connect(host.pages.setCurrentRow)
        reader.highlightRequested.connect(self.highlight)
        reader.strokeRequested.connect(self.stroke)
        reader.closeRequested.connect(self.close)
        reader.retryRequested.connect(self.retry)

    def mapping(self, index):
        if index not in self.maps:
            self.maps[index] = extract_page_segments(self.document[index])
            if len(self.maps) > 12:
                self.maps.popitem(last=False)
        self.maps.move_to_end(index)
        return self.maps[index]

    def records(self, index):
        return self.mapping(index).translation_records()

    def _document_current(self):
        return (self.document is not None and self.document is self.host.engine.doc
                and self.revision == self.host.engine.revision)

    def _layout_current(self, index, key, scope):
        return (self._document_current() and scope == (self._session, self.revision)
                and index == self.reader.right_page and self.layout_key == key)

    def neighbor_preview(self, index):
        nav = self.host.view.continuous
        current = index == self.reader.right_page
        if (not self._document_current() or not 0 <= index < len(self.document)
                or not (current or nav.enabled)):
            return
        rect = self.document[index].rect
        size = (rect.width, rect.height)
        key = self.render_key(index, self.translation.translations(index))
        cached = self.cache.get_hot(index, key)
        show = self.reader.set_current_preview if current else self.reader.set_neighbor_preview
        if cached is not None:
            # changed() installs a current hot entry with its geometry.
            if not current:
                show(index, size, cached[0])
            return
        preview = self.host.current_page_preview(index)
        show(index, size, preview.toImage() if preview is not None else None)
        if nav.enabled and nav.current_preview(index) is None and nav.source == self.host._render_source:
            nav.request_preview(index, QRectF(0, 0, *size))

    def source_preview(self, index, image):
        right = self.reader.right_page
        nav = self.host.view.continuous
        if (not self._document_current() or right is None or abs(index - right) > 1
                or not 0 <= index < len(self.document) or nav.source != self.host._render_source):
            return
        current_preview = nav.current_preview(index)
        if current_preview is None or current_preview.cacheKey() != image.cacheKey():
            return
        rect = self.document[index].rect
        cached = self.cache.get_hot(index, self.render_key(index, self.translation.translations(index)))
        show = self.reader.set_current_preview if index == right else self.reader.set_neighbor_preview
        show(index, (rect.width, rect.height), cached[0] if cached is not None else image.toImage())

    def start(self, scope_mode='full'):
        h = self.host
        self.document, self.revision = h.engine.doc, h.engine.revision
        self._session += 1
        self.scope_mode = scope_mode
        self.previous_continuous = h.view.continuous.enabled
        self.undo_pages = deque(maxlen=h.engine.HISTORY_LIMIT)
        self.redo_pages = deque(maxlen=h.engine.HISTORY_LIMIT)
        self.sidebars = (h.left_sidebar.expanded, h.right_sidebar.expanded)
        h.left_sidebar.set_expanded(False)
        h.right_sidebar.set_expanded(False)
        try:
            if self.previous_continuous:
                h.view.continuous.set_enabled(False)
            self.reader.show_panel()
            self.translation.start(h.engine.page_count, h.index, scope_mode=scope_mode)
            self.source_page(h.index)
        except Exception:
            self.close()
            raise

    def close(self, *, closing=False):
        if self.document is None:
            return
        relayout = not closing and self.document is self.host.engine.doc and self.revision == self.host.engine.revision
        self.document = None
        self._session += 1
        self.scope_mode = self.source_index = None
        self.translation.cancel()
        if getattr(self.host, 'send_guard', None):
            self.host.send_guard.translation = None
        self.layout_queue.stop()
        self.cancel_layout()
        self.layout_key = None
        self.visible_page = None
        self.maps.clear()
        self.cache.clear()
        self.reader.hide_panel()
        self.host.left_sidebar.set_expanded(self.sidebars[0])
        self.host.right_sidebar.set_expanded(self.sidebars[1])
        self.host.parallel_button.setChecked(False)
        if self.host.view.continuous.enabled != self.previous_continuous:
            self.host.view.continuous.set_enabled(self.previous_continuous, relayout=relayout)

    def source_page(self, index):
        if not self._document_current():
            return
        moved = self.source_index != index
        self.source_index = index
        self.reader.set_page(index, self.mapping(index))
        right = self.reader.right_page
        if right is None:
            self.right_page(index)
        else:
            if moved:
                self.translation.prioritize(index if self.scope_mode == 'page' else right)
            self.changed(right)

    def right_page(self, index):
        if not self._document_current() or not 0 <= index < len(self.document):
            return
        self.reader.set_right_page(index, self.mapping(index))
        self.translation.prioritize(index)
        self.changed(index)

    def changed(self, index):
        if not self._document_current() or index != self.reader.right_page:
            return
        if self.visible_page != index:
            self.cancel_layout()
            self.layout_key = None
            self.visible_page = index
        t = self.translation
        translations = t.translations(index)
        self.reader.set_translations(index, translations)
        self.reader.set_state(index, t.state(index), t.error(index))
        key = self.render_key(index, translations)
        if self.layout_key != key:
            # Supersede the old job before the debounce window. It can finish
            # during that window even when the logical page index is unchanged.
            self.cancel_layout()
            self.layout_key = None
            cached = self.cache.get_hot(index, key)
            if cached is not None:
                self.cancel_layout()
                self.layout_queue.stop()
                self.layout_key, self.layout_failed = key, False
                image, size, boxes, ids = cached
                self.reader.set_render(index, image, size, boxes=boxes, rendered_ids=ids)
                return
        self.layout_queue.start()

    def render_key(self, index, translations):
        scale = max(1.5, min(3.0, self.host.devicePixelRatioF() * 1.5))
        digest = hashlib.blake2b(json.dumps(translations, sort_keys=True, ensure_ascii=False).encode('utf-8'),
                                 digest_size=16).digest()
        return index, scale, digest

    def retry(self, index):
        if self.layout_failed:
            self.layout_key = None
            self.changed(index)
        else:
            if self.scope_mode == 'page':
                self.translation.prioritize(index)
            self.translation.retry(index)

    def cancel_layout(self):
        self.decode_token = None
        old, self.process = self.process, None
        if old is not None and old.state() != QProcess.ProcessState.NotRunning:
            old.kill()

    def compose(self):
        h, index = self.host, self.reader.right_page
        if not self._document_current() or index is None:
            return
        source = h._render_source
        if not source or source[2:] != (id(self.document), self.revision):
            return
        # The open document is memory-backed. Keep the translation paired with
        # it even when its original file is moved or replaced during reading.
        identity = None
        if h.engine.source_path and Path(source[0]) == Path(h.engine.source_path):
            identity = h.engine._source_fingerprint[:4]
            try:
                current = h.engine._stat_identity(Path(source[0]).stat())
            except OSError:
                current = None
            if current != identity:
                try:
                    h.sync_render_document(force_snapshot=True)
                except (OSError, RuntimeError):
                    self.layout_failed = True
                    self.reader.set_state(index, 'error', '页面快照不可用。请重试。')
                    return
                source, identity = h._render_source, None
        translations = dict(self.translation.translations(index))
        key = self.render_key(index, translations)
        if self.layout_key == key:
            return
        self.cancel_layout()
        self.layout_key, self.layout_failed = key, False
        token = self.decode_token = object()
        scope = self._session, self.revision

        def decoded(result):
            if self.decode_token is not token or not self._layout_current(index, key, scope):
                return
            self.decode_token = None
            if result is None:
                self.start_layout(index, key, source, identity, translations)
                return
            image, size, boxes, ids = result
            self.reader.set_render(index, image, size, boxes=boxes, rendered_ids=ids)

        if not self.cache.get_async(index, key, decoded):
            self.decode_token = None
            self.start_layout(index, key, source, identity, translations)

    def start_layout(self, index, key, source, identity, translations):
        h = self.host
        scope = self._session, self.revision
        directory = tempfile.TemporaryDirectory(prefix='parallel-', dir=h._render_files.name)
        process = QProcess(self)
        self.process = process
        timer = QTimer(process, singleShot=True, interval=90000)
        timer.timeout.connect(process.kill)
        path = Path(directory.name)
        request = dict(path=str(source[0]), identity=identity, password=source[1] or '', page=index,
                       target=str(path), scale=key[1],
                       segments=self.mapping(index).segments if translations else (), translations=translations)
        data = json.dumps(request, ensure_ascii=False).encode('utf-8')

        def send():
            process.write(data)
            process.closeWriteChannel()

        def finish(*_):
            if isValid(timer):
                timer.stop()
            try:
                if self.process is not process:
                    return
                self.process = None
                if not self._layout_current(index, key, scope):
                    return
                width, height, ids, boxes = json.loads((path / 'layout.json').read_text(encoding='utf-8'))
                image = QImage(str(path / 'page.png'))
                if image.isNull():
                    raise ValueError('empty image')
                self.reader.set_render(index, image, (width, height), boxes=boxes, rendered_ids=ids)
                self.cache.put(index, key, image, (width, height), boxes, ids, path / 'page.png')
            except (OSError, ValueError):
                if self._layout_current(index, key, scope):
                    self.layout_failed = True
                    self.reader.set_state(index, 'error', '本页排版未完成。可以重新排版。')
            finally:
                directory.cleanup()
                if isValid(process):
                    process.deleteLater()

        process.started.connect(send)
        process.finished.connect(finish)
        process.errorOccurred.connect(lambda e: finish() if e == QProcess.ProcessError.FailedToStart else None)
        process.readyReadStandardOutput.connect(process.readAllStandardOutput)
        process.readyReadStandardError.connect(process.readAllStandardError)
        if getattr(sys, 'frozen', False):
            process.start(sys.executable, ['--parallel-layout'])
        else:
            worker = str(Path(__file__).with_name('parallel_layout_worker.py'))
            bootstrap = f'import runpy,sys;sys.path[:]={sys.path!r};runpy.run_path({worker!r},run_name="__main__")'
            process.start(getattr(sys, '_base_executable', sys.executable), ['-c', bootstrap])
        timer.start()

    def highlight(self, index, ids):
        if (not self._document_current() or index != self.reader.right_page
                or not self.reader.right_view.has_current_image):
            return
        wanted = set(ids)
        quads = []
        for segment in self.mapping(index).segments:
            if segment['id'] in wanted:
                for coords in segment['source_quads']:
                    points = [coords[i:i + 2] for i in range(0, 8, 2)] if len(coords) == 8 else coords
                    quads.append(fitz.Quad(points))
        if quads:
            self.host.edit(lambda: self.host.engine.highlight_quads(index, quads),
                           preserve_view=True, annotation_only=True, annotation_page=index)

    def stroke(self, index, points):
        if (not self._document_current() or index != self.reader.right_page or len(points) < 2
                or not self.reader.right_view.has_current_image):
            return
        matrix = self.document[index].derotation_matrix
        mapped = [list(fitz.Point(*point) * matrix) for point in points]
        self.host.edit(lambda: self.host.engine.add_highlighter_stroke(index, mapped),
                       preserve_view=True, annotation_only=True, annotation_page=index)

    def annotated(self, operation, index):
        if operation == 'undo':
            index = self.undo_pages.pop()
            self.redo_pages.append(index)
        elif operation == 'redo':
            index = self.redo_pages.pop()
            self.undo_pages.append(index)
        else:
            self.undo_pages.append(index)
            self.redo_pages.clear()
        self.cache.discard(index)
        if index == self.visible_page or self.process is not None or self.decode_token is not None:
            self.cancel_layout()
            self.layout_key = None
        self.translation.preserve_annotations()
        self.revision = self.host.engine.revision
        self.document = self.host.engine.doc
