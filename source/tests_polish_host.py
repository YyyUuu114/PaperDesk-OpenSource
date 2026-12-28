"""Main window acceptance for first-frame, OCR billing, and text defaults.

These tests exercise Qt and the real document/controller state. Only preview
frames and AI transport are controlled by the fixture; no key or network is used.
"""
from dataclasses import replace
import ctypes
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if os.name == 'nt':
    ctypes.windll.kernel32.SetErrorMode(0x8003)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QObject, QCoreApplication, QEvent, QPointF, Qt, Signal, QSettings
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import app
import api_credentials
import credential_store
from ai_ocr import AIOCRConfig, model_details
from ai_ocr_controller import AIOCRController
from ai_ocr_worker import PLAN_KEYS
from tests_ai_async_ui import FakeAiProcessService


QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'polish_host'
ROI = (55, 48, 310, 140)


class HeldPreview(QObject):
    failed = Signal(str)
    busy = False
    queued = 0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.generation = None
        self.frames = []
        self.profiles = []

    def set_document(self, _path, _password, *, generation):
        self.generation = generation

    def request_render(self, page, scale, clip, callback, priority='page', **_options):
        if priority == 'page':
            self.frames.append((page, self.generation, scale, clip, callback))

    def request_text_profile(self, page, callback):
        self.profiles.append((page, callback))

    def cancel_pending(self, **_options):
        pass

    def release_document(self):
        pass

    def shutdown(self):
        pass

    @staticmethod
    def apply(frame, *, error=None):
        _page, generation, scale, clip, done = frame
        if error:
            done({'error': error})
            return
        # A real QImage/QPixmap is built by the Canvas acceptance code.
        done(dict(samples=b'\xd5\xe1\xe9' * 16, width=4, height=4, stride=12,
                  x=round(clip[0]*scale), y=round(clip[1]*scale),
                  alpha=False, generation=generation))


class HeldOCRProcess(FakeAiProcessService):
    plan_keys = PLAN_KEYS
    drained = Signal()
    draining = False  # This fixture owns no OS child or temporary directory.
    prepare_timeout_ms = 45000

    def __init__(self, parent=None):
        super().__init__(parent)
        self.auto_prepare = self.auto_result = False
        self.cancelled = []

    def prepare(self):
        self.prepared.emit(self.current_request_id, {})

    def cancel(self, request_id=None, reason='user'):
        if self.current_request_id is None or request_id not in (None, self.current_request_id):
            return False
        # Keep the job in flight until the test delivers its actual final outcome.
        self.cancelled.append(self.current_request_id)
        return True

    def shutdown(self, total_ms=1500):
        self.closed = True
        if self.busy:
            self.finish(status='cancelled')
        return True


class FixtureOCR(AIOCRController):
    def __init__(self, parent=None, **kwargs):
        process = HeldOCRProcess(parent)
        super().__init__(parent, process=process, **kwargs)
        self.fixture_process = process

    def start_region(self, config, snapshot, clip, *, is_current=None):
        # Region cropping is tested by OCR's own suite. Test the real shared
        # budget/settlement using a small prepared image and a fake child.
        with fitz.open(stream=snapshot, filetype='pdf') as pdf:
            assert pdf.page_count == 1 and fitz.Rect(clip).get_area() > 0
        return self.start_png(config, self.fixture_png, 'document', is_current=is_current)


class PolishHostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        cls.qt.setQuitOnLastWindowClosed(False)

    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        directory = TemporaryDirectory(dir=QA, prefix='host-')
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.enterContext(patch.object(app.MainWindow, '_ai_preferences_store',
            lambda _: QSettings(str(self.directory / 'assistant.ini'), QSettings.Format.IniFormat)))
        self.sources = {}
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.enterContext(patch.object(app, 'RenderService', HeldPreview))
        self.enterContext(patch.object(app, 'AiProcessService', FakeAiProcessService))
        self.enterContext(patch.object(app, 'AIOCRController', FixtureOCR))
        for module, method in ((api_credentials, 'with_saved_api_key'),
                               (credential_store, '_get_api'), (app, 'get_session')):
            guard = self.enterContext(patch.object(module, method,
                side_effect=AssertionError(f'Unexpected real I/O: {method}')))
            self.addCleanup(guard.assert_not_called)
        self.w = app.MainWindow(recovery_root=None)
        # These billing fixtures use OpenAI usage records, independent of the product default.
        self.w.api_provider.setCurrentIndex(0)
        self.render = self.w.renderer
        self.reading = self.w.ai_service
        self.reading.auto_prepare = self.reading.auto_result = False
        self.ocr = self.w.ai_ocr.fixture_process
        self.w.ai_ocr.fixture_png = self.directory / 'prepared.png'
        self.assertTrue(self.image().save(str(self.w.ai_ocr.fixture_png)))
        self.errors = []
        self.w.error = lambda error: self.errors.append(str(error))
        self.w.resize(1280, 800)
        self.w.show()
        self.qt.processEvents()

    def tearDown(self):
        w = self.w
        w.engine.dirty = False
        w._update_close_approved = True
        w.close()
        if w.engine.doc is not None:
            w.engine.doc.close()
            w.engine.doc = None
        w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertEqual(self.errors, [])
        for path, digest in self.sources.items():
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), digest)

    @staticmethod
    def image():
        image = QImage(80, 40, QImage.Format.Format_RGB32)
        image.fill(QColor('#165bc0'))
        return image

    def open_fixture(self):
        path = self.directory / 'two-pages.pdf'
        with fitz.open() as pdf:
            for label in ('FIRST PAGE', 'SECOND PAGE'):
                page = pdf.new_page(width=520, height=420)
                page.insert_text((60, 85), label, fontsize=15)
            pdf.save(path)
        self.sources[path] = sha256(path.read_bytes()).hexdigest()
        self.w.open_file(str(path))
        return self.complete_frame(page=0)

    def complete_frame(self, *, page=None):
        frame = self.render.frames[-1]
        if page is not None:
            self.assertEqual(frame[0], page)
        seq = self.w.view.render_count
        self.render.apply(frame)
        self.assertGreater(self.w.view.render_count, seq)
        self.assertFalse(self.w.view.page_transition_pending)
        self.w._text_profile_timer.stop()
        return frame

    def state(self):
        engine = self.w.engine
        return (sha256(engine.doc.tobytes(no_new_id=True)).hexdigest(), engine.revision,
                engine.dirty, len(engine._undo), len(engine._redo))

    def try_page_edits(self):
        w = self.w
        before = self.state()
        w.pick((85, 80))
        w.mode('text')
        w.draw_region(ROI)
        w.draw_stroke([(62, 60), (160, 60)])
        w.insert_clipboard_image(self.image())
        w.selection_action('highlight', {'text': 'SECOND PAGE', 'page': w.index})
        w.apply_selection()
        self.assertFalse(w.view.has_inline)
        self.assertIsNone(w.selection)
        self.assertEqual(self.state(), before)

    def test_switch_rejects_stale_frame_and_editing_until_current_frame(self):
        w = self.w
        old = self.open_fixture()
        w.pages.setCurrentRow(1)
        self.assertEqual(w.index, 1)
        self.assertTrue(w.view.page_transition_pending)
        self.render.apply(old)
        self.assertTrue(w.view.page_transition_pending)
        self.try_page_edits()
        self.render.apply(self.render.frames[-1], error='fixture raster failed')
        self.assertFalse(w._page_ready_for_edit())
        self.try_page_edits()
        w.view.flush_render()
        self.complete_frame(page=1)
        self.assertTrue(w._page_ready_for_edit())
        with patch.object(w, 'check_component', return_value=False):
            w.pages.setCurrentRow(0)
        self.assertEqual(w.index, 0)
        self.assertTrue(w.view.page_rect.isEmpty())
        self.assertFalse(w._page_ready_for_edit())
        self.try_page_edits()

    def first_paste(self):
        w = self.w
        self.assertIsNone(w.engine.doc)
        w.insert_clipboard_image(self.image())
        self.assertEqual(w.engine.page_count, 1)
        [image] = w.engine.owned_objects(0)
        self.assertEqual(image['kind'], 'image')
        self.assertTrue(w.view.page_transition_pending)
        self.assertIsNone(w._image_object_target)
        self.assertIsNone(w.view._image_controls)
        return image, self.render.frames[-1]

    def test_first_paste_waits_for_matching_image_frame_before_showing_handles(self):
        image, frame = self.first_paste()
        for obsolete in self.render.frames[:-1]:
            self.render.apply(obsolete)
        self.assertIsNone(self.w.view._image_controls)
        self.assertEqual(frame[1], self.w.engine.revision)
        self.complete_frame(page=0)
        self.assertEqual(self.w._image_object_target['id'], image['id'])
        self.assertIsNotNone(self.w.view._image_controls)

    def test_escape_clears_a_deferred_first_paste_handle_but_keeps_the_image(self):
        image, _frame = self.first_paste()
        self.w.escape_action()
        self.complete_frame(page=0)
        self.assertIsNone(self.w.view._image_controls)
        self.assertIsNone(self.w._image_object_target)
        self.assertEqual(self.w.engine.owned_objects(0)[0]['id'], image['id'])

    def test_switching_away_does_not_resurrect_deferred_paste_handle(self):
        image, pending = self.first_paste()
        self.w.blank_page()
        self.assertEqual(self.w.index, 1)
        self.render.apply(pending)
        self.complete_frame(page=1)
        self.assertIsNone(self.w.view._image_controls)
        self.w.pages.setCurrentRow(0)
        self.complete_frame(page=0)
        self.assertIsNone(self.w.view._image_controls)
        self.assertEqual(self.w.engine.owned_objects(0)[0]['id'], image['id'])

    def drag_ocr(self):
        w, v = self.w, self.w.view
        w.set_base_mode('region')
        p0 = v.mapFromScene(QPointF(55, 48))
        p1 = v.mapFromScene(QPointF(310, 140))
        self.assertTrue(v.viewport().rect().contains(p0))
        self.assertTrue(v.viewport().rect().contains(p1))
        QTest.mousePress(v.viewport(), Qt.MouseButton.LeftButton, pos=p0)
        QTest.mouseMove(v.viewport(), p1, 1)
        QTest.mouseRelease(v.viewport(), Qt.MouseButton.LeftButton, pos=p1)
        self.assertIsNotNone(v.selected_region())

    def test_shared_reading_budget_mutual_exclusion_and_stale_region_settlement(self):
        w = self.w
        self.open_fixture()
        config = AIOCRConfig(backend='cloud', budget=100.)
        w.set_ocr_config(config)
        _provider, url, _effort = model_details(config.model)
        self.assertEqual(w.ai_request_settings()[0], url)
        account = w._ai_account(url, 'USD')
        w.ai_budget.setValue(100.)
        w.test_ai_connection()
        self.assertTrue(w.ai_busy)
        self.drag_ocr()
        self.assertFalse(self.ocr.busy)
        self.assertIn('AI 阅读', w.ocr_popup.message_label.text())
        self.reading.prepare()
        self.assertTrue(self.reading.submitted)
        self.reading.finish(status='ok', result={'content': 'OK',
            'usage': {'input_tokens': 1_000_000, 'output_tokens': 3}})
        self.assertEqual(account['requests'], 1)
        self.assertGreater(account['cost'], .01)

        w.ai_budget.setValue(.01)
        w.start_region_ocr()
        self.assertFalse(self.ocr.busy)
        self.assertIn('当前服务的运行额度', w.ocr_popup.message_label.text())
        w.ai_budget.setValue(100.)
        w.start_region_ocr()
        self.assertTrue(self.ocr.busy)
        self.ocr.prepare()
        self.assertTrue(self.ocr.submitted)
        w.test_ai_connection()
        self.assertFalse(w.ai_busy)
        self.assertIn('AI OCR', w.status.text())
        self.assertEqual(self.reading.serial, 1)

        old_request = self.ocr.current_request_id
        previous_cost = account['cost']
        w.set_ocr_config(replace(config, image_edge=1680))
        self.assertIn(old_request, self.ocr.cancelled)
        w.pages.setCurrentRow(1)
        self.complete_frame(page=1)
        before = self.state()
        self.ocr.finish(status='ok', result={'text': 'NEVER SHOW THIS OLD OCR',
            'usage': {'input_tokens': 600, 'output_tokens': 30}})
        self.assertNotIn('NEVER SHOW', w.ocr_popup.result_text)
        self.assertFalse(w.ocr_popup.isVisible())
        self.assertEqual(account['requests'], 2)
        self.assertGreater(account['cost'], previous_cost)
        self.assertFalse(account['unknown'])
        self.assertEqual(self.state(), before)

    @staticmethod
    def profile(size):
        return dict(body_size=size, body_language='en', body_font='ArialMT', truncated=False)

    def begin_text(self):
        w = self.w
        w.mode('text')
        w.draw_region(ROI)
        self.assertTrue(w.view.has_inline)
        return w.view.inline_editor

    def test_late_profile_does_not_reformat_active_draft_or_manual_size(self):
        w = self.w
        self.open_fixture()
        w._request_page_text_profile()
        [(row, deliver)] = self.render.profiles
        self.assertEqual(row, 0)
        editor = self.begin_text()
        editor.insertPlainText('已有草稿 Already entered')
        editor.selectAll()
        w.update_inline_style({'size': 22})
        before = w.view.inline_text(), w.view.inline_runs(), self.state()
        deliver({'profile': self.profile(18), 'generation': w.engine.revision})
        self.assertEqual(w.engine.cached_text_profile(0)['body_size'], 18)
        self.assertEqual((w.view.inline_text(), w.view.inline_runs(), self.state()), before)
        self.assertTrue(all(run['style']['size'] == 22 for run in w.view.inline_runs()))
        w.cancel_inline()
        w.update_inline_style({'size': 19})
        editor = self.begin_text()
        editor.insertPlainText('手动字号不变')
        self.assertEqual({run['style']['size'] for run in w.view.inline_runs()}, {19})

    def test_first_chinese_entry_with_confirmed_profile_applies_suggestion_once(self):
        w = self.w
        self.open_fixture()
        w._request_page_text_profile()
        self.render.profiles[-1][1]({'profile': self.profile(16), 'generation': w.engine.revision})
        self.assertEqual(w._new_text_style()['size'], 16)
        editor = self.begin_text()
        before = self.state()
        with patch.object(w.engine, 'suggest_text_style', wraps=w.engine.suggest_text_style) as suggestion:
            editor.insertPlainText('训练模型')
            self.assertEqual({run['style']['size'] for run in w.view.inline_runs()}, {14})
            editor.insertPlainText('继续')
            suggestion.assert_called_once()
        self.assertEqual(w.view.inline_text(), '训练模型继续')
        self.assertEqual(self.state(), before)

    def test_cache_ratio_is_inline_and_distinguishes_zero_denominator_from_unknown(self):
        w = self.w
        url, model, _protocol = w.ai_request_settings()
        context = dict(url=url, model=model, currency='USD', rates=None, deepseek_auto=False,
                       kind='translation', cache_mode='implicit')
        cases = (
            (dict(input_tokens=100, output_tokens=9, input_tokens_details={'cached_tokens': 25}), '缓存读 25（25.0%）'),
            (dict(input_tokens=10, output_tokens=9, input_tokens_details={'cached_tokens': 0}), '缓存读 0（0.0%）'),
            (dict(input_tokens=0, output_tokens=9, input_tokens_details={'cached_tokens': 0}), '缓存读 0（—）'),
            (dict(input_tokens=10, output_tokens=9), None),
            (None, None),
        )
        for usage, expected in cases:
            with self.subTest(usage=usage):
                w.record_ai_usage({'usage': usage}, context)
                shown = w.ai_usage_label.text()
                self.assertNotIn('累计缓存读取占比', shown)
                self.assertNotIn('选词释义 ·', shown)
                if expected:
                    self.assertIn(expected, shown.splitlines()[0])
                else:
                    self.assertNotIn('缓存读', shown)
                if usage is None:
                    self.assertIn('本次费用未知', shown)
                    self.assertNotIn('输入 0', shown)


if __name__ == '__main__':
    unittest.main()
