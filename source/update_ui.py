"""Explicit local/GitHub updates; the active editor remains usable on failure."""
from pathlib import Path
import tempfile
import threading

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QPlainTextEdit, QProgressBar, QFileDialog)

from feedback_ui import choose_modal, notify
from version import VERSION
from ribbon_icons import ribbon_icon
from update_core import find_install_root, current_install, install_update, rollback, inspect_package, UpdateError
from update_github import check_latest, download_release, UpdateCancelled, REPO


def _same_running_major(version):
    return version.partition('.')[0] == VERSION.partition('.')[0]


class UpdateWorker(QThread):
    progress = Signal(int, int)

    def __init__(self, function, parent):
        super().__init__(parent)
        self.function = function
        self.cancelled = threading.Event()
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.function(self)
        except Exception as exc:
            self.error = exc


class UpdateDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('PaperDesk · 更新与回退')
        self.resize(650, 436)
        self.restart_requested = False
        self.worker = None
        self.latest = None
        self.install_root = find_install_root()
        self.setModal(True)
        layout = QVBoxLayout(self)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.local = QPushButton('安装本地更新包…')
        self.check = QPushButton('检查 GitHub 更新')
        self.install = QPushButton('下载并安装更新')
        row = QHBoxLayout()
        for button in (self.local, self.check, self.install):
            row.addWidget(button)
        layout.addLayout(row)
        hint = QLabel(f'在线更新仅从 GitHub 开源仓库 {REPO} 获取公开正式版本。')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.notices = QPushButton('隐私与开源许可')
        self.notices.clicked.connect(self.show_notices)
        layout.addWidget(self.notices)
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setPlaceholderText('更新包会先校验，再切换版本。安装完成后重启生效；上一版保留供回退。')
        layout.addWidget(self.notes, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        row = QHBoxLayout()
        self.back = QPushButton('回退到上一版本')
        self.cancel = QPushButton('取消下载')
        self.restart = QPushButton('立即重启')
        self.close_button = QPushButton('关闭')
        self.install.setObjectName('primary')
        for control, icon in ((self.local, 'open'), (self.check, 'update'),
                              (self.back, 'undo'), (self.restart, 'rotate')):
            control.setIcon(ribbon_icon(icon))
        for button in (self.back, self.cancel, self.restart, self.close_button):
            row.addWidget(button)
        layout.addLayout(row)
        self.local.clicked.connect(self.install_local)
        self.check.clicked.connect(self.check_remote)
        self.install.clicked.connect(self.install_remote)
        self.back.clicked.connect(self.revert)
        self.cancel.clicked.connect(self.cancel_download)
        self.restart.clicked.connect(self.request_restart)
        self.close_button.clicked.connect(self.reject)
        self._refresh()

    def _current(self):
        return current_install(self.install_root) if self.install_root else None

    def show_notices(self):
        from ai_privacy import show_notices
        show_notices(self)

    def _refresh(self):
        current = self._current()
        busy = self.worker is not None
        can_update = bool(current and _same_running_major(current['version']))
        summary = (f'正在运行：{VERSION}\n安装位置：{self.install_root}\n下次启动版本：{current["version"]}' if current else
                   f'正在运行：{VERSION}\n请先使用基线安装器安装到固定目录，再使用一键更新。')
        if current and not can_update:
            summary += '\n请重启 PaperDesk 后更新。'
        self.summary.setText(summary)
        for button in (self.local, self.check):
            button.setEnabled(can_update and not busy)
        compatible = can_update and self.latest and self.latest['is_newer'] and _same_running_major(self.latest['version'])
        self.install.setEnabled(bool(compatible) and not busy)
        self.back.setEnabled(bool(current and current['previous']) and not busy)
        self.restart.setEnabled(bool(current and current['version'] != VERSION) and not busy)
        self.cancel.setEnabled(busy and getattr(self, '_can_cancel', False))
        self.close_button.setEnabled(not busy)

    def _start(self, function, done, message, *, failure_title, retry, cancellable=False):
        if self.worker:
            return
        self.status.setText(message)
        self.progress.setRange(0, 0)
        self._can_cancel = cancellable
        worker = UpdateWorker(function, self)
        self.worker = worker
        worker.progress.connect(self._progress)

        def finished():
            self.worker = None
            self.progress.setRange(0, 100)
            try:
                if worker.error:
                    self.progress.setValue(0)
                    if isinstance(worker.error, UpdateCancelled):
                        self.status.setText(str(worker.error))
                    else:
                        self._show_failure(failure_title, worker.error, retry)
                else:
                    self.progress.setValue(100)
                    done(worker.result)
            finally:
                self._refresh()
                worker.deleteLater()
        worker.finished.connect(finished)
        self._refresh()
        worker.start()

    def _show_failure(self, title, error, retry):
        self.status.clear()
        notify(self, title, str(error), level='alert', actions=(retry,))

    def _progress(self, received, total):
        if total:
            self.progress.setRange(0, 100)
            self.progress.setValue(min(100, round(received * 100 / total)))

    def _installed(self, result):
        self.latest = None
        self.status.setText(f'版本 {result["version"]} 已准备好。重启后生效，当前 PDF 不受更新影响。')

    def install_local(self):
        current = self._current()
        if self.worker or not (current and _same_running_major(current['version'])):
            return
        path, _ = QFileDialog.getOpenFileName(self, '选择 PaperDesk 便携更新包', '', 'PaperDesk 更新包 (*.zip)')
        if path:
            self._start(lambda _: install_update(path, self.install_root, running_version=VERSION), self._installed,
                        '正在校验并安装本地更新，请稍候…', failure_title='安装更新失败',
                        retry=('选择更新包…', self.install_local))

    def check_remote(self):
        current = self._current()
        if self.worker or not (current and _same_running_major(current['version'])):
            return
        self.latest = None
        self.notes.clear()

        def done(release):
            if not release['is_newer'] and release['version'] != current['version']:
                self.status.setText(f'当前版本高于公开版本 {release["version"]}，无需更新。')
                return
            self.latest = release
            self.notes.setPlainText(f'{release["name"]}\n\n{release["body"][:12000]}')
            if not _same_running_major(release['version']):
                self.status.setText('新主版本需要新的基线安装器，请在仓库 Release 页面下载。')
            else:
                self.status.setText(f'发现新版本 {release["version"]}。' if release['is_newer'] else '已是最新版本。')
        self._start(lambda worker: check_latest(current_version=current['version'], cancelled=worker.cancelled.is_set),
                    done, '正在检查 GitHub 正式版本…', failure_title='检查更新失败',
                    retry=('重试', self.check_remote), cancellable=True)

    def install_remote(self):
        release = self.latest
        current = self._current()
        if (self.worker or not (current and _same_running_major(current['version']))
                or not (release and release['is_newer'] and _same_running_major(release['version']))):
            return
        def work(worker):
            # Downloads and extraction stay on the installation drive.
            with tempfile.TemporaryDirectory(prefix='.download-', dir=self.install_root) as directory:
                package = download_release(release, directory,
                    progress=lambda received, total: worker.progress.emit(received, total),
                    cancelled=worker.cancelled.is_set)
                if worker.cancelled.is_set():
                    raise UpdateCancelled('已取消更新下载。')
                info = inspect_package(package, current['version'])
                if info['version'] != release['version']:
                    raise UpdateError('更新包内版本与所选 GitHub 发布版本不一致。')
                if worker.cancelled.is_set():
                    raise UpdateCancelled('已取消更新，未切换安装版本。')
                return install_update(package, self.install_root, running_version=VERSION)
        self._start(work, self._installed, '正在下载、校验并安装更新…', failure_title='安装更新失败',
                    retry=('重试', self.install_remote), cancellable=True)

    def revert(self):
        current = self._current()
        if self.worker or not (current and current['previous']):
            return
        choice = choose_modal(self, '回退版本', f'下次启动将使用 {current["previous"]}。已保存的 PDF 保持原样。',
                              (('revert', '回退版本'), ('cancel', '取消')), default='cancel', cancel='cancel')
        if choice == 'revert':
            self._start(lambda _: rollback(self.install_root), self._installed, '正在校验上一版本…',
                        failure_title='回退版本失败', retry=('重试', self.revert))

    def cancel_download(self):
        if self.worker:
            self.worker.cancelled.set()
            self.cancel.setEnabled(False)
            self.status.setText('已请求取消；等待当前网络读取结束。如果已进入安装校验，将安全完成版本切换。')

    def request_restart(self):
        if not self.worker:
            self.restart_requested = True
            self.accept()

    def reject(self):
        if not self.worker:
            super().reject()

    def closeEvent(self, event):
        if self.worker:
            event.ignore()
        else:
            super().closeEvent(event)
