"""Exercise the PDF password prompt using a synthetic password."""
import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton, QWidget
from shiboken6 import isValid

from pdf_password_ui import choose_pdf_access


APP = QApplication.instance() or QApplication([])


class PdfPasswordTests(unittest.TestCase):
    def setUp(self):
        self.parent = QWidget()
        self.parent.resize(530, 300)
        self.parent.show()
        self.addCleanup(self.parent.close)
        self.addCleanup(self.parent.deleteLater)

    def open_prompt(self, interact, *, error=''):
        errors = []
        observed = []

        def on_open():
            dialog = APP.activeModalWidget()
            try:
                self.assertIsNotNone(dialog)
                password = dialog.findChild(QLineEdit, 'pdfPassword')
                observed.extend((dialog, password))
                self.assertEqual(password.text(), '')
                self.assertEqual(password.echoMode(), QLineEdit.EchoMode.Password)
                self.assertIs(dialog.focusWidget(), password)
                self.assertEqual(dialog.windowModality(), Qt.WindowModality.WindowModal)
                interact(dialog, password)
            except BaseException as exc:
                errors.append(exc)
            finally:
                if dialog and dialog.isVisible():
                    dialog.reject()

        QTimer.singleShot(0, on_open)
        result = choose_pdf_access(self.parent, error=error)
        if errors:
            raise errors[0]
        dialog, password = observed
        self.assertEqual(password.text(), '')
        self.assertFalse(password.isUndoAvailable())
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertFalse(isValid(dialog))
        return result

    def test_keyboard_edit_preserves_password_exactly_and_masks_it(self):
        secret = '  demo pass  '

        def edit(_dialog, password):
            QTest.keyClicks(password, secret)
            self.assertEqual(len(password.displayText()), len(secret))
            self.assertNotEqual(password.displayText(), secret)
            QTest.keyClick(password, Qt.Key.Key_Return)

        self.assertEqual(self.open_prompt(edit), ('edit', secret))

    def test_read_only_uses_entered_password_by_mouse_and_by_keyboard(self):
        for by_mouse in (True, False):
            with self.subTest(by_mouse=by_mouse):
                def read_only_prompt(dialog, password):
                    password.setText('阅读口令')
                    button = dialog.findChild(QPushButton, 'pdfAccessReadOnly')
                    self.assertEqual(button.text(), '只读打开')
                    if by_mouse:
                        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
                    else:
                        QTest.keyClick(password, Qt.Key.Key_Tab)
                        self.assertIs(dialog.focusWidget(), button)
                        QTest.keyClick(button, Qt.Key.Key_Return)

                self.assertEqual(self.open_prompt(read_only_prompt), ('read_only', '阅读口令'))

    def test_all_cancel_paths_discard_password(self):
        for method in ('button', 'escape', 'close'):
            with self.subTest(method=method):
                def cancel_prompt(dialog, password):
                    password.setText('draft-only')
                    if method == 'button':
                        button = dialog.findChild(QPushButton, 'pdfAccessCancel')
                        self.assertEqual(button.text(), '取消')
                        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
                    elif method == 'escape':
                        QTest.keyClick(password, Qt.Key.Key_Escape)
                    else:
                        dialog.close()

                self.assertEqual(self.open_prompt(cancel_prompt), ('cancel', ''))

    def test_retry_shows_plain_text_and_allows_empty_password(self):
        reason = '密码有误，请重试。<原样显示>'

        def retry(dialog, password):
            notice = dialog.findChild(QLabel, 'pdfPasswordError')
            self.assertEqual(notice.text(), reason)
            self.assertEqual(notice.textFormat(), Qt.TextFormat.PlainText)
            self.assertEqual(password.accessibleDescription(), reason)
            self.assertTrue(notice.isVisible())
            edit = dialog.findChild(QPushButton, 'pdfAccessEdit')
            QTest.mouseClick(edit, Qt.MouseButton.LeftButton)

        self.assertEqual(self.open_prompt(retry, error=reason), ('edit', ''))
