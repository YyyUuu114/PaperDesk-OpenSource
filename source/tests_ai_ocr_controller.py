from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

import pymupdf as fitz
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from ai_ocr import AIOCRConfig, DEEPSEEK_URL
from ai_ocr_controller import AIOCRController, AIOCRProcess
from ai_ocr_ui import AIOCRConfigDialog
from ocr import OCRError
from tests_ai_ocr import tiny_png


def wait_for(predicate, limit=7):
    deadline = time.monotonic() + limit
    while time.monotonic() < deadline:
        if predicate():
            return True
        QTest.qWait(10)
    return bool(predicate())


CHILD = '''
from pathlib import Path
import sys
import time
sys.path.insert(0, sys.argv[1])
from ai_ocr_worker import run
import ocr_region
calls = Path(sys.argv[2])
behavior = sys.argv[3]

if behavior == 'block-raster':
    def raster(path, *args, **kwargs):
        with path.open('rb'):
            calls.with_suffix('.raster').write_text('native preparation entered')
            time.sleep(60)
    ocr_region.prepare_region_png = raster

def credentials(url, send):
    calls.write_text('credential read only after grant')
    if behavior == 'missing-key':
        import api_credentials
        api_credentials.load_key = lambda _url: ''
        return api_credentials.with_saved_api_key(url, send)
    return send('simulated-not-a-key')

def fake_http(*args):
    if behavior == 'missing-key':
        calls.with_suffix('.http').touch()
        raise AssertionError('transport invoked without a key')
    if behavior == 'wait':
        time.sleep(60)
    return {'choices':[{'message': {'role':'assistant', 'content': '{"t":"3x + 2 = 5"}'},
                        'finish_reason': 'content_filter' if behavior == 'refuse' else 'stop'}],
            'usage': {'prompt_tokens':500, 'completion_tokens':50, 'prompt_cache_hit_tokens':0}}

raise SystemExit(run(sys.stdin.buffer,sys.stdout.buffer,credential_runner=credentials,post=fake_http))
'''


class TestProcess(AIOCRProcess):
    def __init__(self, directory, script, calls):
        super().__init__(temp_root=directory)
        self.script, self.calls = script, calls
        self.behavior = 'normal'

    def _command(self):
        bootstrap = ('import runpy,sys;sys.path[:]=%r;runpy.run_path(%r,run_name="__main__")'
                     % (list(sys.path), str(self.script)))
        return getattr(sys, '_base_executable', sys.executable), ['-c', bootstrap,
            str(Path(__file__).parent.resolve()), str(self.calls), self.behavior]


class AIOCRControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        script = self.root / 'fake_child.py'
        script.write_text(CHILD, encoding='utf8')
        self.calls = self.root / 'calls.txt'
        self.process = TestProcess(directory.name, script, self.calls)
        self.config = AIOCRConfig(backend='cloud', model='deepseek-flash')
        self.ledger = dict(cost=0., unknown=False, requests=0, last='')
        self.checked = []
        self.forbid = False
        self.controller = AIOCRController(account=self.account, check_budget=self.check_budget,
                                          temp_root=directory.name, process=self.process)
        self.addCleanup(self.controller.shutdown)
        self.outcomes = []
        self.states = []
        self.controller.settled.connect(lambda rid, result: self.outcomes.append((rid, result)))
        self.controller.stateChanged.connect(lambda rid, state: self.states.append((rid, state)))

    def account(self, url, currency):
        self.assertEqual((url, currency), (DEEPSEEK_URL, 'CNY'))
        return self.ledger

    def check_budget(self, _url, _currency, estimate):
        self.checked.append(estimate)
        if self.forbid:
            raise OCRError('正在使用阅读助手。')

    def invoke(self, current=None):
        return self.controller.start_prepared(self.config, 'formula', tiny_png, is_current=current)

    def snapshot(self):
        with fitz.open() as doc:
            page = doc.new_page(width=160, height=100)
            page.insert_text((10, 30), '3x + 2 = 5')
            return doc.tobytes()

    def outcome(self, request):
        self.assertTrue(wait_for(lambda: bool(self.outcomes)))
        request_id, outcome = self.outcomes.pop(0)
        self.assertEqual(request_id, request)
        return outcome

    def test_success_and_quota_preflight_share_provider_ledger(self):
        self.ledger['cost'] = 0.9999
        with self.assertRaisesRegex(OCRError, '额度'):
            self.invoke()
        self.assertFalse(self.calls.exists())
        self.ledger['cost'] = 0.
        request = self.invoke()
        self.assertTrue(self.controller.busy)
        with self.assertRaisesRegex(OCRError, '正在运行'):
            self.invoke()
        outcome = self.outcome(request)
        self.assertEqual(outcome['status'], 'ok')
        self.assertEqual(outcome['result']['text'], '3x + 2 = 5')
        self.assertIn('CNY', outcome['fee'])
        self.assertTrue(self.calls.exists())
        self.assertEqual(len(self.checked), 2)
        self.assertEqual(self.ledger['requests'], 1)
        self.assertGreater(self.ledger['cost'], 0.)
        self.assertFalse(self.ledger['unknown'])
        self.assertTrue(wait_for(lambda: not list(self.root.glob('paperdesk-*'))))

    def test_missing_key_from_worker_reaches_ui_without_counting_a_request(self):
        self.process.behavior = 'missing-key'
        outcome = self.outcome(self.invoke())
        self.assertEqual(outcome['status'], 'error')
        self.assertEqual(outcome['error_code'], 'missing_api_key')
        self.assertIn('添加', outcome['error'])
        self.assertFalse(outcome['usage_unknown'])
        self.assertFalse(outcome['fee'])
        self.assertEqual(self.ledger['requests'], 0)
        self.assertTrue(self.calls.exists())
        self.assertFalse(self.calls.with_suffix('.http').exists())
        self.assertTrue(wait_for(lambda: not list(self.root.glob('paperdesk-*'))))

    def test_revalidation_before_grant_denies_spend(self):
        request = self.invoke()
        self.forbid = True
        outcome = self.outcome(request)
        self.assertEqual(outcome['status'], 'error')
        self.assertIn('阅读助手', outcome['error'])
        self.assertFalse(outcome['may_have_billed'])
        self.assertEqual(outcome['fee'], '')
        self.assertFalse(self.calls.exists())

    def test_refusal_bills_returned_usage_and_does_not_return_text(self):
        self.process.behavior = 'refuse'
        outcome = self.outcome(self.invoke())
        self.assertEqual(outcome['status'], 'error')
        self.assertIn('拒绝', outcome['error'])
        self.assertIsNone(outcome['result'])
        self.assertGreater(self.ledger['cost'], 0.)
        self.assertEqual(self.ledger['requests'], 1)
        self.assertFalse(self.ledger['unknown'])

    def test_cancels_preparation_without_key_or_charge(self):
        gate = threading.Event()
        self.addCleanup(gate.set)
        request = self.controller.start_prepared(self.config, 'document', lambda: gate.wait(3) and tiny_png())
        self.assertFalse(self.controller.cancel(request + 1))
        self.assertTrue(self.controller.cancel(request))
        gate.set()
        outcome = self.outcome(request)
        self.assertEqual(outcome['status'], 'cancelled')
        self.assertFalse(outcome['may_have_billed'])
        self.assertFalse(self.calls.exists())
        self.assertEqual(self.ledger['requests'], 0)

    def test_inflight_cancel_terminates_process_and_marks_unknown(self):
        self.process.behavior = 'wait'
        request = self.invoke()
        self.assertTrue(wait_for(self.calls.exists))
        self.assertTrue(self.controller.cancel(request))
        self.assertTrue(self.controller.busy)
        outcome = self.outcome(request)
        self.assertEqual(outcome['status'], 'cancelled')
        self.assertTrue(outcome['may_have_billed'])
        self.assertTrue(outcome['usage_unknown'])
        self.assertIn('费用未知', outcome['fee'])
        self.assertTrue(self.ledger['unknown'])
        self.assertFalse(self.controller.busy)
        self.assertEqual(list(self.root.glob('paperdesk-*')), [])
        with self.assertRaisesRegex(OCRError, '未知'):
            self.invoke()

    def test_stale_document_result_is_hidden_and_usage_still_recorded(self):
        def current():
            return not self.calls.exists()
        outcome = self.outcome(self.invoke(current))
        self.assertEqual(outcome['status'], 'cancelled')
        self.assertIsNone(outcome['result'])
        self.assertGreater(self.ledger['cost'], 0.)

    def test_region_snapshot_and_clipboard_are_processed_in_child(self):
        region = self.controller.start_region(self.config, self.snapshot(), (7, 10, 80, 48))
        first = self.outcome(region)
        self.assertEqual(first['status'], 'ok')
        self.assertEqual(first['result']['format'], 'markdown')
        image = QImage.fromData(tiny_png(), 'PNG')
        clipboard = self.controller.start_formula(self.config, image=image)
        second = self.outcome(clipboard)
        self.assertEqual(second['status'], 'ok')
        self.assertEqual(second['result']['format'], 'latex')
        formula = self.controller.start_formula(self.config, snapshot=self.snapshot(), rect=(7, 10, 80, 48))
        self.assertEqual(self.outcome(formula)['status'], 'ok')
        self.assertEqual(self.ledger['requests'], 3)
        self.assertEqual(list(self.root.glob('paperdesk-*')), [])

    def test_raster_cancellation_reaps_process_and_removes_open_snapshot(self):
        self.process.behavior = 'block-raster'
        request = self.controller.start_region(self.config, self.snapshot(), (7, 10, 80, 48))
        self.assertTrue(wait_for(self.calls.with_suffix('.raster').exists))
        self.assertTrue(self.controller.cancel(request))
        self.assertTrue(self.controller.busy)
        result = self.outcome(request)
        self.assertEqual(result['status'], 'cancelled')
        self.assertFalse(result['may_have_billed'])
        self.assertFalse(self.calls.exists())
        self.assertFalse(self.controller.busy)
        self.assertEqual(list(self.root.glob('paperdesk-*')), [])

    def test_prepare_deadline_covers_native_raster_and_blocks_spend(self):
        self.process.behavior = 'block-raster'
        self.process.prepare_timeout_ms = 2000
        request = self.controller.start_region(self.config, self.snapshot(), (7, 10, 80, 48))
        result = self.outcome(request)
        self.assertTrue(self.calls.with_suffix('.raster').exists())
        self.assertEqual(result['status'], 'timeout')
        self.assertFalse(result['may_have_billed'])
        self.assertFalse(self.calls.exists())
        self.assertFalse(self.controller.busy)
        self.assertEqual(list(self.root.glob('paperdesk-*')), [])

    def test_dialog_configuration_does_not_follow_reading_model_or_load_credential(self):
        config = replace(self.config, image_edge=1680)
        dialog = AIOCRConfigDialog(None, config)
        self.addCleanup(dialog.deleteLater)
        self.assertEqual(dialog.model.currentData(), 'deepseek-flash')
        self.assertTrue(dialog.budget.suffix().endswith('CNY'))
        self.assertEqual(dialog.model.findData('deepseek-v4-pro'), -1)
        dialog.model.setCurrentIndex(dialog.model.findData('gpt-6.1-terra'))
        self.assertTrue(dialog.budget.suffix().endswith('USD'))
        dialog._save()
        self.assertEqual(dialog.config.model, 'gpt-6.1-terra')
        self.assertEqual(dialog.config.image_edge, 1680)
        self.assertEqual(config.model, 'deepseek-flash')


if __name__ == '__main__':
    unittest.main()
