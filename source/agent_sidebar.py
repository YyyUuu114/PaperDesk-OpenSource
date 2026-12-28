from pathlib import Path

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal, QVariantAnimation
from PySide6.QtGui import QActionGroup, QColor, QKeySequence, QPainter, QPainterPath, QPen, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPlainTextEdit, QPushButton,
    QScrollArea, QStackedWidget, QToolButton,
    QSizePolicy, QStyle, QStyleOptionButton, QStylePainter, QVBoxLayout, QWidget, QWidgetAction,
)

from ribbon_controls import POPUP_FOCUS_COLOR, motion_enabled, paint_flat_menu
from ribbon_icons import ribbon_icon


_MENU_STYLE = """
    QMenu { background: transparent; border: 1px solid transparent; padding: 5px; font-weight: 400; }
    QMenu::item { color: #333b3c; padding: 7px 22px 7px 16px; margin: 1px 0;
                  min-height: 16px; }
    QMenu::item:selected { background: transparent; color: #333b3c; }
    QMenu::item:disabled { color: #777d79; }
    QMenu::separator { height: 1px; margin: 4px 6px; background: #e8e6e0; }
"""


class _AgentMenu(QMenu):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(_MENU_STYLE)
        self._restore_menu_effect = None
        self._keyboard_focus = False
        self.aboutToShow.connect(self._skip_native_menu_effect)

    def _skip_native_menu_effect(self):
        app = QApplication.instance()
        effect = Qt.UIEffect.UI_AnimateMenu
        if not app.isEffectEnabled(effect):
            return
        # Qt checks the application effect between aboutToShow and showEvent.
        # Fade or roll would animate a separate surface or the popup's opacity.
        app.setEffectEnabled(effect, False)

        def restore():
            if self._restore_menu_effect is restore:
                self._restore_menu_effect = None
                app.setEffectEnabled(effect, True)

        self._restore_menu_effect = restore
        # An empty menu may emit aboutToShow without ever showing.
        QTimer.singleShot(0, app, restore)

    def showEvent(self, event):
        if self._restore_menu_effect is not None:
            self._restore_menu_effect()
        parent = self.parentWidget()
        self._keyboard_focus = isinstance(parent, _AgentMenu) and parent._keyboard_focus
        super().showEvent(event)

    def keyPressEvent(self, event):
        self._keyboard_focus = True
        super().keyPressEvent(event)
        self.update()

    def mouseMoveEvent(self, event):
        if self._keyboard_focus:
            self._keyboard_focus = False
            self.update()
        super().mouseMoveEvent(event)

    def paintEvent(self, event):
        # Qt still lays out and draws the labels, icons and submenu arrows.
        with QPainter(self) as painter:
            paint_flat_menu(painter, self.rect(), '#cfcdc6')
            action = self.activeAction()
            if action is not None and action.isEnabled() and not action.isSeparator():
                row = QRectF(self.actionGeometry(action)).adjusted(0, 1, 0, -1)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor('#e1e4e0'))
                painter.drawRoundedRect(row, 5, 5)
                if self._keyboard_focus:
                    painter.setPen(QPen(QColor(POPUP_FOCUS_COLOR), 1))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRoundedRect(row.adjusted(.5, .5, -.5, -.5), 5, 5)
        super().paintEvent(event)
        checked = next((action for action in self.actions() if action.isChecked()
                        and not action.icon().isNull()), None)
        if checked is not None:
            # Qt reserves the leading slot for the icon. Put its checked
            # state in the trailing space so both remain visible.
            row = self.actionGeometry(checked)
            x, y = row.right() - 11, row.center().y()
            check = QPainterPath(QPointF(x - 7, y))
            check.lineTo(x - 4, y + 3)
            check.lineTo(x + 1, y - 3)
            with QPainter(self) as painter:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.strokePath(check, QPen(QColor('#333b3c'), 1.6))


class _ModelButton(QPushButton):
    def paintEvent(self, event):
        option = QStyleOptionButton()
        self.initStyleOption(option)
        content = self.style().subElementRect(QStyle.SubElement.SE_PushButtonContents, option, self)
        indicator = self.style().pixelMetric(QStyle.PixelMetric.PM_MenuButtonIndicator, option, self)
        option.text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight,
                                                    max(0, content.width() - indicator))
        painter = QStylePainter(self)
        painter.drawControl(QStyle.ControlElement.CE_PushButton, option)


class _EditImageLabel(QLabel):
    def __init__(self):
        super().__init__()
        self.setObjectName('agentAttachmentLabel')
        self.setTextFormat(Qt.TextFormat.PlainText)
        self._name = ''

    def sizeHint(self):
        return QSize(min(155, self.fontMetrics().horizontalAdvance(self._name) + 12),
                     super().sizeHint().height())

    def minimumSizeHint(self):
        return QSize(0, self.sizeHint().height())

    def set_image_name(self, basename):
        self._name = f'插入用图片 · {basename}' if basename else ''
        self.setAccessibleName(self._name)
        self.setToolTip(self._name)
        self._update_elision()
        self.updateGeometry()
        self.setVisible(bool(self._name))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_elision()

    def _update_elision(self):
        self.setText(self.fontMetrics().elidedText(
            self._name, Qt.TextElideMode.ElideMiddle, max(0, self.width() - 12)))


class _TagPill(QFrame):
    collapsed = Signal(object)

    def __init__(self):
        super().__init__()
        self.setObjectName('agentTag')
        self._unconstrained_width = self.maximumWidth()
        self._closing = False
        self.contents = QWidget(self)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.contents, 0, Qt.AlignmentFlag.AlignLeft)
        self.transition = QVariantAnimation(self, duration=105)
        self.transition.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.transition.valueChanged.connect(self.setFixedWidth)
        self.transition.finished.connect(self._finish_transition)

    def animate_width(self, *, opening):
        self._closing = not opening
        self.transition.stop()
        start, end = (0, self.sizeHint().width()) if opening else (self.width(), 0)
        self.contents.setFixedWidth(self.contents.sizeHint().width())
        self.setFixedWidth(start)
        self.transition.setStartValue(start)
        self.transition.setEndValue(end)
        self.transition.start()

    def _finish_transition(self):
        if self._closing:
            self.collapsed.emit(self)
        else:
            self.setMinimumWidth(0)
            self.setMaximumWidth(self._unconstrained_width)
            self.contents.setMinimumWidth(0)
            self.contents.setMaximumWidth(self._unconstrained_width)


class AgentSidebar(QWidget):
    newRequested = Signal()
    importRequested = Signal()
    addModelRequested = Signal()
    modelRequested = Signal(int, str)
    tagActivated = Signal(int)
    tagRemoved = Signal(int)
    editToolsToggled = Signal(bool)
    editApplyRequested = Signal(object)
    editDiscardRequested = Signal(object)
    editUndoRequested = Signal()
    localOcrRequested = Signal()
    localFormulaRequested = Signal()

    ATTACHMENTS = {
        'page': '本页',
        'pdf': '整个 PDF',
        'markdown': 'MD（仅文字）',
    }

    def __init__(self, output, prompt, send_button, model, settings, usage, parent=None):
        super().__init__(parent)
        self.setObjectName('agentSidebar')
        self.setStyleSheet("""
            QWidget#agentSidebar, QStackedWidget#agentPages, QWidget#agentEmpty,
            QScrollArea#agentTags, QWidget#agentTagViewport, QWidget#agentTagContents {
                background: #faf9f6;
            }
            QScrollArea#agentTags QScrollBar, QScrollArea#agentTags QScrollBar::sub-line,
            QScrollArea#agentTags QScrollBar::add-line { background: #faf9f6; }
            QFrame#agentComposer { background: #faf9f6; border: 1px solid #e8e6e0;
                                   border-radius: 12px; }
            QPlainTextEdit#agentPrompt { background: transparent; color: #333b3c;
                border: 1px solid transparent; border-radius: 6px; padding: 3px;
                selection-background-color: #e1e4e0; selection-color: #333b3c; }
            QPlainTextEdit#agentPrompt:focus { border-color: #69756f; }
            QAbstractButton[agentControl="true"] { background: transparent; color: #333b3c;
                border: 1px solid transparent; border-radius: 5px; font-weight: 400; }
            QAbstractButton[agentControl="true"]:hover { background: #eeece7; }
            QAbstractButton[agentControl="true"]:pressed, QAbstractButton[agentControl="true"]:open {
                background: #e1e4e0; }
            QAbstractButton[agentPrimary="true"], QToolButton#agentAttachment[hasAttachment="true"] {
                background: #e1e4e0; border-color: #b5beb6; font-weight: 500; }
            QAbstractButton[agentPrimary="true"]:hover, QToolButton#agentAttachment[hasAttachment="true"]:hover {
                background: #d7ddd7; }
            QAbstractButton[agentControl="true"]:focus, QToolButton#agentAttachment[hasAttachment="true"]:focus {
                border-color: #69756f; }
            QAbstractButton[agentControl="true"]:disabled { background: transparent;
                border-color: transparent; color: #777d79; }
            QPushButton#agentSend { background: #454f4d; border-color: #454f4d; }
            QPushButton#agentSend:hover { background: #384342; }
            QPushButton#agentSend:pressed { background: #333b3c; }
            QPushButton#agentSend:focus { border-color: #aeb8b0; }
            QPushButton#agentSend:disabled { background: #eeece7; border-color: #e8e6e0; }
            QToolButton#agentAttachment { padding: 0; border-radius: 5px; }
            QToolButton#agentAttachment::menu-indicator { image: none; }
            QPushButton#agentModels { text-align: left; padding-left: 4px; padding-right: 3px; }
            QFrame#agentComposer QPushButton[agentBottom="true"] { padding: 4px 3px; border-radius: 5px; }
            QFrame#agentTag { background: #e1e4e0; border: 1px solid #c9cfc9; border-radius: 8px; }
            QPushButton#agentTagActivate, QToolButton#agentTagRemove {
                background: transparent; color: #333b3c; padding: 3px 6px; font-weight: 400;
                border: 1px solid transparent; border-radius: 5px;
            }
            QPushButton#agentTagActivate:hover, QToolButton#agentTagRemove:hover {
                background: #d2d9d3;
            }
            QToolButton#agentTagRemove { border-left: 1px solid #c9cfc9; padding: 1px 2px; }
            QPushButton#agentTagActivate:focus, QToolButton#agentTagRemove:focus { border-color: #53625c; }
            QLabel#agentAttachmentLabel { background: #e1e4e0; color: #333b3c;
                                           border-radius: 7px; padding: 2px 6px; font-weight: 400; }
            QFrame#agentEditProposal { background: #f2f0ec; border: 1px solid #d6d5ce;
                                        border-radius: 9px; }
            QLabel#agentEditProposalTitle { color: #333b3c; font-weight: 600; }
            QPlainTextEdit#agentEditProposalBody { background: #faf9f6; color: #333b3c;
                border: 1px solid #e8e6e0; border-radius: 5px; padding: 2px; }
            QPlainTextEdit#agentEditProposalBody:focus { border-color: #69756f; }
            QFrame#agentEditProposal QPushButton { padding: 3px 10px; }
        """)
        self.attachment = None
        self.has_session = False
        self._edit_epoch = 0
        self._edit_image_path = None
        self._edit_proposal = None
        self._tag_pills = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.stack = QStackedWidget()
        self.stack.setObjectName('agentPages')
        empty = QWidget()
        empty.setObjectName('agentEmpty')
        empty_layout = QVBoxLayout(empty)
        empty_layout.setContentsMargins(0, 8, 0, 8)
        empty_layout.setSpacing(8)
        empty_layout.addStretch()
        self.new_button = QPushButton('新建聊天')
        self.new_button.setProperty('agentPrimary', True)
        self.new_button.clicked.connect(self.newRequested)
        self.import_button = QPushButton('导入聊天')
        self.import_button.clicked.connect(self.importRequested)
        for item in (self.new_button, self.import_button):
            item.setProperty('agentControl', True)
            item.setMinimumWidth(116)
            empty_layout.addWidget(item, alignment=Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addStretch()
        self.stack.addWidget(empty)
        self.stack.addWidget(output)
        layout.addWidget(self.stack, 1)

        tags = QWidget()
        tags.setObjectName('agentTagContents')
        self.tag_tray = QScrollArea()
        self.tag_tray.setObjectName('agentTags')
        self.tag_tray.viewport().setObjectName('agentTagViewport')
        self.tag_tray.setWidget(tags)
        self.tag_tray.setWidgetResizable(True)
        self.tag_tray.setFrameShape(QFrame.Shape.NoFrame)
        self.tag_tray.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tag_tray.setFixedHeight(32)
        self.tag_tray.horizontalScrollBar().rangeChanged.connect(self._resize_tag_tray)
        self.tag_layout = QHBoxLayout(tags)
        self.tag_layout.setContentsMargins(0, 0, 0, 0)
        self.tag_layout.setSpacing(4)
        self.tag_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.tag_tray.hide()
        layout.addWidget(self.tag_tray)
        layout.addWidget(self._build_edit_proposal())

        composer = QFrame()
        composer.setObjectName('agentComposer')
        composer_layout = QVBoxLayout(composer)
        composer_layout.setContentsMargins(6, 5, 6, 6)
        composer_layout.setSpacing(4)
        self.attachment_label = QLabel()
        self.attachment_label.setObjectName('agentAttachmentLabel')
        composer_layout.addWidget(self.attachment_label, alignment=Qt.AlignmentFlag.AlignLeft)
        self.edit_indicator = QWidget()
        edit_status_layout = QHBoxLayout(self.edit_indicator)
        edit_status_layout.setContentsMargins(0, 0, 0, 0)
        edit_status_layout.setSpacing(4)
        edit_status = QLabel('修改当前 PDF')
        edit_status.setObjectName('agentAttachmentLabel')
        edit_status_layout.addWidget(edit_status)
        self.edit_image_label = _EditImageLabel()
        edit_status_layout.addWidget(self.edit_image_label)
        edit_status_layout.addStretch(1)
        composer_layout.addWidget(self.edit_indicator)
        prompt.setObjectName('agentPrompt')
        prompt.setAccessibleName('聊天问题')
        prompt.setPlaceholderText('输入问题')
        prompt.setTabChangesFocus(True)
        composer_layout.addWidget(prompt)

        controls = QHBoxLayout()
        controls.setSpacing(1)
        self.attachment_button = QToolButton()
        self.attachment_button.setObjectName('agentAttachment')
        self.attachment_button.setIcon(ribbon_icon('agent_add'))
        self.attachment_button.setIconSize(QSize(19, 19))
        self.attachment_button.setFixedWidth(30)
        self.attachment_button.setAccessibleName('添加附件')
        self.attachment_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.attachment_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.attachment_menu = _AgentMenu(self.attachment_button)
        self.attachment_menu.setToolTipsVisible(True)
        self.attachment_actions = {}
        for key, label in self.ATTACHMENTS.items():
            action = self.attachment_menu.addAction(ribbon_icon(f'agent_attachment_{key}'), label)
            action.setCheckable(True)
            action.triggered.connect(lambda _, key=key: self.set_attachment(key))
            self.attachment_actions[key] = action
        self.remove_attachment = self.attachment_menu.addAction(
            ribbon_icon('agent_attachment_remove'), '移除附件')
        self.remove_attachment.triggered.connect(lambda: self.set_attachment(None))
        self.attachment_menu.addSeparator()
        self.local_ocr_action = self.attachment_menu.addAction('识别本页文字', self.localOcrRequested.emit)
        self.local_formula_action = self.attachment_menu.addAction('框选公式', self.localFormulaRequested.emit)
        self.local_ocr_action.setToolTip('在本机识别本页文字')
        self.local_formula_action.setToolTip('在本机识别框选的公式')
        self.set_local_recognition_available(False)
        self.attachment_menu.addSeparator()
        self.edit_toggle_action = self.attachment_menu.addAction('编辑当前 PDF')
        self.edit_toggle_action.setCheckable(True)
        self.edit_toggle_action.triggered.connect(self._toggle_edit_tools)
        self.edit_image_action = self.attachment_menu.addAction('选择插入用图片…', self._choose_edit_image)
        self.edit_image_remove_action = self.attachment_menu.addAction('移除插入用图片', self.clear_edit_image)
        self.attachment_button.setMenu(self.attachment_menu)
        self.set_edit_available(False)
        self.set_capabilities({})
        controls.addWidget(self.attachment_button)

        # Keep the host's settings and model controls as its state and input
        # adapters. The composer exposes the model and API commands via menus.
        for control in (model, settings):
            control.setParent(self)
            control.hide()
        self.model_button = _ModelButton('模型')
        self.model_button.setObjectName('agentModels')
        self.model_button.setAccessibleName('选择模型')
        self.model_button.setFixedWidth(82)
        self.model_button.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.model_menu = _AgentMenu(self.model_button)
        self.model_button.setMenu(self.model_menu)
        self._model_group = QActionGroup(self)
        self.provider_menus = {}
        controls.addWidget(self.model_button)
        controls.addStretch(1)

        self.usage_button = QPushButton()
        for control, icon, label in ((self.usage_button, 'agent_usage', '用量'),
                                     (send_button, 'agent_send', '发送')):
            control.setText('')
            control.setIcon(ribbon_icon(icon))
            control.setIconSize(QSize(19, 19))
            control.setFixedWidth(30)
            control.setAccessibleName(label)
            control.setToolTip(label)
        self.usage_menu = _AgentMenu(self.usage_button)
        self._usage = usage
        self._usage_text = None
        usage.setTextFormat(Qt.TextFormat.PlainText)
        usage.setWordWrap(True)
        usage.setContentsMargins(10, 8, 10, 8)
        usage.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        usage.installEventFilter(self)
        self._usage_action = QWidgetAction(self.usage_menu)
        self._usage_action.setDefaultWidget(usage)
        self.usage_menu.addAction(self._usage_action)
        self.usage_menu.aboutToShow.connect(self._fit_usage)
        self.usage_button.clicked.connect(self._show_usage)
        controls.addWidget(self.usage_button)
        self.api_button = QPushButton('API')
        self.api_button.setFixedWidth(40)
        self.api_button.setAccessibleName('API 操作')
        self.api_menu = _AgentMenu(self.api_button)
        self.api_settings_action = self.api_menu.addAction('API 设置', settings.click)
        self.api_settings_action.setCheckable(True)
        settings.toggled.connect(self.api_settings_action.setChecked)
        self.add_model_action = self.api_menu.addAction('添加模型', self.addModelRequested.emit)
        self.api_button.setMenu(self.api_menu)
        controls.addWidget(self.api_button)
        controls.addWidget(send_button)
        for item in (self.usage_button, self.api_button, send_button):
            item.setProperty('agentBottom', True)
        send_button.setObjectName('agentSend')
        for item in (self.attachment_button, self.model_button, self.usage_button, self.api_button, send_button):
            item.setProperty('agentControl', True)
            item.setFixedHeight(29)
        composer_layout.addLayout(controls)
        layout.addWidget(composer)
        self._submit_shortcut = QShortcut(prompt)
        self._submit_shortcut.setKeys([QKeySequence('Ctrl+Return'), QKeySequence('Ctrl+Enter')])
        self._submit_shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        self._submit_shortcut.activated.connect(lambda: send_button.click() if send_button.isEnabled() else None)

    def _build_edit_proposal(self):
        self.edit_proposal = QFrame()
        self.edit_proposal.setObjectName('agentEditProposal')
        layout = QVBoxLayout(self.edit_proposal)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)
        self.edit_proposal_title = QLabel('当前 PDF 的修改提案')
        self.edit_proposal_title.setObjectName('agentEditProposalTitle')
        header = QHBoxLayout()
        header.addWidget(self.edit_proposal_title)
        header.addStretch(1)
        self.edit_undo_button = QPushButton('撤销')
        self.edit_undo_button.setProperty('agentControl', True)
        self.edit_undo_button.clicked.connect(self._undo_edit_proposal)
        header.addWidget(self.edit_undo_button)
        layout.addLayout(header)
        self.edit_proposal_body = QPlainTextEdit(readOnly=True)
        self.edit_proposal_body.setObjectName('agentEditProposalBody')
        self.edit_proposal_body.setAccessibleName('编辑提案详情')
        self.edit_proposal_body.setTabChangesFocus(True)
        self.edit_proposal_body.setFixedHeight(86)
        layout.addWidget(self.edit_proposal_body)
        buttons = QHBoxLayout()
        buttons.setSpacing(4)
        buttons.addStretch(1)
        self.edit_discard_button = QPushButton('放弃')
        self.edit_discard_button.setProperty('agentControl', True)
        self.edit_discard_button.clicked.connect(self._discard_edit_proposal)
        buttons.addWidget(self.edit_discard_button)
        self.edit_apply_button = QPushButton('应用')
        self.edit_apply_button.setProperty('agentControl', True)
        self.edit_apply_button.setProperty('agentPrimary', True)
        self.edit_apply_button.clicked.connect(self._apply_edit_proposal)
        buttons.addWidget(self.edit_apply_button)
        layout.addLayout(buttons)
        self.edit_proposal.hide()
        return self.edit_proposal

    @property
    def edit_tools_enabled(self):
        return self.edit_toggle_action.isEnabled() and self.edit_toggle_action.isChecked()

    @property
    def edit_image_path(self):
        return self._edit_image_path

    def set_edit_available(self, available):
        self.edit_toggle_action.setEnabled(available)
        self.edit_toggle_action.setToolTip('编辑当前 PDF' if available else '当前 PDF 无法编辑')
        if available:
            self._refresh_attachment_button()
        else:
            self.reset_edit_tools()

    def reset_edit_tools(self):
        self._edit_epoch += 1
        self.edit_toggle_action.setChecked(False)
        self._refresh_edit_controls()
        self.clear_edit_image()
        self.clear_edit_proposal()

    def _refresh_edit_controls(self):
        enabled = self.edit_tools_enabled
        self.edit_image_action.setEnabled(enabled)
        self.edit_indicator.setVisible(enabled)
        self._refresh_attachment_button()

    def _toggle_edit_tools(self, checked):
        if not self.edit_toggle_action.isEnabled():
            self.reset_edit_tools()
            return
        proposal = self._edit_proposal
        if checked:
            self._refresh_edit_controls()
        else:
            self.reset_edit_tools()
        self.editToolsToggled.emit(checked)
        if not checked and proposal is not None:
            self.editDiscardRequested.emit(proposal)

    def _choose_edit_image(self):
        if not self.edit_tools_enabled:
            return
        epoch = self._edit_epoch
        path, _ = QFileDialog.getOpenFileName(
            self, '选择插入用图片', '', '图片 (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)')
        if not path or epoch != self._edit_epoch or not self.edit_tools_enabled:
            return
        self._edit_image_path = path
        self.edit_image_label.set_image_name(Path(path).name)
        self.edit_image_remove_action.setEnabled(True)

    def clear_edit_image(self):
        self._edit_image_path = None
        self.edit_image_label.set_image_name('')
        self.edit_image_remove_action.setEnabled(False)

    def show_edit_proposal(self, proposal, rows):
        if not self.edit_tools_enabled:
            return
        lines = [f'{action} · 第 {page} 页\n{summary}' for action, page, summary in rows]
        if not lines:
            self.clear_edit_proposal()
            return
        self._edit_proposal = proposal
        self.edit_proposal_title.setText('当前 PDF 的修改提案')
        self.edit_proposal_body.setPlainText('\n\n'.join(lines))
        self.edit_proposal_body.moveCursor(QTextCursor.MoveOperation.Start)
        self.edit_proposal_body.show()
        for button in (self.edit_apply_button, self.edit_discard_button):
            button.setEnabled(True)
            button.show()
        self.edit_undo_button.hide()
        self.edit_proposal.show()

    def clear_edit_proposal(self):
        self._edit_proposal = None
        self.edit_proposal.hide()
        self.edit_proposal_body.clear()
        for button in (self.edit_apply_button, self.edit_discard_button, self.edit_undo_button):
            button.setEnabled(False)

    def show_edit_applied(self):
        self.clear_edit_proposal()
        if not self.edit_tools_enabled:
            return
        self.edit_proposal_title.setText('当前 PDF 已修改')
        self.edit_proposal_body.hide()
        self.edit_apply_button.hide()
        self.edit_discard_button.hide()
        self.edit_undo_button.setEnabled(True)
        self.edit_undo_button.show()
        self.edit_proposal.show()

    def _apply_edit_proposal(self):
        proposal = self._edit_proposal
        if not self.edit_tools_enabled or proposal is None or not self.edit_apply_button.isEnabled():
            return
        self.edit_apply_button.setEnabled(False)
        self.edit_discard_button.setEnabled(False)
        self.editApplyRequested.emit(proposal)

    def _discard_edit_proposal(self):
        proposal = self._edit_proposal
        if not self.edit_tools_enabled or proposal is None or not self.edit_discard_button.isEnabled():
            return
        self.clear_edit_proposal()
        self.editDiscardRequested.emit(proposal)

    def _undo_edit_proposal(self):
        if not self.edit_tools_enabled or not self.edit_undo_button.isEnabled():
            return
        self.editUndoRequested.emit()

    def set_model_choices(self, providers, active_provider, active_model):
        self.model_menu.clear()
        for action in self._model_group.actions():
            self._model_group.removeAction(action)
        for menu in self.provider_menus.values():
            menu.deleteLater()
        self.provider_menus.clear()
        current_caption = None
        current_provider = None
        for provider, name, entries in providers:
            submenu = _AgentMenu(self.model_menu)
            submenu.setTitle(name)
            self.model_menu.addMenu(submenu)
            self.provider_menus[provider] = submenu
            for caption, model in entries:
                action = submenu.addAction(caption.removeprefix('DeepSeek ') if name == 'DeepSeek' else caption)
                action.setToolTip(caption)
                action.setData(model)
                action.setCheckable(True)
                self._model_group.addAction(action)
                current = provider == active_provider and model == active_model
                action.setChecked(current)
                if current:
                    current_caption = caption
                    current_provider = name
                action.triggered.connect(lambda _=False, p=provider, m=model: self.modelRequested.emit(p, m))
        if current_caption:
            compact = current_caption.removeprefix(current_provider + ' ').removeprefix('GPT-').split('（', 1)[0]
            if current_provider == 'DeepSeek':
                compact = {'deepseek-flash': 'Flash', 'deepseek-v4-flash': 'V4 Flash',
                           'deepseek-v4-pro': 'V4 Pro'}.get(active_model, compact)
            description = current_caption if current_caption.startswith(current_provider + ' ') else (
                f'{current_provider} · {current_caption}')
            self.model_button.setText(compact)
            self.model_button.setAccessibleName(f'选择模型 · {description}')
            self.model_button.setToolTip(description)
        else:
            self.model_button.setText('模型')
            self.model_button.setAccessibleName('选择模型')
            self.model_button.setToolTip('选择模型')

    def set_local_recognition_available(self, available):
        self.local_ocr_action.setEnabled(available)
        self.local_formula_action.setEnabled(available)

    def set_attachment(self, key):
        self.attachment = key
        label = self.attachment_actions[key].text() if key else ''
        if key == 'page':
            label = self.attachment_actions[key].toolTip()
        self.attachment_label.setToolTip(self.attachment_actions[key].toolTip() if key else '')
        self.attachment_label.setText(label)
        self.attachment_label.setVisible(key is not None)
        self.remove_attachment.setEnabled(key is not None)
        for item, action in self.attachment_actions.items():
            action.setChecked(item == key)
        self._refresh_attachment_button()

    def _refresh_attachment_button(self):
        button = self.attachment_button
        key = self.attachment
        active = bool(key) or self.edit_tools_enabled
        label = '附件与编辑' if self.edit_toggle_action.isEnabled() else '添加附件'
        if key:
            label = f'附件 · {self.attachment_actions[key].toolTip()}'
        if self.edit_tools_enabled:
            label += ' · 修改当前 PDF'
        button.setToolTip(label)
        button.setAccessibleName(label)
        if button.property('hasAttachment') != active:
            button.setProperty('hasAttachment', active)
            button.style().unpolish(button)
            button.style().polish(button)
            button.update()

    def set_capabilities(self, capabilities):
        page = self.attachment_actions['page']
        page.setToolTip('本页' if capabilities.get('vision') else '本页文字')
        pdf = self.attachment_actions['pdf']
        pdf.setText('整个 PDF' if capabilities.get('pdf') else 'PDF（仅文字）')
        pdf.setToolTip('整个 PDF · 高清扫描件可能产生更高费用' if capabilities.get('pdf')
                       else 'PDF（仅文字）· 仅发送全文文字')
        self.set_attachment(self.attachment)

    def _show_usage(self):
        self._fit_usage()
        self.usage_menu.popup(self._usage_position())

    def _fit_usage(self):
        usage = self._usage
        text = usage.text()
        lines = text.splitlines()
        self._usage_text = '\n'.join((lines[0], ' · '.join(lines[1:]))) if len(lines) > 2 else text
        if self._usage_text != text:
            usage.setText(self._usage_text)
        metrics = usage.fontMetrics()
        margins = usage.contentsMargins()
        text_width = max(map(metrics.horizontalAdvance, self._usage_text.splitlines()), default=0)
        screen = self.usage_button.screen().availableGeometry()
        width = min(max(222, text_width + margins.left() + margins.right() + 2), 560, screen.width() - 24)
        height = usage.heightForWidth(width)
        usage.setFixedSize(width, height)
        # Notify the menu so its cached widget action size follows the label.
        self._usage_action.setText(self._usage_text)
        # The label is already bounded by the screen. QWidget.adjustSize
        # would cap the top-level menu again at two-thirds of the screen.
        self.usage_menu.resize(self.usage_menu.sizeHint())
        if self.usage_menu.isVisible():
            self.usage_menu.move(self._usage_position())

    def _usage_position(self):
        button = self.usage_button
        screen = button.screen().availableGeometry()
        size = self.usage_menu.sizeHint()
        anchor = button.mapToGlobal(button.rect().bottomRight()) + QPoint(1, 1)
        x = max(screen.left(), min(anchor.x() - size.width(), screen.right() - size.width() + 1))
        bottom = max(screen.top(), screen.bottom() - size.height() + 1)
        y = anchor.y() if anchor.y() <= bottom else anchor.y() - button.height() - size.height()
        return QPoint(x, min(max(screen.top(), y), bottom))

    def eventFilter(self, watched, event):
        usage = getattr(self, '_usage', None)
        if watched is usage and event.type() == QEvent.Type.Paint and usage.text() != self._usage_text:
            QTimer.singleShot(0, self, self._fit_usage)
        return super().eventFilter(watched, event)

    def show_session(self, has_session):
        self.has_session = bool(has_session)
        self.stack.setCurrentIndex(int(self.has_session))

    def add_tag(self, label):
        tag = _TagPill()
        layout = QHBoxLayout(tag.contents)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)
        short = label if len(label) <= 18 else label[:17] + '…'
        locate = QPushButton(short, tag.contents)
        locate.setObjectName('agentTagActivate')
        locate.setAccessibleName(f'定位 · {label}')
        locate.setToolTip(f'在 PDF 中定位 · {label}')
        locate.setCursor(Qt.CursorShape.PointingHandCursor)
        locate.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        locate.clicked.connect(lambda: self._activate_tag(tag))
        layout.addWidget(locate)
        remove = QToolButton(tag.contents)
        remove.setText('×')
        remove.setObjectName('agentTagRemove')
        remove.setAccessibleName(f'移除 · {label}')
        remove.setToolTip(f'移除标签 · {label}')
        remove.setFixedWidth(24)
        remove.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        remove.clicked.connect(lambda: self._remove_tag(tag))
        layout.addWidget(remove)
        tag.collapsed.connect(self._remove_visual_tag)
        self._tag_pills.append(tag)
        self.tag_layout.addWidget(tag)
        if self.isVisible() and motion_enabled(self.tag_tray):
            tag.animate_width(opening=True)
        self.tag_tray.show()

    def _resize_tag_tray(self, minimum, maximum):
        scrollbar = self.tag_tray.horizontalScrollBar()
        reserved = scrollbar.sizeHint().height() if maximum > minimum else 0
        self.tag_tray.setFixedHeight(32 + reserved)

    def _activate_tag(self, tag):
        if tag in self._tag_pills:
            self.tagActivated.emit(self._tag_pills.index(tag))

    def _remove_tag(self, tag):
        if tag not in self._tag_pills:
            return
        index = self._tag_pills.index(tag)
        self._tag_pills.pop(index)
        if tag.isVisible() and tag.width() > 0 and motion_enabled(self.tag_tray):
            tag.setEnabled(False)
            tag.animate_width(opening=False)
        else:
            self._remove_visual_tag(tag)
        self.tagRemoved.emit(index)

    def _remove_visual_tag(self, tag):
        tag.transition.stop()
        self.tag_layout.removeWidget(tag)
        tag.hide()
        tag.deleteLater()
        self.tag_tray.setVisible(self.tag_layout.count() > 0)

    def clear_tags(self):
        self._tag_pills.clear()
        while self.tag_layout.count():
            tag = self.tag_layout.takeAt(0).widget()
            tag.transition.stop()
            tag.hide()
            tag.deleteLater()
        self.tag_tray.hide()


class AddModelDialog(QDialog):
    def __init__(self, provider, currency, *, pdf_supported, save, parent=None):
        super().__init__(parent)
        self.setObjectName('agentAddModel')
        self.setStyleSheet('QDialog#agentAddModel { background:#faf9f6; color:#333b3c; }')
        self.setWindowTitle('添加模型')
        self.setMinimumWidth(296)
        self._save = save
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.model = QLineEdit()
        form.addRow('服务商', QLabel(provider))
        form.addRow('模型 ID', self.model)
        self.vision = QCheckBox('图像输入')
        self.pdf = QCheckBox('PDF 文件输入')
        self.pdf.toggled.connect(self._pdf_toggled)
        form.addRow(self.vision)
        if pdf_supported:
            form.addRow(self.pdf)
        self.pricing = QCheckBox('填写手动单价')
        form.addRow(self.pricing)
        self.rates = []
        for label in ('输入', '缓存读取', '输出'):
            field = QDoubleSpinBox()
            field.setDecimals(4)
            field.setRange(0, 1000)
            field.setSuffix(f' {currency} / 百万 tokens')
            field.setEnabled(False)
            self.pricing.toggled.connect(field.setEnabled)
            form.addRow(label, field)
            self.rates.append(field)
        layout.addLayout(form)
        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet('color:#654b32; background:#faf2e7; border-radius:5px; padding:4px 6px;')
        self.error_label.hide()
        layout.addWidget(self.error_label)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        actions.button(QDialogButtonBox.StandardButton.Ok).setText('添加')
        actions.button(QDialogButtonBox.StandardButton.Cancel).setText('取消')
        actions.accepted.connect(self._submit)
        actions.rejected.connect(self.reject)
        layout.addWidget(actions)
        self.model.setFocus()

    def _pdf_toggled(self, checked):
        if checked:
            self.vision.setChecked(True)
        self.vision.setEnabled(not checked)

    def _submit(self):
        try:
            self._save(self.model.text().strip(), self.vision.isChecked(), self.pdf.isChecked(),
                       tuple(field.value() for field in self.rates) if self.pricing.isChecked() else None)
        except ValueError as exc:
            self.error_label.setText(str(exc))
            self.error_label.show()
            return
        self.accept()
