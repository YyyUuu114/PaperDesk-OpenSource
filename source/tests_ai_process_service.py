"""Real owned processes + synthetic PDFs + loopback HTTP, never stored keys."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import pymupdf as fitz
from PySide6.QtCore import QEventLoop, QTimer, QProcess
from PySide6.QtWidgets import QApplication
from agent_context import AgentContext, PENDING_REGION, apply_prepared
from ai_process_service import AiProcessService
from ai_worker import PLACEHOLDER

APP = QApplication.instance() or QApplication([])
QA = Path(__file__).resolve().parents[1]/'.build/qa/ai_process_service'
QA.mkdir(parents=True, exist_ok=True)


def wait_for(predicate, timeout=8):
    end = time.monotonic()+timeout
    while not predicate():
        if time.monotonic() >= end:
            raise AssertionError('Owned worker did not reach requested state')
        loop = QEventLoop()
        QTimer.singleShot(5, loop.quit)
        loop.exec()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        server = self.server
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        server.requests.append((self.path, body))
        server.arrived.set()
        if server.mode == 'blocked':
            server.release.wait(8)
        if server.mode == 'disconnect':
            self.connection.close()
            return
        if self.path.endswith('/responses'):
            value = dict(status='completed', output=[{'type':'message', 'content':[
                {'type':'output_text', 'text':'synthetic answer'}]}], usage={'input_tokens':40,'output_tokens':3})
        else:
            value = dict(choices=[{'message':{'role':'assistant','content':'synthetic answer'}}],
                         usage={'prompt_tokens':40,'completion_tokens':3})
        data = json.dumps(value).encode()
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            if server.mode == 'drip':
                for byte in data:
                    if server.release.wait(.08):
                        return
                    self.wfile.write(bytes([byte]))
                    self.wfile.flush()
            else:
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass


class AiProcessTests(unittest.TestCase):
    def setUp(self):
        self.files = tempfile.TemporaryDirectory(dir=QA)
        self.root = Path(self.files.name)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.server.mode = 'normal'
        self.server.requests = []
        self.server.arrived = threading.Event()
        self.server.release = threading.Event()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.path = self.root/'synthetic.pdf'
        with fitz.open() as doc:
            page = doc.new_page(width=350,height=250)
            page.insert_text((30,50),'Original synthetic page')
            page.set_rotation(90)
            doc.save(self.path)
        self.service = AiProcessService(temp_root=self.root/'jobs', total_timeout_ms=6000,
                                       prepare_timeout_ms=4000, network_timeout_ms=3000)
        self.prepared = []
        self.settled = []
        self.service.prepared.connect(lambda i,p:self.prepared.append((i,p)))
        self.service.settled.connect(lambda i,p:self.settled.append((i,p)))
        self.fixture('normal')

    def tearDown(self):
        self.service.shutdown(1500)
        self.server.release.set()
        self.server.shutdown()
        self.server.server_close()
        self.files.cleanup()

    def fixture(self, mode):
        # Python-only injected fixture; production CLI has no test/key flag.
        path = self.root/'fixture_worker.py'
        prefix = 'import os,sys,time\nimport ai_worker\n'
        if mode == 'normal':
            body = "raise SystemExit(ai_worker.main(credential_runner=lambda url,send:send('synthetic-fixture-key')))\n"
        elif mode == 'tools':
            record = str(self.root / 'tool_requests.jsonl')
            body = f'''import ai_client,json
def reply(base, key, route, payload, timeout):
    with open({record!r}, 'a', encoding='utf8') as log:
        log.write(json.dumps([route, payload])+'\\n')
    func = dict(name='note', arguments=json.dumps(dict(page=1, point=[40,75], text='synthetic note')))
    if route == '/responses':
        return {{'status':'completed', 'output':[{{'type':'message', 'content':[
            {{'type':'output_text', 'text':'synthetic answer'}}]}},
            dict(type='function_call', call_id='synthetic', **func)]}}
    message = dict(role='assistant', content='synthetic answer',
                   tool_calls=[dict(type='function', id='synthetic', function=func)])
    return dict(choices=[dict(message=message)])
ai_client._post = reply
raise SystemExit(ai_worker.main(credential_runner=lambda url, send: send('synthetic-fixture-key')))
'''
        elif mode == 'missing_key':
            body = "def missing(url,send):\n raise RuntimeError('NO REAL KEY READ')\nraise SystemExit(ai_worker.main(credential_runner=missing))\n"
        elif mode == 'prepare_hang':
            body = "def hang(*args):\n time.sleep(60)\nai_worker.prepare_image=hang\nraise SystemExit(ai_worker.main(credential_runner=lambda *a:None))\n"
        elif mode == 'memory':
            body = "def fail(*args):\n raise MemoryError\nai_worker.prepare_image=fail\nraise SystemExit(ai_worker.main(credential_runner=lambda *a:None))\n"
        elif mode == 'malformed':
            body = "sys.stdout.write('not json\\n');sys.stdout.flush();time.sleep(60)\n"
        elif mode == 'oversized':
            body = "sys.stdout.write('x'*(ai_worker.MAX_FRAME+1));sys.stdout.flush();time.sleep(60)\n"
        elif mode == 'exit':
            body = 'os._exit(9)\n'
        elif mode == 'pid_hang':
            body = f"open({str(self.root/'pid.txt')!r},'w').write(str(os.getpid()))\ntime.sleep(60)\n"
        else:
            raise AssertionError(mode)
        path.write_text(prefix+body, encoding='utf8')
        command = ('import runpy,sys;sys.path[:]=%r;runpy.run_path(%r,run_name="__main__")'
                   % (list(sys.path), str(path)))
        self.service._command = lambda:(getattr(sys,'_base_executable',sys.executable), ['-c', command])

    def plan(self, image=False, protocol='responses'):
        value = dict(url=f'http://127.0.0.1:{self.server.server_port}/v1',
            model='gpt-6.1-terra' if protocol=='responses' else 'deepseek-flash', protocol=protocol,
            messages=[{'role':'user','content':[{'type':'text','text':'Explain fixture'}]}],
            output_limit=256, cache_mode='explicit', reasoning='none', source=None, page=None, image_slot=None)
        if image:
            stat = self.path.stat()
            value.update(source=dict(path=str(self.path), password='', expected_fingerprint=[
                stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,hashlib.sha256(self.path.read_bytes()).hexdigest()]),
                page=0,image_slot=[0,1])
            value['messages'][0]['content'].append({'type':'image_url','image_url':{'url':PLACEHOLDER}})
        return value

    def launch(self, plan=None, **kwargs):
        request_id = self.service.start(plan or self.plan(), **kwargs)
        wait_for(lambda:self.prepared or self.settled)
        return request_id

    def terminal(self):
        wait_for(lambda:self.settled)
        wait_for(lambda:not self.service._retired)
        self.assertEqual(len(self.settled),1)
        return self.settled[0][1]

    def test_prepared_image_pixels_grant_and_existing_protocol(self):
        plan = self.plan(image=True)
        lease = self.path.open('rb')
        request_id = self.launch(plan,source_lease=lease)
        self.assertFalse(self.settled)
        self.assertTrue(lease.closed)
        self.assertEqual(self.server.requests,[])
        png = base64.b64decode(self.prepared[0][1]['image_data_url'].split(',',1)[1])
        with fitz.open(self.path) as doc:
            page = doc[0]
            pix = page.get_pixmap(matrix=fitz.Matrix(1.6,1.6),colorspace=fitz.csRGB,alpha=False)
            self.assertEqual(fitz.Pixmap(png).samples,pix.samples)
        # Parent's pending/history remains a placeholder until explicitly filled.
        self.assertEqual(plan['messages'][0]['content'][1]['image_url']['url'],PLACEHOLDER)
        self.assertTrue(self.service.grant(request_id))
        result = self.terminal()
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['result']['content'],'synthetic answer')
        self.assertFalse(result['usage_unknown'])
        self.assertTrue(result['may_have_billed'])
        body = self.server.requests[0][1]
        self.assertEqual(body['prompt_cache_options'],{'mode':'explicit','ttl':'30m'})
        self.assertEqual(body['max_output_tokens'],256)
        self.assertNotIn('tools',body)
        self.assertEqual(body['input'][0]['content'][1]['image_url'],self.prepared[0][1]['image_data_url'])

    def test_multiple_region_crops_are_prepared_over_ipc_and_sent_only_after_grant(self):
        plan = self.plan(image=True, protocol='chat')
        turn = AgentContext().prepare('Compare the selected areas.', scope='fixture', region_count=3, region_vision=True)
        rects = [(10, 10, 80, 40), (80, 40, 150, 80), (20, 100, 140, 130)]
        plan.update(messages=turn.messages, image_slot=None, agent=dict(mode='regions', vision=True, limit=32000,
            regions=[dict(slot=slot, page=0, rect=rect) for slot, rect in zip(turn.region_slots, rects)]))
        lease = self.path.open('rb')
        request_id = self.launch(plan, source_lease=lease)
        self.assertTrue(lease.closed)
        self.assertEqual(self.server.requests, [])
        prepared = self.prepared[0][1]
        self.assertEqual(prepared['agent_delivery'], 'regions')
        self.assertEqual(len(prepared['agent_parts']), 3)
        self.assertEqual(turn.messages[-1]['content'][-1]['text'], PENDING_REGION)
        apply_prepared(turn.messages, prepared)
        self.assertTrue(self.service.grant(request_id))
        self.assertEqual(self.terminal()['status'], 'ok')
        self.assertEqual(len(self.server.requests), 1)
        body = self.server.requests[0][1]
        self.assertEqual(body['messages'], turn.messages)
        self.assertEqual(sum(part['type'] == 'image_url' for part in body['messages'][-1]['content']), 3)

    def test_text_only_chat_keeps_thinking_and_output_rules(self):
        request_id=self.launch(self.plan(protocol='chat'))
        self.assertIsNone(self.prepared[0][1]['image_data_url'])
        self.service.grant(request_id)
        self.assertEqual(self.terminal()['status'],'ok')
        body=self.server.requests[0][1]
        self.assertEqual(body['thinking'],{'type':'disabled'})
        self.assertEqual(body['max_tokens'],256)

    def test_native_pdf_tools_use_both_protocols_with_one_request_and_preserve_reply(self):
        self.fixture('tools')
        records = self.root / 'tool_requests.jsonl'
        for protocol in ('responses', 'chat'):
            with self.subTest(protocol=protocol):
                self.prepared.clear()
                self.settled.clear()
                records.unlink(missing_ok=True)
                plan = self.plan(protocol=protocol)
                plan['pdf_tools'] = {'enabled': True, 'page': 1, 'page_size': [350, 250]}
                request_id = self.launch(plan)
                self.assertFalse(records.exists())
                self.assertTrue(self.service.grant(request_id))
                result = self.terminal()['result']
                self.assertEqual(result['edit_action'], {'op': 'note', 'page': 1, 'point': [40, 75],
                                                        'text': 'synthetic note'})
                self.assertEqual(result['content'], 'synthetic answer')
                self.assertNotIn('tool_calls', result)
                [(route, body)] = [json.loads(row) for row in records.read_text(encoding='utf8').splitlines()]
                if protocol == 'responses':
                    self.assertEqual(route, '/responses')
                    self.assertFalse(body['parallel_tool_calls'])
                    tools = body['tools']
                else:
                    self.assertEqual(route, '/chat/completions')
                    tools = [tool['function'] for tool in body['tools']]
                self.assertEqual({tool['name'] for tool in tools}, {'highlight_region', 'highlight_line',
                                                                 'note', 'text_box', 'formula'})

    def test_no_tool_authorization_ignores_unsolicited_calls_and_keeps_old_wire(self):
        self.fixture('tools')
        request_id = self.launch()
        self.assertTrue(self.service.grant(request_id))
        result = self.terminal()['result']
        self.assertEqual(result['content'], 'synthetic answer')
        self.assertNotIn('edit_action', result)
        self.assertNotIn('tool_calls', result)
        [(_, body)] = [json.loads(row) for row in (self.root / 'tool_requests.jsonl').read_text().splitlines()]
        self.assertNotIn('tools', body)

    def test_tool_schema_over_context_limit_is_rejected_before_grant(self):
        plan = self.plan()
        plan['pdf_tools'] = {'enabled': True, 'page': 1, 'page_size': [350, 250], 'limit': 700}
        request_id = self.launch(plan)
        result = self.terminal()
        self.assertEqual(result.get('error_code'), 'agent_context_large')
        self.assertFalse(self.service.grant(request_id))
        self.assertFalse(result['may_have_billed'])
        self.assertEqual(self.server.requests, [])

    def test_cancel_before_grant_sends_nothing_and_is_exactly_once(self):
        request_id=self.launch()
        self.assertTrue(self.service.cancel(request_id))
        self.assertFalse(self.service.cancel(request_id))
        self.assertFalse(self.service.grant(request_id))
        result=self.terminal()
        self.assertEqual(result['status'],'cancelled')
        self.assertFalse(result['may_have_billed']);self.assertFalse(result['usage_unknown'])
        self.assertEqual(self.server.requests,[])

    def test_cancel_during_network_keeps_heartbeat_and_marks_unknown(self):
        self.server.mode='blocked'
        request_id=self.launch();self.service.grant(request_id)
        wait_for(self.server.arrived.is_set)
        heartbeats=[];timer=QTimer();timer.timeout.connect(lambda:heartbeats.append(1));timer.start(10)
        wait_for(lambda:len(heartbeats)>=4)
        started=time.monotonic();self.service.cancel(request_id)
        result=self.terminal();timer.stop()
        self.assertLess(time.monotonic()-started,1.5)
        self.assertEqual(result['status'],'cancelled');self.assertTrue(result['usage_unknown'])
        self.assertEqual(len(self.server.requests),1)

    def test_slow_drip_cannot_extend_parent_overall_deadline(self):
        self.server.mode='drip'
        self.service.total_timeout_ms=1200
        self.service.network_timeout_ms=5000
        request_id=self.launch();self.service.grant(request_id)
        result=self.terminal()
        self.assertEqual(result['status'],'timeout');self.assertTrue(result['usage_unknown'])
        self.assertEqual(len(self.server.requests),1)

    def test_prepare_hang_times_out_without_network(self):
        self.fixture('prepare_hang');self.service.prepare_timeout_ms=600
        self.launch(self.plan(image=True))
        result=self.terminal()
        self.assertEqual(result['status'],'timeout');self.assertFalse(result['usage_unknown'])
        self.assertEqual(self.server.requests,[])

    def test_owned_pid_is_actual_worker_and_shutdown_is_bounded(self):
        self.fixture('pid_hang')
        self.service.start(self.plan())
        wait_for(lambda:(self.root/'pid.txt').exists())
        process=self.service._active
        self.assertEqual(int((self.root/'pid.txt').read_text()),process.processId())
        start=time.monotonic();self.assertTrue(self.service.shutdown(1000))
        self.assertLess(time.monotonic()-start,1.5)
        self.assertEqual(self.settled[0][1]['status'],'cancelled')

    def test_service_can_resume_after_an_abandoned_window_close(self):
        request_id = self.launch()
        self.assertTrue(self.service.shutdown())
        self.assertTrue(self.service.resume())
        self.prepared.clear()
        self.settled.clear()
        next_id = self.launch()
        self.assertGreater(next_id, request_id)
        self.assertTrue(self.service.grant(next_id))
        self.assertEqual(self.terminal()['status'], 'ok')
        self.assertEqual(len(self.server.requests), 1)

    def test_cancel_while_start_is_queued_never_launches(self):
        lease=self.path.open('rb')
        request_id=self.service.start(self.plan(),source_lease=lease)
        self.service.cancel(request_id)
        self.terminal();self.assertTrue(lease.closed)
        self.assertEqual(self.server.requests,[])
        self.assertFalse(list((self.root/'jobs').iterdir()))

    def test_missing_credential_override_is_known_unsent_after_grant(self):
        self.fixture('missing_key');request_id=self.launch();self.service.grant(request_id)
        result=self.terminal()
        self.assertEqual(result['status'],'error');self.assertTrue(result['may_have_billed'])
        self.assertFalse(result['usage_unknown']);self.assertEqual(self.server.requests,[])

    def test_source_fingerprint_prevents_external_replacement(self):
        plan=self.plan(image=True)
        with fitz.open() as doc:
            doc.new_page().insert_text((20,40),'External replacement');doc.save(self.root/'other.pdf')
        (self.root/'other.pdf').replace(self.path)
        self.launch(plan)
        result=self.terminal()
        self.assertEqual(result['status'],'error');self.assertFalse(self.prepared)
        self.assertFalse(result['usage_unknown']);self.assertEqual(self.server.requests,[])

    def test_encrypted_pdf_password_is_stdin_only_and_cleaned_before_network(self):
        secret='synthetic-pdf-password'
        with fitz.open() as doc:
            doc.new_page().insert_text((20,40),'Encrypted fixture')
            doc.save(self.root/'encrypted.pdf',encryption=fitz.PDF_ENCRYPT_AES_256,user_pw=secret,owner_pw=secret)
        self.path=self.root/'encrypted.pdf'
        plan=self.plan(image=True);plan['source']['password']=secret
        request_id=self.launch(plan)
        self.assertFalse(self.settled)
        self.assertFalse(list((self.root/'jobs').glob('**/*.pdf')))
        self.assertNotIn(secret,' '.join(self.service._active.arguments()))
        self.service.cancel(request_id);self.terminal()

    def test_malformed_oversized_and_crashed_children_settle_once(self):
        for mode in ('malformed','oversized','exit'):
            with self.subTest(mode=mode):
                self.fixture(mode);self.prepared.clear();self.settled.clear()
                self.launch();result=self.terminal()
                self.assertIn(result['status'],('error','crashed'))
                self.assertFalse(result['usage_unknown']);self.assertFalse(self.service.busy)

    def test_api_key_field_rejected_before_ipc_and_lease_released(self):
        plan=self.plan();plan['api_key']='synthetic-forbidden-key'
        lease=self.path.open('rb')
        with self.assertRaises(ValueError):self.service.start(plan,source_lease=lease)
        self.assertTrue(lease.closed);self.assertFalse(self.service.busy)

    def test_starting_cancel_and_second_start_preserve_single_owner(self):
        states=[]
        first=self.service.start(self.plan())
        process=self.service._active
        def cancel_starting(state):
            if state == QProcess.ProcessState.Starting:
                states.append(state)
                self.service.cancel(first)
        process.stateChanged.connect(cancel_starting)
        lease=self.path.open('rb')
        with self.assertRaises(RuntimeError):self.service.start(self.plan(),source_lease=lease)
        self.assertTrue(lease.closed)
        self.assertEqual(self.service.current_request_id,first)
        result=self.terminal()
        self.assertEqual(states,[QProcess.ProcessState.Starting])
        self.assertEqual(result['status'],'cancelled');self.assertFalse(result['usage_unknown'])

    def test_worker_memory_error_and_startup_missing_binary_are_safe(self):
        self.fixture('memory');self.launch(self.plan(image=True))
        self.assertEqual(self.terminal()['status'],'error')
        self.assertEqual(self.server.requests,[])
        self.settled.clear();self.prepared.clear()
        self.service._command=lambda:(str(self.root/'missing-worker.exe'),[])
        self.launch();result=self.terminal()
        self.assertEqual(result['status'],'error');self.assertFalse(result['usage_unknown'])

    def test_parent_json_memory_error_settles_without_hanging(self):
        with patch('ai_process_service.json.loads',side_effect=MemoryError):
            self.launch();result=self.terminal()
        self.assertEqual(result['status'],'error');self.assertFalse(result['usage_unknown'])
        self.assertEqual(self.server.requests,[])


if __name__=='__main__':
    unittest.main()
