"""Real viewport input tests for single-use drawing tools and visible mode state.

Fixtures are created in a private temporary directory; no user PDF is opened.
"""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QFontDatabase, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QAbstractButton, QPushButton

import app


APPLICATION = app.QApplication.instance() or app.QApplication([])
APPLICATION.setStyle("Fusion")
APPLICATION.setStyleSheet(app.STYLE)
for font in ("msyh.ttc", "arial.ttf", "calibri.ttf"):
    path = Path("C:/Windows/Fonts") / font
    if path.exists():
        QFontDatabase.addApplicationFont(str(path))


def wait_for(predicate, timeout=8):
    deadline = time.perf_counter() + timeout
    while not predicate():
        if time.perf_counter() >= deadline:
            raise AssertionError("Timed out waiting for the canvas")
        APPLICATION.processEvents()
        QTest.qWait(5)


class ToolInteractionTests(unittest.TestCase):
    def setUp(self):
        session = Mock()
        session.status.return_value = {'state': 'ready'}
        self.enterContext(patch.object(app, 'get_session', return_value=session))
        self.enterContext(patch.object(app, 'shutdown_local'))
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.files = tempfile.TemporaryDirectory(prefix="paperdesk-tool-test-")
        self.pdf = Path(self.files.name) / "fixture.pdf"
        with fitz.open() as document:
            page = document.new_page(width=600, height=450)
            page.insert_text((60, 90), "Voltage and current in an electric circuit.",
                             fontsize=18, fontname="helv")
            document.save(self.pdf)
        self.image = Path(self.files.name) / "image.png"
        image = QImage(40, 30, QImage.Format.Format_RGB888)
        image.fill(QColor("#3977d9"))
        self.assertTrue(image.save(str(self.image)))
        self.w = app.MainWindow()
        self.errors = []
        self.w.error = lambda error: self.errors.append(str(error))
        self.w.resize(1460, 930)
        self.w.show()
        self.w.open_file(str(self.pdf))
        wait_for(lambda: self.w.view.render_count > 0)
        self.w.ribbon.setCurrentIndex(1)
        self.pump()

    def tearDown(self):
        if self.w.view.has_inline:
            self.w.cancel_inline()
        self.w.engine.dirty = False
        self.w.close()
        wait_for(lambda: not self.w.isVisible() and self.w._local_ocr_worker is None)
        if self.w.engine.doc is not None:
            self.w.engine.doc.close()
            self.w.engine.doc = None
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        APPLICATION.processEvents()
        self.files.cleanup()

    @staticmethod
    def pump():
        APPLICATION.processEvents()
        QTest.qWait(15)

    def point(self, x, y):
        return self.w.view.mapFromScene(QPointF(x, y))

    def click_tool(self, mode):
        button = self.w.mode_buttons[mode]
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.pump()

    def click_page(self, x, y):
        QTest.mouseClick(self.w.view.viewport(), Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, self.point(x, y))
        self.pump()

    def press(self, start):
        self.w.view.setFocus()
        QTest.mousePress(self.w.view.viewport(), Qt.MouseButton.LeftButton,
                        Qt.KeyboardModifier.NoModifier, self.point(*start))

    def move(self, end):
        QTest.mouseMove(self.w.view.viewport(), self.point(*end), 10)

    def release(self, end):
        QTest.mouseRelease(self.w.view.viewport(), Qt.MouseButton.LeftButton,
                          Qt.KeyboardModifier.NoModifier, self.point(*end))
        self.pump()

    def drag(self, start, end):
        self.press(start)
        self.move(((start[0] + end[0]) / 2, (start[1] + end[1]) / 2))
        self.move(end)
        self.release(end)

    def annotation_types(self):
        page = self.w.engine.doc[0]
        return [annotation.type[0] for annotation in page.annots() or []]

    def assert_select(self, editing=False):
        self.assertEqual(self.w.view.mode, "select")
        self.assertTrue(self.w.mode_buttons["select"].isChecked())
        for mode, button in self.w.mode_buttons.items():
            if mode != "select":
                self.assertFalse(button.isChecked(), mode)
        self.assertEqual(self.w.mode_label.text(), "正在编辑文字" if editing else "")
        self.assertFalse(self.errors, self.errors)

    def test_tool_buttons_show_state_toggle_off_and_exit(self):
        for mode in ("text", "image", "highlight", "highlight_text", "note"):
            with self.subTest(mode=mode):
                self.click_tool(mode)
                self.assertEqual(self.w.view.mode, mode)
                self.assertTrue(self.w.mode_buttons[mode].isCheckable())
                self.assertTrue(self.w.mode_buttons[mode].isChecked())
                self.assertEqual(self.w.mode_label.text(), "")
                self.click_tool(mode)
                self.assert_select()
                self.click_tool(mode)
                QTest.mouseClick(self.w.exit_tool_button, Qt.MouseButton.LeftButton)
                self.pump()
                self.assert_select()

    def test_new_textbox_returns_to_pointer_before_typing_and_after_commit(self):
        self.click_tool("text")
        self.drag((60, 240), (370, 320))
        self.assertTrue(self.w.view.has_inline)
        self.assert_select(editing=True)
        QTest.keyClicks(self.w.view.inline_editor, "One textbox")
        QTest.keyClick(self.w.view.inline_editor, Qt.Key.Key_Return,
                       Qt.KeyboardModifier.ControlModifier)
        self.pump()
        self.assertFalse(self.w.view.has_inline)
        self.assert_select()
        # PDF text extraction may represent authored word spacing as NBSP.
        self.assertIn("One textbox", self.w.engine.doc[0].get_text().replace("\xa0", " "))
        self.click_page(500, 400)
        self.assertFalse(self.w.view.has_inline)
        self.assertIsNone(self.w.view.start)

    def test_highlighter_stroke_is_saved_once_then_exits(self):
        self.click_tool("highlight")
        self.drag((70, 160), (260, 190))
        self.assert_select()
        self.assertEqual(self.annotation_types(), [fitz.PDF_ANNOT_INK])
        self.assertEqual(len(self.w.engine._undo), 1)
        self.drag((70, 205), (260, 225))
        self.assertEqual(self.annotation_types(), [fitz.PDF_ANNOT_INK])

    def test_text_highlight_is_saved_once_then_exits(self):
        self.click_tool("highlight_text")
        self.drag((55, 66), (250, 99))
        self.assert_select()
        self.assertEqual(self.annotation_types(), [fitz.PDF_ANNOT_HIGHLIGHT])

    def test_ribbon_marker_choice_persists_without_changing_text_highlight(self):
        self.assertTrue(self.w._choose_marker_shape('line'))
        self.press((70, 160))
        self.move((130, 230))
        self.release((260, 160))
        self.assert_select()
        page = self.w.engine.doc[0]
        stroke = page.first_annot
        self.assertEqual(stroke.info['subject'], '直线荧光笔')
        self.assertEqual(len(stroke.vertices[0]), 2)
        wait_for(lambda: not self.w.view.page_transition_pending)
        self.assertTrue(self.w._choose_marker_shape('rect'))
        self.drag((260, 250), (70, 180))
        self.assert_select()
        wait_for(lambda: not self.w.view.page_transition_pending)
        self.click_tool('highlight_text')
        self.drag((55, 66), (250, 99))
        self.assert_select()
        wait_for(lambda: not self.w.view.page_transition_pending)
        self.click_tool('highlight')
        self.drag((60, 185), (250, 250))
        self.assert_select()
        page = self.w.engine.doc[0]
        self.assertEqual([a.info['subject'] for a in page.annots()],
                         ['直线荧光笔', '区域高亮', '文字高亮', '区域高亮'])

    def test_unlocated_selection_enters_highlight_tool_without_marking_page(self):
        self.w.selection = {'kind':'text_range', 'revision':self.w.engine.revision, 'page':0}
        self.w.selection_action('highlight', {'source':'pdf', 'text':'Voltage', 'quads':[]})
        self.assertEqual(self.errors, [])
        self.assertEqual(self.w.view.mode, 'highlight_text')
        self.assertEqual(self.annotation_types(), [])
        self.drag((55, 66), (250, 99))
        self.assert_select()
        self.assertEqual(self.annotation_types(), [fitz.PDF_ANNOT_HIGHLIGHT])

    def test_note_accept_and_cancel_both_exit_without_extra_annotation(self):
        self.click_tool("note")
        with patch.object(app, "note_text", return_value=("A circuit note", True)) as dialog:
            self.click_page(440, 220)
            dialog.assert_called_once()
        self.assert_select()
        self.assertEqual(self.annotation_types(), [fitz.PDF_ANNOT_TEXT])
        self.click_tool("note")
        with patch.object(app, "note_text", return_value=("", False)) as dialog:
            self.click_page(490, 260)
            dialog.assert_called_once()
        self.assert_select()
        self.assertEqual(self.annotation_types(), [fitz.PDF_ANNOT_TEXT])

    def test_image_accept_and_cancel_both_exit_without_extra_image(self):
        self.click_tool("image")
        with patch.object(app.QFileDialog, "getOpenFileName", return_value=(str(self.image), "")) as dialog:
            self.drag((320, 130), (470, 220))
            dialog.assert_called_once()
        self.assert_select()
        self.assertEqual(len(self.w.engine.doc[0].get_images()), 1)
        self.click_tool("image")
        with patch.object(app.QFileDialog, "getOpenFileName", return_value=("", "")) as dialog:
            self.drag((320, 260), (470, 350))
            dialog.assert_called_once()
        self.assert_select()
        self.assertEqual(len(self.w.engine.doc[0].get_images()), 1)

    def test_invalid_small_regions_keep_tool_and_explain_retry(self):
        for mode in ("text", "image", "highlight_text"):
            with self.subTest(mode=mode):
                self.click_tool(mode)
                self.drag((280, 280), (305, 281))
                self.assertEqual(self.w.view.mode, mode)
                self.assertTrue(self.w.mode_buttons[mode].isChecked())
                self.assertIn("区域", self.w.status.text())
                self.assertFalse(self.w.view.has_inline)
                self.assertFalse(self.w.engine.dirty)
                self.click_tool(mode)
                self.assert_select()

    def test_escape_discards_in_progress_region_and_stroke(self):
        for mode in ("text", "highlight"):
            with self.subTest(mode=mode):
                self.click_tool(mode)
                self.press((70, 220))
                self.move((260, 280))
                QTest.keyClick(self.w.view, Qt.Key.Key_Escape)
                self.pump()
                self.assert_select()
                self.assertIsNone(self.w.view.start)
                self.assertIsNone(self.w.view.box)
                self.assertIsNone(self.w.view._stroke_item)
                self.release((260, 280))
                self.assertFalse(self.w.view.has_inline)
                self.assertFalse(self.w.engine.dirty)
                self.assertEqual(self.annotation_types(), [])

    def test_existing_text_selects_original_glyphs_and_escape_restores_pointer(self):
        self.click_page(110, 83)
        self.assertTrue(self.w.view.has_original_selection)
        self.assertFalse(self.w.view.has_inline)
        payload = self.w.view.original_selection_payload()
        self.assertEqual(payload['start'], payload['end'])
        QTest.keyClick(self.w.view, Qt.Key.Key_Escape)
        self.pump()
        self.assertFalse(self.w.view.has_original_selection)
        self.assertFalse(self.w.view.has_inline)
        self.assert_select()
        self.assertFalse(self.w.engine.dirty)

    def test_switching_ribbon_leaves_drawing_mode_without_discarding_text_draft(self):
        self.click_tool('highlight')
        self.w.ribbon.setCurrentIndex(0)
        self.assert_select()
        self.w.ribbon.setCurrentIndex(1)
        self.click_tool('text')
        self.drag((60, 240), (370, 320))
        editor = self.w.view.inline_editor
        QTest.keyClicks(editor, 'Keep this draft')
        self.w.ribbon.setCurrentIndex(0)
        self.assertIs(self.w.view.inline_editor, editor)
        self.assertEqual(editor.toPlainText(), 'Keep this draft')
        self.assert_select(editing=True)

    def test_base_mode_buttons_keep_draft_and_escape_returns_to_typing(self):
        window = self.w
        revision = window.engine.revision
        self.click_tool('text')
        self.drag((60, 240), (370, 320))
        editor = window.view.inline_editor
        QTest.keyClicks(editor, 'Draft survives')
        self.click_tool('pan')
        self.assertTrue(window.base_mode_buttons['pan'].isChecked())
        self.assertEqual(window.view.viewport().cursor().shape(), Qt.CursorShape.OpenHandCursor)
        QTest.keyClicks(window.view.viewport(), 'do not insert')
        self.assertEqual(window.view.inline_text(), 'Draft survives')
        self.click_tool('region_select')
        self.drag((40, 120), (240, 210))
        self.assertTrue(window.base_mode_buttons['region_select'].isChecked())
        self.assertTrue(window.view._quick_region_bar.isVisible())
        self.assertIsNone(window.view.selected_region())
        self.assertIs(window.view.inline_editor, editor)
        QTest.keyClicks(window.view.viewport(), 'do not insert')
        self.assertEqual(window.view.inline_text(), 'Draft survives')
        self.assertEqual(window.engine.revision, revision)

        cursor = editor.textCursor().position()
        self.click_tool('select')
        self.assertIs(window.view.inline_editor, editor)
        self.assertEqual(editor.textCursor().position(), cursor)
        focused = QApplication.focusWidget()
        self.assertIn(focused, (window.view, window.view.viewport()))
        QTest.keyClick(focused, Qt.Key.Key_R)
        self.assertEqual(window.view.inline_text(), 'Draft survivesr')

        self.click_tool('region_select')
        QTest.keyClick(window.view, Qt.Key.Key_Escape)
        self.pump()
        self.assert_select()
        self.assertIsNone(window.view.selected_region())
        self.assertFalse(window.view._quick_region_bar.isVisible())
        self.assertFalse(window.view.has_inline)
        self.assertEqual(window.engine.revision, revision)

    def test_box_selection_routes_highlight_formula_and_ai_without_ocr(self):
        window, view = self.w, self.w.view
        old_signals = []
        view.region.connect(old_signals.append)
        view.regionSelected.connect(old_signals.append)
        self.click_tool('region_select')
        self.assertEqual(window.base_mode_buttons['region_select'].accessibleName(), '框选')
        self.drag((60, 110), (265, 175))
        bar = view._quick_region_bar
        buttons = {button.property('selectionAction'): button for button in bar.findChildren(QPushButton)}
        self.assertEqual(set(buttons), {'highlight', 'formula', 'agent_tag'})
        self.assertTrue(bar.isVisible())
        self.assertTrue(view.viewport().rect().contains(bar.geometry()))
        self.assertFalse(window.ocr_popup.isVisible() or window._local_ocr_warm_requested)

        QTest.mouseClick(buttons['highlight'], Qt.MouseButton.LeftButton)
        self.assertEqual(self.annotation_types(), [fitz.PDF_ANNOT_HIGHLIGHT])
        self.assertFalse(bar.isVisible())
        wait_for(lambda: not view.page_transition_pending and not view.render_busy)

        self.drag((70, 110), (270, 170))
        with patch.object(window.formulas, 'open_selected_region') as formula:
            QTest.mouseClick(buttons['formula'], Qt.MouseButton.LeftButton)
        formula.assert_called_once()
        rect, = formula.call_args.args
        for actual, expected in zip(rect, (70, 110, 270, 170)):
            self.assertAlmostEqual(actual, expected, delta=1.2 / view.transform().m11())
        self.assertFalse(bar.isVisible())

        self.drag((80, 120), (275, 205))
        item = view._quick_region_item
        agent = window._agent_controller()
        with patch.object(agent, 'tag_region', return_value=False) as rejected:
            QTest.mouseClick(buttons['agent_tag'], Qt.MouseButton.LeftButton)
        rejected.assert_called_once()
        self.assertTrue(bar.isVisible())
        self.assertEqual(item.brush().style(), Qt.BrushStyle.NoBrush)
        with patch.object(app.AiProcessService, 'start', side_effect=AssertionError('Unexpected AI request')) as send:
            QTest.mouseClick(buttons['agent_tag'], Qt.MouseButton.LeftButton)
            self.pump()
        send.assert_not_called()
        tag, = agent.tags
        self.assertEqual((tag['kind'], tag['page']), ('region', 1))
        self.assertIs(view._quick_region_item, item)
        self.assertEqual(item.pen().style(), Qt.PenStyle.SolidLine)
        self.assertGreater(item.brush().color().alpha(), 0)
        self.assertFalse(bar.isVisible())
        self.assertFalse(old_signals or self.errors)

    def test_one_shot_highlighter_returns_to_persistent_pan_mode(self):
        self.click_tool('pan')
        self.click_tool('highlight')
        self.drag((70, 160), (260, 190))
        self.assertEqual(self.annotation_types(), [fitz.PDF_ANNOT_INK])
        self.assertTrue(self.w.base_mode_buttons['pan'].isChecked())
        self.assertEqual(self.w.view.viewport().cursor().shape(), Qt.CursorShape.OpenHandCursor)
        self.assertFalse(self.w.mode_buttons['highlight'].isChecked())

    def test_escape_inside_textbox_cancels_draft_and_restores_typing_from_pan(self):
        window = self.w
        revision = window.engine.revision
        self.click_tool('pan')
        self.click_tool('text')
        self.drag((60, 240), (370, 320))
        editor = window.view.inline_editor
        QTest.keyClicks(editor, 'Discarded text')
        QTest.keyClick(editor, Qt.Key.Key_Escape)
        self.pump()
        self.assert_select()
        self.assertFalse(window.view.has_inline)
        self.assertEqual(window.engine.revision, revision)

    def test_compact_window_can_reach_ribbon_and_ai_actions_with_settings_open(self):
        window = self.w
        window.resize(1080, 700)
        window.ribbon.setCurrentIndex(0)
        window.show_panel(1)
        self.pump()
        self.assertEqual(window.header_bar.width(), window.width())
        self.assertEqual(window.ribbon.width(), window.width())
        self.assertEqual(window.dock.mapTo(window, QPoint()).y(),
                         window.center.mapTo(window, QPoint()).y())
        self.assertEqual(window.dock.mapTo(window, QPoint()).y(), window.top_chrome.height())
        ribbon = window.ribbon.currentWidget()
        controls = ribbon.widget().findChildren(QAbstractButton)
        self.assertEqual(len(controls), 12, 'All home ribbon commands must be checked')
        for control in controls:
            with self.subTest(button=control.text()):
                self.assertGreaterEqual(control.width(), control.minimumSizeHint().width())
                ribbon.ensureWidgetVisible(control, 0, 0)
                self.pump()
                self.assertEqual(control.visibleRegion().boundingRect().width(), control.width())

        QTest.mouseClick(window.ai_settings_button, Qt.MouseButton.LeftButton)
        self.pump()
        self.assertTrue(window.connection_scroll.isVisible())
        for control in (window.send_btn, window.agent_sidebar.attachment_button):
            window.ai_panel_scroll.ensureWidgetVisible(control, 0, 0)
            self.pump()
            self.assertEqual(control.visibleRegion().boundingRect().height(), control.height())



if __name__ == "__main__":
    unittest.main()
