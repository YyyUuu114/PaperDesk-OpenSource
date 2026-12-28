"""Read-only PDF actions through the main window and real Qt selection."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QAbstractItemView, QPushButton

import app
import api_credentials
import credential_store
from ribbon_controls import RibbonButton
from tests_tool_interactions import wait_for


QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)


class ReadOnlyUiTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.enterContext(patch.object(api_credentials, 'load_key', side_effect=AssertionError('credential access')))
        self.enterContext(patch.object(credential_store, '_get_api', side_effect=AssertionError('credential access')))
        self.ai = self.enterContext(patch.object(app.AiProcessService, 'start',
                                                side_effect=AssertionError('AI service forbidden')))
        self.ocr = self.enterContext(patch.object(app, 'get_session',
                                                 side_effect=AssertionError('OCR service forbidden')))
        self.window = app.MainWindow()
        self.errors = []
        self.window.error = self.errors.append
        self.window.resize(1460, 930)
        self.window.show()

    def tearDown(self):
        window = self.window
        if window.view.has_inline:
            window.cancel_inline()
        window.engine.dirty = False
        window.close()
        wait_for(lambda: not window.isVisible())
        if window.engine.doc is not None:
            window.engine.doc.close()
            window.engine.doc = None
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.ai.assert_not_called()
        self.ocr.assert_not_called()
        self.assertEqual(self.errors, [])

    def pdf(self, name, permissions=None, *, reader='reader'):
        path = self.folder / name
        with fitz.open() as doc:
            doc.new_page(width=600, height=450).insert_text((60, 90), 'Original selection text', fontsize=18)
            doc.new_page(width=600, height=450).insert_text((60, 90), 'Find the second page', fontsize=18)
            options = ({} if permissions is None else dict(encryption=fitz.PDF_ENCRYPT_AES_256,
                       user_pw=reader, owner_pw='owner', permissions=permissions))
            doc.save(path, **options)
        return path

    def open_read_only(self, permissions, password='reader'):
        path = self.pdf(f'protected-{permissions}.pdf', permissions)
        previous = self.window.view.render_count
        with patch('app.choose_pdf_access', return_value=('read_only', password)) as prompt:
            self.window.open_file(str(path))
        prompt.assert_called_once()
        self.assertTrue(self.window.engine.read_only)
        wait_for(lambda: self.window.view.render_count > previous and not self.window.view.page_transition_pending)
        return path

    def control(self, name):
        return self.window.top_chrome.findChild(RibbonButton, 'ribbon_' + name)

    def select_text(self):
        view = self.window.view
        point = view.mapFromScene(QPointF(108, 84))
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
        self.assertTrue(view.has_original_selection)
        QTest.keyClick(view, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        self.assertIn('Original selection text', view.original_selection_payload()['text'])
        return view._original_selection

    def test_read_only_blocks_writes_but_preserves_navigation_search_and_open_new(self):
        w = self.window
        path = self.open_read_only(fitz.PDF_PERM_PRINT)
        before = path.read_bytes()
        revision = w.engine.revision
        self.assertIn('只读', w.doc_label.text())
        self.assertEqual(w.mode_label.text(), '只读')
        for key in ('file_save', 'file_save_as', 'file_save_copy', 'undo', 'redo', 'show_edit',
                    'insert_image', 'insert_formula', 'page_up', 'page_delete', 'page_blank',
                    'page_merge', 'extract', 'ocr_windows', 'ocr_xiaomi', 'marker'):
            self.assertFalse(self.control(key).isEnabled(), key)
        self.assertFalse(w.mode_buttons['text'].isEnabled())
        self.assertFalse(w.mode_buttons['region_select'].isEnabled())
        self.assertFalse(w.add_page_button.isEnabled())
        self.assertFalse(w.pages.dragEnabled())
        self.assertEqual(w.pages.dragDropMode(), QAbstractItemView.DragDropMode.NoDragDrop)
        self.assertTrue(w.pages.isEnabled())
        self.assertTrue(w.text_edit.isReadOnly())
        self.assertTrue(w.search.isEnabled())
        self.assertTrue(self.control('file_open').isEnabled())
        self.assertTrue(self.control('file_new').isEnabled())
        self.assertTrue(self.control('view_fit').isEnabled())
        w._set_workspace_enabled(False)
        w._set_workspace_enabled(True)
        self.assertFalse(w.add_page_button.isEnabled())
        w.view.setFocus()
        with patch.object(w, '_prompt_save_path') as picker:
            for key, modifier in ((Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier),
                                  (Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier),
                                  (Qt.Key.Key_N, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier),
                                  (Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)):
                QTest.keyClick(w.view, key, modifier)
            self.assertFalse(w.save_file())
            self.assertFalse(w.save_as())
            self.assertFalse(w.save_copy())
            picker.assert_not_called()
        self.assertEqual(w.engine.revision, revision)
        self.assertEqual(w.engine.page_count, 2)
        self.assertEqual(path.read_bytes(), before)
        w.search.setText('Find the second page')
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        self.assertEqual(w.index, 1)
        self.assertEqual(w.search_count.text(), '1 / 1')
        w.pages.setCurrentRow(0)
        self.assertEqual(w.index, 0)
        w.new_file()
        self.assertFalse(w.engine.read_only)
        self.assertNotIn('只读', w.doc_label.text())
        self.assertTrue(w.mode_buttons['text'].isEnabled())
        self.assertTrue(w.add_page_button.isEnabled())
        self.assertEqual(w.pages.dragDropMode(), QAbstractItemView.DragDropMode.InternalMove)
        self.assertTrue(w.panel.isTabEnabled(0))
        self.assertTrue(w.panel.isTabEnabled(1))

    def test_copy_denied_blocks_selection_output_and_ai_entry_points(self):
        w = self.window
        self.open_read_only(fitz.PDF_PERM_PRINT)
        selection = self.select_text()
        self.assertFalse(selection.toolbar.isVisible())
        self.assertFalse(selection.inputMethodQuery(Qt.InputMethodQuery.ImEnabled))
        self.assertIsNone(selection.inputMethodQuery(Qt.InputMethodQuery.ImSurroundingText))
        clipboard = QApplication.clipboard()
        clipboard.setText('sentinel')
        QTest.keyClick(w.view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(w.view, Qt.Key.Key_Insert, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(clipboard.text(), 'sentinel')
        for key in ('export_text', 'show_ai', 'ai_panel', 'parallel_read'):
            self.assertFalse(self.control(key).isEnabled(), key)
        self.assertFalse(w.panel.isTabEnabled(1))
        self.assertFalse(w.send_btn.isEnabled())
        self.assertEqual(w.text_edit.toPlainText(), '')
        payload = w.view.original_selection_payload()
        with patch('app.QFileDialog.getSaveFileName') as dialog, patch.object(w, '_agent_controller') as chat:
            w.selection_action('copy', payload)
            w.selection_action('agent_tag', payload)
            w.selection_action('ai_translate', payload)
            w._send_agent()
            w.send_ai()
            w.toggle_parallel_reader()
            w.export_text()
            w.export_region_ocr('protected')
            dialog.assert_not_called()
            chat.assert_not_called()
        lease = Mock()
        with self.assertRaisesRegex(ValueError, '不允许复制'):
            w._start_ai(None, [], {}, kind='agent_chat', caption='', source_lease=lease)
        lease.close.assert_called_once()
        self.assertEqual(clipboard.text(), 'sentinel')

    def test_copy_allowed_and_editing_stays_off_until_regular_document_opens(self):
        w = self.window
        self.open_read_only(fitz.PDF_PERM_PRINT | fitz.PDF_PERM_COPY)
        selection = self.select_text()
        self.assertTrue(selection.toolbar.isVisible())
        actions = {button.property('selectionAction') for button in selection.toolbar.widget().findChildren(QPushButton)}
        self.assertEqual(actions, {'copy', 'ai_translate', 'agent_tag'})
        clipboard = QApplication.clipboard()
        clipboard.setText('no cut')
        QTest.keyClick(w.view, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(clipboard.text(), 'no cut')
        QTest.keyClick(w.view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.assertIn('Original selection text', clipboard.text())
        QTest.keyClick(w.view, Qt.Key.Key_Delete)
        QTest.keyClicks(w.view, 'replacement')
        self.assertFalse(w.view.has_inline)
        self.assertFalse(w.engine.dirty)
        previous = w.view.render_count
        w.open_file(str(self.pdf('regular.pdf')))
        self.assertFalse(w.engine.read_only)
        wait_for(lambda: w.view.render_count > previous and not w.view.page_transition_pending)
        normal = self.select_text()
        self.assertTrue(normal.inputMethodQuery(Qt.InputMethodQuery.ImEnabled))
        self.assertIn('highlight', normal._allowed_actions)
        self.assertIn('text_box', normal._allowed_actions)

    def test_failed_password_and_cancel_leave_old_draft_and_recovery_unsubmitted(self):
        w = self.window
        w.open_file(str(self.pdf('regular.pdf')))
        old = w.engine.doc
        path = self.pdf('protected.pdf', fitz.PDF_PERM_PRINT)
        with patch.object(w, 'unsaved', wraps=w.unsaved) as unsaved, patch.object(w, 'recovery', Mock()) as recovery:
            with patch('app.choose_pdf_access', side_effect=[('edit', 'reader'), ('read_only', 'wrong'),
                                                            ('cancel', '')]) as prompt:
                w.open_file(str(path))
            self.assertIn('授权修改', prompt.call_args_list[1].kwargs['error'])
            self.assertIn('密码', prompt.call_args_list[2].kwargs['error'])
            unsaved.assert_not_called()
            recovery.before_document_change.assert_not_called()
        self.assertIs(w.engine.doc, old)
        self.assertFalse(w.engine.read_only)

    def test_encrypted_empty_user_password_with_edit_permission_opens_directly(self):
        w = self.window
        path = self.pdf('editable.pdf', fitz.PDF_PERM_MODIFY | fitz.PDF_PERM_COPY, reader='')
        with patch('app.choose_pdf_access') as prompt:
            w.open_file(str(path))
        prompt.assert_not_called()
        self.assertEqual(w.engine.page_count, 2)
        self.assertFalse(w.engine.read_only)


if __name__ == '__main__':
    unittest.main()
