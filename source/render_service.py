"""Bounded, asynchronous Qt IPC for the isolated PDF raster process."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import uuid

from PySide6.QtCore import QObject, QProcess, QTimer, Signal


class RenderService(QObject):
    ready = Signal(object)
    failed = Signal(str)
    stateChanged = Signal()
    MAX_QUEUE = 10
    MAX_RESULT_BYTES = 96_000_000
    OPEN_TIMEOUT_MS = 30_000
    JOB_TIMEOUT_MS = 45_000
    PROFILE_TIMEOUT_MS = 750
    PROFILE_GRACE_MS = 25

    def __init__(self, parent=None):
        super().__init__(parent)
        self._temporary = tempfile.TemporaryDirectory(prefix="paperdesk-render-")
        self._process = None
        self._retired = []
        self._queue = []
        self._active = None
        self._opening = False
        self._source = None
        self._generation = 0
        self._epoch = 0
        self._job_serial = 0
        self._ready_epoch = None
        self._restarts = 0
        self._closed = False
        self._shutdown_complete = False
        self._document_error = None

    @property
    def busy(self):
        return self._opening or self._active is not None

    @property
    def queued(self):
        return len(self._queue)

    @property
    def generation(self):
        return self._generation

    def set_document(self, path, password="", generation=None):
        if self._closed:
            return self._generation
        reusable = (self._process is not None and
                    self._process.state() == QProcess.ProcessState.Running and
                    not self._opening and (self._active is None or self._active['op']=='text_profile') and self._document_error is None and
                    not self._process._render_error and not self._process._render_finished)
        profile_reopen = reusable and self._active is not None
        self._epoch += 1
        self._generation = self._generation + 1 if generation is None else generation
        self._source = (str(Path(path).resolve()), password)
        self._cancel_profiles(self._queue + ([self._active] if self._active else []))
        self._queue.clear()
        self._active = None
        self._restarts = 0
        self._document_error = None
        if reusable:
            # Opening in the idle interpreter releases the old Document and all
            # display lists, but avoids paying Python/native-library startup.
            self._opening = True
            self._process._render_timer.start(self.OPEN_TIMEOUT_MS)
            self._send_open(self._process)
            if profile_reopen:
                process, epoch = self._process, self._epoch
                QTimer.singleShot(self.PROFILE_GRACE_MS, lambda: self._profile_open_grace(process,epoch))
            self.stateChanged.emit()
        else:
            self._replace_process()
        return self._generation

    def request_render(self, page, scale, clip, callback, priority="page", hide_rect=None):
        if priority not in ("page", "thumbnail"):
            raise ValueError("Unknown render priority")
        request = self._new_request("render", page, callback, priority)
        request.update(scale=float(scale), clip=None if clip is None else list(clip),
                       hide_rect=None if hide_rect is None else list(hide_rect))
        if priority == "page":
            # There is only one viewport. Rapid zoom/scroll must not build a queue.
            self._queue = [job for job in self._queue if job["priority"] != "page"]
        else:
            self._queue = [job for job in self._queue if not (
                job["priority"] == "thumbnail" and job["page"] == page)]
        self._enqueue(request)
        active = self._active
        if priority == 'page' and active is not None and active['op']=='text_profile':
            self._cancel_profiles([active])
            # Do not turn an ordinary 2-10 ms analysis into a 200 ms cold start.
            # The GUI stays asynchronous; only this worker gets a short grace.
            if not active.get('_page_grace'):
                active['_page_grace'] = True
                process = self._process
                QTimer.singleShot(self.PROFILE_GRACE_MS, lambda: self._profile_page_grace(process,active))
        elif priority == "page" and active is not None and active["op"] == "render" and (
                active["priority"] == "thumbnail" or active["page"] != page):
            # A slow page cannot hold navigation hostage. Same-page zoom/scroll
            # finishes its active render and then consumes the latest request.
            if active["priority"] == "thumbnail" and not any(
                    job["priority"] == "thumbnail" and job["page"] == active["page"]
                    for job in self._queue):
                self._enqueue(active)
            self._cancel_profiles([active])
            self._active = None
            self._replace_process()
        else:
            self._dispatch()
        return request["job_id"]

    def _profile_page_grace(self, process, request):
        if (self._closed or process is not self._process or request is not self._active
                or request['epoch'] != self._epoch):return
        request.pop('_page_grace',None)
        if not any(job['priority']=='page' for job in self._queue):return
        self._active = None
        self._replace_process()

    def _profile_open_grace(self, process, epoch):
        if (not self._closed and process is self._process and epoch==self._epoch and self._opening):
            self._replace_process()

    def request_page_info(self, page, callback):
        request = self._new_request("page_info", page, callback, "info")
        self._enqueue(request)
        self._dispatch()
        return request["job_id"]

    def request_text_profile(self, page, callback):
        """Optional analysis: latest pending page only, behind visible work."""
        request = self._new_request('text_profile', page, callback, 'profile')
        self._cancel_profiles([job for job in self._queue if job['priority'] == 'profile'])
        self._queue = [job for job in self._queue if job['priority'] != 'profile']
        self._enqueue(request)
        self._dispatch()
        return request['job_id']

    def has_thumbnail(self, page):
        return any(job and job['op'] == 'render' and job['priority'] == 'thumbnail'
                   and job['page'] == page and job['generation'] == self.generation
                   for job in (self._active, *self._queue))

    def cancel_pending(self, priority="page"):
        self._cancel_profiles([job for job in self._queue if priority is None or job['priority'] == priority])
        self._queue = [job for job in self._queue if priority is not None and job["priority"] != priority]
        self.stateChanged.emit()

    @staticmethod
    def _cancel_profiles(requests):
        # Advisory callers maintain pending markers. Always complete cancelled
        # profiles, after the current state transition, without changing the
        # established silent cancellation semantics of render requests.
        for request in requests:
            if request['op'] != 'text_profile':continue
            callback = request.get('callback')
            if callback is None:continue
            request['callback'] = None
            result = {'cancelled':True, 'error':'文字建议已取消。',
                      'generation':request['generation'], 'job_id':request['job_id']}
            QTimer.singleShot(0, lambda done=callback, value=result: done(value))

    def _new_request(self, operation, page, callback, priority):
        self._job_serial += 1
        return {"op": operation, "page": int(page), "callback": callback,
                "priority": priority, "job_id": self._job_serial,
                "generation": self._generation, "epoch": self._epoch}

    def _enqueue(self, request):
        if self._closed or self._source is None:
            self._cancel_profiles([request])
            return
        if self._document_error is not None:
            self._deliver(request, {"error": self._document_error,
                                    "generation": self._generation, "job_id": request["job_id"]})
            return
        self._queue.append(request)
        rank = {"page": 0, "info": 1, "thumbnail": 2, "profile": 3}
        while len(self._queue) > self.MAX_QUEUE:
            worst = max(range(len(self._queue)), key=lambda i: (rank[self._queue[i]["priority"]], -i))
            self._cancel_profiles([self._queue.pop(worst)])
        self._queue.sort(key=lambda job: rank[job["priority"]])
        self.stateChanged.emit()

    def _replace_process(self):
        if self._closed or self._source is None:
            return
        old = self._process
        self._process = None
        if old is not None:
            self._retired.append(old)
            old.kill()
        self._opening = True
        process = QProcess(self)
        process.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        process._render_buffer = bytearray()
        process._render_error = None
        process._render_finished = False
        process._render_timer = QTimer(process)
        process._render_timer.setSingleShot(True)
        process._render_timer.timeout.connect(self._timed_out)
        process._render_dir = Path(self._temporary.name) / uuid.uuid4().hex
        process._render_dir.mkdir()
        self._process = process
        # Bound slots avoid Python closure cycles retaining both a QProcess and
        # its QObject parent through deferred C++ destruction.
        process.started.connect(self._started)
        process.readyReadStandardOutput.connect(self._read)
        process.readyReadStandardError.connect(self._discard_stderr)
        process.finished.connect(self._finished)
        process.errorOccurred.connect(self._process_error)
        if getattr(sys, "frozen", False):
            program, arguments = sys.executable, ["--render-worker"]
        else:
            worker = str(Path(__file__).with_name("render_worker.py"))
            program, arguments = sys.executable, [worker]
            base = getattr(sys, "_base_executable", sys.executable)
            if os.name == "nt" and Path(base).resolve() != Path(sys.executable).resolve():
                # Windows venv python.exe is a redirector: killing/waiting for
                # it does not wait for the real child interpreter to release
                # its PDF/cache handles. Supervise that interpreter directly,
                # preserving this environment's import paths (including venv
                # extension modules). Frozen releases already use one process.
                if Path(sys.executable).stem.lower() == "pythonw":
                    candidate = Path(base).with_name("pythonw.exe")
                    if candidate.is_file():
                        base = str(candidate)
                bootstrap = ("import runpy,sys;sys.path[:]=%r;"
                             "runpy.run_path(%r,run_name='__main__')") % (list(sys.path), worker)
                program, arguments = base, ["-c", bootstrap]
        process.start(program, arguments)
        process._render_timer.start(self.OPEN_TIMEOUT_MS)
        self.stateChanged.emit()

    def _timed_out(self):
        process = self.sender().parent()
        if process is not self._process or self._closed:
            return
        if self._active is not None and self._active['op'] == 'text_profile':
            # A slow advisory scan must not turn a usable PDF into an error state.
            request, self._active = self._active, None
            self._replace_process()
            if request['epoch'] == self._epoch:
                self._deliver(request, {'error':'文字建议分析超时。', 'job_id':request['job_id'],
                                        'generation':self._generation})
            return
        process._render_error = 'PDF 预览超时，已停止后台任务；编辑内容仍保留，可保存后重新打开。'
        process.kill()

    def _started(self):
        process = self.sender()
        if process is not self._process or self._closed:
            # A process can be preempted while QProcess is still Starting.
            # kill() before startup finishes may have had no process to kill.
            process.kill()
            return
        self._send_open(process)

    def _send_open(self, process):
        path, password = self._source
        self._write({"op": "open", "path": path, "password": password,
                     "output_dir": str(process._render_dir), "generation": self._generation,
                     "epoch": self._epoch})

    def _write(self, message):
        if self._process is not None:
            self._process.write((json.dumps(message, ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8"))

    def _dispatch(self):
        if self._closed or self._opening or self._active is not None or self._process is None:
            return
        if not self._queue:
            self.stateChanged.emit()
            return
        self._active = self._queue.pop(0)
        self._process._render_timer.start(self.PROFILE_TIMEOUT_MS if self._active['op']=='text_profile' else self.JOB_TIMEOUT_MS)
        self._write({key: value for key, value in self._active.items()
                     if key not in ("callback", "priority") and not key.startswith('_')})
        self.stateChanged.emit()

    def _discard_stderr(self):
        self.sender().readAllStandardError()

    def _read(self):
        process = self.sender()
        data = bytes(process.readAllStandardOutput())
        if process is not self._process or self._closed:
            return
        process._render_buffer.extend(data)
        if len(process._render_buffer) > 2_000_000:
            process.kill()
            return
        while b"\n" in process._render_buffer:
            line, _, rest = process._render_buffer.partition(b"\n")
            process._render_buffer = bytearray(rest)
            try:
                message = json.loads(line)
            except (ValueError, UnicodeDecodeError):
                continue
            if not isinstance(message, dict):
                continue
            self._message(process, message)
            if process is not self._process:
                return

    def _message(self, process, message):
        if (process is not self._process or self._closed or message.get("generation") != self._generation
                or message.get('epoch') != self._epoch):
            return
        if message.get("type") == "ready":
            process._render_timer.stop()
            self._opening = False
            if self._ready_epoch != self._epoch:
                self._ready_epoch = self._epoch
                message["sections"] = {int(k): v for k, v in message.get("sections", {}).items()}
                self.ready.emit(message)
            self._dispatch()
            return
        if self._opening and message.get("type") == "error":
            process._render_timer.stop()
            self._opening = False
            error = self._document_error = message.get("error", "无法打开预览文档。")
            epoch = self._epoch
            requests, self._queue = self._queue, []
            for request in requests:
                self._deliver(request, {"error": error,
                                        "job_id": request["job_id"], "generation": request['generation']})
            if self._epoch == epoch and self._process is process and not self._closed:
                self.failed.emit(error)
                self.stateChanged.emit()
            return
        request = self._active
        if request is None or message.get("job_id") != request["job_id"]:
            return
        process._render_timer.stop()
        self._active = None
        if request["epoch"] == self._epoch:
            if "path" in message:
                try:
                    path = Path(message.pop("path")).resolve(strict=True)
                    if path.parent != process._render_dir.resolve():
                        raise ValueError("预览缓存路径无效。")
                    expected = int(message["stride"]) * int(message["height"])
                    if not 0 < expected <= self.MAX_RESULT_BYTES or path.stat().st_size != expected:
                        raise ValueError("预览缓存大小无效。")
                    try:
                        message["samples"] = path.read_bytes()
                    finally:
                        path.unlink(missing_ok=True)
                except (OSError, ValueError, KeyError, TypeError, OverflowError, MemoryError) as error:
                    detail = '内存不足，无法接收页面预览。请降低缩放或关闭其他程序后重试。' if isinstance(error, MemoryError) else str(error)
                    message = {"error": detail, "job_id": request["job_id"],
                               "generation": self._generation}
            self._deliver(request, message)
        self._dispatch()

    @staticmethod
    def _deliver(request, result):
        callback = request.get("callback")
        if callback is not None:
            callback(result)

    def _process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._finish_process(self.sender())

    def _finished(self, code, status):
        self._finish_process(self.sender())

    def _finish_process(self, process):
        if process._render_finished:
            return
        process._render_finished = True
        process._render_timer.stop()
        shutil.rmtree(process._render_dir, ignore_errors=True)
        if process in self._retired:
            self._retired.remove(process)
        if process is not self._process or self._closed:
            process.deleteLater()
            return
        self._process = None
        process.deleteLater()
        self._opening = False
        active, self._active = self._active, None
        if self._restarts < 1 and not process._render_error:
            self._restarts += 1
            if active is not None:
                active.pop('_page_grace',None)
                if active['op'] != 'text_profile' or active.get('callback') is not None:
                    self._queue.insert(0, active)
            self._replace_process()
        else:
            error = process._render_error or "PDF 预览组件意外停止，请保存当前修改后重新打开，或检查组件完整性。"
            self._document_error = error
            epoch = self._epoch
            requests, self._queue = self._queue, []
            if active is not None:
                requests.insert(0, active)
            for request in requests:
                self._deliver(request, {"error": error, "generation": request['generation'],
                                        "job_id": request["job_id"]})
            if self._epoch == epoch and not self._closed:
                self.failed.emit(error)
                self.stateChanged.emit()

    def release_document(self):
        """Stop every worker synchronously so Windows source handles are free."""
        self._epoch += 1
        self._cancel_profiles(self._queue + ([self._active] if self._active else []))
        self._queue.clear()
        self._active = None
        self._opening = False
        self._source = None
        processes = self._retired + ([self._process] if self._process is not None else [])
        self._process = None
        self._retired = list(processes)
        for process in processes:
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
        for process in processes:
            if process.state() != QProcess.ProcessState.NotRunning:
                stopped = process.waitForFinished(5000)
                if not stopped and process.state() != QProcess.ProcessState.NotRunning:
                    raise RuntimeError('PDF 预览进程尚未释放文件，请稍后重试保存。')
        self._retired = []
        self.stateChanged.emit()

    def shutdown(self):
        if self._shutdown_complete:
            return
        self._closed = True
        self._cancel_profiles(self._queue + ([self._active] if self._active else []))
        self._queue.clear()
        self._active = None
        self._opening = False
        processes = self._retired + ([self._process] if self._process is not None else [])
        self._process = None
        # Retain ownership until termination is confirmed. If the OS cannot
        # stop a worker, report it and leave shutdown retryable rather than
        # pretending that locked source/snapshot files are safe to delete.
        self._retired = list(processes)
        for process in processes:
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
        for process in processes:
            if process.state() != QProcess.ProcessState.NotRunning:
                stopped = process.waitForFinished(5000)
                if not stopped and process.state() != QProcess.ProcessState.NotRunning:
                    raise RuntimeError("PDF 预览进程尚未退出，请稍后重试关闭。")
        self._retired = []
        self._source = None
        self._temporary.cleanup()
        self._shutdown_complete = True
