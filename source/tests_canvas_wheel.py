"""Real Qt wheel input on disposable PDF pages and live canvas widgets."""
import hashlib
import json
from pathlib import Path
import unittest

import pymupdf as fitz
from PySide6.QtCore import Qt, QPoint, QPointF, QCoreApplication, QEvent
from PySide6.QtGui import QWheelEvent, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from canvas import PageView


APP = QApplication.instance() or QApplication([])
QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'canvas_wheel'


class CanvasWheelTests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        self.document = fitz.open()
        for number, size in enumerate(((600, 900), (600, 1200), (900, 450)), 1):
            page = self.document.new_page(width=size[0], height=size[1])
            page.insert_text((65, 80), f'Wheel navigation / page {number}', fontsize=24)
            for line in range(130, int(size[1]) - 40, 45):
                page.insert_text((65, line), f'Reading line at y = {line}', fontsize=15)
        self.original = hashlib.sha256(self.document.tobytes(no_new_id=True)).digest()
        self.view = PageView()
        self.view.resize(900, 700)
        self.view.show()
        APP.processEvents()
        self.steps, self.commits, self.outside = [], [], []
        self.view.pageStepRequested.connect(self.steps.append)
        self.view.inlineCommit.connect(self.commits.append)
        self.view.outsideClick.connect(lambda: self.outside.append(True))
        self.load(0)

    def tearDown(self):
        self.assertFalse(self.commits)
        self.assertFalse(self.outside)
        self.assertEqual(hashlib.sha256(self.document.tobytes(no_new_id=True)).digest(), self.original)
        self.view.close()
        self.view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        APP.processEvents()
        self.document.close()

    def load(self, index):
        self.index = index
        page = self.document[index]
        self.view.set_page_source(page.rect, lambda scale, clip:
            page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=fitz.Rect(clip)))
        APP.processEvents()

    def wheel(self, y=-120, *, x=0, pixel=False, phase=Qt.ScrollPhase.NoScrollPhase,
              modifiers=Qt.KeyboardModifier.NoModifier, buttons=Qt.MouseButton.NoButton,
              target=None, position=None, inverted=False):
        target = target or self.view.viewport()
        point = QPointF(position or target.rect().center())
        delta = QPoint(x, y)
        event = QWheelEvent(point, QPointF(target.mapToGlobal(point.toPoint())),
                            delta if pixel else QPoint(), QPoint() if pixel else delta,
                            buttons, modifiers, phase, inverted)
        QCoreApplication.sendEvent(target, event)
        APP.processEvents()
        return event

    def zoomed(self):
        self.view.zoom(2.5)
        APP.processEvents()
        bar = self.view.verticalScrollBar()
        self.assertGreater(bar.maximum(), bar.minimum())
        return bar

    def connect_navigation(self):
        def navigate(step):
            index = self.index + step
            if 0 <= index < len(self.document):
                self.load(index)
                self.view.scroll_to_page_edge(step)
        self.view.pageStepRequested.connect(navigate)

    def test_fit_page_detents_emit_one_step_each_and_keep_source_until_host_acts(self):
        generation = self.view._source_generation
        image = self.view._raster_item.pixmap().cacheKey()
        self.wheel(-120)
        self.wheel(-360)
        self.wheel(120)
        self.assertEqual(self.steps, [1, 1, -1])
        self.assertEqual(self.view._source_generation, generation)
        self.assertEqual(self.view._raster_item.pixmap().cacheKey(), image)

    def test_scroll_to_bottom_then_require_another_outward_event(self):
        bar = self.zoomed()
        bar.setValue(bar.maximum() - 1)
        self.wheel(-120)
        self.assertEqual(bar.value(), bar.maximum())
        self.assertFalse(self.steps)
        self.wheel(-120)
        self.assertEqual(self.steps, [1])
        bar.setValue(bar.minimum() + 1)
        self.wheel(120)
        self.assertEqual(bar.value(), bar.minimum())
        self.assertEqual(self.steps, [1])
        self.wheel(120)
        self.assertEqual(self.steps, [1, -1])

    def test_pixel_input_scrolls_exact_distance_before_navigation_threshold(self):
        bar = self.zoomed()
        bar.setValue((bar.maximum() + bar.minimum()) // 2)
        before = bar.value()
        self.wheel(-40, pixel=True)
        self.assertEqual(bar.value(), before + 40)
        self.assertFalse(self.steps)
        bar.setValue(bar.maximum() - 5)
        self.wheel(-40, pixel=True)
        self.assertEqual(bar.value(), bar.maximum())
        self.assertFalse(self.steps)
        self.wheel(-30, pixel=True)
        self.assertFalse(self.steps)
        self.wheel(-30, pixel=True)
        self.assertEqual(self.steps, [1])

    def test_phased_touchpad_and_momentum_turn_only_one_page(self):
        self.connect_navigation()
        self.wheel(0, pixel=True, phase=Qt.ScrollPhase.ScrollBegin)
        for _ in range(8):
            self.wheel(-20, pixel=True, phase=Qt.ScrollPhase.ScrollUpdate)
        self.wheel(0, pixel=True, phase=Qt.ScrollPhase.ScrollUpdate)
        QTest.qWait(260)
        self.wheel(-100, pixel=True, phase=Qt.ScrollPhase.ScrollUpdate)
        for _ in range(8):
            self.wheel(-50, pixel=True, phase=Qt.ScrollPhase.ScrollMomentum)
        self.assertEqual(self.steps, [1])
        self.assertEqual(self.index, 1)
        self.wheel(0, pixel=True, phase=Qt.ScrollPhase.ScrollEnd)
        self.wheel(0, pixel=True, phase=Qt.ScrollPhase.ScrollBegin)
        self.wheel(-60, pixel=True, phase=Qt.ScrollPhase.ScrollUpdate)
        self.assertEqual(self.steps, [1, 1])
        self.assertEqual(self.index, 2)

    def test_unphased_high_resolution_angle_and_pixel_gestures_are_coalesced(self):
        for _ in range(12):
            self.wheel(-30)
        self.assertEqual(self.steps, [1])
        QTest.qWait(260)
        self.wheel(-60, pixel=True)
        for _ in range(8):
            self.wheel(-60, pixel=True)
        self.assertEqual(self.steps, [1, 1])
        QTest.qWait(260)
        self.wheel(-60, pixel=True)
        self.assertEqual(self.steps, [1, 1, 1])

    def test_direction_change_discards_previous_partial_distance(self):
        self.wheel(-90)
        self.wheel(60)
        self.assertFalse(self.steps)
        self.wheel(60)
        self.assertEqual(self.steps, [-1])
        self.wheel(-120)
        self.assertEqual(self.steps, [-1, 1])

    def test_momentum_without_user_update_never_changes_page(self):
        self.wheel(-300, pixel=True, phase=Qt.ScrollPhase.ScrollMomentum)
        self.wheel(240, phase=Qt.ScrollPhase.ScrollMomentum)
        self.assertFalse(self.steps)

    def test_horizontal_shift_and_ctrl_never_request_navigation(self):
        for modifiers in (Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.ControlModifier,
                          Qt.KeyboardModifier.AltModifier):
            self.wheel(-120, modifiers=modifiers)
            self.wheel(-120, pixel=True, modifiers=modifiers)
        self.wheel(0, x=-120)
        self.wheel(-10, x=-100, pixel=True)
        self.assertFalse(self.steps)
        self.view.fit_page()
        self.view.zoom(4)
        APP.processEvents()
        horizontal = self.view.horizontalScrollBar()
        self.assertGreater(horizontal.maximum(), horizontal.minimum())
        horizontal.setValue(horizontal.minimum())
        self.wheel(0, x=-40, pixel=True)
        self.assertEqual(horizontal.value(), horizontal.minimum() + 40)
        self.assertFalse(self.steps)

    def test_natural_scrolling_uses_delivered_delta_without_double_inversion(self):
        self.wheel(-120, inverted=True)
        self.wheel(120, inverted=True)
        self.assertEqual(self.steps, [1, -1])

    def test_ctrl_zoom_accumulates_small_input_and_preserves_inline_draft(self):
        editor = self.view.begin_inline((65, 100, 400, 200), 'unsaved zoom draft')
        cursor = editor.textCursor()
        cursor.setPosition(3)
        cursor.setPosition(7, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        scale = self.view.transform().m11()
        ctrl = Qt.KeyboardModifier.ControlModifier
        for _ in range(3):
            self.wheel(30, modifiers=ctrl)
        self.assertAlmostEqual(self.view.transform().m11(), scale)
        self.wheel(30, modifiers=ctrl)
        self.assertAlmostEqual(self.view.transform().m11(), scale * 1.25)
        self.wheel(-60, pixel=True, modifiers=ctrl)
        self.assertAlmostEqual(self.view.transform().m11(), scale)
        self.assertFalse(self.steps)
        self.assertIs(self.view.inline_editor, editor)
        self.assertEqual(editor.toPlainText(), 'unsaved zoom draft')
        self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), (3, 7))

    def test_inline_draft_retains_caret_and_text_for_both_wheel_targets(self):
        editor = self.view.begin_inline((65, 100, 400, 200), 'unsaved draft\nsecond line')
        cursor = editor.textCursor()
        cursor.setPosition(2)
        cursor.setPosition(8, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        for target in (self.view.viewport(), editor.viewport()):
            self.wheel(-120, target=target)
            self.wheel(-120, pixel=True, target=target)
        self.assertFalse(self.steps)
        self.assertEqual(editor.toPlainText(), 'unsaved draft\nsecond line')
        self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), (2, 8))
        self.view.set_interaction_mode('pan')
        self.wheel(-120)
        self.assertFalse(self.steps)
        self.assertTrue(self.view.has_inline)

    def test_active_drag_drawing_and_mouse_buttons_are_protected(self):
        for mode in ('pan', 'region', 'highlight', 'text'):
            self.view.set_interaction_mode(mode)
            center = self.view.mapFromScene(QPointF(250, 250))
            QTest.mousePress(self.view.viewport(), Qt.MouseButton.LeftButton, pos=center)
            self.wheel(-120, position=center)
            self.wheel(-120, buttons=Qt.MouseButton.LeftButton, position=center)
            self.assertFalse(self.steps, mode)
            self.view.cancel_gesture()
            QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, pos=center)

    def test_empty_canvas_and_document_boundaries_preserve_visible_page(self):
        self.connect_navigation()
        first = self.view._raster_item.pixmap().cacheKey()
        self.wheel(120)
        self.assertEqual(self.index, 0)
        self.assertEqual(self.view._raster_item.pixmap().cacheKey(), first)
        self.load(2)
        last = self.view._raster_item.pixmap().cacheKey()
        self.wheel(-120)
        self.assertEqual(self.index, 2)
        self.assertEqual(self.view._raster_item.pixmap().cacheKey(), last)
        self.view.clear_page()
        count = len(self.steps)
        self.wheel(-120)
        self.assertEqual(len(self.steps), count)
        self.assertTrue(self.view.page_rect.isEmpty())

    def test_page_edge_anchor_survives_new_geometry_and_async_render(self):
        self.zoomed()
        scale = self.view.transform().m11()
        requests = []
        self.view.set_page_source((0, 0, 600, 1500),
                                  lambda *args: requests.append(args), async_renderer=True)
        self.view.scroll_to_page_edge(-1)
        APP.processEvents()
        bar = self.view.verticalScrollBar()
        self.assertEqual(bar.value(), bar.maximum())
        self.assertEqual(self.view.transform().m11(), scale)
        self.view.grab().save(str(QA / 'after-previous-page-bottom.png'))
        self.view.set_page_source((0, 0, 900, 700),
                                  lambda *args: requests.append(args), async_renderer=True)
        self.view.scroll_to_page_edge(1)
        APP.processEvents()
        self.assertEqual(bar.value(), bar.minimum())
        self.assertEqual(self.view.transform().m11(), scale)

    def test_queued_anchor_cannot_reposition_a_different_page(self):
        bar = self.zoomed()
        self.view.scroll_to_page_edge(-1)
        self.load(1)
        expected = (bar.minimum() + bar.maximum()) // 2
        bar.setValue(expected)
        APP.processEvents()
        self.assertEqual(bar.value(), expected)

    def test_layout_animation_defers_rasters_and_keeps_fit_transform_live(self):
        requests = []
        self.view.set_layout_animation_active(True)
        self.view.set_page_source((0, 0, 600, 900),
                                  lambda *args: requests.append(args), async_renderer=True)
        initial_scale = self.view.transform().m11()
        for width in (650, 750, 850):
            self.view.resize(width, 600)
            APP.processEvents()
            self.view.flush_render(force=True)
            QTest.qWait(90)
        self.assertNotEqual(self.view.transform().m11(), initial_scale)
        self.assertFalse(requests)
        self.assertFalse(self.view._render_timer.isActive())
        self.view.set_layout_animation_active(False)
        self.view.set_layout_animation_active(False)
        QTest.qWait(110)
        self.assertEqual(len(requests), 1)
        self.assertFalse(self.view._render_timer.isActive())

    def test_layout_animation_keeps_zoom_draft_and_pending_render(self):
        requests, cancelled = [], []
        def render(scale, clip, done):
            requests.append((scale, clip, done))
            return lambda: cancelled.append(True)
        self.view.set_page_source((0, 0, 600, 900), render, async_renderer=True)
        requests[-1][2](dict(samples=b'\xff' * 12, width=2, height=2,
                            stride=6, x=0, y=0, alpha=False))
        self.view.zoom(2)
        self.view.flush_render()
        editor = self.view.begin_inline((65, 100, 400, 200), 'animation draft')
        scale = self.view.transform().m11()
        request_count, cancel_count = len(requests), len(cancelled)
        self.view.set_layout_animation_active(True)
        for width in (650, 750, 850):
            self.view.resize(width, 600)
            APP.processEvents()
            self.view.flush_render()
            QTest.qWait(90)
        self.assertEqual(len(requests), request_count)
        self.assertEqual(len(cancelled), cancel_count)
        self.assertEqual(self.view.transform().m11(), scale)
        self.assertIs(self.view.inline_editor, editor)
        self.assertEqual(editor.toPlainText(), 'animation draft')
        self.view.set_layout_animation_active(False)
        QTest.qWait(110)
        self.assertEqual(len(requests), request_count + 1)
        self.assertEqual(len(cancelled), cancel_count + 1)

    def test_screenshot_and_environment(self):
        self.view.grab().save(str(QA / 'after-fit.png'))
        self.connect_navigation()
        self.wheel(-120)
        self.view.grab().save(str(QA / 'after-wheel-next.png'))
        self.zoomed()
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().minimum())
        self.wheel(120)
        self.view.flush_render()
        APP.processEvents()
        self.view.grab().save(str(QA / 'after-wheel-previous-bottom.png'))
        (QA / 'display.json').write_text(json.dumps({
            'window_size': [self.view.width(), self.view.height()],
            'logical_dpi': self.view.logicalDpiX(),
            'device_pixel_ratio': self.view.devicePixelRatioF(),
            'qt_platform': APP.platformName(),
        }, indent=2), encoding='utf-8')


if __name__ == '__main__':
    unittest.main()
