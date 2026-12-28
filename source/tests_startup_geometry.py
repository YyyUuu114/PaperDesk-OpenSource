import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QFont, QFontDatabase, QFontInfo, QTextLayout
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from app import MainWindow, STYLE
from startup_ui import configure_interface_font
from text_format_bar import TextFormatBar
from window_chrome import startup_geometry, place_startup_window
from tests_polish_host import HeldPreview
from tests_ai_async_ui import FakeAiProcessService


class StartupGeometryTests(unittest.TestCase):
    def test_quarter_screen_commands_and_search_remain_reachable(self):
        qt = QApplication.instance() or QApplication([])
        with patch('app.has_key', return_value=False), patch('app.RenderService', HeldPreview), \
                patch('app.AiProcessService', FakeAiProcessService):
            window = MainWindow(recovery_root=None)
            self.addCleanup(window.close)
            window.setStyleSheet(STYLE)
            place_startup_window(window, SimpleNamespace(availableGeometry=lambda: QRect(0, 0, 1707, 920)))
            self.assertEqual(window.minimumSize().toTuple(), (420, 300))
            window.show()
            qt.processEvents()
            window.resize(420, 300)
            qt.processEvents()
            self.assertEqual(window.size().toTuple(), (420, 300))
            self.assertTrue(window.ribbon.isHidden())
            QTest.mouseClick(window.ribbon_toggle, Qt.MouseButton.LeftButton)
            qt.processEvents()
            self.assertTrue(window.ribbon.isVisible())
            for index in range(window.ribbon.count()):
                window.ribbon.setCurrentIndex(index)
                qt.processEvents()
                scroll = window.ribbon.currentWidget()
                self.assertEqual(scroll.verticalScrollBar().maximum(), 0)
                scroll.horizontalScrollBar().setValue(scroll.horizontalScrollBar().maximum())
                self.assertLessEqual(scroll.widget().geometry().right(), scroll.viewport().rect().right())
            QTest.keyClick(window, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
            qt.processEvents()
            self.assertTrue(window.search.hasFocus())
            self.assertTrue(window.search.visibleRegion().contains(window.search.rect().center()))
            QTest.mouseClick(window.ribbon_toggle, Qt.MouseButton.LeftButton)
            window.resize(1280, 720)
            qt.processEvents()
            self.assertTrue(window.ribbon.isVisible())
            self.assertEqual(window.action_scroll.horizontalScrollBar().maximum(), 0)

    def test_ui_font_uses_installed_priority_and_keeps_math_fallback(self):
        qt = QApplication.instance() or QApplication([])
        previous = qt.font()
        restore_fonts = []
        if os.name == 'nt':
            from pathlib import Path
            directory = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
            for path in ('NotoSansSC-VF.ttf', 'msyh.ttc', 'cambria.ttc', 'seguisym.ttf'):
                if (directory / path).is_file():
                    font_id = QFontDatabase.addApplicationFont(str(directory / path))
                    if font_id >= 0:
                        restore_fonts.append(font_id)
        try:
            configure_interface_font(qt)
            installed = QFontDatabase.families()
            expected = next((name for name in ('Noto Sans SC', 'Microsoft YaHei UI', 'Segoe UI')
                             if name in installed), None)
            if expected:
                self.assertEqual(qt.font().families()[0], expected)
                self.assertEqual(QFontInfo(qt.font()).family(), expected)
            self.assertEqual(qt.font().pixelSize(), 13)
            self.assertEqual(qt.font().weight(), QFont.Weight.Normal)
            with patch('app.has_key', return_value=False), patch('app.RenderService', HeldPreview), \
                    patch('app.AiProcessService', FakeAiProcessService):
                window = MainWindow(recovery_root=None)
                try:
                    layout = QTextLayout('汉字 𝑥𝑧∑', window.text_edit.font())
                    layout.beginLayout()
                    layout.createLine()
                    layout.endLayout()
                    runs = layout.glyphRuns()
                    if expected and 'Cambria Math' in installed:
                        self.assertTrue(all(glyph for run in runs for glyph in run.glyphIndexes()))
                        self.assertIn('Cambria Math', [run.rawFont().familyName() for run in runs])
                finally:
                    window.close()
        finally:
            qt.setFont(previous)
            for font_id in restore_fonts:
                QFontDatabase.removeApplicationFont(font_id)

    def test_formatting_button_uses_neutral_fill_and_distinct_keyboard_focus(self):
        qt = QApplication.instance() or QApplication([])
        bar = TextFormatBar(font_families=['Arial'])
        bar.show()
        bar.activateWindow()
        qt.processEvents()
        try:
            button = bar.buttons['bold']
            bar.buttons['italic'].setFocus()
            button.setChecked(True)
            rest = button.grab().toImage()
            bar.buttons['italic'].setFocus()
            QTest.keyClick(bar.buttons['italic'], Qt.Key.Key_Backtab)
            self.assertTrue(button.hasFocus())
            focused = button.grab().toImage()
            x = rest.width() // 2
            self.assertEqual(rest.pixelColor(x, round(2 * rest.devicePixelRatio())).name(), '#e1e4e0')
            top_edge = range(max(1, round(2 * focused.devicePixelRatio())))
            self.assertNotIn('#53625c', [rest.pixelColor(x, y).name() for y in top_edge])
            self.assertIn('#53625c', [focused.pixelColor(x, y).name() for y in top_edge])
        finally:
            bar.close()

    def test_real_window_fits_and_centers_at_multiple_logical_screen_sizes(self):
        qt = QApplication.instance() or QApplication([])
        qt.setStyle('Fusion')
        qt.setStyleSheet(STYLE)
        with patch('app.has_key', return_value=False), patch('app.RenderService', HeldPreview), \
                patch('app.AiProcessService', FakeAiProcessService):
            window = MainWindow(recovery_root=None)
            try:
                for area in (QRect(0, 0, 2560, 1400), QRect(0, 0, 1707, 920),
                             QRect(0, 0, 1920, 1040), QRect(0, 0, 1366, 728),
                             QRect(-1920, 40, 1280, 680)):
                    with self.subTest(screen=area.getRect()):
                        place_startup_window(window, SimpleNamespace(availableGeometry=lambda: area))
                        window.show()
                        qt.processEvents()
                        actual = window.geometry()
                        self.assertEqual(actual, startup_geometry(area))
                        self.assertEqual(actual.width() * 9, actual.height() * 16)
                        self.assertTrue(area.contains(actual))
                        self.assertLessEqual(abs(actual.center().x() - area.center().x()), 1)
                        self.assertLessEqual(abs(actual.center().y() - area.center().y()), 1)
                window.resize(1100, 650)
                qt.processEvents()
                self.assertEqual(window.size().toTuple(), (1100, 650))
            finally:
                window.close()


if __name__ == '__main__':
    unittest.main()
