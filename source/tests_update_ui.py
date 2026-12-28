"""Real asynchronous UI transitions with isolated, entirely mocked update I/O."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QEvent, QEventLoop, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QLineEdit
from shiboken6 import isValid

import update_ui as updates


QT = QApplication.instance() or QApplication([])
QA = Path(__file__).resolve().parents[1] / '.build/qa/update_ui/EXT'


class UpdateUiTests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix='paperdesk-update-ui-', dir=QA)
        self.root = Path(self.temporary.name)
        self.package = self.root / 'fixture.zip'
        self.package.write_bytes(b'local dummy; all inspection is mocked')
        self.current = {'schema': 1, 'version': '1.0.0', 'directory': 'versions/1.0.0',
                        'previous': None, 'install_root': str(self.root)}
        self.release = {'version': '1.0.1', 'is_newer': True, 'name': 'PaperDesk 1.0.1',
                        'body': 'Local fixture release notes.'}
        self.dialog = None
        self.gates = []
        self.patchers = [patch.object(updates, 'VERSION', '1.0.0')]
        self.patchers[0].start()
        self.mocks = {}
        functions = {'find_install_root': self.root, 'current_install': None,
                     'check_latest': self.release, 'download_release': self.package,
                     'inspect_package': {'version': '1.0.1'}, 'install_update': {'version': '1.0.1'},
                     'rollback': {'version': '1.0.0'}}
        for name, result in functions.items():
            patcher = patch.object(updates, name, return_value=result)
            self.patchers.append(patcher)
            self.mocks[name] = patcher.start()
        self.mocks['current_install'].side_effect = lambda _: dict(self.current) if self.current else None

    def tearDown(self):
        for gate in self.gates:
            gate.set()
        if self.dialog is not None and isValid(self.dialog):
            worker = self.dialog.worker
            if worker is not None:
                worker.cancelled.set()
                if not worker.wait(3000):
                    self.fail('Fixture worker did not finish within its bounded wait')
                self.spin_until(lambda: self.dialog.worker is None)
            self.dialog.close()
            self.dialog.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        for patcher in reversed(self.patchers):
            patcher.stop()
        self.temporary.cleanup()

    def make_dialog(self, *, installed=True):
        if not installed:
            self.mocks['find_install_root'].return_value = None
        self.dialog = updates.UpdateDialog()
        self.dialog.show()
        QT.processEvents()
        return self.dialog

    def spin_until(self, predicate, timeout=3):
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            QT.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 10)
            time.sleep(.002)
        self.assertTrue(predicate(), 'Asynchronous UI transition exceeded bounded timeout')

    def wait_idle(self):
        self.spin_until(lambda: self.dialog.worker is None)

    def prepare_remote(self):
        self.dialog.check.click()
        self.wait_idle()
        self.assertTrue(self.dialog.install.isEnabled())

    def gate(self):
        event = threading.Event()
        self.gates.append(event)
        return event

    def alert(self):
        alert = self.dialog._feedback_notices.alert
        self.assertTrue(alert.isVisible())
        return alert

    def test_async_error_restores_controls_and_a_later_check_can_succeed(self):
        dialog = self.make_dialog()
        self.mocks['check_latest'].side_effect = [updates.UpdateError('fixture network error'), self.release]
        dialog.check.click()
        self.wait_idle()
        alert = self.alert()
        self.assertEqual(alert.findChild(QLabel, 'feedbackDetail').text(), 'fixture network error')
        self.assertEqual(dialog.status.text(), '')
        self.assertTrue(dialog.check.isEnabled())
        self.assertTrue(dialog.local.isEnabled())
        self.assertFalse(dialog.install.isEnabled())
        self.assertFalse(dialog.cancel.isEnabled())
        for button in (dialog.back, dialog.cancel, dialog.restart, dialog.close_button):
            center = button.mapTo(dialog, button.rect().center())
            self.assertIs(dialog.childAt(center), button, f'Alert obscures {button.text()}')
        retry = next(button for button in alert.findChildren(QPushButton) if button.text() == '重试')
        QTest.mouseClick(retry, Qt.MouseButton.LeftButton)
        self.wait_idle()
        self.assertTrue(dialog.install.isEnabled())
        self.assertIn('1.0.1', dialog.status.text())
        self.assertIsNone(dialog._feedback_notices.alert)
        self.assertEqual(self.mocks['check_latest'].call_count, 2)

    def test_public_update_has_no_token_controls_and_shows_configured_source(self):
        with patch.object(updates,'REPO','fixture-owner/fixture-source'):
            dialog=self.make_dialog()
        labels='\n'.join(label.text() for label in dialog.findChildren(QLabel))
        self.assertIn('fixture-owner/fixture-source',labels)
        self.assertFalse(dialog.findChildren(QLineEdit))
        self.assertNotRegex(labels + ''.join(b.text() for b in dialog.findChildren(QPushButton)),
                            'Token|令牌|登录|凭据')
        self.prepare_remote()
        self.assertEqual(self.mocks['check_latest'].call_args.kwargs['current_version'],'1.0.0')
        dialog.install.click()
        self.wait_idle()
        self.assertEqual(len(self.mocks['download_release'].call_args.args),2)
        self.mocks['install_update'].assert_called_once()

    def test_unavailable_release_error_is_displayed_and_does_not_enable_install(self):
        dialog=self.make_dialog()
        self.prepare_remote()
        self.assertTrue(dialog.install.isEnabled())
        message='未找到可读取的正式发布（HTTP 404）。可安装本地更新包。'
        self.mocks['check_latest'].side_effect=updates.UpdateError(message)
        dialog.check.click()
        self.wait_idle()
        self.assertEqual(self.alert().findChild(QLabel, 'feedbackDetail').text(), message)
        self.assertFalse(dialog.install.isEnabled())
        self.assertTrue(dialog.check.isEnabled())
        self.assertIsNone(dialog.latest)
        self.assertFalse(dialog.notes.toPlainText())

    def test_close_and_escape_while_busy_keep_worker_alive_and_ui_heartbeat(self):
        entered, release = threading.Event(), self.gate()
        def check(*args, **kwargs):
            entered.set()
            if not release.wait(2):
                raise updates.UpdateError('fixture worker deadline')
            return self.release
        self.mocks['check_latest'].side_effect = check
        dialog = self.make_dialog()
        beats = []
        timer = QTimer(dialog)
        timer.timeout.connect(lambda: beats.append(time.monotonic()))
        timer.start(10)
        dialog.check.click()
        self.spin_until(entered.is_set)
        worker = dialog.worker
        self.assertFalse(dialog.close())
        dialog.reject()  # QDialog's Escape/reject path.
        self.assertIs(dialog.worker, worker)
        self.assertTrue(isValid(worker))
        self.assertTrue(worker.isRunning())
        self.assertTrue(dialog.isVisible())
        self.assertFalse(dialog.close_button.isEnabled())
        self.spin_until(lambda: len(beats) >= 3)
        timer.stop()
        release.set()
        self.wait_idle()
        self.assertTrue(dialog.close())
        self.assertFalse(dialog.isVisible())

    def test_github_and_embedded_package_version_mismatch_never_installs(self):
        dialog = self.make_dialog()
        self.prepare_remote()
        self.mocks['inspect_package'].return_value = {'version': '1.0.2'}
        dialog.install.click()
        self.wait_idle()
        self.assertIn('不一致', self.alert().findChild(QLabel, 'feedbackDetail').text())
        self.mocks['install_update'].assert_not_called()
        self.assertTrue(dialog.check.isEnabled())
        self.assertEqual(list(self.root.glob('.download-*')), [])

    def test_current_or_new_major_release_cannot_start_download(self):
        dialog = self.make_dialog()
        for version, newer, message in [('0.9.0', False, '高于公开版本'),
                                        ('1.0.0', False, '最新版本'), ('2.0.0', True, '主版本')]:
            with self.subTest(version=version):
                self.mocks['check_latest'].return_value = dict(self.release, version=version, is_newer=newer)
                dialog.check.click()
                self.wait_idle()
                self.assertFalse(dialog.install.isEnabled())
                self.assertIn(message, dialog.status.text())
                dialog.install.click()
                self.mocks['download_release'].assert_not_called()
                self.mocks['install_update'].assert_not_called()

    def test_cancel_download_does_not_inspect_or_install_and_restores_dialog(self):
        entered = threading.Event()
        def download(*args, cancelled=None, **kwargs):
            entered.set()
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                if cancelled():
                    raise updates.UpdateCancelled('已取消更新下载。')
                time.sleep(.005)
            raise updates.UpdateError('fixture cancellation deadline')
        self.mocks['download_release'].side_effect = download
        dialog = self.make_dialog()
        self.prepare_remote()
        dialog.install.click()
        self.spin_until(entered.is_set)
        dialog.cancel.click()
        self.wait_idle()
        self.assertIn('取消', dialog.status.text())
        self.mocks['inspect_package'].assert_not_called()
        self.mocks['install_update'].assert_not_called()
        self.assertTrue(dialog.check.isEnabled())
        self.assertTrue(dialog.close_button.isEnabled())
        self.assertEqual(list(self.root.glob('.download-*')), [])

    def test_cancel_during_hash_inspection_does_not_begin_installation(self):
        entered, proceed = threading.Event(), self.gate()
        def inspect(*args):
            entered.set()
            if not proceed.wait(2):
                raise updates.UpdateError('fixture inspection deadline')
            return {'version': '1.0.1'}
        self.mocks['inspect_package'].side_effect = inspect
        dialog = self.make_dialog()
        self.prepare_remote()
        dialog.install.click()
        self.spin_until(entered.is_set)
        dialog.cancel.click()
        proceed.set()
        self.wait_idle()
        self.mocks['install_update'].assert_not_called()
        self.assertIn('取消', dialog.status.text())

    def test_successful_install_enables_restart_on_accept(self):
        def install(*args, **kwargs):
            self.current.update(version='1.0.1', directory='versions/1.0.1', previous='1.0.0')
            return dict(self.current)
        self.mocks['install_update'].side_effect = install
        dialog = self.make_dialog()
        self.assertFalse(dialog.restart.isEnabled())
        self.prepare_remote()
        dialog.install.click()
        self.wait_idle()
        self.mocks['install_update'].assert_called_once_with(self.package, self.root, running_version='1.0.0')
        self.assertTrue(dialog.restart.isEnabled())
        self.assertTrue(dialog.back.isEnabled())
        self.assertIsNone(dialog.latest)
        self.assertIn('重启后生效', dialog.status.text())
        dialog.restart.click()
        self.assertTrue(dialog.restart_requested)
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)

    def test_running_v2_downloads_same_major_and_retains_cross_major_gate(self):
        self.current.update(version='2.0.0', directory='versions/2.0.0')
        self.mocks['inspect_package'].return_value = {'version': '2.0.1'}
        self.mocks['check_latest'].side_effect = [dict(self.release, version='3.0.0'), dict(self.release, version='2.0.1')]
        self.mocks['install_update'].return_value = {'version': '2.0.1'}
        with patch.object(updates, 'VERSION', '2.0.0'):
            dialog = self.make_dialog()
            dialog.check.click()
            self.wait_idle()
            self.assertIn('主版本', dialog.status.text())
            self.assertFalse(dialog.install.isEnabled())
            dialog.install_remote()
            self.mocks['download_release'].assert_not_called()
            self.prepare_remote()
            dialog.install.click()
            self.wait_idle()
        self.mocks['inspect_package'].assert_called_once_with(self.package, '2.0.0')
        self.mocks['install_update'].assert_called_once_with(self.package, self.root, running_version='2.0.0')

    def test_running_major_mismatch_requires_restart_before_installing(self):
        self.current.update(version='2.0.0', directory='versions/2.0.0', previous='1.0.0')
        dialog = self.make_dialog()
        self.assertIn('重启 PaperDesk 后更新', dialog.summary.text())
        self.assertTrue(dialog.restart.isEnabled())
        self.assertFalse(dialog.check.isEnabled())
        self.assertFalse(dialog.local.isEnabled())
        with patch.object(updates.QFileDialog, 'getOpenFileName') as picker:
            dialog.check_remote()
            dialog.install_local()
            dialog.install_remote()
        picker.assert_not_called()
        self.mocks['check_latest'].assert_not_called()
        self.mocks['install_update'].assert_not_called()

    def test_rollback_requires_explicit_choice_and_shows_version(self):
        self.current.update(version='1.0.1', directory='versions/1.0.1', previous='1.0.0')
        dialog = self.make_dialog()
        observed = []

        def interact(accept):
            modal = QApplication.activeModalWidget()
            fields = modal.findChild(QLabel, 'feedbackDetail')
            observed.append((modal.windowTitle(), fields.text(), modal.focusWidget().text()))
            if accept:
                button = next(button for button in modal.findChildren(QPushButton) if button.text() == '回退版本')
                QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            else:
                QTest.keyClick(modal.focusWidget(), Qt.Key.Key_Return)

        QTimer.singleShot(0, lambda: interact(False))
        dialog.back.click()
        self.mocks['rollback'].assert_not_called()
        QTimer.singleShot(0, lambda: interact(True))
        dialog.back.click()
        self.wait_idle()
        self.mocks['rollback'].assert_called_once_with(self.root)
        self.assertEqual(len(observed), 2)
        for title, detail, focused in observed:
            self.assertEqual(title, '回退版本')
            self.assertIn('1.0.0', detail)
            self.assertEqual(focused, '取消')

    def test_source_or_portable_run_disables_install_operations(self):
        dialog = self.make_dialog(installed=False)
        self.assertIn('基线安装器', dialog.summary.text())
        for button in (dialog.local, dialog.check, dialog.install, dialog.back, dialog.restart):
            self.assertFalse(button.isEnabled())
            button.click()
        for name in ('current_install', 'check_latest', 'download_release', 'install_update',
                     'rollback'):
            self.mocks[name].assert_not_called()
        self.assertTrue(dialog.close_button.isEnabled())
        dialog.close_button.click()
        self.assertFalse(dialog.isVisible())


if __name__ == '__main__':
    unittest.main()
