"""Page scheduling, ID reconciliation and real loopback HTTP through the AI worker."""
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication

from ai_worker import run
from parallel_translation import ParallelTranslation
from tests_ai_services import endpoint


APP = QApplication.instance() or QApplication([])
SOURCE = [{'id': 'sec-1', 'text': 'Pressure'}, {'id': 'sec-2', 'text': 'Velocity'}]


class Host(QObject):
    def __init__(self):
        super().__init__()
        self.engine = SimpleNamespace(doc=object(), revision=1, page_count=2)
        self.ai_busy = self.busy = False
        self.ai_ocr = SimpleNamespace(busy=False)
        self.ai_output_limit = SimpleNamespace(value=lambda: 2048)
        self.ai_context_limit = SimpleNamespace(value=lambda: 16000)
        self._ai_active = None
        self.calls, self.preflight = [], []
        self.settings = ('http://127.0.0.1/v1', 'local-model', 'chat')

    def ai_request_settings(self):
        return self.settings

    def preflight_ai(self, messages, model, limit, url):
        self.preflight.append((messages, model, limit, url))
        return {'output_limit': limit}

    def _start_ai(self, settings, messages, billing, **active):
        active['document'] = (id(self.engine.doc), self.engine.revision)
        self.calls.append((settings, messages, billing, active))
        self._ai_active = active
        self.ai_busy = True

    def finish(self, outcome):
        active, self._ai_active = self._ai_active, None
        self.ai_busy = False
        valid = active['document'] == (id(self.engine.doc), self.engine.revision)
        active['details']['coordinator'].settle(active, outcome, valid)

    def cancel_ai(self, *, reason):
        self.finish({'status': 'cancelled', 'error': reason})


class ParallelTranslationTests(unittest.TestCase):
    def setUp(self):
        self.host = Host()
        self.loaded = []
        def read(page):
            self.loaded.append(page)
            return [] if page == 2 else SOURCE
        self.job = ParallelTranslation(self.host, read)
        self.addCleanup(self.job.cancel)

    def tick(self):
        self.job._timer.stop()
        self.job._step()

    def answer(self, rows):
        content = json.dumps({'translations': rows}, ensure_ascii=False)
        self.host.finish({'status': 'ok', 'result': {'content': content}})

    def test_partial_retry_ignores_order_duplicates_and_unrequested_ids(self):
        self.job.start(3, 1)
        self.assertFalse(self.loaded)
        self.tick()
        self.assertEqual(self.loaded, [1])
        self.answer([{'id': 'sec-2', 'text': '速度'}, {'id': 'sec-1', 'text': '甲'},
                     {'id': 'sec-1', 'text': '乙'}, {'id': 'other', 'text': '丙'}])
        self.assertEqual(self.job.state(1), 'error')
        self.assertEqual(self.job.translations(1), {'sec-2': '速度'})
        self.job.retry(1)
        self.tick()
        self.assertEqual(self.host._ai_active['details']['ids'], ('sec-1',))
        self.answer([{'id': 'sec-1', 'text': '压力'}])
        self.job.prioritize(2)
        self.tick()
        self.assertEqual(self.job.state(2), 'done')
        self.assertEqual(len(self.host.calls), 2)
        self.tick()
        self.assertEqual(self.host._ai_active['details']['page'], 0)
        self.answer([{'id': 'sec-2', 'text': '速'}, {'id': 'sec-1', 'text': '压'}])
        self.tick()
        self.job.start(3, 1)
        self.tick()
        self.assertEqual(len(self.host.calls), 3)
        self.assertEqual(self.job.translations(1), {'sec-1': '压力', 'sec-2': '速度'})

    def test_network_failure_retry_resumes_and_stale_result_cannot_cross_documents(self):
        self.job.start(3, 0)
        self.tick()
        self.host.finish({'status': 'error', 'error': '网络错误', 'usage_unknown': True})
        self.tick()
        self.assertEqual(self.job.error(0), '网络错误')
        self.assertEqual(len(self.host.calls), 1)
        self.job.retry(0)
        self.tick()
        self.answer([dict(id=x['id'], text='译文') for x in SOURCE])
        self.tick()
        self.assertEqual(self.host._ai_active['details']['page'], 1)
        old = self.host._ai_active
        self.job.cancel()
        self.assertFalse(self.host.ai_busy)
        self.assertEqual(self.job.state(1), 'cancelled')
        self.host.engine.doc = object()
        self.job.start(3, 2)
        self.tick()
        self.job.settle(old, {'status': 'ok', 'result': {}}, True)
        self.assertEqual(self.job.state(2), 'done')
        self.assertFalse(self.job.translations(0))

    def test_long_paragraph_partial_batches_are_cached_for_retry(self):
        self.host.ai_output_limit = SimpleNamespace(value=lambda: 256)
        self.job.segments_for_page = lambda _: [dict(id='book-line', text='long prose ' * 60)]
        self.job.start(2, 1)
        self.tick()
        first_id, = self.host._ai_active['details']['ids']
        self.answer([dict(id=first_id, text='one')])
        self.tick()
        second_id, = self.host._ai_active['details']['ids']
        self.assertNotEqual(first_id, second_id)
        self.assertEqual(self.host._ai_active['details']['page'], 1)
        self.answer([])
        self.job.retry(1)
        self.tick()
        self.assertEqual(self.host._ai_active['details']['ids'], (second_id,))
        while self.job.state(1) == 'running':
            self.answer([dict(id=k, text='translated') for k in self.host._ai_active['details']['ids']])
            if self.job.state(1) != 'done':
                self.tick()
        self.assertTrue(self.job.translations(1)['book-line'].startswith('one '))

    def test_annotation_edit_and_undo_rebind_inflight_text(self):
        self.job.start(2, 0)
        self.tick()
        self.host.engine.revision += 1
        self.assertTrue(self.job.preserve_annotations())
        self.answer([dict(id=x['id'], text='第一页') for x in SOURCE])
        self.assertEqual(self.job.state(0), 'done')
        self.tick()
        self.host.engine.doc = object()  # undo restores a snapshot into a new document
        self.host.engine.revision += 1
        self.assertTrue(self.job.preserve_annotations())
        self.answer([dict(id=x['id'], text='第二页') for x in SOURCE])
        self.assertEqual(self.job.translations(1)['sec-1'], '第二页')
        self.assertEqual(self.job.translations(0)['sec-1'], '第一页')
        self.job.start(2, 1)
        self.tick()
        self.assertEqual(len(self.host.calls), 2)

    def test_global_cancel_during_request_and_between_pages(self):
        for between_pages in (False, True):
            with self.subTest(between_pages=between_pages):
                self.host.engine.doc = object()
                self.job.start(2, 0)
                self.tick()
                if between_pages:
                    self.answer([dict(id=x['id'], text='已完成') for x in SOURCE])
                calls = len(self.host.calls)
                self.job.cancel(cancel_request=False)
                if self.host.ai_busy:
                    self.host.cancel_ai(reason='取消')
                self.tick()
                self.assertFalse(self.host.ai_busy)
                self.assertEqual(len(self.host.calls), calls)
                self.assertEqual(self.job.state(0), 'done' if between_pages else 'cancelled')
                self.assertEqual(self.job.state(1), 'cancelled')

    def test_config_change_and_budget_refusal_pause_before_sending(self):
        self.job.start(2, 0)
        self.tick()
        self.answer([dict(id=x['id'], text='译文') for x in SOURCE])
        self.host.settings = ('http://127.0.0.1/v1', 'another-model', 'responses')
        self.tick()
        self.assertIn('模型已更改', self.job.error(1))
        self.assertEqual(len(self.host.calls), 1)
        self.job.retry(1)
        def refuse(*args):
            raise ValueError('超出预算')
        self.host.preflight_ai = refuse
        self.tick()
        self.assertEqual(self.job.error(1), '超出预算')
        self.assertEqual(len(self.host.calls), 1)
        self.assertEqual(self.job.state(0), 'done')

    def test_page_mode_tracks_only_last_visit_and_stays_idle_on_cache_hit(self):
        self.job.start(8, 0, scope_mode='page')
        self.job.prioritize(1)
        self.job.prioritize(4)
        self.tick()
        self.assertEqual(self.loaded, [4])
        self.job.prioritize(3)
        self.job.prioritize(6)
        self.answer([dict(id=x['id'], text='已翻译') for x in SOURCE])
        self.tick()
        self.assertEqual(self.loaded, [4, 6])
        self.answer([dict(id=x['id'], text='已翻译') for x in SOURCE])
        self.tick()
        self.job.prioritize(4)
        self.assertFalse(self.job._timer.isActive())
        self.assertEqual(self.job.translations(4)['sec-1'], '已翻译')
        self.job.prioritize(2)
        self.tick()  # visited empty page, no request
        self.tick()
        self.assertEqual(len(self.host.calls), 2)
        self.job.cancel()
        self.job.prioritize(7)
        self.tick()
        self.assertEqual(self.loaded, [4, 6, 2])

    def test_page_mode_drops_ungranted_request_and_keeps_partial_batches_for_revisit(self):
        self.host.ai_output_limit = SimpleNamespace(value=lambda: 256)
        self.job.segments_for_page = lambda _: [dict(id='x', text='x' * 100), dict(id='y', text='y' * 100)]
        self.job.start(6, 0, scope_mode='page')
        self.tick()
        active = self.host._ai_active
        active.update(id=1, phase='awaiting_grant')
        stopped = []
        def stop(request_id, *, reason):
            stopped.append(request_id)
            self.host.cancel_ai(reason=reason)
        self.host.ai_service = SimpleNamespace(cancel=stop)
        self.job.prioritize(3)
        self.assertEqual(stopped, [1])
        self.tick()
        self.job.prioritize(4)
        self.answer([dict(id='x', text='译')])
        self.tick()
        self.assertEqual(self.host._ai_active['details']['page'], 4)
        self.job.prioritize(3)
        self.answer([dict(id='x', text='译')])
        self.tick()
        self.assertEqual(self.host._ai_active['details']['ids'], ('y',))
        self.assertEqual(self.host._ai_active['details']['page'], 3)

    def test_switch_modes_during_request_and_explicitly_retry_missing_page(self):
        self.job.start(5, 1)
        self.tick()
        self.job.start(5, 4, scope_mode='page')
        self.answer([dict(id=x['id'], text='译') for x in SOURCE])
        self.tick()
        self.answer([dict(id='sec-2', text='译')])
        self.tick()
        self.job.prioritize(4)
        self.assertFalse(self.job._timer.isActive())
        self.job.retry(4)
        self.tick()
        self.assertEqual(self.host._ai_active['details']['ids'], ('sec-1',))
        self.job.start(5, 4, scope_mode='full')
        self.answer([dict(id='sec-1', text='译')])
        for page in [0, 2, 3]:
            self.tick()
            if page != 2:
                self.answer([dict(id=x['id'], text='译') for x in SOURCE])
        self.tick()
        self.assertEqual(self.loaded, [1, 4, 0, 2, 3])
        self.assertTrue(all(self.job.state(page) == 'done' for page in range(5)))

    def test_text_only_round_trip_through_both_worker_protocols(self):
        translated = json.dumps({'translations': [dict(id='sec-2', text='速度'), dict(id='sec-1', text='压力')]})
        for protocol in ('chat', 'responses'):
            with self.subTest(protocol=protocol):
                reply = ({'choices': [{'message': {'content': translated}}]} if protocol == 'chat'
                         else {'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': translated}]}]})
                reply['usage'] = {'input_tokens': 25, 'output_tokens': 11}
                with endpoint(reply) as (url, server), TemporaryDirectory() as directory:
                    self.host.engine.doc = object()
                    self.host.settings = (url, 'local-model', protocol)
                    self.job.start(1, 0)
                    self.tick()
                    settings, messages, billing, _ = self.host.calls[-1]
                    plan = dict(url=settings[0], model=settings[1], protocol=settings[2], messages=messages,
                                output_limit=billing['output_limit'])
                    frames = [{'request_id': 1, 'type': 'prepare', 'plan': plan, 'work_dir': directory},
                              {'request_id': 1, 'type': 'grant', 'timeout_seconds': 10}]
                    incoming = BytesIO(('\n'.join(json.dumps(f) for f in frames) + '\n').encode())
                    outgoing = BytesIO()
                    self.assertEqual(run(incoming, outgoing, credential_runner=lambda _, send: send('fixture-key')), 0)
                    result = json.loads(outgoing.getvalue().splitlines()[-1])['result']
                    self.assertEqual(result['usage'], reply['usage'])
                    self.host.finish({'status': 'ok', 'result': result})
                    self.assertEqual(self.job.translations(0), {'sec-1': '压力', 'sec-2': '速度'})
                    self.assertEqual(len(server.requests), 1)
                    wire = server.requests[0]['body']
                    self.assertNotIn('image', json.dumps(wire))
                    self.assertNotIn('tools', wire)
                    source = json.loads(messages[1]['content'])
                    self.assertEqual(source, {'target': '简体中文', 'segments': SOURCE})
                    self.assertFalse(list(Path(directory).iterdir()))


if __name__ == '__main__':
    unittest.main()
