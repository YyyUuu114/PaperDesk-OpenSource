"""Marker shapes through the real PageView mouse and keyboard handlers."""
import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, QRectF, Qt
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from canvas import PageView


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)


class MarkerShapeTests(unittest.TestCase):
    def setUp(self):
        self.document = fitz.open()
        self.document.new_page(width=400, height=300)
        self.document.new_page(width=380, height=280)
        self.view = PageView()
        self.view.resize(650, 490)
        self.view.show()
        APP.processEvents()
        self.open_page(0)
        self.strokes = QSignalSpy(self.view.strokeFinished)
        self.rects = QSignalSpy(self.view.markerRectDrawn)
        self.regions = QSignalSpy(self.view.region)
        self.view.set_interaction_mode('highlight')

    def tearDown(self):
        self.view.clear_page()
        self.view.close()
        self.view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.document.close()

    def open_page(self, index):
        page = self.document[index]
        self.view.set_page_source(page.rect, lambda scale, clip: page.get_pixmap(
            matrix=fitz.Matrix(scale, scale), clip=fitz.Rect(clip)))
        APP.processEvents()
        self.assertFalse(self.view.page_transition_pending)

    def point(self, xy):
        return self.view.mapFromScene(QPointF(*xy))

    def mapped(self, xy):
        point = self.view.mapToScene(self.point(xy))
        return point.x(), point.y()

    def press(self, xy):
        QTest.mousePress(self.view.viewport(), Qt.MouseButton.LeftButton, pos=self.point(xy))

    def move(self, xy):
        QTest.mouseMove(self.view.viewport(), pos=self.point(xy))

    def release(self, xy):
        QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, pos=self.point(xy))

    def assert_clean(self):
        self.assertIsNone(self.view.start)
        self.assertIsNone(self.view.box)
        self.assertIsNone(self.view._stroke_item)
        self.assertFalse(self.view._stroke_previews)

    def test_freehand_preserves_bends_and_existing_signal(self):
        self.assertEqual(self.view.marker_shape, 'free')
        path = [(70, 100), (120, 160), (150, 100), (220, 180)]
        self.press(path[0])
        for point in path[1:]:
            self.move(point)
        self.release(path[-1])
        self.assertEqual(self.strokes.count(), 1)
        self.assertEqual(self.strokes.at(0)[0], [self.mapped(xy) for xy in path])
        self.assertEqual(self.rects.count(), 0)
        self.assert_clean()

    def test_line_replaces_intermediate_points_and_clamps_its_release(self):
        self.view.set_marker_shape('line')
        start, visible_end, release = (200, 130), (40, 190), (-16, 310)
        self.press(start)
        self.move((240, 250))
        self.move(visible_end)
        path = self.view._stroke_item.path()
        self.assertEqual(path.elementCount(), 2)
        self.assertEqual((path.elementAt(0).x, path.elementAt(0).y), self.mapped(start))
        self.assertEqual((path.elementAt(1).x, path.elementAt(1).y), self.mapped(visible_end))
        self.release(release)
        self.assertEqual(self.strokes.count(), 1)
        self.assertEqual(self.strokes.at(0)[0], [self.mapped(start), (0., 300.)])
        self.assertEqual(self.rects.count(), 0)
        self.assert_clean()

    def test_rectangle_previews_reversed_drag_and_emits_final_clamped_bounds(self):
        self.view.set_marker_shape('rect')
        start, preview, release = (220, 150), (80, 40), (-12, -14)
        self.press(start)
        self.move(preview)
        frame = self.view.box
        self.assertEqual(frame.rect(), QRectF(QPointF(*self.mapped(preview)), QPointF(*self.mapped(start))))
        self.assertLess(frame.brush().color().alphaF(), 1.)
        self.assertGreater(frame.brush().color().alphaF(), 0.)
        self.assertEqual(self.rects.count(), 0)
        self.release(release)
        self.assertEqual(self.rects.count(), 1)
        self.assertEqual(self.rects.at(0)[0], (0., 0., *self.mapped(start)))
        self.assertEqual(self.regions.count(), 0)
        self.assertEqual(self.strokes.count(), 0)
        self.assert_clean()

    def test_shape_changes_and_cancellation_do_not_emit_stale_signals(self):
        for shape in ('line', 'rect'):
            for cancel in (lambda: QTest.keyClick(self.view, Qt.Key.Key_Escape),
                           lambda: self.view.set_interaction_mode('select'),
                           lambda: self.open_page(1),
                           lambda: self.view.set_marker_shape('free')):
                self.view.set_interaction_mode('highlight')
                self.view.set_marker_shape(shape)
                self.press((80, 60))
                self.move((180, 200))
                self.assertTrue(self.view.box is not None or self.view._stroke_item is not None)
                cancel()
                self.release((180, 200))
                self.assert_clean()
        self.assertEqual(self.rects.count(), 0)
        self.assertEqual(self.strokes.count(), 0)

    def test_clicks_and_gestures_that_start_outside_page_do_not_annotate(self):
        for shape in ('line', 'rect'):
            self.view.set_marker_shape(shape)
            for start, end in (((100, 100), (100, 100)), ((-10, 100), (130, 190))):
                self.press(start)
                self.move(end)
                self.release(end)
                self.assert_clean()
        self.assertEqual(self.strokes.count(), 0)
        self.assertEqual(self.rects.count(), 0)

    def test_magnified_rectangle_under_one_pdf_point_keeps_tool_active(self):
        self.view.set_marker_shape('rect')
        self.view.zoom(4)
        viewport = self.view.viewport()
        start = viewport.rect().center()
        for offset in (QPoint(1, 50), QPoint(50, 1)):
            with self.subTest(offset=offset):
                end = start + offset
                QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=start)
                QTest.mouseMove(viewport, pos=end)
                preview = self.view.box.rect()
                self.assertGreater(min(preview.width(), preview.height()), 0)
                self.assertLess(min(preview.width(), preview.height()), 1)
                QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=end)
                self.assert_clean()
                self.assertEqual(self.view.mode, 'highlight')
                self.assertEqual(self.rects.count(), 0)


if __name__ == '__main__':
    unittest.main()
