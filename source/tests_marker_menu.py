"""Exercise the ribbon marker submenu without opening a document."""
import os
from pathlib import Path
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtGui import QFontDatabase, QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ribbon_controls import RibbonButton, attach_marker_menu


QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)
if not QFontDatabase.families():
    font = Path('C:/Windows/Fonts/msyh.ttc')
    if font.is_file():
        QFontDatabase.addApplicationFont(str(font))


class MarkerMenuTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.accepted = True
        self.host = QWidget()
        self.host.resize(490, 320)
        self.host.setObjectName('markerTestHost')
        self.host.setStyleSheet('QWidget#markerTestHost { background:#dae4ec; }')
        layout = QVBoxLayout(self.host)
        commands = QHBoxLayout()
        self.button = RibbonButton('marker', lambda: self.events.append('main'))
        attach_marker_menu(self.button, self.choose)
        self.neighbour = QPushButton('相邻按钮')
        self.neighbour.clicked.connect(lambda: self.events.append('other'))
        commands.addWidget(self.button)
        commands.addWidget(self.neighbour)
        commands.addStretch()
        layout.addLayout(commands)
        layout.addStretch()
        self.controller = self.button.marker_menu
        self.menu = self.controller.menu
        self.host.show()
        self.host.activateWindow()
        APP.processEvents()

    def tearDown(self):
        self.host.close()
        self.host.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def choose(self, shape):
        self.events.append(shape)
        return self.accepted

    def move(self, widget):
        target = widget.mapTo(self.host, widget.rect().center())
        QTest.mouseMove(self.host.windowHandle(), target)
        APP.processEvents()

    def click(self, widget):
        target = widget.mapTo(self.host, widget.rect().center())
        QTest.mouseClick(self.host.windowHandle(), Qt.MouseButton.LeftButton, pos=target)

    def wait_for(self, predicate):
        for _ in range(50):
            if predicate():
                return
            QTest.qWait(10)
        self.assertTrue(predicate())

    def open_hover(self):
        self.move(self.neighbour)
        self.move(self.button)
        self.wait_for(self.menu.isVisible)

    def open_keyboard(self):
        self.button.setFocus()
        QTest.keyClick(self.button, Qt.Key.Key_Down)
        self.assertTrue(self.menu.isVisible())

    def menu_pixel(self, image, x, y):
        point = self.menu.pos() + QPoint(x, y)
        ratio = image.devicePixelRatio()
        return image.pixelColor(round(point.x() * ratio), round(point.y() * ratio))

    def test_hover_gap_and_mouse_select_each_shape(self):
        for index, shape in enumerate(('free', 'line', 'rect')):
            with self.subTest(shape=shape):
                self.open_hover()
                row = self.controller.rows[index]
                image = self.host.grab().toImage()
                self.assertEqual(self.menu_pixel(image, 0, 0).name(), '#dae4ec')
                width = self.menu.width()
                for y in (3, self.menu.height() - 4):
                    strip = {self.menu_pixel(image, x, y).name() for x in range(12, width - 12)}
                    self.assertEqual(strip, {'#faf9f6'})
                QTest.mouseMove(self.host.windowHandle(), self.menu.pos() + QPoint(18, -1))
                QTest.qWait(45)
                self.move(row)
                QTest.qWait(230)
                self.assertTrue(self.menu.isVisible())
                self.assertEqual(self.events, list(('free', 'line', 'rect')[:index]))
                self.click(row)
                self.assertFalse(self.menu.isVisible())
                self.assertTrue(row.isChecked())
        self.assertEqual(self.events, ['free', 'line', 'rect'])

    def test_primary_and_outside_click_are_each_delivered_once(self):
        self.open_hover()
        self.click(self.button)
        self.assertFalse(self.menu.isVisible())
        self.assertEqual(self.events, ['main'])
        self.open_hover()
        self.click(self.neighbour)
        self.assertFalse(self.menu.isVisible())
        self.assertEqual(self.events, ['main', 'other'])

    def test_keyboard_navigation_escape_and_rejected_shape(self):
        self.open_keyboard()
        free, line, rect = self.controller.rows
        self.assertIs(APP.focusWidget(), free)
        ring = free.grab().toImage()
        middle = ring.width() // 2
        self.assertIn('#53625c', {ring.pixelColor(middle, y).name() for y in range(3)})
        QTest.keyClick(free, Qt.Key.Key_Down)
        self.assertIs(APP.focusWidget(), line)
        QTest.keyClick(line, Qt.Key.Key_Return)
        self.assertEqual(self.events, ['line'])
        self.assertIs(APP.focusWidget(), self.button)
        self.open_keyboard()
        self.assertIs(APP.focusWidget(), line)
        QTest.keyClick(line, Qt.Key.Key_Down)
        self.assertIs(APP.focusWidget(), rect)
        self.accepted = False
        QTest.keyClick(rect, Qt.Key.Key_Return)
        self.assertEqual(self.events, ['line', 'rect'])
        self.assertTrue(line.isChecked())
        self.assertFalse(rect.isChecked())
        self.open_keyboard()
        QTest.keyClick(line, Qt.Key.Key_Escape)
        self.assertFalse(self.menu.isVisible())
        self.assertIs(APP.focusWidget(), self.button)
        self.assertEqual(self.events, ['line', 'rect'])

    def test_leaving_disabling_or_hiding_cancels_menu(self):
        self.open_hover()
        self.move(self.neighbour)
        self.wait_for(lambda: not self.menu.isVisible())
        self.open_hover()
        self.button.setDisabled(True)
        self.assertFalse(self.menu.isVisible())
        self.move(self.neighbour)
        self.move(self.button)
        QTest.qWait(250)
        self.assertFalse(self.menu.isVisible())
        self.button.setEnabled(True)
        self.open_hover()
        self.button.hide()
        self.assertFalse(self.menu.isVisible())
        self.assertEqual(self.events, [])

    def test_pointing_over_button_during_drag_does_not_open(self):
        start = self.neighbour.mapTo(self.host, self.neighbour.rect().center())
        end = self.button.mapTo(self.host, self.button.rect().center())
        handle = self.host.windowHandle()
        QTest.mousePress(handle, Qt.MouseButton.LeftButton, pos=start)
        try:
            QTest.mouseMove(handle, end)
            QTest.qWait(260)
            self.assertFalse(self.menu.isVisible())
        finally:
            QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=end)
        self.assertEqual(self.events, [])
