"""Cancelable Qt process boundary for equation previews."""
import base64
import json
from pathlib import Path
import sys

from PySide6.QtCore import QObject, QProcess, QTimer, Signal
from formula_render import RenderedFormula, normalize_input


class FormulaService(QObject):
    ready = Signal(int, object)
    failed = Signal(int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.serial = 0
        self.process = None
        self.retired = []

    def render(self, draft):
        self.cancel()
        serial = self.serial
        try:
            draft = normalize_input(draft)
        except Exception as error:
            QTimer.singleShot(0, lambda s=serial, e=str(error): self.failed.emit(s, e))
            return serial
        process = QProcess(self)
        process.buffer = bytearray()
        process.serial = serial
        process.timer = QTimer(process)
        process.timer.setSingleShot(True)
        process.timer.timeout.connect(lambda: self._fail(process, '公式渲染超时，请简化输入。'))
        self.process = process
        process.readyReadStandardOutput.connect(lambda: self._read(process))
        process.readyReadStandardError.connect(lambda: process.readAllStandardError())
        process.finished.connect(lambda code, status: self._finished(process, code))
        process.errorOccurred.connect(lambda error: self._fail(process, '公式组件启动失败。') if error == QProcess.ProcessError.FailedToStart else None)
        encoded = (json.dumps(draft, ensure_ascii=True) + '\n').encode('ascii')
        process.started.connect(lambda: (process.write(encoded), process.closeWriteChannel()))
        arguments = ['--formula-worker'] if getattr(sys, 'frozen', False) else [str(Path(__file__).with_name('formula_worker.py'))]
        process.start(sys.executable, arguments)
        process.timer.start(10_000)
        return serial

    def _read(self, process):
        chunk = bytes(process.readAllStandardOutput())
        if process is not self.process:
            return
        if len(process.buffer) + len(chunk) > 18_000_000:
            self._fail(process, '公式输出过大。')
        else:
            process.buffer.extend(chunk)

    def _fail(self, process, message):
        if process is self.process:
            serial = process.serial
            self.cancel()
            self.failed.emit(serial, message)
        if process.state() == QProcess.ProcessState.NotRunning:
            self._retire_done(process)

    def _finished(self, process, code):
        process.timer.stop()
        if process is self.process:
            self._read(process)
            if process is not self.process:
                return  # The read limit already failed and retired this job.
            self.process = None
            try:
                if code:
                    raise ValueError('公式组件异常退出。')
                payload = json.loads(process.buffer)
                if payload.get('error'):
                    raise ValueError(payload['error'])
                result = RenderedFormula(payload['source'], base64.b64decode(payload['svg'], validate=True),
                                         base64.b64decode(payload['pdf'], validate=True),
                                         float(payload['width']), float(payload['height']))
                self.ready.emit(process.serial, result)
            except Exception as error:
                self.failed.emit(process.serial, str(error))
        self._retire_done(process)

    def _retire_done(self, process):
        if getattr(process, '_formula_disposed', False):
            return
        process._formula_disposed = True
        if process in self.retired:
            self.retired.remove(process)
        process.deleteLater()

    def cancel(self):
        self.serial += 1
        process, self.process = self.process, None
        if process is not None:
            process.timer.stop()
            self.retired.append(process)
            process.kill()

    def shutdown(self):
        self.cancel()
        for process in list(self.retired):
            process.kill()
            process.waitForFinished(2000)
