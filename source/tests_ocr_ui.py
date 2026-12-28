"""Exercise both OCR workflows with real Qt input and isolated mock sessions."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
import unittest
from unittest.mock import Mock, patch

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QAbstractButton

import app
from xiaomi_ocr import normalize_ocr_text


QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)
QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'ocr_ui'


class FakeSession:
    def __init__(self, temporary_root):
        self.temporary_root = temporary_root
        self.state = 'idle'
        self.warmup_action = Mock()
        self.recognize_action = Mock(return_value={'text': '识别结果'})
        self.requests = []

    def status(self):
        return {'state': self.state}

    def cancel_warmup(self):
        if self.state == 'loading':
            self.state = 'idle'
            return True
        return False

    def warmup(self, *, cancelled):
        self.state = 'loading'
        self.warmup_action(cancelled)
        if cancelled():
            self.state = 'idle'
            raise app.OCRError('已取消')
        self.state = 'ready'

    def recognize(self, image, *, request_id, cancelled):
        self.state = 'recognizing'
        self.requests.append(request_id)
        try:
            return self.recognize_action(image, cancelled)
        finally:
            self.state = 'ready'


class OCRUiTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        QA.mkdir(parents=True, exist_ok=True)
        self.files = TemporaryDirectory(prefix='ocr-fixture-', dir=QA)
        self.addCleanup(self.files.cleanup)
        self.root = Path(self.files.name)
        self.session = FakeSession(self.root / 'tmp')
        self.factory = self.enterContext(patch.object(app, 'get_session', return_value=self.session))
        self.shutdown = self.enterContext(patch.object(app, 'shutdown_local'))
        source = self.root / 'fixture.pdf'
        with fitz.open() as doc:
            for number in (1, 2):
                page = doc.new_page(width=560, height=420)
                page.insert_text((30, 40), f'Text on page {number}', fontsize=16)
                page.draw_rect(fitz.Rect(30, 60, 550, 405), fill=(1, 0, 0))
                page.set_rotation(90)
            doc.save(source)
        self.window = app.MainWindow()
        self.window.resize(1460, 930)
        self.errors = []
        self.window.error = self.errors.append
        self.window.show()
        self.window.open_file(str(source))
        self.window.ribbon.setCurrentIndex(3)
        self.wait_preview()

    def tearDown(self):
        window = self.window
        if window.worker:
            window.worker.cancelled = True
            self.wait_for(lambda: window.worker is None)
        window.engine.dirty = False
        if window.isVisible():
            window.close()
            self.wait_for(lambda: not window.isVisible())
        self.assertIsNone(window._local_ocr_worker)
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def wait_for(self, predicate):
        deadline = monotonic() + 5
        while not predicate():
            if monotonic() >= deadline:
                self.fail('Timed out waiting for Qt OCR workflow')
            QTest.qWait(10)

    def wait_preview(self):
        view = self.window.view
        self.wait_for(lambda: view.render_count > 0 and not view.page_transition_pending
                      and not view.page_rect.isEmpty())

    def click(self, text, container=None):
        if container is None:
            container = self.window
        controls = [button for button in container.findChildren(QAbstractButton)
                    if (button.text() == text or button.accessibleName() == text) and button.isVisible()]
        self.assertTrue(controls, f'Missing visible OCR action: {text}')
        control = controls[0]
        QTest.mouseClick(control, Qt.MouseButton.LeftButton)

    def drag_region(self, start=(55, 70), end=(180, 170), *, finish=True):
        self.wait_preview()
        view = self.window.view
        start = view.mapFromScene(QPointF(*start))
        end = view.mapFromScene(QPointF(*end))
        QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(view.viewport(), end, 20)
        if finish:
            QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=end)
        return end

    def wait_local(self):
        self.wait_for(lambda: self.window._local_ocr_worker is None)

    def test_compact_results_keep_last_line_editable(self):
        window = self.window
        window.show_panel(0)
        self.wait_for(lambda: window.text_edit.isVisible() and not window.right_sidebar.animating)
        results = window.ocr_list
        self.assertTrue(results.isHidden())
        empty_height = window.text_edit.height()
        lines = [{'rect': [30, 60, 200, 80], 'text': f'OCR line {i}'} for i in range(40)]
        window.ocr_lines[0] = lines[:1]
        window.update_ocr_list()
        self.wait_for(results.isVisible)
        single_height = results.height()
        window.ocr_lines[0] = lines
        window.update_ocr_list()
        self.wait_for(lambda: results.verticalScrollBar().maximum() > 0)
        self.assertLessEqual(results.height(), single_height * 3)
        self.assertGreaterEqual(window.text_edit.height(), 156)
        self.assertGreater(empty_height, window.text_edit.height())
        results.scrollToBottom()
        last = results.item(39)
        QTest.mouseClick(results.viewport(), Qt.MouseButton.LeftButton,
                         pos=results.visualItemRect(last).center())
        self.assertEqual(window.text_edit.toPlainText(), lines[-1]['text'])

    def test_xiaomi_warms_before_drag_and_automatically_recognizes_rotated_crop(self):
        window = self.window
        window.dock.hide()
        revision = window.engine.revision
        markdown = '## OCR\n\n$\\widehat{x} = \\sum_i x_i$'
        images = []
        warming = Event()
        allow_warmup = Event()

        def warmup(_cancelled):
            warming.set()
            if not allow_warmup.wait(4):
                raise RuntimeError('Mock timed out waiting for drag')

        def recognize(image, _cancelled):
            self.assertEqual(image.parent.parent, self.session.temporary_root)
            crop = fitz.Pixmap(str(image))
            images.append((crop.width, crop.height, crop.pixel(crop.width // 2, crop.height // 2)))
            return {'text': normalize_ocr_text(f'<md>{markdown}</md>')}

        self.session.warmup_action.side_effect = warmup
        self.session.recognize_action.side_effect = recognize
        with patch.object(app, 'choose_modal') as page_choice:
            try:
                self.click('AI OCR', window.ribbon)
                self.wait_for(warming.is_set)
                self.assertFalse(window.busy)
                self.assertIsNone(window.worker)
                self.assertEqual(window.view.mode, 'region')
                self.assertFalse(window.ocr_popup.isVisible())
                end = self.drag_region(finish=False)
                self.session.recognize_action.assert_not_called()
                QTest.mouseRelease(window.view.viewport(), Qt.MouseButton.LeftButton, pos=end)
                self.assertIsNotNone(window.view.selected_region())
                self.assertTrue(window.ocr_popup.isVisible())
                self.assertIn('正在启动服务', window.ocr_popup.status_label.text())
                self.session.recognize_action.assert_not_called()
            finally:
                allow_warmup.set()
            self.wait_local()
            self.session.warmup_action.assert_called_once()
            self.session.recognize_action.assert_called_once()
            self.factory.assert_called_once()
            page_choice.assert_not_called()

        self.assertFalse(self.errors)
        self.assertFalse(window.dock.isVisible())
        self.assertEqual(len(images), 1)
        self.assertTrue(300 <= images[0][0] <= 320)
        self.assertTrue(240 <= images[0][1] <= 260)
        self.assertEqual(images[0][2], (255, 0, 0))
        self.assertEqual(list(self.session.temporary_root.iterdir()), [])
        self.assertEqual(window.ocr_popup.result_text, markdown)
        self.assertTrue(window.view.viewport().rect().contains(window.ocr_popup.geometry()))
        self.assertFalse(window.ocr_layer_btn.isEnabled())
        self.assertEqual(window.engine.revision, revision)

        self.click('复制', window.ocr_popup)
        self.assertEqual(QT.clipboard().text(), markdown)
        target = self.root / 'result.md'
        with patch.object(app.QFileDialog, 'getSaveFileName', return_value=(str(target), 'Markdown')):
            self.click('导出', window.ocr_popup)
        self.assertEqual(target.read_text(encoding='utf-8'), markdown)
        self.click('重新识别', window.ocr_popup)
        self.wait_local()
        self.assertEqual(self.session.recognize_action.call_count, 2)
        self.session.warmup_action.assert_called_once()
        window.pages.setCurrentRow(1)
        self.assertIsNone(window.view.selected_region())
        self.assertFalse(window.ocr_popup.isVisible())

    def test_latest_of_rapidly_replaced_regions_is_recognized(self):
        window = self.window
        entered = Event()
        release = Event()
        cancellations = []

        def old_result(_image, cancelled):
            entered.set()
            if not release.wait(4):
                raise RuntimeError('Mock timed out waiting for replacement')
            cancellations.append(cancelled())
            return {'text': 'STALE FIRST RESULT'}

        def recognize(image, cancelled):
            if len(self.session.requests) == 1:
                return old_result(image, cancelled)
            return {'text': 'LATEST RESULT'}
        self.session.recognize_action.side_effect = recognize
        self.click('AI OCR', window.ribbon)
        self.wait_local()
        self.drag_region()
        try:
            self.wait_for(entered.is_set)
            self.assertIn('识别', window.ocr_popup.status_label.text())
            self.drag_region((70, 205), (230, 285))
            self.drag_region((65, 300), (195, 380))
            final_region = window.view.selected_region()
            self.assertIsNotNone(final_region)
            self.assertEqual(self.session.recognize_action.call_count, 1)
            self.assertIn('正在启动服务', window.ocr_popup.status_label.text())
        finally:
            release.set()
        self.wait_local()
        self.assertEqual(cancellations, [True])
        self.assertEqual(self.session.recognize_action.call_count, 2)
        self.assertEqual(len(set(self.session.requests)), 2)
        self.session.warmup_action.assert_called_once()
        self.assertEqual(window.view.selected_region(), final_region)
        self.assertEqual(window.ocr_popup.result_text, 'LATEST RESULT')
        self.assertFalse(self.errors)

    def test_late_region_result_is_discarded_after_navigation_edit_and_cancellation(self):
        window = self.window
        for action in ('navigation', 'edit', 'cancel', 'escape', 'pan', 'settings'):
            with self.subTest(action=action):
                started = Event()
                release = Event()
                cancellations = []

                def slow_result(_image, cancelled):
                    started.set()
                    if not release.wait(4):
                        raise RuntimeError('Mock timed out waiting for user action')
                    cancellations.append(cancelled())
                    return {'text': 'STALE OCR RESULT'}

                self.session.recognize_action.side_effect = slow_result
                self.click('AI OCR', window.ribbon)
                self.wait_local()
                self.drag_region()
                try:
                    self.wait_for(started.is_set)
                    self.assertTrue(window.centralWidget().isEnabled())
                    self.assertFalse(window.busy)
                    if action == 'navigation':
                        window.pages.setCurrentRow(1)
                        self.assertEqual(window.index, 1)
                    elif action == 'edit':
                        window.edit(lambda: window.engine.add_note(window.index, (50, 50), 'new note'))
                    elif action == 'cancel':
                        self.click('取消', window.ocr_popup)
                    elif action == 'escape':
                        QTest.keyClick(window.view, Qt.Key.Key_Escape)
                        self.assertEqual(window.view.mode, 'select')
                    elif action == 'pan':
                        self.click('抓手', window.action_bar)
                    else:
                        window.set_ocr_settings(window.ocr_python, window.ocr_model_path, 1920)
                finally:
                    release.set()
                self.wait_local()
                self.assertEqual(cancellations, [True])
                self.assertEqual(window.ocr_popup.result_text, '')
                if action == 'cancel':
                    self.assertIsNotNone(window.view.selected_region())
                    self.assertIn('取消', window.ocr_popup.status_label.text())
                else:
                    self.assertIsNone(window.view.selected_region())
                    self.assertFalse(window.ocr_popup.isVisible())
        self.session.warmup_action.assert_called_once()
        self.assertFalse(self.errors)

    def test_runtime_change_cancels_old_warmup_and_prepares_new_session(self):
        window = self.window
        started = Event()
        cancelled_by_settings = []
        replacement = FakeSession(self.root / 'replacement-tmp')
        self.factory.side_effect = [self.session, replacement]

        def warmup(cancelled):
            started.set()
            deadline = monotonic() + 4
            while not cancelled() and monotonic() < deadline:
                sleep(.01)
            cancelled_by_settings.append(cancelled())

        self.session.warmup_action.side_effect = warmup
        self.click('AI OCR', window.ribbon)
        self.wait_for(started.is_set)
        self.drag_region()
        window.set_ocr_settings('other-python', 'other-model', 1920)
        self.wait_local()
        self.assertEqual(cancelled_by_settings, [True])
        self.session.recognize_action.assert_not_called()
        replacement.warmup_action.assert_called_once()
        self.shutdown.assert_called_once()
        self.assertIsNone(window.view.selected_region())
        self.assertFalse(window.ocr_popup.isVisible())
        self.drag_region()
        self.wait_local()
        replacement.recognize_action.assert_called_once()
        self.assertFalse(self.errors)

    def test_failed_local_start_opens_ocr_settings_and_preserves_explicit_retry(self):
        window = self.window
        revision = window.engine.revision
        self.session.warmup_action.side_effect = app.OCRError('未找到本机 OCR 的 Python。')
        self.click('AI OCR', window.ribbon)
        self.wait_local()
        self.drag_region()
        self.wait_local()
        self.assertIn('Python', window.ocr_popup.message_label.text())
        original_selection = window.view.selected_region()
        with patch.object(app, 'edit_ocr_config', return_value=None) as edit_config:
            self.click('AI OCR 配置', window.ocr_popup)
            edit_config.assert_called_once()
            self.assertEqual(edit_config.call_args.args, (window, window.ocr_config))
        self.assertEqual(window.view.selected_region(), original_selection)
        self.session.recognize_action.assert_not_called()
        self.session.warmup_action.side_effect = None
        self.click('重新识别', window.ocr_popup)
        self.wait_local()
        self.assertEqual(window.ocr_popup.result_text, '识别结果')
        self.assertFalse(window.ocr_popup.settings_button.isVisible())
        self.assertEqual(window.engine.revision, revision)

    def test_sidebar_starts_windows_recognition_before_adding_search_layer(self):
        window = self.window
        window.show_panel(0)
        self.assertTrue(window.windows_ocr_btn.isEnabled())
        self.assertFalse(window.ocr_layer_btn.isEnabled())
        self.assertIn('先', window.ocr_layer_btn.toolTip())
        revision = window.engine.revision
        result = {'lines': [{'text': 'SIDEBAROCR', 'rect': [120, 120, 440, 180]}]}
        with patch.object(app, 'choose_modal', return_value='page'), \
                patch.object(app, 'recognize_png', return_value=result) as recognize:
            QTest.mouseClick(window.windows_ocr_btn, Qt.MouseButton.LeftButton)
            self.wait_for(lambda: window.worker is None)
            recognize.assert_called_once()
        self.assertFalse(self.errors)
        self.assertEqual(window.engine.revision, revision)
        self.assertTrue(window.ocr_layer_btn.isEnabled())
        window.pages.setCurrentRow(1)
        self.assertFalse(window.ocr_layer_btn.isEnabled())
        self.assertTrue(window.windows_ocr_btn.isEnabled())
        window.pages.setCurrentRow(0)
        self.assertTrue(window.ocr_layer_btn.isEnabled())
        self.wait_preview()
        before = window.engine.doc[0].get_pixmap().samples
        QTest.mouseClick(window.ocr_layer_btn, Qt.MouseButton.LeftButton)
        self.assertIn('SIDEBAROCR', window.engine.extract_text(0))
        self.assertEqual(window.engine.doc[0].get_pixmap().samples, before)
        self.assertFalse(window.ocr_layer_btn.isEnabled())
        self.assertTrue(window.windows_ocr_btn.isEnabled())

    def test_windows_recognizes_all_pages_during_xiaomi_warmup(self):
        window = self.window
        warming = Event()
        allow_warmup = Event()

        def warmup(_cancelled):
            warming.set()
            if not allow_warmup.wait(4):
                raise RuntimeError('Mock timed out waiting for Windows OCR')

        self.session.warmup_action.side_effect = warmup
        self.click('AI OCR', window.ribbon.currentWidget())
        self.wait_for(warming.is_set)
        result = {'lines': [{'text': 'OCRSEARCHABLE', 'rect': [120, 120, 440, 180]}]}
        try:
            with patch.object(app, 'choose_modal', return_value='all') as prompt, \
                    patch.object(app, 'recognize_png', return_value=result) as windows:
                self.click('Windows OCR')
                self.wait_for(lambda: window.worker is None)
                self.assertEqual(windows.call_count, 2)
                self.assertEqual(prompt.call_args.args[3], [('page','仅当前页'),('all','全部页面'),('cancel','取消')])
            self.assertTrue(window.ocr_layer_btn.isEnabled())
            self.assertEqual(window.ocr_lines[0][0]['rotate'], 90)
            self.click('加入搜索层')
            self.assertIn('OCRSEARCHABLE', window.engine.extract_text(0))
            self.assertIn(1, window.ocr_lines)
            self.assertNotIn(0, window.ocr_lines)
        finally:
            allow_warmup.set()
        self.wait_local()
        self.session.recognize_action.assert_not_called()
        self.assertFalse(self.errors)

    def test_closing_window_waits_for_worker_and_session_shutdown(self):
        window = self.window
        started = Event()
        release_recognition = Event()
        shutting_down = Event()
        release_shutdown = Event()
        cancellations = []

        def recognize(_image, cancelled):
            started.set()
            if not release_recognition.wait(4):
                raise RuntimeError('Mock timed out waiting for window close')
            cancellations.append(cancelled())
            return {'text': 'STALE OCR RESULT'}

        def shutdown():
            shutting_down.set()
            if not release_shutdown.wait(4):
                raise RuntimeError('Mock timed out waiting for shutdown')

        self.session.recognize_action.side_effect = recognize
        self.shutdown.side_effect = shutdown
        self.click('AI OCR', window.ribbon)
        self.drag_region()
        try:
            self.wait_for(started.is_set)
            self.assertFalse(window.close())
            self.assertTrue(window._local_ocr_worker.isRunning())
            release_recognition.set()
            self.wait_for(shutting_down.is_set)
            self.assertTrue(window.isVisible())
            self.assertFalse(window.ocr_popup.isVisible())
        finally:
            release_recognition.set()
            release_shutdown.set()
        self.wait_for(lambda: window._local_ocr_worker is None and not window.isVisible())
        self.assertEqual(cancellations, [True])
        self.shutdown.assert_called_once()
        self.assertFalse(self.errors)

    def test_failed_session_shutdown_keeps_window_open_and_allows_retry(self):
        window = self.window
        self.shutdown.side_effect = [app.OCRError('OCR process still running'), None]
        self.click('AI OCR', window.ribbon)
        self.wait_local()
        self.assertFalse(window.close())
        self.wait_local()
        self.assertTrue(window.isVisible())
        self.assertTrue(window.centralWidget().isEnabled())
        self.assertIn('未能关闭', window.status.text())
        self.assertFalse(window.close())
        self.wait_for(lambda: not window.isVisible())
        self.assertEqual(self.shutdown.call_count, 2)
