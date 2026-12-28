"""Choose how to open an encrypted PDF without persisting its password."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from ribbon_controls import command_style, primary_style


_STYLE = """
QDialog#pdfAccessDialog { background:#faf9f6; }
QDialog#pdfAccessDialog QLabel, QDialog#pdfAccessDialog QLineEdit, QDialog#pdfAccessDialog QPushButton {
    font-size:13px;
}
QLabel#pdfPasswordLabel { color:#333b3c; font-weight:500; }
QLabel#pdfPasswordError { color:#8d3342; background:#fff4f5; border:1px solid #edcbd1;
    border-radius:6px; padding:7px 9px; }
QLineEdit#pdfPassword { color:#333b3c; background:#fff; border:1px solid #b0b8b1;
    border-radius:6px; padding:7px 9px; selection-background-color:#d7e3ec; }
QLineEdit#pdfPassword:focus { border-color:#53625c; }
QDialog#pdfAccessDialog QPushButton { padding:6px 12px; border-radius:6px; }
"""
_STYLE = (
    command_style('QDialog#pdfAccessDialog QPushButton')
    + primary_style('QDialog#pdfAccessDialog QPushButton#pdfAccessEdit')
    + _STYLE
)


def choose_pdf_access(parent: QWidget, *, error: str = '') -> tuple[str, str]:
    """Return (edit/read_only, entered password) or (cancel, empty string).

    Authentication and retry decisions belong to the caller. An empty password
    may be valid, and leading and trailing spaces are part of the password.
    """
    dialog = QDialog(parent)
    dialog.setWindowTitle('打开加密 PDF')
    dialog.setAccessibleName(dialog.windowTitle())
    dialog.setObjectName('pdfAccessDialog')
    dialog.setWindowModality(Qt.WindowModality.WindowModal)
    dialog.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
    dialog.setStyleSheet(_STYLE)

    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(10)
    password = QLineEdit(dialog)
    password.setObjectName('pdfPassword')
    password.setEchoMode(QLineEdit.EchoMode.Password)
    password.setInputMethodHints(Qt.InputMethodHint.ImhSensitiveData | Qt.InputMethodHint.ImhNoPredictiveText)
    password.setAccessibleName('文档密码')
    label = QLabel('文档密码', dialog)
    label.setObjectName('pdfPasswordLabel')
    label.setBuddy(password)
    layout.addWidget(label)
    layout.addWidget(password)

    if error:
        message = QLabel(error, dialog)
        message.setObjectName('pdfPasswordError')
        message.setTextFormat(Qt.TextFormat.PlainText)
        message.setWordWrap(True)
        layout.addWidget(message)
        password.setAccessibleDescription(error)

    mode = 'cancel'

    def choose(access_mode: str):
        nonlocal mode
        mode = access_mode
        dialog.accept()

    read_only = QPushButton('只读打开', dialog)
    read_only.setObjectName('pdfAccessReadOnly')
    read_only.setToolTip('可使用阅读密码')
    read_only.clicked.connect(lambda: choose('read_only'))
    cancel = QPushButton('取消', dialog)
    cancel.setObjectName('pdfAccessCancel')
    cancel.clicked.connect(dialog.reject)
    edit = QPushButton('打开', dialog)
    edit.setObjectName('pdfAccessEdit')
    edit.setDefault(True)
    edit.clicked.connect(lambda: choose('edit'))
    buttons = QHBoxLayout()
    buttons.addWidget(read_only)
    buttons.addStretch(1)
    buttons.addWidget(cancel)
    buttons.addWidget(edit)
    layout.addLayout(buttons)

    dialog.setFixedWidth(min(378, dialog.screen().availableGeometry().width() - 24))
    password.setFocus(Qt.FocusReason.OtherFocusReason)
    try:
        if dialog.exec() == QDialog.DialogCode.Accepted and mode != 'cancel':
            return mode, password.text()
        return 'cancel', ''
    finally:
        password.setText('')
        dialog.deleteLater()
