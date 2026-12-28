"""AI GUI lifecycle tests with an in-memory service and no credentials/network."""
import ctypes
import os
if os.name == 'nt':
    ctypes.windll.kernel32.SetErrorMode(0x8003)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from PySide6.QtCore import QObject, QSettings, QTimer, Signal, QPoint, QRect, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import app as application
import api_credentials
import credential_store

QT = QApplication.instance() or QApplication([])
IMAGE = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aSL8AAAAASUVORK5CYII='


class FakeAiProcessService(QObject):
    prepared = Signal(int, object)
    settled = Signal(int, object)
    stateChanged = Signal(int, str)

    def __init__(self, parent=None, **kwargs):
        super().__init__(parent)
        self.serial = 0
        self.current_request_id = None
        self.plan = None
        self.calls = []
        self.auto_prepare = True
        self.auto_result = True
        self.handler = lambda plan: {'content': 'ANSWER', 'usage': {'input_tokens': 1, 'output_tokens': 1}}
        self.submitted = False
        self.closed = False
        self.lease = None

    @property
    def busy(self):
        return self.current_request_id is not None

    def start(self, plan, *, source_lease=None):
        self.serial += 1
        self.current_request_id = self.serial
        self.plan = plan
        self.lease = source_lease
        self.submitted = False
        if self.auto_prepare:
            request_id = self.serial
            QTimer.singleShot(0, lambda: self.prepare(request_id))
        return self.serial

    def prepare(self, request_id=None):
        request_id = self.current_request_id if request_id is None else request_id
        if request_id != self.current_request_id:
            return
        if self.lease:
            self.lease.close()
            self.lease = None
        self.prepared.emit(request_id, {'image_data_url': IMAGE if self.plan['source'] else None,
                                        'page': self.plan['page']})

    def grant(self, request_id):
        if request_id != self.current_request_id:
            return False
        self.submitted = True
        self.calls.append(deepcopy(self.plan))
        self.stateChanged.emit(request_id, 'requesting')
        if self.auto_result:
            QTimer.singleShot(0, lambda: self.respond(request_id))
        return True

    def respond(self, request_id):
        if request_id != self.current_request_id:
            return
        try:
            result = self.handler(self.plan)
        except Exception as error:
            self.finish(status='error', error=str(error), usage_unknown=False)
        else:
            self.finish(status='ok', result=result)

    def finish(self, *, status, result=None, error='', usage_unknown=False, error_code=''):
        request_id, self.current_request_id = self.current_request_id, None
        if self.lease:
            self.lease.close()
            self.lease = None
        self.settled.emit(request_id, dict(status=status, result=result, error=error,
                                         usage_unknown=usage_unknown, may_have_billed=self.submitted,
                                         error_code=error_code))

    def cancel(self, request_id=None, reason='user'):
        if self.current_request_id is None:
            return False
        self.finish(status='cancelled', error=reason, usage_unknown=self.submitted)
        return True

    def shutdown(self, total_ms=1500):
        self.closed = True
        self.cancel(reason='shutdown')
        return True

    def resume(self):
        self.closed = False
        return True


class AsyncAiUiTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        settings = QSettings(str(Path(folder) / 'ai.ini'), QSettings.Format.IniFormat)
        self.enterContext(patch.object(application.MainWindow, '_ai_preferences_store', return_value=settings))
        self.enterContext(patch.object(application, 'AiProcessService', FakeAiProcessService))
        self.enterContext(patch.object(application, 'has_key', return_value=False))
        self.secret = self.enterContext(patch.object(api_credentials, 'with_saved_api_key',
                                                   side_effect=AssertionError('parent key access')))
        self.vault = self.enterContext(patch.object(credential_store, '_get_api',
                                                  side_effect=AssertionError('parent vault access')))
        self.window = application.MainWindow()
        self.service = self.window.ai_service
        self.service.auto_prepare = False
        self.service.auto_result = False
        self.window.engine.new()
        self.window.engine.doc.new_page()
        self.window.engine.dirty = True
        self.window.refresh()

    def tearDown(self):
        self.window.engine.dirty = False
        self.window.close()
        self.window.deleteLater()
        QTest.qWait(5)
        self.secret.assert_not_called()
        self.vault.assert_not_called()

    def test_preparation_heartbeat_navigation_snapshot_and_cancel(self):
        window = self.window
        beats = []
        timer = QTimer()
        timer.timeout.connect(lambda: beats.append(1))
        timer.start(10)
        with patch.object(window.engine, 'render', side_effect=AssertionError('GUI render')):
            window.send_ai()
        self.assertTrue(window.ai_busy)
        self.assertFalse(window.busy)
        self.assertTrue(window.centralWidget().isEnabled())
        self.assertTrue(window.top_chrome.isEnabled())
        self.assertEqual(self.service.plan['page'], 0)
        self.assertIsNotNone(self.service.lease)
        window.goto_page(1)
        QTest.qWait(100)
        timer.stop()
        self.assertGreaterEqual(len(beats), 5)
        self.assertEqual(window.index, 1)
        self.assertIn('第 1 页', window.ai_progress_label.text())
        window.cancel_ai()
        self.assertFalse(window.ai_busy)
        self.assertFalse(window.ai_ledger[next(iter(window.ai_ledger))]['unknown'])
        self.assertIsNone(self.service.lease)
        self.secret.assert_not_called()

    def test_submitted_timeout_billing_and_draft_preservation(self):
        window = self.window
        window.ai_prompt.setPlainText('Keep this draft')
        window.send_ai()
        self.service.prepare()
        self.assertTrue(self.service.submitted)
        self.service.finish(status='timeout', error='timeout', usage_unknown=True)
        self.assertFalse(window.ai_busy)
        self.assertEqual(window.ai_prompt.toPlainText(), 'Keep this draft')
        self.assertFalse(window.reading_session.turns)
        self.assertTrue(next(iter(window.ai_ledger.values()))['unknown'])

    def test_original_page_result_and_image_cache_prefix(self):
        window = self.window
        window.send_ai()
        self.service.prepare()
        window.goto_page(1)
        self.service.finish(status='ok', result={'content': 'PAGE ONE', 'usage': {'input_tokens': 1, 'output_tokens': 1}})
        self.assertIn('第 1 页解释', window.chat_view.toPlainText())
        self.assertIn('PAGE ONE', window.chat_view.toPlainText())
        window.goto_page(0)
        window.send_ai()
        self.assertIsNone(self.service.plan['source'])
        self.assertEqual(self.service.plan['messages'][0]['content'], application.READING_SYSTEM)
        self.assertIn(IMAGE, str(self.service.plan['messages']))

    def test_revision_invalidates_and_late_completion_cannot_pollute_history(self):
        window = self.window
        window.send_ai()
        old_id = self.service.current_request_id
        self.service.prepare()
        window.engine.revision += 1
        window.sync_render_document()
        self.assertFalse(window.ai_busy)
        self.service.settled.emit(old_id, dict(status='ok', result={'content': 'LATE'}, usage_unknown=False))
        self.assertFalse(window.reading_session.turns)
        self.assertNotIn('LATE', window.chat_view.toPlainText())
        self.assertTrue(next(iter(window.ai_ledger.values()))['unknown'])

    def test_model_change_and_clear_cancel_before_grant_without_fee(self):
        window = self.window
        window.send_ai()
        window.api_model.setCurrentIndex(1)
        self.assertFalse(window.ai_busy)
        self.assertFalse(any(a['unknown'] or a['requests'] for a in window.ai_ledger.values()))
        window.translate_with_ai({'text': 'voltage', 'paragraph': 'paragraph'})
        window.clear_chat()
        self.assertFalse(window.ai_busy)
        self.assertFalse(self.service.submitted)

    def test_model_change_cancels_ai_while_other_worker_locks_document(self):
        window = self.window
        window.send_ai()
        window.busy = True
        window.api_model.setCurrentIndex(1)
        self.assertFalse(window.ai_busy)
        self.assertFalse(window.reading_session.turns)
        window.busy = False

    def test_prepared_rechecks_budget_before_network_grant(self):
        window = self.window
        window.send_ai()
        account = next(iter(window.ai_ledger.values()))
        account['unknown'] = True
        self.service.prepare()
        self.assertFalse(window.ai_busy)
        self.assertFalse(self.service.submitted)
        self.assertIn('额度', window.status.text())

    def test_translation_close_cancels_and_window_close_shuts_down(self):
        window = self.window
        window.translate_with_ai({'text': 'voltage', 'paragraph': 'paragraph'})
        window._translation_popup.close()
        self.assertFalse(window.ai_busy)
        window.send_ai()
        window.engine.dirty = False
        self.assertTrue(window.close())
        self.assertTrue(self.service.closed)
        self.assertFalse(window.ai_busy)

    def test_component_failure_is_inline_and_releases_snapshot_lease(self):
        window = self.window
        window.integrity = SimpleNamespace(check=lambda feature: SimpleNamespace(
            ok=False, message=lambda: 'AI component missing'))
        with patch.object(window, 'error', side_effect=AssertionError('modal error')):
            window.send_ai()
        self.assertIn('AI component missing', window.status.text())
        self.assertIsNone(self.service.plan)
        self.assertFalse(window.ai_busy)

    def test_terminal_failure_cleans_popup_before_later_worker_error(self):
        window = self.window
        window.translate_with_ai({'text': 'voltage', 'paragraph': 'paragraph'})
        self.service.prepare()
        self.service.finish(status='error', error='fixture', usage_unknown=False)
        self.assertIsNone(window._translation_popup)
        with patch.object(window, 'error') as error:
            window.worker_error('OCR failure')
        error.assert_called_once_with('OCR failure')

    def test_missing_translation_key_opens_existing_connection_settings(self):
        window = self.window
        window.translate_with_ai({'text': 'voltage'})
        popup = window._translation_popup
        self.service.prepare()
        self.assertFalse(popup.settings_button.isVisible())
        self.service.finish(status='error', error='请先添加当前服务的 API 密钥。',
                            error_code='missing_api_key')
        self.assertTrue(popup.settings_button.isVisible())
        QTest.mouseClick(popup.settings_button, Qt.MouseButton.LeftButton)
        self.assertFalse(window.connection_scroll.isHidden())
        self.assertTrue(window.ai_settings_button.isChecked())
        self.assertEqual(window.panel.currentIndex(), 1)
        self.assertIsNone(self.service.current_request_id)
        self.assertFalse(window.ai_busy)

    def test_result_formatting_exception_is_inline_and_unlocks_request(self):
        window = self.window
        window.send_ai()
        self.service.prepare()
        with patch.object(application, 'format_page_explanation', side_effect=ValueError('fixture')):
            self.service.finish(status='ok', result={'content': 'ANSWER', 'usage': {'input_tokens': 1, 'output_tokens': 1}})
        self.assertFalse(window.ai_busy)
        self.assertIsNone(window._ai_active)
        self.assertFalse(window.reading_session.turns)
        self.assertIn('处理失败', window.status.text())
        self.assertEqual(next(iter(window.ai_ledger.values()))['requests'], 1)

    def test_billing_exception_retains_unknown_cost_guard(self):
        window = self.window
        window.send_ai()
        self.service.prepare()
        with patch.object(window, 'record_ai_usage', side_effect=ValueError('fixture')):
            self.service.finish(status='ok', result={'content': 'ANSWER', 'usage': {}})
        self.assertFalse(window.ai_busy)
        self.assertTrue(next(iter(window.ai_ledger.values()))['unknown'])
        self.assertIn('处理失败', window.status.text())

    def test_shutdown_retains_window_until_process_exit(self):
        window = self.window
        window.show()
        window.engine.dirty = False
        with patch.object(self.service, 'shutdown', side_effect=[False, True]) as shutdown:
            self.assertFalse(window.close())
            self.assertTrue(window.isVisible())
            self.assertTrue(window._ai_closing)
            QTest.qWait(150)
            self.assertFalse(window.isVisible())
            self.assertFalse(window._ai_closing)
            self.assertEqual([call.kwargs['total_ms'] for call in shutdown.call_args_list], [250, 0])

    def test_new_inline_draft_stops_pending_automatic_close(self):
        window = self.window
        window.show()
        # This scenario starts editing a displayed page while shutdown waits.
        # A pending first frame correctly rejects canvas editing instead.
        deadline = monotonic() + 15
        while (window.view.page_transition_pending or window.view.render_count == 0
               or window.view.page_rect.isEmpty()):
            self.assertLess(monotonic(), deadline, 'Preview did not become editable')
            QTest.qWait(10)
        window.engine.dirty = False
        revision = window.engine.revision
        with patch.object(self.service, 'shutdown', side_effect=[False, True]) as shutdown:
            with patch.object(window, 'unsaved', wraps=window.unsaved) as unsaved:
                self.assertFalse(window.close())
                window.mode('text')
                window.draw_region((40, 150, 350, 240))
                window.view.inline_editor.setPlainText('New uncommitted inline draft')
                self.assertEqual(window.engine.revision, revision)
                QTest.qWait(160)
                self.assertTrue(window.isVisible())
                self.assertTrue(window.view.has_inline)
                self.assertEqual(window.view.inline_text(), 'New uncommitted inline draft')
                self.assertFalse(window._ai_close_retry.isActive())
                self.assertFalse(window._ai_close_approved)
                self.assertEqual(shutdown.call_count, 1)
                self.assertEqual(unsaved.call_count, 1)
                window.cancel_inline()
                self.assertTrue(window.close())
                self.assertEqual(unsaved.call_count, 2)

    def test_sidebar_draft_change_stops_pending_automatic_close(self):
        window = self.window
        window.show()
        window.engine.dirty = False
        window.mark_selection(dict(kind='newtext', rect=[40, 150, 350, 240], text='Original', label='fixture'))
        revision = window.engine.revision
        with patch.object(self.service, 'shutdown', side_effect=[False, True]) as shutdown:
            with patch.object(window, 'unsaved', wraps=window.unsaved) as unsaved:
                self.assertFalse(window.close())
                window.text_edit.setPlainText('Changed unapplied sidebar draft')
                self.assertEqual(window.engine.revision, revision)
                QTest.qWait(160)
                self.assertTrue(window.isVisible())
                self.assertEqual(window.text_edit.toPlainText(), 'Changed unapplied sidebar draft')
                self.assertFalse(window._ai_close_retry.isActive())
                self.assertFalse(window._ai_close_approved)
                self.assertEqual(shutdown.call_count, 1)
                self.assertEqual(unsaved.call_count, 1)
                window.text_edit.setPlainText('Original')
                self.assertTrue(window.close())
                self.assertEqual(unsaved.call_count, 2)

    def test_start_failure_keeps_ui_available_without_billing(self):
        with patch.object(self.service, 'start', side_effect=RuntimeError('cannot launch')):
            self.window.send_ai()
        self.assertFalse(self.window.ai_busy)
        self.assertEqual(self.window.status.text(), 'cannot launch')
        self.assertTrue(self.window.send_btn.isEnabled())
        self.assertFalse(any(a['requests'] for a in self.window.ai_ledger.values()))

    def test_clean_source_fingerprint_is_json_serializable(self):
        import json
        window = self.window
        folder = Path('.build/qa/ai_async_ui')
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / 'clean.pdf'
        window.engine.save(str(path.resolve()))
        window._render_revision = None
        window.sync_render_document()
        window.send_ai()
        source = self.service.plan['source']
        json.dumps(source)
        self.assertEqual(len(source['expected_fingerprint'][4]), 64)
        self.assertIsNone(self.service.lease)

    def test_active_cancel_and_status_fit_narrow_sidebar_and_keyboard_works(self):
        window = self.window
        for filename in ('msyh.ttc', 'msyhbd.ttc', 'segoeui.ttf'):
            QFontDatabase.addApplicationFont(str(Path('C:/Windows/Fonts') / filename))
        window.setStyleSheet(application.STYLE)
        window.resize(1280, 700)
        window.show()
        window.show_panel(1)
        window.resizeDocks([window.dock], [290], Qt.Orientation.Horizontal)
        window.ai_prompt.setPlainText('Keep the question while zooming')
        QTest.mouseClick(window.send_btn, Qt.MouseButton.LeftButton)
        self.assertTrue(window.ai_busy)
        revision = window.engine.revision
        window.view.zoom(1.25)
        QTest.qWait(50)
        viewport = window.ai_panel_scroll.viewport()
        for control in (window.ai_cancel_button, window.ai_progress_label, window.ai_prompt):
            rect = QRect(control.mapTo(viewport, QPoint()), control.size())
            self.assertTrue(viewport.rect().contains(rect), str(rect))
        self.assertEqual(window.engine.revision, revision)
        self.assertEqual(window.ai_prompt.toPlainText(), '')
        window.ai_cancel_button.setFocus()
        QTest.keyClick(window.ai_cancel_button, Qt.Key.Key_Space)
        self.assertFalse(window.ai_busy)
        self.assertEqual(window.ai_prompt.toPlainText(), 'Keep the question while zooming')
        self.assertTrue(window.send_btn.isEnabled())


if __name__ == '__main__':
    unittest.main()
