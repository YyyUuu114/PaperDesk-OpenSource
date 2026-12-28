"""Worker entry/packaging boundaries without real credentials or API calls."""
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

import ai_worker
from ai_client import pdf_tool_result
from agent_context import pdf_tool_context, pdf_tool_definitions
from component_integrity import _features, EXE_PATH

QA=Path(__file__).resolve().parents[1]/'.build/qa/ai_worker_boundary'
QA.mkdir(parents=True,exist_ok=True)


class WorkerBoundaryTests(unittest.TestCase):
    def test_model_cannot_expand_page_asset_permissions_or_batch_proposals(self):
        context = pdf_tool_context({'enabled': True, 'page': 2, 'page_size': [300, 400],
                                    'selection': {'kind': 'region', 'rect': [30, 40, 80, 120]},
                                    'asset_ids': ['available_image']})
        names = {tool['function']['name'] for tool in pdf_tool_definitions(context)}
        self.assertIn('convert_formula', names)
        self.assertIn('image', names)
        self.assertNotIn('highlight_text', names)

        def call(name, raw):
            return {'id': 'synthetic', 'type': 'function', 'function': {'name': name, 'arguments': raw}}

        valid = call('note', '{"page":2,"point":[30,60],"text":"普通便签"}')
        invalid_cases = (
            [valid, valid], [call('delete_pages', '{"page":2}')],
            [call('note', '{"page":1,"point":[30,60],"text":"其他页"}')],
            [call('note', '{"page":2,"point":[30,401],"text":"越界"}')],
            [call('note', '{"page":2,"page":2,"point":[30,60],"text":"重复"}')],
            [call('note', '{"page":2,"point":[NaN,60],"text":"非有限"}')],
            [call('note', '{"page":2,"point":[30,60],"text":"附加字段","path":"test"}')],
            [call('image', '{"page":2,"rect":[30,40,80,120],"asset_id":"other_image"}')],
            [call('highlight_text', '{"page":2}')],
        )
        for calls in invalid_cases:
            with self.subTest(calls=calls):
                result = pdf_tool_result({'role': 'assistant', 'status': 'completed',
                                          'content': '普通回答', 'tool_calls': calls}, context)
                self.assertEqual(result['content'], '普通回答')
                self.assertTrue(result['edit_action_invalid'])
                self.assertNotIn('edit_action', result)
        stopped = pdf_tool_result({'role': 'assistant', 'status': 'incomplete', 'tool_calls': [valid]}, context)
        self.assertNotIn('edit_action', stopped)

    def test_eof_before_grant_never_reads_credential(self):
        with tempfile.TemporaryDirectory(dir=QA) as directory:
            plan=dict(url='http://127.0.0.1:9',model='gpt-6.1-terra',protocol='responses',
                messages=[{'role':'user','content':'Synthetic'}],output_limit=256)
            data={'type':'prepare','request_id':1,'plan':plan,'work_dir':directory}
            incoming=io.BytesIO((json.dumps(data)+'\n').encode());outgoing=io.BytesIO()
            def forbidden(*args):raise AssertionError('Credential reader called before grant')
            with patch('credential_store.load_key',side_effect=AssertionError('Real credential read')):
                self.assertEqual(ai_worker.run(incoming,outgoing,credential_runner=forbidden),1)
            messages=[json.loads(line) for line in outgoing.getvalue().splitlines()]
            self.assertEqual([m['type'] for m in messages],['source_released','prepared','error'])
            self.assertFalse(messages[-1]['usage_unknown'])

    def test_missing_key_after_grant_is_reported_without_transport_or_unknown_usage(self):
        with tempfile.TemporaryDirectory(dir=QA) as directory:
            plan = dict(url='http://127.0.0.1:9', model='gpt-6.1-terra', protocol='responses',
                        messages=[{'role': 'user', 'content': 'Synthetic'}], output_limit=256)
            frames = [dict(type='prepare', request_id=1, plan=plan, work_dir=directory),
                      dict(type='grant', request_id=1, timeout_seconds=2)]
            incoming = io.BytesIO(('\n'.join(map(json.dumps, frames)) + '\n').encode())
            outgoing = io.BytesIO()
            with patch('api_credentials.load_key', return_value='') as key, patch('ai_client.respond') as transport:
                self.assertEqual(ai_worker.run(incoming, outgoing), 1)
            key.assert_called_once_with(plan['url'])
            transport.assert_not_called()
            reply = json.loads(outgoing.getvalue().splitlines()[-1])
            self.assertEqual(reply['type'], 'error')
            self.assertEqual(reply['error_code'], 'missing_api_key')
            self.assertFalse(reply['usage_unknown'])

    def test_ai_launcher_failure_never_logs_traceback_or_opens_app(self):
        path=Path(__file__).with_name('launcher.py')
        with patch.object(sys,'argv',['PaperDesk.exe','--ai-worker']), \
             patch('ai_worker.main',side_effect=RuntimeError('synthetic-sensitive-marker')), \
             patch('pathlib.Path.write_text',side_effect=AssertionError('Unexpected startup log')), \
             patch('traceback.print_exc',side_effect=AssertionError('Unexpected traceback')):
            with self.assertRaises(SystemExit) as caught:runpy.run_path(str(path),run_name='__main__')
        self.assertEqual(caught.exception.code,1)

    def test_ai_feature_covers_ssl_pdf_qt_and_shared_runtime(self):
        paths=[EXE_PATH,'app/PaperDesk/_internal/_ssl.pyd','app/PaperDesk/_internal/_socket.pyd',
            'app/PaperDesk/_internal/python314.dll','app/PaperDesk/_internal/libcrypto-3.dll',
            'app/PaperDesk/_internal/pymupdf/_mupdf.pyd',
            'app/PaperDesk/_internal/PySide6/QtCore.pyd','app/PaperDesk/_internal/PySide6/QtWidgets.pyd']
        for path in paths:
            with self.subTest(path=path):self.assertIn('ai',_features(path))
        self.assertNotIn('ai',_features('app/PaperDesk/_internal/ocr_windows.ps1'))
        self.assertNotIn('ai',_features('app/PaperDesk/_internal/assets/formula/mathml-to-latex.js'))


if __name__=='__main__':unittest.main()
