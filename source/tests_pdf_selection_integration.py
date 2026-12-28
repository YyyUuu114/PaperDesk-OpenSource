"""Original-PDF glyph selection must preserve layout until actual text input."""
from __future__ import annotations

import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QContextMenuEvent, QFontDatabase, QKeyEvent, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

import app


APPLICATION = QApplication.instance() or QApplication([])
QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'pdf_selection_integration'
APPLICATION.setQuitOnLastWindowClosed(False)
APPLICATION.setStyle('Fusion')
APPLICATION.setStyleSheet(app.STYLE)
for font in ('arial.ttf', 'msyh.ttc'):
    font_path = Path('C:/Windows/Fonts') / font
    if font_path.exists():
        QFontDatabase.addApplicationFont(str(font_path))


def add_mixed_paragraph(page):
    x = 50.
    for text, font in [('Voltage ', 'helv'), ('voltage', 'hebo'), (' and ', 'helv'),
                       ('current', 'heit'), (' remain stable.', 'helv')]:
        page.insert_text((x, 90), text, fontname=font, fontsize=20)
        x += fitz.get_text_length(text, fontname=font, fontsize=20)
    page.insert_text((50, 119), 'Voltage voltage repeats on a second line.',
                     fontname='helv', fontsize=20)
    page.insert_text((60, 185), 'First line in a synthetic PDF.\nSecond row for selection.\nThird line for checking.',
                     fontname='helv', fontsize=20)
    page.insert_text((105, 405), 'Native bold stays bold.', fontname='hebo', fontsize=20)


class PDFSelectionIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        QA.mkdir(parents=True, exist_ok=True)
        self.files = tempfile.TemporaryDirectory(prefix='paperdesk-glyph-test-', dir=QA)
        self.path = Path(self.files.name) / 'mixed-fonts.pdf'
        with fitz.open() as document:
            for rotation in (0, 90):
                page = document.new_page(width=640, height=440)
                add_mixed_paragraph(page)
                page.set_rotation(rotation)
            document.save(self.path)
        self.w = app.MainWindow()
        self.errors = []
        self.w.error = lambda error: self.errors.append(str(error))
        self.w.view.renderFailed.connect(self.errors.append)
        self.w.show()
        self.w.open_file(str(self.path))
        self.wait_until(lambda: self.w.view.render_count > 0 and not self.w.view.render_busy)
        self.w.thumb_timer.stop()
        self.w.renderer.cancel_pending(priority='thumbnail')

    def tearDown(self):
        if self.w.view.has_inline:
            self.w.cancel_inline()
        self.w.engine.dirty = False
        self.w.close()
        if self.w.engine.doc is not None:
            self.w.engine.doc.close()
            self.w.engine.doc = None
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        APPLICATION.processEvents()
        self.files.cleanup()

    def wait_until(self, predicate, timeout=8):
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            self.assertFalse(self.errors, self.errors)
            QTest.qWait(5)
        self.assertTrue(predicate(), 'Timed out waiting for the selection preview')
        self.assertFalse(self.errors, self.errors)

    def page(self):
        return self.w.engine.doc[self.w.index]

    def style_signature(self):
        return [(span['text'], span['font'], span['flags'], span['size'], span['bbox'])
                for block in self.page().get_text('dict')['blocks'] if block['type'] == 0
                for line in block['lines'] for span in line['spans']]

    def bold_span(self):
        return next(span for block in self.page().get_text('rawdict')['blocks'] if block['type'] == 0
                    for line in block['lines'] for span in line['spans']
                    if span['font'] == 'Helvetica-Bold')

    def viewport_point(self, point):
        display = fitz.Point(*point) * self.page().rotation_matrix
        return self.w.view.mapFromScene(QPointF(display.x, display.y))

    def bold_endpoints(self):
        chars = self.bold_span()['chars']
        first, last = fitz.Rect(chars[0]['bbox']), fitz.Rect(chars[-1]['bbox'])
        return ((first.x0 + first.width * .2, (first.y0 + first.y1) / 2),
                (last.x0 + last.width * .8, (last.y0 + last.y1) / 2))

    def drag(self, start, end):
        self.drag_viewport(self.viewport_point(start), self.viewport_point(end))

    def drag_viewport(self, start, end):
        viewport = self.w.view.viewport()
        self.assertTrue(viewport.rect().contains(start))
        self.assertTrue(viewport.rect().contains(end))
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         start)
        QTest.mouseMove(viewport, end, 15)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                           end)
        APPLICATION.processEvents()

    def set_zoom(self, factor, center):
        view = self.w.view
        view.zoom(factor / view.transform().m11())
        view.centerOn(*center)

    @staticmethod
    def glyph_point(char, fraction):
        bounds = fitz.Rect(char['bbox'])
        return (bounds.x0 + fraction * bounds.width, (bounds.y0 + bounds.y1) / 2)

    def test_pdf_line_start_click_and_drag_keep_first_glyph_at_multiple_zooms(self):
        view = self.w.view
        revision = self.w.engine.revision
        paragraph = next(block for block in self.page().get_text('rawdict')['blocks'] if block['type'] == 0
                         and block['lines'][0]['spans'][0]['chars'][0]['c'] == 'F')
        lines = [line['spans'][0]['chars'] for line in paragraph['lines']]
        for zoom in (.65, 1., 1.5, 2.):
            self.set_zoom(zoom, (220, 200))
            for chars, word in zip(lines, ('First', 'Second', 'Third')):
                with self.subTest(zoom=zoom, word=word):
                    left_half = self.glyph_point(chars[0], .2)
                    gutter = (chars[0]['bbox'][0] - 4, left_half[1])
                    end = self.glyph_point(chars[len(word) - 1], .8)
                    view.finish_original_selection()
                    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=self.viewport_point(gutter))
                    payload = view.original_selection_payload()
                    self.assertIsNotNone(payload)
                    self.assertEqual(payload['text'], '')
                    self.assertEqual(payload['anchor'], payload['position'])
                    for start, stop, reverse in ((gutter, end, False), (left_half, end, False), (end, gutter, True)):
                        view.finish_original_selection()
                        self.drag(start, stop)
                        payload = view.original_selection_payload()
                        self.assertEqual(payload['text'], word)
                        self.assertEqual(payload['anchor'] > payload['position'], reverse)
            view.finish_original_selection()
            first = self.glyph_point(lines[0][0], .2)
            self.drag((first[0] - 5, first[1]), self.glyph_point(lines[1][5], .8))
            self.assertEqual(view.original_selection_payload()['text'], 'First line in a synthetic PDF.\nSecond')
            self.assertFalse(view.has_inline)
            # Reverse selection put the floating bar directly on the next
            # row's first letter when the bar always followed the endpoint.
            self.drag(self.glyph_point(lines[1][5], .8), self.glyph_point(lines[1][0], .2))
            self.assertEqual(view.original_selection_payload()['text'], 'Second')
            self.drag(self.glyph_point(lines[2][0], .2), self.glyph_point(lines[2][4], .8))
            self.assertEqual(view.original_selection_payload()['text'], 'Third')
        self.assertEqual(self.w.engine.revision, revision)
        self.assertFalse(self.w.engine.dirty)

    def test_inline_line_start_margin_keeps_draft_and_native_selection(self):
        view = self.w.view
        self.w.mode('text')
        self.drag((60, 260), (365, 375))
        frame = view._inline
        editor = view.inline_editor
        draft = 'First line in a draft.\nSecond row for selection.'
        editor.setPlainText(draft)
        revision = self.w.engine.revision
        line_start = draft.index('\n') + 1

        def point(position):
            cursor = QTextCursor(editor.document())
            cursor.setPosition(position)
            local = editor.viewport().mapTo(editor, editor.cursorRect(cursor).center())
            return view.mapFromScene(frame.proxy.mapToScene(QPointF(local)))

        for zoom in (1., 1.5, 2.):
            self.set_zoom(zoom, (205, 310))
            for start, end, expected in ((line_start, line_start + 6, 'Second'),
                                         (0, line_start + 6, 'First line in a draft.\u2029Second')):
                with self.subTest(zoom=zoom, start=start):
                    leading = point(start) - QPoint(4, 0)
                    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=leading)
                    self.assertIs(view.inline_editor, editor)
                    self.assertEqual(editor.textCursor().position(), start)
                    self.assertFalse(editor.textCursor().hasSelection())
                    self.drag_viewport(leading, point(end))
                    self.assertEqual(editor.textCursor().selectedText(), expected)
                    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=leading)
                    self.drag_viewport(point(end), leading)
                    self.assertEqual(editor.textCursor().selectedText(), expected)
                    self.assertEqual(editor.textCursor().position(), start)
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point(0))
        self.drag_viewport(point(5), point(0))
        self.assertEqual(editor.textCursor().selectedText(), 'First')
        self.drag_viewport(point(line_start) + QPoint(5, 0), point(line_start + 6))
        self.assertEqual(editor.textCursor().selectedText(), 'Second')
        self.assertIs(view.inline_editor, editor)
        self.assertEqual(view.inline_text(), draft)
        self.assertEqual(self.w.engine.revision, revision)
        self.assertFalse(self.w.engine.dirty)

    def test_inline_border_move_and_eight_handles_keep_the_same_draft(self):
        view = self.w.view
        self.w.mode('text')
        self.drag((100, 240), (400, 345))
        editor = view.inline_editor
        editor.setPlainText('Text stays editable after resizing.')
        font = editor.font()
        revision = self.w.engine.revision
        self.set_zoom(1.5, (260, 300))
        controls = view._text_box_controls
        border = controls._outline()
        before = fitz.Rect(view.inline_rect())
        start = (border.left() + border.width() * .25, border.top())
        self.drag(start, (start[0] + 14, start[1] + 12))
        moved = fitz.Rect(view.inline_rect())
        self.assertAlmostEqual(moved.x0 - before.x0, 14, delta=1)
        self.assertAlmostEqual(moved.y0 - before.y0, 12, delta=1)
        self.assertAlmostEqual(moved.width, before.width, delta=.01)
        self.assertAlmostEqual(moved.height, before.height, delta=.01)

        for horizontal, vertical in controls.HANDLES:
            with self.subTest(handle=(horizontal, vertical)):
                before = fitz.Rect(view.inline_rect())
                point = controls.handle_centers()[(horizontal, vertical)]
                self.drag((point.x(), point.y()), (point.x() + 10 * horizontal, point.y() + 8 * vertical))
                after = fitz.Rect(view.inline_rect())
                expected = (before.x0 - 10 * (horizontal < 0), before.y0 - 8 * (vertical < 0),
                            before.x1 + 10 * (horizontal > 0), before.y1 + 8 * (vertical > 0))
                for actual, target in zip(after, expected):
                    self.assertAlmostEqual(actual, target, delta=1)
        self.assertIs(view.inline_editor, editor)
        self.assertEqual(view.inline_text(), 'Text stays editable after resizing.')
        self.assertEqual(editor.font(), font)
        self.assertEqual(self.w.engine.revision, revision)
        self.assertFalse(self.w.engine.dirty)

    def test_persisted_text_box_preview_reports_one_proportional_transform_on_release(self):
        view = self.w.view
        before = (80, 250, 260, 310)
        revision = self.w.engine.revision
        requested = []
        view.originalTextBoxTransformed.connect(requested.append)
        self.assertTrue(view.show_original_text_box(before))
        controls = view._text_box_controls
        handle = controls.handle_centers()[(1, 0)]
        start = self.viewport_point((handle.x(), handle.y()))
        end = self.viewport_point((handle.x() + 24, handle.y()))
        QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(view.viewport(), end, 20)
        self.assertGreater(controls.rect.width(), before[2] - before[0])
        self.assertEqual(requested, [])
        QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=end)
        self.assertEqual(len(requested), 1)
        target = fitz.Rect(requested[0])
        self.assertAlmostEqual(target.x0, before[0], places=3)
        self.assertAlmostEqual((target.y0 + target.y1) / 2, 280, places=3)
        self.assertAlmostEqual(target.width / target.height, 3, places=3)
        self.assertEqual(self.w.engine.revision, revision)
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=self.viewport_point((100, 280)))
        self.assertIsNone(view._text_box_controls)

    def first_word_in_span(self, word):
        for block in self.page().get_text('rawdict')['blocks']:
            for line in block.get('lines', []):
                chars = [char for span in line['spans'] for char in span['chars']]
                text = ''.join(char['c'] for char in chars)
                if text.split(maxsplit=1)[:1] == [word]:
                    return self.glyph_point(chars[0], .2), self.glyph_point(chars[len(word) - 1], .8)
        self.fail(f'No line starts with {word!r}')

    def test_native_text_box_border_moves_original_font_in_one_transaction(self):
        view = self.w.view
        QTest.mouseClick(self.w.mode_buttons['text'], Qt.MouseButton.LeftButton)
        pos = self.viewport_point(self.first_word_in_span('Native')[0])
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pos)
        self.assertTrue(self.w.mode_buttons['text'].isChecked())
        self.assertIsNotNone(view._text_box_controls, self.w.status.text())
        self.assertFalse(view.has_inline)
        border = view._text_box_controls._outline()
        start = (border.left() + border.width() * .25, border.top())
        before = next(s for s in self.style_signature() if s[0] == 'Native bold stays bold.')
        revision = self.w.engine.revision
        self.drag(start, (start[0] + 30, start[1] - 14))
        self.assertEqual(self.w.engine.revision, revision + 1)
        self.assertIsNone(view._text_box_controls)
        after = next(s for s in self.style_signature() if s[0] == before[0])
        self.assertEqual(after[:4], before[:4])
        self.assertAlmostEqual(after[4][0] - before[4][0], 30, delta=1)
        self.assertAlmostEqual(after[4][1] - before[4][1], -14, delta=1)
        path = Path(self.files.name) / 'native-moved.pdf'
        self.assertTrue(self.w._save_document(str(path)))
        self.w.open_file(str(path))
        self.wait_until(lambda: view.render_scale > 0 and not view.render_busy)
        self.drag(*self.first_word_in_span('Native'))
        self.click_selection_action('text_box')
        controls = view._text_box_controls
        self.assertIsNotNone(controls, self.w.status.text())
        handle = controls.handle_centers()[(1, 0)]
        revision = self.w.engine.revision
        self.drag((handle.x(), handle.y()), (handle.x() + 24, handle.y()))
        self.assertEqual(self.w.engine.revision, revision + 1)
        scaled = next(s for s in self.style_signature() if s[0] == before[0])
        # A pure move above keeps the original PDF face. Resizing now creates
        # an editable object at a fixed point size, using its embeddable face.
        self.assertEqual((scaled[0], scaled[2]), (before[0], before[2]))
        self.assertAlmostEqual(scaled[3], before[3], delta=.01)
        owned, = self.w.engine.owned_objects(0)
        self.assertEqual(owned['kind'], 'text')
        self.assertTrue(owned['source']['style']['bold'])
        self.assertAlmostEqual(owned['source']['style']['size'], before[3], delta=.01)
        self.assertTrue(self.w._save_document(str(path)))
        self.w.open_file(str(path))
        self.wait_until(lambda: view.render_scale > 0 and not view.render_busy)
        reopened = next(s for s in self.style_signature() if s[0] == before[0])
        self.assertEqual(reopened[:4], scaled[:4])
        self.assertFalse(self.errors)

    def test_text_box_tool_protects_formula_and_sidebar_draft(self):
        from formula_render import render_formula
        w = self.w
        result = render_formula({'format': 'latex', 'text': 'x+1', 'size': 18})
        rect = (80, 250, 80 + result.width, 250 + result.height)
        w.engine.insert_formula(0, rect, result.pdf_bytes, result.source, w.engine.revision)
        w.refresh(preserve_view=True)
        self.wait_until(lambda: not w.view.render_busy and not w.view.page_transition_pending)
        revision = w.engine.revision
        QTest.mouseClick(w.mode_buttons['text'], Qt.MouseButton.LeftButton)
        QTest.mouseClick(w.view.viewport(), Qt.MouseButton.LeftButton,
                         pos=self.viewport_point((82, 252)))
        self.assertFalse(w.view.has_inline)
        self.assertIsNone(w._text_box_target)
        self.assertIsNone(w.formulas.dialog)
        self.assertEqual(w.engine.revision, revision)
        QTest.keyClick(w.view, Qt.Key.Key_Escape)
        self.drag(*self.first_word_in_span('Native'))
        w.text_edit.insertPlainText('draft')
        draft = w.text_edit.toPlainText()
        QTest.mouseClick(w.mode_buttons['text'], Qt.MouseButton.LeftButton)
        self.assertEqual(w.view.mode, 'select')
        self.assertEqual(w.text_edit.toPlainText(), draft)
        self.assertEqual(w.engine.revision, revision)

    def test_delete_canvas_images_refreshes_thumbnails_and_undo(self):
        w, view = self.w, self.w.view
        raster = fitz.Pixmap(fitz.csRGB, (0, 0, 20, 20), False)
        raster.clear_with(160)
        native = (380, 185, 470, 275)
        added = (495, 185, 585, 275)
        w.engine.mutate(lambda: self.page().insert_image(native, pixmap=raster))
        w.engine.insert_image(0, added, image_bytes=raster.tobytes('png'))
        w.refresh(preserve_view=True)
        self.wait_until(lambda: not view.render_busy and not view.page_transition_pending)
        original = self.page().get_pixmap().samples
        history = len(w.engine._undo)
        for rect, kind in ((native, 'native-image'), (added, 'image')):
            box = fitz.Rect(rect)
            center = tuple((box.tl + box.br) / 2)
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=self.viewport_point(center))
            self.assertEqual(w._image_object_target['kind'], kind)
            self.assertTrue(view.hasFocus())
            modifier = Qt.KeyboardModifier.KeypadModifier if kind == 'image' else Qt.KeyboardModifier.NoModifier
            QTest.keyClick(view, Qt.Key.Key_Delete, modifier)
            self.assertIsNone(w._image_object_target)
            self.assertIsNone(view._image_controls)
            self.assertEqual(w.engine.page_count, 2)
            self.assertEqual(len(w.engine._undo), history + 1)
            self.assertNotEqual(self.page().get_pixmap().samples, original)
            self.assertFalse(w.engine.images_at(0, center))
            self.wait_until(lambda: not view.render_busy and not view.page_transition_pending
                            and w._thumb_versions.get(0, (None,))[0] == w.engine.revision)
            undo = w.ribbon.widget(0).findChild(app.RibbonButton, 'ribbon_undo')
            QTest.mouseClick(undo, Qt.MouseButton.LeftButton)
            self.wait_until(lambda: not view.render_busy and not view.page_transition_pending)
            self.assertEqual(self.page().get_pixmap().samples, original)
            self.assertEqual(len(w.engine._undo), history)

    def test_delete_canvas_text_boxes_respects_focus_draft_and_auto_repeat(self):
        w, view = self.w, self.w.view
        owned = w.engine.add_text(0, (100, 245, 320, 305), 'Authored box', size=18)
        w.refresh(preserve_view=True)
        self.wait_until(lambda: not view.render_busy and not view.page_transition_pending)
        original = self.page().get_pixmap().samples
        for word, kind in (('Native', 'native'), ('Authored', 'owned')):
            point = self.viewport_point(self.first_word_in_span(word)[0])
            QTest.mouseClick(w.mode_buttons['text'], Qt.MouseButton.LeftButton)
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
            self.assertIsNotNone(view._text_box_controls, w.status.text())
            self.assertTrue(view.hasFocus())
            revision = w.engine.revision
            repeat = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier, '', True)
            QApplication.sendEvent(view, repeat)
            for modifier in (Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.AltModifier,
                             Qt.KeyboardModifier.ShiftModifier):
                QTest.keyClick(view, Qt.Key.Key_Delete, modifier)
            self.assertEqual(w.engine.revision, revision)
            w.pages.setFocus()
            QTest.keyClick(w.pages, Qt.Key.Key_Delete)
            self.assertEqual(w.engine.revision, revision)
            w.text_edit.setFocus()
            cursor = w.text_edit.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            w.text_edit.setTextCursor(cursor)
            QTest.keyClick(w.text_edit, Qt.Key.Key_Delete)
            draft = w.text_edit.toPlainText()
            self.assertFalse(draft.startswith(word), draft)
            view.setFocus()
            QTest.keyClick(view, Qt.Key.Key_Delete)
            self.assertEqual(w.engine.revision, revision)
            self.assertEqual(w.text_edit.toPlainText(), draft)
            self.assertIsNotNone(view._text_box_controls)
            QTest.keyClick(view, Qt.Key.Key_Escape)
            QTest.mouseClick(w.mode_buttons['text'], Qt.MouseButton.LeftButton)
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
            QTest.keyClick(view, Qt.Key.Key_Delete)
            self.assertEqual(w.engine.revision, revision + 1)
            self.assertIsNone(w._text_box_target)
            self.assertIsNone(view._text_box_controls)
            self.assertNotIn(word, self.page().get_text())
            if kind == 'native':
                self.assertEqual(w.engine.owned_objects(0)[0]['id'], owned['id'])
            else:
                self.assertIn('Native bold', self.page().get_text())
            undo = w.ribbon.widget(0).findChild(app.RibbonButton, 'ribbon_undo')
            QTest.mouseClick(undo, Qt.MouseButton.LeftButton)
            self.wait_until(lambda: not view.render_busy and not view.page_transition_pending)
            self.assertEqual(self.page().get_pixmap().samples, original)

    def test_delete_on_glyph_selection_and_inline_stays_text_editing(self):
        view = self.w.view
        revision = self.w.engine.revision
        self.drag(*self.first_word_in_span('Native'))
        self.assertEqual(view.original_selection_payload()['text'], 'Native')
        QTest.keyClick(view, Qt.Key.Key_Delete)
        self.assertTrue(view.has_inline)
        self.assertEqual(view.inline_text(), ' bold stays bold.')
        editor = view.inline_editor
        cursor = editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        editor.setTextCursor(cursor)
        QTest.keyClick(editor, Qt.Key.Key_Delete)
        self.assertEqual(view.inline_text(), 'bold stays bold.')
        self.assertEqual(self.w.engine.revision, revision)

    def test_full_page_image_handle_in_margin_resizes_then_body_moves(self):
        w, view = self.w, self.w.view
        raster = fitz.Pixmap(fitz.csRGB, (0, 0, 16, 11), False)
        raster.clear_with(200)
        w.engine.mutate(lambda: self.page().insert_image(self.page().rect, stream=raster.tobytes('png')))
        w.refresh(preserve_view=True)
        self.wait_until(lambda: not view.render_busy and not view.page_transition_pending)
        view.fit_page()
        self.assertTrue(view.continuous.enabled)
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=self.viewport_point((470, 235)))
        controls = view._image_controls
        self.assertIsNotNone(controls)
        handle = controls.handle_centers()[(0, 1)]
        self.assertFalse(view.page_rect.contains(handle))
        self.drag_viewport(view.mapFromScene(handle), view.mapFromScene(handle - QPointF(0, 45)))
        self.wait_until(lambda: not view.render_busy and not view.page_transition_pending)
        self.assertIsNotNone(w._image_object_target)
        reduced = fitz.Rect(w._image_object_target['rect'])
        self.assertLess(reduced.height, self.page().rect.height - 40)
        self.drag((480, 235), (490, 245))
        self.assertAlmostEqual(w._image_object_target['rect'][0] - reduced.x0, 10, delta=1)
        self.assertEqual(w.index, 0)

    def test_canvas_click_deselects_image_before_following_other_click_paths(self):
        w, view = self.w, self.w.view
        raster = fitz.Pixmap(fitz.csRGB, (0, 0, 20, 20), False)
        raster.clear_with(160)
        first = (380, 185, 470, 275)
        second = (495, 185, 585, 275)
        link = fitz.Rect(530, 72, 566, 105)

        def add_native():
            self.page().insert_image(first, pixmap=raster)
            self.page().insert_link({'kind': fitz.LINK_GOTO, 'from': link, 'page': 0})

        w.engine.mutate(add_native)
        other = w.engine.insert_image(0, second, image_bytes=raster.tobytes('png'))
        w.refresh(preserve_view=True)
        self.wait_until(lambda: not view.render_busy and not view.page_transition_pending)
        revision = w.engine.revision
        pixels = self.page().get_pixmap().samples

        def click_scene(point):
            pos = view.mapFromScene(point)
            self.assertTrue(view.viewport().rect().contains(pos))
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pos)

        def click_page(x, y):
            click_scene(QPointF(x, y))

        def select_first():
            click_page(425, 230)
            self.assertEqual(w._image_object_target['kind'], 'native-image')
            self.assertEqual(w.selection['kind'], 'image')
            self.assertIsNotNone(view._image_controls)

        def assert_cleared():
            self.assertIsNone(w._image_object_target)
            self.assertIsNone(w._pending_image_activation)
            self.assertIsNone(view._image_controls)
            self.assertIsNone(view.mark)
            self.assertTrue(not w.selection or w.selection['kind'] != 'image')
            self.assertEqual(w.engine.revision, revision)

        select_first()
        click_page(540, 230)
        self.assertEqual(w._image_object_target['id'], other['id'])
        self.assertEqual(w.selection['image_handle']['id'], other['id'])
        click_page(519, 350)
        assert_cleared()
        self.assertEqual(w.selection_label.text(), '')
        QTest.keyClick(view, Qt.Key.Key_Delete)
        self.assertEqual(self.page().get_pixmap().samples, pixels)

        select_first()
        click_scene(QPointF(*self.first_word_in_span('Native')[0]))
        assert_cleared()
        self.assertTrue(view.has_original_selection)

        select_first()
        linked = []
        view.linkActivated.connect(linked.append)
        link_pos = view.mapFromScene(QPointF(*((link.tl + link.br) / 2)))
        QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=link_pos)
        assert_cleared()
        self.assertFalse(linked)
        QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=link_pos)
        self.assertEqual(len(linked), 1)

        select_first()
        w.search.setText('Voltage')
        w.find_next()
        search_mark = view.mark
        self.assertIsNotNone(search_mark)
        click_page(519, 350)
        self.assertIsNone(w._image_object_target)
        self.assertIsNone(w.selection)
        self.assertIs(view.mark, search_mark)

        for continuous in (False, True):
            with self.subTest(continuous=continuous):
                view.continuous.set_enabled(continuous)
                view.fit_page()
                select_first()
                click_scene(QPointF(-9, view.page_rect.center().y()))
                assert_cleared()
                self.assertEqual(w.index, 0)

        select_first()
        neighbor = view.continuous.pages[1]
        point = QPointF(neighbor.center().x(), neighbor.top() + 9)
        view.centerOn(QPointF(view.page_rect.center().x(), view.page_rect.bottom() - 50))
        view.continuous.timer.stop()
        click_scene(point)
        self.assertEqual(w.index, 1)
        assert_cleared()
        self.assertEqual(w.engine.doc[0].get_pixmap().samples, pixels)

    def test_layer_menu_selects_lower_image_moves_undo_then_selects_upper(self):
        w, view = self.w, self.w.view
        lower, upper = (65, 225, 165, 325), (105, 255, 185, 335)
        raster = fitz.Pixmap(fitz.csRGB, (0, 0, 12, 12), False)
        def add_images():
            for box, shade in ((lower, 100), (upper, 200)):
                raster.clear_with(shade)
                self.page().insert_image(box, stream=raster.tobytes('png'))
        w.engine.mutate(add_images)
        w.refresh(preserve_view=True)
        self.wait_until(lambda: not view.page_transition_pending and not view.render_busy)
        before = self.page().get_pixmap().samples
        hit = self.viewport_point((130, 280))

        def choose(row, *, context=False):
            if context:
                event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, hit, view.viewport().mapToGlobal(hit))
                QApplication.sendEvent(view.viewport(), event)
            else:
                QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=hit)
            self.wait_until(lambda: isinstance(APPLICATION.activePopupWidget(), app.QMenu))
            menu = APPLICATION.activePopupWidget()
            self.assertEqual(len(menu.actions()), 2)
            QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(menu.actions()[row]).center())

        choose(0)
        self.assertEqual(tuple(w._image_object_target['rect']), upper)
        choose(1, context=True)
        self.assertEqual(tuple(w._image_object_target['rect']), lower)
        self.drag((100, 240), (110, 235))
        self.assertNotEqual(self.page().get_pixmap().samples, before)
        self.wait_until(lambda: not view.page_transition_pending and not view.render_busy)
        w.ribbon.setCurrentIndex(0)
        undo = w.ribbon.currentWidget().findChild(app.RibbonButton, 'ribbon_undo')
        QTest.mouseClick(undo, Qt.MouseButton.LeftButton)
        self.wait_until(lambda: not view.page_transition_pending and not view.render_busy)
        self.assertEqual(self.page().get_pixmap().samples, before)
        choose(0)
        self.assertEqual(tuple(w._image_object_target['rect']), upper)
        handle = view._image_controls.handle_centers()[(1, 1)]
        self.drag((handle.x(), handle.y()), (handle.x()+18, handle.y()+18))
        self.assertGreater(w._image_object_target['rect'][2], upper[2])
        self.assertEqual(tuple(w.engine.images_at(0, (85, 240))[0]['rect']), lower)

    def test_text_tool_adjusts_native_word_over_owned_image_and_undo(self):
        w, view = self.w, self.w.view
        pic = fitz.Pixmap(fitz.csRGB, (0, 0, 20, 20), False)
        pic.clear_with(160)
        # Cover the trailing half of the native line. Both targets can be hit at one point.
        image = w.engine.insert_image(0, (220, 349, 310, 439), image_bytes=pic.tobytes('png'))
        w.refresh(preserve_view=True)
        self.wait_until(lambda: not view.page_transition_pending and not view.render_busy)
        before = self.page().get_pixmap().samples
        foreground = fitz.Rect(image['rect']) + (1, 1, -1, -1)
        image_pixels = self.page().get_pixmap(clip=foreground).samples
        overlap = self.viewport_point((240, 399))
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=overlap)
        self.assertEqual(w._image_object_target['id'], image['id'])
        QTest.mouseClick(w.mode_buttons['text'], Qt.MouseButton.LeftButton)
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=overlap)
        self.assertIsNotNone(w._text_box_target, w.status.text())
        self.assertIn('Native bold', w._text_box_target['selection']['text'])
        border = view._text_box_controls._outline()
        x,y = border.center().x(),border.top()
        self.drag((x,y),(x+8,y-20))
        self.wait_until(lambda: not view.page_transition_pending and not view.render_busy)
        self.assertEqual(tuple(w.engine.owned_objects(0)[0]['rect']), tuple(image['rect']))
        w.ribbon.setCurrentIndex(0)
        undo = w.ribbon.currentWidget().findChild(app.RibbonButton, 'ribbon_undo')
        QTest.mouseClick(undo, Qt.MouseButton.LeftButton)
        self.wait_until(lambda: not view.page_transition_pending and not view.render_busy)
        self.assertEqual(self.page().get_pixmap().samples, before)
        QTest.mouseClick(w.mode_buttons['text'], Qt.MouseButton.LeftButton)
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=overlap)
        self.assertIsNotNone(view._text_box_controls, w.status.text())
        handle = view._text_box_controls.handle_centers()[(1, 0)]
        revision = w.engine.revision
        self.drag((handle.x(), handle.y()), (handle.x()+24, handle.y()))
        self.assertEqual(w.engine.revision, revision + 1)
        self.assertEqual(self.page().get_pixmap(clip=foreground).samples, image_pixels)
        self.assertFalse(self.errors, self.errors)
        self.assertEqual(tuple(next(o for o in w.engine.owned_objects(0) if o['kind']=='image')['rect']),
                         tuple(image['rect']))

    def test_text_box_switches_targets_and_draws_over_content(self):
        view = self.w.view
        QTest.mouseClick(self.w.mode_buttons['text'], Qt.MouseButton.LeftButton)
        revision = self.w.engine.revision
        for word in ('Native', 'First'):
            point = self.first_word_in_span(word)[0]
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=self.viewport_point(point))
            self.assertEqual(view.mode, 'text')
            self.assertTrue(self.w.mode_buttons['text'].isChecked())
            self.assertTrue(self.w._text_box_target['selection']['text'].startswith(word))
            self.assertIsNotNone(view._text_box_controls)
        self.drag(point, (point[0] + 100, point[1] + 50))
        self.assertTrue(view.has_inline)
        self.assertEqual(self.w.inline_context['kind'], 'newtext')
        self.assertEqual(revision, self.w.engine.revision)
        self.w.cancel_inline()

    def test_scan_background_accepts_click_and_drag_annotations(self):
        path = Path(self.files.name) / 'scan.pdf'
        with fitz.open() as doc:
            page = doc.new_page(width=640, height=440)
            raster = fitz.Pixmap(fitz.csRGB, (0, 0, 32, 32), False)
            raster.clear_with(235)
            page.insert_image(page.rect, pixmap=raster)
            doc.save(path)
        self.w.open_file(str(path))
        view = self.w.view
        self.wait_until(lambda: not view.render_busy and not view.page_transition_pending)
        for drag in (False, True):
            QTest.mouseClick(self.w.mode_buttons['text'], Qt.MouseButton.LeftButton)
            if drag:
                self.drag((55, 80), (230, 160))
            else:
                QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=self.viewport_point((55, 80)))
            self.assertTrue(view.has_inline)
            view.inline_editor.setPlainText('Note')
            if drag:
                QTest.keyClick(view.inline_editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
                self.assertIn('Note', self.page().get_text())
                self.assertEqual(len(self.page().get_images()), 1)
            else:
                self.w.cancel_inline()
                self.wait_until(lambda: not view.render_busy and not view.page_transition_pending)

    def test_blank_click_starts_text_draft_and_escape_discards_it(self):
        w = self.w
        revision = w.engine.revision
        QTest.mouseClick(w.mode_buttons['text'], Qt.MouseButton.LeftButton)
        point = self.viewport_point((400, 300))
        QTest.mouseClick(w.view.viewport(), Qt.MouseButton.LeftButton, pos=point)
        self.assertTrue(w.view.has_inline, w.status.text())
        w.view.inline_editor.setPlainText('unsaved')
        QTest.mouseClick(w.mode_buttons['text'], Qt.MouseButton.LeftButton)
        self.assertEqual(w.view.inline_text(), 'unsaved')
        self.assertEqual(w.engine.revision, revision)
        QTest.keyClick(w.view.inline_editor, Qt.Key.Key_Escape)
        self.assertFalse(w.view.has_inline)
        self.assertEqual(w.view.mode, 'select')
        self.assertEqual(w.engine.revision, revision)

    def test_saved_text_box_can_resize_reopen_and_edit_without_losing_identity(self):
        window = self.w
        view = window.view
        window.mode('text')
        self.drag((100, 260), (420, 360))
        view.inline_editor.setPlainText('Box text stays in its own object.')
        QTest.keyClick(view.inline_editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertFalse(view.has_inline)
        before, = window.engine.owned_objects(0)
        path = Path(self.files.name) / 'authored.pdf'
        self.assertTrue(window._save_document(str(path)))
        window.open_file(str(path))
        self.wait_until(lambda: view.render_scale > 0 and not view.render_busy)
        QTest.mouseClick(window.mode_buttons['text'], Qt.MouseButton.LeftButton)
        pos = self.viewport_point(self.first_word_in_span('Box')[0])
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pos)
        controls = view._text_box_controls
        self.assertIsNotNone(controls, window.status.text())
        handle = controls.handle_centers()[(1, 0)]
        revision = window.engine.revision
        self.drag((handle.x(), handle.y()), (handle.x() + 32, handle.y()))
        after, = window.engine.owned_objects(0)
        self.assertEqual(window.engine.revision, revision + 1)
        self.assertEqual(after['id'], before['id'])
        self.assertEqual(after['source'], before['source'])
        self.assertAlmostEqual(after['rect'][2] - before['rect'][2], 32, delta=1)
        self.assertEqual(after['rect'][3], before['rect'][3])
        self.assertIsNotNone(view._text_box_controls)
        QTest.mouseClick(window.base_mode_buttons['select'], Qt.MouseButton.LeftButton)
        self.assertIsNone(view._text_box_controls)
        self.drag(*self.first_word_in_span('Box'))
        QTest.keyClick(view, Qt.Key.Key_X)
        self.assertTrue(view.has_inline, window.status.text())
        self.assertTrue(view.inline_text().startswith('x text'))
        QTest.keyClick(view.inline_editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        edited, = window.engine.owned_objects(0)
        self.assertEqual(edited['id'], before['id'])
        self.assertEqual(edited['source']['text'], 'x text stays in its own object.')
        self.assertEqual(edited['rect'], after['rect'])
        self.assertFalse(self.errors)

    def click_selection_action(self, action, toolbar=None):
        if toolbar is None:
            toolbar = self.w.view._original_selection.toolbar
        button = next(button for button in toolbar.widget().findChildren(QPushButton)
                      if button.property('selectionAction') == action)
        self.assertTrue(toolbar.isVisible() and button.isVisible())
        point = toolbar.mapToScene(QPointF(button.geometry().center()))
        QTest.mouseClick(self.w.view.viewport(), Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, self.w.view.mapFromScene(point))
        APPLICATION.processEvents()

    def assert_icon_selection_actions(self, toolbar, *, text_box=False):
        expected = {'highlight': '荧光笔', 'copy': '复制', 'formula': '转为公式', 'ai_translate': 'AI 释义',
                    'agent_tag': '添加到 AI 对话'}
        if text_box:
            expected['text_box'] = '文本框'
        buttons = toolbar.widget().findChildren(QPushButton)
        self.assertEqual(len(buttons), len(expected))
        self.assertEqual({button.property('selectionAction'): button.accessibleName() for button in buttons}, expected)
        for button in buttons:
            self.assertEqual(button.text(), '', button.accessibleName())
            self.assertFalse(button.icon().isNull(), button.accessibleName())
            self.assertEqual(button.toolTip(), '', button.accessibleName())

    def hover_selection_action(self, toolbar, action):
        button = next(button for button in toolbar.widget().findChildren(QPushButton)
                      if button.property('selectionAction') == action)
        view = self.w.view
        point = toolbar.mapToScene(QPointF(button.geometry().center()))
        QTest.mouseMove(view.viewport(), view.mapFromScene(point))

    def visible_selection_label(self):
        return next((label for label in self.w.view.viewport().findChildren(QLabel, 'selectionHoverLabel')
                     if label.isVisible()), None)

    def test_original_selection_bar_blends_rounded_corners_into_the_page(self):
        self.drag(*self.bold_endpoints())
        view = self.w.view
        toolbar = view._original_selection.toolbar
        self.assertTrue(toolbar.isVisible())
        viewport = view.viewport()
        shown = viewport.grab().toImage()
        toolbar.hide()
        try:
            backdrop = viewport.grab().toImage()
        finally:
            toolbar.show()

        def pixel(image, x, y):
            point = view.mapFromScene(toolbar.mapToScene(QPointF(x, y)))
            dpr = image.devicePixelRatio()
            return image.pixelColor(round(point.x() * dpr), round(point.y() * dpr))

        self.assertEqual(pixel(shown, 0, 0), pixel(backdrop, 0, 0))
        width, height = toolbar.size().width(), toolbar.size().height()
        for y in (2, height - 3):
            self.assertEqual(pixel(shown, width / 2, y).name(), '#faf9f6')

    def capture_selection_label(self, name):
        if not os.environ.get('PAPERDESK_CAPTURE_PD211'):
            return
        folder = QA.parent / 'pdf_selection_integration' / 'float'
        folder.mkdir(parents=True, exist_ok=True)
        view = self.w.view
        self.assertTrue(view.grab().save(str(folder / f'{name}-dpr{view.devicePixelRatioF():g}.png')))

    def test_native_action_label_waits_and_cancels_on_rapid_hover_key_and_click(self):
        view = self.w.view
        self.drag(*self.bold_endpoints())
        payload = view.original_selection_payload()
        self.assertTrue(payload['text'])
        toolbar = view._original_selection.toolbar
        self.assert_icon_selection_actions(toolbar, text_box=True)
        self.hover_selection_action(toolbar, 'formula')
        QTest.qWait(250)
        self.assertIsNone(self.visible_selection_label())
        self.hover_selection_action(toolbar, 'copy')
        QTest.qWait(600)
        self.assertIsNone(self.visible_selection_label())
        self.wait_until(self.visible_selection_label, timeout=1)
        label = self.visible_selection_label()
        self.assertEqual(label.text(), '复制')
        self.assertLessEqual(label.height(), 25)
        self.assertTrue(view.viewport().rect().contains(label.geometry()))
        self.capture_selection_label('native-copy-hover')
        self.assertTrue(view._original_selection.hasFocus())
        QTest.keyClick(view.viewport(), Qt.Key.Key_Shift)
        self.assertIsNone(self.visible_selection_label())
        QTest.mouseMove(view.viewport(), QPoint(4, 4))
        self.hover_selection_action(toolbar, 'ai_translate')
        QTest.qWait(90)
        QTest.mouseMove(view.viewport(), QPoint(4, 4))
        QTest.qWait(820)
        self.assertIsNone(self.visible_selection_label())
        self.hover_selection_action(toolbar, 'copy')
        self.wait_until(self.visible_selection_label, timeout=2)
        self.click_selection_action('copy', toolbar)
        self.assertIsNone(self.visible_selection_label())
        self.assertEqual(APPLICATION.clipboard().text(), payload['text'])
        self.assertEqual(view.original_selection_payload(), payload)

    def test_inline_action_label_keeps_editor_focus_and_hides_with_bar(self):
        w, view = self.w, self.w.view
        w.start_inline({'kind': 'newtext', 'rect': [100,155,380,245], 'text': 'draft remains selected'})
        toolbar = view._inline.selection_toolbar
        editor = view.inline_editor
        cursor = editor.textCursor()
        cursor.setPosition(6)
        cursor.setPosition(13, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        self.assert_icon_selection_actions(toolbar)
        self.hover_selection_action(toolbar, 'ai_translate')
        self.wait_until(self.visible_selection_label, timeout=2)
        self.assertEqual(self.visible_selection_label().text(), 'AI 释义')
        self.capture_selection_label('inline-ai-hover')
        self.assertTrue(editor.hasFocus())
        self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), (6, 13))
        view.close_selection_toolbar()
        APPLICATION.processEvents()
        self.assertFalse(toolbar.isVisible())
        self.assertIsNone(self.visible_selection_label())
        self.assertTrue(view.has_inline)
        self.assertEqual(editor.toPlainText(), 'draft remains selected')

    def assert_toolbar_fits_at_zoom_levels(self, toolbar, anchor, selected_text, other=None):
        view = self.w.view
        expected = toolbar.size()
        for zoom in (1., 2., None):
            with self.subTest(zoom=zoom):
                if zoom is None:
                    view.fit_page()
                else:
                    self.set_zoom(zoom, (anchor.x(), anchor.y()))
                APPLICATION.processEvents()
                mapped = view.viewportTransform().mapRect(toolbar.sceneBoundingRect())
                self.assertAlmostEqual(mapped.width(), expected.width(), delta=.5)
                self.assertAlmostEqual(mapped.height(), expected.height(), delta=.5)
                self.assertTrue(QRectF(view.viewport().rect()).contains(mapped))
                if other is not None:
                    other_rect = view.viewportTransform().mapRect(other.sceneBoundingRect())
                    self.assertFalse(mapped.intersects(other_rect))
                    self.assertAlmostEqual(other_rect.height(), other.size().height(), delta=.5)
                APPLICATION.clipboard().clear()
                self.click_selection_action('copy', toolbar)
                self.assertEqual(APPLICATION.clipboard().text(), selected_text)

    def test_native_selection_toolbar_uses_logical_pixels_at_zoom_and_fit(self):
        start, end = self.bold_endpoints()
        self.set_zoom(1., (180, 138))
        self.drag(start, end)
        view = self.w.view
        payload = view.original_selection_payload()
        self.assertEqual(payload['text'], 'voltage')
        toolbar = view._original_selection.toolbar
        self.assert_toolbar_fits_at_zoom_levels(toolbar, QPointF(*start), payload['text'])
        self.assertEqual(view.original_selection_payload(), payload)

    def test_inline_selection_and_completion_bars_stay_separate_at_zoom_and_fit(self):
        w, view = self.w, self.w.view
        w.start_inline({'kind': 'newtext', 'rect': [125,155,430,250], 'text': 'draft remains selected'})
        cursor = view.inline_editor.textCursor()
        cursor.setPosition(6)
        cursor.setPosition(13, QTextCursor.MoveMode.KeepAnchor)
        view.inline_editor.setTextCursor(cursor)
        frame = view._inline
        self.assert_toolbar_fits_at_zoom_levels(frame.selection_toolbar, QPointF(230, 185), 'remains', frame.toolbar)
        self.assertEqual(view.inline_editor.textCursor().selectedText(), 'remains')
        self.assertEqual(view.inline_text(), 'draft remains selected')

    def assert_agent_tag_icon_draws_at_current_dpr(self, toolbar):
        button = next(button for button in toolbar.widget().findChildren(QPushButton)
                      if button.property('selectionAction') == 'agent_tag')
        self.assertEqual(button.text(), '')
        scale = self.w.view.devicePixelRatioF()
        pixmap = button.icon().pixmap(button.iconSize(), scale)
        self.assertAlmostEqual(pixmap.devicePixelRatio(), scale)
        self.assertEqual((pixmap.width(), pixmap.height()), (round(14 * scale),) * 2)
        image = pixmap.toImage()
        self.assertTrue(any(image.pixelColor(x, y).alpha()
                            for y in range(image.height()) for x in range(image.width())))

    def test_unresolved_leading_mark_copies_its_original_character(self):
        from text_geometry import PageTextGeometry
        from tests_text_geometry import block_from_lines
        mark = '\u0730'
        block = block_from_lines([mark], [(60, 80)])
        model = PageTextGeometry.from_rawdict({'blocks': [block]})
        view = self.w.view
        item = view.begin_original_selection(model.paragraphs[0], model)
        item.setFocus()
        QTest.keyClick(view, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(APPLICATION.clipboard().text(), mark)
        self.assertEqual(item.selection_payload()['text'], mark)

    def test_formula_click_preserves_rotated_pdf_selection_and_original_quads(self):
        w, view = self.w, self.w.view
        w.pages.setCurrentRow(1)
        self.wait_until(lambda: w.index == 1 and not view.page_transition_pending and not view.render_busy)
        self.drag(*self.bold_endpoints())
        selected = view.original_selection_payload()
        self.assert_icon_selection_actions(view._original_selection.toolbar, text_box=True)
        delivered = []
        view.originalSelectionAction.disconnect(w.selection_action)
        view.originalSelectionAction.connect(lambda action, value: delivered.append((action,value)))
        self.click_selection_action('formula')
        self.assertEqual(delivered, [('formula', selected)])
        self.click_selection_action('ai_translate')
        self.assertEqual(delivered[-1], ('ai_translate', selected))
        self.assertEqual((selected['source'], selected['page'], selected['text']), ('pdf', 1, 'voltage'))
        self.assertNotEqual(selected['rects'], selected['display_rects'])
        self.assertEqual(view.original_selection_payload(), selected)
        self.assertTrue(view._original_selection.hasFocus())
        self.assertFalse(w.engine.dirty)

    def test_formula_click_emits_only_selected_inline_glyphs_on_two_lines(self):
        w, view = self.w, self.w.view
        w.start_inline({'kind':'newtext', 'rect':[100,155,380,245], 'text':'first E=mc²\nsecond term'})
        frame, editor = view._inline, view.inline_editor
        self.assertFalse(frame.selection_toolbar.isVisible())
        cursor = editor.textCursor()
        cursor.setPosition(13)
        cursor.setPosition(6, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        self.assert_icon_selection_actions(frame.selection_toolbar)
        start_rect = editor.cursorRect(cursor)
        start_point = frame.proxy.mapToScene(QPointF(start_rect.center() + editor.viewport().pos()))
        delivered = []
        view.selectionAction.disconnect(w.selection_action)
        view.selectionAction.connect(lambda action, value: delivered.append((action,value)))
        self.click_selection_action('formula', frame.selection_toolbar)
        self.assertEqual(len(delivered), 1)
        action, data = delivered[0]
        self.assertEqual((action, data['source'], data['page']), ('formula', 'inline', 0))
        self.assertEqual((data['text'], data['start'], data['end']), ('E=mc²\ns', 6, 13))
        self.click_selection_action('ai_translate', frame.selection_toolbar)
        self.assertEqual(delivered[-1], ('ai_translate', {'text': data['text'], 'paragraph': editor.toPlainText(),
                                                        'start': data['start'], 'end': data['end']}))
        rects = [fitz.Rect(r) for r in data['display_rects']]
        self.assertEqual(len(rects), 2)
        self.assertAlmostEqual(rects[0].x0, start_point.x(), delta=2)
        self.assertGreater(rects[1].y0, rects[0].y0)
        self.assertLess(rects[1].width, rects[0].width)
        self.assertTrue(editor.hasFocus() and view.has_inline)
        self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), (13, 6))
        self.assertFalse(w.engine.dirty)

    def test_agent_tag_preserves_rotated_original_selection_and_pdf(self):
        w, view = self.w, self.w.view
        w.pages.setCurrentRow(1)
        self.wait_until(lambda: w.index == 1 and not view.page_transition_pending and not view.render_busy)
        self.drag(*self.bold_endpoints())
        before = view.original_selection_payload()
        content = w.engine.doc[1].read_contents()
        revision, undo = w.engine.revision, len(w.engine._undo)
        toolbar = view._original_selection.toolbar
        self.assert_agent_tag_icon_draws_at_current_dpr(toolbar)
        delivered = []
        view.originalSelectionAction.disconnect(w.selection_action)
        view.originalSelectionAction.connect(lambda action, payload: delivered.append((action, payload)))
        self.click_selection_action('agent_tag', toolbar)
        self.assertEqual(delivered, [('agent_tag', before)])
        self.assertEqual((before['source'], before['page'], before['text']), ('pdf', 1, 'voltage'))
        self.assertEqual(view.original_selection_payload(), before)
        self.assertTrue(view._original_selection.hasFocus())
        self.assertEqual(w.engine.doc[1].read_contents(), content)
        self.assertEqual((w.engine.revision, len(w.engine._undo)), (revision, undo))

    def test_agent_tag_emits_inline_page_and_exact_unicode_without_committing(self):
        w, view = self.w, self.w.view
        text = 'first 𝑥²\nsecond term'
        w.start_inline({'kind': 'newtext', 'rect': [100, 155, 380, 245], 'text': text})
        editor = view.inline_editor
        cursor = editor.textCursor()
        cursor.setPosition(11)
        cursor.setPosition(6, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        content = w.engine.doc[0].read_contents()
        revision, undo = w.engine.revision, len(w.engine._undo)
        toolbar = view._inline.selection_toolbar
        self.assert_agent_tag_icon_draws_at_current_dpr(toolbar)
        delivered = []
        view.selectionAction.disconnect(w.selection_action)
        view.selectionAction.connect(lambda action, payload: delivered.append((action, payload)))
        self.click_selection_action('agent_tag', toolbar)
        (action, payload), = delivered
        self.assertEqual(action, 'agent_tag')
        display = [fitz.Rect(rect) for rect in payload['display_rects']]
        self.assertEqual({key: value for key, value in payload.items() if key != 'display_rects'},
                         {'text': '𝑥²\ns', 'paragraph': text, 'start': 6, 'end': 11,
                          'source': 'inline', 'page': 0})
        self.assertGreaterEqual(len(display), 2)
        self.assertGreater(display[-1].y0, display[0].y0)
        for position, bounds in ((6, display[0]), (10, display[-1])):
            anchor = QTextCursor(editor.document())
            anchor.setPosition(position)
            point = editor.cursorRect(anchor).topLeft() + editor.viewport().pos()
            origin = view._inline.proxy.mapToScene(QPointF(point))
            self.assertAlmostEqual(bounds.x0, origin.x(), delta=3)
            self.assertLess(abs(bounds.y0 - origin.y()), bounds.height)
        self.assertTrue(editor.hasFocus() and view.has_inline)
        self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), (11, 6))
        self.assertEqual(editor.toPlainText(), text)
        self.assertEqual(w.engine.doc[0].read_contents(), content)
        self.assertEqual((w.engine.revision, len(w.engine._undo)), (revision, undo))

    def test_click_keeps_mixed_fonts_original_bitmap_and_does_not_render(self):
        view = self.w.view
        item, bitmap_key = view._raster_item, view._raster_item.pixmap().cacheKey()
        signature = self.style_signature()
        self.assertTrue(any(flags & 16 for _, _, flags, _, _ in signature))
        self.assertTrue(any(flags & 2 for _, _, flags, _, _ in signature))
        with patch.object(self.w.renderer, 'request_render',
                          side_effect=AssertionError('Selecting original text rerendered it')) as render:
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier,
                             self.viewport_point(self.bold_endpoints()[0]))
            QTest.qWait(30)
            self.assertTrue(view.has_original_selection)
            self.assertFalse(view.has_inline)
            payload = view.original_selection_payload()
            self.assertEqual(payload['start'], payload['end'])
            self.assertIs(view._raster_item, item)
            self.assertEqual(item.pixmap().cacheKey(), bitmap_key)
            self.assertEqual(self.style_signature(), signature)
            self.assertFalse(self.w.engine.dirty)
            render.assert_not_called()

    def test_drag_and_toolbar_highlight_use_exact_original_word_and_preserve_fonts(self):
        self.assert_bold_word_highlight()

    def test_rotated_page_highlight_uses_pdf_coordinates_once(self):
        count = self.w.view.render_count
        self.w.pages.setCurrentRow(1)
        self.wait_until(lambda: self.w.view.render_count > count and not self.w.view.render_busy)
        self.assert_bold_word_highlight()

    def assert_bold_word_highlight(self):
        before = self.style_signature()
        expected = fitz.Rect(self.bold_span()['bbox'])
        self.drag(*self.bold_endpoints())
        view = self.w.view
        self.assertTrue(view.has_original_selection)
        self.assertFalse(view.has_inline)
        payload = view.original_selection_payload()
        self.assertEqual(payload['text'], 'voltage')
        self.assertEqual((payload['start'], payload['end']), (8, 15))
        self.assertTrue(payload['quads'])
        self.click_selection_action('highlight')
        page = self.page()
        annotations = list(page.annots() or [])
        self.assertEqual(len(annotations), 1, self.errors)
        annotation = annotations[0]
        self.assertEqual(annotation.type[0], fitz.PDF_ANNOT_HIGHLIGHT)
        vertices = annotation.vertices
        self.assertGreaterEqual(len(vertices), 4)
        actual = fitz.Rect(vertices[0][0], vertices[0][1], vertices[0][0], vertices[0][1])
        for vertex in vertices:
            actual.include_point(vertex)
        self.assertLess(max(abs(a-b) for a, b in zip(actual, expected)), .05)
        self.assertEqual(self.style_signature(), before)
        self.assertFalse(self.errors, self.errors)

    def test_reverse_drag_keeps_selection_offsets_and_copy_uses_second_occurrence(self):
        start, end = self.bold_endpoints()
        self.drag(end, start)
        payload = self.w.view.original_selection_payload()
        self.assertEqual(payload['text'], 'voltage')
        self.assertEqual((payload['start'], payload['end']), (8, 15))
        self.assertGreater(payload['anchor'], payload['position'])
        self.click_selection_action('copy')
        self.assertEqual(APPLICATION.clipboard().text(), 'voltage')
        self.assertFalse(self.w.engine.dirty)
        self.assertFalse(self.w.view.has_inline)

    def test_typing_enters_editor_and_replaces_exact_original_selection(self):
        self.drag(*self.bold_endpoints())
        payload = self.w.view.original_selection_payload()
        original_text = self.page().get_text()
        self.assertFalse(self.w.view.has_inline)
        QTest.keyClick(self.w.view, Qt.Key.Key_X)
        APPLICATION.processEvents()
        self.assertTrue(self.w.view.has_inline)
        self.assertFalse(self.w.view.has_original_selection)
        expected = payload['paragraph'][:8] + 'x' + payload['paragraph'][15:]
        self.assertEqual(self.w.view.inline_text(), expected)
        self.assertEqual(self.page().get_text(), original_text)
        self.assertFalse(self.w.engine.dirty)
        QTest.keyClick(self.w.view.inline_editor, Qt.Key.Key_Escape)
        APPLICATION.processEvents()
        self.assertFalse(self.w.view.has_inline)
        self.assertEqual(self.page().get_text(), original_text)
        self.assertFalse(self.w.engine.dirty)

    def test_native_word_commit_keeps_source_rows_and_other_text_in_place(self):
        self.drag(*self.bold_endpoints())
        view = self.w.view
        source = fitz.Rect(self.w.selection['rect'])
        before = self.style_signature()
        revision = self.w.engine.revision
        QTest.keyClick(view, Qt.Key.Key_X)
        self.wait_until(lambda: view.has_inline and not view.render_busy)
        self.assertEqual(list(view.inline_rect()), list(source))
        editor = view.inline_editor
        block = editor.document().begin()
        while block.isValid():
            self.assertEqual(block.layout().lineCount(), 1)
            block = block.next()
        QTest.keyClick(editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.wait_until(lambda: not view.has_inline and not view.render_busy)

        self.assertGreater(self.w.engine.revision, revision)
        self.assertEqual(self.w.selection['revision'], self.w.engine.revision)
        self.assertNotIn('owned_text', self.w.selection)
        self.assertIn('x', self.page().get_text())
        self.assertNotIn('Voltage voltage and', self.page().get_text())
        for span in before:
            if not fitz.Rect(span[4]).intersects(source):
                self.assertIn(span, self.style_signature())

    def test_disallowed_native_word_expansion_leaves_editable_draft(self):
        self.drag(*self.bold_endpoints())
        view = self.w.view
        source = self.page().get_pixmap().samples
        revision = self.w.engine.revision
        QTest.keyClick(view, Qt.Key.Key_W)
        self.wait_until(lambda: view.has_inline and not view.render_busy)
        draft_word = 'W' * 160
        QTest.keyClicks(view.inline_editor, draft_word)
        draft = view.inline_text()
        QTest.keyClick(view.inline_editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        APPLICATION.processEvents()

        self.assertTrue(view.has_inline)
        self.assertEqual(view.inline_text(), draft)
        self.assertIn(draft_word, draft)
        self.assertEqual(self.w.engine.revision, revision)
        self.assertEqual(self.page().get_pixmap().samples, source)
        self.assertTrue(self.errors)
        QTest.keyClick(view.inline_editor, Qt.Key.Key_Escape)
        self.assertFalse(view.has_inline)


if __name__ == '__main__':
    unittest.main(verbosity=2)
