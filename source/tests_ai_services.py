"""AI protocol, privacy and pricing tests; HTTP fixtures bind only loopback."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest
from unittest.mock import patch

import ai_client
from ai_client import AIError, chat, respond
from ai_usage import estimate_cost, estimate_request_cost, usage_summary


class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        self.server.requests.append({'path': self.path, 'authorization': self.headers.get('Authorization'),
                                     'body': json.loads(body)})
        status, headers, result = self.server.reply
        raw = result if isinstance(result, bytes) else json.dumps(result).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw)))
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.server.requests.append({'path': self.path, 'authorization': self.headers.get('Authorization')})
        self.send_response(200)
        self.end_headers()


@contextmanager
def endpoint(result, status=200, headers=None):
    server = ThreadingHTTPServer(('127.0.0.1', 0), FixtureHandler)
    server.requests = []
    server.reply = (status, headers or {}, result)
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .01}, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_address[1]}/v1', server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


MESSAGES = [{'role': 'user', 'content': 'Explain the selected equation.'}]
CHAT_REPLY = {'model': 'local-model', 'choices': [{'finish_reason': 'stop',
               'message': {'role': 'assistant', 'content': 'A local response.'}}],
              'usage': {'prompt_tokens': 20, 'completion_tokens': 5}}


class AITransportTests(unittest.TestCase):
    def test_chat_strips_key_preserves_usage_and_allowed_local_ocr_parameters(self):
        with endpoint(CHAT_REPLY) as (base, server):
            result = chat(base, ' \t fixture-key \n', ' Xiaomi-OCR-0 ', MESSAGES,
                          extra_payload={'temperature': 0, 'max_tokens': 2048,
                                         'chat_template_kwargs': {'enable_thinking': False}})
        self.assertEqual(server.requests[0]['authorization'], 'Bearer fixture-key')
        self.assertEqual(server.requests[0]['path'], '/v1/chat/completions')
        self.assertEqual(server.requests[0]['body']['model'], 'Xiaomi-OCR-0')
        self.assertFalse(server.requests[0]['body']['chat_template_kwargs']['enable_thinking'])
        self.assertEqual(result['usage'], CHAT_REPLY['usage'])
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['service_tier'], 'default')

    def test_deepseek_keeps_requested_alias_and_disabled_thinking(self):
        reply = dict(CHAT_REPLY, model='deepseek-v4-flash',
                     usage={'prompt_tokens': 100, 'completion_tokens': 20, 'prompt_cache_hit_tokens': 40})
        with endpoint(reply) as (base, server):
            result = chat(base, 'fixture-key', 'deepseek-v4-flash', MESSAGES,
                          extra_payload={'thinking': {'type': 'disabled'}, 'reasoning_effort': 'low'})
        self.assertEqual(server.requests[0]['body']['model'], 'deepseek-v4-flash')
        self.assertEqual(server.requests[0]['body']['thinking'], {'type': 'disabled'})
        self.assertEqual(usage_summary(result['usage'])['cached_read_tokens'], 40)

    def test_openai_catalog_uses_supported_reasoning_and_cache_parameters(self):
        for model, effort in [('gpt-6.1-terra', 'none'), ('gpt-6.1-sol', 'low'),
                              ('gpt-6-astra', 'low'), ('gpt-6-luna', 'none')]:
            with self.subTest(model=model), endpoint({'output': [], 'status': 'completed'}) as (base, server):
                respond(base, 'fixture-key', model, MESSAGES, reasoning='none', cache_mode='explicit')
                request = server.requests[0]['body']
                self.assertEqual(request['model'], model)
                self.assertEqual(request['reasoning'], {'effort': effort})
                self.assertEqual(request['prompt_cache_options'], {'mode': 'explicit', 'ttl': '30m'})
                self.assertFalse(request['store'])
                self.assertEqual(request['service_tier'], 'default')

    def test_deepseek_pro_rejects_images_locally_but_preserves_text_model_id(self):
        messages = [{'role': 'user', 'content': [
            {'type': 'text', 'text': 'Explain this page'},
            {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,fixture'}}]}]
        with endpoint(CHAT_REPLY) as (base, server):
            for request in (chat, respond):
                with self.subTest(protocol=request.__name__), self.assertRaisesRegex(AIError, '仅支持文本') as raised:
                    request(base, 'fixture-key', 'deepseek-v4-pro', messages)
                self.assertFalse(raised.exception.usage_unknown)
            self.assertEqual(server.requests, [])
            chat(base, 'fixture-key', 'deepseek-v4-pro', MESSAGES,
                 extra_payload={'thinking': {'type': 'disabled'}})
            self.assertEqual(server.requests[0]['body']['model'], 'deepseek-v4-pro')
            self.assertEqual(server.requests[0]['body']['thinking'], {'type': 'disabled'})

    def test_responses_converts_images_tools_and_preserves_usage(self):
        usage = {'input_tokens': 1000, 'output_tokens': 100,
                 'input_tokens_details': {'cached_tokens': 200, 'cache_write_tokens': 0}}
        reply = {'model': 'gpt-6.1-terra', 'status': 'completed', 'usage': usage,
                 'service_tier': 'default', 'output': [
                     {'type': 'reasoning', 'summary': []},
                     {'type': 'message', 'content': [{'type': 'output_text', 'text': 'The diagram is visible.'}]},
                     {'type': 'function_call', 'call_id': 'call-local', 'name': 'add_note',
                      'arguments': '{"page":1,"text":"review"}'}]}
        messages = [{'role': 'system', 'content': 'Read the page; propose edits only.'},
                    {'role': 'user', 'content': [{'type': 'text', 'text': 'Explain this.'},
                     {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,AAAA', 'detail': 'high'}}]}]
        with endpoint(reply) as (base, server):
            result = respond(base, 'fixture-key', 'gpt-6.1-terra', messages, ai_client.TOOL_SCHEMAS[:1],
                             max_output_tokens=1024, reasoning='low', cache_mode='explicit')
        body = server.requests[0]['body']
        self.assertEqual(server.requests[0]['path'], '/v1/responses')
        self.assertFalse(body['store'])
        self.assertFalse(body['stream'])
        self.assertEqual(body['service_tier'], 'default')
        self.assertEqual(body['input'][1]['content'][0]['type'], 'input_text')
        self.assertEqual(body['input'][1]['content'][1],
                         {'type': 'input_image', 'image_url': 'data:image/png;base64,AAAA', 'detail': 'high'})
        self.assertEqual(body['prompt_cache_options'], {'mode': 'explicit', 'ttl': '30m'})
        self.assertEqual(body['reasoning'], {'effort': 'low'})
        self.assertEqual(body['tools'][0]['name'], 'add_text')
        self.assertFalse(body['tools'][0]['strict'])
        self.assertNotIn('function', body['tools'][0])
        self.assertEqual(result['content'], 'The diagram is visible.')
        self.assertEqual(result['tool_calls'][0]['id'], 'call-local')
        self.assertEqual(result['tool_calls'][0]['function']['name'], 'add_note')
        self.assertEqual(result['usage'], usage)

    def test_reported_responses_tier_drives_cost_while_request_remains_standard(self):
        reply = {'model': 'gpt-6-astra', 'service_tier': 'ultrafast', 'output': [],
                 'usage': {'input_tokens': 1_000, 'output_tokens': 100}}
        with endpoint(reply) as (base, server):
            result = respond(base, 'fixture-key', 'gpt-6-astra', MESSAGES)
        self.assertEqual(server.requests[0]['body']['service_tier'], 'default')
        estimate = estimate_request_cost(result['model'], result['usage'], result['service_tier'])
        self.assertEqual(estimate.currency, 'USD')
        self.assertAlmostEqual(estimate.amount, .09)

    def test_generic_responses_omits_terra_only_settings_and_converts_tool_history(self):
        messages = [dict(role='assistant', content=None, tool_calls=[
            {'id': 'call-1', 'type': 'function', 'function': {'name': 'read_page', 'arguments': '{"page":1}'}}]),
            dict(role='tool', tool_call_id='call-1', content='page text')]
        with endpoint({'output': [], 'status': 'incomplete'}) as (base, server):
            result = respond(base + '/chat/completions', '', 'other-model', messages)
        body = server.requests[0]['body']
        self.assertNotIn('reasoning', body)
        self.assertNotIn('prompt_cache_options', body)
        self.assertEqual(body['input'][0]['type'], 'function_call')
        self.assertEqual(body['input'][1], {'type': 'function_call_output', 'call_id': 'call-1', 'output': 'page text'})
        self.assertEqual(result['status'], 'incomplete')
        self.assertIsNone(result['usage'])

    def test_error_body_never_echoes_raw_or_stripped_key_or_document(self):
        raw_key = '  fixture-sensitive-key  '
        response = {'error': f'bad {raw_key} fixture-sensitive-key private PDF paragraph'}
        with endpoint(response, status=401) as (base, server):
            with self.assertRaises(AIError) as raised:
                chat(base, raw_key, 'model', MESSAGES)
        message = str(raised.exception)
        self.assertIn('401', message)
        self.assertNotIn('fixture-sensitive-key', message)
        self.assertNotIn('private PDF', message)
        self.assertEqual(len(server.requests), 1)

    def test_redirect_never_forwards_authorization_or_document_to_target(self):
        with endpoint(CHAT_REPLY) as (target, sink):
            with endpoint({}, status=307, headers={'Location': target + '/capture'}) as (base, first):
                with self.assertRaises(AIError) as raised:
                    respond(base, 'fixture-key', 'gpt-6.1-terra', MESSAGES)
        self.assertIn('重定向', str(raised.exception))
        self.assertEqual(len(first.requests), 1)
        self.assertFalse(sink.requests)

    def test_plain_http_is_only_allowed_for_literal_loopback_or_localhost(self):
        for host in ('example.com', 'localhost.example.com', '127.1', '2130706433', '192.168.1.2'):
            with self.subTest(host=host), self.assertRaises(AIError):
                chat('http://' + host + '/v1', 'fixture-key', 'model', MESSAGES)
        for url in ('http://localhost:8000/v1', 'http://127.0.0.1:8000/v1', 'http://[::1]:8000/v1'):
            self.assertTrue(ai_client._endpoint(url, '/responses')[1])

    def test_url_userinfo_queries_fragments_and_header_injection_are_rejected(self):
        for url in ('https://u:p@example.com/v1', 'https://@example.com/v1',
                    'https://example.com/v1?key=secret', 'https://example.com/v1#fragment',
                    'https://example.com/v1?', 'https://example.com:invalid/v1'):
            with self.subTest(url=url), self.assertRaises(AIError):
                chat(url, 'fixture-key', 'model', MESSAGES)
        with endpoint(CHAT_REPLY) as (base, server):
            with self.assertRaises(AIError):
                chat(base, 'fixture-key\r\nX-Header: value', 'model', MESSAGES)
            self.assertFalse(server.requests)

    def test_local_requests_ignore_http_proxy_environment(self):
        with endpoint(CHAT_REPLY) as (base, server), patch.dict('os.environ', {
                'HTTP_PROXY': 'http://127.0.0.1:1', 'http_proxy': 'http://127.0.0.1:1',
                'NO_PROXY': '', 'no_proxy': ''}):
            self.assertEqual(chat(base, '', 'model', MESSAGES)['content'], 'A local response.')
        self.assertEqual(len(server.requests), 1)

    def test_no_retry_and_no_response_body_or_trace_details_on_provider_failure(self):
        with endpoint({'error': 'secret document content'}, status=503) as (base, server):
            with self.assertRaises(AIError) as raised:
                chat(base, 'fixture-key', 'model', MESSAGES)
        self.assertEqual(len(server.requests), 1)
        self.assertNotIn('secret', str(raised.exception))

    def test_size_context_output_and_extra_parameters_fail_before_network(self):
        with endpoint(CHAT_REPLY) as (base, server):
            with patch.object(ai_client, 'MAX_INPUT_TEXT_CHARS', 10), self.assertRaises(AIError):
                chat(base, '', 'model', MESSAGES)
            with self.assertRaises(AIError):
                respond(base, '', 'gpt-6.1-terra', MESSAGES, max_output_tokens=0)
            with self.assertRaises(AIError):
                chat(base, '', 'model', MESSAGES, extra_payload={'messages': []})
            with patch.object(ai_client, 'MAX_REQUEST_BYTES', 10), self.assertRaises(AIError):
                chat(base, '', 'model', MESSAGES)
            self.assertFalse(server.requests)

    def test_malformed_or_oversized_response_is_bounded_and_sanitized(self):
        with endpoint(b'not-json private-document fixture-key') as (base, _):
            with self.assertRaises(AIError) as raised:
                chat(base, 'fixture-key', 'model', MESSAGES)
            self.assertNotIn('private-document', str(raised.exception))
        with endpoint(b'x' * 200) as (base, _), patch.object(ai_client, 'MAX_RESPONSE_BYTES', 64):
            with self.assertRaisesRegex(AIError, '过大'):
                chat(base, '', 'model', MESSAGES)


class AIUsageTests(unittest.TestCase):
    def test_cache_writes_are_disjoint_not_additional_input_charges(self):
        usage = {'input_tokens': 12000, 'output_tokens': 200,
                 'input_tokens_details': {'cached_tokens': 4000, 'cache_write_tokens': 7000,
                  'cache_write_tokens_details': {'ttl_30m_tokens': 3000, 'ttl_12h_tokens': 4000}}}
        summary = usage_summary(usage)
        self.assertEqual(summary['ordinary_input_tokens'], 1000)
        self.assertEqual(summary['cached_read_tokens'], 4000)
        self.assertAlmostEqual(estimate_cost('gpt-6.1-terra', usage),
                               (1000 + 4000 * .05 + 3000 * 1.25 + 4000 * 2.5 + 200 * 5) / 1_000_000)

    def test_long_context_multiplier_applies_to_full_input_and_output(self):
        usage = {'input_tokens': 300000, 'output_tokens': 1000,
                 'input_tokens_details': {'cached_tokens': 100000, 'cache_write_tokens': 100000,
                  'cache_write_tokens_details': {'ttl_30m_tokens': 100000, 'ttl_12h_tokens': 0}}}
        normal_input = 100000 + 100000 * .05 + 100000 * 1.25
        expected = (normal_input * 2 + 1000 * 5 * 1.5) / 1_000_000
        self.assertAlmostEqual(estimate_cost('gpt-6.1-terra', usage), expected)
        self.assertAlmostEqual(estimate_cost('gpt-6.1-terra', usage, 'flex'), expected / 2)
        self.assertAlmostEqual(estimate_cost('gpt-6.1-terra', usage, 'fast'), expected * 2)
        boundary = {'input_tokens': 272000, 'output_tokens': 1000}
        self.assertAlmostEqual(estimate_cost('gpt-6.1-terra', boundary), .277)

    def test_missing_or_unknown_usage_is_not_reported_as_free(self):
        for usage in (None, {}, {'input_tokens': 100}, {'input_tokens': -1, 'output_tokens': 1}):
            self.assertIsNone(usage_summary(usage))
            self.assertIsNone(estimate_cost('gpt-6.1-terra', usage))
        self.assertIsNone(estimate_cost('unknown-model', {'input_tokens': 100, 'output_tokens': 20}))
        positive_unknown_ttl = {'input_tokens': 1000, 'output_tokens': 1,
                                'input_tokens_details': {'cache_write_tokens': 500}}
        self.assertIsNone(estimate_cost('gpt-6.1-terra', positive_unknown_ttl))
        self.assertEqual(usage_summary(positive_unknown_ttl)['cache_write_tokens'], 500)

    def test_deepseek_aliases_use_conservative_peak_price_and_cache_hit_usage(self):
        usage = {'prompt_tokens': 1000, 'completion_tokens': 100, 'prompt_cache_hit_tokens': 200}
        expected = (800 * 2 + 200 * .04 + 100 * 8) / 1_000_000
        for model in ('deepseek-flash', 'deepseek-v4-flash', 'deepseek-v4-flash-vision-exp'):
            self.assertAlmostEqual(estimate_cost(model, usage), expected)
        alternative = {'prompt_tokens': 1000, 'completion_tokens': 100,
                       'prompt_tokens_details': {'cached_tokens': 200}}
        self.assertEqual(usage_summary(usage), usage_summary(alternative))


if __name__ == '__main__':
    unittest.main(verbosity=2)
