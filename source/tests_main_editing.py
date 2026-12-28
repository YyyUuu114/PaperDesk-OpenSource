"""Offline user workflows for page insertion, clipboard images and AI output."""
import ctypes
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

if os.name == 'nt':
    ctypes.windll.kernel32.SetErrorMode(0x8003)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import pymupdf as fitz
from PySide6.QtCore import Qt, QCoreApplication, QEvent, QPointF, QSettings
from PySide6.QtGui import QImage, QColor, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import app


QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'main_editing'


class MainEditingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self):
        settings_dir = self.enterContext(TemporaryDirectory())
        settings = QSettings(str(Path(settings_dir) / 'ai.ini'), QSettings.Format.IniFormat)
        self.enterContext(patch.object(app.MainWindow, '_ai_preferences_store', return_value=settings))
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.window = app.MainWindow(recovery_root=None)
        self.errors = []
        self.window.error = lambda error: self.errors.append(str(error))
        self.window.show()
        self.window.engine.new()
        self.window.refresh()
        self.wait_preview()

    def wait_preview(self):
        deadline = time.monotonic()+15
        view = self.window.view
        view.flush_render()
        while (view.render_busy or view.render_scale <= 0 or view.render_count == 0
               or view.page_transition_pending):
            self.assertLess(time.monotonic(), deadline, 'Preview did not settle')
            self.application.processEvents()
            QTest.qWait(10)

    def tearDown(self):
        self.window.engine.dirty = False
        self.window.close()
        self.window.ai_service.shutdown()
        self.window.ai_output_panel.shutdown()
        self.window.chat_view.shutdown()
        self.window.formulas.shutdown()
        self.window.renderer.shutdown()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertEqual(self.errors, [])

    def test_blank_button_keeps_landscape_size_bookmarks_and_undo(self):
        w = self.window
        w.engine.mutate(lambda: w.engine.doc.new_page(width=720,height=400))
        w.engine.set_section(1,'第二节')
        w.refresh()
        w.pages.setCurrentRow(1)
        self.wait_preview()
        QTest.mouseClick(w.add_page_button, Qt.MouseButton.LeftButton)
        self.assertEqual(w.engine.page_count, 3)
        self.assertEqual(w.index, 2)
        self.assertEqual(tuple(w.engine.doc[2].rect), (0,0,720,400))
        self.assertEqual(w.engine.sections()[1], '第二节')
        w.undo_action()
        self.assertEqual(w.engine.page_count, 2)

    def test_pasted_image_transforms_and_survives_save_reopen(self):
        w = self.window
        image = QImage(160,80,QImage.Format.Format_RGB32)
        image.fill(QColor('#e53935'))
        self.application.clipboard().setImage(image)
        w.view.setFocus()
        QTest.keyClick(w.view, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
        self.application.processEvents()
        owned = next(o for o in w.engine.owned_objects(0) if o['kind']=='image')
        rect = fitz.Rect(owned['rect'])
        target = rect + (20,25,20,25)
        w.transform_selected_image({'id':owned['id'],'rect':tuple(target)})
        changed = next(o for o in w.engine.owned_objects(0) if o['id']==owned['id'])
        self.assertEqual(tuple(changed['rect']), tuple(target))
        QA.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=QA) as folder:
            path = Path(folder)/'image.pdf'
            w.engine.save_copy(path)
            reopened = app.PDFEngine()
            reopened.open(path)
            self.assertEqual(reopened.owned_objects(0)[0]['kind'],'image')
            self.assertEqual(tuple(reopened.owned_objects(0)[0]['rect']),tuple(target))
            reopened.doc.close()
        w.undo_action()
        self.assertEqual(tuple(w.engine.owned_objects(0)[0]['rect']),tuple(rect))

    def test_float_output_keeps_same_browser_and_accepts_new_reply(self):
        w = self.window
        browser = w.chat_view
        w.show_panel(1)
        w.say('AI','第一段')
        QTest.mouseClick(w.ai_output_panel.expand_button, Qt.MouseButton.LeftButton)
        self.assertIs(w.ai_output_panel.browser,browser)
        w.say('AI','第二段')
        dialog = w.ai_output_panel._dialog
        dialog.resize(700,500)
        QTest.keyClick(dialog, Qt.Key.Key_Escape)
        self.application.processEvents()
        self.assertFalse(dialog.isVisible())
        self.assertIs(w.chat_view,browser)
        self.assertIn('第一段',browser.toPlainText())
        self.assertIn('第二段',browser.toPlainText())
        self.assertFalse(w.ai_busy)

    def test_original_drag_formats_only_selected_glyphs_and_round_trips(self):
        w = self.window
        def add_source():
            page = w.engine.doc[0]
            page.insert_text((55, 92), 'First ', fontsize=16)
            page.insert_text((93, 92), 'Second', fontsize=16, color=(0.1, 0.3, 0.7))
        w.engine.mutate(add_source)
        w.refresh()
        self.wait_preview()
        revision = w.engine.revision
        w.pick((80, 88))
        self.assertTrue(w.view.has_original_selection)
        model = w.view._original_selection.model
        start = next(glyph for glyph in model.glyphs if glyph.text == 'r')
        end = next(glyph for glyph in model.glyphs if glyph.text == 'c')
        def point(glyph, fraction):
            x0,y0,x1,y1 = glyph.bbox
            return w.view.mapFromScene(QPointF(x0+(x1-x0)*fraction,(y0+y1)/2))
        QTest.mousePress(w.view.viewport(), Qt.MouseButton.LeftButton, pos=point(start, .1))
        QTest.mouseMove(w.view.viewport(), point(end, .9), delay=10)
        QTest.mouseRelease(w.view.viewport(), Qt.MouseButton.LeftButton, pos=point(end, .9))
        payload = w.view.original_selection_payload()
        self.assertIn('Se', payload['text'])
        self.assertEqual(w.engine.revision, revision)
        QTest.mouseClick(w.text_format.buttons['bold'], Qt.MouseButton.LeftButton)
        self.assertTrue(w.view.has_inline)
        self.assertEqual(w.view.inline_editor.textCursor().selectedText(), payload['text'])
        runs = w.view.inline_runs()
        self.assertEqual(sum(r['end']-r['start'] for r in runs if r['style']['bold']), len(payload['text']))
        self.assertTrue(w.commit_inline())
        self.assertEqual(w.engine.revision, revision + 1)
        QA.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=QA) as folder:
            path = Path(folder)/'rich.pdf'
            w.engine.save_copy(path)
            reopened = app.PDFEngine()
            reopened.open(path)
            try:
                source = reopened.owned_objects(0)[0]['source']
                self.assertEqual(source['text'], model.text)
                self.assertEqual(sum(r['end']-r['start'] for r in source['runs'] if r['style']['bold']),
                                 len(payload['text']))
                self.assertEqual({round(s['size']) for b in reopened.doc[0].get_text('dict')['blocks']
                                  for line in b['lines'] for s in line['spans']}, {16})
            finally:
                reopened.doc.close()
        w.undo_action()
        self.assertFalse(w.engine.owned_objects(0))

    def test_unknown_font_requires_explicit_replacement_and_preserves_size(self):
        w = self.window
        font = Path(os.environ.get('WINDIR', 'C:/Windows'))/'Fonts'/'georgia.ttf'
        self.assertTrue(font.is_file())
        w.engine.mutate(lambda: w.engine.doc[0].insert_text(
            (60, 90), 'Original', fontname='EmbeddedGeorgia', fontfile=str(font), fontsize=23))
        w.refresh()
        self.wait_preview()
        w.pick((79, 84))
        self.assertTrue(w.selection['unknown_font'])
        revision = w.engine.revision
        payload = dict(w.view.original_selection_payload(), operation='insert', insert_text='X')
        w.edit_original_selection(payload)
        self.assertFalse(w.view.has_inline)
        self.assertEqual(w.engine.revision, revision)
        w.update_inline_style({'font_family': 'Arial'})
        self.assertTrue(w.view.has_inline)
        self.assertEqual(w.view.inline_style()['style']['size'], 23.)
        self.assertTrue(w.commit_inline())
        source = w.engine.owned_objects(0)[0]['source']
        self.assertEqual(source['style']['font_family'], 'Arial')
        self.assertEqual(source['style']['size'], 23.)

    def test_sidebar_typing_does_not_clear_unedited_inline_runs(self):
        w = self.window
        w.mode('text')
        w.draw_region((60, 100, 390, 160))
        editor = w.view.inline_editor
        editor.insertPlainText('A😀B tail')
        cursor = editor.textCursor()
        cursor.setPosition(1)
        cursor.setPosition(4, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        w.update_inline_style({'bold': True})
        w.text_edit.setPlainText('A😀B tail, more')
        self.assertEqual(w.view.inline_text(), 'A😀B tail, more')
        self.assertTrue(any((r['start'], r['end'], r['style']['bold']) == (1,3,True)
                            for r in w.view.inline_runs()))
        w.cancel_inline()

    def test_owned_original_selection_after_emoji_preserves_utf16_and_actual_pdf_runs(self):
        w = self.window
        style = app.normalize_style({'font_family':'Arial', 'size':16.})
        text = 'A😀B tail'
        initial = w.engine.add_text(0, (40,50,430,125), text, style=style,
                                    runs=[dict(start=0,end=3,style=style),
                                          dict(start=3,end=len(text),style=dict(style, color=[.4,.1,.3]))])
        w.refresh()
        page = w.engine.doc[0]
        paragraph = next(p for p in app.PageTextGeometry.from_page(page).paragraphs if '😀' in p.text)
        emoji = next(g for g in paragraph.glyphs if g.text == '😀')
        bbox = fitz.Rect(emoji.bbox)
        self.wait_preview()
        w.pick(tuple((bbox.tl + bbox.br) / 2))
        self.assertFalse(w.selection['unknown_font'])
        w.view._original_selection.set_selection(emoji.start, emoji.end+2)
        excerpt = w.view.original_selection_payload()['text']
        self.assertEqual(excerpt, '😀B ')
        revision = w.engine.revision
        w.update_inline_style({'color': (0.2, 0.6, 0.1)})
        self.assertEqual(w.view.inline_editor.textCursor().selectedText(), excerpt)
        self.assertTrue(w.commit_inline())
        self.assertEqual(w.engine.revision, revision+1)
        QA.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=QA) as folder:
            path = Path(folder)/'emoji-style.pdf'
            w.engine.save_copy(path)
            reopened = app.PDFEngine()
            reopened.open(path)
            try:
                owned = reopened.owned_objects(0)[0]
                self.assertEqual(owned['id'], initial['id'])
                self.assertEqual(owned['source']['text'], text)
                changed = next(r for r in owned['source']['runs'] if r['start'] == 1)
                self.assertEqual((changed['start'],changed['end']), (1,4))
                self.assertAlmostEqual(changed['style']['color'][1], .6, places=3)
            finally:
                reopened.doc.close()

    def test_legacy_image_selection_transforms_and_escape_clears_target(self):
        w = self.window
        image = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 24, 12), False)
        image.clear_with(190)
        rect = fitz.Rect(70, 100, 190, 160)
        w.engine.mutate(lambda: w.engine.doc[0].insert_image(rect, pixmap=image))
        w.refresh()
        self.wait_preview()
        w.pick((100, 130))
        target = w._image_object_target
        self.assertEqual(target['kind'], 'native-image')
        w.transform_selected_image(dict(id=target['id'], rect=tuple(rect + (20,15,20,15))))
        self.assertEqual(w._image_object_target['kind'], 'image')
        revision = w.engine.revision
        w.view.setFocus()
        QTest.keyClick(w.view, Qt.Key.Key_Escape)
        self.assertIsNone(w._image_object_target)
        self.assertIsNone(w.view._image_controls)
        self.assertIsNone(w.selection)
        self.assertEqual(w.engine.revision, revision)

    def test_cache_stats_show_known_usage_and_freeze_request_group(self):
        w = self.window
        w.api_provider.setCurrentIndex(0)
        url, model, protocol = w.ai_request_settings()
        self.assertEqual(protocol, 'responses')
        messages = [{'role':'user', 'content':'synthetic request'}]
        billing = w.preflight_ai(messages, model, 256, url)
        w.ai_cache.setChecked(False)
        with patch.object(w.ai_service, 'resume', return_value=True), \
             patch.object(w.ai_service, 'start', return_value=42) as start:
            w._start_ai((url, model, protocol), messages, billing, kind='page', caption='测试')
        self.assertEqual(start.call_args.args[0]['cache_mode'], 'explicit')
        w.ai_cache.setChecked(True)
        w._ai_settled(42, {'status':'cancelled','usage_unknown':True})
        key = (app.billing_identity(url), model, 'page', 'explicit')
        self.assertEqual(w.ai_cache_stats[key].request_count, 1)
        self.assertEqual(w.ai_cache_stats[key].known_usage, 0)
        self.assertNotIn('缓存读 0', w.ai_usage_label.text())
        w.record_ai_usage({'usage':{'input_tokens':100,'output_tokens':10,
                                    'input_tokens_details':{'cached_tokens':25}}},
                          {**billing,'cache_mode':'implicit','kind':'page'})
        self.assertIn('25.0%', w.ai_usage_label.text())
        self.assertNotIn('缓存写 0', w.ai_usage_label.text())

    def test_deepseek_cache_stats_use_provider_group_for_both_cache_preferences(self):
        w = self.window
        w.api_provider.setCurrentIndex(1)
        url, model, protocol = w.ai_request_settings()
        self.assertEqual(protocol, 'chat')
        messages = [{'role': 'user', 'content': 'synthetic request'}]
        key = (app.billing_identity(url), model, 'page', 'provider')
        for request_id, enabled in enumerate((False, True), start=1):
            w.ai_cache.setChecked(enabled)
            billing = w.preflight_ai(messages, model, 256, url)
            with patch.object(w.ai_service, 'resume', return_value=True), \
                 patch.object(w.ai_service, 'start', return_value=request_id) as start:
                w._start_ai((url, model, protocol), messages, billing, kind='page', caption='测试')
            self.assertEqual(start.call_args.args[0]['cache_mode'], 'explicit')
            usage = {'prompt_tokens': 100, 'completion_tokens': 10, 'prompt_cache_hit_tokens': 25,
                     'prompt_cache_miss_tokens': 75}
            w._ai_settled(request_id, {'status': 'ok', 'result': {'content': 'synthetic reply', 'usage': usage}})
            self.assertEqual(set(w.ai_cache_stats), {key})
            self.assertEqual(w.ai_cache_stats[key].request_count, request_id)
            self.assertEqual(w.ai_cache_stats[key].known_usage, request_id)
            self.assertEqual(w.ai_cache_stats[key].cached_read_tokens, 25 * request_id)


if __name__ == '__main__':
    unittest.main()
