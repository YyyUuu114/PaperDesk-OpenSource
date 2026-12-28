"""Full-screen editor and presentation integration with real Qt and local PDF rasters."""
from contextlib import ExitStack, contextmanager
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton
from shiboken6 import isValid

import app
from window_chrome import _MONITORINFO, place_startup_window


QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)
QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'presentation_integration' / 'QA'
NATIVE = os.name == 'nt' and QT.platformName() == 'windows'
LEFT = Qt.MouseButton.LeftButton
KEY = Qt.Key
SHIFT = Qt.KeyboardModifier.ShiftModifier
CTRL = Qt.KeyboardModifier.ControlModifier


def wait_for(predicate, label):
    deadline = monotonic() + 12
    while not predicate() and monotonic() < deadline:
        QTest.qWait(15)
    if not predicate():
        raise AssertionError(f'Timed out waiting for {label}')


def create_pdf(path):
    with fitz.open() as doc:
        rows = [(600, 400, 0, (1., .6, .2)), (550, 420, 90, (.2, .7, .2)),
                (360, 640, 0, (.2, .4, .9)), (600, 400, 0, (.9, .2, .3))]
        for i, (width, height, rotation, color) in enumerate(rows):
            page = doc.new_page(width=width, height=height)
            page.draw_rect(fitz.Rect(width*.35, height*.35, width*.65, height*.65), fill=color, color=color)
            page.insert_text((45, 75), f'Presentation fixture page {i+1}', fontsize=18)
            if rotation:
                page.set_cropbox(fitz.Rect(15, 20, width - 25, height - 20))
                page.set_rotation(rotation)
        doc.save(path)


class IntegrationFixture(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        self.files = tempfile.TemporaryDirectory(dir=QA, prefix='presentation-')
        self.addCleanup(self.files.cleanup)
        self.temp = Path(self.files.name)
        self.enterContext(patch('tempfile.tempdir', str(self.temp)))
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.enterContext(patch('credential_store._get_api', side_effect=AssertionError('Unexpected credential access')))
        self.enterContext(patch.object(app.MainWindow, '_request_local_ocr_warmup'))
        self.source = self.temp / 'pages.pdf'
        create_pdf(self.source)
        self.source_hash = hashlib.sha256(self.source.read_bytes()).digest()
        self.window = app.MainWindow()
        self.addCleanup(self.close_windows)
        self.errors = []
        self.window.error = lambda error: self.errors.append(str(error))
        place_startup_window(self.window, self.window.screen())

    def show_source(self):
        self.window.show()
        if not NATIVE:
            self.window.activateWindow()
        self.window.open_file(str(self.source))
        self.wait_preview()

    def close_windows(self):
        h = self.window
        try:
            view = getattr(h, '_presentation', None)
            if view is not None and isValid(view):
                view.close()
            if h.view.has_inline:
                h.cancel_inline()
            h._update_close_approved = True
            h.close()
            if h.engine.doc is not None:
                h.engine.doc.close()
                h.engine.doc = None
            h.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        finally:
            self.assertFalse(self.errors, self.errors)

    def wait_preview(self):
        view = self.window.view
        wait_for(lambda: view.render_count > 0 and not view.render_busy and not view.page_transition_pending,
                 'editor preview')

    def go(self, index):
        self.window.pages.setCurrentRow(index)
        wait_for(lambda: self.window.index == index, f'editor page {index+1}')
        self.wait_preview()

    def assert_source_untouched(self):
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).digest(), self.source_hash)

    def assert_in_memory(self, document, revision, dirty=False):
        self.assertIs(self.window.engine.doc, document)
        self.assertEqual(self.window.engine.revision, revision)
        self.assertEqual(self.window.engine.dirty, dirty)
        self.assert_source_untouched()

    def shot(self, name, widget=None):
        if os.environ.get('PAPERDESK_PD186_CAPTURE'):
            widget = self.window if widget is None else widget
            QTest.qWait(45)
            pixels = widget.grab()
            path = QA / f'{QT.platformName()}-{pixels.devicePixelRatio():g}-{name}.png'
            self.assertTrue(pixels.save(str(path)), str(path))
            print(f'SCREEN {path.name} logical={widget.width()}x{widget.height()} '
                  f'pixels={pixels.width()}x{pixels.height()} dpi={widget.logicalDpiX()}')


@unittest.skipIf(NATIVE, 'Qt shortcut dispatch is exercised with the offscreen backend')
class FullscreenAndPresentationTests(IntegrationFixture):
    def setUp(self):
        super().setUp()
        self.show_source()

    def start(self, key=KEY.Key_F5, modifier=Qt.KeyboardModifier.NoModifier, widget=None):
        h = self.window
        QTest.keyClick(widget or h.view, key, modifier)
        wait_for(lambda: h._presentation is not None and h._presentation.isVisible(), 'presentation window')
        self.assertTrue(h._presentation.isFullScreen())
        self.assertIs(h._presentation.parentWidget(), h)
        return h._presentation

    def stop(self, slide):
        QTest.keyClick(slide, KEY.Key_Escape)
        wait_for(lambda: self.window._presentation is None, 'presentation close')
        self.assertTrue(self.window.isVisible())

    def ready_slide(self, slide, index):
        wait_for(lambda: slide.page_index == index and slide._image is not None, f'presented page {index+1}')

    def inline_draft(self):
        h = self.window
        h.start_inline({'kind':'newtext', 'rect':(45, 108, 275, 168), 'text':''})
        self.assertTrue(h.view.has_inline)
        editor = h.view.inline_editor
        editor.setPlainText('Unsubmitted local draft')
        editor.selectAll()
        editor.setFocus()
        return editor

    def test_workspace_f11_escape_restores_normal_size_and_edit_controls(self):
        h = self.window
        original = h.geometry()
        document, revision = h.engine.doc, h.engine.revision
        self.assertEqual(h.index, 0)
        self.shot('01-normal-before')
        QTest.keyClick(h.view, KEY.Key_F11)
        wait_for(h.isFullScreen, 'editor full screen')
        self.assertTrue(h.ribbon.isVisible())
        self.assertTrue(h.view.isVisible())
        self.shot('02-editor-fullscreen')
        entered_page = h.index
        QTest.keyClick(h.view, KEY.Key_Escape)
        wait_for(lambda: not h.isFullScreen(), 'Esc restores editor')
        self.assertFalse(h.isMaximized())
        wait_for(lambda: h.geometry() == original, 'original editor geometry')
        self.shot('03-normal-restored')
        self.assertEqual((entered_page, h.index, h.pages.currentRow()), (0, 0, 0),
                         'A fullscreen resize must not advance the reading position')
        self.assert_in_memory(document, revision)

    def test_workspace_fullscreen_from_maximized_keeps_inline_draft(self):
        h = self.window
        QTest.mouseClick(h.window_chrome.maximize_button, LEFT)
        wait_for(h.isMaximized, 'maximized editor')
        editor = self.inline_draft()
        document, revision = h.engine.doc, h.engine.revision
        QTest.keyClick(editor, KEY.Key_F11)
        wait_for(h.isFullScreen, 'fullscreen with inline draft')
        self.assertIs(h.view.inline_editor, editor)
        self.assertEqual(editor.textCursor().selectedText(), 'Unsubmitted local draft')
        QTest.keyClick(editor, KEY.Key_F11)
        wait_for(lambda: h.isMaximized() and not h.isFullScreen(), 'F11 restores maximized state')
        self.assertIs(h.view.inline_editor, editor)
        self.assertEqual(editor.textCursor().selectedText(), 'Unsubmitted local draft')
        self.assert_in_memory(document, revision)
        QTest.keyClick(editor, KEY.Key_F11)
        wait_for(h.isFullScreen, 'fullscreen re-entry with inline draft')
        QTest.keyClick(editor, KEY.Key_Escape)
        wait_for(lambda: h.isMaximized() and not h.isFullScreen(), 'Esc restores maximized state')
        self.assertIs(h.view.inline_editor, editor)
        self.assertEqual(editor.textCursor().selectedText(), 'Unsubmitted local draft')
        self.assert_in_memory(document, revision)

    def test_zoomed_workspace_round_trip_preserves_reading_anchor(self):
        h = self.window
        view = h.view
        self.assertTrue(view.continuous.enabled)
        view.zoom(2.4 / view.transform().m11())
        view.centerOn(330,175)
        QTest.qWait(40)
        page, revision = h.index, h.engine.revision
        original_scale, original_geometry = view.transform().m11(), h.geometry()
        anchor = view.mapToScene(view.viewport().rect().center())
        for full in (True, False):
            QTest.keyClick(view, KEY.Key_F11)
            wait_for(lambda: h.isFullScreen() == full, 'zoomed fullscreen toggle')
            QTest.qWait(45)
            self.assertEqual(h.index, page)
            self.assertAlmostEqual(view.transform().m11(), original_scale)
        wait_for(lambda: h.geometry() == original_geometry, 'zoomed editor geometry')
        restored = view.mapToScene(view.viewport().rect().center())
        self.assertAlmostEqual(restored.x(), anchor.x(), delta=2)
        self.assertAlmostEqual(restored.y(), anchor.y(), delta=2)
        self.assertEqual(h.engine.revision, revision)
        self.assertFalse(h.engine.dirty)
        self.assert_source_untouched()

    def test_current_page_keyboard_mouse_bounds_and_last_page_restore(self):
        self.go(1)
        h = self.window
        document, revision = h.engine.doc, h.engine.revision
        slide = self.start(modifier=SHIFT)
        self.ready_slide(slide, 1)
        self.assertEqual((slide._image.width() > slide._image.height()), False,
                         'The cropped, rotated fixture page should rasterize in portrait')
        self.shot('04-presentation-current-page', slide)
        QTest.keyClick(slide, KEY.Key_Home)
        self.ready_slide(slide, 0)
        QTest.keyClick(slide, KEY.Key_Left)
        self.assertEqual(slide.page_index, 0)
        QTest.mouseClick(slide, LEFT, pos=QPoint(10,10))
        self.ready_slide(slide, 1)
        QTest.keyClick(slide, KEY.Key_End)
        QTest.keyClick(slide, KEY.Key_Right)
        self.ready_slide(slide, 3)
        QTest.mouseClick(slide, Qt.MouseButton.RightButton, pos=QPoint(10,10))
        self.ready_slide(slide, 2)
        self.shot('05-presentation-last-shown', slide)
        self.assertEqual(h.index, 1)
        self.stop(slide)
        wait_for(lambda: h.index == 2 and h.pages.currentRow() == 2, 'restore last presented page')
        self.assertFalse(h.isFullScreen())
        self.assert_in_memory(document, revision)

    def test_f5_starts_at_first_and_returns_to_fullscreen_workspace(self):
        self.go(2)
        h = self.window
        QTest.keyClick(h.view, KEY.Key_F11)
        wait_for(h.isFullScreen, 'fullscreen before slideshow')
        original_state = h.windowState()
        slide = self.start()
        self.ready_slide(slide, 0)
        self.stop(slide)
        wait_for(lambda: h.index == 0, 'homepage restored after F5')
        self.assertEqual(h.windowState(), original_state)
        self.assert_source_untouched()

    def test_view_tab_menu_commands_and_dirty_snapshot_preserve_local_edits(self):
        self.go(1)
        h = self.window
        h.engine.add_note(1, (40,150), 'In-memory local annotation')
        h.refresh(preserve_view=True)
        self.wait_preview()
        document, revision = h.engine.doc, h.engine.revision
        page=h.engine.doc[1]
        annotation=next(page.annots())
        sample=(annotation.rect.tl+annotation.rect.br)/2 * page.rotation_matrix
        tab = next(i for i in range(h.ribbon.count()) if h.ribbon.tabText(i) == '视图与放映')
        h.ribbon.setCurrentIndex(tab)
        for name in ('view_fullscreen', 'present_first', 'present_current'):
            command = h.ribbon.currentWidget().findChild(QToolButton, 'ribbon_' + name)
            self.assertIsNotNone(command, name)
            self.assertTrue(command.isVisible())
        QTest.mouseClick(command,LEFT)
        wait_for(lambda: h._presentation is not None, 'present current from ribbon')
        slide = h._presentation
        self.ready_slide(slide, 1)
        rendered=slide._image.toImage()
        color=rendered.pixelColor(int(sample.x/page.rect.width*rendered.width()),
                                   int(sample.y/page.rect.height*rendered.height()))
        self.assertLess(color.blue(), 230, 'The in-memory annotation must be rendered in the slideshow')
        self.assertEqual(annotation.info['content'], 'In-memory local annotation')
        self.stop(slide)
        self.assert_in_memory(document, revision, dirty=True)

    def test_uncommitted_inline_draft_survives_and_only_explicit_save_writes(self):
        h = self.window
        editor = self.inline_draft()
        document, revision = h.engine.doc, h.engine.revision
        slide = self.start(modifier=SHIFT, widget=editor)
        QTest.keyClick(slide, KEY.Key_End)
        self.ready_slide(slide, 3)
        self.stop(slide)
        self.assertEqual(h.index, 0)
        self.assertIs(h.view.inline_editor, editor)
        self.assertEqual(editor.toPlainText(), 'Unsubmitted local draft')
        self.assert_in_memory(document, revision)
        h.activateWindow()
        editor.setFocus()
        QTest.qWait(35)
        QTest.keyClick(editor, KEY.Key_S, CTRL)
        wait_for(lambda: not h.view.has_inline and not h.engine.dirty
                 and h.engine.revision > revision, 'explicit Ctrl+S')
        with fitz.open(self.source) as saved:
            self.assertIn('Unsubmitted local draft', saved[0].get_text())
            self.assertNotIn('Unsubmitted local draft', saved[-1].get_text())

    def test_sidebar_draft_does_not_follow_the_presented_page(self):
        h = self.window
        self.go(1)
        h.mark_selection({'kind':'newtext', 'text':'', 'rect':(45,108,255,156), 'label':'Fixture'})
        h.text_edit.setPlainText('Sidebar draft')
        document, revision = h.engine.doc, h.engine.revision
        slide = self.start(modifier=SHIFT, widget=h.text_edit)
        QTest.keyClick(slide, KEY.Key_End)
        self.ready_slide(slide, 3)
        self.stop(slide)
        self.assertEqual(h.index, 1)
        self.assertEqual(h.text_edit.toPlainText(), 'Sidebar draft')
        self.assert_in_memory(document, revision)


def native_rect(rect):
    return rect.left, rect.top, rect.right, rect.bottom


@contextmanager
def cloaked(window):
    """Show the process's native window for geometry while DWM keeps it off desktop."""
    window.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus,True)
    window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    hwnd = int(window.winId())
    dwm = ctypes.WinDLL('dwmapi')
    dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
    dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
    flag = wintypes.BOOL(True)
    if dwm.DwmSetWindowAttribute(hwnd,13,ctypes.byref(flag),ctypes.sizeof(flag)) != 0:
        raise AssertionError('Failed to cloak the test HWND before show')
    try:
        yield hwnd, dwm
    finally:
        if isValid(window):
            window.hide()


@unittest.skipUnless(NATIVE, 'Requires the real Windows Qt backend')
class NativeFullscreenTests(IntegrationFixture):
    def test_native_client_covers_monitor_then_restores_work_area_and_normal(self):
        h = self.window
        user = ctypes.WinDLL('user32')
        user.GetForegroundWindow.restype = wintypes.HWND
        user.GetClientRect.argtypes = [wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
        user.ClientToScreen.argtypes = [wintypes.HWND,ctypes.POINTER(wintypes.POINT)]
        user.IsZoomed.argtypes = [wintypes.HWND]
        foreground = user.GetForegroundWindow()
        win = h.window_chrome._win
        with cloaked(h) as (hwnd,dwm):
            self.show_source()
            info = _MONITORINFO()
            info.cbSize = ctypes.sizeof(info)
            self.assertTrue(win.monitor_info(win.monitor(hwnd,2),ctypes.byref(info)))

            def client(label):
                QTest.qWait(35)
                self.assertEqual(int(h.winId()), hwnd)
                cloak=wintypes.DWORD()
                self.assertEqual(dwm.DwmGetWindowAttribute(hwnd,14,ctypes.byref(cloak),ctypes.sizeof(cloak)),0)
                self.assertTrue(cloak.value)
                self.assertEqual(user.GetForegroundWindow(), foreground)
                origin, rect = wintypes.POINT(), wintypes.RECT()
                self.assertTrue(user.GetClientRect(hwnd,ctypes.byref(rect)))
                self.assertTrue(user.ClientToScreen(hwnd,ctypes.byref(origin)))
                bounds = (origin.x,origin.y,origin.x+rect.right,origin.y+rect.bottom)
                print(f'NATIVE {label} window_dpi={win.dpi(hwnd)} dpr={h.devicePixelRatioF():.3f} '
                      f'client={bounds} monitor={native_rect(info.rcMonitor)} work={native_rect(info.rcWork)}')
                return bounds

            initial = client('normal')
            page_before = h.index
            self.shot('07-native-normal-before')
            h.toggle_fullscreen()
            self.assertTrue(h.isFullScreen())
            self.assertEqual(client('fullscreen-from-normal'), native_rect(info.rcMonitor))
            self.shot('08-native-editor-fullscreen')
            full_page = h.index
            h.toggle_fullscreen()
            self.assertFalse(h.isFullScreen() or h.isMaximized())
            self.assertEqual(client('normal-restored'), initial)
            self.shot('09-native-normal-restored')
            restored_page = h.index
            h.window_chrome.maximize_button.click()
            self.assertTrue(user.IsZoomed(hwnd))
            self.assertEqual(client('maximized'), native_rect(info.rcWork))
            h.toggle_fullscreen()
            self.assertTrue(h.isFullScreen())
            self.assertEqual(client('fullscreen-from-maximized'), native_rect(info.rcMonitor))
            h.toggle_fullscreen()
            wait_for(lambda: h.isMaximized() and not h.isFullScreen(), 'native maximize restored')
            self.assertEqual(client('maximized-restored'), native_rect(info.rcWork))
            self.assertEqual((full_page, restored_page), (page_before, page_before))

    def test_native_presentation_uses_same_monitor_and_preserves_the_editor_state(self):
        from presentation_view import PresentationView

        h = self.window
        win = h.window_chrome._win
        foreground = win.user32.GetForegroundWindow
        foreground.restype = wintypes.HWND
        before = foreground()
        native_start = PresentationView.start
        with ExitStack() as children, cloaked(h) as (editor_hwnd, _):
            self.show_source()
            self.go(1)
            def start_cloaked(slide):
                children.enter_context(cloaked(slide))
                native_start(slide)
            with patch.object(PresentationView, 'start', start_cloaked):
                h.start_presentation()
            slide = h._presentation
            self.assertIsNotNone(slide)
            wait_for(lambda: slide._image is not None and slide.isFullScreen(), 'native slide raster')
            hwnd = int(slide.winId())
            self.assertEqual(win.monitor(hwnd,2), win.monitor(editor_hwnd,2))
            self.assertEqual(foreground(), before)
            info = _MONITORINFO()
            info.cbSize = ctypes.sizeof(info)
            self.assertTrue(win.monitor_info(win.monitor(hwnd,2),ctypes.byref(info)))
            rect = wintypes.RECT()
            self.assertTrue(win.window_rect(hwnd,ctypes.byref(rect)))
            self.assertEqual(native_rect(rect), native_rect(info.rcMonitor))
            print(f'NATIVE slide-monitor window_dpi={win.dpi(hwnd)} dpr={slide.devicePixelRatioF():.3f} '
                  f'window={native_rect(rect)} page={slide.page_index+1}')
            self.shot('06-native-presentation',slide)
            QTest.keyClick(slide, KEY.Key_Right)
            wait_for(lambda: slide.page_index == 2 and slide._image is not None, 'next native slide')
            QTest.keyClick(slide, KEY.Key_Escape)
            wait_for(lambda: h._presentation is None and h.index == 2, 'native slideshow closed')
            self.assertFalse(h.isFullScreen() or h.isMaximized())
            self.assertFalse(h.engine.dirty)
            self.assert_source_untouched()


if __name__ == '__main__':
    QT.setStyle('Fusion')
    QT.setStyleSheet(app.STYLE)
    if os.name == 'nt':
        for name in ('msyh.ttc','msyhbd.ttc','segoeui.ttf'):
            QFontDatabase.addApplicationFont(str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/name))
    unittest.main()
