"""Editor sidebar interactions with real local formula previews and PDF writes."""
import os
from time import monotonic
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import app


QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)


class FormulaQuickEditTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.enterContext(patch.object(app.MainWindow, '_request_local_ocr_warmup',
                                      side_effect=AssertionError('Unexpected real OCR')))
        self.window = app.MainWindow()
        self.window.resize(1200, 760)
        self.window.show()
        self.window.new_file()
        self.window.show_panel(0)
        self.wait_for(lambda: not self.window.view.page_transition_pending
                      and not self.window.view.page_rect.isEmpty(), 'page')
        self.panel = self.window.formula_quick_edit
        self.view = self.window.view
        self.controller = self.window.formulas
        self.engine = self.window.engine

    def tearDown(self):
        window = self.window
        if window.formulas.dialog is not None:
            window.formulas.dialog.reject()
        if hasattr(window, 'formula_quick_edit'):
            window.formula_quick_edit.clear_draft()
        window.engine.dirty = False
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def wait_for(self, predicate, label):
        deadline = monotonic() + 8
        while monotonic() < deadline:
            if predicate():
                return
            QTest.qWait(10)
        self.fail(f'Timed out waiting for {label}')

    @staticmethod
    def press(control):
        QTest.mouseClick(control, Qt.MouseButton.LeftButton)

    def page_click(self, x, y):
        page = self.engine.doc[self.window.index]
        point = fitz.Point(x, y) * page.rotation_matrix
        position = self.view.mapFromScene(QPointF(*point))
        self.assertTrue(self.view.viewport().rect().contains(position))
        QTest.mouseClick(self.view.viewport(), Qt.MouseButton.LeftButton, pos=position)

    def expand(self):
        self.assertFalse(self.panel.source_edit.isVisible())
        self.press(self.panel.toggle_button)
        self.assertTrue(self.panel.source_edit.isVisible())
        self.assertLessEqual(self.panel.height(), 126)

    def preview_insert(self, text):
        self.panel.source_edit.setPlainText(text)
        self.press(self.panel.insert_button)
        self.assertEqual(self.view.mode, 'formula')
        self.page_click(120, 145)
        self.assertIsNone(self.controller.dialog)
        self.assertEqual(self.panel.draft()['text'], text)
        self.wait_for(self.panel.insert_button.isEnabled, 'local equation preview')
        self.assertTrue(self.panel._preview.isVisible())
        self.assertTrue(self.panel._preview.renderer.isValid())

    def test_keyboard_toggle_and_focus_restore_without_losing_source(self):
        toggle = self.panel.toggle_button
        source = self.panel.source_edit
        toggle.setFocus()
        QTest.keyClick(toggle, Qt.Key.Key_Space)
        self.assertTrue(toggle.isChecked())
        QTest.keyClick(toggle, Qt.Key.Key_Tab)
        self.assertTrue(source.hasFocus())
        source.setPlainText(r'\sqrt{x^2+1}')
        QTest.keyClick(source, Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier)
        self.assertTrue(toggle.hasFocus())
        QTest.keyClick(toggle, Qt.Key.Key_Space)
        self.assertFalse(source.isVisible())
        QTest.keyClick(toggle, Qt.Key.Key_Space)
        self.assertEqual(source.toPlainText(), r'\sqrt{x^2+1}')

    def test_sidebar_insert_and_edit_existing_keep_vector_source_and_undo(self):
        self.expand()
        original = r'\frac{a+b}{c}'
        self.preview_insert(original)
        self.assertEqual(self.engine.owned_objects(0), [])
        self.press(self.panel.insert_button)
        self.assertIsNone(self.controller.dialog)
        self.assertEqual(self.panel.draft_text(), '')
        [obj] = self.engine.owned_objects(0)
        self.assertEqual(obj['source']['text'], original)
        self.assertTrue(obj['supported'])

        self.panel.source_edit.setPlainText(r'z^2')
        self.press(self.panel.edit_button)
        self.page_click(250, 260)
        self.assertIsNone(self.controller.dialog)
        self.assertEqual(self.view.mode, 'formula')
        self.assertIn('框选公式', self.panel._status.text())
        self.page_click(*((fitz.Rect(obj['rect']).tl + fitz.Rect(obj['rect']).br) / 2))
        self.assertIsNone(self.controller.dialog)
        self.assertEqual(self.panel.draft()['text'], original)
        self.assertEqual(self.panel.insert_button.text(), '应用修改')
        new = r'\sqrt{y}'
        self.panel.source_edit.setPlainText(new)
        self.wait_for(self.panel.insert_button.isEnabled, 'replacement preview')
        self.press(self.panel.insert_button)
        [changed] = self.engine.owned_objects(0)
        self.assertEqual((changed['id'], changed['source']['text']), (obj['id'], new))
        self.assertEqual(self.panel.draft_text(), r'z^2')
        self.window.undo_action()
        self.assertEqual(self.engine.owned_objects(0)[0]['source']['text'], original)

    def test_cancelling_placement_or_preview_preserves_unsubmitted_source(self):
        self.expand()
        text = r'\alpha+1'
        self.panel.source_edit.setPlainText(text)
        self.press(self.panel.insert_button)
        self.window.escape_action()
        self.assertEqual(self.view.mode, 'select')
        self.assertEqual(self.panel.draft_text(), text)
        self.assertFalse(self.panel._status.text())
        self.preview_insert(text)
        changed = r'\beta+2'
        self.panel.source_edit.setPlainText(changed)
        self.press(self.panel.cancel_button)
        self.assertEqual(self.panel.draft_text(), changed)
        self.assertEqual(self.engine.owned_objects(0), [])
        self.press(self.panel.toggle_button)
        self.assertFalse(self.panel.source_edit.isVisible())
        self.assertEqual(self.panel.draft_text(), changed)

    def test_read_only_and_text_draft_are_preserved(self):
        self.expand()
        text = r'x^2'
        self.panel.source_edit.setPlainText(text)
        self.window.selection = {'kind': 'text'}
        self.window.text_edit.setPlainText('Unsubmitted text')
        self.window.text_edit.document().setModified(True)
        self.press(self.panel.insert_button)
        self.press(self.panel.edit_button)
        self.assertEqual(self.view.mode, 'select')
        self.assertEqual(self.window.text_edit.toPlainText(), 'Unsubmitted text')
        self.assertEqual(self.panel.draft_text(), text)
        self.window.selection = None
        self.window.text_edit.clear()
        with patch.object(self.engine, '_read_only', True):
            self.press(self.panel.insert_button)
            self.press(self.panel.edit_button)
            self.assertIn('只读', self.window.status.text())
            self.assertIsNone(self.controller.dialog)
        self.assertEqual(self.engine.owned_objects(0), [])

    def test_retyping_after_activation_cancels_stale_placement(self):
        self.expand()
        self.panel.source_edit.setPlainText(r'x^2')
        self.panel.source_edit.setFocus()
        QTest.keyClick(self.panel.source_edit, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.view.mode, 'formula')
        self.assertEqual(self.engine.owned_objects(0), [])
        self.panel.source_edit.setFocus()
        QTest.keyClick(self.panel.source_edit, Qt.Key.Key_End)
        QTest.keyClicks(self.panel.source_edit, '+1')
        self.assertEqual(self.view.mode, 'select')
        self.assertIsNone(self.controller._quick_placement)
        self.assertEqual(self.panel.draft_text(), r'x^2+1')
        QTest.keyClick(self.panel.source_edit, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.panel.draft_text(), r'x^2')
        self.assertEqual(self.engine.owned_objects(0), [])

    def test_preview_failure_and_stale_result_do_not_enable_apply(self):
        from formula_render import MAX_SOURCE

        self.expand()
        self.preview_insert(r'x^2')
        prior = self.panel._result
        self.panel.source_edit.setPlainText('x' * (MAX_SOURCE + 1))
        self.assertFalse(self.panel.insert_button.isEnabled())
        self.controller.quickPreviewReady.emit(prior)
        self.assertFalse(self.panel.insert_button.isEnabled())
        self.wait_for(self.panel._error.isVisible, 'preview error')
        self.assertIn('32,000', self.panel._error.text())
        self.assertFalse(self.panel.insert_button.isEnabled())
        self.assertEqual(self.engine.owned_objects(0), [])
        self.panel.source_edit.setPlainText(r'\sqrt{z}')
        self.wait_for(self.panel.insert_button.isEnabled, 'corrected preview')
        self.assertFalse(self.panel._error.isVisible())
        self.press(self.panel.insert_button)
        self.assertEqual(self.engine.owned_objects(0)[0]['source']['text'], r'\sqrt{z}')

    def test_canvas_pick_preserves_original_format_and_cancel_restores_insert_draft(self):
        from formula_render import render_formula

        self.expand()
        source = dict(format='mathml', text='<math><mi>x</mi></math>', color='#335577', size=19.0)
        result = render_formula(source)
        rect = fitz.Rect(120, 145, 120 + result.width, 145 + result.height)
        obj = self.engine.insert_formula(0, rect, result.pdf_bytes, result.source)
        self.window.refresh(preserve_view=True)
        self.wait_for(lambda: not self.view.page_transition_pending, 'refreshed page')
        self.panel.source_edit.setPlainText(r'a+b')
        self.page_click(*((rect.tl + rect.br) / 2))
        self.assertIsNone(self.controller.dialog)
        self.assertEqual(self.panel.draft(), source)
        self.assertEqual(self.panel._format_label.text(), 'MathML')
        self.panel.source_edit.clear()
        self.assertTrue(self.panel.has_draft())
        self.assertEqual(self.panel.draft_state(), (r'a+b', ''))
        self.press(self.panel.cancel_button)
        self.assertEqual(self.panel.draft_state(), (r'a+b', None))
        self.assertEqual(self.panel.draft()['format'], 'latex')
        self.assertEqual(self.engine.owned_objects(0)[0]['id'], obj['id'])

    def test_context_change_keeps_both_uncommitted_sources(self):
        self.expand()
        self.preview_insert(r'x^2')
        self.press(self.panel.insert_button)
        [obj] = self.engine.owned_objects(0)
        self.panel.source_edit.setPlainText(r'a+b')
        self.page_click(*((fitz.Rect(obj['rect']).tl + fitz.Rect(obj['rect']).br) / 2))
        self.panel.source_edit.setPlainText(r'\alpha+2')
        self.engine.add_note(0, (240, 300), 'Independent change')
        self.controller.quick_context_changed()
        self.assertEqual(self.panel.draft_state(), (r'\alpha+2', r'a+b'))
        self.assertFalse(self.panel.cancel_button.isVisible())
        self.press(self.panel._swap_button)
        self.assertEqual(self.panel.draft_state(), (r'a+b', r'\alpha+2'))
        self.assertEqual(self.engine.owned_objects(0)[0]['source']['text'], r'x^2')
