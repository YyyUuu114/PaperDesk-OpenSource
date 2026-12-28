"""Real Qt formula entry points, rendering and PDF transactions with fake OCR."""
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QAbstractButton, QPushButton

import app
import credential_store
import xiaomi_local
from recovery_ui import RecoveryController


QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)
ROI = (55, 48, 385, 155)
EQUATION = r'\frac{a+b}{\sqrt{c}}'
QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'formula_integration'


class FormulaIntegrationTests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        self.files = TemporaryDirectory(dir=QA, prefix='formula-integration-')
        self.addCleanup(self.files.cleanup)
        self.directory = Path(self.files.name)
        self.errors = []
        self.ocr_jobs = []
        self.source_count = 0
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        guard = self.enterContext(patch.object(credential_store, '_get_api',
                                              side_effect=AssertionError('Unexpected credential access')))
        self.addCleanup(guard.assert_not_called)
        self.enterContext(patch.object(app, 'get_session', side_effect=AssertionError('Unexpected real OCR')))
        self.enterContext(patch.object(xiaomi_local, 'get_session', side_effect=AssertionError('Unexpected real OCR')))
        self.window = self.new_window()

    def tearDown(self):
        self.close_window()
        self.assertFalse(self.errors, self.errors)

    def new_window(self):
        window = app.MainWindow()
        window.error = lambda error: self.errors.append(str(error))
        self.enterContext(patch.object(window, '_request_local_ocr_warmup'))
        self.enterContext(patch.object(window, '_launch_local_ocr', side_effect=self.launch_fake_ocr))
        window.resize(1440, 920)
        window.show()
        return window

    def close_window(self):
        window = self.window
        if window.formulas.dialog is not None:
            window.formulas.dialog.reject()
        if window._local_ocr_worker is not None:
            self.finish_fake_ocr(None)
        window.formulas.shutdown()
        window._local_ocr_used = False  # The fixture never started a model session.
        window._update_close_approved = True
        window.close()
        if window.engine.doc is not None:
            window.engine.doc.close()
            window.engine.doc = None
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def launch_fake_ocr(self, _recognize, done, *, progress=None):
        self.assertIsNone(self.window._local_ocr_worker)
        worker = SimpleNamespace(cancelled=False, error_text=None, result_value=None, done=done)
        self.window._local_ocr_worker = worker
        self.ocr_jobs.append(worker)

    def finish_fake_ocr(self, text):
        worker = self.window._local_ocr_worker
        self.window._local_ocr_worker = None
        worker.result_value = None if text is None else {'text': text}
        worker.done(worker)

    def wait_until(self, predicate, label):
        deadline = monotonic() + 12
        while not predicate() and monotonic() < deadline:
            QTest.qWait(10)
        if not predicate():
            dialog = self.window.formulas.dialog
            detail = dialog.status_label.text() if dialog is not None else self.window.status.text()
            self.fail(f'Timed out waiting for {label}: {detail}')

    def open_page(self, *, rotation=0, original_formula=False, obstacle=None, second_page=False):
        self.source_count += 1
        path = self.directory / f'original-{self.source_count}.pdf'
        with fitz.open() as document:
            page = document.new_page(width=520, height=420)
            if rotation:
                page.set_cropbox(fitz.Rect(20, 25, 490, 380))
            page.draw_rect(page.rect, color=None, fill=(0.95, 0.98, 1.0))
            page.insert_text((65, 220), 'Unaffected nearby text', fontsize=14)
            if original_formula:
                page.insert_text((90, 90), 'Original-formula', fontsize=14)
                page.draw_line((85, 105), (185, 105), width=1)
            if obstacle == 'text':
                page.insert_text((ROI[2] - 2, 113), 'Crosses the boundary', fontsize=14)
            elif obstacle == 'redaction':
                page.add_redact_annot(fitz.Rect(310, 250, 410, 275))
            elif obstacle == 'drawing':
                page.draw_line((ROI[0] - 20, 87), (ROI[2] + 20, 87), width=2)
            page.set_rotation(rotation)
            if second_page:
                document.new_page(width=520, height=420)
            document.save(path)
        self.open_file(path)
        return path

    def open_file(self, path):
        window = self.window
        renders = window.view.render_count
        window.open_file(str(path))
        self.wait_until(lambda: window.view.render_count > renders and not window.view.render_busy
                        and not window.view.page_transition_pending, 'page preview')

    def click_formula_tool(self, label):
        self.window.ribbon.setCurrentIndex(1)
        ribbon = self.window.ribbon.currentWidget()
        command = {'插入公式': 'insert_formula', '框选公式': 'edit_formula'}[label]
        control = ribbon.findChild(QAbstractButton, 'ribbon_' + command)
        self.assertIsNotNone(control, f'Missing formula ribbon command: {command}')
        ribbon.ensureWidgetVisible(control, 0, 0)
        QTest.mouseClick(control, Qt.MouseButton.LeftButton)

    def draw_formula_box(self, box, *, replace=False):
        self.click_formula_tool('框选公式' if replace else '插入公式')
        self.assertEqual(self.window.view.mode, 'formula_region' if replace else 'formula')
        page = self.window.engine.doc[0]
        view = self.window.view
        scene_rect = fitz.Rect(box) * page.rotation_matrix
        start = view.mapFromScene(QPointF(*scene_rect.tl))
        end = view.mapFromScene(QPointF(*scene_rect.br))
        self.assertTrue(view.viewport().rect().contains(start))
        self.assertTrue(view.viewport().rect().contains(end))
        QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(view.viewport(), end, 20)
        QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=end)
        return self.window.formulas.dialog

    def render_draft(self, dialog, size):
        self.assertIsNotNone(dialog)
        dialog.set_draft({'format': 'latex', 'text': EQUATION, 'size': size, 'color': '#000000'})
        dialog.request_preview()
        self.wait_until(dialog.commit_button.isEnabled, 'formula preview')
        return dialog._result

    def apply(self, dialog):
        self.assertTrue(dialog.commit_button.isEnabled())
        QTest.mouseClick(dialog.commit_button, Qt.MouseButton.LeftButton)

    def state(self):
        engine = self.window.engine
        return engine.doc.tobytes(no_new_id=True), engine.revision, engine.dirty, len(engine._undo), len(engine._redo)

    def pixels(self, clip=None):
        page = self.window.engine.doc[0]
        displayed_clip = fitz.Rect(clip) * page.rotation_matrix if clip is not None else None
        return page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=displayed_clip, alpha=False).samples

    def test_convert_live_selection_keeps_unsaved_draft_and_cursor(self):
        from PySide6.QtGui import QTextCursor
        source = self.open_page()
        source_bytes = source.read_bytes()
        h = self.window
        owned = h.engine.add_text(0, (60, 35, 420, 120), "Draft formula x+2 and tail", size=18)
        h.refresh(preserve_view=True)
        self.wait_until(lambda: not h.view.page_transition_pending and not h.view.render_busy, "ready")
        h.start_inline(h._owned_text_selection(owned))
        editor = h.view.inline_editor
        editor.setPlainText("Draft formula x+3 and tail")
        cursor = editor.textCursor()
        cursor.setPosition(14)
        cursor.setPosition(17, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        self.assertEqual(cursor.selectedText(), 'x+3')
        self.wait_until(h.view._inline.selection_toolbar.isVisible, "floating toolbar")
        toolbar = h.view._inline.selection_toolbar.widget()
        sigma = next(b for b in toolbar.findChildren(QAbstractButton) if b.property('selectionAction') == 'formula')
        before = self.pixels()
        revision = h.engine.revision
        undo_before = len(h.engine._undo)
        for accept in (False, True):
            QTest.mouseClick(sigma, Qt.MouseButton.LeftButton)
            dialog = h.formulas.dialog
            self.assertIsNotNone(dialog,h.status.text())
            if accept:
                self.wait_until(dialog.append_button.isEnabled, "editable equation preview")
                self.assertFalse(dialog.commit_button.isEnabled())
                QTest.mouseClick(dialog.append_button, Qt.MouseButton.LeftButton)
            else:
                dialog.reject()
            self.assertIsNone(h.formulas.dialog)
            self.assertIs(editor,h.view.inline_editor)
            self.assertEqual(editor.textCursor().selectedText(), "x+3")
            self.assertEqual(h.index,0)
            self.assertEqual(h.engine.page_count, 2 if accept else 1)
            self.assertEqual(h.pages.count(), h.engine.page_count)
            self.assertEqual(h.counter.text(),f"1 / {h.engine.page_count}")
            self.assertEqual(self.pixels(),before)
        self.assertGreater(h.engine.revision,revision)
        self.assertEqual(len(h.engine._undo), undo_before + 1)
        self.assertEqual(h.engine.owned_objects(1)[0]["kind"],"formula")
        self.assertTrue(h.commit_inline(), h.status.text())
        self.assertIn("x+3",h.engine.owned_objects(0)[0]["source"]["text"])
        self.assertEqual(source_bytes, source.read_bytes())

    def _inline_sigma(self, start, end):
        from PySide6.QtGui import QTextCursor
        view = self.window.view
        cursor = view.inline_editor.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        view.inline_editor.setTextCursor(cursor)
        self.wait_until(view._inline.selection_toolbar.isVisible, 'floating toolbar')
        toolbar = view._inline.selection_toolbar.widget()
        sigma = next(b for b in toolbar.findChildren(QAbstractButton) if b.property('selectionAction') == 'formula')
        QTest.mouseClick(sigma, Qt.MouseButton.LeftButton)
        return self.window.formulas.dialog

    def _replace_native_inline_word(self, revised):
        self.open_page()
        h = self.window
        h.pick((78, 215))
        item = h.view._original_selection
        item.set_selection(0, 10)
        editor = h._open_original_inline(h.selection, item.selection_payload())
        self.assertIsNotNone(editor, h.status.text())
        if revised:
            editor.textCursor().insertText('z')
        before = self.pixels()
        history = len(h.engine._undo)
        dialog = self._inline_sigma(0, 1 if revised else 10)
        self.assertEqual(h.formulas.target['operation'], 'replace', h.formulas.target['replace_reason'])
        self.wait_until(dialog.commit_button.isEnabled, 'inline replacement')
        self.apply(dialog)
        self.assertFalse(h.view.has_inline)
        self.assertEqual(h.engine.page_count, 1)
        self.assertEqual(len(h.engine._undo), history + 1)
        self.assertIn('nearby text', h.engine.doc[0].get_text())
        self.assertEqual(h.engine.owned_objects(0)[0]['source']['text'], 'z' if revised else 'Unaffected')
        self.assertTrue(h.engine.undo())
        self.assertEqual(before, self.pixels())

    def test_unchanged_native_inline_word(self):
        self._replace_native_inline_word(False)

    def test_modified_native_inline_word(self):
        self._replace_native_inline_word(True)

    def test_native_inline_rollback_keeps_draft_editable(self):
        from engine import FormulaSeparationError
        self.open_page()
        h = self.window
        h.pick((78, 215))
        item = h.view._original_selection
        item.set_selection(0, 10)
        editor = h._open_original_inline(h.selection, item.selection_payload())
        editor.textCursor().insertText('z')
        dialog = self._inline_sigma(0, 1)
        self.wait_until(dialog.commit_button.isEnabled, 'inline replacement')
        before = self.pixels()
        history = len(h.engine._undo)
        with patch.object(h.engine, '_place_vector', side_effect=FormulaSeparationError('无法分离字形。')):
            self.apply(dialog)
        self.assertIs(h.formulas.dialog, dialog)
        self.assertEqual(before, self.pixels())
        self.assertEqual(len(h.engine._undo), history)
        self.assertTrue(dialog.append_button.isEnabled())
        dialog.reject()
        self.assertEqual(editor.textCursor().selectedText(), 'z')
        self.assertEqual(h.inline_context['revision'], h.engine.revision)
        self.assertTrue(h.commit_inline(), h.status.text())
        self.assertIn('z nearby text', ' '.join(h.engine.doc[0].get_text().split()))
        self.assertEqual(len(h.engine._undo), history + 1)
        self.assertTrue(h.engine.undo())
        self.assertEqual(before, self.pixels())

    def test_outside_inline_edit_preserved_on_cancel(self):
        self.open_page()
        h = self.window
        h.pick((78, 215))
        item = h.view._original_selection
        item.set_selection(0, 10)
        editor = h._open_original_inline(h.selection, item.selection_payload())
        editor.textCursor().insertText('changed')
        before = self.state()
        dialog = self._inline_sigma(8, 14)
        self.wait_until(dialog.append_button.isEnabled, 'fallback ready')
        self.assertFalse(dialog.commit_button.isEnabled())
        dialog.reject()
        self.assertEqual(self.state(), before)
        self.assertEqual(editor.toPlainText(), 'changed nearby text')
        self.assertEqual(editor.textCursor().selectedText(), 'nearby')

    def test_new_inline_formula_uses_same_page(self):
        self.open_page()
        h = self.window
        h.start_inline(dict(kind='newtext', rect=[40, 38, 200, 96], text=''))
        h.view.inline_editor.insertPlainText('x+1')
        before = self.pixels()
        dialog = self._inline_sigma(0, 3)
        self.wait_until(dialog.commit_button.isEnabled, 'new inline formula')
        self.apply(dialog)
        self.assertFalse(h.view.has_inline)
        self.assertEqual(h.engine.page_count, 1)
        self.assertEqual(h.engine.owned_objects(0)[0]['source']['text'], 'x+1')
        self.assertTrue(h.engine.undo())
        self.assertEqual(before, self.pixels())

    def test_owned_inline_full_draft_replaces_as_one_edit(self):
        self.open_page()
        h = self.window
        owned = h.engine.add_text(0, (60, 35, 420, 120), 'old text', size=18)
        h.refresh(preserve_view=True)
        self.wait_until(lambda: not h.view.page_transition_pending and not h.view.render_busy, 'ready')
        before = self.pixels()
        history = len(h.engine._undo)
        h.start_inline(h._owned_text_selection(owned))
        h.view.inline_editor.setPlainText('x+1')
        dialog = self._inline_sigma(0, 3)
        self.wait_until(dialog.commit_button.isEnabled, 'owned inline formula')
        self.apply(dialog)
        self.assertFalse(h.view.has_inline)
        objects = h.engine.owned_objects(0)
        self.assertEqual([(o['kind'], o['source']['text']) for o in objects], [('formula', 'x+1')])
        self.assertEqual(len(h.engine._undo), history + 1)
        self.assertTrue(h.engine.undo())
        self.assertEqual(before, self.pixels())

    def test_native_word_conversion_preserves_adjacent_comma_and_undo(self):
        source = self.directory / 'punctuation.pdf'
        with fitz.open() as doc:
            doc.new_page().insert_text((52, 84), 'Left x+y, right.', fontsize=20)
            doc.save(source)
        original = source.read_bytes()
        self.open_file(source)
        h = self.window
        h.pick((102, 78))
        item = h.view._original_selection
        self.assertIsNotNone(item)
        item.set_selection(5, 8)
        payload = item.selection_payload()
        self.assertEqual(payload['text'], 'x+y')
        original_pixels = self.pixels()
        self.assertTrue(h.formulas.convert_text_selection(payload))
        dialog = h.formulas.dialog
        self.assertEqual(h.formulas.target['operation'], 'replace')
        self.wait_until(lambda: h._local_ocr_worker is not None, 'OCR request')
        self.finish_fake_ocr('z')
        self.wait_until(dialog.commit_button.isEnabled, 'vector preview')
        self.apply(dialog)
        self.assertIsNone(h.formulas.dialog)
        self.assertEqual(h.engine.page_count, 1)
        text = h.engine.doc[0].get_text()
        self.assertIn('Left', text)
        self.assertIn(', right.', text)
        self.assertNotIn('x+y', text)
        self.assertEqual(h.engine.owned_objects(0)[0]['source']['text'], 'z')
        self.assertTrue(h.engine.undo())
        self.assertEqual(self.pixels(), original_pixels)
        self.assertEqual(source.read_bytes(), original)

    def test_insert_natural_size_reopen_and_edit_size_with_one_undo_step(self):
        source = self.open_page()
        source_hash = sha256(source.read_bytes()).digest()
        neighbor = self.pixels((55, 200, 330, 242))
        dialog = self.draw_formula_box((45, 42, 340, 155))
        before = self.state()
        result = self.render_draft(dialog, size=20)
        self.assertEqual(self.state(), before)
        self.apply(dialog)
        self.assertIsNone(self.window.formulas.dialog, dialog.status_label.text())
        first = self.window.engine.owned_objects(0)[0]
        first_rect = fitz.Rect(first['rect'])
        self.assertAlmostEqual(first_rect.width, result.width, delta=0.05)
        self.assertAlmostEqual(first_rect.height, result.height, delta=0.05)
        self.assertEqual(self.pixels((55, 200, 330, 242)), neighbor)
        inserted_pixels = self.pixels()

        saved = self.directory / 'formula-roundtrip.pdf'
        self.assertTrue(self.window._save_document(str(saved)))
        self.close_window()
        self.window = self.new_window()
        self.open_file(saved)
        reopened = self.window.engine.owned_objects(0)[0]
        self.assertEqual(reopened['id'], first['id'])
        self.assertEqual(reopened['source']['text'], EQUATION)
        self.assertEqual(self.pixels(), inserted_pixels)
        formula_box = fitz.Rect(reopened['rect']) + (2, 2, -2, -2)
        before_edit = self.state()
        dialog = self.draw_formula_box(formula_box, replace=True)
        self.assertIsNotNone(dialog)
        self.assertEqual(self.window.formulas.target['operation'], 'edit')
        self.assertEqual(self.window.formulas.target['handle']['id'], reopened['id'])
        self.assertFalse(self.ocr_jobs)
        self.assertEqual(dialog.draft()['text'], EQUATION)
        self.render_draft(dialog, size=40)
        self.assertEqual(self.state(), before_edit)
        self.apply(dialog)
        self.assertIsNone(self.window.formulas.dialog, dialog.status_label.text())
        engine = self.window.engine
        updated = engine.owned_objects(0)[0]
        larger = fitz.Rect(updated['rect'])
        self.assertEqual(updated['id'], first['id'])
        self.assertEqual(updated['source']['size'], 40)
        self.assertGreater(larger.width, first_rect.width * 1.5)
        self.assertGreater(larger.height, first_rect.height * 1.5)
        updated_pixels = self.pixels()
        self.assertNotEqual(updated_pixels, inserted_pixels)
        self.assertTrue(engine.undo())
        self.assertEqual(self.pixels(), inserted_pixels)
        self.assertFalse(engine.can_undo)
        self.assertTrue(engine.redo())
        self.assertEqual(self.pixels(), updated_pixels)
        self.assertEqual(self.pixels((55, 200, 330, 242)), neighbor)
        self.assertEqual(sha256(source.read_bytes()).digest(), source_hash)

    def test_rotated_crop_replaces_mismatched_aspect_roi_only_after_apply(self):
        self.open_page(rotation=90, original_formula=True)
        before = self.state()
        neighbor = self.pixels((55, 200, 330, 242))
        dialog = self.draw_formula_box(ROI, replace=True)
        self.assertIsNotNone(dialog, self.window.status.text())
        self.wait_until(lambda: self.window._local_ocr_worker is not None, 'formula OCR draft')
        self.finish_fake_ocr(EQUATION)
        self.wait_until(dialog.commit_button.isEnabled, 'OCR draft preview')
        self.assertEqual(self.state(), before)
        region = fitz.Rect(self.window.formulas.target['rect'])
        result = dialog._result
        self.assertGreater(abs(region.width / region.height - result.width / result.height), 0.5)
        self.apply(dialog)
        self.assertIsNone(self.window.formulas.dialog, dialog.status_label.text())
        engine = self.window.engine
        replacement = engine.owned_objects(0)[0]
        rect = fitz.Rect(replacement['rect'])
        self.assertTrue(region.contains(rect))
        self.assertAlmostEqual(rect.width / rect.height, result.width / result.height, delta=0.002)
        self.assertEqual(engine.doc[0].rotation, 90)
        self.assertFalse(engine.doc[0].search_for('Original-formula'))
        self.assertEqual(self.pixels((55, 200, 330, 242)), neighbor)

    def test_unsafe_rois_allow_only_explicit_append(self):
        for obstacle in ('text', 'redaction', 'drawing'):
            with self.subTest(obstacle=obstacle):
                self.open_page(original_formula=True, obstacle=obstacle)
                before = self.state()
                dialog = self.draw_formula_box(ROI, replace=True)
                self.assertIsNotNone(dialog)
                self.assertEqual(self.window.formulas.target['operation'], 'append')
                self.wait_until(lambda: self.window._local_ocr_worker is not None, 'formula OCR')
                self.finish_fake_ocr(EQUATION)
                self.wait_until(dialog.append_button.isEnabled, 'append preview')
                self.assertFalse(dialog.commit_button.isEnabled())
                dialog.commitRequested.emit(dialog._result)
                self.assertEqual(self.state(), before)
                pixels = self.pixels()
                QTest.mouseClick(dialog.append_button, Qt.MouseButton.LeftButton)
                self.assertIsNone(self.window.formulas.dialog)
                self.assertEqual(self.window.engine.page_count, 2)
                self.assertEqual(self.pixels(), pixels)
                self.assertTrue(self.window.engine.undo())
                self.assertEqual(self.window.engine.page_count, 1)
                self.window.engine.save(self.directory / f'undone-{obstacle}.pdf')

    def test_safe_replace_dialog_can_append_once_without_touching_source(self):
        self.open_page(original_formula=True)
        h = self.window
        original = self.pixels()
        dialog = self.draw_formula_box(ROI, replace=True)
        self.wait_until(lambda: h._local_ocr_worker is not None, 'OCR request')
        self.finish_fake_ocr(EQUATION)
        self.wait_until(dialog.commit_button.isEnabled, 'replace preview')
        self.assertTrue(dialog.append_button.isEnabled())
        result = dialog._result
        history = len(h.engine._undo)
        original_append = h.engine.append_formula_page

        def reentrant_append(*args):
            dialog.appendRequested.emit(result)
            dialog.commitRequested.emit(result)
            return original_append(*args)

        with patch.object(h.engine, 'append_formula_page', side_effect=reentrant_append) as append:
            QTest.mouseClick(dialog.append_button, Qt.MouseButton.LeftButton)
            append.assert_called_once()
        self.assertIsNone(h.formulas.dialog)
        self.assertEqual(h.engine.page_count, 2)
        self.assertEqual(self.pixels(), original)
        self.assertEqual(h.engine.owned_objects(1)[0]['source']['text'], EQUATION)
        self.assertEqual(len(h.engine._undo), history + 1)
        self.assertTrue(h.engine.undo())
        self.assertEqual(h.engine.page_count, 1)

    def test_separation_rollback_keeps_white_action_through_new_preview(self):
        self.open_page(original_formula=True)
        h = self.window
        original = self.pixels()
        dialog = self.draw_formula_box(ROI, replace=True)
        self.wait_until(lambda: h._local_ocr_worker is not None, 'OCR request')
        self.finish_fake_ocr(EQUATION)
        self.wait_until(dialog.commit_button.isEnabled, 'replace preview')
        history = len(h.engine._undo)
        # Force the final raster verification to reject the real tentative edit.
        with patch('pdf_objects.outside_equal', return_value=False):
            self.apply(dialog)
        self.assertEqual(self.pixels(), original)
        self.assertEqual(len(h.engine._undo), history)
        self.assertIs(h.formulas.dialog, dialog)
        self.assertFalse(dialog.commit_button.isEnabled())
        self.assertTrue(dialog.append_button.isEnabled())
        dialog.set_draft({'format':'latex', 'text':'z', 'size':20, 'color':'#000000'})
        dialog.request_preview()
        self.wait_until(dialog.append_button.isEnabled, 'updated append preview')
        self.assertFalse(dialog.commit_button.isEnabled())
        QTest.mouseClick(dialog.append_button, Qt.MouseButton.LeftButton)
        self.assertEqual(h.engine.owned_objects(1)[0]['source']['text'], 'z')
        self.assertEqual(self.pixels(), original)
        self.assertTrue(h.engine.undo())
        self.assertEqual(h.engine.page_count, 1)

    def test_failed_vector_placement_rolls_back_formula_and_keeps_draft(self):
        self.open_page(original_formula=True)
        engine = self.window.engine
        before = self.pixels()
        history = (len(engine._undo), len(engine._redo), engine.dirty)
        dialog = self.draw_formula_box(ROI, replace=True)
        self.assertIsNotNone(dialog, self.window.status.text())
        self.wait_until(lambda: self.window._local_ocr_worker is not None, 'formula OCR draft')
        self.finish_fake_ocr(EQUATION)
        self.wait_until(dialog.commit_button.isEnabled, 'formula preview')

        def fail_after_redaction(page, _rect, _vector):
            self.assertFalse(page.search_for('Original-formula'))
            raise ValueError('Fixture insertion failure')

        with patch.object(engine, '_place_vector', side_effect=fail_after_redaction) as place:
            self.apply(dialog)
        place.assert_called_once()
        self.assertIs(self.window.formulas.dialog, dialog)
        self.assertIn('Fixture insertion failure', dialog.status_label.text())
        self.assertEqual(dialog.draft()['text'], EQUATION)
        self.assertEqual(self.pixels(), before)
        self.assertTrue(engine.doc[0].search_for('Original-formula'))
        self.assertFalse(engine.owned_objects(0))
        self.assertEqual((len(engine._undo), len(engine._redo), engine.dirty), history)

    def test_stale_document_revision_and_cancel_leave_formula_uncommitted(self):
        self.open_page()
        dialog = self.draw_formula_box((50, 45, 340, 160))
        self.render_draft(dialog, size=20)
        self.window.engine.add_note(0, (350, 250), 'Newer external edit')
        edited = self.state()
        self.apply(dialog)
        self.assertIs(self.window.formulas.dialog, dialog)
        self.assertIn('文档已变化', dialog.status_label.text())
        self.assertEqual(self.state(), edited)
        self.assertFalse(self.window.engine.owned_objects(0))
        QTest.mouseClick(dialog.cancel_button, Qt.MouseButton.LeftButton)
        self.assertIsNone(self.window.formulas.dialog)
        dialog = self.draw_formula_box((50, 45, 340, 160))
        self.render_draft(dialog, size=20)
        QTest.mouseClick(dialog.cancel_button, Qt.MouseButton.LeftButton)
        self.assertIsNone(self.window.formulas.dialog)
        self.assertEqual(self.state(), edited)

    def test_cancelled_ocr_and_deferred_retry_cannot_populate_the_next_dialog(self):
        self.open_page(original_formula=True)
        before = self.state()
        old = self.draw_formula_box(ROI, replace=True)
        self.wait_until(lambda: len(self.ocr_jobs) == 1, 'first OCR request')
        old_target = self.window.formulas.target
        QTest.mouseClick(old.cancel_button, Qt.MouseButton.LeftButton)
        self.assertTrue(self.ocr_jobs[0].cancelled)
        current = self.draw_formula_box(ROI, replace=True)
        self.assertIsNot(current, old)
        self.assertEqual(current.draft()['text'], '')
        self.finish_fake_ocr(r'\frac{stale}{result}')
        self.assertEqual(current.draft()['text'], '')

        # Simulate an already queued retry callback from the closed editor.
        self.window.formulas._recognize_original(old, old_target)
        self.assertEqual(len(self.ocr_jobs), 1)
        self.wait_until(lambda: len(self.ocr_jobs) == 2, 'current OCR request')
        self.finish_fake_ocr(EQUATION)
        self.wait_until(current.commit_button.isEnabled, 'current formula preview')
        self.assertEqual(current.draft()['text'], EQUATION)
        self.assertEqual(self.state(), before)

    def test_failed_first_frame_blocks_formula_and_preserves_recovered_draft(self):
        self.open_page(second_page=True)
        w, view = self.window, self.window.view
        rc = w.recovery = RecoveryController(w, self.directory / 'recovery')
        rc.timer.stop()
        w.mode('text')
        w.draw_region(ROI)
        self.assertTrue(view.has_inline)
        view.inline_editor.setPlainText('Recover me after the first frame')
        draft = rc.active_draft()
        w.cancel_inline()
        self.assertFalse(view.has_inline)
        old_render = view.render_count
        w.pages.setCurrentRow(1)
        self.wait_until(lambda: view.render_count > old_render and not view.page_transition_pending,
                        'second page first frame')
        before = self.state()
        rc.keep_drafts(draft)
        rc.show_draft()
        draft_dialog = rc.draft_dialog
        resume = next(button for button in draft_dialog.findChildren(QPushButton)
                      if button.text() == '继续编辑')
        original = w.renderer.request_render
        held = []

        def wait_for_first_frame(page, scale, clip, done, priority='page', **kwargs):
            if page == 0 and priority == 'page':
                held.append(done)
                return None
            return original(page, scale, clip, done, priority=priority, **kwargs)

        with patch.object(w.renderer, 'request_render', side_effect=wait_for_first_frame):
            QTest.mouseClick(resume, Qt.MouseButton.LeftButton)
            self.assertEqual(w.index, 0)
            self.assertTrue(view.page_transition_pending)
            self.assertIsNone(w.selection)
            self.assertFalse(view.has_inline)
            self.assertEqual(rc.recovered_draft, draft)
            self.assertTrue(held)
            held[-1]({'error': 'Fixture first-frame failure'})
            self.assertTrue(view.page_transition_pending)
            w.formulas.activate(region=True)
            self.assertFalse(w.formulas.drawn(ROI))
            self.assertIsNone(w.formulas.dialog)
            self.assertEqual(self.ocr_jobs, [])
            self.assertIs(rc.draft_dialog, draft_dialog)
            self.assertEqual(rc.recovered_draft, draft)
            self.assertEqual(self.state(), before)

        old_render = view.render_count
        view.flush_render()
        self.wait_until(lambda: view.render_count > old_render and not view.page_transition_pending,
                        'successful first frame after failure')
        QTest.mouseClick(resume, Qt.MouseButton.LeftButton)
        self.assertTrue(view.has_inline)
        self.assertEqual(view.inline_editor.toPlainText(), draft['text'])
        self.assertIsNone(rc.recovered_draft)
        self.assertEqual(self.state(), before)
        w.cancel_inline()
