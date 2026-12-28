"""Asynchronous configuration checks; opening settings never starts OCR."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from PySide6.QtCore import QObject, QThread, Signal

from ai_ocr import RESPONSE_ERRORS
from ocr import OCRError
from xiaomi_local import LocalOCRSession


@dataclass(frozen=True)
class ValidationResult:
    status: str
    message: str
    fee: str = ''


_CANCELLED = ValidationResult('cancelled', '验证已取消。')


class _LocalValidation(QThread):
    def __init__(self, parent, config, release_previous, session_factory, timeout, temp_root):
        super().__init__(parent)
        self.config, self.release_previous = config, release_previous
        self.session_factory, self.timeout, self.temp_root = session_factory, timeout, temp_root
        self.cancelled = Event()
        self.result = ValidationResult('error', '本地验证未完成，请重试。')

    def run(self):
        try:
            # The host owns its normal session. Any handoff it has already
            # detached must run even if the dialog cancels before this thread.
            if self.release_previous is not None:
                self.release_previous()
        except Exception:
            self.result = ValidationResult('error', '无法关闭当前本地模型，请重试。')
            return
        if self.cancelled.is_set():
            self.result = _CANCELLED
            return
        try:
            self.result = self._probe()
        except Exception:
            self.result = ValidationResult('error', '无法启动本地模型，请检查运行环境。')

    def _probe(self):
        python_path = Path(self.config.python_path)
        model_path = Path(self.config.model_path)
        if not python_path.is_file():
            return ValidationResult('error', '未找到 Python 程序，请检查路径。')
        if not model_path.is_dir() or not (model_path / 'config.json').is_file():
            return ValidationResult('error', '未找到完整模型，请检查模型目录。')
        if self.cancelled.is_set():
            return _CANCELLED
        with TemporaryDirectory(prefix='paperdesk-ocr-check-', dir=self.temp_root,
                                ignore_cleanup_errors=True) as directory:
            runtime = self.session_factory(python_path, model_path)
            try:
                runtime.temporary_root = Path(directory)
                ready = runtime.warmup(timeout=self.timeout, cancelled=self.cancelled.is_set)
                if self.cancelled.is_set():
                    return _CANCELLED
                if ready.get('state') != 'ready' or type(ready.get('pid')) is not int:
                    return ValidationResult('error', '模型未能加载，请检查模型目录和运行环境。')
                return ValidationResult('ok', '本地模型加载成功。')
            except OCRError as error:
                if self.cancelled.is_set():
                    return _CANCELLED
                detail = str(error)
                if '超时' in detail:
                    return ValidationResult('timeout', '本地模型加载超时，请稍后重试。')
                if '内存' in detail:
                    return ValidationResult('error', '内存不足，请关闭占用内存的程序后重试。')
                # Do not put import tracebacks, paths or model details in the UI.
                return ValidationResult('error', '模型未能加载，请检查模型目录和运行环境。')
            finally:
                runtime.shutdown()


class OCRValidation(QObject):
    settled = Signal(object)  # ValidationResult

    def __init__(self, parent=None, *, cloud=None, check_local=None, check_cloud=None,
                 session_factory=LocalOCRSession, local_timeout=90, temp_root=None):
        super().__init__(parent)
        self._cloud, self._check_local, self._check_cloud = cloud, check_local, check_cloud
        self._session_factory, self._local_timeout, self._temp_root = session_factory, local_timeout, temp_root
        self._local = self._cloud_id = None
        self._cancelled = False
        if cloud is not None:
            cloud.settled.connect(self._cloud_finished)

    @property
    def busy(self):
        return self._local is not None or self._cloud_id is not None

    def start(self, config):
        if self.busy:
            raise OCRError('正在验证配置，请先等待或取消。')
        config.validate()
        self._cancelled = False
        if config.backend == 'local':
            release_previous = self._check_local() if self._check_local is not None else None
            thread = _LocalValidation(self, config, release_previous, self._session_factory,
                                      self._local_timeout, self._temp_root)
            self._local = thread
            thread.finished.connect(self._local_finished)
            try:
                thread.start()
            except Exception:
                self._local = None
                thread.deleteLater()
                raise
        else:
            if self._cloud is None:
                raise OCRError('云端验证不可用，请重新打开 AI OCR 配置。')
            if self._check_cloud is not None:
                self._check_cloud()
            if not self._cloud.resume():
                raise OCRError('上一项 AI OCR 正在结束，请稍后重试。')
            self._cloud_id = self._cloud.start_validation(config, is_current=lambda: not self._cancelled)

    def cancel(self):
        if not self.busy or self._cancelled:
            return False
        self._cancelled = True
        if self._local is not None:
            self._local.cancelled.set()
        else:
            self._cloud.cancel(self._cloud_id)
        return True

    def _local_finished(self):
        thread, self._local = self._local, None
        result = thread.result
        thread.deleteLater()
        self.settled.emit(_CANCELLED if self._cancelled and result.status == 'ok' else result)

    def _cloud_finished(self, request_id, outcome):
        if request_id != self._cloud_id:
            return
        self._cloud_id = None
        status, fee = outcome['status'], outcome.get('fee', '')
        if self._cancelled or status == 'cancelled':
            result = ValidationResult('cancelled', _CANCELLED.message, fee)
        elif status == 'ok' and (outcome.get('result') or {}).get('text') == 'ok':
            result = ValidationResult('ok', '云端模型识别成功。', fee)
        elif status == 'timeout':
            result = ValidationResult('timeout', '云端验证超时，请检查连接后重试。', fee)
        else:
            message = outcome.get('error') or '云端验证未通过，请检查模型和连接。'
            if message == RESPONSE_ERRORS['truncated']:
                message = '云端返回不完整，请稍后重试或更换模型。'
            self.settled.emit(ValidationResult('error', message, fee))
            return
        self.settled.emit(result)
