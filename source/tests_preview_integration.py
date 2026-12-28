"""Preview lifecycle regressions using generated PDFs and real raster workers."""
from __future__ import annotations

import hashlib
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from unittest.mock import patch

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QProcess, QPointF, Qt
from PySide6.QtGui import QIcon, QPixmap, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app import MainWindow


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)


class PreviewIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.files = tempfile.TemporaryDirectory(prefix='paperdesk-preview-test-')
        self.addCleanup(self.files.cleanup)
        self.source = Path(self.files.name) / 'two-pages.pdf'
        with fitz.open() as document:
            for caption in ('Voltage and current', 'Second page'):
                page = document.new_page(width=400, height=500)
                page.insert_text((35, 65), caption, fontsize=16)
            document.save(self.source)
        self.original_digest = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.window = MainWindow()
        self.errors = []
        self.window.error = lambda error: self.errors.append(str(error))
        self.window.view.renderFailed.connect(self.errors.append)
        self.window.renderer.failed.connect(self.errors.append)
        self.window.show()
        APP.processEvents()

    def tearDown(self):
        window = self.window
        # Cleanup must not open a save dialog even when an assertion fails with
        # an editing draft present. The close test itself uses normal closeEvent.
        window.thumb_timer.stop()
        window.view.clear_page()
        window.inline_context = None
        window.engine.dirty = False
        window.close()
        window.renderer.shutdown()
        window._render_files.cleanup()
        if window.engine.doc is not None:
            window.engine.doc.close()
            window.engine.doc = None
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.files.cleanup()

    def wait_until(self, predicate, timeout=8):
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            if self.errors:
                self.fail(f'Preview reported errors: {self.errors}')
            QTest.qWait(10)
        self.assertTrue(predicate(), 'Timed out waiting for the preview worker')
        self.assertFalse(self.errors)

    def open_original(self):
        self.window.open_file(str(self.source))
        self.wait_until(lambda: self.window.view.render_count > 0
                        and not self.window.view.render_busy)

    def test_original_preview_uses_worker_without_snapshot(self):
        with patch.object(self.window.engine, 'render',
                          side_effect=AssertionError('GUI thread rasterized the PDF')) as sync_render:
            self.open_original()
            sync_render.assert_not_called()
        self.assertEqual(Path(self.window.renderer._source[0]), self.source.resolve())
        self.assertEqual(list(Path(self.window._render_files.name).iterdir()), [])
        self.assertFalse(self.window.view._raster_item.pixmap().isNull())
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), self.original_digest)

    def test_navigating_commits_draft_updates_snapshot_and_invalidates_thumbnail(self):
        self.open_original()
        window = self.window
        window.mode('text')
        window.draw_region((35, 140, 360, 240))
        self.assertTrue(window.view.has_inline)
        window.view.inline_editor.setPlainText('A committed engineering note')
        revision, epoch = window.engine.revision, window._thumb_epoch
        stale_icon = QIcon(QPixmap(12, 12))
        window._thumb_cache[0] = stale_icon
        window.pages.item(0).setIcon(stale_icon)
        with patch.object(window, 'commit_inline', wraps=window.commit_inline) as commit:
            window.pages.setCurrentRow(1)
            commit.assert_called_once_with(refresh=False)
        self.assertFalse(window.view.has_inline)
        self.assertGreater(window.engine.revision, revision)
        self.assertEqual(window._render_revision, window.engine.revision)
        self.assertGreater(window._thumb_epoch, epoch)
        self.assertIn(0, window._thumb_cache)
        self.assertNotIn(0, window._thumb_versions)
        self.assertFalse(window.pages.item(0).icon().isNull())
        snapshot = Path(window.renderer._source[0])
        self.assertEqual(snapshot.parent, Path(window._render_files.name))
        self.assertNotEqual(snapshot, self.source)
        with fitz.open(snapshot) as document:
            self.assertIn('A committed engineering note', document[0].get_text().replace('\xa0', ' '))
        self.wait_until(lambda: not window.view.render_busy and window.view.render_scale > 0)
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), self.original_digest)

    def test_zoom_and_resize_reuse_snapshot_and_preserve_editing_draft(self):
        self.open_original()
        window = self.window
        window.engine.add_note(0, (250, 300), 'Saved in the preview snapshot')
        window.refresh()
        self.wait_until(lambda: not window.view.render_busy and window.view.render_scale > 0)
        snapshot = Path(window.renderer._source[0])
        snapshot_stamp = snapshot.stat().st_mtime_ns
        revision = window.engine.revision
        window.mode('text')
        window.draw_region((35, 140, 360, 240))
        editor = window.view.inline_editor
        editor.setPlainText('Draft voltage selection')
        cursor = editor.textCursor()
        cursor.setPosition(6)
        cursor.setPosition(13, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        frame = window.view._inline
        rendered = window.view.render_count
        with patch.object(window.renderer, 'set_document', wraps=window.renderer.set_document) as set_document:
            window.resize(window.width() + 80, window.height() + 60)
            window.view.zoom(1.25)
            window.view.flush_render()
            self.wait_until(lambda: window.view.render_count > rendered and not window.view.render_busy)
            set_document.assert_not_called()
        self.assertEqual(window.engine.revision, revision)
        self.assertEqual(window._render_revision, revision)
        self.assertEqual(Path(window.renderer._source[0]), snapshot)
        self.assertEqual(snapshot.stat().st_mtime_ns, snapshot_stamp)
        self.assertEqual(list(snapshot.parent.glob('revision-*.pdf')), [snapshot])
        self.assertIs(window.view._inline, frame)
        self.assertIs(window.view.inline_editor, editor)
        self.assertEqual(editor.toPlainText(), 'Draft voltage selection')
        self.assertEqual(editor.textCursor().selectedText(), 'voltage')
        self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), (6, 13))
        self.assertNotIn('Draft voltage selection', window.engine.extract_text(0))

    def test_unmodified_close_stops_worker_and_removes_temporary_directories(self):
        self.open_original()
        window = self.window
        self.assertFalse(window.engine.dirty)
        processes = window.renderer._retired + [window.renderer._process]
        processes = [process for process in processes if process is not None]
        self.assertTrue(processes)
        self.assertTrue(any(process.state() != QProcess.ProcessState.NotRunning for process in processes))
        preview_dir = Path(window._render_files.name)
        raster_dir = Path(window.renderer._temporary.name)
        self.assertTrue(preview_dir.is_dir())
        self.assertTrue(raster_dir.is_dir())
        self.assertTrue(window.close())
        self.assertFalse(window.isVisible())
        self.assertTrue(window.renderer._closed)
        self.assertIsNone(window.renderer._process)
        self.assertTrue(all(process.state() == QProcess.ProcessState.NotRunning for process in processes))
        self.assertFalse(preview_dir.exists())
        self.assertFalse(raster_dir.exists())

    def test_original_selection_keeps_page_and_thumbnail_without_rendering(self):
        self.open_original()
        window = self.window
        view = window.view
        window.thumb_timer.stop()
        original_item = view._raster_item
        original_key = original_item.pixmap().cacheKey()
        original_transform = view.transform()
        original_thumbnail = window.pages.item(0)
        with patch.object(window.renderer, 'request_render',
                          side_effect=AssertionError('Original selection rerendered the page')) as render:
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton,
                            Qt.KeyboardModifier.NoModifier, view.mapFromScene(QPointF(55, 60)))
            self.assertTrue(view.has_original_selection)
            self.assertFalse(view.has_inline)
            self.assertIs(view._raster_item, original_item)
            self.assertEqual(original_item.pixmap().cacheKey(), original_key)
            self.assertEqual(view.transform(), original_transform)
            payload = view.original_selection_payload()
            self.assertEqual(payload['start'], payload['end'])
            window.escape_action()
            self.assertFalse(view.has_original_selection)
            self.assertFalse(view.has_inline)
            self.assertIs(window.pages.item(0), original_thumbnail)
            self.assertEqual(original_item.pixmap().cacheKey(), original_key)
            self.assertEqual(view.transform(), original_transform)
            self.assertFalse(window.engine.dirty)
            render.assert_not_called()
            self.assertFalse(self.errors)


class PreviewShutdownProcessTests(unittest.TestCase):
    def test_switching_text_blocks_then_closing_survives_interpreter_shutdown(self):
        # The subprocess must leave MainWindow alive until normal interpreter
        # shutdown: explicit deleteLater/clear_page would hide the native scene
        # item wrapper destruction-order regression this protects against.
        program = textwrap.dedent('''
            import sys
            import time
            from pathlib import Path
            from PySide6.QtCore import QPointF, Qt
            from PySide6.QtGui import QFontDatabase
            from PySide6.QtTest import QTest
            import app

            application = app.QApplication([])
            font = Path('C:/Windows/Fonts/arial.ttf')
            if font.exists():
                QFontDatabase.addApplicationFont(str(font))
            application.setStyle('Fusion')
            application.setStyleSheet(app.STYLE)
            window = app.MainWindow()
            errors = []
            window.error = lambda error: errors.append(str(error))
            window.show()
            window.open_file(sys.argv[1])
            deadline = time.monotonic() + 5
            while window.view.render_busy or window.view.render_count == 0:
                assert time.monotonic() < deadline, 'Initial preview timed out'
                QTest.qWait(5)
            for _ in range(2):
                for y in (91, 251):
                    QTest.mouseClick(window.view.viewport(), Qt.MouseButton.LeftButton,
                                     Qt.KeyboardModifier.NoModifier,
                                     window.view.mapFromScene(QPointF(100, y)))
                    assert window.view.has_original_selection, 'Text block did not open'
                    assert not window.view.has_inline
                    QTest.qWait(2)
                # Enter the actual edit overlay before cancellation so normal
                # shutdown still covers native proxy-widget/scene destruction.
                QTest.keyClick(window.view, Qt.Key.Key_X)
                assert window.view.has_inline, 'Typing did not enter the editor'
                QTest.keyClick(window.view.inline_editor, Qt.Key.Key_Escape)
                QTest.qWait(2)
                assert not window.view.has_inline
            assert not errors, errors
            assert not window.engine.dirty
            assert window.close()
            QTest.qWait(30)
            print('CLOSED_NORMALLY', flush=True)
        ''')
        with tempfile.TemporaryDirectory(prefix='paperdesk-close-test-') as directory:
            source = Path(directory) / 'two-text-blocks.pdf'
            with fitz.open() as document:
                page = document.new_page(width=600, height=450)
                page.insert_text((60, 100), 'First voltage text block', fontsize=18)
                page.insert_text((60, 260), 'Second current text block', fontsize=18)
                document.save(source)
            environment = dict(os.environ, QT_QPA_PLATFORM='offscreen',
                               TEMP=directory, TMP=directory)
            result = subprocess.run(
                [sys.executable, '-X', 'faulthandler', '-c', program, str(source)],
                cwd=Path(__file__).resolve().parent, env=environment,
                capture_output=True, text=True, encoding='utf-8', errors='replace',
                timeout=12)
            self.assertEqual(result.returncode, 0,
                             f'Preview close subprocess failed:\n{result.stdout}\n{result.stderr}')
            self.assertIn('CLOSED_NORMALLY', result.stdout)


if __name__ == '__main__':
    unittest.main(verbosity=2)
