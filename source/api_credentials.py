"""Prompt for saving an API key and retrieve it only for a model request."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit, QVBoxLayout, QWidget

from ai_client import AIError, _key
from credential_store import CredentialStoreError, MissingAPIKeyError, load_key, save_key


def edit_api_key(parent: QWidget, base_url: str, *, configured: bool = False) -> bool:
    """Save a replacement on confirmation; clear and dispose of the editor on exit."""
    from ai_action_buttons import set_action_emphasis, set_action_label

    dialog = QDialog(parent)
    dialog.setWindowTitle('更换 API 密钥' if configured else '添加 API 密钥')
    layout = QVBoxLayout(dialog)
    label = QLabel('API 密钥', dialog)
    entry = QLineEdit(dialog)
    entry.setEchoMode(QLineEdit.EchoMode.Password)
    label.setBuddy(entry)
    error = QLabel(dialog)
    error.setTextFormat(Qt.TextFormat.PlainText)
    error.setWordWrap(True)
    error.hide()
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
                               parent=dialog)
    save_button = buttons.button(QDialogButtonBox.StandardButton.Save)
    cancel_button = buttons.button(QDialogButtonBox.StandardButton.Cancel)
    set_action_label(save_button, '保存', 'save')
    set_action_label(cancel_button, '取消', 'close')
    set_action_emphasis(save_button, primary=True)
    set_action_emphasis(cancel_button)
    for widget in (label, entry, error, buttons):
        layout.addWidget(widget)

    def save():
        key = entry.text().strip()
        # Programmatic replacement clears both the field and its undo history.
        entry.setText('')
        try:
            if not key:
                raise CredentialStoreError('请输入要保存的 API 密钥。')
            save_key(base_url, _key(key))
        except (AIError, CredentialStoreError) as exc:
            detail = str(exc)
            error.setText(detail.replace(key, '[已隐藏]') if key else detail)
            error.show()
            entry.setFocus()
        else:
            dialog.accept()
        finally:
            del key

    buttons.accepted.connect(save)
    buttons.rejected.connect(dialog.reject)
    entry.setFocus()
    try:
        return dialog.exec() == QDialog.DialogCode.Accepted
    finally:
        entry.setText('')
        dialog.deleteLater()


def with_saved_api_key(base_url: str, send):
    """Load a credential in the calling request worker and pass it to its transport."""
    key = load_key(base_url).strip()
    if not key:
        raise MissingAPIKeyError('请先添加当前服务的 API 密钥。')
    try:
        return send(key)
    except AIError as exc:
        failure = AIError(str(exc).replace(key, '[已隐藏]'), usage_unknown=exc.usage_unknown)
    except Exception:
        failure = AIError('AI 请求未完成，请检查服务状态和用量。', usage_unknown=True)
    finally:
        del key
    # Detach the transport traceback, whose frames may hold key references.
    raise failure
