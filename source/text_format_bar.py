"""Compact selection/insertion formatting. The host supplies embeddable fonts."""
from PySide6.QtCore import Qt, QPointF, QRectF, Signal, QSignalBlocker
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import (QWidget, QFrame, QHBoxLayout, QComboBox, QDoubleSpinBox,
                             QToolButton, QSizePolicy, QAbstractSpinBox, QStyle,
                             QStyleOptionComboBox, QStyleOptionSpinBox, QStylePainter)

from color_picker import choose_color


def _chevron(painter, rect, down, enabled):
    if rect.isEmpty():
        return
    x, y = rect.center().x() + .5, rect.center().y() + .5
    tip = 1.6 if down else -1.6
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor('#53625c' if enabled else '#a7aaa1'), 1.2, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.drawPolyline(QPolygonF([QPointF(x-3, y-tip), QPointF(x, y+tip), QPointF(x+3, y-tip)]))


class _FontFamilyBox(QComboBox):
    def paintEvent(self, event):
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        style, control = self.style(), QStyle.ComplexControl.CC_ComboBox
        label = style.subControlRect(control, option, QStyle.SubControl.SC_ComboBoxEditField, self)
        arrow = style.subControlRect(control, option, QStyle.SubControl.SC_ComboBoxArrow, self)
        text = option.currentText
        if self.currentIndex() < 0:
            text = self.placeholderText()
            option.palette.setBrush(QPalette.ColorRole.ButtonText, option.palette.placeholderText())
        option.currentText = self.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, max(0, label.width() - 2))
        painter = QStylePainter(self)
        painter.drawComplexControl(control, option)
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)
        _chevron(painter, arrow, True, self.isEnabled())
        painter.end()


class _FontSizeBox(QDoubleSpinBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        option = QStyleOptionSpinBox()
        self.initStyleOption(option)
        painter = QPainter(self)
        for control, step, down in (
                (QStyle.SubControl.SC_SpinBoxUp, QAbstractSpinBox.StepEnabledFlag.StepUpEnabled, False),
                (QStyle.SubControl.SC_SpinBoxDown, QAbstractSpinBox.StepEnabledFlag.StepDownEnabled, True)):
            rect = self.style().subControlRect(QStyle.ComplexControl.CC_SpinBox, option, control, self)
            _chevron(painter, rect, down, self.isEnabled() and bool(option.stepEnabled & step))
        painter.end()


class _ColorSwatch(QToolButton):
    def __init__(self, color):
        super().__init__()
        self.color = QColor(color)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(.4)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.color)
        diameter = 9
        painter.drawEllipse(QRectF((self.width() - diameter) / 2, (self.height() - diameter) / 2,
                                  diameter, diameter))
        if self.property('selectedColor'):
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(self.color, 1.5))
            painter.drawEllipse(QPointF(self.width()/2, self.height()/2), 7, 7)
        painter.end()


class _CustomColorButton(QToolButton):
    def __init__(self):
        super().__init__()
        self.indicator = QColor()

    def paintEvent(self, event):
        super().paintEvent(event)
        mixed = self.property('mixed')
        if not mixed and not self.indicator.isValid():
            return
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if not self.isEnabled():
                painter.setOpacity(.4)
            x, y = (self.width() - 18) / 2, self.height() - 5
            if mixed:
                for offset in (0, 7, 14):
                    painter.fillRect(QRectF(x + offset, y, 4, 2), QColor('#747d74'))
            else:
                painter.setBrush(self.indicator)
                painter.setPen(QPen(QColor('#91998f'), .7) if self.indicator.lightnessF() > .8
                               else Qt.PenStyle.NoPen)
                painter.drawRoundedRect(QRectF(x, y, 18, 3), 1, 1)


def _set_visual_state(button, property_name, enabled):
    if button.property(property_name) != enabled:
        button.setProperty(property_name, enabled)
        button.style().unpolish(button)
        button.style().polish(button)
        button.update()


class TextFormatBar(QWidget):
    styleChanged = Signal(dict)

    def __init__(self, parent=None, *, font_families=None):
        super().__init__(parent)
        self.setObjectName('textFormatBar')
        self.setFixedHeight(28)
        self._style = {}
        self._mixed = set()
        self.setStyleSheet('''
            QWidget#textFormatBar QToolButton, QWidget#textFormatBar QComboBox,
            QWidget#textFormatBar QDoubleSpinBox {
                background:transparent; color:#333b3c; border:1px solid transparent;
                border-radius:6px; padding:0;
            }
            QWidget#textFormatBar QToolButton:hover, QWidget#textFormatBar QComboBox:hover,
            QWidget#textFormatBar QDoubleSpinBox:hover { background:#efeee8; }
            QWidget#textFormatBar QToolButton:checked, QWidget#textFormatBar QToolButton:pressed {
                background:#e1e4e0; color:#333b3c;
            }
            QWidget#textFormatBar QToolButton[mixed="true"] {
                background:#ecece5; border:1px dashed #a4aaa0;
            }
            QWidget#textFormatBar QToolButton:focus, QWidget#textFormatBar QComboBox:focus,
            QWidget#textFormatBar QDoubleSpinBox:focus { border-color:#53625c; }
            QWidget#textFormatBar QToolButton:disabled, QWidget#textFormatBar QComboBox:disabled,
            QWidget#textFormatBar QDoubleSpinBox:disabled { color:#858985; background:transparent; }
            QWidget#textFormatBar QFrame#formatDivider { background:#e1ded5; border:0; }
            QWidget#textFormatBar QComboBox { padding:1px 4px 1px 5px; }
            QWidget#textFormatBar QComboBox::drop-down {
                width:16px; border:0; background:transparent; subcontrol-origin:padding;
            }
            QWidget#textFormatBar QComboBox::down-arrow,
            QWidget#textFormatBar QDoubleSpinBox::up-arrow,
            QWidget#textFormatBar QDoubleSpinBox::down-arrow { width:0; height:0; }
            QWidget#textFormatBar QDoubleSpinBox { padding:1px 15px 1px 5px; }
            QWidget#textFormatBar QDoubleSpinBox QLineEdit { background:transparent; border:0; padding:0; }
            QWidget#textFormatBar QDoubleSpinBox::up-button, QWidget#textFormatBar QDoubleSpinBox::down-button {
                width:14px; height:11px; border:0; background:transparent; subcontrol-origin:padding;
            }
            QWidget#textFormatBar QDoubleSpinBox::up-button { subcontrol-position:top right; }
            QWidget#textFormatBar QDoubleSpinBox::down-button { subcontrol-position:bottom right; }
            QWidget#textFormatBar QDoubleSpinBox::up-button:hover,
            QWidget#textFormatBar QDoubleSpinBox::down-button:hover { background:#e1e4e0; }
        ''')
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)

        def add_divider():
            divider = QFrame()
            divider.setObjectName('formatDivider')
            divider.setFixedSize(1, 14)
            row.addWidget(divider)

        self.family_box = _FontFamilyBox()
        self.family_box.setObjectName('textFontFamily')
        self.family_box.setFixedWidth(143)
        self.family_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.family_box.setToolTip('字体')
        self.family_box.setAccessibleName('字体')
        self.family_box.activated.connect(self._family_activated)
        row.addWidget(self.family_box)
        self.size_box = _FontSizeBox()
        self.size_box.setObjectName('textFontSize')
        self.size_box.setRange(0, 300)
        self.size_box.setDecimals(1)
        self.size_box.setSingleStep(1)
        self.size_box.setSpecialValueText('混合')
        self.size_box.setSuffix(' pt')
        self.size_box.setFixedWidth(82)
        self.size_box.setKeyboardTracking(False)
        self.size_box.setAccessibleName('字号')
        self.size_box.setToolTip('字号')
        self.size_box.valueChanged.connect(self._size_changed)
        row.addWidget(self.size_box)
        add_divider()
        self.buttons = {}
        for key, caption, tip in (('bold','B','粗体'),('italic','I','斜体'),
                                  ('underline','U','下划线'),('strikeout','S','删除线')):
            button = QToolButton()
            button.setObjectName('textFormat_' + key)
            button.setText(caption)
            button.setToolTip(tip)
            button.setAccessibleName(tip)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            button.setCheckable(True)
            button.setFixedSize(23, 26)
            font = button.font()
            if key == 'bold': font.setBold(True)
            if key == 'italic': font.setItalic(True)
            if key == 'underline': font.setUnderline(True)
            if key == 'strikeout': font.setStrikeOut(True)
            button.setFont(font)
            button.clicked.connect(lambda checked, name=key: self.styleChanged.emit({name: checked}))
            self.buttons[key] = button
            row.addWidget(button)
        add_divider()
        self._swatches = []
        for caption, color in (('黑色','#202124'), ('蓝色','#2463c2'), ('红色','#c33434')):
            button = _ColorSwatch(color)
            button.setObjectName('textColor_' + caption)
            button.setAccessibleName(caption)
            button.setToolTip(caption)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            button.setFixedSize(18, 24)
            button.clicked.connect(lambda _=False, value=color: self._emit_color(QColor(value)))
            self._swatches.append(button)
            row.addWidget(button)
        self.color_button = _CustomColorButton()
        self.color_button.setObjectName('textCustomColor')
        self.color_button.setText('颜色')
        self.color_button.setAccessibleName('自定义文字颜色')
        self.color_button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.color_button.setFixedSize(38, 26)
        self.color_button.clicked.connect(self.choose_color)
        row.addWidget(self.color_button)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.set_font_families(font_families or [])
        self.set_style({'size':18, 'color':(0,0,0)})

    def set_font_families(self, families):
        """Only these host-validated, embeddable choices are offered."""
        blocker = QSignalBlocker(self.family_box)
        current = self._style.get('font_family', '')
        self.family_box.clear()
        self.family_box.addItems(list(dict.fromkeys(str(name) for name in families)))
        for index in range(self.family_box.count()):
            self.family_box.setItemData(index, self.family_box.itemText(index), Qt.ItemDataRole.ToolTipRole)
        self.family_box.setCurrentIndex(self.family_box.findText(current))
        self.family_box.setToolTip(self.family_box.currentText() or current or '字体')
        self.family_box.setEnabled(self.family_box.count() > 0)
        del blocker

    def set_style(self, style, mixed=None):
        # Also accept the PageView.inlineStyleChanged payload directly.
        if 'style' in style:
            mixed = style.get('mixed', mixed)
            style = style['style']
        self._style = dict(style)
        self._mixed = set(mixed or ())
        blockers = [QSignalBlocker(widget) for widget in (self.family_box,self.size_box,*self.buttons.values())]
        family = style.get('font_family','')
        self.family_box.setCurrentIndex(-1 if 'font_family' in self._mixed else self.family_box.findText(family))
        self.family_box.setPlaceholderText('混合字体' if 'font_family' in self._mixed else family or '字体')
        self.family_box.setToolTip(self.family_box.currentText() or self.family_box.placeholderText())
        self.size_box.setValue(0 if 'size' in self._mixed else float(style.get('size',18)))
        for key, button in self.buttons.items():
            button.setChecked(bool(style.get(key)) if key not in self._mixed else False)
            _set_visual_state(button, 'mixed', key in self._mixed)
        color = QColor.fromRgbF(*style.get('color', (0, 0, 0))).name()
        mixed_color = 'color' in self._mixed
        preset = next((b for b in self._swatches if b.color.name() == color), None)
        for button in self._swatches:
            selected = not mixed_color and button is preset
            _set_visual_state(button, 'selectedColor', selected)
            button.setAccessibleDescription('当前颜色' if selected else '')
        self.color_button.indicator = QColor(color) if not mixed_color and preset is None else QColor()
        _set_visual_state(self.color_button, 'mixed', mixed_color)
        self.color_button.update()
        self.color_button.setToolTip('混合颜色' if mixed_color else f'选择文字颜色（{color.upper()}）')
        self.color_button.setAccessibleDescription('混合颜色' if mixed_color else color.upper())
        del blockers

    def _family_activated(self, _index):
        family = self.family_box.currentText()
        self.family_box.setToolTip(family)
        self.styleChanged.emit({'font_family': family})

    def _emit_color(self, color):
        self.styleChanged.emit({'color': (color.redF(), color.greenF(), color.blueF())})

    def _size_changed(self, value):
        if value < 4:
            blocker = QSignalBlocker(self.size_box)
            self.size_box.setValue(4)
            del blocker
            value = 4
        self.styleChanged.emit({'size': value})

    def choose_color(self):
        color = choose_color(QColor.fromRgbF(*self._style.get('color',(0,0,0))), self, '文字颜色')
        if color.isValid():
            self._emit_color(color)
