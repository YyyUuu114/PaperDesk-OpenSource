"""Nonblocking, single-request QProcess boundary for AI images and transport."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

from PySide6.QtCore import QObject, QProcess, QTimer, Signal
from agent_context import MAX_AGENT_PARTS, normalize_pdf_tool_action, pdf_tool_context
from ai_worker import PLAN_KEYS, PREPARE_ERRORS

MAX_FRAME = 24 * 1024 * 1024
MAX_OUTPUT = 2 * MAX_FRAME + 65536


def _verified_result(result, context):
    result.pop('tool_calls', None)
    action = result.pop('edit_action', None)
    rejected = result.pop('edit_action_invalid', None) is True
    if context is not None:
        if action is not None:
            try:
                if rejected or result.get('status') != 'completed' or result.get('role') != 'assistant':
                    raise ValueError
                result['edit_action'] = normalize_pdf_tool_action(action, context)
            except (ValueError, TypeError):
                rejected = True
        if rejected:
            result['edit_action_invalid'] = True
    return result


class AiProcessService(QObject):
    plan_keys = PLAN_KEYS
    prepared = Signal(int, object)
    settled = Signal(int, object)
    stateChanged = Signal(int, str)

    def __init__(self, parent=None, *, temp_root=None, total_timeout_ms=150000,
                 prepare_timeout_ms=45000, network_timeout_ms=120000):
        super().__init__(parent)
        for value in (total_timeout_ms, prepare_timeout_ms, network_timeout_ms):
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError('AI timeout must be positive')
        self.total_timeout_ms = total_timeout_ms
        self.prepare_timeout_ms = prepare_timeout_ms
        self.network_timeout_ms = min(network_timeout_ms, 120000)
        self.temp_root = None if temp_root is None else str(Path(temp_root).resolve())
        if self.temp_root:
            Path(self.temp_root).mkdir(parents=True, exist_ok=True)
        self._serial = 0
        self._active = None
        self._retired = []
        self._closed = False

    @property
    def busy(self):
        return self._active is not None

    @property
    def current_request_id(self):
        return self._active.request_id if self._active is not None else None

    def _command(self):
        if getattr(sys, 'frozen', False):
            return sys.executable, ['--ai-worker']
        worker = str(Path(__file__).with_name('ai_worker.py'))
        base = getattr(sys, '_base_executable', sys.executable)
        if os.name == 'nt' and Path(base).resolve() != Path(sys.executable).resolve():
            bootstrap = ('import runpy,sys;sys.path[:]=%r;runpy.run_path(%r,run_name="__main__")'
                         % (list(sys.path), worker))
            return base, ['-c', bootstrap]
        return sys.executable, [worker]

    def start(self, plan, *, source_lease=None):
        if self._closed or self.busy:
            if source_lease is not None:
                source_lease.close()
            raise RuntimeError('已有 AI 请求正在运行，或服务已关闭。')
        directory = None
        try:
            if not isinstance(plan, dict) or set(plan)-self.plan_keys:
                raise ValueError('AI 请求字段无效；不能传入密钥或界面对象。')
            edit = pdf_tool_context(plan['pdf_tools']) if 'pdf_tools' in plan else None
            source = plan.get('source')
            if source is not None and (not isinstance(source, dict) or
                    set(source)-{'path', 'password', 'expected_fingerprint'}):
                raise ValueError('AI 页面快照字段无效。')
            self._serial += 1
            request_id = self._serial
            directory = tempfile.mkdtemp(prefix='paperdesk-ai-', dir=self.temp_root)
            encoded = json.dumps(dict(type='prepare', request_id=request_id, plan=plan, work_dir=directory),
                ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf8') + b'\n'
            if len(encoded) > MAX_FRAME:
                raise ValueError('AI 上下文过大，请清理较早对话。')
        except BaseException:
            if source_lease is not None:
                source_lease.close()
            if directory:
                shutil.rmtree(directory, ignore_errors=True)
            raise
        process = QProcess(self)
        process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        process.request_id = request_id
        process.directory = directory
        process.source_lease = source_lease
        process.encoded = encoded
        process.pdf_tools = edit
        process.buffer = bytearray()
        process.output_size = 0
        process.phase = 'preparing'
        process.may_have_billed = False
        process.terminal = False
        process.disposed = False
        process.launched = False
        process.started_monotonic = time.monotonic()
        process.started_wall = time.time()
        process.phase_monotonic = process.started_monotonic
        process.phase_wall = process.started_wall
        process.phase_limit = self.prepare_timeout_ms / 1000
        process.timer = QTimer(process)
        process.timer.setInterval(50)
        process.timer.timeout.connect(lambda: self._check_deadline(process))
        process.started.connect(lambda: self._started(process))
        process.readyReadStandardOutput.connect(lambda: self._read(process))
        process.readyReadStandardError.connect(lambda: process.readAllStandardError())
        process.finished.connect(lambda code, status: self._finished(process, code))
        process.errorOccurred.connect(lambda error: self._process_error(process, error))
        self._active = process
        process.timer.start()
        # Caller receives the ID before any state/result signal can run.
        QTimer.singleShot(0, lambda: self._launch(process))
        return request_id

    def _launch(self, process):
        if process.terminal or self._closed:
            self._dispose(process)
            return
        self._check_deadline(process)
        if process.terminal:
            return
        process.launched = True
        program, arguments = self._command()
        process.start(program, arguments)
        if not process.terminal:
            self.stateChanged.emit(process.request_id, 'preparing')

    def _started(self, process):
        if process is not self._active or process.terminal or self._closed:
            process.kill()
            return
        data, process.encoded = process.encoded, b''
        if process.write(data) < 0:
            self._terminate(process, 'error', 'AI 工作进程通信失败。')

    @staticmethod
    def _elapsed(monotonic_start, wall_start):
        # Also notice clock jumps/resume; never extend a deadline on progress.
        return max(time.monotonic()-monotonic_start, time.time()-wall_start)

    def _remaining(self, process):
        return self.total_timeout_ms/1000 - self._elapsed(process.started_monotonic, process.started_wall)

    def _check_deadline(self, process):
        if process.terminal:
            return
        if (self._remaining(process) <= 0 or
                self._elapsed(process.phase_monotonic, process.phase_wall) >= process.phase_limit):
            self._terminate(process, 'timeout', 'AI 请求已超时并停止；仍可阅读和保存文档。')

    def grant(self, request_id):
        process = self._active
        if process is None or process.request_id != request_id or process.phase != 'awaiting_grant':
            return False
        self._check_deadline(process)
        if process.terminal:
            return False
        seconds = min(self.network_timeout_ms/1000, self._remaining(process))
        process.may_have_billed = True  # Before a single GRANT byte can leave.
        process.phase = 'requesting'
        process.phase_monotonic, process.phase_wall = time.monotonic(), time.time()
        process.phase_limit = seconds
        encoded = (json.dumps(dict(type='grant', request_id=request_id, timeout_seconds=seconds))+'\n').encode('utf8')
        if process.write(encoded) < 0:
            self._terminate(process, 'error', 'AI 工作进程通信失败。')
            return False
        process.closeWriteChannel()
        self.stateChanged.emit(request_id, 'requesting')
        return True

    @staticmethod
    def _release_source(process):
        lease, process.source_lease = process.source_lease, None
        if lease is not None:
            lease.close()

    def _read(self, process):
        try:
            chunk = bytes(process.readAllStandardOutput())
        except MemoryError:
            self._terminate(process, 'error', '内存不足，AI 请求已停止；请保存文档。')
            return
        if process.terminal or process is not self._active:
            return
        self._check_deadline(process)
        if process.terminal:
            return
        process.output_size += len(chunk)
        if process.output_size > MAX_OUTPUT or len(process.buffer)+len(chunk) > MAX_FRAME:
            self._terminate(process, 'error', 'AI 工作进程输出超过限制。')
            return
        try:
            process.buffer.extend(chunk)
        except MemoryError:
            self._terminate(process, 'error', '内存不足，AI 请求已停止；请保存文档。')
            return
        while not process.terminal:
            index = process.buffer.find(b'\n')
            if index < 0:
                return
            try:
                line = bytes(process.buffer[:index])
                del process.buffer[:index+1]
                payload = json.loads(line)
                if not isinstance(payload, dict) or payload.get('request_id') != process.request_id:
                    raise ValueError
                kind = payload.get('type')
                if kind == 'source_released' and process.phase == 'preparing':
                    self._release_source(process)
                elif kind == 'prepared' and process.phase == 'preparing':
                    value = payload.get('image_data_url')
                    if value is not None and (not isinstance(value, str) or not value.startswith('data:image/png;base64,')):
                        raise ValueError
                    agent_parts = payload.get('agent_parts')
                    delivery = payload.get('agent_delivery')
                    if agent_parts is not None:
                        if (not isinstance(agent_parts, list) or len(agent_parts) > MAX_AGENT_PARTS
                                or delivery not in ('index', 'page', 'page_text', 'pdf', 'markdown', 'references', 'regions')):
                            raise ValueError
                    self._release_source(process)
                    process.phase = 'awaiting_grant'
                    self.stateChanged.emit(process.request_id, process.phase)
                    if process is self._active and not process.terminal:
                        prepared = {'image_data_url': value, 'page': payload.get('page')}
                        if agent_parts is not None:
                            prepared['agent_parts'] = agent_parts
                            prepared['agent_delivery'] = delivery
                        self.prepared.emit(process.request_id, prepared)
                elif kind == 'result' and process.phase == 'requesting' and isinstance(payload.get('result'), dict):
                    result = _verified_result(payload['result'], process.pdf_tools)
                    self._terminate(process, 'ok', '', result=result, usage_unknown=False)
                elif kind == 'error' and type(payload.get('usage_unknown')) is bool:
                    unknown = bool(process.may_have_billed and payload['usage_unknown'])
                    # Only fixed text, never child-provided exception/response text.
                    missing_key = (process.phase == 'requesting' and not unknown
                                   and payload.get('error_code') == 'missing_api_key')
                    code = payload.get('error_code')
                    prepare_error = (PREPARE_ERRORS.get(code) if process.phase == 'preparing'
                                     and isinstance(code, str) else None)
                    if missing_key:
                        message = '请先添加当前服务的 API 密钥。'
                    elif prepare_error:
                        message = prepare_error
                    else:
                        message = ('页面准备失败，请检查原文件是否变化或损坏。' if not process.may_have_billed
                                   else 'AI 请求未完成，请检查密钥、连接配置和服务状态。')
                    self._terminate(process, 'error', message, usage_unknown=unknown,
                                    error_code='missing_api_key' if missing_key else code if prepare_error else '')
                else:
                    raise ValueError
            except (ValueError, TypeError, KeyError, RecursionError, MemoryError):
                self._terminate(process, 'error', 'AI 工作进程返回了无效响应。')

    def _terminate(self, process, status, error, *, result=None, usage_unknown=None, error_code=''):
        if process.terminal:
            return
        process.terminal = True
        process.timer.stop()
        self._release_source(process)
        process.encoded = b''
        process.buffer.clear()
        if process is self._active:
            self._active = None
        if process not in self._retired:
            self._retired.append(process)
        process.kill()
        outcome = dict(status=status, result=result, error=error,
            may_have_billed=process.may_have_billed,
            usage_unknown=process.may_have_billed if usage_unknown is None else usage_unknown)
        if error_code:
            outcome['error_code'] = error_code
        self.stateChanged.emit(process.request_id, status)
        self.settled.emit(process.request_id, outcome)
        if process.state() == QProcess.ProcessState.NotRunning:
            # Defer: cancellation can occur before the queued _launch callback.
            QTimer.singleShot(0, lambda: self._dispose(process))

    def _process_error(self, process, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._terminate(process, 'error', 'AI 工作进程无法启动，请检查安装文件。', usage_unknown=False)
            self._dispose(process)

    def _finished(self, process, code):
        self._read(process)
        if not process.terminal:
            self._terminate(process, 'crashed', 'AI 工作进程异常退出，请重试或检查安装文件。')
        self._dispose(process)

    def _dispose(self, process):
        if process.disposed or process.state() != QProcess.ProcessState.NotRunning:
            return
        process.disposed = True
        process.timer.stop()
        self._release_source(process)
        if process in self._retired:
            self._retired.remove(process)
        shutil.rmtree(process.directory, ignore_errors=True)
        process.deleteLater()

    def cancel(self, request_id=None, reason='user'):
        process = self._active
        if process is None or (request_id is not None and request_id != process.request_id):
            return False
        self._terminate(process, 'cancelled', 'AI 请求已取消。')
        return True

    def shutdown(self, total_ms=1500):
        self._closed = True
        self.cancel(reason='shutdown')
        deadline = time.monotonic()+max(0, total_ms)/1000
        for process in list(self._retired):
            process.kill()
            remaining = max(0, int((deadline-time.monotonic())*1000))
            if process.state() != QProcess.ProcessState.NotRunning:
                process.waitForFinished(remaining)
            self._dispose(process)
        return not self._retired

    def resume(self):
        """Reuse the service if a window close was abandoned after shutdown."""
        if not self._closed:
            return True
        if self._active is not None or self._retired:
            return False
        self._closed = False
        return True
