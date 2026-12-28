"""Validation uses unsaved settings and never tests with a user's document or key."""
from __future__ import annotations

import base64
from dataclasses import replace
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

import pymupdf as fitz
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from ai_ocr import AIOCRConfig, DEEPSEEK_URL, OPENAI_URL, OUTPUT_TOKENS
from ai_ocr_controller import AIOCRController
from ai_ocr_ui import AIOCRConfigDialog
from ai_ocr_worker import run
from ocr import OCRError
from ocr_validation import OCRValidation, ValidationResult
from tests_ai_ocr import chat, responses
from tests_ai_ocr_controller import TestProcess


def wait_for(predicate, seconds=5):
    deadline = monotonic() + seconds
    while not predicate():
        if monotonic() >= deadline:
            raise AssertionError('Validation did not reach the expected state')
        QTest.qWait(10)


class ProbeWorkerTests(unittest.TestCase):
    def run_probe(self, model, url, post, *, challenge='003721', grant=True, extra=None):
        plan = dict(model=model, url=url, task='validation', input=dict(kind='validation', challenge=challenge))
        plan['input'].update(extra or {})
        frames = [dict(type='prepare', request_id=21, plan=plan)]
        if grant:
            frames.append(dict(type='grant', request_id=21, timeout_seconds=2))
        incoming, outgoing = io.BytesIO('\n'.join(map(json.dumps, frames)).encode() + b'\n'), io.BytesIO()
        credentials = Mock(side_effect=lambda endpoint, send: send('fixture-key-only'))
        code = run(incoming, outgoing, credential_runner=credentials, post=post)
        replies = [json.loads(line) for line in outgoing.getvalue().splitlines()]
        self.assertNotIn(b'fixture-key-only', outgoing.getvalue())
        self.assertNotIn(challenge.encode(), outgoing.getvalue())
        return code, replies, credentials

    def test_each_provider_only_gets_a_small_synthetic_image_and_structured_request(self):
        for model, url, reply in [('gpt-6.1-terra', OPENAI_URL, responses('{"t":"003721"}')),
                                  ('deepseek-flash', DEEPSEEK_URL, chat('{"t":"003721"}'))]:
            with self.subTest(model=model):
                post = Mock(return_value=reply)
                code, replies, credentials = self.run_probe(model, url, post)
                self.assertEqual(code, 0)
                credentials.assert_called_once()
                post.assert_called_once()
                result = replies[-1]['result']
                self.assertEqual(result['text'], 'ok')
                self.assertEqual(result['usage'], reply['usage'])
                _, _, route, payload, _ = post.call_args.args
                self.assertNotIn('003721', str(payload))
                if url == OPENAI_URL:
                    self.assertEqual(route, '/responses')
                    self.assertTrue(payload['text']['format']['strict'])
                    self.assertEqual(payload['max_output_tokens'], OUTPUT_TOKENS['validation'])
                    image_url = payload['input'][0]['content'][1]['image_url']
                else:
                    self.assertEqual(route, '/chat/completions')
                    self.assertEqual(payload['response_format'], {'type': 'json_object'})
                    self.assertEqual(payload['max_tokens'], OUTPUT_TOKENS['validation'])
                    image_url = payload['messages'][1]['content'][0]['image_url']['url']
                image = fitz.Pixmap(base64.b64decode(image_url.partition(',')[2]))
                self.assertEqual((image.width, image.height, image.n), (240, 96, 3))
                self.assertIn(0, image.samples)
                self.assertIn(255, image.samples)

    def test_wrong_digits_or_invalid_json_fails_without_discarding_usage(self):
        for text, error in [('{"t":"123456"}', 'mismatch'), ('003721', 'invalid'),
                            ('{"t":"003721", "extra":1}', 'invalid')]:
            with self.subTest(text=text):
                reply = chat(text)
                _, replies, _ = self.run_probe('deepseek-flash', DEEPSEEK_URL, Mock(return_value=reply))
                result = replies[-1]['result']
                self.assertEqual(result['ocr_error'], error)
                self.assertNotIn('text', result)
                self.assertEqual(result['usage'], reply['usage'])

    def test_no_credentials_before_matching_grant_or_with_file_input(self):
        for options in [dict(grant=False), dict(extra={'path': 'D:/not-a-validation-image.png'}),
                        dict(challenge='not-digits')]:
            post = Mock()
            code, replies, credentials = self.run_probe('deepseek-flash', DEEPSEEK_URL, post, **options)
            self.assertEqual(code, 1)
            self.assertFalse(replies[-1]['usage_unknown'])
            credentials.assert_not_called()
            post.assert_not_called()


class _HeldValidation(QObject):
    settled = Signal(object)

    def __init__(self):
        super().__init__()
        self.busy = False
        self.configs = []
        self.cancel = Mock(return_value=True)

    def start(self, config):
        self.configs.append(config)
        self.busy = True

    def finish(self, result):
        self.busy = False
        self.settled.emit(result)


class ValidationDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_dialog(self, validation, config=None):
        dialog = AIOCRConfigDialog(None, config or AIOCRConfig(), validator=validation)
        self.addCleanup(dialog.deleteLater)
        dialog.show()
        return dialog

    def test_click_checks_current_unsaved_values_edits_revoke_late_success_and_keep_fee(self):
        validation = _HeldValidation()
        dialog = self.make_dialog(validation)
        dialog.backend.setCurrentIndex(dialog.backend.findData('cloud'))
        dialog.model.setCurrentIndex(dialog.model.findData('deepseek-flash'))
        dialog.budget.setValue(3.)
        QTest.mouseClick(dialog.validation_button, Qt.MouseButton.LeftButton)
        self.assertEqual((validation.configs[0].backend, validation.configs[0].model,
                          validation.configs[0].budget), ('cloud', 'deepseek-flash', 3.))
        self.assertIsNone(dialog.config)
        self.assertEqual(dialog.validation_button.text(), '取消验证')
        self.assertTrue(dialog.validation_wait.timer.isActive())
        self.assertIn('正在验证云端模型', dialog.validation_wait.text())
        dialog.model.setCurrentIndex(dialog.model.findData('gpt-6.1-sol'))
        validation.cancel.assert_called_once()
        self.assertIn('正在取消验证', dialog.validation_wait.text())
        validation.finish(ValidationResult('ok', '云端模型识别成功。', '本次估算 0.001 CNY'))
        self.assertNotIn('成功', dialog.validation_status.text())
        self.assertIn('重新验证', dialog.validation_status.text())
        self.assertIn('0.001 CNY', dialog.validation_status.text())
        self.assertFalse(dialog.validation_wait.timer.isActive())
        self.assertEqual(dialog.validation_button.text(), '验证配置')
        QTest.mouseClick(dialog.validation_button, Qt.MouseButton.LeftButton)
        validation.finish(ValidationResult('ok', '云端模型识别成功。'))
        self.assertIn('成功', dialog.validation_status.text())
        dialog.image_edge.setValue(1680)
        self.assertNotIn('成功', dialog.validation_status.text())
        self.assertIsNone(dialog.config)

    def test_close_escape_and_save_wait_for_cancellation(self):
        for how in ('close', 'esc', 'save'):
            with self.subTest(how=how):
                validation = _HeldValidation()
                dialog = self.make_dialog(validation)
                dialog.validation_button.click()
                if how == 'close':
                    dialog.close()
                elif how == 'esc':
                    QTest.keyClick(dialog, Qt.Key.Key_Escape)
                else:
                    buttons = dialog.findChild(QDialogButtonBox)
                    QTest.mouseClick(buttons.button(QDialogButtonBox.StandardButton.Save),
                                     Qt.MouseButton.LeftButton)
                validation.cancel.assert_called_once()
                self.assertTrue(dialog.isVisible())
                validation.finish(ValidationResult('cancelled', '验证已取消。'))
                self.assertFalse(dialog.isVisible())
                self.assertEqual(dialog.result(), dialog.DialogCode.Accepted if how == 'save' else dialog.DialogCode.Rejected)


class ValidationExecutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        python_file, weights = self.root / 'python.exe', self.root / 'model'
        python_file.touch()
        weights.mkdir()
        (weights / 'config.json').write_text('{}', encoding='ascii')
        self.config = AIOCRConfig(python_path=str(python_file), model_path=str(weights))
        self.results = []

    def validation(self, **options):
        validation = OCRValidation(temp_root=self.temp.name, **options)
        validation.settled.connect(self.results.append)
        return validation

    def test_local_releases_previous_session_before_real_interface_and_reaps_before_success(self):
        events = []
        ui_thread = get_ident()

        def release():
            events.append(('release', get_ident()))

        def factory(python_file, weights):
            self.assertEqual((str(python_file), str(weights)), (self.config.python_path, self.config.model_path))
            events.append(('factory', get_ident()))
            runtime = Mock()
            runtime.warmup.side_effect = lambda **kwargs: dict(state='ready', pid=1234)
            runtime.shutdown.side_effect = lambda: events.append(('shutdown', get_ident()))
            return runtime

        validation = self.validation(check_local=lambda: release, session_factory=factory)
        validation.start(self.config)
        wait_for(lambda: bool(self.results))
        self.assertEqual(self.results[0].status, 'ok')
        self.assertEqual([event for event, _ in events], ['release', 'factory', 'shutdown'])
        self.assertTrue(all(thread != ui_thread for _, thread in events))
        self.assertFalse(validation.busy)
        self.assertEqual(list(self.root.glob('paperdesk-ocr-check-*')), [])

    def test_local_cancel_checks_worker_and_does_not_report_a_success(self):
        entered, stopped = Event(), Event()
        runtime = Mock()

        def warmup(*, timeout, cancelled):
            entered.set()
            end = monotonic() + 3
            while monotonic() < end and not cancelled():
                stopped.wait(.01)
            if not cancelled():
                raise AssertionError('Cancellation was not delivered')
            return dict(state='ready', pid=1234)  # Late success loses to cancel.

        runtime.warmup.side_effect = warmup
        runtime.shutdown.side_effect = stopped.set
        validation = self.validation(session_factory=lambda *_: runtime)
        validation.start(self.config)
        wait_for(entered.is_set)
        self.assertTrue(validation.cancel())
        wait_for(lambda: bool(self.results))
        self.assertEqual(self.results[-1].status, 'cancelled')
        self.assertTrue(stopped.is_set())
        runtime.shutdown.assert_called_once()

    def test_local_bad_path_and_load_timeout_are_actionable(self):
        runtime = Mock()
        runtime.warmup.side_effect = OCRError('本机 OCR 预热超时。D:/private-model-details')
        factory = Mock(return_value=runtime)
        validation = self.validation(session_factory=factory, local_timeout=2)
        validation.start(replace(self.config, python_path=str(self.root / 'missing.exe')))
        wait_for(lambda: bool(self.results))
        factory.assert_not_called()
        self.assertIn('检查路径', self.results.pop().message)
        validation.start(self.config)
        wait_for(lambda: bool(self.results))
        self.assertEqual(self.results[0].status, 'timeout')
        self.assertNotIn('private-model', self.results[0].message)
        self.assertEqual(runtime.warmup.call_args.kwargs['timeout'], 2)
        runtime.shutdown.assert_called_once()

    def test_cloud_shared_budget_and_cancellation_keep_unknown_usage(self):
        from tests_ai_ocr_controller import CHILD
        script, calls = self.root / 'fake_child.py', self.root / 'calls.txt'
        script.write_text(CHILD.replace('3x + 2 = 5', '003721'), encoding='utf8')
        process = TestProcess(self.temp.name, script, calls)
        ledger = dict(cost=1., unknown=False, requests=0, last='')
        control = AIOCRController(process=process, account=lambda *_: ledger)
        self.addCleanup(control.shutdown)
        validation = self.validation(cloud=control)
        config = AIOCRConfig(backend='cloud', model='deepseek-flash', budget=1.)
        with self.assertRaisesRegex(OCRError, '额度'):
            validation.start(config)
        self.assertFalse(calls.exists())
        ledger['cost'] = 0.
        with patch('ai_ocr_controller.secrets.randbelow', return_value=3721):
            validation.start(config)
        wait_for(lambda: bool(self.results))
        self.assertEqual(self.results.pop().status, 'ok')
        self.assertGreater(ledger['cost'], 0.)
        calls.unlink()
        process.behavior = 'wait'
        validation.start(config)
        wait_for(calls.exists)
        validation.cancel()
        wait_for(lambda: bool(self.results))
        result = self.results.pop()
        self.assertEqual(result.status, 'cancelled')
        self.assertIn('费用未知', result.fee)
        self.assertTrue(ledger['unknown'])
        self.assertFalse(control.busy)
