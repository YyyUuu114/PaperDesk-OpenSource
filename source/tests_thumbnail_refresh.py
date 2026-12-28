"""Revision-aware thumbnail replacement without list rebuilds or blank frames."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import tempfile
import unittest

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QIcon, QPixmap, QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app import MainWindow


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)


def raster(red, green, blue):
    return dict(samples=bytes((red, green, blue)) * 4, width=2, height=2,
                stride=6, x=0, y=0, alpha=False)


class ThumbnailRefreshTests(unittest.TestCase):
    def setUp(self):
        self.files = tempfile.TemporaryDirectory(prefix='paperdesk-thumbnail-test-')
        self.addCleanup(self.files.cleanup)
        self.source = self.make_pdf('original.pdf', 60)
        self.window = MainWindow()
        self.errors = []
        self.window.error = lambda error: self.errors.append(str(error))
        self.requests = []
        self.sources = []
        # Hold worker completions so the interval before/after a new frame is
        # directly observable. Document snapshots and widget updates are real.
        self.window.renderer.set_document = lambda *args, **kwargs: self.sources.append((args, kwargs))
        def request(page, scale, clip, callback, priority='page', **kwargs):
            self.requests.append(dict(page=page, scale=scale, callback=callback, priority=priority))
            return len(self.requests)
        self.window.renderer.request_render = request
        self.window.show()
        self.window.engine.open(self.source)
        self.window.refresh()
        QTest.qWait(5)
        self.window.thumb_timer.stop()

    def make_pdf(self, name, count, sizes=None):
        path = Path(self.files.name) / name
        with fitz.open() as document:
            for index in range(count):
                width, height = sizes[index] if sizes else (400, 500)
                page = document.new_page(width=width, height=height)
                page.insert_text((35, 60), f'{name} page {index + 1}', fontsize=14)
            document.save(path)
        return path

    def tearDown(self):
        window = self.window
        window.thumb_timer.stop()
        window.view.clear_page()
        window.inline_context = None
        window.engine.dirty = False
        window.close()
        if window.engine.doc is not None:
            window.engine.doc.close()
            window.engine.doc = None
        window.deleteLater()
        self.requests.clear()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def request_visible(self):
        start = len(self.requests)
        self.window.render_thumbnails()
        self.window.thumb_timer.stop()
        return [entry for entry in self.requests[start:] if entry['priority'] == 'thumbnail']

    def install_visible(self, color=(255, 0, 0)):
        requests = self.request_visible()
        self.assertTrue(requests)
        for entry in requests:
            entry['callback'](raster(*color))
        return requests

    def change_current_page(self):
        self.window.engine.add_note(self.window.index, (250, 300), 'changed')
        self.window.refresh(preserve_view=True)
        self.window.thumb_timer.stop()
        self.assertFalse(self.errors)

    def test_content_edit_preserves_items_selection_scroll_and_old_icons_until_ready(self):
        window = self.window
        window.pages.setCurrentRow(8)
        QTest.qWait(5)
        window.pages.item(9).setSelected(True)
        visible = self.install_visible()
        row = visible[0]['page']
        old_item = window.pages.item(row)
        old_icon = old_item.icon().cacheKey()
        items = [window.pages.item(index) for index in range(window.pages.count())]
        selected = [window.pages.row(item) for item in window.pages.selectedItems()]
        scroll = window.pages.verticalScrollBar().value()
        self.change_current_page()
        self.assertEqual(window.pages.verticalScrollBar().value(), scroll)
        self.assertEqual([window.pages.row(item) for item in window.pages.selectedItems()], selected)
        self.assertTrue(all(window.pages.item(index) is item for index, item in enumerate(items)))
        self.assertEqual(old_item.icon().cacheKey(), old_icon)
        self.assertEqual(window._thumb_cache[row].cacheKey(), old_icon)
        self.assertNotIn(row, window._thumb_versions)
        replacement = next(entry for entry in self.request_visible() if entry['page'] == row)
        self.assertEqual(old_item.icon().cacheKey(), old_icon)
        replacement['callback'](raster(0, 255, 0))
        self.assertNotEqual(old_item.icon().cacheKey(), old_icon)
        self.assertEqual(old_item.icon().pixmap(2, 2).toImage().pixelColor(0, 0).green(), 255)
        self.assertEqual(window._thumb_versions[row], (window.engine.revision, window.pages.thumbnail_key(row)))

    def test_late_old_revision_cannot_replace_retained_or_new_thumbnail(self):
        initial = self.install_visible()
        row = initial[0]['page']
        item = self.window.pages.item(row)
        original = item.icon().cacheKey()
        self.window.invalidate_thumbnails()
        delayed = next(entry for entry in self.request_visible() if entry['page'] == row)
        self.change_current_page()
        latest = next(entry for entry in self.request_visible() if entry['page'] == row)
        delayed['callback'](raster(0, 0, 255))
        self.assertEqual(item.icon().cacheKey(), original)
        latest['callback'](raster(0, 255, 0))
        current = item.icon().cacheKey()
        delayed['callback'](raster(255, 0, 255))
        self.assertEqual(item.icon().cacheKey(), current)

    def test_failed_replacement_keeps_previous_thumbnail_and_can_retry(self):
        initial = self.install_visible()
        row = initial[0]['page']
        item = self.window.pages.item(row)
        original = item.icon().cacheKey()
        self.change_current_page()
        latest = next(entry for entry in self.request_visible() if entry['page'] == row)
        latest['callback']({'error': 'worker stopped'})
        self.assertEqual(item.icon().cacheKey(), original)
        self.assertNotIn(row, self.window._thumb_versions)
        retry = next(entry for entry in self.request_visible() if entry['page'] == row)
        retry['callback'](raster(0, 255, 0))
        self.assertNotEqual(item.icon().cacheKey(), original)

    def test_new_document_with_same_page_count_rebuilds_and_rejects_old_result(self):
        initial = self.install_visible()
        row = initial[0]['page']
        old_item = self.window.pages.item(row)
        self.window.invalidate_thumbnails()
        delayed = next(entry for entry in self.request_visible() if entry['page'] == row)
        new_source = self.make_pdf('other.pdf', 60)
        self.window.engine.open(new_source)
        # Even a mistaken preserve request cannot carry another document's
        # thumbnails over when its page count and geometry happen to match.
        self.window.refresh(preserve_view=True)
        self.window.thumb_timer.stop()
        self.assertIsNot(self.window.pages.item(row), old_item)
        self.assertTrue(self.window.pages.item(row).icon().isNull())
        delayed['callback'](raster(0, 255, 0))
        self.assertTrue(self.window.pages.item(row).icon().isNull())
        self.assertFalse(self.window._thumb_cache)

    def test_structural_reorder_rebuilds_instead_of_relabeling_old_icons(self):
        initial = self.install_visible()
        row = initial[0]['page']
        old_item = self.window.pages.item(row)
        self.window.engine.reorder(list(reversed(range(self.window.engine.page_count))))
        self.window.refresh()
        self.window.thumb_timer.stop()
        self.assertIsNot(self.window.pages.item(row), old_item)
        self.assertTrue(self.window.pages.item(row).icon().isNull())
        initial[0]['callback'](raster(0, 255, 0))
        self.assertTrue(self.window.pages.item(row).icon().isNull())

    def test_lru_retains_at_most_48_icons_and_visible_work_remains_low_priority(self):
        window = self.window
        bitmap = QPixmap(2, 2)
        bitmap.fill(QColor('red'))
        for row in range(48):
            icon = QIcon(bitmap)
            window._thumb_cache[row] = icon
            window._thumb_versions[row] = (window.engine.revision, window.pages.thumbnail_key(row))
            window.pages.item(row).setIcon(icon)
        window.pages.setCurrentRow(54)
        QTest.qWait(5)
        requests = self.request_visible()
        self.assertTrue(requests)
        self.assertLessEqual(len(requests), 8)
        self.assertTrue(all(entry['priority'] == 'thumbnail' for entry in requests))
        for entry in requests:
            entry['callback'](raster(0, 255, 0))
        self.assertEqual(len(window._thumb_cache), 48)
        self.assertEqual(len(window._thumb_versions), 48)
        self.assertNotIn(0, window._thumb_cache)
        self.assertTrue(window.pages.item(0).icon().isNull())

    def test_mixed_page_ratios_resize_and_rotate_without_blanking_existing_icons(self):
        window = self.window
        path = self.make_pdf('mixed.pdf', 3, [(640, 360), (420, 594), (400, 400)])
        window.engine.open(path)
        window.refresh()
        QTest.qWait(30)
        sizes = [window.pages.thumbnail_size(row) for row in range(3)]
        self.assertEqual(len({size.width() for size in sizes}), 1)
        self.assertLess(sizes[0].height(), sizes[2].height())
        self.assertLess(sizes[2].height(), sizes[1].height())
        self.install_visible()
        row = 0
        item = window.pages.item(row)
        old_icon = item.icon().cacheKey()
        window.invalidate_thumbnails()
        delayed = next(entry for entry in self.request_visible() if entry['page'] == row)
        window.workspace_splitter.setSizes([265, 700])
        QTest.qWait(30)
        self.assertNotEqual(window.pages.thumbnail_size(row).width(), sizes[row].width())
        self.assertEqual(item.icon().cacheKey(), old_icon)
        delayed['callback'](raster(0, 0, 255))
        self.assertEqual(item.icon().cacheKey(), old_icon)
        latest = next(entry for entry in self.request_visible() if entry['page'] == row)
        self.assertNotEqual(latest['scale'], delayed['scale'])
        latest['callback'](raster(0, 255, 0))
        current = item.icon().cacheKey()
        self.assertNotEqual(current, old_icon)
        self.assertEqual(window.pages.thumbnail_size(row).height(),
                         round(window.pages.thumbnail_size(row).width() * 360 / 640))
        window.rotate_selected()
        self.assertIs(window.pages.item(row), item)
        self.assertEqual(item.icon().cacheKey(), current)
        self.assertEqual(window.pages.thumbnail_size(row).height(),
                         round(window.pages.thumbnail_size(row).width() * 640 / 360))
        self.assertFalse(self.errors)


if __name__ == '__main__':
    unittest.main(verbosity=2)
