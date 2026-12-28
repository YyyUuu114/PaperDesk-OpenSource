"""Independent integrated checks using a fake credential store and AI transport."""
import os
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import get_ident
from time import monotonic
import unittest
from unittest.mock import patch
from unittest.mock import Mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QCoreApplication, QEvent, QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit

import ai_client
from ai_client import AIError
from ai_session import PROVIDERS
import api_credentials
import app
import credential_store
from tests_ai_async_ui import FakeAiProcessService


class AICredentialWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.application = QApplication.instance() or QApplication([])
        self.ui_thread = get_ident()
        self.endpoint = PROVIDERS[0][1]
        folder = self.enterContext(TemporaryDirectory())
        settings = QSettings(str(Path(folder) / 'test.ini'), QSettings.Format.IniFormat)
        settings.setValue('config', json.dumps({'provider': self.endpoint}))
        self.enterContext(patch.object(app.MainWindow, '_ai_preferences_store', return_value=settings))
        self.vault = {provider[1]: f'fixture-key-{index}' for index, provider in enumerate(PROVIDERS)}
        self.events = []
        self.errors = []
        self.transport_error = False
        self.start_patch(credential_store, '_get_api',
                         side_effect=AssertionError('Unexpected native credential access'))
        self.start_patch(app, 'has_key', side_effect=self.vault.__contains__)
        self.load = self.start_patch(api_credentials, 'load_key', side_effect=AssertionError('Parent loaded credential'))
        # Transport no longer has aliases in app. Guard the actual client
        # functions and their shared sender in this parent process.
        self.respond = self.start_patch(ai_client, 'respond', side_effect=AssertionError('Parent called transport'))
        self.chat = self.start_patch(ai_client, 'chat', side_effect=AssertionError('Parent called transport'))
        self.post = self.start_patch(ai_client, '_post', side_effect=AssertionError('Parent sent HTTP'))
        self.start_patch(app, 'AiProcessService', new=FakeAiProcessService)
        self.child_responses = Mock(side_effect=self.send_fixture)
        self.window = app.MainWindow()
        self.window.ai_service.handler = self.child_fixture
        self.window.error = lambda error: self.errors.append(str(error))
        self.addCleanup(self.close_window)
        self.window.show_panel(1)
        preflight = self.window.preflight_ai

        def record_preflight(messages, model, output_limit, url):
            self.events.append(('preflight', url, get_ident()))
            return preflight(messages, model, output_limit, url)

        self.start_patch(self.window, 'preflight_ai', side_effect=record_preflight)

    def start_patch(self, target, name, **kwargs):
        patcher = patch.object(target, name, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def child_fixture(self, plan):
        # Model the process boundary with fixture-only keys. Real child key
        # loading/transport is covered by the worker boundary test suite.
        url = plan['url']
        self.events.append(('fake-child-key', url, bool(self.vault.get(url))))
        if not self.vault.get(url):
            raise ValueError('请先添加当前服务的密钥。')
        try:
            return self.child_responses(url, self.vault[url])
        except AIError:
            raise ValueError('模拟服务请求失败，请检查密钥和连接。') from None

    def send_fixture(self, url, key, *_args, **_kwargs):
        self.events.append(('fake-child-transport', url))
        if key != self.vault.get(url):
            raise AIError('Fixture credential did not match current endpoint state')
        if self.transport_error:
            raise AIError(f'Simulated provider rejected {key}', usage_unknown=False)
        return {'content': 'fixture response', 'usage': {'input_tokens': 20, 'output_tokens': 2}}

    def close_window(self):
        self.wait_for_worker()
        self.window.engine.dirty = False
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def wait_for_worker(self):
        deadline = monotonic() + 5
        while self.window.ai_busy and monotonic() < deadline:
            QTest.qWait(10)
        self.assertFalse(self.window.ai_busy, 'AI service did not finish')

    def test_budget_rejection_stops_all_ai_entry_points_before_credential_load(self):
        window = self.window
        window.new_file()
        window.ai_budget.setValue(0.01)
        window._ai_account(self.endpoint, 'USD').update(cost=1.0, requests=1)

        window.translate_with_ai({'text': 'gain', 'paragraph': 'gain describes the change in signal amplitude'})
        window.send_ai()
        window.test_ai_connection()
        self.wait_for_worker()

        self.assertEqual(self.events, [('preflight', self.endpoint, self.ui_thread)] * 3)
        self.assertIn('额度', window.status.text())
        self.assertEqual(window.ai_service.calls, [])
        self.load.assert_not_called()
        self.respond.assert_not_called()
        self.chat.assert_not_called()
        self.post.assert_not_called()

    def test_request_worker_loads_again_after_rotation_and_failures(self):
        window = self.window
        window.ai_budget.setValue(0)
        self.assertEqual(self.events, [])
        for run in range(2):
            self.vault[self.endpoint] = f'fixture-openai-rotation-{run}'
            window.test_ai_connection()
            self.wait_for_worker()
        self.assertEqual(self.errors, [])
        self.assertEqual(self.child_responses.call_count, 2)

        deepseek = PROVIDERS[1][1]
        window.api_provider.setCurrentIndex(1)
        self.transport_error = True
        window.test_ai_connection()
        self.wait_for_worker()
        self.assertIn('请求失败', window.status.text())
        self.assertFalse(self.vault[deepseek] in window.status.text(), 'Credential appeared in provider error')
        self.assertIsNone(window._ai_request_context)
        self.assertIsNone(window._ai_pending_billing)

        del self.vault[deepseek]
        window.test_ai_connection()
        self.wait_for_worker()
        self.assertEqual(self.errors, [])
        self.assertEqual(self.child_responses.call_count, 3)
        self.assertIn('添加当前服务', window.status.text())
        self.load.assert_not_called()
        self.respond.assert_not_called()
        self.chat.assert_not_called()
        self.post.assert_not_called()

        expected = [(self.endpoint, True), (self.endpoint, True), (deepseek, True), (deepseek, False)]
        offset = 0
        for url, sent in expected:
            with self.subTest(url=url, sent=sent, offset=offset):
                preflight, lookup = self.events[offset:offset + 2]
                self.assertEqual(preflight, ('preflight', url, self.ui_thread))
                self.assertEqual(lookup, ('fake-child-key', url, sent))
                if sent:
                    self.assertEqual(self.events[offset + 2], ('fake-child-transport', url))
                offset += 3 if sent else 2
        self.assertEqual(len(self.events), offset)
        self.assertFalse(hasattr(window, 'api_key'))
        visible_state = repr(window.ai_accounts) + window.chat_view.toPlainText()
        visible_state += '\n'.join(widget.text() for widget in window.findChildren(QLineEdit))
        for key in self.vault.values():
            self.assertFalse(key in visible_state, 'Credential unexpectedly retained by the main window')
            self.assertNotIn(key, repr(window.ai_service.calls), 'Credential entered parent request plan')
