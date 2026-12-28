"""PaperDesk's multiline annotation editor."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout


def note_text(parent):
    dialog = QDialog(parent)
    dialog.setWindowTitle('添加批注')
    dialog.setObjectName('paperNoteDialog')
    dialog.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
    dialog.resize(360, 218)
    dialog.setStyleSheet("""
        QDialog#paperNoteDialog { background:#faf9f6; color:#333b3c; }
        QLabel { color:#333b3c; }
        QPlainTextEdit { background:white; color:#333b3c; border:1px solid #e1e4e0;
                         border-radius:5px; padding:6px; selection-background-color:#deeaff;
                         selection-color:#143d6b; }
        QPlainTextEdit:focus { border-color:#53625c; }
        QPushButton { min-width:54px; padding:5px 10px; border:1px solid #e1e4e0;
                      border-radius:4px; background:white; color:#333b3c; }
        QPushButton:hover { background:#edefeb; }
        QPushButton:focus { border-color:#53625c; }
        QPushButton#noteAccept { background:#53625c; border-color:#53625c; color:white; font-weight:500; }
        QPushButton#noteAccept:hover { background:#45534d; }
        QPushButton#noteAccept:focus { border-color:#cdd6cc; }
        QPushButton#noteAccept:disabled { background:#e1e4e0; border-color:#e1e4e0; color:#68736e; }
    """)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(16, 14, 16, 12)
    layout.setSpacing(8)
    label = QLabel('批注内容', dialog)
    editor = QPlainTextEdit(dialog)
    editor.setAccessibleName(label.text())
    editor.setTabChangesFocus(True)
    label.setBuddy(editor)
    layout.addWidget(label)
    layout.addWidget(editor, 1)
    footer = QHBoxLayout()
    footer.addStretch()
    cancel = QPushButton('取消', dialog)
    cancel.setAutoDefault(False)
    cancel.clicked.connect(dialog.reject)
    accept = QPushButton('确定', dialog)
    accept.setObjectName('noteAccept')
    accept.setDefault(True)
    accept.setEnabled(False)
    accept.clicked.connect(dialog.accept)
    editor.textChanged.connect(lambda: accept.setEnabled(bool(editor.toPlainText().strip())))
    footer.addWidget(cancel)
    footer.addWidget(accept)
    layout.addLayout(footer)
    editor.setFocus()
    try:
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return editor.toPlainText(), True
        return '', False
    finally:
        dialog.deleteLater()
