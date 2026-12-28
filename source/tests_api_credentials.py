"""Credential dialogs and worker calls exercised without a real key store."""
import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLabel, QLineEdit, QWidget
from shiboken6 import isValid

from ai_client import AIError
from api_credentials import edit_api_key, with_saved_api_key
from credential_store import CredentialStoreError


ENDPOINT = 'https://test.invalid/v1'
QT = QApplication.instance() or QApplication([])


class KeyDialogTests(unittest.TestCase):
    def setUp(self):
        self.parent = QWidget()
        self.addCleanup(self.parent.deleteLater)

    def run_dialog(self, interact, *, configured=False):
        errors = []
        widgets = []

        def on_show():
            dialog = QApplication.activeModalWidget()
            try:
                entry = dialog.findChild(QLineEdit)
                buttons = dialog.findChild(QDialogButtonBox)
                self.assertEqual(entry.text(), '')
                self.assertEqual(entry.echoMode(), QLineEdit.EchoMode.Password)
                widgets.extend((dialog, entry))
                interact(dialog, entry, buttons)
            except Exception as exc:
                errors.append(exc)
                if dialog:
                    dialog.reject()

        QTimer.singleShot(0, on_show)
        saved = edit_api_key(self.parent, ENDPOINT, configured=configured)
        if errors:
            raise errors[0]
        dialog, entry = widgets
        self.assertEqual(entry.text(), '')
        self.assertFalse(entry.isUndoAvailable())
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertFalse(isValid(dialog))
        self.assertFalse(isValid(entry))
        return saved

    def test_save_uses_only_entered_key_and_clears_editor_before_storage(self):
        def store(url, key):
            dialog = QApplication.activeModalWidget()
            self.assertEqual(dialog.findChild(QLineEdit).text(), '')

        def interact(dialog, entry, buttons):
            self.assertEqual(dialog.windowTitle(), '添加 API 密钥')
            entry.setText('  dummy-new-key  ')
            buttons.button(QDialogButtonBox.StandardButton.Save).click()

        with patch('api_credentials.save_key', side_effect=store) as save, \
                patch('api_credentials.load_key') as load:
            self.assertTrue(self.run_dialog(interact))
        save.assert_called_once_with(ENDPOINT, 'dummy-new-key')
        load.assert_not_called()

    def test_cancel_and_window_close_never_read_or_replace_saved_key(self):
        for close_window in (False, True):
            def interact(dialog, entry, buttons):
                self.assertEqual(dialog.windowTitle(), '更换 API 密钥')
                entry.setText('dummy-unsaved-key')
                if close_window:
                    dialog.close()
                else:
                    buttons.button(QDialogButtonBox.StandardButton.Cancel).click()

            with self.subTest(close_window=close_window), patch('api_credentials.save_key') as save, \
                    patch('api_credentials.load_key') as load:
                self.assertFalse(self.run_dialog(interact, configured=True))
                save.assert_not_called()
                load.assert_not_called()

    def test_storage_failure_leaves_blank_editor_open_and_hides_key_in_error(self):
        def interact(dialog, entry, buttons):
            save_button = buttons.button(QDialogButtonBox.StandardButton.Save)
            entry.setText('dummy-failed-key')
            save_button.click()
            self.assertTrue(dialog.isVisible())
            self.assertEqual(entry.text(), '')
            text = ' '.join(label.text() for label in dialog.findChildren(QLabel))
            self.assertIn('[已隐藏]', text)
            self.assertNotIn('dummy-failed-key', text)
            entry.setText('dummy-retry-key')
            save_button.click()

        with patch('api_credentials.save_key', side_effect=[
                CredentialStoreError('Write failed for dummy-failed-key'), None]) as save:
            self.assertTrue(self.run_dialog(interact))
        self.assertEqual(save.call_count, 2)


class RequestKeyTests(unittest.TestCase):
    def test_loads_only_requested_endpoint_and_returns_transport_result(self):
        response = {'content': 'fixture response'}
        send = Mock(return_value=response)
        with patch('api_credentials.load_key', return_value=' dummy-request-key ') as load:
            self.assertIs(with_saved_api_key(ENDPOINT, send), response)
        load.assert_called_once_with(ENDPOINT)
        send.assert_called_once_with('dummy-request-key')

    def test_missing_key_fails_before_transport(self):
        send = Mock()
        with patch('api_credentials.load_key', return_value=''), \
                self.assertRaisesRegex(CredentialStoreError, '添加'):
            with_saved_api_key(ENDPOINT, send)
        send.assert_not_called()

    def test_transport_error_drops_key_and_original_traceback(self):
        def send(key):
            raise AIError('Transport failed for ' + key, usage_unknown=True)

        with patch('api_credentials.load_key', return_value='dummy-request-key'):
            try:
                with_saved_api_key(ENDPOINT, send)
            except AIError as error:
                self.assertTrue(error.usage_unknown)
                self.assertIn('[已隐藏]', str(error))
                self.assertNotIn('dummy-request-key', str(error))
                self.assertIsNone(error.__context__)
                frame = error.__traceback__.tb_next.tb_frame
                self.assertNotIn('key', frame.f_locals)
            else:
                self.fail('Transport failure was not propagated')

    def test_unexpected_transport_error_is_sanitized_and_preserves_budget_guard(self):
        send = Mock(side_effect=RuntimeError('internal failure with dummy-request-key'))
        with patch('api_credentials.load_key', return_value='dummy-request-key'), \
                self.assertRaises(AIError) as raised:
            with_saved_api_key(ENDPOINT, send)
        self.assertTrue(raised.exception.usage_unknown)
        self.assertIsNone(raised.exception.__context__)
        self.assertNotIn('dummy-request-key', str(raised.exception))


if __name__ == '__main__':
    unittest.main()
