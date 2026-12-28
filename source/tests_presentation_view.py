"""Presentation rendering, window lifetime and input using synthetic PDFs."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import hashlib
from pathlib import Path
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

import pymupdf as fitz
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from presentation_view import PresentationView


QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)


class PresentationTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "slides.pdf"
        self.doc = self.enterContext(fitz.open())
        for color in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
            page = self.doc.new_page(width=400, height=300)
            page.draw_rect(page.rect, fill=color, color=None)
        page = self.doc[1]
        note = page.add_rect_annot((70, 68, 130, 100))
        note.set_colors(fill=(1, 0, 1))
        note.update()
        page.set_cropbox(fitz.Rect(50, 40, 350, 220))
        page.set_rotation(90)
        self.doc.save(self.path)
        self.original = hashlib.sha256(self.path.read_bytes()).digest()
        self.parent = QWidget()
        self.parent.show()
        self.view = PresentationView(self.parent, path=self.path, password="", page_count=3,
                                     start_page=1, page_size=self.size_of)

    def size_of(self, index):
        bounds = self.doc[index].rect
        return bounds.width, bounds.height

    def tearDown(self):
        if not self.view._closed:
            self.view.close()
        self.parent.close()
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), self.original)

    def wait_for(self, predicate):
        deadline = monotonic() + 15
        while not predicate():
            self.assertLess(monotonic(), deadline)
            QTest.qWait(10)

    def test_actual_raster_preserves_crop_rotation_annotation_and_black_margins(self):
        v = self.view
        v.start()
        self.wait_for(lambda: v._image is not None)
        self.assertTrue(v.isFullScreen())
        self.assertEqual(v.windowModality(), Qt.WindowModality.WindowModal)
        self.assertEqual(v.page_index, 1)
        self.assertEqual(self.size_of(1), (180, 300))
        v.controls.hide()
        image = v.grab().toImage()
        w, h = image.width(), image.height()
        scale = min(w / 180, h / 300)
        left, top = (w - 180 * scale) / 2, (h - 300 * scale) / 2
        self.assertGreater(max(left, top), 5)
        self.assertEqual(image.pixelColor(1, 1).name(), "#000000")
        ref = self.doc[1].get_pixmap(annots=True)
        # Compare displayed pixels throughout the oriented page, including the
        # magenta annotation. A missing annotation, uncropped or mirrored page fails.
        colors = set()
        for x in range(5, 180, 10):
            for y in range(5, 300, 10):
                expected = ref.pixel(x, y)
                if expected not in ((0, 255, 0), (255, 0, 255)):
                    continue
                if any(ref.pixel(x+dx, y+dy) != expected for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))):
                    continue
                colors.add(expected)
                actual = image.pixelColor(int(left + (x + .5)*scale), int(top + (y + .5)*scale))
                self.assertEqual(actual.getRgb()[:3], expected)
        self.assertEqual(colors, {(0, 255, 0), (255, 0, 255)})
        evidence = os.environ.get("PAPERDESK_SHOW_SCREENSHOT")
        if evidence:
            self.assertTrue(image.save(evidence))
            print(f"Qt={QT.platformName()} window={v.width()}x{v.height()} DPR={v.devicePixelRatioF()}")

    def test_mouse_keyboard_wheel_bounds_and_close_after_worker_release(self):
        v = self.view
        events = []
        v.closed.connect(lambda: events.append(v.renderer._shutdown_complete))
        v.start()
        QTest.mouseClick(v, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
        self.assertEqual(v.page_index, 2)
        QTest.keyClick(v, Qt.Key.Key_PageDown)
        self.assertEqual(v.page_index, 2)
        QTest.keyClick(v, Qt.Key.Key_Home)
        QTest.mouseClick(v, Qt.MouseButton.RightButton, pos=QPoint(20, 20))
        self.assertEqual(v.page_index, 0)
        event = QWheelEvent(QPointF(20,20), QPointF(20,20), QPoint(), QPoint(0,-120),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                            Qt.ScrollPhase.NoScrollPhase, False)
        QT.sendEvent(v, event)
        self.assertEqual(v.page_index, 1)
        v.previous.click()
        self.assertEqual(v.page_index, 0)
        QTest.keyClick(v, Qt.Key.Key_End)
        self.wait_for(lambda: v._image is not None)
        self.assertEqual(v._image.toImage().pixelColor(10,10).name(), "#0000ff")
        QTest.keyClick(v, Qt.Key.Key_Escape)
        self.assertEqual(events, [True])
        self.assertTrue(self.parent.isVisible())

    def test_real_worker_reopens_failed_source_on_retry(self):
        v = self.view
        moved = self.path.with_suffix(".moved")
        self.path.rename(moved)
        try:
            v.start()
            self.wait_for(lambda: v._failed)
        finally:
            moved.rename(self.path)
        QTest.keyClick(v, Qt.Key.Key_R)
        self.wait_for(lambda: v._image is not None)
        self.assertEqual(v.page_index, 1)
        self.assertFalse(v._message)

    def test_retry_starts_worker_after_repeated_process_failure(self):
        v = self.view
        v.start()
        for attempt in range(2):
            process = v.renderer._process
            self.assertTrue(process.waitForStarted(5000))
            process.kill()
            if attempt == 0:
                self.wait_for(lambda: v.renderer._process is not process)
        self.wait_for(lambda: v._failed)
        QTest.keyClick(v, Qt.Key.Key_R)
        self.wait_for(lambda: v._image is not None)
        self.assertFalse(v._message)

    def test_stale_results_retry_and_late_response_after_exit(self):
        v = self.view
        deliveries = []

        def request(page, scale, clip, callback):
            deliveries.append(callback)

        with patch.object(v.renderer, "set_document"), patch.object(v.renderer, "request_render", request):
            v.start()
            self.wait_for(lambda: bool(deliveries))
            self.assertFalse(v._message)
            self.wait_for(lambda: v._message == "正在显示…")
            first = deliveries[-1]
            deliveries.clear()
            v.go(2)
            self.assertFalse(v._message)
            self.wait_for(lambda: bool(deliveries))
            deliveries[-1]({"error": "fixture"})
            self.assertIn("重试", v._message)
            deliveries.clear()
            QTest.keyClick(v, Qt.Key.Key_R)
            self.wait_for(lambda: bool(deliveries))
            frame = dict(width=1, height=1, stride=3, samples=b"\x00\x00\xff")
            deliveries[-1](frame)
            first({"error": "stale"})
            self.assertIsNotNone(v._image)
            self.assertFalse(v._message)
            v.close()
            deliveries[-1](frame)
            self.assertIsNone(v._image)
