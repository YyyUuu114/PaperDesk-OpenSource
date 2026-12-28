from __future__ import annotations

from collections import deque
from collections.abc import Callable

from PySide6.QtCore import (
    QAbstractAnimation, QEasingCurve, QEvent, QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer,
    QVariantAnimation,
)
from PySide6.QtGui import QColor, QCursor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QTextOption
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QDialog, QFrame, QHBoxLayout, QLabel,
    QMainWindow, QPlainTextEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from branding import CLOSE_HOVER_COLOR, TITLE_BAR_COLOR, application_icon
from ribbon_controls import POPUP_SHADOW_MARGINS, motion_enabled, paint_popup_surface


_SURFACE = """
QWidget#feedbackHeader { background:%s; border-radius:4px; }
QLabel#feedbackBrand { color:#faf9f6; font-size:13px; font-weight:500; background:transparent; }
QLabel#feedbackTitle { color:#333b3c; font-size:15px; font-weight:500; }
QLabel#feedbackDetail { color:#68736e; font-size:13px; }
QLabel#feedbackTitle, QLabel#feedbackDetail { background:transparent; }
QPlainTextEdit#feedbackLongDetail { color:#68736e; background:#fff; border:1px solid #e1e4e0;
    border-radius:4px; padding:4px; font-size:13px; }
QPlainTextEdit#feedbackLongDetail:focus { border-color:#53625c; }
QPushButton#feedbackButton {
    color:#333b3c; background:#fff; border:1px solid #b0b8b1;
    border-radius:4px; padding:5px 10px; font-size:13px;
}
QPushButton#feedbackButton:hover { background:#edefeb; }
QPushButton#feedbackButton[emphasis="primary"],
QPushButton#feedbackButton[emphasis="primary"]:hover { background:#53625c; color:#fff; border-color:#53625c; }
QPushButton#feedbackButton[emphasis="danger"],
QPushButton#feedbackButton[emphasis="danger"]:hover { background:#a3323a; color:#fff; border-color:#a3323a; }
QPushButton#feedbackButton[emphasis="primary"]:focus { background:#e1e4e0; color:#333b3c; }
QPushButton#feedbackButton:focus:enabled { border-color:#53625c; }
QPushButton#feedbackClose {
    color:#68736e; background:#fff; border:1px solid transparent;
    border-radius:4px; padding:0; font-size:17px;
}
QPushButton#feedbackClose:hover { background:#edefeb; }
QPushButton#feedbackClose:focus { border-color:#53625c; }
QWidget#feedbackHeader QPushButton#feedbackClose { color:white; background:transparent; }
QWidget#feedbackHeader QPushButton#feedbackClose:hover { background:%s; }
QWidget#feedbackHeader QPushButton#feedbackClose:focus { background:#faf9f6; color:#333b3c; }
""" % (TITLE_BAR_COLOR, CLOSE_HOVER_COLOR)


_FLOATING_TEXT = """
QLabel#feedbackTitle { color:#333b3c; font-size:15px; font-weight:500; }
QLabel#feedbackDetail, QPlainTextEdit#feedbackLongDetail { color:#333b3c; font-size:13px; font-weight:400; }
QPushButton#feedbackButton { color:#333b3c; border-color:#e1e4e0; border-radius:6px; font-weight:500; }
QPushButton#feedbackButton:hover { background:#edefeb; }
QPushButton#feedbackButton[emphasis="primary"],
QPushButton#feedbackButton[emphasis="primary"]:hover {
    background:#e1e4e0; color:#333b3c; border-color:#b0b8b1;
}
QPushButton#feedbackButton[emphasis="danger"] {
    background:#ffe8ea; color:#8a3041; border-color:#d6a0a9;
}
QPushButton#feedbackButton[emphasis="danger"]:hover {
    background:#ffdde2; color:#782337; border-color:#cc8291;
}
QPushButton#feedbackButton:focus:enabled { border-color:#53625c; }
QPushButton#feedbackClose { background:transparent; color:#68736e; border-radius:6px; }
QPushButton#feedbackClose:hover { background:#edefeb; }
"""

_ALERT_COLORS = ('#fffaf0', '#dfc188')


def _paint_card(widget, **surface):
    with QPainter(widget) as painter:
        paint_popup_surface(painter, widget.rect(), **surface)


def _screen(host, point=None):
    return (QApplication.screenAt(point) if point is not None else None) or host.screen()


def _place(widget, point, area):
    x = max(area.left(), min(point.x(), area.right() - widget.width() + 1))
    y = max(area.top(), min(point.y(), area.bottom() - widget.height() + 1))
    widget.move(x, y)


def _label(text, name, parent=None):
    label = QLabel(text, parent)
    label.setObjectName(name)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    return label


def _button(text, action, emphasis=None):
    button = QPushButton(text)
    button.setObjectName('feedbackButton')
    if emphasis:
        button.setProperty('emphasis', emphasis)
    button.clicked.connect(lambda checked=False: action())
    return button


def _close_button(action):
    button = _button('×', action)
    button.setObjectName('feedbackClose')
    button.setAccessibleName('关闭')
    button.setFixedSize(24, 24)
    return button


def _message(layout, title, detail, *, max_height=None):
    heading = _label(title, 'feedbackTitle')
    layout.addWidget(heading)
    if detail and max_height is None:
        layout.addWidget(_label(detail, 'feedbackDetail'))
    elif detail:
        field = QPlainTextEdit()
        field.setObjectName('feedbackLongDetail')
        field.setAccessibleName('详情')
        field.setReadOnly(True)
        field.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        field.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        field.setPlainText(detail)
        field.setFixedHeight(max_height)
        layout.addWidget(field)


class _ToolTipBubble(QLabel):
    def __init__(self, host):
        super().__init__(host)
        self.setObjectName('paperdeskToolTip')
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setWindowFlags(Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setStyleSheet(_FLOATING_TEXT + """
            QLabel#paperdeskToolTip { color:#333b3c; background:transparent;
                padding:5px 10px 7px; font-size:13px; font-weight:400; }
        """)

    def paintEvent(self, event):
        _paint_card(self)
        super().paintEvent(event)


class _ToolTips(QObject):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.anchor = None
        self.bubble = _ToolTipBubble(host)
        self.timer = QTimer(self, singleShot=True, interval=5000)
        self.timer.timeout.connect(self.hide)
        QApplication.instance().installEventFilter(self)

    def _owned(self, widget):
        parent = widget
        while parent is not None:
            if parent is self.host:
                return True
            parent = parent.parentWidget()
        proxy = widget.window().graphicsProxyWidget()
        return bool(proxy and proxy.scene() and any(
            self.host.isAncestorOf(view) for view in proxy.scene().views()))

    def hide(self):
        self.anchor = None
        self.bubble.hide()
        self.timer.stop()

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.ToolTip and isinstance(obj, QWidget) and self._owned(obj):
            parent = obj.parentWidget()
            item = parent.indexAt(event.pos()) if isinstance(parent, QAbstractItemView) and obj is parent.viewport() else None
            text = item.data(Qt.ItemDataRole.ToolTipRole) if item is not None and item.isValid() else None
            text = text or obj.toolTip()
            if text:
                point = event.globalPos()
                area = _screen(self.host, point).availableGeometry()
                self.anchor = obj
                self.bubble.setText(str(text))
                self.bubble.setMaximumWidth(min(336, area.width()))
                self.bubble.adjustSize()
                target = point + QPoint(12, 20)
                if target.y() + self.bubble.height() > area.bottom():
                    target.setY(point.y() - self.bubble.height() - 8)
                _place(self.bubble, target, area)
                self.bubble.show()
                self.timer.start()
                return True
        elif self.anchor is not None and (
                kind in (QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress, QEvent.Type.WindowDeactivate, QEvent.Type.Wheel)
                or obj is self.anchor and kind in (QEvent.Type.Leave, QEvent.Type.Hide)):
            self.hide()
        return False


def install_tooltips(main_window):
    """Style existing widget and list-item tips in this window."""
    manager = getattr(main_window, '_feedback_tooltips', None)
    if manager is None:
        manager = main_window._feedback_tooltips = _ToolTips(main_window)
    return manager


class _NoticeSymbol(QWidget):
    def __init__(self, alert, parent):
        super().__init__(parent)
        self.alert = alert
        self.setFixedSize(18, 18)
        self.setAccessibleName('提醒' if alert else '通知')
        self._first_show = True
        self._intro = QVariantAnimation(self, duration=125, startValue=.91, endValue=1.0)
        self._intro.setKeyValueAt(.62, 1.05)
        self._intro.valueChanged.connect(self.update)

    def showEvent(self, event):
        super().showEvent(event)
        if self._first_show:
            self._first_show = False
            if motion_enabled(self):
                self._intro.start()

    def hideEvent(self, event):
        self._intro.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(9, 9)
        scale = self._intro.currentValue() if self._intro.state() == QAbstractAnimation.State.Running else 1.0
        painter.scale(scale, scale)
        painter.translate(-9, -9)
        painter.setBrush(QColor('#925d17' if self.alert else '#53625c'))
        painter.setPen(Qt.PenStyle.NoPen)
        if self.alert:
            painter.drawPolygon(QPolygonF([QPointF(9, 1), QPointF(17, 16), QPointF(1, 16)]))
        else:
            painter.drawEllipse(1, 1, 16, 16)
        painter.setPen(QPen(QColor('white'), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPoint(QPointF(9, 5 if not self.alert else 13))
        painter.drawLine(QPointF(9, 8 if not self.alert else 6), QPointF(9, 12 if not self.alert else 10))


class _SaveSymbol(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedSize(18, 18)
        self.setAccessibleName('保存成功')
        self._first_show = True
        self._stroke = QVariantAnimation(self, duration=230, startValue=0.0, endValue=1.0,
                                         easingCurve=QEasingCurve.Type.OutCubic)
        self._stroke.valueChanged.connect(self.update)

    def replay(self):
        self._stroke.stop()
        if self.isVisible() and motion_enabled(self):
            self._stroke.start()
        else:
            self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self._first_show:
            self._first_show = False
            self.replay()

    def hideEvent(self, event):
        self._stroke.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor('#cbd2c8'))
            painter.drawEllipse(QRectF(1, 2, 16, 16))
            enamel = QLinearGradient(0, 1, 0, 16)
            enamel.setColorAt(0, QColor('#728579'))
            enamel.setColorAt(1, QColor('#485950'))
            painter.setBrush(enamel)
            painter.drawEllipse(QRectF(1, 1, 16, 16))

            progress = self._stroke.currentValue() if self._stroke.state() == QAbstractAnimation.State.Running else 1.
            if progress <= 0:
                return
            start, knee, end = QPointF(5, 9), QPointF(7.7, 11.5), QPointF(13, 6.2)
            bend = .33
            path = QPainterPath(start)
            path.lineTo(start + (knee - start) * min(1., progress / bend))
            if progress > bend:
                path.lineTo(knee + (end - knee) * ((progress - bend) / (1. - bend)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor('#fffef7'), 1.65, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(path)


class _ToastLine(QLabel):
    def __init__(self, title, detail, *, save_success=False):
        super().__init__()
        self.elide_mode = Qt.TextElideMode.ElideMiddle if save_success else Qt.TextElideMode.ElideRight
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setObjectName('feedbackDetail')
        self.setProperty('compact', True)
        self.setAccessibleName(title)
        self.setAccessibleDescription(detail)
        self.message = ' · '.join(filter(None, (title, ' '.join(detail.split()))))
        self.setText(self.message)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def minimumSizeHint(self):
        return QSize(0, self.fontMetrics().height())

    def sizeHint(self):
        size = self.fontMetrics().size(0, self.message)
        size.setWidth(min(342, size.width()))
        return size

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setText(self.fontMetrics().elidedText(self.message, self.elide_mode, self.width()))


class _Notice(QFrame):
    def __init__(self, tray, key, actions):
        super().__init__(tray)
        self.key = key
        self.actions = actions
        level, title, detail, _, self.save_success = key
        self.setObjectName('feedbackNotice')
        self.setAccessibleName(title)
        self.setStyleSheet(_SURFACE + _FLOATING_TEXT + """
            QLabel#feedbackDetail[compact="true"] { font-size:12px; font-weight:400; }
        """)
        row = QHBoxLayout(self)
        self.symbol = _SaveSymbol(self) if self.save_success else _NoticeSymbol(level == 'alert', self)
        if level == 'toast':
            # A one-line toast fits the existing status-bar height, even when
            # saving a PDF at a long path. The full detail stays accessible.
            row.setContentsMargins(8, 0, 8, 2)
            row.addWidget(self.symbol, 0, Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(_ToastLine(title, detail, save_success=self.save_success), 1)
            controls = row
        else:
            row.setContentsMargins(12, 7, 9, 10)
            row.addWidget(self.symbol, 0, Qt.AlignmentFlag.AlignTop)
            controls = QVBoxLayout()
            controls.setSpacing(4)
            _message(controls, title, detail, max_height=94 if detail.count('\n') > 2 or len(detail) > 105 else None)
            row.addLayout(controls, 1)
            row.addWidget(_close_button(lambda: tray.dismiss(self)), 0, Qt.AlignmentFlag.AlignTop)
        for index, (label, _) in enumerate(actions):
            def run(index=index):
                callback = self.actions[index][1]
                tray.dismiss(self)
                callback()
            button = _button(label, run, 'primary' if index == 0 and level == 'alert' else None)
            if level == 'toast':
                button.setStyleSheet('QPushButton#feedbackButton {padding:0 4px; font-size:11px;}')
            controls.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)

        self.timer = QTimer(self, singleShot=True, interval=3600)
        self.timer.timeout.connect(lambda: tray.dismiss(self))
        if level == 'toast':
            self.timer.start()

    def paintEvent(self, event):
        if self.key[0] == 'alert':
            _paint_card(self, colors=_ALERT_COLORS, accent='#daa54e')
        else:
            _paint_card(self, raised=self.save_success)


class _Notices(QWidget):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.toast = None
        self.alert = None
        self.pending = deque()
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(6)
        self.embedded = False
        if isinstance(host, QMainWindow):
            host.statusBar().addPermanentWidget(self)
            self.embedded = True
        elif isinstance(host.layout(), QVBoxLayout):
            host.layout().addWidget(self)
            self.embedded = True
        self.hide()
        host.installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj is self.host and event.type() == QEvent.Type.Resize:
            self.arrange()
        return False

    def arrange(self):
        card = self.alert or self.toast
        if card is None:
            self.hide()
            return
        available = self.host.width() - 24
        if isinstance(self.host, QMainWindow):
            siblings = self.parentWidget().findChildren(
                QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
            reserve = sum(widget.minimumSizeHint().width() + 6
                          for widget in siblings if widget is not self and widget.isVisible())
            available = min(available - reserve, self.host.width() // 2)
        if card is self.alert:
            card.setFixedWidth(min(340, max(220, available), self.host.width()))
        else:
            card.setMaximumWidth(min(382, max(30, available)))
        if not self.embedded:
            self.adjustSize()
            self.move(max(0, self.host.width() - self.width() - 12),
                      max(0, self.host.height() - self.height() - 12))
            self.raise_()
        self.show()

    def show_notice(self, key, actions):
        level = key[0]
        if level == 'toast' and self.alert is not None:
            return None
        if level == 'alert' and self.toast is not None:
            self.dismiss(self.toast)
        card = getattr(self, level)
        if card is not None and card.key == key:
            card.actions = actions
            if card.save_success:
                card.symbol.replay()
                card.timer.start()
            return card
        if level == 'alert' and self.alert is not None:
            for index, (queued_key, _) in enumerate(self.pending):
                if queued_key == key:
                    self.pending[index] = key, actions
                    break
            else:
                self.pending.append((key, actions))
            return None
        if card is not None:
            self.dismiss(card)
        card = _Notice(self, key, actions)
        setattr(self, level, card)
        self.row.addWidget(card)
        self.arrange()
        return card

    def dismiss(self, card):
        level = card.key[0]
        if getattr(self, level) is not card:
            return
        setattr(self, level, None)
        card.timer.stop()
        self.row.removeWidget(card)
        card.hide()
        card.deleteLater()
        if level == 'alert' and self.pending:
            self.show_notice(*self.pending.popleft())
        self.arrange()


def notify(host, title, detail='', *, level='toast', actions=(), save_success=False):
    """Show brief feedback or a persistent, dismissible alert."""
    if level not in ('toast', 'alert'):
        raise ValueError(f'Unknown feedback level: {level}')
    window = host.window()
    tray = getattr(window, '_feedback_notices', None)
    if tray is None:
        tray = window._feedback_notices = _Notices(window)
    actions = tuple(actions)
    key = (level, title, detail, tuple(label for label, _ in actions), bool(save_success and level == 'toast'))
    return tray.show_notice(key, actions)


class _AnchorMark(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedHeight(8)
        self.x = 18
        self.down = False

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        top, base = (7, 1) if self.down else (1, 7)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor('#53625c'))
        painter.drawPolygon(QPolygonF([QPointF(self.x, top), QPointF(self.x - 6, base),
                                       QPointF(self.x + 6, base)]))


class _Confirmation(QDialog):
    def __init__(self, host, title):
        super().__init__(host, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(title)
        self.setAccessibleName(title)
        self.setObjectName('feedbackPopup')
        self.setStyleSheet(_SURFACE + _FLOATING_TEXT)

    def paintEvent(self, event):
        _paint_card(self)

    def hideEvent(self, event):
        self.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)
        self.deleteLater()
        super().hideEvent(event)

    def keyPressEvent(self, event):
        if event.isAutoRepeat() and event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return, Qt.Key.Key_Space):
            event.accept()
            return
        super().keyPressEvent(event)


def confirm_at(host, anchor, title, detail, accept_text, callback: Callable[[], None], *, danger=False):
    """Present a non-modal choice relative to a widget or a global point."""
    parent = host.window()
    previous = getattr(parent, '_feedback_confirmation', None)
    if previous is not None:
        previous.reject()
    dialog = _Confirmation(parent, title)
    parent._feedback_confirmation = dialog

    def clear(_object=None):
        if getattr(parent, '_feedback_confirmation', None) is dialog:
            parent._feedback_confirmation = None

    dialog.destroyed.connect(clear)
    if isinstance(anchor, QWidget):
        bounds = QRect(anchor.mapToGlobal(QPoint()), anchor.size())
    else:
        bounds = QRect(anchor if anchor is not None else QCursor.pos(), QSize(1, 1))
    area = _screen(host, bounds.center()).availableGeometry()
    width = min(346, area.width() - 16)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(14, 4, 14, 7)
    marker = _AnchorMark(dialog)
    layout.addWidget(marker)
    _message(layout, title, detail, max_height=min(150, area.height() // 3) if len(detail) > 100 else None)
    row = QHBoxLayout()
    row.addStretch()
    cancel = _button('取消', dialog.reject)
    cancel.setDefault(True)
    row.addWidget(cancel)
    row.addWidget(_button(accept_text, dialog.accept, 'danger' if danger else 'primary'))
    layout.addLayout(row)
    dialog.accepted.connect(callback)
    dialog.setFixedWidth(width)
    dialog.adjustSize()
    y = bounds.bottom() + 2
    if y + dialog.height() > area.bottom():
        y = bounds.top() - dialog.height() - 2
        marker.down = True
        layout.addWidget(marker)
    _place(dialog, QPoint(bounds.center().x() - width // 2, y), area)
    marker.x = max(9, min(width - 37, bounds.center().x() - dialog.x() - 14))
    dialog.show()
    cancel.setFocus(Qt.FocusReason.OtherFocusReason)
    return dialog


class _DragHeader(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName('feedbackHeader')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.start = None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            window = self.window()
            if not window.windowHandle().startSystemMove():
                self.start = event.globalPosition().toPoint() - window.pos()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.start is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self.start)

    def mouseReleaseEvent(self, event):
        self.start = None
        super().mouseReleaseEvent(event)


class _Modal(QDialog):
    def paintEvent(self, event):
        _paint_card(self)


def choose_modal(host, title, detail, choices, *, default, cancel):
    """Return the selected key. Escape and window close return cancel."""
    options = tuple(choices)
    keys = {key for key, _ in options}
    if len(keys) != len(options) or default not in keys or cancel not in keys:
        raise ValueError('Modal choices need distinct keys and valid default and cancel keys.')
    dialog = _Modal(host.window(), Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
                    | Qt.WindowType.NoDropShadowWindowHint)
    dialog.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    dialog.setWindowModality(Qt.WindowModality.WindowModal)
    dialog.setWindowTitle(title)
    dialog.setAccessibleName(title)
    dialog.setObjectName('feedbackDialog')
    dialog.setStyleSheet(_SURFACE)
    icon = host.window().windowIcon()
    if icon.isNull():
        icon = application_icon()
    dialog.setWindowIcon(icon)
    root = QVBoxLayout(dialog)
    root.setContentsMargins(*(7 + margin for margin in POPUP_SHADOW_MARGINS))
    header = _DragHeader()
    header.setFixedHeight(32)
    header_layout = QHBoxLayout(header)
    header_layout.setContentsMargins(10, 4, 5, 4)
    logo = QLabel()
    logo.setPixmap(icon.pixmap(QSize(16, 16), host.devicePixelRatioF()))
    logo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    header_layout.addWidget(logo)
    brand = _label('PaperDesk', 'feedbackBrand')
    brand.setWordWrap(False)
    brand.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    header_layout.addWidget(brand, 1)
    header_layout.addWidget(_close_button(dialog.reject))
    root.addWidget(header)
    body = QVBoxLayout()
    body.setContentsMargins(13, 7, 13, 9)
    body.setSpacing(8)
    root.addLayout(body)

    area = _screen(host).availableGeometry()
    scroll_detail = len(detail) > 170 or detail.count('\n') >= 9
    _message(body, title, detail, max_height=max(56, min(210, area.height() // 3)) if scroll_detail else None)
    selected = cancel

    def finish(key):
        nonlocal selected
        selected = key
        dialog.accept()

    buttons = []
    initial = None
    for key, text in options:
        button = _button(text, lambda key=key: finish(key), 'primary' if key == default and key != cancel else None)
        buttons.append(button)
        if key == default:
            initial = button
    width = min(442, area.width() - 20, max(265, host.window().width()))
    horizontal = sum(button.sizeHint().width() for button in buttons) + 8 * (len(buttons) - 1) <= width - 50
    actions = QHBoxLayout() if horizontal else QVBoxLayout()
    if horizontal:
        actions.addStretch(1)
    for button in buttons:
        actions.addWidget(button)
    body.addLayout(actions)
    dialog.setFixedWidth(width)
    # Measure wrapped labels at their final width. adjustSize() can use a
    # much narrower provisional width and distribute spare rows to the header.
    dialog.ensurePolished()
    root.activate()
    dialog.resize(width, root.totalHeightForWidth(width))
    _place(dialog, host.window().frameGeometry().center() - dialog.rect().center(), area)
    initial.setDefault(True)
    initial.setFocus()
    dialog.exec()
    dialog.deleteLater()
    return selected
