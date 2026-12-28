"""PaperDesk's blue title strip, with Windows-managed moving and resizing.

Install before first show, add ``chrome.controls`` to the header layout, and
delegate MainWindow.nativeEvent to ``chrome.native_event`` before super().
No document, focus, preview, or closeEvent logic belongs in this module.
"""
from __future__ import annotations

import ctypes
import math
import sys
from ctypes import wintypes

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QWidget

from branding import CLOSE_HOVER_COLOR


WM_NCCALCSIZE, WM_NCHITTEST, WM_GETMINMAXINFO = 0x83, 0x84, 0x24
HTCLIENT, HTCAPTION = 1, 2
HTLEFT, HTRIGHT, HTTOP, HTTOPLEFT, HTTOPRIGHT = 10, 11, 12, 13, 14
HTBOTTOM, HTBOTTOMLEFT, HTBOTTOMRIGHT = 15, 16, 17


def startup_geometry(available):
    """16:9 logical-pixel window with room for the taskbar and desktop edges."""
    unit = max(1, min(90, int(available.width() * .9) // 16,
                      int(available.height() * .9) // 9))
    width, height = unit * 16, unit * 9
    return QRect(available.x() + (available.width() - width) // 2,
                 available.y() + (available.height() - height) // 2, width, height)


def place_startup_window(window, screen):
    geometry = startup_geometry(screen.availableGeometry())
    window.setMinimumSize(window.minimumSize().boundedTo(geometry.size()))
    window.setGeometry(geometry)


class _MSG(ctypes.Structure):
    _fields_ = [('hwnd', wintypes.HWND), ('message', wintypes.UINT),
                ('wParam', ctypes.c_size_t), ('lParam', ctypes.c_ssize_t),
                ('time', wintypes.DWORD), ('pt', wintypes.POINT),
                ('lPrivate', wintypes.DWORD)]


class _MINMAXINFO(ctypes.Structure):
    _fields_ = [(name, wintypes.POINT) for name in
                ('ptReserved', 'ptMaxSize', 'ptMaxPosition', 'ptMinTrackSize', 'ptMaxTrackSize')]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.DWORD), ('rcMonitor', wintypes.RECT),
                ('rcWork', wintypes.RECT), ('dwFlags', wintypes.DWORD)]


class _Windows:
    """Pointer-sized declarations: never let ctypes truncate a 64-bit HWND."""
    def __init__(self):
        self.user32 = ctypes.WinDLL('user32', use_last_error=True)
        def bind(name, args, result):
            fn = getattr(self.user32, name)
            fn.argtypes, fn.restype = args, result
            return fn
        pointer_suffix = 'PtrW' if ctypes.sizeof(ctypes.c_void_p) == 8 else 'W'
        self.get_style = bind('GetWindowLong'+pointer_suffix, [wintypes.HWND, ctypes.c_int], ctypes.c_ssize_t)
        self.set_style = bind('SetWindowLong'+pointer_suffix, [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t], ctypes.c_ssize_t)
        self.set_pos = bind('SetWindowPos', [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                           ctypes.c_int, ctypes.c_int, wintypes.UINT], wintypes.BOOL)
        self.window_rect = bind('GetWindowRect', [wintypes.HWND, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL)
        self.to_client = bind('ScreenToClient', [wintypes.HWND, ctypes.POINTER(wintypes.POINT)], wintypes.BOOL)
        self.zoomed = bind('IsZoomed', [wintypes.HWND], wintypes.BOOL)
        self.monitor = bind('MonitorFromWindow', [wintypes.HWND, wintypes.DWORD], wintypes.HANDLE)
        self.monitor_info = bind('GetMonitorInfoW', [wintypes.HANDLE, ctypes.POINTER(_MONITORINFO)], wintypes.BOOL)
        self.dpi = bind('GetDpiForWindow', [wintypes.HWND], wintypes.UINT) if hasattr(self.user32, 'GetDpiForWindow') else None
        self.metric = bind('GetSystemMetricsForDpi', [ctypes.c_int, wintypes.UINT], ctypes.c_int) if hasattr(self.user32, 'GetSystemMetricsForDpi') else None


class _CaptionButton(QAbstractButton):
    def __init__(self, action, parent):
        super().__init__(parent)
        self.action = action
        self.restored = False
        self.setFixedSize(44, 34)
        # Clicking chrome must not move focus out of a PDF editing draft.
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update_label()

    def update_label(self):
        name = {'minimize':'最小化', 'maximize':'还原' if self.restored else '最大化', 'close':'关闭'}[self.action]
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.underMouse() or self.isDown():
            color = CLOSE_HOVER_COLOR if self.action == 'close' else ('#5b6875' if self.isDown() else '#505e6b')
            painter.fillRect(self.rect(), QColor(color))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor('#ffffff'), 1.2))
        x, y = self.width()/2, self.height()/2
        if self.action == 'minimize':
            painter.drawLine(QPoint(round(x-5), round(y+2)), QPoint(round(x+5), round(y+2)))
        elif self.action == 'close':
            painter.drawLine(QPoint(round(x-4), round(y-4)), QPoint(round(x+4), round(y+4)))
            painter.drawLine(QPoint(round(x+4), round(y-4)), QPoint(round(x-4), round(y+4)))
        elif self.restored:
            painter.drawPolyline([QPoint(round(x-2),round(y-5)), QPoint(round(x+5),round(y-5)),
                                  QPoint(round(x+5),round(y+2))])
            painter.drawRect(QRectF(x-5,y-2,7,7))
        else:
            painter.drawRect(QRectF(x-5,y-5,10,10))


class WindowChrome(QObject):
    """A controller owned by the main window; native operations target only it.

    Integration::

        self.window_chrome = WindowChrome(self, self.header_bar)
        header_layout.addWidget(self.window_chrome.controls)

        def nativeEvent(self, event_type, message):
            chrome = getattr(self, 'window_chrome', None)
            if chrome:
                handled, result = chrome.native_event(event_type, message)
                if handled:
                    return handled, result
            return super().nativeEvent(event_type, message)

    Keep header_bar AND its ancestors enabled during background tasks. Disable
    the ribbon/workspace instead; window.close() must reach the host closeEvent.
    """
    def __init__(self, window, header):
        super().__init__(window)
        self.window, self.header = window, header
        self._hwnd = 0
        self._applying = False
        self._fullscreen_transition = None
        self._was_maximized = False
        self._win = _Windows() if sys.platform == 'win32' and window.screen() is not None else None
        self.window.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.controls = QWidget(header)
        self.controls.setObjectName('windowChromeControls')
        self.controls.setFixedHeight(34)
        self.controls.setStyleSheet('QWidget#windowChromeControls {background:transparent;}')
        layout = QHBoxLayout(self.controls)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        self.minimize_button = _CaptionButton('minimize', self.controls)
        self.maximize_button = _CaptionButton('maximize', self.controls)
        self.close_button = _CaptionButton('close', self.controls)
        for button in (self.minimize_button, self.maximize_button, self.close_button):
            layout.addWidget(button)
        self.minimize_button.clicked.connect(window.showMinimized)
        self.maximize_button.clicked.connect(self.toggle_maximized)
        self.close_button.clicked.connect(window.close)
        window.installEventFilter(self)
        header.installEventFilter(self)
        self._sync_state()

    def _sync_state(self):
        self.maximize_button.restored = self.window.isMaximized() or self.window.isFullScreen()
        self.maximize_button.update_label()
        if self.window.isFullScreen():
            self.maximize_button.setAccessibleName('退出全屏')
            self.maximize_button.setToolTip('退出全屏')

    def toggle_maximized(self):
        if self.window.isFullScreen():
            self.set_edit_fullscreen(False)
            return
        if self.window.isMaximized(): self.window.showNormal()
        else: self.window.showMaximized()
        self._sync_state()

    def set_edit_fullscreen(self, enabled):
        """Enter on the current monitor and return to the previous window state."""
        enabled = bool(enabled)
        if self.window.isFullScreen() == enabled:
            return
        # Windows sends geometry messages synchronously, before the QWidget
        # state-change event has necessarily announced the new state.
        self._fullscreen_transition = enabled
        try:
            if enabled:
                self._was_maximized = self.window.isMaximized()
                self.window.showFullScreen()
            elif self._was_maximized:
                self.window.showMaximized()
            else:
                self.window.showNormal()
        finally:
            self._fullscreen_transition = None
        if not enabled:
            self.initialize()

    def _fullscreen(self):
        if self._fullscreen_transition is not None:
            return self._fullscreen_transition
        return self.window.isFullScreen()

    def initialize(self):
        """Apply styles after HWND creation; no native handle exists offscreen."""
        from PySide6.QtGui import QGuiApplication
        if not self._win or QGuiApplication.platformName() != 'windows' or self._applying:
            return
        self._applying = True
        try:
            self._hwnd = int(self.window.winId())
            if self._fullscreen():
                return
            style = self._win.get_style(self._hwnd, -16)
            # Native overlapped-window behaviors (Snap, system menu, keyboard,
            # maximize animation) remain; WM_NCCALCSIZE removes their title band.
            wanted = (style & ~0x80000000) | 0x00CF0000  # ~WS_POPUP | WS_OVERLAPPEDWINDOW
            if style != wanted:
                ctypes.set_last_error(0)
                previous = self._win.set_style(self._hwnd, -16, wanted)
                if not previous and ctypes.get_last_error():
                    raise ctypes.WinError(ctypes.get_last_error())
                # FRAMECHANGED, NOMOVE, NOSIZE, NOZORDER, NOACTIVATE.
                self._win.set_pos(self._hwnd, None, 0,0,0,0, 0x20|0x2|0x1|0x4|0x10)
        finally:
            self._applying = False

    def eventFilter(self, watched, event):
        # Qt may dispatch destruction events while Python clears this QObject's
        # reference cycle. No native/frame work remains at that point.
        if not hasattr(self, 'window') or not hasattr(self, 'header'):
            return False
        if watched is self.window:
            if event.type() == QEvent.Type.Show:
                self.initialize()
            elif event.type() == QEvent.Type.WinIdChange:
                # Destruction also emits WinIdChange. Do not recreate its HWND.
                if self.window.internalWinId():
                    QTimer.singleShot(0, self, self.initialize)
                else:
                    self._hwnd = 0
            elif event.type() == QEvent.Type.WindowStateChange:
                self._sync_state()
        elif watched is self.header:
            # Windows HTCAPTION owns real mouse input. This Qt path also supports
            # platforms/test backends without native Windows messages.
            if event.type() == QEvent.Type.MouseButtonDblClick and event.button() == Qt.MouseButton.LeftButton:
                if self._draggable(event.position().toPoint()):
                    self.toggle_maximized()
                    return True
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                if self._draggable(event.position().toPoint()) and self.window.windowHandle():
                    return self.window.windowHandle().startSystemMove()
        return False

    def _draggable(self, point):
        if self._fullscreen() or self.header.isHidden(): return False
        if not self.header.rect().contains(point): return False
        child = self.header.childAt(point)
        # Static title/document labels count as empty title space. Interactive
        # widgets and caption controls keep their own Qt mouse input.
        return child is None or (isinstance(child, QLabel) and child.textInteractionFlags() == Qt.TextInteractionFlag.NoTextInteraction)

    def _hit_test(self, x, y):
        if self._fullscreen(): return HTCLIENT
        rect = wintypes.RECT()
        if not self._win.window_rect(self._hwnd, ctypes.byref(rect)): return HTCLIENT
        if not self._win.zoomed(self._hwnd):
            dpi = (self._win.dpi(self._hwnd) if self._win.dpi else 96) or 96
            border = (self._win.metric(32,dpi)+self._win.metric(92,dpi)) if self._win.metric else math.ceil(8*dpi/96)
            width_ok = self.window.minimumWidth() < self.window.maximumWidth()
            height_ok = self.window.minimumHeight() < self.window.maximumHeight()
            left = width_ok and rect.left <= x < rect.left+border
            right = width_ok and rect.right-border <= x < rect.right
            top = height_ok and rect.top <= y < rect.top+border
            bottom = height_ok and rect.bottom-border <= y < rect.bottom
            if left: return HTTOPLEFT if top else HTBOTTOMLEFT if bottom else HTLEFT
            if right: return HTTOPRIGHT if top else HTBOTTOMRIGHT if bottom else HTRIGHT
            if top: return HTTOP
            if bottom: return HTBOTTOM
        point = wintypes.POINT(x,y)
        if not self._win.to_client(self._hwnd,ctypes.byref(point)): return HTCLIENT
        dpr = self.window.devicePixelRatioF()
        logical = QPoint(math.floor(point.x/dpr),math.floor(point.y/dpr))
        local = self.header.mapFrom(self.window,logical)
        return HTCAPTION if self._draggable(local) else HTCLIENT

    def native_event(self, event_type, message):
        if not self._win or not self._hwnd or bytes(event_type) not in (b'windows_generic_MSG',b'windows_dispatcher_MSG'):
            return False, 0
        msg = _MSG.from_address(int(message))
        if msg.hwnd != self._hwnd: return False, 0
        if msg.message == WM_NCCALCSIZE:
            # A maximized WS_THICKFRAME retains invisible resize borders beyond
            # the work area. Keep the CLIENT inside rcWork, rather than exposing
            # that overscan (including the taskbar) as application content.
            if msg.lParam and self._win.zoomed(self._hwnd) and not self._fullscreen():
                info = _MONITORINFO(); info.cbSize = ctypes.sizeof(info)
                monitor = self._win.monitor(self._hwnd,2)
                if monitor and self._win.monitor_info(monitor,ctypes.byref(info)):
                    # RECT is also the first member of NCCALCSIZE_PARAMS when
                    # wParam is TRUE. Do not reinterpret its WINDOWPOS pointer.
                    rect = wintypes.RECT.from_address(msg.lParam)
                    work = info.rcWork
                    # The native maximized flag can still be set while a drag
                    # proposes a restored window or a smaller Snap zone.
                    if (rect.left <= work.left and rect.top <= work.top
                            and rect.right >= work.right and rect.bottom >= work.bottom):
                        rect.left, rect.top = work.left, work.top
                        rect.right, rect.bottom = work.right, work.bottom
            # Qt frame margins follow actual client/window rectangles; layouts
            # must not subtract another title height or manually scale the view.
            return True, 0
        if msg.message == WM_NCHITTEST:
            # GET_X/Y_LPARAM signed words: monitors can have negative origins.
            x = ctypes.c_short(msg.lParam & 0xffff).value
            y = ctypes.c_short((msg.lParam >> 16) & 0xffff).value
            return True, self._hit_test(x,y)
        if msg.message == WM_GETMINMAXINFO and msg.lParam and not self._fullscreen():
            info = _MONITORINFO(); info.cbSize = ctypes.sizeof(info)
            monitor = self._win.monitor(self._hwnd,2)  # nearest, not primary screen
            if not monitor or not self._win.monitor_info(monitor,ctypes.byref(info)):
                return False, 0
            limits = _MINMAXINFO.from_address(msg.lParam)
            work, screen = info.rcWork, info.rcMonitor
            limits.ptMaxPosition.x,limits.ptMaxPosition.y = work.left-screen.left,work.top-screen.top
            limits.ptMaxSize.x,limits.ptMaxSize.y = work.right-work.left,work.bottom-work.top
            dpr = self.window.devicePixelRatioF()
            limits.ptMinTrackSize.x = math.ceil(self.window.minimumWidth()*dpr)
            limits.ptMinTrackSize.y = math.ceil(self.window.minimumHeight()*dpr)
            if self.window.maximumWidth() < 16777215:
                limits.ptMaxTrackSize.x = math.floor(self.window.maximumWidth()*dpr)
            if self.window.maximumHeight() < 16777215:
                limits.ptMaxTrackSize.y = math.floor(self.window.maximumHeight()*dpr)
            return True, 0
        return False, 0
