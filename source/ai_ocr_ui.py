"""AI OCR settings dialog; credentials stay in the existing encrypted store."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QSpinBox, QStackedWidget, QWidget)

from ai_action_buttons import action_button, set_action_emphasis, set_action_label
from ai_ocr import AIOCRConfig, VISION_MODELS, currency_for_model, model_details
from api_credentials import edit_api_key
from ocr import OCRError
from ocr_validation import OCRValidation
from wait_indicators import WaitIndicator


class AIOCRConfigDialog(QDialog):
    def __init__(self, parent, config, *, cloud=None, check_local=None, check_cloud=None, validator=None):
        super().__init__(parent)
        self.config = None
        self._form_revision = 0
        self._validation_revision = None
        self._pending_close = None
        self._validator = validator if validator is not None else OCRValidation(
            self, cloud=cloud, check_local=check_local, check_cloud=check_cloud)
        self._validator.settled.connect(self._validation_finished)
        self.setWindowTitle('AI OCR 配置')
        self.resize(620, 250)
        layout = QFormLayout(self)
        self.backend = QComboBox()
        self.backend.addItem('本地离线模型', 'local')
        self.backend.addItem('云端视觉模型', 'cloud')
        self.backend.setCurrentIndex(max(0, self.backend.findData(config.backend)))
        layout.addRow('识别方式', self.backend)
        options = QStackedWidget()
        layout.addRow(options)

        local = QWidget()
        form = QFormLayout(local)
        form.setContentsMargins(0, 0, 0, 0)
        self.python_path = QLineEdit(config.python_path)
        self.model_path = QLineEdit(config.model_path)
        form.addRow('Python 程序', self.python_path)
        form.addRow('本地模型目录', self.model_path)
        form.addRow(self._note('图片仅在本机处理。'))
        options.addWidget(local)

        cloud = QWidget()
        form = QFormLayout(cloud)
        form.setContentsMargins(0, 0, 0, 0)
        self.model = QComboBox()
        for identifier, (name, _url, _effort) in VISION_MODELS.items():
            self.model.addItem(name, identifier)
        self.model.setCurrentIndex(max(0, self.model.findData(config.model)))
        form.addRow('视觉模型', self.model)
        self.budget = QDoubleSpinBox()
        self.budget.setDecimals(2)
        self.budget.setRange(.01, 100)
        self.budget.setValue(config.budget)
        form.addRow('本次运行额度', self.budget)
        self.model.currentIndexChanged.connect(self._model_changed)
        self._model_changed()
        key_button = action_button('管理 API 密钥', 'key')
        key_button.clicked.connect(self._edit_key)
        key_row = QHBoxLayout()
        key_row.addWidget(key_button)
        key_row.addStretch()
        form.addRow(key_row)
        form.addRow(self._note('云端识别会上传所选图片，费用按用量计算。'))
        form.addRow(self._note('验证会上传测试图，可能产生费用。'))
        options.addWidget(cloud)
        options.setCurrentIndex(self.backend.currentIndex())
        self.backend.currentIndexChanged.connect(options.setCurrentIndex)

        self.image_edge = QSpinBox()
        self.image_edge.setRange(960, 3000)
        self.image_edge.setSingleStep(240)
        self.image_edge.setValue(config.image_edge)
        self.image_edge.setSuffix(' px')
        layout.addRow('识别图像长边', self.image_edge)
        self.error = self._note('')
        self.error.hide()
        layout.addRow(self.error)
        self.validation_button = action_button('验证配置', 'verify')
        self.validation_button.clicked.connect(self._validate_or_cancel)
        self.validation_status = self._note('')
        self.validation_status.setAccessibleName('验证结果')
        self.validation_status.hide()
        self.validation_wait = WaitIndicator(self)
        verification = QHBoxLayout()
        verification.addWidget(self.validation_button)
        verification.addWidget(self.validation_wait, 1)
        layout.addRow(verification)
        layout.addRow(self.validation_status)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        save = buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        set_action_label(save, '保存', 'save')
        set_action_label(cancel, '取消', 'close')
        set_action_emphasis(save, primary=True)
        set_action_emphasis(cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        for signal in (self.backend.currentIndexChanged, self.model.currentIndexChanged,
                       self.python_path.textChanged, self.model_path.textChanged,
                       self.budget.valueChanged, self.image_edge.valueChanged):
            signal.connect(self._configuration_changed)

    @staticmethod
    def _note(text):
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        return label

    def _model_changed(self):
        self.budget.setSuffix(' ' + currency_for_model(self.model.currentData()))

    def _edit_key(self):
        _, url, _ = model_details(self.model.currentData())
        self._configuration_changed()
        edit_api_key(self, url)

    def _form_config(self):
        return AIOCRConfig(backend=self.backend.currentData(), model=self.model.currentData(),
            budget=self.budget.value(), python_path=self.python_path.text().strip(),
            model_path=self.model_path.text().strip(), image_edge=self.image_edge.value()).validate()

    def _show_validation(self, message):
        self.validation_status.setText(message)
        self.validation_status.setVisible(bool(message))

    def _configuration_changed(self, *_):
        self._form_revision += 1
        self.error.hide()
        if self._validator.busy:
            self._cancel_validation()
        elif self._validation_revision is not None:
            self._show_validation('设置已更改，请重新验证。')
            self._validation_revision = None

    def _validate_or_cancel(self):
        if self._pending_close is not None:
            return
        if self._validator.busy:
            self._cancel_validation()
            return
        try:
            config = self._form_config()
            self._validation_revision = self._form_revision
            self._validator.start(config)
        except OCRError as error:
            self._show_validation(str(error))
            return
        except Exception:
            self._show_validation('无法开始验证，请稍后重试。')
            return
        self.error.hide()
        set_action_label(self.validation_button, '取消验证', 'stop')
        self._show_validation('')
        self.validation_wait.start('正在加载本地模型' if config.backend == 'local' else '正在验证云端模型',
                                   restart=True)

    def _cancel_validation(self):
        self.validation_button.setEnabled(False)
        self.validation_wait.start('正在取消验证')
        self._validator.cancel()

    def _validation_finished(self, result):
        self.validation_wait.stop()
        if self._pending_close is not None:
            super().done(self._pending_close)
            return
        self.validation_button.setEnabled(True)
        set_action_label(self.validation_button, '验证配置', 'verify')
        current = self._validation_revision == self._form_revision
        message = result.message if current else '设置已更改，请重新验证。'
        self._show_validation('\n'.join(filter(None, (message, result.fee))))
        if not current:
            self._validation_revision = None

    def _save(self):
        if self._pending_close is not None:
            return
        try:
            self.config = self._form_config()
        except OCRError as error:
            self.error.setText(str(error))
            self.error.show()
            return
        self.accept()

    def closeEvent(self, event):
        if self._validator.busy:
            event.ignore()
            self.reject()
        else:
            super().closeEvent(event)

    def done(self, result):
        if self._validator.busy:
            if self._pending_close is None:
                self._pending_close = result
                self.setEnabled(False)
                self._cancel_validation()
            return
        super().done(result)


def edit_ocr_config(parent, config, *, cloud=None, check_local=None, check_cloud=None):
    dialog = AIOCRConfigDialog(parent, config, cloud=cloud, check_local=check_local, check_cloud=check_cloud)
    try:
        return dialog.config if dialog.exec() == QDialog.DialogCode.Accepted else None
    finally:
        dialog.deleteLater()
