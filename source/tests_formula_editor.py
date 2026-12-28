"""Real Qt interaction tests; renderer results are explicit local fixtures."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import unittest
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QImage, QInputMethodEvent, QTextCursor
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from formula_editor import FormulaEditorDialog


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 30"><path d="M10 5L30 25M30 5L10 25M45 13H85M45 18H85" stroke="black" fill="none"/></svg>'


class FormulaEditorTests(unittest.TestCase):
    def setUp(self):
        self.dialog = FormulaEditorDialog(draft={'text': 'x=1'})
        self.dialog.show()
        APP.processEvents()

    def tearDown(self):
        self.dialog.close()
        self.dialog.deleteLater()
        APP.processEvents()

    def result(self, **changes):
        source = self.dialog.draft()
        source.update(changes)
        return SimpleNamespace(source=source, svg_bytes=SVG, pdf_bytes=b'fixture',
                               width=100.0, height=30.0)

    def ready(self):
        self.dialog.request_preview()
        result = self.result()
        self.assertTrue(self.dialog.set_render_result(result))
        return result

    def test_edit_invalidates_ready_result_before_debounce_and_rejects_old_source(self):
        old = self.ready()
        commits = QSignalSpy(self.dialog.commitRequested)
        drafts = QSignalSpy(self.dialog.draftChanged)
        self.dialog.source_edit.setFocus()
        QTest.keyClicks(self.dialog.source_edit, '+2')
        self.assertFalse(self.dialog.commit_button.isEnabled())
        self.dialog.request_commit()
        self.assertEqual(commits.count(), 0)
        QTest.qWait(260)
        self.assertEqual(drafts.count(), 1)
        self.assertFalse(self.dialog.set_render_result(old))
        self.assertFalse(self.dialog.commit_button.isEnabled())
        self.assertTrue(self.dialog.set_render_result(self.result()))

    def test_template_wraps_selection_and_local_undo_preserves_document_boundary(self):
        edit = self.dialog.source_edit
        edit.selectAll()
        QTest.mouseClick(self.dialog.template_button, Qt.MouseButton.LeftButton)
        self.assertEqual(edit.toPlainText(), r'\frac{x=1}{b}')
        self.assertEqual(edit.textCursor().selectedText(), 'x=1')
        QTest.keyClick(edit, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(edit.toPlainText(), 'x=1')
        QTest.keyClick(edit, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(edit.toPlainText(), r'\frac{x=1}{b}')

    def test_formats_preserve_source_and_office_paste_is_host_owned(self):
        paste = QSignalSpy(self.dialog.pasteRequested)
        QTest.mouseClick(self.dialog.paste_button, Qt.MouseButton.LeftButton)
        self.assertEqual(paste.count(), 1)
        source = '<math><mfrac><mi>a</mi><mi>b</mi></mfrac></math>'
        self.dialog.apply_clipboard('mathml', source)
        self.assertEqual(self.dialog.draft()['text'], source)
        self.assertFalse(self.dialog.template_button.isEnabled())
        self.dialog.format_combo.setCurrentIndex(2)
        self.assertEqual(self.dialog.draft()['text'], source)
        self.assertEqual(self.dialog.draft()['format'], 'unicodemath')

    def test_mouse_selection_template_and_supplementary_unicode(self):
        edit = self.dialog.source_edit
        edit.setPlainText('abcdef')
        cursor = edit.textCursor()
        cursor.setPosition(1)
        start = edit.cursorRect(cursor).center()
        cursor.setPosition(5)
        end = edit.cursorRect(cursor).center()
        QTest.mousePress(edit.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(edit.viewport(), end, 20)
        QTest.mouseRelease(edit.viewport(), Qt.MouseButton.LeftButton, pos=end)
        self.assertEqual(edit.textCursor().selectedText(), 'bcde')
        self.dialog.insert_template()
        self.assertEqual(edit.toPlainText(), r'a\frac{bcde}{b}f')
        edit.setPlainText('𝑎+𝛽')
        edit.selectAll()
        self.dialog.insert_template()
        self.assertEqual(edit.textCursor().selectedText(), '𝑎+𝛽')
        self.assertEqual(edit.toPlainText(), r'\frac{𝑎+𝛽}{b}')

    def test_input_method_commit_invalidates_result_without_submission(self):
        self.ready()
        commits = QSignalSpy(self.dialog.commitRequested)
        event = QInputMethodEvent()
        event.setCommitString('变量')
        APP.sendEvent(self.dialog.source_edit, event)
        self.assertIn('变量', self.dialog.source_edit.toPlainText())
        self.assertFalse(self.dialog.commit_button.isEnabled())
        self.assertEqual(commits.count(), 0)

    def test_ctrl_enter_commits_exact_result_once_without_closing(self):
        result = self.ready()
        commits = QSignalSpy(self.dialog.commitRequested)
        self.dialog.source_edit.setFocus()
        QTest.keyClick(self.dialog.source_edit, Qt.Key.Key_Return,
                       Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(commits.count(), 1)
        self.assertIs(commits.at(0)[0], result)
        self.assertTrue(self.dialog.isVisible())
        QTest.mouseClick(self.dialog.commit_button, Qt.MouseButton.LeftButton)
        self.assertEqual(commits.count(), 1)

    def test_plain_enter_is_not_implicit_commit(self):
        self.ready()
        commits = QSignalSpy(self.dialog.commitRequested)
        self.dialog.format_combo.setFocus()
        QTest.keyClick(self.dialog, Qt.Key.Key_Return)
        self.assertEqual(commits.count(), 0)
        self.assertTrue(self.dialog.isVisible())
        self.dialog.source_edit.setFocus()
        QTest.keyClick(self.dialog.source_edit, Qt.Key.Key_Return)
        self.assertIn('\n', self.dialog.source_edit.toPlainText())
        self.assertFalse(self.dialog.commit_button.isEnabled())

    def test_renderer_outer_whitespace_normalization_preserves_editor_source(self):
        self.dialog.source_edit.setPlainText(' \n x=1 \n ')
        self.dialog.request_preview()
        self.assertTrue(self.dialog.set_render_result(self.result(text='x=1')))
        self.assertEqual(self.dialog.draft()['text'], ' \n x=1 \n ')

    def test_escape_cancel_stops_pending_render_and_ignores_late_results(self):
        cancel = QSignalSpy(self.dialog.cancelRequested)
        drafts = QSignalSpy(self.dialog.draftChanged)
        result = self.result()
        QTest.keyClick(self.dialog.source_edit, Qt.Key.Key_Escape)
        self.assertEqual(cancel.count(), 1)
        self.assertFalse(self.dialog.isVisible())
        QTest.qWait(260)
        self.assertEqual(drafts.count(), 0)
        self.assertFalse(self.dialog.set_render_result(result))
        self.dialog.reject()
        self.assertEqual(cancel.count(), 1)

    def test_close_cancel_and_success_accept_have_different_signals(self):
        cancel = QSignalSpy(self.dialog.cancelRequested)
        self.dialog.close()
        self.assertEqual(cancel.count(), 1)
        second = FormulaEditorDialog()
        cancel2 = QSignalSpy(second.cancelRequested)
        second.accept()
        self.assertEqual(cancel2.count(), 0)
        second.deleteLater()

    def test_invalid_svg_and_error_never_enable_commit(self):
        normal_weight = self.dialog.status_label.font().weight()
        self.dialog.request_preview()
        result = self.result()
        result.svg_bytes = b'not svg'
        self.assertFalse(self.dialog.set_render_result(result))
        self.assertFalse(self.dialog.commit_button.isEnabled())
        self.assertEqual(self.dialog.source_edit.toPlainText(), 'x=1')
        self.dialog.set_render_error('<b>Unsupported input</b>')
        self.assertEqual(self.dialog.status_label.textFormat(), Qt.TextFormat.PlainText)
        self.assertIn('<b>', self.dialog.status_label.text())
        self.assertIn('border-left', self.dialog.status_label.styleSheet())
        self.assertEqual(self.dialog.status_label.font().weight(), QFont.Weight.Medium)
        self.assertTrue(self.dialog.render_button.isEnabled())
        drafts = QSignalSpy(self.dialog.draftChanged)
        QTest.mouseClick(self.dialog.render_button, Qt.MouseButton.LeftButton)
        self.assertEqual(drafts.count(), 1)
        self.assertFalse(self.dialog.status_label.styleSheet())
        self.assertEqual(self.dialog.status_label.font().weight(), normal_weight)
        self.assertFalse(self.dialog.commit_button.isEnabled())
        self.assertTrue(self.dialog.set_render_result(self.result()))
        self.assertTrue(self.dialog.commit_button.isEnabled())

    def test_replace_reference_resize_and_font_size_do_not_submit(self):
        self.dialog.close()
        image = QImage(200, 80, QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        self.dialog = FormulaEditorDialog(operation='replace', original_image=image,
                                          draft={'text': 'x'})
        self.dialog.show()
        commits = QSignalSpy(self.dialog.commitRequested)
        self.ready()
        self.assertEqual(self.dialog.commit_button.text(), '原文替换')
        self.assertTrue(self.dialog.append_button.isVisible())
        self.assertTrue(self.dialog.original_preview.isVisible())
        self.dialog.resize(630, 820)
        APP.processEvents()
        self.assertEqual(self.dialog.splitter.orientation(), Qt.Orientation.Vertical)
        self.assertTrue(self.dialog.commit_button.isEnabled())
        self.dialog.resize(960, 640)
        APP.processEvents()
        self.assertEqual(self.dialog.splitter.orientation(), Qt.Orientation.Horizontal)
        self.dialog.size_spin.setValue(36)
        self.assertFalse(self.dialog.commit_button.isEnabled())
        self.assertEqual(commits.count(), 0)

    def test_protected_replace_survives_ocr_and_preview_and_keyboard_cannot_append(self):
        self.dialog.close()
        self.dialog = FormulaEditorDialog(operation='append', draft={'text':'x'})
        d = self.dialog
        d.show()
        APP.processEvents()
        d.set_replace_unavailable('选区与图形重叠。')
        self.ready()
        self.assertFalse(d.commit_button.isEnabled())
        d.set_ocr_state('recognizing')
        self.assertFalse(d.append_button.isEnabled())
        d.set_ocr_state('done')
        d.source_edit.setPlainText('x+1')
        self.assertFalse(d.append_button.isEnabled())
        result = self.ready()
        self.assertTrue(d.append_button.isEnabled())
        self.assertFalse(d.commit_button.isEnabled())
        self.assertIn('图形重叠', d.description_label.text())
        append, commit = QSignalSpy(d.appendRequested), QSignalSpy(d.commitRequested)
        QTest.keyClick(d.source_edit, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual((commit.count(), append.count()), (0, 0))
        QTest.mouseClick(d.append_button, Qt.MouseButton.LeftButton)
        self.assertIs(append.at(0)[0], result)
        d.set_ocr_state('done')
        QTest.mouseClick(d.append_button, Qt.MouseButton.LeftButton)
        self.assertEqual((commit.count(), append.count()), (0, 1))

    def test_replacement_rejected_by_host_can_append_same_result_once(self):
        self.dialog.close()
        self.dialog = FormulaEditorDialog(operation='replace', draft={'text':'x'})
        d = self.dialog
        d.show()
        APP.processEvents()
        result = self.ready()
        append, commit = QSignalSpy(d.appendRequested), QSignalSpy(d.commitRequested)
        QTest.keyClick(d.source_edit, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(commit.count(), 1)
        self.assertIs(commit.at(0)[0], result)
        self.assertFalse(d.append_button.isEnabled())
        d.set_replace_unavailable('原文不可安全替换。')
        self.assertFalse(d.commit_button.isEnabled())
        self.assertTrue(d.append_button.isEnabled())
        QTest.mouseClick(d.append_button, Qt.MouseButton.LeftButton)
        self.assertEqual(append.count(), 1)
        self.assertIs(append.at(0)[0], result)
        self.assertTrue(d.isVisible())

    def test_append_hidden_and_inactive_in_insert_and_edit_modes(self):
        for operation in ('insert','edit'):
            with self.subTest(operation=operation):
                self.dialog.close()
                self.dialog = FormulaEditorDialog(operation=operation, draft={'text':'x'})
                self.dialog.show()
                self.ready()
                self.assertTrue(self.dialog.commit_button.isEnabled())
                self.assertFalse(self.dialog.append_button.isVisible())
                self.assertFalse(self.dialog.append_button.isEnabled())


if __name__ == '__main__':
    unittest.main()
