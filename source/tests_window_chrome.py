"""Behavior tests; native tests address only this process's hidden test HWND.

Run with QT_QPA_PLATFORM=windows for real Win32 messages. No keyboard/mouse
injection, foreground-window changes, user documents, or external services.
"""
import ctypes
from ctypes import wintypes
import math
import sys
from types import SimpleNamespace
import unittest

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QVBoxLayout, QWidget

from window_chrome import (WindowChrome, _MINMAXINFO, _MONITORINFO, _MSG, place_startup_window,
                           WM_GETMINMAXINFO, WM_NCCALCSIZE, WM_NCHITTEST, HTCAPTION, HTCLIENT, HTLEFT, HTRIGHT, HTTOP,
                           HTBOTTOM, HTTOPLEFT, HTTOPRIGHT, HTBOTTOMLEFT, HTBOTTOMRIGHT)


APP = QApplication.instance() or QApplication([])


class ProtectedWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        self.resize(800,500)
        self.setMinimumSize(400,250)
        self.allow_close = False
        self.close_attempts = 0
        root = QWidget(); layout = QVBoxLayout(root)
        layout.setContentsMargins(0,0,0,0)
        self.header = QWidget(); self.header.setStyleSheet('background:#213967;color:white')
        h = QHBoxLayout(self.header); h.setContentsMargins(16,0,0,0)
        self.title = QLabel('PaperDesk test')
        self.title.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        h.addWidget(self.title); h.addStretch()
        self.header_input = QLineEdit('Interactive header control')
        self.header_input.setFixedWidth(180); h.addWidget(self.header_input)
        self.chrome = WindowChrome(self,self.header); h.addWidget(self.chrome.controls)
        layout.addWidget(self.header)
        self.draft = QLineEdit('Unsubmitted PDF edit')
        layout.addWidget(self.draft); layout.addStretch()
        self.setCentralWidget(root)

    def nativeEvent(self, event_type, message):
        chrome = getattr(self,'chrome',None)
        if chrome:
            handled,result = chrome.native_event(event_type,message)
            if handled: return handled,result
        return super().nativeEvent(event_type,message)

    def closeEvent(self,event):
        self.close_attempts += 1
        if self.allow_close: event.accept()
        else: event.ignore()


class ChromeTests(unittest.TestCase):
    def setUp(self):
        self.window = ProtectedWindow()
        self.window.show(); APP.processEvents()
        self.window.draft.setFocus()

    def tearDown(self):
        self.window.allow_close = True
        self.window.hide(); self.window.close(); self.window.destroy()
        APP.processEvents()

    def test_controls_keep_draft_and_close_guard(self):
        w=self.window; text=w.draft.text()
        QTest.mouseClick(w.chrome.maximize_button,Qt.MouseButton.LeftButton)
        self.assertTrue(w.isMaximized())
        self.assertIs(w.focusWidget(),w.draft)
        self.assertEqual(w.draft.text(),text)
        self.assertEqual(w.chrome.maximize_button.accessibleName(),'还原')
        QTest.mouseClick(w.chrome.maximize_button,Qt.MouseButton.LeftButton)
        self.assertFalse(w.isMaximized())
        self.assertEqual(w.chrome.controls.height(),34)
        w.chrome.close_button.click()
        self.assertEqual(w.close_attempts,1)
        self.assertTrue(w.isVisible())
        self.assertEqual(w.draft.text(),text)
        w.allow_close=True; w.chrome.close_button.click()
        self.assertFalse(w.isVisible())

    def test_title_double_click_toggles_and_interactive_control_stays_client(self):
        w=self.window
        point=w.title.mapTo(w.header,w.title.rect().center())
        QTest.mouseDClick(w.header,Qt.MouseButton.LeftButton,pos=point)
        self.assertTrue(w.isMaximized())
        QTest.mouseDClick(w.header,Qt.MouseButton.LeftButton,pos=point)
        self.assertFalse(w.isMaximized())
        point=w.header_input.mapTo(w.header,w.header_input.rect().center())
        QTest.mouseDClick(w.header,Qt.MouseButton.LeftButton,pos=point)
        self.assertFalse(w.isMaximized())

    def native_api(self):
        if sys.platform!='win32' or APP.platformName()!='windows':
            self.skipTest('Requires Windows QPA, not an offscreen platform simulation')
        u=ctypes.WinDLL('user32',use_last_error=True)
        u.SendMessageW.argtypes=[wintypes.HWND,wintypes.UINT,ctypes.c_size_t,ctypes.c_ssize_t]
        u.SendMessageW.restype=ctypes.c_ssize_t
        u.ClientToScreen.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.POINT)]
        u.IsWindowVisible.argtypes=[wintypes.HWND];u.IsWindowVisible.restype=wintypes.BOOL
        hwnd=int(self.window.winId())
        self.assertFalse(u.IsWindowVisible(hwnd))
        return u,hwnd

    def test_native_hit_testing_edges_caption_controls_and_negative_coordinates(self):
        u,hwnd=self.native_api();w=self.window
        w.chrome._win.set_pos(hwnd,None,-500,100,0,0,0x1|0x4|0x10)
        rect=wintypes.RECT(); w.chrome._win.window_rect(hwnd,ctypes.byref(rect))
        def hit(x,y):
            param=(x&0xffff)|((y&0xffff)<<16)
            return u.SendMessageW(hwnd,WM_NCHITTEST,0,param)
        x0,x1,y0,y1=rect.left,rect.right,rect.top,rect.bottom
        mx,my=(x0+x1)//2,(y0+y1)//2
        samples=[(x0+1,y0+1,HTTOPLEFT),(x1-2,y0+1,HTTOPRIGHT),
                 (x0+1,y1-2,HTBOTTOMLEFT),(x1-2,y1-2,HTBOTTOMRIGHT),
                 (x0+1,my,HTLEFT),(x1-2,my,HTRIGHT),(mx,y0+1,HTTOP),(mx,y1-2,HTBOTTOM)]
        for x,y,expected in samples:
            with self.subTest(point=(x,y)): self.assertEqual(hit(x,y),expected)
        for widget,expected in ((w.title,HTCAPTION),(w.header_input,HTCLIENT),(w.chrome.close_button,HTCLIENT),(w.draft,HTCLIENT)):
            logical=widget.mapTo(w,widget.rect().center()); dpr=w.devicePixelRatioF()
            p=wintypes.POINT(round(logical.x()*dpr),round(logical.y()*dpr))
            u.ClientToScreen(hwnd,ctypes.byref(p))
            with self.subTest(widget=widget.objectName() or type(widget).__name__):
                self.assertEqual(hit(p.x,p.y),expected)
        self.assertFalse(u.IsWindowVisible(hwnd))

    def test_native_minmax_keeps_workarea_and_logical_minimum(self):
        u,hwnd=self.native_api();w=self.window
        limits=_MINMAXINFO()
        u.SendMessageW(hwnd,WM_GETMINMAXINFO,0,ctypes.addressof(limits))
        info=_MONITORINFO();info.cbSize=ctypes.sizeof(info)
        w.chrome._win.monitor_info(w.chrome._win.monitor(hwnd,2),ctypes.byref(info))
        work,screen=info.rcWork,info.rcMonitor
        self.assertEqual((limits.ptMaxSize.x,limits.ptMaxSize.y),(work.right-work.left,work.bottom-work.top))
        self.assertEqual((limits.ptMaxPosition.x,limits.ptMaxPosition.y),(work.left-screen.left,work.top-screen.top))
        self.assertEqual(limits.ptMinTrackSize.x,math.ceil(w.minimumWidth()*w.devicePixelRatioF()))
        self.assertEqual(limits.ptMinTrackSize.y,math.ceil(w.minimumHeight()*w.devicePixelRatioF()))

    def test_native_system_close_obeys_host_guard(self):
        u,hwnd=self.native_api();w=self.window
        # SC_CLOSE is the native command dispatched by Alt+F4 / the system menu.
        u.SendMessageW(hwnd,0x112,0xF060,0)
        APP.processEvents()  # DefWindowProc posts WM_CLOSE for SC_CLOSE.
        self.assertEqual(w.close_attempts,1)
        self.assertTrue(w.isVisible())
        self.assertEqual(w.draft.text(),'Unsubmitted PDF edit')

    def test_real_maximized_client_stays_inside_monitor_workarea(self):
        u,_=self.native_api();w=self.window
        u.GetForegroundWindow.restype=wintypes.HWND
        u.IsZoomed.argtypes=[wintypes.HWND];u.IsZoomed.restype=wintypes.BOOL
        u.GetClientRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
        foreground=u.GetForegroundWindow()
        w.hide();w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen,False)
        w.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus,True)
        w.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        hwnd=int(w.winId());w.chrome.initialize()
        dwm=ctypes.WinDLL('dwmapi')
        dwm.DwmSetWindowAttribute.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
        dwm.DwmGetWindowAttribute.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
        flag=wintypes.BOOL(True)
        # Cloak before any native ShowWindow: this HWND participates in Windows
        # state/geometry but is never rendered to the user's desktop.
        self.assertEqual(dwm.DwmSetWindowAttribute(hwnd,13,ctypes.byref(flag),ctypes.sizeof(flag)),0)
        try:
            w.show();APP.processEvents();w.chrome.maximize_button.click();APP.processEvents()
            cloak=wintypes.DWORD()
            self.assertEqual(dwm.DwmGetWindowAttribute(hwnd,14,ctypes.byref(cloak),ctypes.sizeof(cloak)),0)
            self.assertTrue(cloak.value)
            self.assertEqual(u.GetForegroundWindow(),foreground)
            self.assertTrue(u.IsZoomed(hwnd));self.assertTrue(w.isMaximized())
            origin=wintypes.POINT();client=wintypes.RECT()
            u.ClientToScreen(hwnd,ctypes.byref(origin));u.GetClientRect(hwnd,ctypes.byref(client))
            info=_MONITORINFO();info.cbSize=ctypes.sizeof(info)
            w.chrome._win.monitor_info(w.chrome._win.monitor(hwnd,2),ctypes.byref(info))
            work=info.rcWork
            self.assertEqual((origin.x,origin.y,origin.x+client.right,origin.y+client.bottom),
                             (work.left,work.top,work.right,work.bottom))
        finally:
            w.hide()

    def test_native_fullscreen_round_trip_from_normal_and_maximized(self):
        u, _ = self.native_api()
        w = self.window
        w.hide()
        w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, False)
        w.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
        w.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        hwnd = int(w.winId())
        dwm = ctypes.WinDLL('dwmapi')
        dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        cloak = wintypes.BOOL(True)
        self.assertEqual(dwm.DwmSetWindowAttribute(hwnd, 13, ctypes.byref(cloak), ctypes.sizeof(cloak)), 0)
        u.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        def client():
            r, p = wintypes.RECT(), wintypes.POINT()
            self.assertTrue(u.GetClientRect(hwnd, ctypes.byref(r)))
            self.assertTrue(u.ClientToScreen(hwnd, ctypes.byref(p)))
            return p.x, p.y, p.x + r.right, p.y + r.bottom
        try:
            w.show()
            APP.processEvents()
            original = client()
            screen = w.screen()
            info = _MONITORINFO()
            info.cbSize = ctypes.sizeof(info)
            monitor = w.chrome._win.monitor(hwnd, 2)
            self.assertTrue(w.chrome._win.monitor_info(monitor, ctypes.byref(info)))
            monitor_rect = info.rcMonitor
            full = (monitor_rect.left, monitor_rect.top, monitor_rect.right, monitor_rect.bottom)
            for maximized in (False, True):
                if maximized:
                    w.showMaximized()
                    APP.processEvents()
                previous = client()
                w.chrome.set_edit_fullscreen(True)
                APP.processEvents()
                w.chrome.set_edit_fullscreen(True)
                w.chrome.initialize()
                self.assertTrue(w.isFullScreen())
                self.assertEqual(w.chrome.maximize_button.accessibleName(), '退出全屏')
                self.assertEqual(w.screen(), screen)
                self.assertEqual(client(), full)
                hit = (full[0] & 0xffff) | ((full[1] & 0xffff) << 16)
                self.assertEqual(u.SendMessageW(hwnd, WM_NCHITTEST, 0, hit), HTCLIENT)
                if maximized:
                    w.chrome.maximize_button.click()
                else:
                    w.chrome.set_edit_fullscreen(False)
                APP.processEvents()
                w.chrome.set_edit_fullscreen(False)
                self.assertEqual(w.isMaximized(), maximized)
                self.assertEqual(client(), previous)
                self.assertEqual(w.draft.text(), 'Unsubmitted PDF edit')
                w.showNormal()
                APP.processEvents()
                self.assertEqual(client(), original)
        finally:
            w.hide()

    def test_destroy_does_not_recreate_native_window(self):
        self.window.destroy()
        APP.processEvents()
        self.assertFalse(self.window.internalWinId())
        self.assertEqual(self.window.chrome._hwnd,0)


class SimulatedSnapTests(unittest.TestCase):
    HWND = 0x1_0000_0042 if ctypes.sizeof(wintypes.HWND) == 8 else 0x42
    MONITOR_RECT = (-2560, -80, 0, 1360)
    WORK_RECT = (-2560, -40, 0, 1360)

    def setUp(self):
        self.window = ProtectedWindow()
        self.addCleanup(self.window.destroy)
        self.window.show()
        APP.processEvents()
        self.chrome = self.window.chrome
        self.chrome._hwnd = self.HWND
        self.is_zoomed = False
        self.frame_origin = (-1840, -15)
        self.dpr = self.window.devicePixelRatioF()
        self.chrome._win = SimpleNamespace(
            monitor=lambda hwnd, flags: self.HWND if hwnd == self.HWND and flags == 2 else 0,
            monitor_info=self.monitor_info,
            zoomed=lambda hwnd: self.is_zoomed,
            dpi=lambda hwnd: round(96 * self.dpr),
            metric=None,
            window_rect=self.window_rect,
            to_client=self.to_client,
        )

    def monitor_info(self, monitor, out):
        info = ctypes.cast(out, ctypes.POINTER(_MONITORINFO)).contents
        self.assertEqual(info.cbSize, ctypes.sizeof(info))
        info.rcMonitor = wintypes.RECT(*self.MONITOR_RECT)
        info.rcWork = wintypes.RECT(*self.WORK_RECT)
        return True

    def window_rect(self, hwnd, out):
        x, y = self.frame_origin
        rect = ctypes.cast(out, ctypes.POINTER(wintypes.RECT)).contents
        rect.left, rect.top = x, y
        rect.right = x + round(self.window.width() * self.dpr)
        rect.bottom = y + round(self.window.height() * self.dpr)
        return True

    def to_client(self, hwnd, out):
        point = ctypes.cast(out, ctypes.POINTER(wintypes.POINT)).contents
        point.x -= self.frame_origin[0]
        point.y -= self.frame_origin[1]
        return True

    def dispatch(self, message, param=0, extra=0, *, hwnd=None, event_type=b'windows_generic_MSG'):
        msg = _MSG()
        msg.hwnd = self.HWND if hwnd is None else hwnd
        msg.message, msg.wParam, msg.lParam = message, extra, param
        return self.chrome.native_event(event_type, ctypes.addressof(msg))

    def test_startup_minimum_still_fits_half_and_third_snap_zones(self):
        self.window.setMinimumSize(420, 300)
        area = QRect(12, 25, 1500, 850)
        place_startup_window(self.window, SimpleNamespace(availableGeometry=lambda: area))
        self.assertEqual((self.window.minimumWidth(), self.window.minimumHeight()), (420, 300))
        width, height = self.window.width(), self.window.height()
        self.assertEqual(width * 9, height * 16)
        self.assertTrue(area.contains(self.window.geometry()))

        limits = _MINMAXINFO()
        limits.ptMaxTrackSize = wintypes.POINT(2816, 1760)
        self.assertEqual(self.dispatch(WM_GETMINMAXINFO, ctypes.addressof(limits)), (True, 0))
        self.assertEqual((limits.ptMinTrackSize.x, limits.ptMinTrackSize.y),
                         (math.ceil(420 * self.dpr), math.ceil(300 * self.dpr)))
        self.assertEqual((limits.ptMaxTrackSize.x, limits.ptMaxTrackSize.y), (2816, 1760))
        self.assertEqual((limits.ptMaxPosition.x, limits.ptMaxPosition.y), (0, 40))
        self.assertEqual((limits.ptMaxSize.x, limits.ptMaxSize.y), (2560, 1400))
        for columns in (2, 3):
            with self.subTest(columns=columns):
                self.assertLessEqual(limits.ptMinTrackSize.x, 2560 // columns)
        self.assertLessEqual(limits.ptMinTrackSize.y, 1400 // 2)

    def test_snap_or_restore_during_maximized_transition_keeps_system_rectangle(self):
        self.is_zoomed = True
        left, top, right, bottom = self.WORK_RECT
        snap_pane = (left - 8, top - 8, left + 850, bottom + 8)
        restored = (left + 70, top - 18, left + 880, top + 540)
        cases = (
            ((left - 8, top - 8, right + 8, bottom + 8), self.WORK_RECT),
            (snap_pane, snap_pane),
            (restored, restored),
        )
        for proposed, expected in cases:
            with self.subTest(proposed=proposed):
                rect = wintypes.RECT(*proposed)
                self.assertEqual(self.dispatch(WM_NCCALCSIZE, ctypes.addressof(rect), extra=1), (True, 0))
                self.assertEqual((rect.left, rect.top, rect.right, rect.bottom), expected)

    def test_tracks_round_inward_at_qt_device_scale_and_fullscreen_defers(self):
        self.window.setMinimumSize(421, 301)
        self.window.setMaximumSize(1401, 1051)
        limits = _MINMAXINFO()
        address = ctypes.addressof(limits)
        self.assertEqual(self.dispatch(WM_GETMINMAXINFO, address), (True, 0))
        self.assertEqual((limits.ptMinTrackSize.x, limits.ptMinTrackSize.y),
                         tuple(math.ceil(value * self.dpr) for value in (421, 301)))
        self.assertEqual((limits.ptMaxTrackSize.x, limits.ptMaxTrackSize.y),
                         tuple(math.floor(value * self.dpr) for value in (1401, 1051)))

        self.chrome._fullscreen_transition = True
        self.assertEqual(self.dispatch(WM_GETMINMAXINFO, address), (False, 0))
        self.is_zoomed = True
        rect = wintypes.RECT(*self.MONITOR_RECT)
        self.assertEqual(self.dispatch(WM_NCCALCSIZE, ctypes.addressof(rect)), (True, 0))
        self.assertEqual((rect.left, rect.top, rect.right, rect.bottom), self.MONITOR_RECT)

    def test_native_caption_routes_title_but_leaves_system_move_messages_unhandled(self):
        for zoomed in (False, True):
            self.is_zoomed = zoomed
            for widget, expected in ((self.window.title, HTCAPTION),
                                     (self.window.header_input, HTCLIENT),
                                     (self.chrome.maximize_button, HTCLIENT)):
                logical = widget.mapTo(self.window, widget.rect().center())
                x = self.frame_origin[0] + round(logical.x() * self.dpr)
                y = self.frame_origin[1] + round(logical.y() * self.dpr)
                point = (x & 0xffff) | ((y & 0xffff) << 16)
                with self.subTest(widget=type(widget).__name__, zoomed=zoomed):
                    self.assertEqual(self.dispatch(WM_NCHITTEST, point), (True, expected))
        for message in (0xA1, 0xA3, 0x112, 0x216, 0x46, 0x02E0):
            # Caption press/double-click, system command, moving, position and DPI changes.
            self.assertEqual(self.dispatch(message), (False, 0))
        self.assertEqual(self.dispatch(WM_NCHITTEST, hwnd=self.HWND - 1), (False, 0))
        self.assertEqual(self.dispatch(WM_NCHITTEST, event_type=b'not-a-windows-message'), (False, 0))


if __name__=='__main__': unittest.main()
