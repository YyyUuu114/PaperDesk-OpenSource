"""Exercise the real save recovery dialogs with temporary PDFs and Qt clicks."""
import os
from pathlib import Path
import re
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QAbstractButton, QApplication, QDialog, QDialogButtonBox,
                               QFileDialog, QLabel)

from app import MainWindow
from tests_saving import deny_replace


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)
QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'save_recovery_ui'
NOTE = 'Retained local annotation'


def wait_for(predicate):
    deadline = monotonic() + 12
    while not predicate() and monotonic() < deadline:
        QTest.qWait(10)
    if not predicate():
        raise AssertionError('PDF preview did not become ready')


def normalized_label(button):
    return re.sub(r'\s+', '', button.text()).replace('&', '')


class SaveRecoveryUITests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        self.files = tempfile.TemporaryDirectory(prefix='save-recovery-', dir=QA)
        self.addCleanup(self.files.cleanup)
        self.temp = Path(self.files.name)
        self.enterContext(patch('tempfile.tempdir', str(self.temp)))
        self.enterContext(patch('app.has_key', return_value=False))
        self.enterContext(patch('credential_store._get_api', side_effect=AssertionError('Unexpected credential access')))
        self.source = self.temp / 'original.pdf'
        self.make_pdf(self.source, 'Original text', (0.1, 0.3, 0.8))
        self.source_bytes = self.source.read_bytes()
        self.original_pixels = self.raster(self.source)
        self.window = MainWindow()
        self.addCleanup(self.close_window)
        self.window.resize(1280, 800)
        self.window.show()
        self.window.activateWindow()
        self.window.open_file(str(self.source))
        self.wait_preview()
        self.window.engine.add_note(0, (260, 260), NOTE)
        self.window.refresh(preserve_view=True)
        self.wait_preview()

    def close_window(self):
        h = self.window
        h._update_close_approved = True
        if h.isVisible():
            h.close()
        if h.engine.doc is not None:
            h.engine.doc.close()
            h.engine.doc = None
        h.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    @staticmethod
    def make_pdf(path, text, color):
        with fitz.open() as doc:
            page = doc.new_page(width=400, height=480)
            page.insert_text((30, 60), text)
            page.insert_text((30, 105), 'a + b', fontname='tiro', fontsize=14)
            page.draw_line((30, 110), (62, 110), color=color, width=1)
            page.insert_text((43, 126), 'c', fontname='tiro', fontsize=14)
            page.draw_rect(fitz.Rect(29, 145, 170, 190), fill=color, color=color)
            doc.new_page(width=420, height=440).insert_text((30, 60), 'Second page')
            doc.save(path)

    @staticmethod
    def raster(document):
        if isinstance(document, Path):
            with fitz.open(document) as opened:
                return SaveRecoveryUITests.raster(opened)
        return [page.get_pixmap(annots=False).samples for page in document]

    def wait_preview(self):
        view = self.window.view
        wait_for(lambda: not view.page_transition_pending and not view.render_busy and view.render_count > 0)

    def assert_edit_retained(self):
        e = self.window.engine
        self.assertTrue(e.dirty)
        self.assertEqual(e.path, str(self.source))
        self.assertEqual(e.source_path, str(self.source))
        self.assertTrue(e.can_undo)
        page = e.doc[0]
        self.assertEqual([a.info['content'] for a in page.annots()], [NOTE])
        self.assertEqual(self.raster(e.doc), self.original_pixels)
        self.assertFalse(list(self.temp.glob('.paperdesk-*')))

    def assert_saved_pdf(self, path, notes=(NOTE,)):
        with fitz.open(path) as saved:
            self.assertEqual(saved.page_count, 2)
            self.assertEqual(self.raster(saved), self.original_pixels)
            page = saved[0]
            self.assertEqual([annotation.info['content'] for annotation in page.annots()], list(notes))
            self.assertIn('Times-Roman', [font[3] for font in page.get_fonts()])
        self.assertFalse(list(self.temp.glob('.paperdesk-*')))

    def move_source(self):
        moved = self.source.with_name('moved.pdf')
        self.source.rename(moved)
        return moved

    def replace_source(self):
        replacement = self.temp / 'external.pdf'
        self.make_pdf(replacement, 'Externally changed text', (0.9, 0.2, 0.1))
        replacement.replace(self.source)
        return self.source.read_bytes()

    def click_dialog(self, button, *, recovery=True):
        def click(dialog):
            if recovery:
                choices = [normalized_label(b) for b in dialog.findChildren(QAbstractButton) if b.isVisible()]
                self.assertTrue(any('另存为' in label for label in choices), choices)
                self.assertTrue(any('保存' in label and '副本' in label for label in choices), choices)
            target = next((b for b in dialog.findChildren(QAbstractButton)
                           if b.isVisible() and normalized_label(b) == button), None)
            if target is None:
                target = next((b for b in dialog.findChildren(QAbstractButton)
                               if b.isVisible() and button in normalized_label(b)), None)
            self.assertIsNotNone(target, f'{dialog.windowTitle()} lacks {button!s}')
            QTest.mouseClick(target, Qt.MouseButton.LeftButton)
        return click

    def choose_path(self, path):
        def choose(dialog):
            self.assertIsInstance(dialog, QFileDialog)
            if path is None:
                QTest.keyClick(dialog, Qt.Key.Key_Escape)
                return
            dialog.setDirectory(str(path.parent))
            dialog.selectFile(path.name)
            box = dialog.findChild(QDialogButtonBox)
            self.assertIsNotNone(box)
            button = box.button(QDialogButtonBox.StandardButton.Save)
            self.assertIsNotNone(button)
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        return choose

    def drive(self, action, *steps):
        """Each real modal receives one queued click. Unexpected dialogs close and fail."""
        pending = list(steps)
        seen, failures = [], []
        timer = QTimer()
        timer.setInterval(15)
        deadline = monotonic() + 8
        capture = os.environ.get('PAPERDESK_PD184_CAPTURE')

        def poll():
            dialogs = [w for w in APP.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible()]
            if monotonic() >= deadline:
                failures.append('Timed out waiting for planned dialog clicks')
                for dialog in dialogs:
                    dialog.reject()
                return
            new = next((dialog for dialog in dialogs if dialog not in seen), None)
            if new is None:
                return
            seen.append(new)
            try:
                if capture:
                    new.grab().save(str(QA / f'{self._testMethodName}-{len(seen)}.png'))
                self.assertTrue(pending, f'Unexpected dialog {new.windowTitle()!r}')
                pending.pop(0)(new)
            except Exception as error:
                failures.append(str(error))
                new.reject()

        timer.timeout.connect(poll)
        timer.start()
        try:
            result = action()
        finally:
            timer.stop()
        self.assertFalse(failures, failures)
        self.assertFalse(pending, 'The action did not open all planned dialogs')
        return result

    def test_moved_source_cancel_leaves_original_and_local_edits(self):
        moved = self.move_source()
        self.assertFalse(self.drive(self.window.save_file, self.click_dialog('继续编辑')))
        self.assertFalse(self.source.exists())
        self.assertEqual(moved.read_bytes(), self.source_bytes)
        self.assert_edit_retained()
        self.wait_preview()

    def test_external_change_save_copy_keeps_active_target_and_dirty_state(self):
        external = self.replace_source()
        copy = self.temp / 'copy.pdf'
        self.drive(self.window.save_file, self.click_dialog('副本'), self.choose_path(copy))
        self.assertEqual(self.source.read_bytes(), external)
        self.assert_saved_pdf(copy)
        self.assert_edit_retained()
        self.wait_preview()

    def test_moved_source_save_as_changes_the_next_ctrl_s_target(self):
        moved = self.move_source()
        new_path = self.temp / 'renamed.pdf'
        self.assertTrue(self.drive(self.window.save_file, self.click_dialog('另存为'), self.choose_path(new_path)))
        self.assertEqual(self.window.engine.path, str(new_path))
        self.assertEqual(self.window.engine.source_path, str(new_path))
        self.assertFalse(self.window.engine.dirty)
        self.assert_saved_pdf(new_path)
        self.wait_preview()
        self.window.engine.add_note(0, (280, 280), 'Second save')
        self.window.activateWindow()
        QTest.qWait(20)
        self.drive(lambda: QTest.keyClick(self.window, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier))
        wait_for(lambda: not self.window.engine.dirty)
        self.assert_saved_pdf(new_path, (NOTE, 'Second save'))
        self.assertFalse(self.source.exists())
        self.assertEqual(moved.read_bytes(), self.source_bytes)

    def test_cancel_target_picker_preserves_external_file_and_edits(self):
        external = self.replace_source()
        for choice in ('另存为', '副本'):
            with self.subTest(choice=choice):
                self.assertFalse(self.drive(self.window.save_file, self.click_dialog(choice), self.choose_path(None)))
                self.assertEqual(self.source.read_bytes(), external)
                self.assert_edit_retained()
                self.assertEqual(list(self.temp.glob('*.pdf')), [self.source])

    @unittest.skipUnless(os.name == 'nt', 'Uses a Windows file-sharing lock')
    def test_real_write_failure_cancel_preserves_file_and_allows_retry(self):
        with deny_replace(self.source):
            self.assertFalse(self.drive(self.window.save_file, self.click_dialog('继续编辑')))
        self.assertEqual(self.source.read_bytes(), self.source_bytes)
        self.assert_edit_retained()
        self.wait_preview()
        self.assertTrue(self.drive(self.window.save_file))
        self.assert_saved_pdf(self.source)

    def test_close_save_then_cancel_recovery_keeps_the_document_open(self):
        moved = self.move_source()
        self.assertFalse(self.drive(self.window.close,
                                    self.click_dialog('保存', recovery=False),
                                    self.click_dialog('继续编辑')))
        self.assertTrue(self.window.isVisible())
        self.assert_edit_retained()
        self.assertEqual(moved.read_bytes(), self.source_bytes)
        self.assertFalse(self.source.exists())

    def test_close_save_then_copy_keeps_the_dirty_document_open(self):
        external = self.replace_source()
        copy = self.temp / 'close-copy.pdf'
        self.assertFalse(self.drive(self.window.close,
                                    self.click_dialog('保存', recovery=False),
                                    self.click_dialog('副本'), self.choose_path(copy)))
        self.assertTrue(self.window.isVisible())
        self.assert_edit_retained()
        self.assert_saved_pdf(copy)
        self.assertEqual(self.source.read_bytes(), external)

    def test_close_after_save_as_keeps_both_versions(self):
        external = self.replace_source()
        target = self.temp / 'saved-on-close.pdf'
        self.assertTrue(self.drive(self.window.close,
                                   self.click_dialog('保存', recovery=False),
                                   self.click_dialog('另存为'), self.choose_path(target)))
        self.assertFalse(self.window.isVisible())
        self.assertEqual(self.window.engine.path, str(target))
        self.assertFalse(self.window.engine.dirty)
        self.assert_saved_pdf(target)
        self.assertEqual(self.source.read_bytes(), external)

    def test_non_path_failure_is_reported_without_offering_another_destination(self):
        with patch.object(self.window.engine, '_write_atomic', side_effect=ValueError('QA injected PDF serialization failure')):
            self.assertFalse(self.drive(self.window.save_file))
        self.assertIsNone(APP.activeModalWidget())
        self.assertTrue(any('QA injected PDF serialization failure' in label.text()
                            for label in self.window.findChildren(QLabel) if label.isVisible()))
        self.assert_edit_retained()
        self.assertEqual(self.source.read_bytes(), self.source_bytes)


if __name__ == '__main__':
    if os.environ.get('PAPERDESK_PD184_CAPTURE') and os.name == 'nt':
        font = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / 'msyh.ttc'
        QFontDatabase.addApplicationFont(str(font))
    unittest.main()
