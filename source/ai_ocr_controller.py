"""One cloud OCR job across region and formula entry points."""
from __future__ import annotations

from pathlib import Path
import secrets
import sys
import tempfile
import time
from types import SimpleNamespace

from PySide6.QtCore import QObject, QProcess, QThread, QTimer, Signal

from ai_ocr import RESPONSE_ERRORS, currency_for_model, forecast_cost, model_details, request_prompt
from ai_ocr_worker import MAX_CLOUD_PNG, MAX_PDF_SNAPSHOT, PLAN_KEYS
from ai_process_service import AiProcessService
from ai_usage import estimate_request_cost
from ocr import OCRError
from xiaomi_ocr import MAX_IMAGE_EDGE, MAX_IMAGE_PIXELS


class AIOCRProcess(AiProcessService):
    plan_keys = PLAN_KEYS
    drained = Signal()

    @property
    def draining(self):
        return bool(self._retired)

    def _dispose(self, process):
        retired = process in self._retired
        super()._dispose(process)
        if retired and not self._retired:
            self.drained.emit()

    @staticmethod
    def _release_source(process):
        # During a cancelled raster, the child can still hold the PDF open on
        # Windows. Keep the lease until _dispose observes the stopped child.
        if process.terminal and process.state() != QProcess.ProcessState.NotRunning:
            return
        AiProcessService._release_source(process)

    def _command(self):
        if getattr(sys, 'frozen', False):
            return sys.executable, ['--ai-ocr-worker']
        worker = str(Path(__file__).with_name('ai_ocr_worker.py'))
        base = getattr(sys, '_base_executable', sys.executable)
        if sys.platform == 'win32' and Path(base).resolve() != Path(sys.executable).resolve():
            bootstrap = ('import runpy,sys;sys.path[:]=%r;runpy.run_path(%r,run_name="__main__")'
                         % (list(sys.path), worker))
            return base, ['-c', bootstrap]
        return sys.executable, [worker]


class _Preparation(QThread):
    def __init__(self, prepare, temp_root, parent):
        super().__init__(parent)
        self.prepare, self.temp_root = prepare, temp_root
        self.lease = self.input = None
        self.error = ''

    def run(self):
        try:
            if self.isInterruptionRequested():
                return
            blob, spec = self.prepare()
            if self.isInterruptionRequested():
                return
            if not isinstance(blob, bytes) or not blob:
                raise OCRError('无法生成待识别的图片。')
            maximum = {'png': MAX_CLOUD_PNG, 'region': MAX_PDF_SNAPSHOT, 'formula-pdf': MAX_PDF_SNAPSHOT,
                       'clipboard': MAX_IMAGE_PIXELS * 4}[spec['kind']]
            if len(blob) > maximum:
                raise OCRError('图片过大，请缩小识别范围。')
            self.lease = tempfile.TemporaryDirectory(prefix='paperdesk-ocr-input-', dir=self.temp_root,
                                                      ignore_cleanup_errors=True)
            path = Path(self.lease.name) / 'input'
            with path.open('wb') as file, memoryview(blob) as view:
                for offset in range(0, len(blob), 1024 * 1024):
                    if self.isInterruptionRequested():
                        return
                    file.write(view[offset:offset+1024*1024])
            self.input = dict(spec, path=str(path))
        except (OCRError, ValueError) as error:
            self.error = str(error)
        except Exception:
            self.error = '无法准备待识别的图片，请重新选择。'
        finally:
            self.prepare = None


class _DirectoryLease:
    def __init__(self, temporary_directory):
        self.directory = temporary_directory

    def close(self):
        self.directory.cleanup()


class AIOCRController(QObject):
    """All entry points share the budget and one cancellable request.

    ``account(url, currency)`` returns the application's current-run ledger
    bucket. ``check_budget(url, currency, estimate)`` may raise OCRError to
    enforce the reading limit and prevent concurrent spend across both tools.
    Work may never reach the network without rechecking the owner and budget.
    """
    stateChanged = Signal(int, str)  # preparing, recognizing, cancelling
    settled = Signal(int, object)  # status, result, error, fee, usage_unknown, may_have_billed

    def __init__(self, parent=None, *, account, check_budget=None, temp_root=None, process=None):
        super().__init__(parent)
        self._account = account
        self._check_budget = check_budget
        self._process = AIOCRProcess(self, temp_root=temp_root) if process is None else process
        self._temp_root = temp_root
        self._process.prepared.connect(self._grant)
        self._process.settled.connect(self._settled)
        self._process.drained.connect(self._on_drained)
        self._current = None
        self._serial = 0
        self._closed = False

    @property
    def busy(self):
        return self._current is not None

    def _new_request(self, config, task, is_current):
        if self._closed or self.busy:
            raise OCRError('已有 AI OCR 正在运行，请先取消或等待完成。')
        config.validate()
        if config.backend != 'cloud':
            raise OCRError('请先选择云端识别。')
        request_prompt(task)
        _, url, _ = model_details(config.model)
        guard = getattr(self, 'send_guard', None)
        if guard:
            guard.ocr(url, config.model, task)
            if self._closed or self.busy or (is_current and not is_current()):
                raise OCRError('识别对象已变化，请重新选择。')
        self._serial += 1
        job = SimpleNamespace(id=self._serial, model=config.model, url=url, task=task,
                              currency=currency_for_model(config.model), budget=config.budget,
                              estimate=forecast_cost(config.model, task), is_current=is_current,
                              process_id=None, prep=None, cancelled=False, rejection='', recognizing=False,
                              timed_out=False, pending_outcome=None)
        self._preflight(job)
        self._current = job
        job.timer = QTimer(self)
        job.timer.setSingleShot(True)
        period = self._process.prepare_timeout_ms / 1000
        job.deadline, job.wall_deadline = time.monotonic() + period, time.time() + period
        job.timer.timeout.connect(lambda: self._expire_preparation(job))
        job.timer.start(max(1, int(period * 1000)))
        return job

    def _preflight(self, job):
        ledger = self._account(job.url, job.currency)
        if ledger['unknown']:
            raise OCRError('上次请求的费用未知，请核对服务商账单。')
        if job.estimate is None or ledger['cost'] + job.estimate > job.budget:
            raise OCRError('预计费用超过 AI OCR 本次运行额度，请调整额度。')
        if self._check_budget is not None:
            self._check_budget(job.url, job.currency, job.estimate)

    def start_png(self, config, png_path, task, *, source_lease=None, is_current=None):
        """Use an already prepared PNG. Transfers ownership of source_lease."""
        try:
            spec = {'kind': 'png', 'path': str(Path(png_path).absolute())}
            job = self._new_request(config, task, is_current)
        except Exception:
            if source_lease is not None:
                source_lease.close()
            raise
        try:
            self._launch(job, spec, source_lease)
        except Exception:
            self._clear(job)
            raise
        self._announce(job)
        return job.id

    def start_validation(self, config, *, is_current=None):
        """Run a one-image probe through the same spend gate as live OCR."""
        job = self._new_request(config, 'validation', is_current)
        try:
            challenge = f'{secrets.randbelow(1_000_000):06d}'
            self._launch(job, {'kind': 'validation', 'challenge': challenge}, None)
        except Exception:
            self._clear(job)
            raise
        self._announce(job)
        return job.id

    def start_prepared(self, config, task, prepare, *, is_current=None):
        """Run a bounded, no-GUI ``prepare() -> bytes`` before starting transport."""
        return self._start_input(config, task, lambda: (prepare(), {'kind': 'png'}), is_current)

    def _start_input(self, config, task, prepare, is_current):
        job = self._new_request(config, task, is_current)
        try:
            thread = _Preparation(prepare, self._temp_root, self)
            job.prep = thread
            thread.finished.connect(self._prepared)
            thread.start()
        except Exception:
            self._clear(job)
            raise
        self._announce(job)
        return job.id

    def _announce(self, job):
        # Do not emit before callers receive and record their request ID.
        def announce():
            if self._current is job and not job.cancelled and not job.recognizing:
                self.stateChanged.emit(job.id, 'preparing')
        QTimer.singleShot(0, announce)

    def start_region(self, config, snapshot, clip, *, is_current=None):
        spec = dict(kind='region', rect=list(clip), edge=config.image_edge)
        return self._start_input(config, 'document', lambda: (snapshot, spec), is_current)

    def start_formula(self, config, *, image=None, snapshot=None, rect=None, is_current=None):
        if image is None:
            spec = dict(kind='formula-pdf', rect=list(rect), edge=config.image_edge)
            return self._start_input(config, 'formula', lambda: (snapshot, spec), is_current)

        def stage_clipboard():
            from PySide6.QtGui import QImage
            w, h = image.width(), image.height()
            if min(w, h) < 1 or max(w, h) > MAX_IMAGE_EDGE or w*h > MAX_IMAGE_PIXELS:
                raise OCRError('剪贴板图片过大或为空，请裁剪公式区域。')
            data = image.convertToFormat(QImage.Format.Format_ARGB32)
            if data.isNull():
                raise OCRError('无法准备剪贴板图片。')
            return bytes(data.constBits()), dict(kind='clipboard', width=w, height=h, stride=data.bytesPerLine(),
                                                 format='argb32', edge=config.image_edge)

        return self._start_input(config, 'formula', stage_clipboard, is_current)

    def _prepared(self):
        thread = self.sender()
        job = self._current
        owned = thread.lease
        thread.lease = None
        lease = _DirectoryLease(owned) if owned is not None else None
        thread.deleteLater()
        if job is None or job.prep is not thread:
            if lease is not None:
                lease.close()
            return
        job.prep = None
        if self._expired(job):
            self._expire_preparation(job)
        if job.cancelled or not self._is_current(job):
            if lease is not None:
                lease.close()
            self._finish(job, 'timeout' if job.timed_out else 'cancelled', job.rejection or 'AI OCR 已取消。')
        elif thread.error or thread.input is None:
            if lease is not None:
                lease.close()
            self._finish(job, 'error', thread.error or '无法准备待识别的图片。')
        else:
            try:
                self._launch(job, thread.input, lease)
            except Exception:
                self._finish(job, 'error', '无法启动云端识别。')

    def _launch(self, job, spec, lease):
        plan = dict(url=job.url, model=job.model, task=job.task, input=spec)
        job.process_id = self._process.start(plan, source_lease=lease)

    @staticmethod
    def _expired(job):
        return time.monotonic() >= job.deadline or time.time() >= job.wall_deadline

    def _expire_preparation(self, job):
        if self._current is not job or job.recognizing or job.cancelled or job.pending_outcome is not None:
            return
        job.timed_out = True
        job.rejection = '准备图片超时，请缩小识别范围后重试。'
        self.cancel(job.id)

    @staticmethod
    def _is_current(job):
        try:
            return job.is_current is None or bool(job.is_current())
        except (RuntimeError, AttributeError):
            return False

    def _grant(self, process_id, _prepared):
        job = self._current
        if job is None or job.process_id != process_id:
            return
        if self._expired(job):
            self._expire_preparation(job)
            return
        if job.cancelled or not self._is_current(job):
            self._process.cancel(process_id)
            return
        try:
            self._preflight(job)
        except OCRError as error:
            job.rejection = str(error)
            self._process.cancel(process_id)
            return
        if self._process.grant(process_id):
            job.timer.stop()
            job.recognizing = True
            self.stateChanged.emit(job.id, 'recognizing')

    def _settled(self, process_id, outcome):
        job = self._current
        if job is None or job.process_id != process_id:
            return
        job.timer.stop()
        job.pending_outcome = outcome
        if not self._process.draining:
            self._on_drained()

    def _on_drained(self):
        job = self._current
        if job is None or job.pending_outcome is None:
            return
        outcome = job.pending_outcome
        status, result = outcome['status'], outcome['result']
        unknown = outcome['usage_unknown']
        billed = outcome['may_have_billed']
        fee = ''
        if status == 'ok' or unknown:
            ledger = self._account(job.url, job.currency)
            price = estimate_request_cost(job.model, result.get('usage'), result.get('service_tier', 'default'),
                started_at=result.get('started_at'), finished_at=result.get('finished_at')) if result else None
            ledger['requests'] += 1
            if price is None:
                ledger['unknown'] = unknown = True
                fee = f'本次费用未知（{job.currency}）'
            else:
                ledger['cost'] += price.amount
                amount = '低于 0.000001' if 0 < price.amount < .000001 else f'{price.amount:.6f}'.rstrip('0').rstrip('.')
                fee = f'本次估算 {amount} {price.currency}'
            ledger['last'] = 'AI OCR · ' + fee
        error = job.rejection or outcome['error']
        if job.rejection:
            status = 'timeout' if job.timed_out else 'error'
        elif job.cancelled or not self._is_current(job):
            status, error = 'cancelled', 'AI OCR 已取消。'
        elif status == 'ok' and result.get('ocr_error'):
            status, error = 'error', RESPONSE_ERRORS.get(result['ocr_error'], RESPONSE_ERRORS['invalid'])
        elif status == 'ok' and not isinstance(result.get('text'), str):
            status, error = 'error', RESPONSE_ERRORS['invalid']
        self._finish(job, status, error, result=result if status == 'ok' else None, fee=fee,
                     usage_unknown=unknown, may_have_billed=billed,
                     error_code=outcome.get('error_code') if status == 'error' and not job.rejection else None)

    def _finish(self, job, status, error, *, result=None, fee='', usage_unknown=False,
                may_have_billed=False, error_code=None):
        if self._current is not job:
            return
        self._clear(job)
        outcome = dict(status=status, error=error, result=result, fee=fee,
                       usage_unknown=usage_unknown, may_have_billed=may_have_billed)
        if error_code:
            outcome['error_code'] = error_code
        self.settled.emit(job.id, outcome)

    def _clear(self, job):
        job.timer.stop()
        job.timer.deleteLater()
        self._current = None

    def cancel(self, request_id=None):
        job = self._current
        if job is None or (request_id is not None and request_id != job.id) or job.cancelled:
            return False
        job.cancelled = True
        self.stateChanged.emit(job.id, 'cancelling')
        if job.prep is not None:
            job.prep.requestInterruption()
        elif job.process_id is not None:
            self._process.cancel(job.process_id)
        return True

    def shutdown(self, total_ms=1500):
        self._closed = True
        self.cancel()
        stopped = self._process.shutdown(total_ms)
        return stopped and not self.busy

    def resume(self):
        if not self._process.resume():
            return False
        self._closed = False
        return True
