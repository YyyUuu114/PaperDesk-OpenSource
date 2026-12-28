"""Small, modeless plain-text translation popup with bounded scrolling."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QTextOption
from PySide6.QtWidgets import QDialog, QHBoxLayout, QVBoxLayout, QLabel, QTextBrowser, QSizePolicy
from shiboken6 import isValid

from ai_action_buttons import action_button
from ai_reading import format_translation
from wait_indicators import WaitIndicator


_ERROR_PANEL = ('background:#fffcf5; color:#333b3c; font-weight:500; border:1px solid #e6d6b9; '
                'border-left:3px solid #d6b981; border-radius:8px; padding:5px 8px;')


class TranslationPopup(QDialog):
    cancelRequested = Signal()
    settingsRequested = Signal()

    def __init__(self, parent=None, width=440):
        super().__init__(parent)
        self._pending = False
        self._height_before_error = None
        self.setWindowTitle("AI 释义")
        self.setWindowFlag(Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setFixedWidth(max(400, min(480, int(width))))
        self.setMinimumHeight(240)
        self.setMaximumHeight(360)
        self.resize(self.width(), 300)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)
        self.selection_label = QLabel()
        self.selection_label.setTextFormat(Qt.TextFormat.PlainText)
        self.selection_label.setWordWrap(True)
        self.selection_label.setMaximumHeight(42)
        self.selection_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(self.selection_label)
        self._basic_heading, self.basic_view = self._section(layout, "基本释义")
        self._context_heading, self.context_view = self._section(layout, "语境释义")
        self.fee_label = QLabel()
        self.fee_label.setTextFormat(Qt.TextFormat.PlainText)
        self.fee_label.setWordWrap(True)
        self.fee_label.setStyleSheet("color:#68736e;font-size:11px;")
        self.fee_label.hide()
        layout.addWidget(self.fee_label)
        self.wait_indicator = WaitIndicator(self)
        layout.addWidget(self.wait_indicator)
        self.cancel_button = action_button("取消请求", "stop")
        self.cancel_button.clicked.connect(self.cancelRequested.emit)
        self.cancel_button.hide()
        self.settings_button = action_button("连接与成本", "settings", primary=True)
        self.settings_button.clicked.connect(self.settingsRequested.emit)
        self.settings_button.hide()
        close = action_button("关闭", "close")
        close.clicked.connect(self.close)
        actions = QHBoxLayout()
        actions.addStretch()
        for button in (self.cancel_button, self.settings_button, close):
            actions.addWidget(button)
        layout.addLayout(actions)

    @staticmethod
    def _section(layout, caption):
        label = QLabel(caption)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setStyleSheet("font-weight:500;color:#333b3c;")
        layout.addWidget(label)
        view = QTextBrowser()
        view.setReadOnly(True)
        view.setOpenExternalLinks(False)
        view.setOpenLinks(False)
        view.setLineWrapMode(QTextBrowser.LineWrapMode.WidgetWidth)
        view.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        view.setMinimumHeight(58)
        view.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        layout.addWidget(view, 1)
        return label, view

    def _show_error_appearance(self, error):
        if error:
            if self._height_before_error is None:
                self._height_before_error = self.height()
            self._basic_heading.setText(self.basic_view.toPlainText())
            self.basic_view.hide()
            self._context_heading.hide()
            self.context_view.setStyleSheet(_ERROR_PANEL)
            self.context_view.setMaximumHeight(96)
            self.setMinimumHeight(160)
            self.resize(self.width(), 160)
        elif self._height_before_error is not None:
            self._basic_heading.setText("基本释义")
            self.basic_view.show()
            self._context_heading.show()
            self.context_view.setStyleSheet("")
            self.context_view.setMaximumHeight(self.maximumHeight())
            self.setMinimumHeight(240)
            self.resize(self.width(), self._height_before_error)
            self._height_before_error = None

    def show_pending(self, selected=""):
        if not isValid(self):
            return False
        text = selected if isinstance(selected, str) else ""
        self.selection_label.setText(text[:79] + "…" if len(text) > 80 else text)
        self.basic_view.setPlainText("正在获取基本释义…")
        self.context_view.setPlainText("正在结合所在段落解释…")
        self._show_fee("")
        self._show_error_appearance(False)
        self._pending = True
        self.wait_indicator.start('正在准备释义', restart=True)
        self.settings_button.hide()
        self.cancel_button.show()
        self.show()
        return True

    def set_progress(self, stage, started):
        if isValid(self) and self._pending:
            self.wait_indicator.start(stage, started=started)

    def set_result(self, response, *, fee=""):
        if not isValid(self):
            return False
        result = format_translation(response)
        self._pending = False
        self.wait_indicator.stop()
        self.cancel_button.hide()
        self.settings_button.hide()
        self.basic_view.setPlainText(result["basic"])
        self.context_view.setPlainText(result["context"])
        self._show_fee(fee)
        self._show_error_appearance(False)
        return True

    def set_error(self, message, *, fee="", offer_settings=False):
        if not isValid(self):
            return False
        text = str(message).strip()
        self._pending = False
        self.wait_indicator.stop()
        self.cancel_button.hide()
        self.settings_button.setVisible(offer_settings)
        self.basic_view.setPlainText("未能获取释义。")
        self.context_view.setPlainText(text[:159] + "…" if len(text) > 160 else text)
        self._show_fee(fee)
        self._show_error_appearance(True)
        return True

    def _show_fee(self, fee):
        self.fee_label.setText(fee)
        self.fee_label.setVisible(bool(fee))

    def closeEvent(self, event):
        self.wait_indicator.stop()
        if self._pending:
            self._pending = False
            self.cancelRequested.emit()
        super().closeEvent(event)
