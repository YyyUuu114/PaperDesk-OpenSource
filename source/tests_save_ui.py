"""Saving through MainWindow with real renderer processes and isolated PDFs."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPlainTextEdit, QPushButton

from app import MainWindow
from engine import SavePathError


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)


def wait_for(predicate, timeout=10):
    deadline = time.perf_counter() + timeout
    while not predicate():
        if time.perf_counter() >= deadline:
            raise AssertionError("Timed out waiting for save/preview")
        QTest.qWait(5)


class SaveUIIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.files = tempfile.TemporaryDirectory(prefix="paperdesk-save-ui-")
        self.directory = Path(self.files.name).resolve()
        self.source = self.directory / "original.pdf"
        self.make_pdf(self.source)
        self.window = MainWindow()
        self.errors = []
        self.window.error = lambda error: self.errors.append(str(error))
        self.window.show()
        self.window.activateWindow()
        self.window.open_file(str(self.source))
        self.wait_preview()
        self.assertFalse(self.errors)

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
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.window = None
        self.files.cleanup()

    @staticmethod
    def make_pdf(path, text="Original engineering text", color=(.1, .3, .8), **save_options):
        with fitz.open() as document:
            page = document.new_page(width=400, height=500)
            page.insert_text((30, 50), text, fontsize=16)
            page.draw_rect(fitz.Rect(40, 90, 200, 190), color=color, fill=color)
            document.new_page(width=400, height=500)
            document.save(path, **save_options)

    def test_history_hint_tracks_visible_note_without_an_extra_render(self):
        window = self.window
        view = window.view
        self.assertTrue(window.edit(self.edit))
        self.wait_preview()
        with patch('history_feedback.motion_enabled', return_value=True):
            for navigate in (window.undo_action, window.redo_action):
                renders = view.render_count
                navigate()
                self.wait_preview()
                hint = window.history_feedback
                self.assertTrue(hint.isVisible())
                self.assertTrue(hint.geometry().contains(view.mapFromScene(288, 288)))
                self.assertLess(hint.width(), view.viewport().width() // 2)
                self.assertEqual(view.render_count, renders + 1)
            wait_for(lambda: not hint.isVisible(), timeout=2)
        with patch('history_feedback.motion_enabled', return_value=False):
            window.undo_action()
            self.wait_preview()
            self.assertFalse(hint.isVisible())

    def test_switch_document_preserves_quick_formula_until_discard_confirmed(self):
        window = self.window
        quick = window.formula_quick_edit
        other = self.directory / 'other.pdf'
        self.make_pdf(other)
        document = window.engine.doc
        try:
            quick.source_edit.setPlainText('E=mc^2')
            with patch('app.choose_modal', return_value='cancel') as prompt:
                window.open_file(str(other))
                prompt.assert_called_once()
            self.assertIs(window.engine.doc, document)
            self.assertEqual(quick.draft_text(), 'E=mc^2')
            with patch('app.choose_modal', return_value='discard'):
                window.open_file(str(other))
            self.assertEqual(Path(window.engine.path), other)
            self.assertEqual(quick.draft_text(), '')
        finally:
            quick.clear_draft()

    def test_open_damaged_pdf_then_choose_another_or_switch_documents(self):
        window = self.window
        damaged = self.directory / 'damaged.pdf'
        damaged.write_bytes(b'%PDF-1.7\ntruncated')
        other = self.directory / 'other.pdf'
        self.make_pdf(other, 'Different text')
        original = window.engine.doc
        window.open_file(str(damaged))
        self.assertIs(window.engine.doc, original)
        alert = window._feedback_notices.alert
        self.assertTrue(any('损坏' in label.text() for label in alert.findChildren(QLabel)))
        button = next(b for b in alert.findChildren(QPushButton) if b.text() == '打开其他 PDF…')
        with patch('app.QFileDialog.getOpenFileName', return_value=(str(other), 'PDF')) as picker:
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            picker.assert_called_once()
        self.wait_preview()
        self.assertEqual(Path(window.engine.path), other)
        window.open_file(str(self.directory / 'missing.pdf'))
        alert = window._feedback_notices.alert
        self.assertTrue(any('找不到文件' in label.text() for label in alert.findChildren(QLabel)))
        button = next(b for b in alert.findChildren(QPushButton) if b.text() == '打开其他 PDF…')
        window.open_file(str(self.source))
        with patch('app.QFileDialog.getOpenFileName') as picker:
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            picker.assert_not_called()
        self.assertEqual(Path(window.engine.path), self.source)

    def test_retry_preview_for_current_document(self):
        self.window._preview_error('测试预览失败')
        alert = self.window._feedback_notices.alert
        button = next(b for b in alert.findChildren(QPushButton) if b.text() == '重试预览')
        with patch.object(self.window, '_resume_save_preview', wraps=self.window._resume_save_preview) as resume:
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            resume.assert_called_once_with(force_snapshot=True)
        self.wait_preview()
        self.assertEqual(Path(self.window.engine.path), self.source)

    def wait_preview(self):
        window = self.window
        wait_for(lambda: window.renderer._process is not None and not window.renderer._opening
                 and not window.view.render_busy and window.view.render_scale > 0)
        window.thumb_timer.stop()

    def edit(self, text="Uncommitted note"):
        # Deliberately keep the worker on the original source until Save so
        # this covers its real Windows file handle, rather than a snapshot.
        self.window.engine.add_note(0, (280, 280), text)

    def raster(self):
        result = []
        self.window.renderer.request_render(0, 1, None, result.append)
        wait_for(lambda: bool(result))
        self.assertNotIn("error", result[0])
        return result[0]["samples"]

    def notes(self, path, password=""):
        with fitz.open(path) as document:
            if password:
                document.authenticate(password)
            page = document[0]
            return [annotation.info["content"] for annotation in page.annots()]

    def test_ctrl_s_releases_source_worker_handle_and_reopens_saved_pdf(self):
        window = self.window
        old_worker = window.renderer._process
        self.assertEqual(window.renderer._source[0], str(self.source))
        if os.name == "nt":
            moved = self.directory / "unexpectedly-unlocked.pdf"
            try:
                self.source.rename(moved)
            except PermissionError:
                pass
            else:
                moved.rename(self.source)
                self.fail("The real raster worker did not hold its opened source file")
        self.edit("Saved through Ctrl+S")
        window.activateWindow()
        QTest.qWait(20)
        QTest.keyClick(window, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
        wait_for(lambda: not window.engine.dirty or bool(self.errors))
        self.assertFalse(self.errors)
        self.wait_preview()
        self.assertIsNot(window.renderer._process, old_worker)
        self.assertEqual(self.notes(self.source), ["Saved through Ctrl+S"])
        self.assertEqual(window.renderer._source[0], str(self.source))
        self.assertEqual(self.raster(), window.engine.doc[0].get_pixmap(alpha=False, colorspace=fitz.csRGB).samples)

    def test_external_conflict_restores_memory_snapshot_not_changed_disk(self):
        window = self.window
        self.edit("Keep my unsaved annotation")
        before = window.engine.doc[0].get_pixmap(alpha=False, colorspace=fitz.csRGB).samples
        # Another application replaces the file between opening and saving.
        window.view.continuous.shutdown()
        window.renderer.release_document()
        self.make_pdf(self.source, text="Changed by another editor", color=(.9, .1, .1))
        external = self.source.read_bytes()
        with patch.object(window, '_save_error_choice', return_value=None) as choice:
            self.assertFalse(window.save_file())
        self.assertIsInstance(choice.call_args.args[0], SavePathError)
        self.assertFalse(self.errors)
        self.assertTrue(window.engine.dirty)
        self.assertEqual(self.source.read_bytes(), external)
        self.wait_preview()
        self.assertNotEqual(window.renderer._source[0], str(self.source))
        self.assertEqual(self.raster(), before)
        self.assertIn("Original engineering text", window.engine.extract_text(0))
        self.assertEqual(next(window.engine.doc[0].annots()).info["content"], "Keep my unsaved annotation")

    def test_clean_external_conflict_also_forces_memory_snapshot(self):
        window = self.window
        before = self.raster()
        window.view.continuous.shutdown()
        window.renderer.release_document()
        self.make_pdf(self.source, text="Externally replaced clean file", color=(.9, .1, .1))
        with patch.object(window, '_save_error_choice', return_value=None):
            self.assertFalse(window.save_file())
        self.assertFalse(window.engine.dirty)
        self.wait_preview()
        self.assertNotEqual(window.renderer._source[0], str(self.source))
        self.assertEqual(self.raster(), before)

    def test_save_as_changes_following_ctrl_s_target(self):
        window = self.window
        original = self.source.read_bytes()
        target = self.directory / "renamed.pdf"
        self.edit("First edit")
        with patch("app.QFileDialog.getSaveFileName", return_value=(str(target), "PDF")):
            self.assertTrue(window.save_as())
        self.wait_preview()
        self.assertEqual(window.engine.path, str(target))
        self.assertEqual(window.engine.source_path, str(target))
        self.assertIn("renamed.pdf", window.windowTitle())
        self.edit("Second edit")
        window.activateWindow()
        QTest.qWait(20)
        QTest.keyClick(window, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
        wait_for(lambda: not window.engine.dirty or bool(self.errors))
        self.assertFalse(self.errors)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.notes(target), ["First edit", "Second edit"])

    def test_save_copy_keeps_current_path_and_unsaved_edits(self):
        window = self.window
        original = self.source.read_bytes()
        worker = window.renderer._process
        self.edit("Copy includes edit")
        target = self.directory / "copy.pdf"
        with patch("app.QFileDialog.getSaveFileName", return_value=(str(target), "PDF")):
            self.assertTrue(window.save_copy())
        self.assertTrue(window.engine.dirty)
        self.assertEqual(window.engine.path, str(self.source))
        self.assertEqual(window.engine.source_path, str(self.source))
        self.assertIs(window.renderer._process, worker)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.notes(target), ["Copy includes edit"])
        self.assertIn("未保存", window.doc_label.text())

    def test_chat_edit_permission_follows_save_target(self):
        window = self.window
        sidebar = window.agent_sidebar
        sidebar.edit_toggle_action.trigger()
        self.assertTrue(sidebar.edit_tools_enabled)
        self.edit("Primary document")
        self.assertTrue(window.save_file())
        self.assertTrue(sidebar.edit_tools_enabled)
        with patch("app.QFileDialog.getSaveFileName", return_value=(str(self.directory / "copy.pdf"), "PDF")):
            self.assertTrue(window.save_copy())
        self.assertTrue(sidebar.edit_tools_enabled)
        with patch("app.QFileDialog.getSaveFileName", return_value=(str(self.directory / "new-target.pdf"), "PDF")):
            self.assertTrue(window.save_as())
        self.assertFalse(sidebar.edit_tools_enabled)

    def test_encrypted_preview_snapshot_then_save_preserves_owner_and_user(self):
        window = self.window
        target = self.directory / "encrypted.pdf"
        permissions = fitz.PDF_PERM_MODIFY | fitz.PDF_PERM_PRINT
        self.make_pdf(target, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="reader",
                      owner_pw="distinct-owner", permissions=permissions)
        with patch("app.choose_pdf_access", return_value=("edit", "reader")):
            window.open_file(str(target))
        self.wait_preview()
        self.edit("Encrypted edit")
        window.refresh(preserve_view=True)
        self.wait_preview()
        snapshot, password = window.renderer._source
        self.assertNotEqual(snapshot, str(target))
        self.assertEqual(password, "reader")
        with fitz.open(snapshot) as document:
            self.assertEqual(document.authenticate("reader"), 2)
            self.assertIn("Original engineering text", document[0].get_text())
        self.assertTrue(window.save_file())
        self.wait_preview()
        with fitz.open(target) as saved:
            self.assertEqual(saved.authenticate("reader"), 2)
            self.assertEqual(saved.permissions, window.engine._permissions)
            self.assertEqual(saved.authenticate("distinct-owner"), 4)
            self.assertIn("Original engineering text", saved[0].get_text())
        self.assertEqual(self.notes(target, "reader"), ["Encrypted edit"])
        self.assertIn("Original engineering text", window.engine.extract_text(0))

    def test_empty_user_restricted_document_prompts_for_owner_password(self):
        window = self.window
        target = self.directory / "restricted.pdf"
        self.make_pdf(target, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="",
                      owner_pw="distinct-owner", permissions=fitz.PDF_PERM_PRINT)
        with patch("app.choose_pdf_access", return_value=("edit", "distinct-owner")) as prompt:
            window.open_file(str(target))
        self.assertEqual(prompt.call_count, 1)
        self.assertFalse(self.errors)
        self.wait_preview()
        self.edit("Owner-authorized edit")
        self.assertTrue(window.save_file())
        with fitz.open(target) as saved:
            self.assertEqual(saved.authenticate(""), 2)
            self.assertFalse(saved.permissions & fitz.PDF_PERM_MODIFY)
            self.assertEqual(saved.authenticate("distinct-owner"), 4)

    def test_read_only_needs_the_opening_password_and_cancel_keeps_original(self):
        target = self.directory / "protected.pdf"
        self.make_pdf(target, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="reader",
                      owner_pw="owner", permissions=fitz.PDF_PERM_PRINT)
        original = self.window.engine.doc
        with patch("app.choose_pdf_access", side_effect=[("read_only", ""), ("cancel", "")]) as prompt:
            self.window.open_file(str(target))
        self.assertIn("密码", prompt.call_args.kwargs["error"])
        self.assertIs(self.window.engine.doc, original)
        self.assertFalse(self.window.engine.read_only)
        before = target.read_bytes()
        with patch("app.choose_pdf_access", side_effect=[("edit", "reader"), ("read_only", "reader")]) as prompt:
            self.window.open_file(str(target))
        self.assertIn("权限", prompt.call_args.kwargs["error"])
        self.wait_preview()
        self.assertTrue(self.window.engine.read_only)
        self.assertEqual(target.read_bytes(), before)
        self.assertFalse(self.errors)

    def move_original(self):
        self.window.view.continuous.shutdown()
        self.window.renderer.release_document()
        moved = self.source.with_name('moved.pdf')
        self.source.rename(moved)
        return moved

    def test_save_as_after_move_switches_to_new_path_preserving_sidebar_draft(self):
        window = self.window
        self.edit('Keep annotation')
        moved = self.move_original()
        original = moved.read_bytes()
        window.mark_selection(dict(kind='text', rect=[30, 30, 250, 70], text='Original', label='text'))
        window.text_edit.setPlainText('Unapplied sidebar draft')
        target = self.directory / 'rescued.pdf'
        with patch.object(window, '_save_error_choice', return_value='as'), \
                patch('app.QFileDialog.getSaveFileName', return_value=(str(target), 'PDF')):
            self.assertTrue(window.save_file())
        self.assertEqual(window.engine.path, str(target))
        self.assertFalse(window.engine.dirty)
        self.assertEqual(window.text_edit.toPlainText(), 'Unapplied sidebar draft')
        self.assertEqual(self.notes(target), ['Keep annotation'])
        self.assertFalse(self.source.exists())
        self.assertEqual(moved.read_bytes(), original)

    def test_retry_failure_and_cancel_keep_document_and_sidebar(self):
        window = self.window
        self.edit('Still editing')
        self.move_original()
        window.mark_selection(dict(kind='text', rect=[30, 30, 250, 70], text='Original', label='text'))
        window.text_edit.setPlainText('Draft after retry')
        missing = self.directory / 'missing' / 'copy.pdf'
        with patch.object(window, '_save_error_choice', side_effect=['copy', 'as']) as choices, \
                patch('app.QFileDialog.getSaveFileName', side_effect=[(str(missing), 'PDF'), ('', '')]):
            self.assertFalse(window.save_file())
        self.assertEqual(choices.call_count, 2)
        self.assertTrue(window.engine.dirty)
        self.assertEqual(window.engine.path, str(self.source))
        self.assertEqual(window.text_edit.toPlainText(), 'Draft after retry')
        self.assertEqual(next(window.engine.doc[0].annots()).info['content'], 'Still editing')
        self.assertFalse(missing.exists())
        self.assertFalse(self.source.exists())

    def test_new_document_does_not_replace_dirty_original_after_saving_copy(self):
        window = self.window
        self.edit('Keep active document')
        self.move_original()
        target = self.directory / 'copy.pdf'
        with patch.object(window, '_save_error_choice', return_value='copy'), \
                patch('app.QFileDialog.getSaveFileName', return_value=(str(target), 'PDF')), \
                patch('app.choose_modal', return_value='save'):
            window.new_file()
        self.assertEqual(self.notes(target), ['Keep active document'])
        self.assertEqual(window.engine.path, str(self.source))
        self.assertTrue(window.engine.dirty)

    def test_committed_save_returns_success_when_preview_restart_fails(self):
        window = self.window
        self.edit("Committed before preview failure")
        with patch.object(window.renderer, "set_document", side_effect=RuntimeError("fixture restart failed")):
            self.assertTrue(window.save_file())
        self.assertFalse(window.engine.dirty)
        self.assertFalse(self.errors)
        self.assertEqual(self.notes(self.source), ["Committed before preview failure"])
        alert = window._feedback_notices.alert
        texts = [label.text() for label in alert.findChildren(QLabel)]
        texts.extend(field.toPlainText() for field in alert.findChildren(QPlainTextEdit))
        self.assertIn('已保存', texts)
        self.assertTrue(any('预览' in value for value in texts))
        # Recovery remains possible without redoing or losing the saved edit.
        retry = next(b for b in alert.findChildren(QPushButton) if b.text() == '重试预览')
        QTest.mouseClick(retry, Qt.MouseButton.LeftButton)
        self.wait_preview()
        self.assertEqual(self.notes(self.source), ["Committed before preview failure"])


if __name__ == "__main__":
    unittest.main()
