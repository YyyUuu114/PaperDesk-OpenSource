"""PaperDesk's shared, modal picker for opaque document colors."""
from __future__ import annotations

import re

from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QIntValidator, QKeySequence, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QColorDialog, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu,
    QPushButton, QSlider, QToolButton, QVBoxLayout, QWidget,
)


_HEX = re.compile(r'#?[0-9A-Fa-f]{6}\Z')
_BASIC = (
    '#000000', '#444B59', '#8795A8', '#C8D3E2', '#F0F4FA', '#FFFFFF', '#C33434', '#D97925',
    '#C09518', '#7C9633', '#20824B', '#177F89', '#2463C2', '#4144AD', '#793AAB', '#B84378',
)
_STYLE = '''
    QDialog#paperColorPicker { background:#faf9f6; }
    QWidget { color:#333b3c; }
    QLabel#colorSection { font-weight:500; }
    QLineEdit {
        background:#fff; border:1px solid #e1e4e0; border-radius:4px; padding:4px 6px;
        selection-background-color:#deeaff; selection-color:#143d6b;
    }
    QPushButton, QToolButton {
        background:transparent; border:1px solid transparent; border-radius:4px; padding:4px 8px;
    }
    QPushButton:hover, QToolButton:hover { background:#edefeb; }
    QPushButton:pressed, QToolButton:pressed, QToolButton:checked { background:#e1e4e0; }
    QPushButton:focus, QToolButton:focus, QLineEdit:focus {
        border-color:#53625c;
    }
    QPushButton#colorAccept { background:#53625c; color:white; font-weight:500; padding:5px 16px; }
    QPushButton#colorAccept:hover { background:#45534d; }
    QPushButton#colorAccept:focus { border-color:#cdd6cc; }
    QPushButton#colorAccept:disabled { background:#e1e4e0; color:#68736e; }
    QSlider#colorHue { min-height:23px; }
    QSlider#colorHue::groove:horizontal {
        height:7px; border-radius:3px;
        background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #f00, stop:0.167 #ff0,
            stop:0.333 #0f0, stop:0.5 #0ff, stop:0.667 #00f, stop:0.833 #f0f, stop:1 #f00);
    }
    QSlider#colorHue::handle:horizontal {
        width:10px; margin:-3px 0; background:#fff; border:1px solid #68736e; border-radius:4px;
    }
    QSlider#colorHue::handle:horizontal:focus { border:2px solid #53625c; }
    QLabel#colorHint { color:#68736e; }
'''


class _ColorInput(QLineEdit):
    def contextMenuEvent(self, event):
        menu = QMenu(self)
        selected = self.hasSelectedText()
        clipboard = QGuiApplication.clipboard().mimeData()
        keys = QKeySequence.StandardKey
        for title, callback, shortcut, enabled in (
                ('撤销', self.undo, keys.Undo, self.isUndoAvailable()),
                ('重做', self.redo, keys.Redo, self.isRedoAvailable()),
                ('剪切', self.cut, keys.Cut, selected), ('复制', self.copy, keys.Copy, selected),
                ('粘贴', self.paste, keys.Paste, bool(clipboard and clipboard.hasText())),
                ('删除', self.backspace, keys.Delete, selected),
                ('全选', self.selectAll, keys.SelectAll, bool(self.text()))):
            action = menu.addAction(title, callback)
            action.setShortcuts(shortcut)
            action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
            action.setEnabled(enabled)
        menu.exec(event.globalPos())
        menu.deleteLater()


class _ChannelInput(_ColorInput):
    def __init__(self):
        super().__init__()
        self.setMaxLength(3)
        self.setValidator(QIntValidator(0, 255, self))

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            step = 1 if event.key() == Qt.Key.Key_Up else -1
            value = int(self.text()) if self.text().isdecimal() else 0
            text = str(max(0, min(255, value + step)))
            self.setText(text)
            self.textEdited.emit(text)
            event.accept()
        else:
            super().keyPressEvent(event)


class _ColorSurface(QWidget):
    """Saturation and brightness plane using logical Qt coordinates."""

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.setMinimumSize(230, 150)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName('饱和度与明度')
        self.setAccessibleDescription('使用方向键调节饱和度和明度。')
        self.setCursor(Qt.CursorShape.CrossCursor)

    def _area(self):
        return QRectF(self.rect()).adjusted(4, 4, -4, -4)

    def paintEvent(self, event):
        color = self.owner._color
        area = self._area()
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            base = QLinearGradient(area.topLeft(), area.topRight())
            base.setColorAt(0, QColor('white'))
            base.setColorAt(1, QColor.fromHsv(self.owner._hue, 255, 255))
            painter.fillRect(area, base)
            dark = QLinearGradient(area.topLeft(), area.bottomLeft())
            dark.setColorAt(0, QColor(0, 0, 0, 0))
            dark.setColorAt(1, QColor('black'))
            painter.fillRect(area, dark)
            painter.setPen(QPen(QColor('#53625c' if self.hasFocus() else '#b0b8b1'), 1))
            painter.drawRect(area)
            point = QPointF(area.left() + area.width() * self.owner._saturation / 255,
                            area.top() + area.height() * (255 - color.value()) / 255)
            painter.setPen(QPen(QColor('#142337'), 2))
            painter.drawEllipse(point, 4, 4)
            painter.setPen(QPen(QColor('white'), 1.5))
            painter.drawEllipse(point, 3, 3)

    def _select(self, position):
        area = self._area()
        saturation = round(max(0, min(1, (position.x() - area.left()) / area.width())) * 255)
        value = round((1 - max(0, min(1, (position.y() - area.top()) / area.height()))) * 255)
        self.owner._set_hsv(saturation, value)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._select(event.position())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._select(event.position())
            event.accept()

    def keyPressEvent(self, event):
        directions = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
                      Qt.Key.Key_Up: (0, 1), Qt.Key.Key_Down: (0, -1)}
        if event.key() not in directions:
            super().keyPressEvent(event)
            return
        dx, dy = directions[event.key()]
        step = 16 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 4
        self.owner._set_hsv(self.owner._saturation + dx * step, self.owner._color.value() + dy * step)
        event.accept()


class _Swatch(QToolButton):
    def __init__(self, color, label):
        super().__init__()
        self.label = label
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(23, 23)
        self.set_color(color)

    def set_color(self, color):
        self.color = QColor(color)
        name = self.label + ' ' + self.color.name().upper()
        self.setToolTip(name)
        self.setAccessibleName(name)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor('#53625c' if self.isChecked() else '#b0b8b1'), 1))
            painter.setBrush(self.color)
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(5, 4, -5, -4), 2, 2)


class _ScreenTarget(QWidget):
    """Owned overlay that consumes one click without clicking the underlying app."""

    def __init__(self, dialog, screen):
        super().__init__(dialog, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.dialog = dialog
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setGeometry(screen.geometry())

    def paintEvent(self, event):
        with QPainter(self) as painter:
            # Nonzero alpha keeps a layered Windows window hit-testable.
            painter.fillRect(self.rect(), QColor(0, 0, 0, 1))

    def mousePressEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.dialog._finish_sampling(event.globalPosition().toPoint())
        elif event.button() == Qt.MouseButton.RightButton:
            self.dialog._finish_sampling()
        event.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.dialog._finish_sampling()
            event.accept()
        else:
            super().keyPressEvent(event)


def _screen_color(position):
    screen = QGuiApplication.screenAt(position)
    if screen is None:
        return QColor()
    point = position - screen.geometry().topLeft()
    image = screen.grabWindow(0, point.x(), point.y(), 1, 1).toImage()
    if image.isNull():
        return QColor()
    return image.pixelColor(image.width() // 2, image.height() // 2)


class ColorPicker(QDialog):
    def __init__(self, initial, parent=None, title='选择颜色'):
        super().__init__(parent)
        self.setObjectName('paperColorPicker')
        self.setWindowTitle(title)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setStyleSheet(_STYLE)
        self._original = QColor(initial).toRgb() if initial.isValid() else QColor('#000000')
        self._color = QColor(self._original)
        self._hue = max(0, self._color.hsvHue())
        self._saturation = self._color.hsvSaturation()
        self._favorites = [QColorDialog.customColor(i) for i in range(QColorDialog.customCount())]
        self._changed_favorites = set()
        self._favorite_slot = None
        self._overlays = []
        self._sample_timer = QTimer(self, singleShot=True, interval=65)
        self._sample_timer.timeout.connect(self._sample_pixel)
        self._sample_position = None

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(16)
        root.addLayout(top)
        visual = QVBoxLayout()
        visual.setSpacing(1)
        top.addLayout(visual, 1)
        self.surface = _ColorSurface(self)
        visual.addWidget(self.surface, 1)
        self.hue = QSlider(Qt.Orientation.Horizontal)
        self.hue.setObjectName('colorHue')
        self.hue.setAccessibleName('色相')
        self.hue.setRange(0, 359)
        self.hue.valueChanged.connect(self._change_hue)
        visual.addWidget(self.hue)

        values = QGridLayout()
        values.setHorizontalSpacing(8)
        values.setVerticalSpacing(5)
        top.addLayout(values)
        self.original_preview = QLabel('原色')
        self.preview = QLabel('新色')
        previews = QHBoxLayout()
        previews.setSpacing(5)
        for preview in (self.original_preview, self.preview):
            preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
            preview.setMinimumSize(56, 25)
            previews.addWidget(preview, 1)
        values.addLayout(previews, 0, 0, 1, 2)
        self._paint_preview(self.original_preview, self._original)
        self.hex_input = _ColorInput()
        self.hex_input.setMaxLength(7)
        self.hex_input.setAccessibleName('十六进制')
        self.hex_input.textEdited.connect(self._read_hex)
        values.addWidget(QLabel('十六进制'), 1, 0)
        values.addWidget(self.hex_input, 1, 1)
        self.rgb_inputs = []
        for index, name in enumerate(('红', '绿', '蓝'), start=2):
            field = _ChannelInput()
            field.setAccessibleName(name)
            field.textEdited.connect(self._read_rgb)
            self.rgb_inputs.append(field)
            values.addWidget(QLabel(name), index, 0)
            values.addWidget(field, index, 1)
        values.setColumnMinimumWidth(1, 87)

        palettes = QGridLayout()
        palettes.setHorizontalSpacing(16)
        palettes.setVerticalSpacing(3)
        palettes.setColumnStretch(0, 1)
        palettes.setColumnStretch(1, 1)
        root.addLayout(palettes)
        basic_heading = QHBoxLayout()
        basics = QLabel('基本色')
        basics.setObjectName('colorSection')
        basic_heading.addWidget(basics)
        basic_heading.addStretch()
        palettes.addLayout(basic_heading, 0, 0)
        self.basic_buttons = self._swatch_grid(palettes, 0, map(QColor, _BASIC), '基本色', self._select_basic)
        favorites = QHBoxLayout()
        title_label = QLabel('常用色')
        title_label.setObjectName('colorSection')
        favorites.addWidget(title_label)
        favorites.addStretch()
        self.add_favorite_button = QPushButton('加入常用色')
        self.add_favorite_button.clicked.connect(self._add_favorite)
        favorites.addWidget(self.add_favorite_button)
        palettes.addLayout(favorites, 0, 1)
        self.favorite_buttons = self._swatch_grid(palettes, 1, self._favorites, '常用色', self._select_favorite)

        self.hint = QLabel()
        self.hint.setObjectName('colorHint')
        self.hint.setMinimumHeight(self.hint.fontMetrics().height())
        root.addWidget(self.hint)
        footer = QHBoxLayout()
        self.screen_button = QPushButton('屏幕取色')
        self.screen_button.clicked.connect(self._start_sampling)
        footer.addWidget(self.screen_button)
        footer.addStretch()
        self.cancel_button = QPushButton('取消')
        self.cancel_button.clicked.connect(self.reject)
        self.ok = QPushButton('确定')
        self.ok.setObjectName('colorAccept')
        self.ok.setDefault(True)
        self.ok.clicked.connect(self.accept)
        footer.addWidget(self.cancel_button)
        footer.addWidget(self.ok)
        root.addLayout(footer)
        for button in (self.add_favorite_button, self.screen_button, self.cancel_button):
            button.setAutoDefault(False)
        self._set_color(self._original)
        self.hex_input.selectAll()
        self.hex_input.setFocus()

    @staticmethod
    def _swatch_grid(root, column, colors, label, select):
        grid = QGridLayout()
        grid.setSpacing(2)
        grid.setAlignment(Qt.AlignmentFlag.AlignLeft)
        root.addLayout(grid, 1, column)
        buttons = []
        for index, color in enumerate(colors):
            button = _Swatch(color, f'{label} {index + 1}')
            button.clicked.connect(lambda _, i=index: select(i))
            buttons.append(button)
            grid.addWidget(button, index // 8, index % 8)
        return buttons

    @staticmethod
    def _paint_preview(label, color):
        text = '#182738' if color.lightnessF() > .55 else '#ffffff'
        label.setStyleSheet(f'background:{color.name()}; color:{text}; border:1px solid #b0b8b1; border-radius:4px;')
        label.setAccessibleDescription(color.name().upper())

    def _set_color(self, color, *, source=None, keep_hue=False):
        self._color = QColor(color).toRgb()
        if not keep_hue:
            if self._color.hsvHue() >= 0:
                self._hue = self._color.hsvHue()
            self._saturation = self._color.hsvSaturation()
        with QSignalBlocker(self.hue):
            self.hue.setValue(self._hue)
        if source != 'rgb':
            for field, value in zip(self.rgb_inputs, (self._color.red(), self._color.green(), self._color.blue())):
                field.setText(str(value))
        if source != 'hex':
            self.hex_input.setText(self._color.name().upper())
        self._paint_preview(self.preview, self._color)
        self.surface.update()
        self.ok.setEnabled(True)
        self.hint.clear()
        for button in self.basic_buttons:
            button.setChecked(button.color == self._color)
        for index, button in enumerate(self.favorite_buttons):
            button.setChecked(index == self._favorite_slot)

    def _read_hex(self, value):
        if _HEX.fullmatch(value):
            self._set_color(QColor('#' + value.lstrip('#')), source='hex')
        else:
            self.ok.setEnabled(False)
            self.hint.setText('请输入 6 位十六进制颜色值。')

    def _read_rgb(self, _value):
        values = [field.text() for field in self.rgb_inputs]
        if all(value.isascii() and value.isdecimal() and int(value) <= 255 for value in values):
            self._set_color(QColor(*(int(value) for value in values)), source='rgb')
        else:
            self.ok.setEnabled(False)
            self.hint.setText('请输入 0 到 255 的颜色数值。')

    def _set_hsv(self, saturation, value):
        self._saturation = max(0, min(255, saturation))
        self._set_color(QColor.fromHsv(self._hue, self._saturation, max(0, min(255, value))), keep_hue=True)

    def _change_hue(self, hue):
        self._hue = hue
        self._set_hsv(self._saturation, self._color.value())

    def _select_basic(self, index):
        self._set_color(self.basic_buttons[index].color)

    def _select_favorite(self, index):
        self._favorite_slot = index
        self._set_color(self._favorites[index])

    def _add_favorite(self):
        if not self.ok.isEnabled() or not self._favorites:
            return
        index = self._favorite_slot
        if index is None:
            index = next((i for i, color in enumerate(self._favorites)
                          if color == QColor('white') and i not in self._changed_favorites), None)
            if index is None:
                self.hint.setText('请先选择一个常用色位置进行替换。')
                return
        self._favorites[index] = QColor(self._color)
        self.favorite_buttons[index].set_color(self._color)
        self._changed_favorites.add(index)
        self._favorite_slot = None
        self._set_color(self._color)
        self.favorite_buttons[index].setChecked(True)
        self.hint.setText(f'已更新常用色 {index + 1}。')

    def _start_sampling(self):
        if self._overlays or self._sample_timer.isActive():
            return
        self.hint.setText('取色中 · Esc 取消')
        self._overlays = [_ScreenTarget(self, screen) for screen in QGuiApplication.screens()]
        for overlay in self._overlays:
            overlay.show()
        if self._overlays:
            self._overlays[0].activateWindow()

    def _hide_targets(self):
        for overlay in self._overlays:
            overlay.hide()
            overlay.deleteLater()
        self._overlays.clear()

    def _finish_sampling(self, position=None):
        self._hide_targets()
        self.activateWindow()
        self.screen_button.setFocus(Qt.FocusReason.OtherFocusReason)
        if self.ok.isEnabled():
            self.hint.clear()
        elif _HEX.fullmatch(self.hex_input.text()):
            self.hint.setText('请输入 0 到 255 的颜色数值。')
        else:
            self.hint.setText('请输入 6 位十六进制颜色值。')
        if position is not None:
            self._sample_position = position
            self._sample_timer.start()

    def _sample_pixel(self):
        position, self._sample_position = self._sample_position, None
        if position is None:
            return
        color = _screen_color(position)
        if color.isValid():
            self._set_color(color)
        else:
            self.hint.setText('无法从此位置取色，请重试。')

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and (self._overlays or self._sample_timer.isActive()):
            self._sample_timer.stop()
            self._sample_position = None
            self._finish_sampling()
            event.accept()
        else:
            super().keyPressEvent(event)

    def accept(self):
        if self.ok.isEnabled() and not (self._overlays or self._sample_timer.isActive()):
            super().accept()

    def done(self, result):
        self._sample_timer.stop()
        self._sample_position = None
        self._hide_targets()
        if result == QDialog.DialogCode.Accepted:
            for index in self._changed_favorites:
                QColorDialog.setCustomColor(index, self._favorites[index])
        super().done(result)


def choose_color(initial, parent, title):
    dialog = ColorPicker(initial, parent, title)
    try:
        return QColor(dialog._color) if dialog.exec() == QDialog.DialogCode.Accepted else QColor()
    finally:
        dialog.deleteLater()
