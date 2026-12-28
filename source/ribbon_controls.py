"""Ribbon commands and tab indicators used in the workspace."""
import ctypes
import sys
from dataclasses import dataclass
from PySide6.QtCore import (
    QAbstractAnimation, QEasingCurve, QEvent, QObject, QPoint, QRectF, QSize, Qt, QTimer, QVariantAnimation,
)
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication, QSizePolicy, QStyle, QStyleOptionTab, QTabBar, QToolButton, QVBoxLayout, QWidget,
)
from ribbon_icons import ribbon_icon


POPUP_RADIUS = 8
POPUP_SHADOW_MARGINS = (2, 1, 2, 4)
POPUP_FOCUS_COLOR = '#53625c'


def paint_flat_menu(painter, bounds, border='#d5d1c8'):
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor('#faf9f6'))
    painter.setPen(QPen(QColor(border), 1))
    painter.drawRoundedRect(QRectF(bounds).adjusted(.5, .5, -.5, -.5), 10, 10)


def paint_popup_surface(painter, bounds, *, colors=('#faf9f6', '#d5d9d0'), raised=False, accent=None):
    """Paint a rounded face inside bounds, including the surrounding shadow gutter."""
    left, top, right, bottom = POPUP_SHADOW_MARGINS
    face = QRectF(bounds).adjusted(left + .5, top + .5, -right - .5, -bottom - .5)
    if face.isEmpty():
        return
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    for spread, alpha in ((1.75, 21), (.65, 33)):
        shadow = QPainterPath()
        shadow.addRoundedRect(face.translated(0, 2.25).adjusted(-spread, -spread, spread, spread),
                              POPUP_RADIUS + spread, POPUP_RADIUS + spread)
        painter.fillPath(shadow, QColor(57, 68, 60, alpha))

    outline = QPainterPath()
    outline.addRoundedRect(face, POPUP_RADIUS, POPUP_RADIUS)
    fill, border = map(QColor, colors)
    if raised:
        gradient = QLinearGradient(face.topLeft(), face.bottomLeft())
        light, shade = QColor('#fdfcf8'), QColor('#eeefea')
        gradient.setColorAt(0, light)
        gradient.setColorAt(1, shade)
        painter.fillPath(outline, gradient)
    else:
        painter.fillPath(outline, fill)
    if accent:
        painter.save()
        painter.setClipPath(outline)
        painter.fillRect(QRectF(face.left(), face.top(), 4, face.height()), QColor(accent))
        painter.restore()
    painter.strokePath(outline, QPen(border, 1))
    painter.restore()


@dataclass(frozen=True)
class RibbonCommand:
    label: str
    description: str
    icon: str
    shortcut: str = ''


COMMANDS = {
    'file_open': RibbonCommand('打开', '打开 PDF', 'open', 'Ctrl+O'),
    'file_new': RibbonCommand('新建', '新建', 'new', 'Ctrl+N'),
    'file_save': RibbonCommand('保存', '保存', 'save', 'Ctrl+S'),
    'file_save_as': RibbonCommand('另存为', '另存为', 'save_as', 'Ctrl+Shift+S'),
    'file_save_copy': RibbonCommand('保存副本', '保存副本', 'copy'),
    'undo': RibbonCommand('撤销', '撤销', 'undo', 'Ctrl+Z'),
    'redo': RibbonCommand('重做', '重做', 'redo', 'Ctrl+Y'),
    'view_fit': RibbonCommand('适应', '适应页面', 'fit'),
    'view_fullscreen': RibbonCommand('编辑全屏', '编辑全屏', 'expand_output', 'F11'),
    'present_first': RibbonCommand('从首页放映', '从首页放映', 'slides', 'F5'),
    'present_current': RibbonCommand('从当前页放映', '从当前页放映', 'slides_play', 'Shift+F5'),
    'view_zoom_in': RibbonCommand('放大', '放大 ＋', 'zoom_in'),
    'view_zoom_out': RibbonCommand('缩小', '缩小 −', 'zoom_out'),
    'show_edit': RibbonCommand('编辑', '编辑面板', 'panel'),
    'show_ai': RibbonCommand('AI 助手', 'AI 阅读助手', 'ai'),
    'insert_text': RibbonCommand('文本框', '文本框', 'text'),
    'insert_image': RibbonCommand('图片', '插入图片', 'image'),
    'insert_formula': RibbonCommand('公式', '插入公式', 'formula'),
    'edit_formula': RibbonCommand('框选公式', '框选公式', 'edit_formula'),
    'marker': RibbonCommand('荧光笔', '荧光笔', 'marker'),
    'highlight_text': RibbonCommand('文字高亮', '文字高亮', 'highlight_text'),
    'note': RibbonCommand('便签', '便签批注', 'note'),
    'edit_panel': RibbonCommand('编辑面板', '编辑面板', 'panel'),
    'page_up': RibbonCommand('上移', '上移', 'up'),
    'page_down': RibbonCommand('下移', '下移', 'down'),
    'page_delete': RibbonCommand('删除', '删除页面', 'delete'),
    'page_merge': RibbonCommand('合并', '合并 PDF', 'merge'),
    'page_blank': RibbonCommand('空白页', '空白页面', 'blank'),
    'section': RibbonCommand('分节', '设置分节', 'section'),
    'rotate': RibbonCommand('旋转', '旋转 90°', 'rotate'),
    'extract': RibbonCommand('提取/拆分', '提取 / 拆分', 'extract'),
    'ocr_windows': RibbonCommand('Windows OCR', 'Windows OCR', 'ocr'),
    'ocr_xiaomi': RibbonCommand('AI OCR', 'AI OCR', 'region_ocr'),
    'ocr_config': RibbonCommand('AI OCR 配置', 'AI OCR 配置', 'ocr'),
    'export_text': RibbonCommand('导出文字', '导出 Markdown 全文或本页文字', 'export'),
    'ai_panel': RibbonCommand('AI 助手', '打开 AI 面板', 'ai'),
    'parallel_read': RibbonCommand('同屏翻译', '同屏翻译', 'parallel_read'),
    'update': RibbonCommand('检查更新', '检查 / 安装更新', 'update'),
    'verify_install': RibbonCommand('检查文件', '检查安装文件', 'verify'),
    'recovery': RibbonCommand('恢复工作', '恢复未保存工作', 'recovery'),
}


def command_style(selector):
    return f'''
    {selector} {{ background:transparent; border:1px solid transparent;
        border-radius:5px; color:#333b3c; font-weight:400; }}
    {selector}:hover {{ background:#eeebe5; }}
    {selector}:checked {{ background:#e1e4e0; color:#333b3c; font-weight:500; }}
    {selector}:checked:hover {{ background:#d9dfd9; }}
    {selector}:pressed, {selector}:checked:pressed {{ background:#d1d7d0; }}
    {selector}:focus {{ border-color:{POPUP_FOCUS_COLOR}; }}
    {selector}:disabled {{ background:transparent; border-color:transparent; color:#827f77; }}
    '''


def primary_style(selector):
    return f'''
    {selector} {{ background:#4f5c56; color:#faf9f6; border:1px solid #4f5c56;
        border-radius:5px; font-weight:500; }}
    {selector}:hover {{ background:#454f49; border-color:#454f49; }}
    {selector}:pressed {{ background:#39443e; border-color:#39443e; }}
    {selector}:focus {{ border-color:{POPUP_FOCUS_COLOR}; background:#e1e4e0; color:#333b3c; }}
    {selector}:disabled {{ background:#e5e3de; border-color:#e5e3de; color:#77786e; }}
    '''


RIBBON_STYLE = command_style('QToolButton') + 'QToolButton {padding:3px 6px;}'


def _windows_animations_enabled():
    enabled = ctypes.c_int()
    # SPI_GETCLIENTAREAANIMATION is the Windows Animation effects preference.
    return bool(ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
                and enabled.value)


def motion_enabled(widget):
    if widget.style().styleHint(QStyle.StyleHint.SH_Widget_Animation_Duration, None, widget) <= 0:
        return False
    return sys.platform != 'win32' or _windows_animations_enabled()


class RibbonTabBar(QTabBar):
    def __init__(self, parent):
        super().__init__(parent)
        self.setStyleSheet('QTabBar::tab:selected { background:transparent; border:0; }')
        self._last_index = -1
        self._keyboard_focus = False
        self._start = QRectF()
        self._slide = QVariantAnimation(self, duration=150, startValue=0.0, endValue=1.0)
        easing = QEasingCurve(QEasingCurve.Type.OutBack)
        easing.setOvershoot(.65)
        self._slide.setEasingCurve(easing)
        self._slide.valueChanged.connect(self._update_line)
        self.currentChanged.connect(self._move_indicator)

    def _update_line(self):
        line = self._line(self.currentIndex()).toAlignedRect()
        if not line.isEmpty():
            self.update(0, line.y(), self.width(), line.height())

    def _line(self, index):
        if index < 0:
            return QRectF()
        rect = QRectF(self.tabRect(index))
        if rect.isEmpty():
            return rect
        return QRectF(rect.left(), rect.bottom() - 3, rect.width(), 3)

    def _indicator(self, index):
        target = self._line(index)
        if target.isEmpty() or self._slide.state() != QAbstractAnimation.State.Running:
            return target
        progress = self._slide.currentValue()
        left = (self._start.left() - target.left()) * (1 - progress)
        right = (self._start.right() - target.right()) * (1 - progress)
        if progress > 1:
            left = min(2.0, max(-2.0, left))
            right = min(2.0, max(-2.0, right))
        return target.adjusted(left, 0, right, 0)

    def _move_indicator(self, index):
        start = self._indicator(self._last_index)
        self._last_index = index
        self._slide.stop()
        if self.isVisible() and not start.isEmpty() and index >= 0 and motion_enabled(self):
            self._start = start
            self._slide.start()
        self.update()

    def focusInEvent(self, event):
        self._keyboard_focus = event.reason() in (Qt.FocusReason.TabFocusReason,
                                                  Qt.FocusReason.BacktabFocusReason,
                                                  Qt.FocusReason.ShortcutFocusReason)
        super().focusInEvent(event)

    def keyPressEvent(self, event):
        self._keyboard_focus = True
        self.update(self.tabRect(self.currentIndex()))
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        self._keyboard_focus = False
        self.update(self.tabRect(self.currentIndex()))
        super().mousePressEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.fillRect(self._indicator(self.currentIndex()), QColor('#53625c'))
        if self.hasFocus() and self._keyboard_focus:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor(POPUP_FOCUS_COLOR), 1))
            focus = QRectF(self.tabRect(self.currentIndex())).adjusted(3.5, 2.5, -3.5, -4.5)
            painter.drawRoundedRect(focus, 5, 5)

    def hideEvent(self, event):
        self._slide.stop()
        super().hideEvent(event)


class SectionTabBar(QTabBar):
    def __init__(self, parent):
        super().__init__(parent)
        self.setStyleSheet('''
            QTabBar::tab { background:transparent; border:1px solid transparent;
                           color:#333b3c; font-weight:400; }
            QTabBar::tab:selected { background:transparent; border-color:transparent; font-weight:500; }
            QTabBar::tab:hover { background:transparent; }
            QTabBar::tab:disabled { color:#827f77; }
        ''')
        self._last_index = -1
        self._fading_from = {}
        self._fade = QVariantAnimation(self, duration=90, startValue=0.0, endValue=1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.valueChanged.connect(self._update_tabs)
        self.currentChanged.connect(self._change_selection)

    def _update_tabs(self):
        for index in {*self._fading_from, self.currentIndex()}:
            self.update(self.tabRect(index))

    def _selection_weights(self, index):
        if index < 0:
            return {}
        if self._fade.state() != QAbstractAnimation.State.Running:
            return {index: 1.0}
        progress = self._fade.currentValue()
        weights = {key: weight * (1 - progress) for key, weight in self._fading_from.items()}
        weights[index] = weights.get(index, 0.0) + progress
        return weights

    def _change_selection(self, index):
        start = self._selection_weights(self._last_index)
        self._last_index = index
        self._fade.stop()
        if self.isVisible() and start and index >= 0 and motion_enabled(self):
            self._fading_from = start
            self._fade.start()
        self.update()

    def paintEvent(self, event):
        weights = self._selection_weights(self.currentIndex())
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            tab = QStyleOptionTab()
            for index in range(self.count()):
                self.initStyleOption(tab, index)
                if (self.isTabEnabled(index) and index not in weights
                        and tab.state & QStyle.StateFlag.State_MouseOver):
                    painter.setBrush(QColor('#eeebe5'))
                    painter.drawRoundedRect(QRectF(tab.rect).adjusted(2, 1, -2, -1), 5, 5)
            for index, weight in weights.items():
                if weight > 0 and self.isTabEnabled(index):
                    color = QColor('#e1e4e0')
                    color.setAlphaF(weight)
                    painter.setBrush(color)
                    painter.drawRoundedRect(QRectF(self.tabRect(index)).adjusted(2, 1, -2, -1), 5, 5)
        super().paintEvent(event)
        if self.hasFocus() and self.isTabEnabled(self.currentIndex()):
            with QPainter(self) as painter:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setPen(QPen(QColor(POPUP_FOCUS_COLOR), 1))
                focus = QRectF(self.tabRect(self.currentIndex())).adjusted(2.5, 1.5, -2.5, -1.5)
                painter.drawRoundedRect(focus, 5, 5)

    def hideEvent(self, event):
        self._fade.stop()
        super().hideEvent(event)


class RibbonButton(QToolButton):
    def __init__(self, command_id, callback, *, temporary=False, parent=None):
        super().__init__(parent)
        command = COMMANDS[command_id]
        self.setObjectName('ribbon_' + command_id)
        self.setText(command.label)
        self.setIcon(ribbon_icon(command.icon))
        self.setIconSize(QSize(18, 18))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setFixedHeight(30)
        self.setStyleSheet(RIBBON_STYLE)
        self.setCheckable(temporary)
        detail = command.description
        if command.shortcut:
            detail += f' ({command.shortcut})'
        self.setToolTip(detail)
        self.setAccessibleName(command.description)
        self.setAccessibleDescription(detail)
        self.clicked.connect(lambda _checked=False: callback())
        self.setMinimumWidth(self.sizeHint().width())


class _MarkerMenu(QWidget):
    def paintEvent(self, event):
        with QPainter(self) as painter:
            paint_flat_menu(painter, self.rect())


class _MarkerMenuController(QObject):
    def __init__(self, button, callback):
        super().__init__(button)
        self.button = button
        self.callback = callback
        self.menu = _MarkerMenu(self.host)
        self.menu.setObjectName('markerShapeMenu')
        self.menu.setAccessibleName('荧光笔形状')
        self.menu.setStyleSheet(command_style('QToolButton') + '''
            QToolButton { text-align:left; padding:4px 9px; border-radius:5px; }
        ''')
        self.menu.hide()
        self.rows = []
        self._shape = 'free'
        self._keyboard = False
        layout = QVBoxLayout(self.menu)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(2)
        for shape, label in (('free', '自由'), ('line', '直线'), ('rect', '框选')):
            row = QToolButton(self.menu)
            row.setObjectName('markerShape_' + shape)
            row.setText(label)
            row.setIcon(ribbon_icon('marker_' + shape))
            row.setIconSize(QSize(18, 18))
            row.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            row.setAutoRaise(True)
            row.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
            row.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            row.setCheckable(True)
            row.setChecked(shape == 'free')
            row.setMinimumHeight(28)
            row.clicked.connect(lambda _checked=False, shape=shape: self._choose(shape))
            layout.addWidget(row)
            self.rows.append(row)
        self.menu.setMinimumWidth(116)

        self._show_timer = QTimer(self, interval=180, singleShot=True)
        self._show_timer.timeout.connect(self._show_hover)
        self._leave_timer = QTimer(self, interval=210, singleShot=True)
        self._leave_timer.timeout.connect(self._close)
        button.installEventFilter(self)
        button.destroyed.connect(self.menu.deleteLater)

    @property
    def host(self):
        return self.button.window()

    def _show_hover(self):
        if not QApplication.mouseButtons() and not self.button.isDown():
            self._show()

    def _show(self):
        self._show_timer.stop()
        self._leave_timer.stop()
        if not self.button.isVisible() or not self.button.isEnabled():
            return False
        if not self.menu.isVisible():
            if self.menu.parentWidget() is not self.host:
                self.menu.setParent(self.host)
            self.menu.adjustSize()
            bottom = self.button.mapTo(self.host, QPoint(0, self.button.height() + 2))
            if bottom.y() + self.menu.height() > self.host.height():
                bottom.setY(max(0, bottom.y() - self.button.height() - self.menu.height() - 4))
            bottom.setX(max(0, min(bottom.x(), self.host.width() - self.menu.width())))
            self.menu.move(bottom)
            self.menu.show()
            self.menu.raise_()
            QApplication.instance().installEventFilter(self)
        return True

    def _close(self, *, restore_focus=True):
        self._show_timer.stop()
        self._leave_timer.stop()
        self._keyboard = False
        if not self.menu.isHidden():
            focused = self.menu.isAncestorOf(QApplication.focusWidget())
            QApplication.instance().removeEventFilter(self)
            self.menu.hide()
            if focused and restore_focus and self.button.isEnabled() and self.button.isVisible():
                self.button.setFocus(Qt.FocusReason.PopupFocusReason)

    def _choose(self, shape):
        if self.menu.isVisible() and self.button.isEnabled():
            self._close()
            if self.callback(shape) is not False:
                self._shape = shape
            for row in self.rows:
                row.setChecked(row.objectName() == 'markerShape_' + self._shape)

    def _key(self, target, event):
        key = event.key()
        if target is self.button and key in (Qt.Key.Key_Down, Qt.Key.Key_Menu):
            if not event.isAutoRepeat() and self._show():
                self._keyboard = True
                selected = next(row for row in self.rows if row.isChecked())
                selected.setFocus(Qt.FocusReason.PopupFocusReason)
            return True
        if key == Qt.Key.Key_Escape and self.menu.isVisible():
            self._close()
            return True
        if target not in self.rows:
            return False
        index = self.rows.index(target)
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self._keyboard = True
            self._leave_timer.stop()
            step = -1 if key == Qt.Key.Key_Up else 1
            self.rows[(index + step) % len(self.rows)].setFocus(Qt.FocusReason.PopupFocusReason)
            return True
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not event.isAutoRepeat():
                target.click()
            return True
        if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            self._close()
            forward = key == Qt.Key.Key_Tab and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            self.host.focusNextPrevChild(forward)
            return True
        return False

    def eventFilter(self, target, event):
        kind = event.type()
        on_button = target is self.button
        on_menu = target is self.menu or target in self.rows
        if kind == QEvent.Type.ShortcutOverride:
            key = event.key()
            navigation = (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Tab, Qt.Key.Key_Backtab,
                          Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space)
            if ((on_button and key in (Qt.Key.Key_Down, Qt.Key.Key_Menu))
                    or (self.menu.isVisible() and (key == Qt.Key.Key_Escape or (on_menu and key in navigation)))):
                event.accept()
                return True
        if kind == QEvent.Type.KeyPress and (on_button or on_menu):
            return self._key(target, event)
        if kind == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape and self.menu.isVisible():
            self._close()
            return True
        if kind == QEvent.Type.MouseButtonPress and isinstance(target, QWidget) and not on_menu:
            self._close(restore_focus=on_button)
        elif kind == QEvent.Type.Enter and (on_button or on_menu):
            self._leave_timer.stop()
            if on_button and not self.menu.isVisible() and self.button.isEnabled() and not QApplication.mouseButtons():
                self._show_timer.start()
        elif kind == QEvent.Type.Leave and (on_button or target is self.menu):
            self._show_timer.stop()
            if self.menu.isVisible() and not self._keyboard:
                self._leave_timer.start()
        elif on_button and kind in (QEvent.Type.Hide, QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.EnabledChange):
            self._close(restore_focus=False)
        elif target is self.host and kind == QEvent.Type.WindowDeactivate:
            self._close(restore_focus=False)
        elif on_button and kind == QEvent.Type.ToolTip and (self._show_timer.isActive() or self.menu.isVisible()):
            return True
        return False


def attach_marker_menu(button, callback):
    """Attach shape choices to a RibbonButton while preserving its own click."""
    button.marker_menu = _MarkerMenuController(button, callback)
