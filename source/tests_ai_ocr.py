from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

import pymupdf as fitz

from ai_ocr import (AIOCRConfig, DEEPSEEK_URL, OPENAI_URL, OUTPUT_TOKENS, VISION_MODELS,
                    forecast_cost, request_cloud_ocr)
from ai_ocr_worker import run
from ocr import OCRError


def responses(text, *, message_type='output_text', **fields):
    return dict(status='completed', output=[{'type': 'message', 'role': 'assistant', 'status': 'completed',
        'content': [{'type': message_type, 'text': text}]}],
        usage={'input_tokens': 300, 'output_tokens': 30}, **fields)


def chat(text, finish='stop'):
    return {'choices': [{'message': {'role': 'assistant', 'content': text}, 'finish_reason': finish}],
            'usage': {'prompt_tokens': 300, 'completion_tokens': 30, 'prompt_cache_hit_tokens': 0}}


def tiny_png():
    with fitz.open() as d:
        page = d.new_page(width=120, height=80)
        page.insert_text((10, 30), '3x + 2 = 5')
        return page.get_pixmap().tobytes('png')


class ProviderContracts(unittest.TestCase):
    def test_curated_cloud_models_and_cost(self):
        self.assertEqual(AIOCRConfig().validate().backend, 'local')
        for model in VISION_MODELS:
            AIOCRConfig(backend='cloud', model=model).validate()
            self.assertGreater(forecast_cost(model, 'formula'), 0)
        for invalid in ('deepseek-v4-pro', 'deepseek-v4-flash', '', None):
            with self.subTest(invalid=invalid), self.assertRaises(OCRError):
                AIOCRConfig(backend='cloud', model=invalid).validate()
            post = Mock()
            with self.assertRaises(OCRError):
                request_cloud_ocr(invalid, 'formula', 'data:image/png;base64,a', 'fake', 10, post=post)
            post.assert_not_called()

    def test_official_payloads_strict_openai_and_json_mode_deepseek(self):
        image = 'data:image/png;base64,test'
        expected = '\\frac{1}{2}'
        serialized = json.dumps({'t': expected})
        for model, data, url, endpoint in [('gpt-6.1-terra', responses(serialized), OPENAI_URL, '/responses'),
                                           ('deepseek-flash', chat(serialized), DEEPSEEK_URL, '/chat/completions')]:
            post = Mock(return_value=data)
            result = request_cloud_ocr(model, 'formula', image, 'fake', 10, post=post)
            self.assertEqual(result['text'], expected)
            self.assertEqual(result['format'], 'latex')
            self.assertEqual(result['usage'], data['usage'])
            self.assertFalse(result['has_coordinates'])
            used_url, _key, path, body, _limit = post.call_args.args
            self.assertEqual((used_url, path), (url, endpoint))
            self.assertNotIn('tools', body)
            self.assertFalse(body['stream'])
            if url == OPENAI_URL:
                self.assertFalse(body['store'])
                self.assertEqual(body['max_output_tokens'], OUTPUT_TOKENS['formula'])
                f = body['text']['format']
                self.assertTrue(f['strict'])
                self.assertEqual(f['schema']['required'], ['t'])
                self.assertFalse(f['schema']['additionalProperties'])
                self.assertEqual(body['input'][0]['content'][1]['image_url'], image)
            else:
                self.assertEqual(body['max_tokens'], OUTPUT_TOKENS['formula'])
                self.assertEqual(body['response_format'], {'type': 'json_object'})
                self.assertEqual(body['thinking'], {'type': 'disabled'})
                self.assertIn('JSON', body['messages'][0]['content'])
                self.assertEqual(body['messages'][1]['content'][0]['image_url']['url'], image)
                self.assertNotIn('text', body)

    def test_invalid_noncanonical_and_incomplete_responses_keep_usage_without_text(self):
        for content, code in [('', 'empty'), ('    ', 'empty'), ('{"t":" "}', 'empty'),
            ('{"t":"a","t":"b"}', 'invalid'), ('{"t": ["a"]}', 'invalid'), ('[]', 'invalid'),
            ('{"t":false}', 'invalid'), ('{"t":"x", "u":"metainfo"}', 'invalid'),
            ('{"t":"\\ud800"}', 'invalid'), ('{"t":"\\u0000"}', 'invalid'),
            ('```json\n{"t":"x"}\n```', 'invalid'), ('{"t":"x"} trailing', 'invalid'),
            (json.dumps({'t': 'x' * 2001}), 'invalid')]:
            for model, response in [('gpt-6-luna', responses(content)), ('deepseek-flash', chat(content))]:
                with self.subTest(model=model, content=content[:40]):
                    result = request_cloud_ocr(model, 'formula', 'data:image/png;base64,t', 'fake', 2,
                                               post=Mock(return_value=response))
                    self.assertEqual(result['ocr_error'], code)
                    self.assertEqual(result['usage'], response['usage'])
                    self.assertNotIn('text', result)
        for model, data, code in [
            ('gpt-6-luna', responses('ignore', message_type='refusal'), 'refused'),
            ('gpt-6-luna', {'status': 'incomplete', 'incomplete_details': {'reason': 'max_output_tokens'}}, 'truncated'),
            ('gpt-6-luna', {'status': 'failed'}, 'service'),
            ('deepseek-flash', chat('{"t":"partial"}', 'length'), 'truncated'),
            ('deepseek-flash', chat('{"t":"partial"}', 'content_filter'), 'refused'),
            ('deepseek-flash', chat('{"t":"partial"}', 'aborted'), 'service'),
        ]:
            with self.subTest(model=model, code=code):
                result = request_cloud_ocr(model, 'formula', 'data:image/png;base64,t', 'fake', 2,
                                           post=Mock(return_value=data))
                self.assertEqual(result['ocr_error'], code)
                self.assertNotIn('text', result)


class WorkerContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'fixture.png'
        self.path.write_bytes(tiny_png())
        self.plan = dict(model='deepseek-flash', url=DEEPSEEK_URL, task='formula',
                         input={'kind': 'png', 'path': str(self.path)})
        self.grant = dict(type='grant', request_id=1, timeout_seconds=10.)
        self.calls = []

    def simulate(self, grant=None, post=None):
        first = dict(type='prepare', request_id=1, plan=self.plan)
        frames = [first] if grant is None else [first, grant]
        incoming = io.BytesIO(''.join(json.dumps(frame)+'\n' for frame in frames).encode())
        outgoing = io.BytesIO()

        def credentials(url, send):
            self.calls.append(url)
            return send('simulated-only')

        code = run(incoming, outgoing, credential_runner=credentials, post=post)
        self.assertNotIn(b'simulated-only', outgoing.getvalue())
        return code, [json.loads(line) for line in outgoing.getvalue().splitlines()]

    def test_does_not_access_credentials_without_matched_grant(self):
        post = Mock()
        for grant in (None, {**self.grant, 'request_id': 2}):
            code, frames = self.simulate(grant, post)
            self.assertEqual(code, 1)
            self.assertEqual([frame['type'] for frame in frames], ['prepared', 'error'])
            self.assertFalse(frames[-1]['usage_unknown'])
        self.assertEqual(self.calls, [])
        post.assert_not_called()

    def test_rechecks_model_endpoint_and_image_before_spend(self):
        post = Mock()
        self.plan['model'] = 'deepseek-v4-pro'
        self.assertEqual(self.simulate(self.grant, post)[1][0]['type'], 'error')
        self.plan.update(model='deepseek-flash', url=OPENAI_URL)
        self.assertEqual(self.simulate(self.grant, post)[1][0]['type'], 'error')
        self.plan['url'] = DEEPSEEK_URL
        self.path.write_bytes(b'not a PNG')
        self.assertEqual(self.simulate(self.grant, post)[1][0]['type'], 'error')
        self.assertEqual(self.calls, [])
        post.assert_not_called()

    def test_worker_passes_usage_for_a_provider_refusal(self):
        post = Mock(return_value=chat('', 'content_filter'))
        code, frames = self.simulate(self.grant, post)
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, [DEEPSEEK_URL])
        result = frames[-1]['result']
        self.assertEqual(result['ocr_error'], 'refused')
        self.assertEqual(result['usage']['prompt_tokens'], 300)
        self.assertNotIn('image_data_url', frames[0])


if __name__ == '__main__':
    unittest.main()
