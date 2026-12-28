"""Qt waiting/cancellation tests with gated fake services, no network or model."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
from threading import Event, current_thread, main_thread
from time import monotonic, sleep
from unittest.mock import patch
import unittest
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import app
import api_credentials
import credential_store
from tests_ai_async_ui import FakeAiProcessService
from tests_ocr_ui import FakeSession
from wait_indicators import WaitIndicator

QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)
QA = Path(__file__).resolve().parents[1] / '.build/qa/wait_indicators'


class WaitIndicatorTests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        for font in ('msyh.ttc', 'msyhbd.ttc', 'segoeui.ttf'):
            QFontDatabase.addApplicationFont('C:/Windows/Fonts/' + font)
        QT.setStyleSheet(app.STYLE)
        self.enterContext(patch.object(app, 'AiProcessService', FakeAiProcessService))
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.secret = self.enterContext(patch.object(api_credentials, 'with_saved_api_key',
                                                   side_effect=AssertionError('no credentials')))
        self.vault = self.enterContext(patch.object(credential_store, '_get_api',
                                                  side_effect=AssertionError('no vault')))
        self.enterContext(patch.object(app, 'shutdown_local'))
        self.session = FakeSession(QA / 'ocr-temp')
        self.enterContext(patch.object(app, 'get_session', return_value=self.session))
        self.w = app.MainWindow()
        self.errors = []
        self.w.error = self.errors.append
        self.w.ai_service.auto_prepare = False
        self.w.ai_service.auto_result = False
        self.w.resize(1080, 700)
        self.w.show()
        self.w.engine.new()
        self.w.engine.doc.new_page()
        self.w.refresh()
        self.wait(lambda: self.w.view.render_count > 0)
        self.gates = []

    def tearDown(self):
        for gate in self.gates:
            gate.set()
        if self.w.worker:
            self.w.worker.cancelled = True
        if self.w._local_ocr_worker:
            self.w._local_ocr_worker.cancelled = True
        self.wait(lambda: self.w.worker is None and self.w._local_ocr_worker is None)
        self.w.engine.dirty = False
        self.w.close()
        self.wait(lambda: not self.w.isVisible())
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.secret.assert_not_called()
        self.vault.assert_not_called()

    def wait(self, predicate):
        deadline = monotonic() + 6
        while not predicate():
            self.assertLess(monotonic(), deadline, 'Qt service did not settle')
            QTest.qWait(10)

    def gate(self):
        entered, release = Event(), Event()
        self.gates.append(release)
        def block(*_, **_kwargs):
            entered.set()
            if not release.wait(5):
                raise RuntimeError('test gate timeout')
            return {'text': 'Recognized fixture', 'lines': []}
        return entered, release, block

    def drag(self):
        view = self.w.view
        start = view.mapFromScene(QPointF(90, 100))
        end = view.mapFromScene(QPointF(230, 200))
        QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(view.viewport(), end, 20)
        QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=end)

    def assert_animating(self, indicator):
        self.assertTrue(indicator.running)
        self.assertTrue(indicator.timer.isActive())
        before = indicator.grab().toImage()
        angle = indicator.angle
        self.wait(lambda: indicator.angle != angle)
        self.assertNotEqual(before, indicator.grab().toImage())

    def test_ai_phase_clock_cancel_and_narrow_sidebar(self):
        w = self.w
        w.show_panel(1)
        w.resizeDocks([w.dock], [290], Qt.Orientation.Horizontal)
        QT.processEvents()
        chrome_height = w.top_chrome.height()
        ribbon_height = w.ribbon.height()
        w.send_ai()
        self.assert_animating(w.ai_progress_label)
        started = w.ai_progress_label.started
        w.ai_service.prepare()
        self.assertEqual(w.ai_progress_label.started, started)
        self.assertIn('等待模型响应', w.ai_progress_label.text())
        self.assertIn('第 1 页', w.ai_progress_label.text())
        self.assertEqual(w.ai_panel_scroll.horizontalScrollBar().maximum(), 0)
        for control in (w.ai_progress_label, w.ai_cancel_button):
            self.assertTrue(control.isVisible())
            self.assertEqual(control.visibleRegion().boundingRect().height(), control.height())
        self.assertEqual(w.top_chrome.height(), chrome_height)
        self.assertLessEqual(chrome_height, 150)
        self.assertEqual(w.header_bar.height(), 34)
        self.assertEqual(w.ribbon.height(), ribbon_height)
        with patch.object(w.ai_service, 'cancel', return_value=True):
            QTest.mouseClick(w.ai_cancel_button, Qt.MouseButton.LeftButton)
        self.assertIn('正在取消', w.ai_progress_label.text())
        self.assert_animating(w.ai_progress_label)
        self.assertTrue(w.center.isEnabled())
        w.ai_service.finish(status='cancelled', usage_unknown=True)
        self.assertFalse(w.ai_progress_label.timer.isActive())
        self.assertFalse(w.ai_progress_label.running)

    def test_translation_pending_phase_result_error_and_close(self):
        w = self.w
        w.translate_with_ai({'text': 'voltage', 'paragraph': 'A voltage across the circuit.'})
        popup = w._translation_popup
        self.assert_animating(popup.wait_indicator)
        self.assertEqual(popup.wait_indicator.started, w._ai_active['started'])
        w.ai_service.prepare()
        self.assertIn('等待模型响应', popup.wait_indicator.text())
        w.ai_service.finish(status='error', error='fixture failure')
        self.assertFalse(popup.wait_indicator.timer.isActive())
        self.assertFalse(popup.wait_indicator.running)
        popup.show_pending('retry')
        popup.set_result({'basic': '电压', 'context': '电势差'})
        self.assertFalse(popup.wait_indicator.running)
        popup.show_pending('close')
        popup.close()
        self.assertFalse(popup.wait_indicator.timer.isActive())

    def test_prewarm_cancel_is_visible_until_worker_finishes(self):
        entered, release, block = self.gate()
        self.session.warmup_action.side_effect = block
        self.w.set_base_mode('region')
        self.wait(entered.is_set)
        self.assertIn('正在启动服务', self.w.ocr_warm_indicator.text())
        self.assert_animating(self.w.ocr_warm_indicator)
        self.assertLess(self.w.ocr_warm_indicator.geometry().right(), self.w.ocr_warm_cancel.x())
        self.assertLess(self.w.ocr_warm_cancel.geometry().right(), self.w.statusBar().width())
        QTest.mouseClick(self.w.ocr_warm_cancel, Qt.MouseButton.LeftButton)
        self.assertIn('正在取消', self.w.ocr_warm_indicator.text())
        self.assertIsNotNone(self.w._local_ocr_worker)
        self.assert_animating(self.w.ocr_warm_indicator)
        self.assertTrue(self.w.center.isEnabled())
        release.set()
        self.wait(lambda: self.w._local_ocr_worker is None)
        self.assertFalse(self.w.ocr_warm_indicator.running)
        self.assertFalse(self.w.ocr_warm_indicator.timer.isActive())

    def test_region_clock_spans_startup_recognition_and_cancel(self):
        warming, warm_release, warm = self.gate()
        recognizing, result_release, result = self.gate()
        self.session.warmup_action.side_effect = warm
        self.session.recognize_action.side_effect = result
        self.w.set_base_mode('region')
        self.wait(warming.is_set)
        started = self.w.ocr_warm_indicator.started
        self.drag()
        popup = self.w.ocr_popup
        self.assertEqual(popup.wait_indicator.started, started)
        self.assertIn('正在启动服务', popup.wait_indicator.text())
        self.assert_animating(popup.wait_indicator)
        warm_release.set()
        self.wait(recognizing.is_set)
        self.wait(lambda: popup._state == 'recognizing')
        self.assertEqual(popup.wait_indicator.started, started)
        self.assertFalse(self.w.ocr_warm_indicator.running)
        QTest.mouseClick(popup.cancel_button, Qt.MouseButton.LeftButton)
        self.assertEqual(popup._state, 'cancelling')
        self.assert_animating(popup.wait_indicator)
        result_release.set()
        self.wait(lambda: self.w._local_ocr_worker is None)
        self.assertEqual(popup._state, 'cancelled')
        self.assertEqual(popup.result_text, '')
        self.assertFalse(popup.wait_indicator.running)
        self.assertFalse(self.w.ocr_warm_indicator.running)

    def test_cancel_waits_for_atomic_startup_cleanup_off_gui_thread(self):
        loading = Event()
        cleanup_entered, cleanup_release, cleanup_block = self.gate()
        calls = []

        def warming(*, cancelled):
            self.session.state = 'loading'
            loading.set()
            while not cancelled():
                sleep(.01)
            raise app.OCRError('已取消等待')

        def cleanup():
            calls.append(current_thread() is main_thread())
            cleanup_block()
            self.session.state = 'idle'
            return True

        with patch.object(self.session, 'warmup', side_effect=warming), \
                patch.object(self.session, 'cancel_warmup', side_effect=cleanup):
            self.w.set_base_mode('region')
            self.wait(loading.is_set)
            QTest.mouseClick(self.w.ocr_warm_cancel, Qt.MouseButton.LeftButton)
            self.wait(cleanup_entered.is_set)
            self.assertEqual(calls, [False])
            self.assertEqual(self.session.state, 'loading')
            self.assertIn('正在取消', self.w.ocr_warm_indicator.text())
            self.assert_animating(self.w.ocr_warm_indicator)
            cleanup_release.set()
            self.wait(lambda: self.w._local_ocr_worker is None)
            self.assertEqual(self.session.state, 'idle')
            self.assertFalse(self.w.ocr_warm_indicator.running)

    def test_windows_cancel_does_not_hide_or_fabricate_completion(self):
        entered, release, block = self.gate()
        with patch.object(app, 'choose_modal', return_value='all'), \
                patch.object(app, 'recognize_png', side_effect=block):
            self.w.start_ocr()
            self.wait(entered.is_set)
            dialog = self.w.progress_dialog
            self.assertEqual(dialog.value(), 0)
            self.assertEqual(dialog.maximum(), 2)
            self.assert_animating(dialog.indicator)
            QTest.mouseClick(dialog.cancel_button, Qt.MouseButton.LeftButton)
            self.assertTrue(dialog.isVisible())
            self.assertEqual(dialog.value(), 0)
            self.assertIn('正在取消', dialog.indicator.text())
            self.assert_animating(dialog.indicator)
            self.assertTrue(self.w.worker.cancelled)
            self.assertTrue(self.w.center.isEnabled())
            QTest.keyClick(dialog, Qt.Key.Key_Escape)
            self.assertTrue(dialog.isVisible())
            release.set()
            self.wait(lambda: self.w.worker is None)
            self.assertIsNone(self.w.progress_dialog)
            self.assertIn('识别已取消', self.w.status.text())

    def test_indicator_elapsed_hidden_and_terminal_lifecycle(self):
        indicator = WaitIndicator(self.w)
        indicator.resize(260, 30)
        indicator.start('正在启动服务', started=monotonic() - 3)
        self.assertGreaterEqual(indicator.elapsed_seconds, 3)
        started = indicator.started
        indicator.start('正在识别')
        self.assertEqual(indicator.started, started)
        self.assert_animating(indicator)
        indicator.hide()
        self.assertFalse(indicator.timer.isActive())
        indicator.show()
        self.assertTrue(indicator.timer.isActive())
        indicator.stop()
        self.assertFalse(indicator.timer.isActive())
        indicator.start('新的请求', restart=True)
        self.assertGreater(indicator.started, started)
        indicator.stop()


if __name__ == '__main__':
    unittest.main()
