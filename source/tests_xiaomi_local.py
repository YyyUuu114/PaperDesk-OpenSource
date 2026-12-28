"""Real session subprocesses with an injected fake model; no torch/network/model load."""
import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import pymupdf as fitz
from ocr import OCRError
import xiaomi_local

QA = Path(__file__).resolve().parents[1] / '.build/qa/xiaomi_local'
RUNNER = Path(__file__).resolve().parents[1] / 'ocr-runtime/runner.py'


class LocalOCRTests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        self.files = tempfile.TemporaryDirectory(prefix='session-test-', dir=QA)
        self.root = Path(self.files.name)
        self.model = self.root / 'model'
        self.model.mkdir()
        (self.model / 'config.json').write_text('{}', encoding='utf-8')
        self.png = self.root / 'image.png'
        with fitz.open() as document:
            page = document.new_page(width=240, height=160)
            page.insert_text((20, 60), 'Voltage = 12 V', fontsize=14)
            page.get_pixmap(alpha=False).save(self.png)
        self.runner = self.root / 'fake_runner.py'
        self.runner.write_text('''import argparse, importlib.util, json, os, sys, time
from pathlib import Path
spec=importlib.util.spec_from_file_location('real_runner', ''' + repr(str(RUNNER)) + ''')
r=importlib.util.module_from_spec(spec); spec.loader.exec_module(r)
p=argparse.ArgumentParser()
p.add_argument('--session', action='store_true')
for name in ('session-dir','model','threads'): p.add_argument('--'+name)
a=p.parse_args()
root=Path(a.model)
def behavior():
    f=root/'behavior.json'
    return json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
class FakeRuntime:
    def __init__(self, model, threads):
        with (root/'loads.jsonl').open('a') as log:
            log.write(json.dumps({'pid':os.getpid(),'prefix':sys.prefix,'executable':sys.executable,'threads':threads,'env':{k:os.environ.get(k) for k in ('TEMP','TMP','HF_HOME','HF_HUB_CACHE','TORCH_HOME','HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','CUDA_VISIBLE_DEVICES')}})+'\\n')
        print('model diagnostic: 中文', flush=True)
        os.write(1, b'native model stdout\\n')
        time.sleep(behavior().get('load_sleep',0))
        if behavior().get('load_error'): raise ValueError('Missing local tokenizer')
        if behavior().get('load_oom'): raise MemoryError()
    def recognize(self, image, task, tokens, cancelled):
        b=behavior()
        (root/'started.json').write_text(json.dumps({'pid':os.getpid(),'image':str(image)}))
        if b.get('noise'): os.write(2, b'x'*200000)
        if b.get('crash'): os._exit(7)
        deadline=time.monotonic()+b.get('sleep',0)
        while time.monotonic()<deadline:
            if cancelled.is_set() and not b.get('ignore_cancel'): raise r.Cancelled()
            time.sleep(.01)
        if b.get('error'): raise ValueError(b['error'])
        if b.get('oom'): raise MemoryError()
        if b.get('read_dependency'): (root/'component.json').read_text(encoding='utf-8')
        return b.get('result',{'text':r'\\[V=IR\\]','lines':[{'rect':[0,0,1,1]}],'has_coordinates':True})
raise SystemExit(r.serve(root,int(a.threads),Path(a.session_dir).resolve(),FakeRuntime))
''', encoding='utf-8')
        self.patch = patch('xiaomi_local._runner_path', return_value=self.runner)
        self.patch.start()
        self.session = xiaomi_local.get_session(sys._base_executable, self.model)

    def tearDown(self):
        xiaomi_local.shutdown_local()
        self.patch.stop()
        self.files.cleanup()

    def behavior(self, **kwargs):
        temporary = self.model / 'behavior-new.json'
        temporary.write_text(json.dumps(kwargs), encoding='utf-8')
        temporary.replace(self.model / 'behavior.json')

    def recognize(self, **kwargs):
        return xiaomi_local.recognize_local(self.png, sys._base_executable, self.model, **kwargs)

    def wait(self, predicate):
        deadline = time.monotonic() + 5
        while not predicate() and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertTrue(predicate())

    def loads(self):
        return [json.loads(line) for line in (self.model / 'loads.jsonl').read_text().splitlines()]

    def protocol_fixture(self, behavior):
        original = self.runner.read_text(encoding='utf-8')
        self.runner.write_text('''import json, os, sys, time
def ready():
    print(json.dumps({'type':'ready','pid':os.getpid()}), flush=True)
''' + behavior, encoding='utf-8')
        return original

    def assert_session_reaped(self, process):
        self.assertIsNotNone(process.poll())
        self.assertIsNone(self.session.status()['pid'])
        self.assertEqual(list(self.session.temporary_root.iterdir()), [])

    def test_two_requests_and_prewarm_share_one_loaded_pid(self):
        ready = self.session.warmup()
        first = self.session.recognize(self.png, task='formula', request_id='中文选框一')
        second = self.recognize()
        self.assertEqual(first['worker_pid'], ready['pid'])
        self.assertEqual(second['worker_pid'], ready['pid'])
        self.assertEqual(len(self.loads()), 1)
        self.assertEqual(first['text'], r'\[V=IR\]')
        self.assertEqual(first['format'], 'latex')
        self.assertFalse(first['has_coordinates'])
        self.assertEqual(first['lines'], [])
        self.assertEqual((first['image_width'], first['image_height']), (240,160))

    def test_request_during_two_warmups_waits_for_same_load(self):
        self.behavior(load_sleep=.4)
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            warm = pool.submit(self.session.warmup)
            self.wait(lambda: self.session.status()['state'] == 'loading')
            warm2 = pool.submit(self.session.warmup)
            recognition = pool.submit(self.session.recognize, self.png)
            self.assertEqual(warm.result()['pid'], recognition.result()['worker_pid'])
            warm2.result()
        self.assertEqual(len(self.loads()), 1)

    def test_offline_runtime_paths_cleanup_and_log_drain(self):
        self.behavior(noise=True)
        self.recognize()
        for name in ('TEMP','TMP','HF_HOME','HF_HUB_CACHE','TORCH_HOME'):
            self.assertTrue(Path(self.loads()[0]['env'][name]).is_relative_to(self.root))
        self.assertEqual(self.loads()[0]['env']['HF_HUB_OFFLINE'], '1')
        self.assertEqual(self.loads()[0]['env']['TRANSFORMERS_OFFLINE'], '1')
        self.assertEqual(self.loads()[0]['env']['CUDA_VISIBLE_DEVICES'], '-1')
        self.assertEqual(self.loads()[0]['threads'], 4)
        started = json.loads((self.model/'started.json').read_text())
        self.assertFalse(Path(started['image']).exists())
        process = self.session._process
        self.session.shutdown()
        self.assertTrue(process.stdout.closed and process.stderr.closed)
        self.assertTrue(process.stdin.closed)
        self.assertFalse(any(thread.is_alive() for thread in self.session._io_threads))
        self.assertIsNotNone(process.poll())
        self.assertEqual(list((self.root/'tmp').iterdir()), [])

    def test_cooperative_cancel_retains_model_and_stale_id_does_not_cancel_next(self):
        pid = self.session.warmup()['pid']
        self.behavior(sleep=30)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            first = pool.submit(self.session.recognize, self.png, request_id='old')
            self.wait(lambda: (self.model/'started.json').exists())
            self.session.cancel('old')
            with self.assertRaisesRegex(OCRError, '取消'):
                first.result(timeout=4)
            self.behavior(sleep=.2)
            second = pool.submit(self.session.recognize, self.png, request_id='new')
            self.wait(lambda: self.session.status()['request_id'] == 'new')
            self.session.cancel('old')
            self.assertEqual(second.result()['worker_pid'], pid)
        self.assertEqual(len(self.loads()), 1)

    def test_explicit_startup_cancel_reaps_loading_process_and_can_restart(self):
        self.behavior(load_sleep=30)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            warm = pool.submit(self.session.warmup)
            self.wait(lambda: self.session.status()['state'] == 'loading')
            process = self.session._process
            self.assertTrue(self.session.cancel_warmup())
            with self.assertRaisesRegex(OCRError, '取消'):
                warm.result(timeout=5)
        self.assert_session_reaped(process)
        self.assertEqual(self.session.status()['state'], 'idle')
        self.assertFalse(self.session.cancel_warmup())
        self.behavior()
        self.assertEqual(self.session.warmup()['state'], 'ready')

    def test_late_startup_cancel_does_not_stop_ready_or_active_recognition(self):
        pid = self.session.warmup()['pid']
        self.assertFalse(self.session.cancel_warmup())
        self.behavior(sleep=.3)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            request = pool.submit(self.session.recognize, self.png, request_id='keep-active')
            self.wait(lambda: self.session.status()['state'] == 'recognizing')
            self.assertFalse(self.session.cancel_warmup())
            self.assertEqual(request.result(timeout=5)['worker_pid'], pid)
        self.assertEqual(self.session.status()['state'], 'ready')

    def test_cancel_waiting_for_load_keeps_shared_warmup(self):
        self.behavior(load_sleep=.5)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            warm = pool.submit(self.session.warmup)
            self.wait(lambda: self.session.status()['state'] == 'loading')
            request = pool.submit(self.session.recognize, self.png, request_id='waiting')
            self.wait(lambda: 'waiting' in self.session._pending)
            self.session.cancel('waiting')
            with self.assertRaisesRegex(OCRError, '取消'):
                request.result()
            pid = warm.result()['pid']
        self.assertEqual(self.recognize()['worker_pid'], pid)
        self.assertEqual(len(self.loads()), 1)

    def test_stuck_cancel_and_timeout_kill_then_restart(self):
        for operation in ('cancel', 'timeout'):
            with self.subTest(operation=operation):
                pid = self.session.warmup()['pid']
                self.behavior(sleep=30, ignore_cancel=True)
                before = time.monotonic()
                with self.assertRaisesRegex(OCRError, '取消' if operation == 'cancel' else '超时'):
                    self.recognize(timeout=1 if operation == 'timeout' else 30,
                        cancelled=(lambda: time.monotonic()-before > .2) if operation == 'cancel' else None)
                self.assertLess(time.monotonic()-before, 4)
                self.assertIsNone(self.session.status()['pid'])
                self.assertEqual(list((self.root/'tmp').iterdir()), [])
                self.behavior()
                self.assertNotEqual(self.recognize()['worker_pid'], pid)

    def test_crash_and_loading_failure_can_restart(self):
        self.behavior(load_error=True)
        with self.assertRaisesRegex(OCRError, 'Missing local tokenizer'):
            self.session.warmup()
        self.behavior(crash=True)
        with self.assertRaises(OCRError):
            self.recognize()
        self.behavior()
        self.assertTrue(self.recognize()['text'])
        self.assertEqual(len(self.loads()), 3)

    def test_external_kill_while_prewarming_or_recognizing_reaps_and_restarts(self):
        for phase in ('loading', 'recognizing'):
            with self.subTest(phase=phase), concurrent.futures.ThreadPoolExecutor(1) as pool:
                self.behavior(**({'load_sleep': 30} if phase == 'loading' else {'sleep': 30}))
                if phase == 'loading':
                    request = pool.submit(self.session.warmup, timeout=4)
                else:
                    self.session.warmup()
                    request = pool.submit(self.session.recognize, self.png, timeout=4)
                self.wait(lambda: self.session.status()['state'] == phase)
                child = self.session._process
                child.kill()
                with self.assertRaises(OCRError):
                    request.result(timeout=2)
                self.assert_session_reaped(child)
                self.behavior()
                self.assertNotEqual(self.recognize()['worker_pid'], child.pid)
                self.session._process.kill()
                self.wait(lambda: self.session.status()['pid'] is None)

    def test_partial_response_then_external_kill_is_not_a_success(self):
        marker = self.root/'reply-started'
        original = self.protocol_fixture(f'''ready()
sys.stdin.readline()
sys.stdout.write('{{"type":"result","id":')
sys.stdout.flush()
open({str(marker)!r}, 'w').close()
time.sleep(30)
''')
        self.session.warmup()
        child = self.session._process
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            request = pool.submit(self.session.recognize, self.png, timeout=5)
            self.wait(marker.exists)
            child.kill()
            with self.assertRaisesRegex(OCRError, '协议不完整'):
                request.result(timeout=2)
        self.assert_session_reaped(child)
        self.runner.write_text(original, encoding='utf-8')
        self.assertTrue(self.recognize()['text'])

    def test_closed_stdin_reports_protocol_failure_and_cleans_session(self):
        original = self.protocol_fixture('os.close(0)\nready()\ntime.sleep(30)\n')
        self.session.warmup()
        child = self.session._process
        with self.assertRaisesRegex(OCRError, '通信中断'):
            self.recognize(timeout=3)
        self.assertEqual(self.session.status()['state'], 'error')
        self.assert_session_reaped(child)
        self.runner.write_text(original, encoding='utf-8')
        self.assertTrue(self.recognize()['text'])

    def test_bad_json_type_and_request_id_fail_without_waiting_for_deadline(self):
        original = self.runner.read_text(encoding='utf-8')
        for output in ('not json', '{"type":"unknown"}', '{"type":"result","id":"stale"}'):
            with self.subTest(output=output), concurrent.futures.ThreadPoolExecutor(1) as pool:
                self.protocol_fixture(f'ready()\nsys.stdin.readline()\nprint({output!r}, flush=True)\ntime.sleep(30)\n')
                self.session.warmup()
                child = self.session._process
                request = pool.submit(self.session.recognize, self.png, timeout=5)
                try:
                    with self.assertRaisesRegex(OCRError, '协议|标识'):
                        request.result(timeout=2)
                finally:
                    if child.poll() is None:
                        child.kill()
                self.assert_session_reaped(child)
        self.runner.write_text(original, encoding='utf-8')
        self.assertTrue(self.recognize()['text'])

    def test_full_pipe_does_not_block_recognition_deadline_or_cancellation(self):
        original = self.protocol_fixture('ready()\ntime.sleep(30)\n')
        encode = json.dumps
        for cancelled, timeout, error, limit in ((False, 1, '超时', 2), (True, 10, '取消', 3.5)):
            with self.subTest(cancelled=cancelled):
                self.session.warmup()
                child = self.session._process
                serialized = threading.Event()
                cancel = threading.Event()

                def large_command(message, **kwargs):
                    serialized.set()
                    return encode(message, **kwargs) + ' ' * 12000

                with patch.object(xiaomi_local.json, 'dumps', large_command), concurrent.futures.ThreadPoolExecutor(1) as pool:
                    request = pool.submit(self.session.recognize, self.png, timeout=timeout, cancelled=cancel.is_set)
                    try:
                        self.assertTrue(serialized.wait(1))
                        if cancelled:
                            cancel.set()
                        with self.assertRaisesRegex(OCRError, error):
                            request.result(timeout=limit)
                    finally:
                        if child.poll() is None:
                            child.kill()
                self.assert_session_reaped(child)
        self.runner.write_text(original, encoding='utf-8')
        self.assertTrue(self.recognize()['text'])

    def test_monotonic_jump_expires_in_flight_work_and_allows_retry(self):
        resumed = threading.Event()
        clock = SimpleNamespace(monotonic=lambda: time.monotonic() + (60 if resumed.is_set() else 0))
        self.behavior(sleep=30, ignore_cancel=True)
        with patch.object(xiaomi_local, 'time', clock), concurrent.futures.ThreadPoolExecutor(1) as pool:
            self.session.warmup()
            child = self.session._process
            request = pool.submit(self.session.recognize, self.png, timeout=30)
            try:
                self.wait(lambda: (self.model/'started.json').exists())
                resumed.set()
                with self.assertRaisesRegex(OCRError, '超时'):
                    request.result(timeout=2)
            finally:
                if child.poll() is None:
                    child.kill()
            self.assert_session_reaped(child)
        self.behavior()
        self.assertTrue(self.recognize()['text'])

    def test_memory_pressure_during_spawn_load_or_inference_does_not_pin_process(self):
        with patch.object(xiaomi_local.subprocess, 'Popen', side_effect=MemoryError()):
            with self.assertRaisesRegex(OCRError, '内存'):
                self.session.warmup()
        for stage in ('load_oom', 'oom'):
            with self.subTest(stage=stage):
                self.behavior(**{stage: True})
                with self.assertRaisesRegex(OCRError, '内存'):
                    self.recognize()
                self.assertIsNone(self.session.status()['pid'])
                self.assertEqual(list(self.session.temporary_root.iterdir()), [])
        self.behavior()
        self.assertTrue(self.recognize()['text'])

    def test_fake_model_dependency_removed_during_inference_can_be_retried(self):
        dependency = self.model/'component.json'
        dependency.write_text('{}', encoding='utf-8')
        quarantined = dependency.with_suffix('.quarantined')
        self.behavior(sleep=.4, read_dependency=True)
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            pending = pool.submit(self.session.recognize, self.png, timeout=5)
            self.wait(lambda: (self.model/'started.json').exists())
            dependency.rename(quarantined)
            with self.assertRaisesRegex(OCRError, 'component.json'):
                pending.result(timeout=2)
        quarantined.rename(dependency)
        self.assertTrue(self.recognize()['text'])

    @unittest.skipUnless(os.name == 'nt', 'Windows venv redirector quarantine fixture')
    def test_fake_interpreter_removed_in_flight_blocks_restart_until_restored(self):
        environment = self.root/'env'
        scripts = environment/'Scripts'
        scripts.mkdir(parents=True)
        interpreter = scripts/'python.exe'
        quarantined = interpreter.with_suffix('.quarantined')
        shutil.copyfile(sys.executable, interpreter)
        (environment/'pyvenv.cfg').write_text(f'executable = {sys._base_executable}\n', encoding='utf-8')
        self.session = xiaomi_local.get_session(interpreter, self.model)
        self.behavior(sleep=.4)
        self.session.warmup()
        child = self.session._process
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            pending = pool.submit(self.session.recognize, self.png, timeout=5)
            self.wait(lambda: (self.model/'started.json').exists())
            interpreter.rename(quarantined)
            self.assertEqual(pending.result(timeout=2)['worker_pid'], child.pid)
        child.kill()
        self.wait(lambda: self.session.status()['pid'] is None)
        self.assert_session_reaped(child)
        with self.assertRaisesRegex(OCRError, '未找到本机 OCR 的 Python'):
            self.session.warmup(timeout=3)
        quarantined.rename(interpreter)
        self.behavior()
        self.assertNotEqual(self.session.recognize(self.png)['worker_pid'], child.pid)

    def test_shutdown_during_load_reaps_child_and_wakes_waiters(self):
        self.behavior(load_sleep=30)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            warm = pool.submit(self.session.warmup)
            self.wait(lambda: self.session.status()['pid'] is not None)
            process = self.session._process
            self.session.shutdown()
            with self.assertRaises(OCRError):
                warm.result(timeout=2)
            self.assertIsNotNone(process.poll())
            self.assertEqual(list((self.root/'tmp').iterdir()), [])
        with self.assertRaisesRegex(OCRError, '关闭'):
            self.session.warmup()

    def test_idle_unload_restarts_when_needed(self):
        self.session.idle_timeout = .1
        pid = self.session.warmup()['pid']
        self.wait(lambda: self.session.status()['state'] == 'idle')
        self.assertEqual(list((self.root/'tmp').iterdir()), [])
        self.assertNotEqual(self.recognize()['worker_pid'], pid)

    def test_eof_during_model_load_and_inference_exits_without_parent(self):
        for phase in ('load', 'inference'):
            self.behavior(**({'load_sleep':30} if phase == 'load' else {'sleep':30}))
            directory = self.root / 'tmp' / ('paperdesk-session-orphan-' + phase)
            directory.mkdir(parents=True)
            image = directory / 'page.png'
            image.write_bytes(self.png.read_bytes())
            process = subprocess.Popen([sys._base_executable, '-u', str(self.runner), '--session',
                '--session-dir', str(directory), '--model', str(self.model), '--threads','4'],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            try:
                if phase == 'load':
                    self.wait(lambda: (self.model/'loads.jsonl').exists())
                else:
                    self.assertEqual(json.loads(process.stdout.readline())['type'], 'ready')
                    (self.model/'started.json').unlink(missing_ok=True)
                    process.stdin.write((json.dumps({'op':'recognize','id':'orphan','image':str(image),
                        'task':'text','max_tokens':20})+'\n').encode())
                    process.stdin.flush()
                    self.wait(lambda: (self.model/'started.json').exists())
                process.stdin.close()
                process.wait(timeout=3)
                self.assertFalse(directory.exists())
            finally:
                if process.poll() is None:
                    process.kill(); process.wait()
                process.stdout.close(); process.stderr.close()

    def test_errors_limits_and_cancel_before_start(self):
        for options in ({'threads':0}, {'threads':7}, {'timeout':float('nan')},
                        {'max_tokens':0}, {'max_tokens':8193}, {'task':'unknown'}):
            with self.subTest(options=options), self.assertRaises(OCRError):
                self.recognize(**options)
        with self.assertRaisesRegex(OCRError, '取消'):
            self.recognize(cancelled=lambda: True)
        self.assertFalse((self.model/'loads.jsonl').exists())
        self.behavior(error='Missing local tokenizer')
        with self.assertRaisesRegex(OCRError, 'Missing local tokenizer'):
            self.recognize()
        self.behavior(result={'text':'  '})
        with self.assertRaises(OCRError):
            self.recognize()

    def test_configuration_change_stops_old_process_before_starting_new(self):
        self.session.warmup()
        old = self.session._process
        changed = xiaomi_local.get_session(sys._base_executable, self.model, threads=2)
        self.assertIsNotNone(old.poll())
        self.assertEqual(self.session.status()['state'], 'closed')
        changed.warmup()
        self.assertNotEqual(changed.status()['pid'], old.pid)
        self.assertEqual(self.loads()[-1]['threads'], 2)

    def test_result_and_request_protocol_budgets(self):
        with self.assertRaises(OCRError):
            self.session.recognize(self.png, request_id='x'*129)
        self.behavior(result={'text':'x'*(4*1024*1024+1)})
        with self.assertRaisesRegex(OCRError, 'IPC budget'):
            self.recognize()
        self.behavior(result={'text':'中文公式：α + β = 1'})
        self.assertEqual(self.recognize()['text'], '中文公式：α + β = 1')

    def test_missing_model_does_not_spawn(self):
        (self.model/'config.json').unlink()
        with self.assertRaisesRegex(OCRError, '模型目录'):
            self.recognize()
        self.assertIsNone(self.session.status()['pid'])

    def test_abrupt_owner_exit_closes_child_stdin_during_load(self):
        self.behavior(load_sleep=30)
        marker = self.root/'owner-child.json'
        code = f'''import os,sys,threading,time,json
from pathlib import Path
sys.path.insert(0,{str(Path(xiaomi_local.__file__).parent)!r})
import xiaomi_local as x
x._runner_path=lambda:Path({str(self.runner)!r})
s=x.get_session(sys._base_executable,{str(self.model)!r})
threading.Thread(target=s.warmup,daemon=True).start()
while not s.status()['pid']: time.sleep(.01)
Path({str(marker)!r}).write_text(json.dumps({{'pid':s.status()['pid'],'directory':s._directory.name}}))
os._exit(0)
'''
        subprocess.run([sys.executable, '-c', code], timeout=5, check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        child = json.loads(marker.read_text())
        self.wait(lambda: not Path(child['directory']).exists())
        if os.name == 'nt':
            import ctypes
            from ctypes import wintypes
            kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            kernel.OpenProcess.restype = wintypes.HANDLE
            kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
            kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
            kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
            handle = kernel.OpenProcess(0x00100000, False, child['pid'])
            if handle:
                try:
                    self.assertEqual(kernel.WaitForSingleObject(handle, 3000), 0)
                finally:
                    kernel.CloseHandle(handle)

    def test_single_shot_cli_is_still_compatible(self):
        output = self.root/'oneshot.json'
        code = f'''import importlib.util,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location('runner',{str(RUNNER)!r})
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
class FakeRuntime:
 def __init__(self,*args): pass
 def recognize(self,image,task,max_tokens,cancelled):
  return {{'text':'one-shot formula','task':task,'tokens':max_tokens}}
r.ModelRuntime=FakeRuntime
sys.argv=['runner','--model',{str(self.model)!r},'--image',{str(self.png)!r},'--output',{str(output)!r},'--task','formula','--max-tokens','32']
raise SystemExit(r.main())
'''
        subprocess.run([sys._base_executable, '-c', code], timeout=5, check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        result = json.loads(output.read_text())
        self.assertEqual(result['text'], 'one-shot formula')
        self.assertEqual(result['task'], 'formula')
        self.assertEqual(result['tokens'], 32)

    def test_queued_cancel_and_duplicate_id_cannot_poison_active_request(self):
        self.session.warmup()
        self.behavior(sleep=.3)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            first = pool.submit(self.session.recognize, self.png, request_id='active')
            self.wait(lambda: self.session.status()['request_id'] == 'active')
            with self.assertRaisesRegex(OCRError, '重复'):
                self.session.recognize(self.png, request_id='active')
            queued = pool.submit(self.session.recognize, self.png, request_id='queued')
            self.wait(lambda: 'queued' in self.session._pending)
            self.session.cancel('queued')
            with self.assertRaisesRegex(OCRError, '取消'):
                queued.result()
            self.assertTrue(first.result()['text'])
        self.assertEqual(len(self.loads()), 1)

    def test_normalization_occurs_once_with_real_truncation_flag(self):
        self.behavior(result={'text':'<md>公式：x + y', 'truncated':True})
        with patch.object(xiaomi_local, '_result_text', wraps=xiaomi_local._result_text) as normalizer:
            result = self.recognize()
        normalizer.assert_called_once_with({'content':'<md>公式：x + y'}, truncated=True)
        self.assertEqual(result['text'], '公式：x + y')

    def test_image_cleanup_failure_does_not_leave_request_lock_held(self):
        self.session.warmup()
        with patch.object(Path, 'unlink', side_effect=OSError('injected cleanup failure')):
            with self.assertRaisesRegex(OSError, 'cleanup failure'):
                self.recognize()
        self.assertFalse(self.session._operation.locked())
        self.assertTrue(self.recognize()['text'])

    @unittest.skipUnless(os.name == 'nt', 'Windows venv redirector ownership')
    def test_windows_venv_launch_owns_actual_worker_and_preserves_environment(self):
        environment = self.root/'env'
        scripts = environment/'Scripts'
        scripts.mkdir(parents=True)
        interpreter = scripts/'python.exe'
        shutil.copyfile(sys.executable, interpreter)
        (environment/'pyvenv.cfg').write_text(
            f'home = {Path(sys._base_executable).parent}\n'
            f'executable = {sys._base_executable}\ninclude-system-site-packages = false\n', encoding='utf-8')
        session = xiaomi_local.get_session(interpreter, self.model)
        pid = session.warmup()['pid']
        process = session._process
        self.assertEqual(pid, self.loads()[0]['pid'])
        self.assertEqual(Path(self.loads()[0]['prefix']).resolve(), environment.resolve())
        self.assertEqual(Path(self.loads()[0]['executable']).resolve(), interpreter.resolve())
        self.assertEqual(Path(process.args[0]).resolve(), Path(sys._base_executable).resolve())
        self.assertEqual(session.recognize(self.png)['worker_pid'], pid)
        session.shutdown()
        self.assertIsNotNone(process.poll())
        self.assertEqual(list((self.root/'tmp').iterdir()), [])

    @unittest.skipUnless(os.name == 'nt', 'Windows venv configuration')
    def test_broken_venv_base_never_falls_back_to_global_python(self):
        environment = self.root/'env'
        scripts = environment/'Scripts'
        scripts.mkdir(parents=True)
        interpreter = scripts/'python.exe'
        shutil.copyfile(sys.executable, interpreter)
        (environment/'pyvenv.cfg').write_text(f'executable = {self.root / "missing.exe"}\n', encoding='utf-8')
        session = xiaomi_local.get_session(interpreter, self.model)
        with self.assertRaisesRegex(OCRError, '基础 Python'):
            session.warmup()
        self.assertIsNone(session.status()['pid'])
        self.assertFalse((self.model/'loads.jsonl').exists())
        self.assertEqual(list((self.root/'tmp').iterdir()), [])


if __name__ == '__main__':
    unittest.main()
