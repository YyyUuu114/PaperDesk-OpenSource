"""Reusable offline CPU OCR process. Blocking calls belong off the GUI thread."""
from __future__ import annotations
import atexit
import json
import math
import os
from pathlib import Path
from queue import SimpleQueue
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from ocr import OCRError, _MEMORY_ERROR, _memory_failure
from xiaomi_ocr import TASKS, _read_png, _result_text

DEFAULT_ROOT = Path('D:/PaperDesk-Runtime/Xiaomi-OCR-0')
DEFAULT_PYTHON = DEFAULT_ROOT / 'env/Scripts/python.exe'
DEFAULT_MODEL_PATH = DEFAULT_ROOT / 'models/Xiaomi-OCR-0'
MAX_REPLY = 4 * 1024 * 1024


def _runner_path():
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS) / 'ocr_runtime/runner.py'
    return Path(__file__).resolve().parents[1] / 'ocr-runtime/runner.py'


def _timeout(value):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not 1 <= value <= 1200):
        raise OCRError('本机 OCR 超时应为 1 到 1200 秒。')


def _launch_python(python, environment):
    """Bypass Windows' venv redirector so Popen owns the actual model process.

    CPython's redirector uses __PYVENV_LAUNCHER__ for this same interpreter/venv
    identity. Resolve the existing base interpreter from pyvenv.cfg; do not
    fall back to an unowned redirector child if that interpreter is missing.
    """
    environment.pop('__PYVENV_LAUNCHER__', None)
    configuration = python.parent.parent / 'pyvenv.cfg'
    if os.name != 'nt' or not configuration.is_file():
        return python
    fields = {}
    for line in configuration.read_text(encoding='utf-8-sig').splitlines():
        key, separator, value = line.partition('=')
        if separator:
            fields[key.strip().lower()] = value.strip()
    executable = fields.get('executable')
    base = Path(executable) if executable else Path(fields.get('home', '')) / 'python.exe'
    if not base.is_absolute() or not base.is_file() or base.resolve() == python.resolve():
        raise OCRError('本机 OCR 虚拟环境的基础 Python 不可用，请修复已有环境。')
    environment['__PYVENV_LAUNCHER__'] = str(python)
    return base.resolve()


class LocalOCRSession:
    """Use get_session to guarantee one model process per application.

    Loading is shared, recognition serialized. cancel is ID-scoped. Cooperative
    cancellation retains the model; unresponsive inference is killed in 2s.
    Cancelling a load waiter detaches it; shutdown/close permanently stop all work.
    """
    def __init__(self, python_path=DEFAULT_PYTHON, model_path=DEFAULT_MODEL_PATH,
                 threads=4, *, idle_timeout=300):
        if type(threads) is not int or not 1 <= threads <= 6:
            raise OCRError('本机 OCR 使用 1 到 6 个 CPU 线程。')
        if not isinstance(idle_timeout, (int, float)) or not math.isfinite(idle_timeout) or idle_timeout <= 0:
            raise OCRError('本机 OCR 空闲期限无效。')
        self.python_path, self.model_path = Path(python_path).resolve(), Path(model_path).resolve()
        self.threads, self.idle_timeout = threads, idle_timeout
        env = self.python_path.parent.parent
        self.runtime_root = env.parent if (env / 'pyvenv.cfg').is_file() else self.model_path.parent
        self.temporary_root = self.runtime_root / 'tmp'
        self._cv = threading.Condition(threading.RLock())
        self._operation = threading.Lock()
        self._process = self._directory = None
        self._commands = None
        self._state, self._error = 'idle', None
        self._active = None
        self._pending, self._cancelled = set(), set()
        self._replies = {}
        self._last_used = time.monotonic()
        self._load_deadline = None
        self._closed = threading.Event()
        self._stderr = ''
        self._io_threads = []
        self._monitor = threading.Thread(target=self._idle_monitor, daemon=True, name='OCR idle monitor')
        self._monitor.start()

    def status(self):
        with self._cv:
            return {'state': self._state, 'pid': self._process.pid if self._process else None,
                    'request_id': self._active, 'error': self._error}

    def _idle_monitor(self):
        while not self._closed.wait(min(1, self.idle_timeout / 2)):
            with self._cv:
                try:
                    if self._state == 'loading' and time.monotonic() >= self._load_deadline:
                        self._stop_locked('error', '本机 OCR 预热超时，进程已停止。')
                    elif (self._state == 'ready' and not self._pending
                            and time.monotonic() - self._last_used >= self.idle_timeout):
                        self._stop_locked('idle')
                except OCRError:
                    # _stop_locked records the failure and retains ownership.
                    pass

    def _stop_locked(self, state, error=None):
        process = self._process
        if process is not None:
            try:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                # Retain ownership; never launch a second model while this lives.
                self._state = 'error'
                self._error = '本机 OCR 进程尚未退出，请重试关闭。'
                self._cv.notify_all()
                raise OCRError(self._error) from None
            self._process = None
            self._commands.put(None)
            self._commands = None
        directory, self._directory = self._directory, None
        self._state, self._error = state, error
        try:
            if directory is not None:
                directory.cleanup()
        finally:
            self._cv.notify_all()

    def shutdown(self):
        with self._cv:
            self._closed.set()
            self._stop_locked('closed')
            threads = list(self._io_threads)
        for thread in threads:
            if thread is not threading.current_thread():
                thread.join(timeout=1)
        if threading.current_thread() is not self._monitor:
            self._monitor.join(timeout=1)

    close = shutdown

    def _send_locked(self, message):
        self._commands.put(message)

    def _write_commands(self, process, commands):
        try:
            while (message := commands.get()) is not None:
                process.stdin.write((json.dumps(message, ensure_ascii=False) + '\n').encode('utf-8'))
                process.stdin.flush()
        except MemoryError:
            self._io_failed(process, _MEMORY_ERROR)
        except (OSError, ValueError):
            self._io_failed(process, '本机 OCR 通信中断。')
        finally:
            try:
                process.stdin.close()
            except OSError:
                pass

    def _io_failed(self, process, error):
        with self._cv:
            if self._process is process:
                if error != _MEMORY_ERROR and _memory_failure(self._stderr, exit_code=process.poll()):
                    error = _MEMORY_ERROR
                try:
                    self._stop_locked('error', error)
                except OCRError:
                    pass

    def cancel_warmup(self):
        """Stop only service startup, atomically; call from a background worker.

        A stale startup cancel must never cancel a recognition that has since
        begun. The condition and process shutdown share the session lock.
        """
        with self._cv:
            if self._state != 'loading':
                return False
            self._stop_locked('idle', '已取消本机 OCR 启动。')
            self._cv.notify_all()
            return True

    def cancel(self, request_id=None):
        """An obsolete ID never cancels another request. None cancels active work."""
        with self._cv:
            target = self._active if request_id is None else request_id
            if target in self._pending and target not in self._cancelled:
                self._cancelled.add(target)
                if target == self._active and self._state == 'recognizing':
                    self._send_locked({'op': 'cancel', 'id': target})
            elif request_id is None and self._state == 'loading':
                self._stop_locked('idle', '已取消本机 OCR 预热。')
            self._cv.notify_all()

    def _read_stderr(self, process):
        try:
            while chunk := process.stderr.read(4096):
                with self._cv:
                    if self._process is process:
                        self._stderr = (self._stderr + chunk.decode('utf-8', errors='replace'))[-8192:]
        except MemoryError:
            self._io_failed(process, _MEMORY_ERROR)
        except OSError:
            self._io_failed(process, '本机 OCR 通信中断。')
        finally:
            process.stderr.close()

    def _read_replies(self, process):
        error = '本机 OCR 进程异常退出。'
        try:
            while line := process.stdout.readline(MAX_REPLY + 1):
                if len(line) > MAX_REPLY or not line.endswith(b'\n'):
                    raise ValueError('本机 OCR 返回结果过大或协议不完整。')
                try:
                    reply = json.loads(line)
                except (ValueError, RecursionError):
                    raise ValueError('本机 OCR 返回协议无效。') from None
                if not isinstance(reply, dict):
                    raise ValueError('本机 OCR 返回协议无效。')
                with self._cv:
                    if self._process is not process:
                        return
                    kind = reply.get('type')
                    if kind == 'ready' and self._state == 'loading':
                        if type(reply.get('pid')) is not int or reply['pid'] != process.pid:
                            raise ValueError('本机 OCR 解释器启动了未受控的子进程。')
                        self._state = 'ready'
                        self._last_used = time.monotonic()
                    elif kind == 'fatal':
                        detail = str(reply.get('error') or '本机 OCR 后端无法继续运行。')[:2500]
                        raise ValueError(_MEMORY_ERROR if _memory_failure(detail) else detail)
                    elif (kind == 'result' and self._state == 'recognizing' and reply.get('id') == self._active
                          and self._active not in self._replies):
                        if (reply.get('cancelled') is not True and not isinstance(reply.get('result'), dict)
                                and not (isinstance(reply.get('error'), str) and reply['error'])):
                            raise ValueError('本机 OCR 返回结果协议无效。')
                        self._replies[self._active] = reply
                    else:
                        raise ValueError('本机 OCR 返回了异常协议或不匹配的请求标识。')
                    self._cv.notify_all()
        except MemoryError:
            error = _MEMORY_ERROR
        except (OSError, ValueError, TypeError) as exc:
            error = str(exc)[:2500]
        finally:
            try:
                process.stdout.close()
            finally:
                self._io_failed(process, error)

    def _start_locked(self):
        if self._closed.is_set():
            raise OCRError('本机 OCR 会话已关闭。')
        if self._state == 'error' and self._process is not None:
            self._stop_locked('idle')
        if self._process is not None:
            return self._process
        if not self.python_path.is_file():
            raise OCRError('未找到本机 OCR 的 Python，请先安装独立运行环境。')
        if not self.model_path.is_dir() or not (self.model_path / 'config.json').is_file():
            raise OCRError('未找到完整的本地 AI OCR 模型目录，请在 AI OCR 配置中检查。')
        runner = _runner_path()
        if not runner.is_file():
            raise OCRError('缺少本机 OCR 运行脚本，请重新解压完整软件包。')
        try:
            self.temporary_root.mkdir(parents=True, exist_ok=True)
            self._directory = tempfile.TemporaryDirectory(prefix='paperdesk-session-', dir=self.temporary_root,
                                                           ignore_cleanup_errors=True)
            commands = SimpleQueue()
            environment = dict(os.environ, TEMP=str(self.temporary_root), TMP=str(self.temporary_root),
                HF_HOME=str(self.runtime_root / 'cache/huggingface'),
                HF_HUB_CACHE=str(self.runtime_root / 'cache/huggingface/hub'),
                TORCH_HOME=str(self.runtime_root / 'cache/torch'), HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                HF_HUB_DISABLE_TELEMETRY='1', CUDA_VISIBLE_DEVICES='-1', TOKENIZERS_PARALLELISM='false',
                OMP_NUM_THREADS=str(self.threads), MKL_NUM_THREADS=str(self.threads), PYTHONIOENCODING='utf-8')
            executable = _launch_python(self.python_path, environment)
            process = subprocess.Popen([str(executable), '-u', str(runner), '--session',
                '--session-dir', self._directory.name, '--model', str(self.model_path),
                '--threads', str(self.threads)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, env=environment,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        except (OSError, OCRError, UnicodeError, MemoryError) as exc:
            if isinstance(exc, MemoryError) or _memory_failure(winerror=getattr(exc, 'winerror', None)):
                self._stop_locked('error', _MEMORY_ERROR)
                raise OCRError(_MEMORY_ERROR) from None
            self._stop_locked('error', '无法启动本机 OCR。')
            raise
        self._process, self._state, self._error = process, 'loading', None
        self._commands = commands
        self._stderr = ''
        self._load_deadline = time.monotonic() + 600
        started = 0
        try:
            self._io_threads = [thread for thread in self._io_threads if thread.is_alive()]
            for target, args in ((self._write_commands, (process, commands)),
                                 (self._read_replies, (process,)), (self._read_stderr, (process,))):
                thread = threading.Thread(target=target, args=args, daemon=True)
                thread.start()
                started += 1
                self._io_threads.append(thread)
        except (RuntimeError, MemoryError):
            try:
                self._stop_locked('error', _MEMORY_ERROR)
            finally:
                for pipe in (process.stdin, process.stdout, process.stderr)[started:]:
                    pipe.close()
            raise OCRError(_MEMORY_ERROR) from None
        return process

    def _warmup(self, deadline, cancelled):
        with self._cv:
            if cancelled and cancelled():
                raise OCRError('已取消本机 OCR。')
            if time.monotonic() >= deadline:
                raise OCRError('本机 OCR 请求超时。')
            process = self._start_locked()
            while self._process is process and self._state == 'loading':
                if cancelled and cancelled():
                    raise OCRError('已取消本机 OCR。')
                if time.monotonic() >= deadline:
                    self._stop_locked('error', '本机 OCR 预热超时，进程已停止。')
                    raise OCRError(self._error)
                self._cv.wait(.05)
            if self._process is not process or self._state == 'error' or self._closed.is_set():
                raise OCRError(self._error or '本机 OCR 会话已停止。')
            if time.monotonic() >= deadline:
                raise OCRError('本机 OCR 预热超时。')
            self._last_used = time.monotonic()
            return process

    def warmup(self, timeout=600, cancelled=None):
        _timeout(timeout)
        try:
            self._warmup(time.monotonic() + timeout, cancelled)
            return self.status()
        except MemoryError:
            raise OCRError(_MEMORY_ERROR) from None
        except (OSError, UnicodeError) as exc:
            raise OCRError('无法预热本机 OCR：' + str(exc)[:1500]) from None

    def recognize(self, png_path, task='document', timeout=600, max_tokens=4096,
                  cancelled=None, request_id=None):
        _timeout(timeout)
        if task not in TASKS or type(max_tokens) is not int or not 1 <= max_tokens <= 8192:
            raise OCRError('本机 OCR 任务或输出长度无效。')
        request_id = uuid.uuid4().hex if request_id is None else request_id
        if not isinstance(request_id, str) or not request_id or len(request_id) > 128:
            raise OCRError('本机 OCR 请求标识无效。')
        deadline = time.monotonic() + timeout
        def is_cancelled():
            return request_id in self._cancelled or bool(cancelled and cancelled())
        if is_cancelled():
            raise OCRError('已取消本机 OCR。')
        try:
            image, width, height = _read_png(png_path)
        except MemoryError:
            raise OCRError(_MEMORY_ERROR) from None
        except OCRError as exc:
            if isinstance(exc.__cause__, MemoryError):
                raise OCRError(_MEMORY_ERROR) from None
            raise
        with self._cv:
            if request_id in self._pending:
                raise OCRError('本机 OCR 请求标识重复。')
            self._pending.add(request_id)
        acquired = False
        image_file = None
        try:
            while not self._operation.acquire(timeout=.05):
                if is_cancelled() or self._closed.is_set():
                    raise OCRError('已取消本机 OCR。')
                if time.monotonic() >= deadline:
                    raise OCRError('本机 OCR 排队超时。')
            acquired = True
            process = self._warmup(deadline, is_cancelled)
            with self._cv:
                if self._process is not process:
                    raise OCRError(self._error or '本机 OCR 会话已停止。')
                if is_cancelled():
                    raise OCRError('已取消本机 OCR。')
                image_file = Path(self._directory.name) / (uuid.uuid4().hex + '.png')
                image_file.write_bytes(image)
                self._active, self._state = request_id, 'recognizing'
                self._send_locked({'op': 'recognize', 'id': request_id, 'image': str(image_file),
                                   'task': task, 'max_tokens': max_tokens})
                cancel_started = None
                while True:
                    now = time.monotonic()
                    if is_cancelled() and cancel_started is None:
                        cancel_started = now
                        self.cancel(request_id)
                    if now >= deadline or (cancel_started is not None and now - cancel_started >= 2):
                        reason = '已取消本机 OCR，进程已停止。' if cancel_started else '本机 OCR 超时，进程已停止。'
                        if self._process is process:
                            self._stop_locked('idle', reason)
                        raise OCRError(reason)
                    if request_id in self._replies:
                        break
                    if self._process is not process or self._state == 'error':
                        raise OCRError(self._error or '本机 OCR 会话已停止。')
                    self._cv.wait(.05)
                reply = self._replies.pop(request_id)
                if is_cancelled() or reply.get('cancelled'):
                    raise OCRError('已取消本机 OCR。')
                if reply.get('error'):
                    detail = str(reply['error'])[:2500]
                    if _memory_failure(detail):
                        self._stop_locked('error', _MEMORY_ERROR)
                        raise OCRError(_MEMORY_ERROR)
                    raise OCRError('本机 OCR 失败：' + detail)
                result = reply.get('result')
                if not isinstance(result, dict):
                    raise OCRError('本机 OCR 返回结果无效。')
                result['text'] = _result_text({'content': result.get('text')},
                                            truncated=bool(result.get('truncated')))
                result.update(provider='xiaomi_local', task=task, format=TASKS[task][1], lines=[],
                              has_coordinates=False, image_width=width, image_height=height,
                              worker_pid=process.pid, request_id=request_id)
                return result
        except MemoryError:
            raise OCRError(_MEMORY_ERROR) from None
        except (OSError, ValueError, TypeError) as exc:
            raise OCRError('无法运行本机 OCR：' + str(exc)[:1500]) from None
        finally:
            try:
                with self._cv:
                    self._pending.discard(request_id)
                    self._cancelled.discard(request_id)
                    self._replies.pop(request_id, None)
                    if self._active == request_id:
                        self._active = None
                        if self._process is not None and self._state == 'recognizing':
                            self._state = 'ready'
                        self._last_used = time.monotonic()
                    if image_file is not None:
                        try:
                            image_file.unlink(missing_ok=True)
                        except PermissionError:
                            # A scanner may temporarily hold the copy; session cleanup retries it.
                            pass
            finally:
                if acquired:
                    self._operation.release()


_factory_lock = threading.Lock()
_session = None


def get_session(python_path=DEFAULT_PYTHON, model_path=DEFAULT_MODEL_PATH, threads=4):
    global _session
    if type(threads) is not int or not 1 <= threads <= 6:
        raise OCRError('本机 OCR 使用 1 到 6 个 CPU 线程。')
    key = (Path(python_path).resolve(), Path(model_path).resolve(), threads)
    with _factory_lock:
        if (_session is None or _session._closed.is_set()
                or (_session.python_path, _session.model_path, _session.threads) != key):
            if _session is not None:
                _session.shutdown()
            _session = LocalOCRSession(*key)
        return _session


def shutdown_local():
    global _session
    with _factory_lock:
        if _session is not None:
            _session.shutdown()
            _session = None


def recognize_local(png_path, python_path=DEFAULT_PYTHON, model_path=DEFAULT_MODEL_PATH,
                    task='document', timeout=600, threads=4, max_tokens=4096, cancelled=None):
    return get_session(python_path, model_path, threads).recognize(
        png_path, task=task, timeout=timeout, max_tokens=max_tokens, cancelled=cancelled)


atexit.register(shutdown_local)
