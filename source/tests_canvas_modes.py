"""Real Qt viewport gestures for pan, glyph selection and persistent OCR regions."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf as fitz
from PySide6.QtCore import Qt, QPoint, QPointF, QCoreApplication, QEvent
from PySide6.QtGui import QAction, QKeySequence, QInputMethodEvent, QTextCursor, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from canvas import PageView
from text_geometry import PageTextGeometry


APP = QApplication.instance() or QApplication([])
for font_name in ('arial.ttf', 'msyh.ttc'):
    font_path = Path('C:/Windows/Fonts') / font_name
    if font_path.is_file():
        QFontDatabase.addApplicationFont(str(font_path))
QA = Path(__file__).resolve().parents[1] / '.build/qa/canvas_modes'


class CanvasModesTests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        self.doc = fitz.open()
        page = self.doc.new_page(width=600, height=450)
        page.insert_text((60, 90), 'Voltage and current remain stable.', fontsize=18)
        page.insert_text((60, 140), 'E = mc', fontsize=20)
        page.insert_text((125, 132), '2', fontsize=12)
        page.draw_line((60, 180), (300, 180), color=(0, 0, 0))
        self.page = self.doc[0]
        self.before = self.doc.tobytes(no_new_id=True)
        self.raster_before = hashlib.sha256(self.page.get_pixmap().samples).digest()
        self.view = PageView()
        self.view.resize(900, 700)
        self.view.show()
        APP.processEvents()
        self.load()
        self.regions, self.old_regions, self.picks, self.strokes, self.commits, self.outside = [], [], [], [], [], []
        self.view.regionSelected.connect(self.regions.append)
        self.view.region.connect(self.old_regions.append)
        self.view.picked.connect(self.picks.append)
        self.view.strokeFinished.connect(self.strokes.append)
        self.view.inlineCommit.connect(self.commits.append)
        self.view.outsideClick.connect(lambda: self.outside.append(True))

    def tearDown(self):
        self.view.close()
        self.view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        APP.processEvents()
        self.doc.close()

    def render(self, scale, clip):
        return self.page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=fitz.Rect(clip))

    def load(self):
        self.view.set_page_source(self.page.rect, self.render)
        APP.processEvents()

    def point(self, x, y):
        return self.view.mapFromScene(QPointF(x, y))

    def test_paper_edge_changes_only_margin_without_rendering_or_hit_target(self):
        view = self.view
        viewport = view.viewport()
        marked = viewport.grab().toImage()
        renders = view.render_count
        with patch('canvas.paint_paper_edges'):
            plain = viewport.grab().toImage()
        self.assertNotEqual(marked, plain)
        # Compare the live rendered glyphs and line throughout the page interior.
        dpr = marked.devicePixelRatio()
        box = view.mapFromScene(view.page_rect).boundingRect().adjusted(2, 2, -2, -2)
        crop = tuple(round(v*dpr) for v in (box.x(), box.y(), box.width(), box.height()))
        self.assertEqual(marked.copy(*crop), plain.copy(*crop))
        edge = view.mapFromScene(view.page_rect.bottomRight()) + QPoint(2, 2)
        self.assertIsNone(view.itemAt(edge))
        self.assertEqual(viewport.grab().toImage(), marked)
        self.assertEqual(view.render_count, renders)

    def test_paged_turn_and_reduced_motion_keep_raster_and_page_geometry(self):
        from types import SimpleNamespace
        view = self.view
        def display(row):
            view.set_page_source(self.page.rect, self.render, preview_context=(123, 1, row))
        with patch('canvas.motion_enabled', return_value=True):
            display(0)
            self.assertEqual(view._turn_direction, 0)
            point = self.point(60, 90)
            display(1)
            self.assertEqual(view._turn_direction, 1)
            self.assertEqual(self.point(60, 90), point)
            raster, rect = view.visible_page_raster()
            count = view.render_count
            live = view.viewport().grab().toImage()
            view._turn_animation.setCurrentTime(view._turn_animation.duration())
            self.assertEqual(view._turn_direction, 0)
            self.assertNotEqual(live, view.viewport().grab().toImage())
            self.assertEqual(view.visible_page_raster()[0].cacheKey(), raster.cacheKey())
            self.assertEqual(view.visible_page_raster()[1], rect)
            self.assertEqual(view.render_count, count)
            display(0)
            self.assertEqual(view._turn_direction, -1)
            display(0)
            self.assertEqual(view._turn_direction, 0)
            view.continuous = SimpleNamespace(enabled=True, clear=lambda: None, pages={},
                                              remember_current=lambda *args: None)
            try:
                display(1)
                self.assertEqual(view._turn_direction, 0)
            finally:
                del view.continuous
        with patch('canvas.motion_enabled', return_value=False):
            display(0)
            self.assertEqual(view._turn_direction, 0)
        view.clear_page()
        self.assertIsNone(view.visible_page_raster())

    def drag(self, start, end, release=True):
        viewport = self.view.viewport()
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(viewport, end, 10)
        if release:
            QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=end)
        APP.processEvents()

    def assert_no_edits(self):
        self.assertFalse(self.old_regions or self.picks or self.strokes or self.commits or self.outside)
        self.assertEqual(self.doc.tobytes(no_new_id=True), self.before)
        self.assertEqual(hashlib.sha256(self.page.get_pixmap().samples).digest(), self.raster_before)

    def assert_rect_close(self, actual, expected):
        for a, b in zip(actual, expected):
            self.assertAlmostEqual(a, b, delta=1.1 / self.view.transform().m11())

    def test_region_persists_reselects_and_uses_only_new_signal(self):
        self.view.set_interaction_mode('region')
        self.drag(self.point(280, 190), self.point(50, 60))
        self.assert_rect_close(self.view.selected_region(), (50, 60, 280, 190))
        self.assertEqual(self.regions[-1], self.view.selected_region())
        self.assertEqual(self.view.mode, 'region')
        self.assertTrue(self.view._region_item.isVisible())
        self.view.grab().save(str(QA / f'after-region-dpr{self.view.devicePixelRatioF():g}.png'))
        self.drag(self.point(100, 100), self.point(220, 160))
        self.assertEqual(len(self.regions), 3)
        self.assertIsNone(self.regions[1])
        self.assert_rect_close(self.view.selected_region(), (100, 100, 220, 160))
        self.view.clear_region_selection()
        self.assertIsNone(self.view.selected_region())
        self.assertIsNone(self.regions[-1])
        self.assert_no_edits()

    def test_region_clips_page_edges_and_ignores_empty_click(self):
        self.view.set_interaction_mode('region')
        self.drag(self.point(300, 200), self.point(630, 475))
        self.assert_rect_close(self.regions[-1], (300, 200, 600, 450))
        self.view.clear_region_selection()
        QTest.mouseClick(self.view.viewport(), Qt.MouseButton.LeftButton, pos=self.point(80, 80))
        self.assertIsNone(self.view.selected_region())
        self.assertEqual(len(self.regions), 2)
        self.assert_no_edits()

    def test_region_zoom_dpi_and_rotated_coordinates(self):
        for rotation in (0, 90, 180, 270):
            self.page.set_rotation(rotation)
            self.load()
            self.view.set_interaction_mode('region')
            source = fitz.Rect(70, 70, 240, 150)
            displayed = source * self.page.rotation_matrix
            self.drag(self.point(displayed.x0, displayed.y0), self.point(displayed.x1, displayed.y1))
            selected = self.view.selected_region()
            self.assert_rect_close(selected, tuple(displayed))
            restored = fitz.Rect(selected) * self.page.derotation_matrix
            self.assert_rect_close(tuple(restored), tuple(source))
            self.view.zoom(1.3)
            QCoreApplication.sendEvent(self.view.viewport(), QEvent(QEvent.Type.DevicePixelRatioChange))
            self.view.flush_render()
            self.assertEqual(self.view.selected_region(), selected)
            self.view.fit_page()
        self.assertFalse(self.old_regions or self.picks or self.strokes or self.commits)

    def test_quick_region_keyboard_rotations_zoom_and_page_clear(self):
        actions = []
        self.view.regionAction.connect(lambda action, bounds: actions.append((action, bounds)))
        source = fitz.Rect(70, 70, 240, 150)
        self.view.set_interaction_mode('region_select')
        for rotation in (0, 90, 180, 270):
            self.page.set_rotation(rotation)
            self.load()
            shown = source * self.page.rotation_matrix
            self.drag(self.point(shown.x1, shown.y1), self.point(shown.x0, shown.y0))
            bar = self.view._quick_region_bar
            self.assertTrue(bar.isVisible())
            self.assertIsNone(self.view.selected_region())
            self.assertTrue(self.view.viewport().rect().contains(bar.geometry()))
            QTest.keyClick(self.view.viewport(), Qt.Key.Key_Tab)
            focused = APP.focusWidget()
            self.assertIsInstance(focused, QPushButton)
            self.assertEqual(focused.property('selectionAction'), 'highlight')
            QTest.keyClick(focused, Qt.Key.Key_Space)
            self.assertEqual(actions[-1][0], 'highlight')
            self.assert_rect_close(tuple(fitz.Rect(actions[-1][1]) * self.page.derotation_matrix), tuple(source))
            self.assertFalse(bar.isVisible())

        self.view.fit_page()
        self.drag(self.point(70, 80), self.point(245, 156))
        QTest.keyClick(self.view.viewport(), Qt.Key.Key_Tab)
        QTest.keyClick(APP.focusWidget(), Qt.Key.Key_Escape)
        self.assertIsNone(self.view._quick_region_item)
        self.assertFalse(bar.isVisible())

        if os.environ.get('PAPERDESK_CAPTURE_PD211'):
            evidence = QA.parent / 'canvas_modes' / 'region'
            evidence.mkdir(parents=True, exist_ok=True)
            ratio = self.view.devicePixelRatioF()
            formula = fitz.Rect(52, 108, 170, 157) * self.page.rotation_matrix
            self.drag(self.point(formula.x0, formula.y0), self.point(formula.x1, formula.y1))
            self.assertTrue(self.view.grab().save(str(evidence / f'region-actions-dpr{ratio:g}.png')))
            self.view.mark_region_tagged()
            self.assertTrue(self.view.grab().save(str(evidence / f'region-tagged-dpr{ratio:g}.png')))

        for dismiss in (lambda: self.view.zoom(1.25), self.view.fit_page,
                        self.load, lambda: self.view.replace_page_renderer(self.render),
                        lambda: self.view.set_interaction_mode('select')):
            self.view.fit_page()
            self.view.set_interaction_mode('region_select')
            self.drag(self.point(70, 80), self.point(245, 156))
            self.assertTrue(bar.isVisible())
            dismiss()
            self.assertIsNone(self.view._quick_region_item)
            self.assertFalse(bar.isVisible())
        self.assertEqual(len(actions), 4)
        self.assertFalse(self.regions or self.old_regions or self.picks or self.commits)

    def test_zoomed_region_escape_notifies_once_after_overlay_removal(self):
        self.view.zoom(2)
        APP.processEvents()
        self.view.centerOn(QPointF(200, 140))
        self.view.set_interaction_mode('region')
        self.drag(self.point(100, 90), self.point(240, 180))
        self.assert_rect_close(self.view.selected_region(), (100, 90, 240, 180))
        observed = []
        self.view.regionSelected.connect(lambda payload: observed.append((payload, self.view.selected_region())))
        QTest.keyClick(self.view.viewport(), Qt.Key.Key_Escape)
        self.assertEqual(observed, [(None, None)])
        self.view.clear_region_selection()
        self.assertEqual(observed, [(None, None)])
        self.assertEqual(self.view.mode, 'region')
        self.assert_no_edits()

    def test_page_document_and_revision_clear_regions_and_pending_gestures(self):
        self.view.set_interaction_mode('region')
        for replace in (self.load, lambda: self.view.replace_page_renderer(self.render), self.view.clear_page):
            self.load()
            self.drag(self.point(50, 50), self.point(250, 160))
            replace()
            self.assertIsNone(self.view.selected_region())
        self.load()
        end = self.point(250, 160)
        self.drag(self.point(50, 50), end, release=False)
        self.view.replace_page_renderer(self.render)
        count = len(self.regions)
        QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, pos=end)
        self.assertEqual(len(self.regions), count)
        self.assertIsNone(self.view.box)

    def test_pan_zoom_scroll_clamps_and_changes_hand_cursor(self):
        self.view.zoom(3)
        APP.processEvents()
        self.view.set_interaction_mode('pan')
        h, v = self.view.horizontalScrollBar(), self.view.verticalScrollBar()
        h.setValue(h.maximum() // 2)
        v.setValue(v.maximum() // 2)
        before = h.value(), v.value()
        center = self.view.viewport().rect().center()
        QTest.mousePress(self.view.viewport(), Qt.MouseButton.LeftButton, pos=center)
        self.assertEqual(self.view.viewport().cursor().shape(), Qt.CursorShape.ClosedHandCursor)
        QTest.mouseMove(self.view.viewport(), center + QPoint(70, 55), 10)
        QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, pos=center + QPoint(70, 55))
        self.assertEqual((h.value(), v.value()), (before[0]-70, before[1]-55))
        self.assertEqual(self.view.viewport().cursor().shape(), Qt.CursorShape.OpenHandCursor)
        h.setValue(h.minimum())
        v.setValue(v.minimum())
        self.drag(center, center + QPoint(80, 80))
        self.assertEqual((h.value(), v.value()), (h.minimum(), v.minimum()))
        self.view.flush_render()
        self.view.grab().save(str(QA / f'after-pan-zoom-dpr{self.view.devicePixelRatioF():g}.png'))
        self.assert_no_edits()

    def test_escape_and_mode_switch_cancel_gestures_without_signals(self):
        for mode in ('pan', 'region'):
            self.view.set_interaction_mode(mode)
            self.drag(self.point(50, 50), self.point(200, 150), release=False)
            QTest.keyClick(self.view, Qt.Key.Key_Escape)
            QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, pos=self.point(200, 150))
            self.assertIsNone(self.view.start)
            self.assertIsNone(self.view._pan_position)
            self.assertIsNone(self.view.selected_region())
            self.assertEqual(self.view.mode, mode)
        self.view.set_interaction_mode('region')
        self.drag(self.point(50, 50), self.point(200, 150), release=False)
        self.view.set_interaction_mode('select')
        QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, pos=self.point(200, 150))
        self.assertFalse(self.regions)
        self.assert_no_edits()

    def test_mode_switch_and_basic_gestures_never_submit_draft(self):
        editor = self.view.begin_inline((60, 70, 360, 120), 'unsaved draft')
        for mode in ('pan', 'region', 'select', 'text'):
            self.view.set_interaction_mode(mode)
            self.assertIs(self.view.inline_editor, editor)
            self.assertEqual(self.view.inline_text(), 'unsaved draft')
            if mode in ('pan', 'region'):
                self.drag(self.point(80, 85), self.point(220, 150))
        self.assert_no_edits()

    def test_select_keeps_native_glyph_drag_keyboard_and_bitmap(self):
        geometry = PageTextGeometry(self.page.get_text('rawdict'), self.page.rotation_matrix)
        def picked(point):
            model = geometry.paragraph_at(point)
            if model:
                self.view.begin_original_selection(model)
        self.view.picked.connect(picked)
        self.view.set_interaction_mode('select')
        key = self.view._raster_item.pixmap().cacheKey()
        self.drag(self.point(61, 84), self.point(120, 84))
        self.assertTrue(self.view.has_original_selection)
        self.assertTrue(self.view.original_selection_payload()['text'])
        self.assertFalse(self.view.has_inline)
        QTest.keyClick(self.view.viewport(), Qt.Key.Key_Right)
        payload = self.view.original_selection_payload()
        self.assertEqual(payload['start'], payload['end'])
        self.assertEqual(self.view._raster_item.pixmap().cacheKey(), key)
        self.view.set_interaction_mode('pan')
        self.assertFalse(self.view.has_original_selection)
        self.assertEqual(self.doc.tobytes(no_new_id=True), self.before)

    def test_suspended_draft_rejects_keyboard_paste_ime_and_restores_caret(self):
        editor = self.view.begin_inline((60, 230, 360, 280), 'unsaved draft', font_family='Arial')
        cursor = editor.textCursor()
        cursor.setPosition(3)
        cursor.setPosition(6, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        self.view.zoom(2)
        self.view.activateWindow()
        shortcut_calls = []
        action = QAction(self.view)
        action.setShortcut(QKeySequence('Ctrl+L'))
        action.triggered.connect(lambda: shortcut_calls.append(True))
        self.view.addAction(action)
        self.view.centerOn(QPointF(210, 255))
        self.view.grab().save(str(QA / f'draft-active-dpr{self.view.devicePixelRatioF():g}.png'))
        for mode in ('pan', 'region'):
            self.view.set_interaction_mode(mode)
            # Host sets focus again; a remembered proxy must not regain it.
            self.view.setFocus(Qt.FocusReason.OtherFocusReason)
            APP.processEvents()
            self.assertIsNone(self.view.scene().focusItem())
            target = self.view.viewport()
            QTest.keyClicks(target, 'xyz')
            QTest.keyClick(target, Qt.Key.Key_Backspace)
            QTest.keyClick(target, Qt.Key.Key_Delete)
            APP.clipboard().setText('pasted text')
            QTest.keyClick(target, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
            QTest.keyClick(target, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
            composition = QInputMethodEvent('preedit', [])
            composition.setCommitString('输入')
            QCoreApplication.sendEvent(self.view, composition)
            QCoreApplication.sendEvent(target, composition)
            bar = self.view.verticalScrollBar()
            bar.setValue((bar.minimum() + bar.maximum()) // 2)
            before_scroll = bar.value()
            QTest.keyClick(target, Qt.Key.Key_Down)
            self.assertGreater(bar.value(), before_scroll)
            count = len(shortcut_calls)
            QTest.keyClick(target, Qt.Key.Key_L, Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(len(shortcut_calls), count + 1)
            self.assertEqual(editor.toPlainText(), 'unsaved draft')
            self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), (3, 6))
            self.assertFalse(self.commits)
        self.view.centerOn(QPointF(210, 255))
        self.view.grab().save(str(QA / f'draft-suspended-dpr{self.view.devicePixelRatioF():g}.png'))
        self.view.set_interaction_mode('select')
        APP.processEvents()
        self.assertIs(self.view.inline_editor, editor)
        self.assertTrue(editor.hasFocus())
        QTest.keyClicks(self.view.viewport(), 'X')
        self.assertEqual(editor.toPlainText(), 'unsXd draft')
        editor.undo()
        self.assertEqual(editor.toPlainText(), 'unsaved draft')
        self.assertEqual(self.doc.tobytes(no_new_id=True), self.before)

    def test_temporary_tools_keep_existing_signals(self):
        self.view.set_interaction_mode('text')
        self.drag(self.point(60, 60), self.point(240, 150))
        self.assertEqual(len(self.old_regions), 1)
        self.assertFalse(self.regions)
        self.view.set_interaction_mode('highlight')
        self.drag(self.point(60, 180), self.point(240, 180))
        self.assertEqual(len(self.strokes), 1)
        self.assertIsNone(self.view._stroke_item)


if __name__ == '__main__':
    unittest.main()
