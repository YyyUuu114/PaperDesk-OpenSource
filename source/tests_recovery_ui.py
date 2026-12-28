"""Recovery integration: real Qt, PDF snapshots and Windows DPAPI; no credentials."""
import ctypes
from ctypes import wintypes
from concurrent.futures import Future
import hashlib
import os
if os.name == 'nt':
    ctypes.windll.kernel32.SetErrorMode(0x8003)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import tempfile
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, Qt, QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QPushButton

import app
from recovery_store import RecoveryStore

QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)
QA = Path(__file__).resolve().parents[1] / '.build/qa/recovery_ui/EXT'
QA.mkdir(parents=True, exist_ok=True)


class RecoveryUITests(unittest.TestCase):
    def setUp(self):
        self.files = tempfile.TemporaryDirectory(dir=QA)
        self.addCleanup(self.files.cleanup)
        self.root = Path(self.files.name)
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.window = app.MainWindow(recovery_root=self.root/'recovery')
        self.window.show()
        self.window.error = lambda error: self.fail(str(error))
        self.source = self.root/'source.pdf'
        with fitz.open() as doc:
            doc.new_page(width=400, height=400).insert_text((40, 50), 'Original text')
            doc.save(self.source)
        self.original = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.window.open_file(str(self.source))

    def tearDown(self):
        h = self.window
        h.recovery.about_to_quit()
        h.recovery.store.flush(5)
        h.recovery = None
        h.view.finish_inline()
        h.inline_context = None
        if h.formulas.dialog:
            h.formulas.dialog.reject()
        h._update_close_approved = True
        h.close()
        h.engine.doc.close()
        h.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def wait_preview(self, window):
        view = window.view
        deadline = monotonic() + 15
        while view.render_count == 0 or view.page_transition_pending or view.page_rect.isEmpty():
            self.assertLess(monotonic(), deadline, 'Recovery page did not render')
            QTest.qWait(10)

    def wait_recovery(self, controller):
        deadline = monotonic() + 4
        while controller.tasks:
            self.assertLess(monotonic(), deadline, 'Recovery feedback transition timed out')
            controller.tick()
            QTest.qWait(10)

    def click_confirmation(self, parent, button_text, accept_text=None):
        observed = []
        def interact():
            modal = QApplication.activeModalWidget()
            observed.append((modal.windowTitle(), modal.focusWidget().text()))
            if accept_text is None:
                QTest.keyClick(modal.focusWidget(), Qt.Key.Key_Return)
            else:
                accept = next(button for button in modal.findChildren(QPushButton) if button.text() == accept_text)
                QTest.mouseClick(accept, Qt.MouseButton.LeftButton)
        QTimer.singleShot(0, interact)
        target = next(button for button in parent.findChildren(QPushButton) if button.text() == button_text)
        QTest.mouseClick(target, Qt.MouseButton.LeftButton)
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0][1], '取消')
        return observed[0][0]

    def draft(self):
        h = self.window
        self.wait_preview(h)
        h.mode('text')
        h.draw_region((40, 150, 350, 240))
        self.assertTrue(h.view.has_inline)
        h.view.inline_editor.setPlainText('Uncommitted draft Ω and ∫')
        return h.recovery

    def persisted(self):
        c = self.window.recovery
        self.assertTrue(c.checkpoint_now(5))
        c.tick()
        sid = c.session
        c.about_to_quit()
        reader = RecoveryStore(self.root/'recovery')
        self.addCleanup(lambda: reader.close(5))
        return reader, sid

    def test_committed_pdf_and_uncommitted_draft_survive_separately(self):
        h = self.window
        h.edit(lambda: h.engine.add_note(0, (30, 90), 'Committed in memory'))
        self.draft()
        reader, sid = self.persisted()
        record = reader.load(sid)
        self.assertEqual(record['draft']['text'], 'Uncommitted draft Ω and ∫')
        with fitz.open(stream=record['pdf_bytes'], filetype='pdf') as doc:
            self.assertIn('Committed in memory', next(doc[0].annots()).info['content'])
            self.assertNotIn('Uncommitted', doc[0].get_text())
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), self.original)

    def test_continuous_editing_gets_periodic_checkpoint(self):
        c = self.draft()
        # The fixed timer does not reset on each keystroke.
        for i in range(14):
            self.window.view.inline_editor.insertPlainText(str(i))
            QTest.qWait(90)
        self.assertIsNotNone(c.session)
        self.assertTrue(c.store.flush(5))
        self.assertTrue(list((self.root/'recovery'/c.session).glob('state-*.rec')))

    def test_cancelled_clean_draft_is_not_offered_after_restart(self):
        c = self.draft()
        self.assertTrue(c.checkpoint_now(5))
        self.window.cancel_inline()
        c.tick()
        self.assertIsNone(c.session)
        self.assertTrue(c.store.flush(5))
        self.assertEqual(c.store.list_recoverable(), [])
        self.assertFalse(list((self.root/'recovery').glob('*/state-*.rec')))

    def test_save_copy_keeps_recovery_and_save_original_retires_it(self):
        h = self.window
        h.edit(lambda: h.engine.add_note(0, (30, 90), 'Saved copy'))
        c = h.recovery
        self.assertTrue(c.checkpoint_now(5))
        sid = c.session
        self.assertTrue(h._save_document(self.root/'copy.pdf', copy=True))
        self.assertEqual(c.session, sid)
        self.assertTrue(h.engine.dirty)
        self.assertTrue(h._save_document(self.source))
        self.assertTrue(c.store.flush(5))
        self.assertIsNone(c.session)
        self.assertFalse(list((self.root/'recovery').glob('*/state-*.rec')))

    def test_external_change_does_not_mix_new_pdf_with_old_draft(self):
        self.draft()
        replacement = self.root/'external.pdf'
        with fitz.open() as doc:
            doc.new_page().insert_text((30, 50), 'External replacement')
            doc.save(replacement)
        # The rendered source is open in the worker; simulate the external replacement
        # after it releases the Windows file handle, without checkpointing the draft.
        self.window.renderer.release_document()
        os.replace(replacement, self.source)
        reader, sid = self.persisted()
        with fitz.open(stream=reader.load(sid)['pdf_bytes'], filetype='pdf') as doc:
            self.assertIn('Original text', doc[0].get_text())
            self.assertNotIn('External replacement', doc[0].get_text())

    def test_saved_pdf_preserves_sidebar_draft_even_after_page_refresh(self):
        h = self.window
        h.mark_selection(dict(kind='text', rect=[30, 30, 250, 70], text='Original text', label='text'))
        h.text_edit.setPlainText('Sidebar uncommitted work')
        h.recovery.capture()
        self.assertTrue(h._save_document(self.root/'saved.pdf'))
        h.recovery.tick()
        reader, sid = self.persisted()
        self.assertEqual(reader.load(sid)['draft']['text'], 'Sidebar uncommitted work')

    def test_new_document_keeps_unapplied_draft_recovery(self):
        h = self.window
        h.mark_selection(dict(kind='text', rect=[30, 30, 250, 70], text='Original text', label='text'))
        h.text_edit.setPlainText('Preserve on new document')
        h.new_file()
        h.recovery.store.flush(5)
        h.recovery.about_to_quit()
        reader = RecoveryStore(self.root/'recovery')
        self.addCleanup(lambda: reader.close(5))
        records = [reader.load(r['session_id']) for r in reader.list_recoverable()]
        self.assertTrue(any(r['draft'] and r['draft']['text'] == 'Preserve on new document' for r in records))

    def test_failed_checkpoint_does_not_discard_sidebar_on_switch(self):
        h = self.window
        h.mark_selection(dict(kind='text', rect=[30, 30, 250, 70], text='Original text', label='text'))
        h.text_edit.setPlainText('Do not lose this')
        original = h.engine.doc
        errors = []
        h.error = lambda error: errors.append(str(error))
        with patch.object(h.recovery.store, 'checkpoint_file', side_effect=OSError('disk full')):
            h.new_file()
        self.assertIs(h.engine.doc, original)
        self.assertEqual(h.text_edit.toPlainText(), 'Do not lose this')
        self.assertTrue(errors)

    def test_old_recovery_draft_and_new_inline_both_persist(self):
        c = self.window.recovery
        c.keep_drafts(dict(kind='sidebar', text='Older recovered draft', page=0))
        self.draft()
        reader, sid = self.persisted()
        draft = reader.load(sid)['draft']
        import json
        self.assertIn('Uncommitted', draft['text'])
        self.assertEqual(json.loads(draft['extras_json'])[0]['text'], 'Older recovered draft')

    def test_save_does_not_disconnect_open_recovered_draft_editor(self):
        from PySide6.QtWidgets import QPlainTextEdit
        h = self.window
        h.recovery.keep_drafts(dict(kind='sidebar', text='Recovered draft', page=0))
        h.recovery.show_draft()
        editor = h.recovery.draft_dialog.findChild(QPlainTextEdit)
        self.assertTrue(h._save_document(self.root/'saved.pdf'))
        editor.setPlainText('Latest edit after PDF save')
        reader, sid = self.persisted()
        self.assertEqual(reader.load(sid)['draft']['text'], 'Latest edit after PDF save')

    def test_restricted_empty_user_password_recovery_requests_owner_password(self):
        encrypted = self.root/'restricted.pdf'
        with fitz.open() as doc:
            doc.new_page().insert_text((30, 50), 'Restricted document')
            doc.save(encrypted, encryption=fitz.PDF_ENCRYPT_AES_256,
                     user_pw='', owner_pw='test-owner-password', permissions=fitz.PDF_PERM_PRINT)
        record = dict(pdf_bytes=encrypted.read_bytes(), metadata=dict(page_index=0), draft=None)
        with patch.object(app.QInputDialog, 'getText', return_value=('test-owner-password', True)) as prompt:
            self.window.recovery.restore(record)
        prompt.assert_called_once()
        self.assertEqual(self.window.engine.path, '')
        self.assertTrue(self.window.engine.dirty)
        self.assertIn('Restricted document', self.window.engine.extract_text(0))

    def test_shutdown_query_captures_draft_without_commit_or_prompt(self):
        c = self.draft()
        msg = wintypes.MSG()
        msg.message, msg.lParam = 0x11, 1
        with patch.object(self.window, 'commit_inline', side_effect=AssertionError('shutdown must not edit PDF')), \
             patch.object(app, 'choose_modal', side_effect=AssertionError('shutdown must not prompt')):
            self.assertEqual(c.native_event(b'windows_generic_MSG', ctypes.addressof(msg)), (True, 1))
            self.assertTrue(c.store.flush(5))
            msg.message, msg.wParam = 0x16, 0
            self.assertEqual(c.native_event(b'windows_generic_MSG', ctypes.addressof(msg)), (True, 0))
        self.assertFalse(c.ending)
        self.assertTrue(self.window.view.has_inline)
        self.assertFalse(self.window.engine.dirty)

    def test_failed_recovery_listing_retries_then_shows_manual_no_records_toast(self):
        controller = self.window.recovery
        with patch.object(controller.store, 'list_recoverable', side_effect=[OSError('test read failed'), [], []]):
            controller.show_records()
            self.wait_recovery(controller)
            tray = self.window._feedback_notices
            self.assertEqual(tray.alert.findChild(QLabel, 'feedbackDetail').text(), 'test read failed')
            controller.show_records(automatic=True)
            self.wait_recovery(controller)
            self.assertIsNone(tray.toast)
            retry = next(button for button in tray.alert.findChildren(QPushButton) if button.text() == '重试')
            QTest.mouseClick(retry, Qt.MouseButton.LeftButton)
            self.wait_recovery(controller)
        self.assertIsNone(tray.alert)
        self.assertEqual(tray.toast.accessibleName(), '没有可恢复的记录')

    def test_unavailable_recovery_alert_can_save_open_document(self):
        controller = self.window.recovery
        with patch.object(controller, 'store', None), patch.object(self.window, 'save_file') as save:
            controller.show_records()
            tray = self.window._feedback_notices
            self.assertEqual(tray.alert.findChild(QLabel, 'feedbackTitle').text(), '自动恢复不可用')
            action = next(button for button in tray.alert.findChildren(QPushButton) if button.text() == '保存 PDF')
            QTest.mouseClick(action, Qt.MouseButton.LeftButton)
            save.assert_called_once()

    def test_deleting_recovery_record_requires_confirmation_and_failure_can_retry(self):
        controller = self.window.recovery
        record = {'session_id': 'fixture-session', 'metadata': {'display_name': 'Fixture PDF'}, 'created_ns': 0}
        failed = Future()
        failed.set_exception(OSError('test delete failed'))
        complete = Future()
        complete.set_result(True)
        with patch.object(controller.store, 'list_recoverable', return_value=[record]), \
             patch.object(controller.store, 'discard', side_effect=[failed, complete]) as discard:
            controller.show_records()
            self.wait_recovery(controller)
            dialog = controller.records_dialog
            self.assertEqual(self.click_confirmation(dialog, '删除记录'), '删除恢复记录')
            discard.assert_not_called()
            self.assertIs(controller.records_dialog, dialog)
            self.assertEqual(self.click_confirmation(dialog, '删除记录', '删除记录'), '删除恢复记录')
            self.wait_recovery(controller)
            self.assertIsNone(controller.records_dialog)
            tray = self.window._feedback_notices
            self.assertEqual(tray.alert.findChild(QLabel, 'feedbackDetail').text(), 'test delete failed')
            retry = next(button for button in tray.alert.findChildren(QPushButton) if button.text() == '重试')
            QTest.mouseClick(retry, Qt.MouseButton.LeftButton)
            self.wait_recovery(controller)
            self.assertEqual([entry.args for entry in discard.call_args_list], [('fixture-session',)] * 2)

    def test_draft_discard_default_keeps_drafts_until_explicit_destructive_choice(self):
        controller = self.window.recovery
        draft = {'kind': 'sidebar', 'text': 'Keep unless confirmed', 'page': 0}
        controller.keep_drafts(draft)
        controller.show_draft()
        dialog = controller.draft_dialog
        self.assertEqual(self.click_confirmation(dialog, '丢弃全部草稿'), '丢弃草稿')
        self.assertEqual(controller.recovered_draft, draft)
        self.assertEqual(self.click_confirmation(dialog, '丢弃全部草稿', '丢弃全部草稿'), '丢弃草稿')
        self.assertIsNone(controller.recovered_draft)
        self.assertIsNone(controller.draft_dialog)

    def test_draft_save_alert_retries_without_obscuring_draft_controls(self):
        controller = self.window.recovery
        controller.keep_drafts({'kind': 'sidebar', 'text': 'Unapplied text', 'page': 0})
        controller.show_draft()
        dialog = controller.draft_dialog
        bottom = dialog.findChildren(QPushButton)
        save = next(button for button in bottom if button.text() == '保存草稿…')
        target = self.root / 'draft.txt'
        choices = [(str(self.root / 'missing-directory' / 'draft.txt'), ''), (str(target), '')]
        with patch.object(QFileDialog, 'getSaveFileName', side_effect=choices):
            QTest.mouseClick(save, Qt.MouseButton.LeftButton)
            QT.processEvents()
            tray = dialog._feedback_notices
            self.assertEqual(tray.alert.accessibleName(), '未能保存恢复草稿')
            for button in bottom:
                center = button.mapTo(dialog, button.rect().center())
                self.assertIs(dialog.childAt(center), button, f'Alert obscures {button.text()}')
            retry = next(button for button in tray.alert.findChildren(QPushButton) if button.text() == '另选保存位置…')
            QTest.mouseClick(retry, Qt.MouseButton.LeftButton)
        self.assertEqual(target.read_text(encoding='utf-8'), 'Unapplied text')
        self.assertIsNone(tray.alert)
        self.assertEqual(controller.recovered_draft['text'], 'Unapplied text')

    def test_missing_renderer_does_not_prevent_recovery_or_pdf_save(self):
        h = self.window
        report = SimpleNamespace(ok=False, message=lambda: 'python314.dll 缺失')
        h.integrity = SimpleNamespace(check=lambda *a, **k: report)
        h.edit(lambda: h.engine.add_note(0, (30, 90), 'Survived component loss'))
        self.assertTrue(h.recovery.checkpoint_now(5))
        self.assertIn('python314.dll', h.status.text())
        self.assertTrue(h._save_document(self.root/'rescued.pdf', copy=True))
        with fitz.open(self.root/'rescued.pdf') as doc:
            self.assertIn('Survived', next(doc[0].annots()).info['content'])

    def test_restore_never_rewrites_original_or_applies_draft(self):
        c = self.draft()
        reader, sid = self.persisted()
        record = reader.load(sid)
        h = self.window
        h.view.finish_inline()
        h.inline_context = None
        h.selection = None
        h.text_edit.clear()
        # A fresh controller represents the next app launch.
        from recovery_ui import RecoveryController
        h.recovery = RecoveryController(h, self.root/'next-recovery')
        h.recovery.restore(record)
        self.assertEqual(h.engine.path, '')
        self.assertTrue(h.engine.dirty)
        self.assertEqual(h.recovery.recovered_draft['text'], record['draft']['text'])
        self.assertNotIn('Uncommitted', h.engine.extract_text(0))
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), self.original)
        self.assertIsNotNone(h.recovery.draft_dialog)

    def test_restore_style_only_draft_recreates_canvas_runs_and_bounds(self):
        h = self.window
        self.wait_preview(h)
        h.pick((54, 47))
        h.start_inline(h.selection)
        self.assertTrue(h.view.has_inline)
        editor = h.view.inline_editor
        cursor = editor.textCursor()
        cursor.setPosition(0)
        cursor.setPosition(8, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        h.update_inline_style({'bold': True, 'color': (0.1, 0.3, 0.7)})
        runs = h.view.inline_runs()
        rect = h.view.inline_rect()
        self.assertTrue(runs[0]['style']['bold'])
        self.assertFalse(h.engine.dirty)
        reader, sid = self.persisted()
        record = reader.load(sid)
        next_window = app.MainWindow(recovery_root=self.root/'next-rich-recovery')
        self.addCleanup(next_window.deleteLater)
        self.addCleanup(next_window.renderer.shutdown)
        self.addCleanup(next_window.recovery.about_to_quit)
        next_window.error = lambda error: self.fail(str(error))
        next_window.show()
        next_window.recovery.restore(record)
        self.wait_preview(next_window)
        dialog = next_window.recovery.draft_dialog
        button = next(control for control in dialog.findChildren(QPushButton) if control.text() == '继续编辑')
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.assertTrue(next_window.view.has_inline)
        self.assertEqual(next_window.view.inline_rect(), rect)
        actual = next_window.view.inline_runs()
        self.assertEqual([(r['start'], r['end'], r['style']['bold']) for r in actual],
                         [(r['start'], r['end'], r['style']['bold']) for r in runs])
        self.assertEqual(tuple(actual[0]['style']['color']), tuple(runs[0]['style']['color']))
        self.assertEqual(next_window.view.inline_editor.textCursor().selectedText(), 'Original')
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), self.original)
        self.assertFalse(next_window.engine.owned_objects(0))


if __name__ == '__main__':
    unittest.main()
