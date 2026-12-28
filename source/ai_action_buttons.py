"""Flat action buttons shared by the AI and OCR dialogs and popups."""
from PySide6.QtCore import QLineF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen
from PySide6.QtWidgets import QToolButton

from ribbon_controls import command_style
from ribbon_icons import RibbonIconEngine, ribbon_icon


class _ActionIcon(RibbonIconEngine):
    def clone(self):
        return _ActionIcon(self.name)

    def paint(self, painter, rect, mode, state):
        side = min(rect.width(), rect.height())
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(rect.x() + (rect.width() - side) / 2,
                          rect.y() + (rect.height() - side) / 2)
        painter.scale(side / 24, side / 24)
        color = '#8a8e89' if mode == QIcon.Mode.Disabled else '#414b49'
        painter.setPen(QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self.name == 'close':
            painter.drawLines([QLineF(6, 6, 18, 18), QLineF(18, 6, 6, 18)])
        elif self.name == 'stop':
            painter.drawRoundedRect(QRectF(6, 6, 12, 12), 1.5, 1.5)
        elif self.name == 'key':
            painter.drawEllipse(QRectF(3, 4, 10, 10))
            painter.drawLines([QLineF(12, 13, 21, 22), QLineF(16, 17, 20, 13), QLineF(19, 20, 22, 17)])
        elif self.name == 'settings':
            for y, x in ((6, 8), (12, 15), (18, 10)):
                painter.drawLines([QLineF(3, y, x - 2, y), QLineF(x + 2, y, 21, y)])
                painter.drawLine(QLineF(x, y - 2, x, y + 2))
        painter.restore()


def set_action_label(button, text, icon):
    button.setText(text)
    button.setToolTip(text)
    button.setAccessibleName(text)
    image = QIcon(_ActionIcon(icon)) if icon in ('close', 'stop', 'key', 'settings') else ribbon_icon(icon)
    button.setIcon(image)
    button.setIconSize(QSize(16, 16))


def set_action_emphasis(button, primary=False, *, compact=False):
    selector = 'QToolButton' if isinstance(button, QToolButton) else 'QPushButton'
    padding = '2px' if compact else '3px 6px'
    style = command_style(selector) + f'{selector} {{ border-width:2px; padding:{padding}; }}'
    if primary:
        style += f'''
{selector}:enabled {{ background:#e1e4e0; color:#333b3c; }}
{selector}:enabled:hover {{ background:#d7dcd5; }}
{selector}:enabled:pressed {{ background:#cbd1ca; }}
'''
    if button.styleSheet() != style:
        button.setStyleSheet(style)


def action_button(text, icon, *, primary=False, icon_only=False, parent=None):
    button = QToolButton(parent)
    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly if icon_only
                              else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    button.setAutoRaise(True)
    button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    button.setMinimumHeight(28)
    set_action_label(button, text, icon)
    set_action_emphasis(button, primary, compact=icon_only)
    return button
