"""Qt interaction tests for floating AI output. No network or credentials."""
import ctypes
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

if os.name == 'nt':
    ctypes.windll.kernel32.SetErrorMode(0x8003)

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontDatabase, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QTabWidget, QVBoxLayout, QWidget
from shiboken6 import isValid

from ai_math_view import AiMathBrowser
from ai_output_panel import AiOutputPanel


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)
if not QFontDatabase.families():
    font = Path('C:/Windows/Fonts/msyh.ttc')
    if font.is_file():
        QFontDatabase.addApplicationFont(str(font))


class PendingFormula(QObject):
    ready = Signal(int, object)
    failed = Signal(int, str)

    def __init__(self):
        super().__init__()
        self.serial = 0
        self.calls = []
        self.cancels = 0

    def render(self, draft):
        self.serial += 1
        self.calls.append(draft)
        return self.serial

    def resolve(self):
        svg = (b'<svg xmlns="http://www.w3.org/2000/svg" width="400" height="24">'
               b'<path d="M2 2L32 22M32 2L2 22M45 10H400" fill="none" stroke="#263247"/>'
               b'</svg>')
        self.ready.emit(self.serial, SimpleNamespace(svg_bytes=svg, width=400, height=24))

    def cancel(self):
        self.cancels += 1

    def shutdown(self):
        self.cancel()


class AiOutputPanelTests(unittest.TestCase):
    def setUp(self):
        self.host = QWidget()
        self.host.resize(335, 400)
        self.layout = QVBoxLayout(self.host)
        self.service = PendingFormula()
        self.browser = AiMathBrowser(service=self.service)
        self.browser.setMinimumHeight(80)
        self.panel = AiOutputPanel(self.browser, self.host)
        self.layout.addWidget(self.panel, 1)
        self.other_action = QPushButton('主窗口操作', self.host)
        self.layout.addWidget(self.other_action)
        self.host.show()
        APP.processEvents()

    def tearDown(self):
        self.panel.shutdown()
        self.browser.shutdown()
        self.host.close()
        self.host.deleteLater()
        APP.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def expand(self):
        QTest.mouseClick(self.panel.expand_button, Qt.MouseButton.LeftButton)
        APP.processEvents()
        return self.browser.window()

    def long_text(self):
        return '\n'.join(f'{index:02d} 明确每一项的物理含义。 ' + '阅读计算步骤与约束条件。' * 7
                         for index in range(90))

    def test_warm_surface_remains_when_browser_moves_between_windows(self):
        for move in (lambda: None, self.expand, self.panel.attach):
            move()
            APP.processEvents()
            image = self.browser.viewport().grab().toImage()
            self.assertEqual(image.pixelColor(image.width() // 2, image.height() // 2), QColor('#faf9f6'))

    def test_corner_button_does_not_cover_text_or_scrollbars_after_resize_and_zoom(self):
        self.browser.append_message('整页解释', self.long_text())
        # Exercise both occupied scrollbar areas even when zoom makes the text
        # fit; hidden scrollbars retain stale geometry outside the viewport.
        self.browser.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        for size, zoom in ((QSize(335, 400), 0), (QSize(260, 300), 2), (QSize(520, 500), -2)):
            self.host.resize(size)
            self.browser.zoomIn(zoom)
            APP.processEvents()
            button = self.panel.expand_button.geometry()
            def bounds(widget):
                return QRect(widget.mapTo(self.panel, QPoint()), widget.size())
            self.assertTrue(bounds(self.browser).contains(button))
            for widget in (self.browser.viewport(), self.browser.verticalScrollBar(),
                           self.browser.horizontalScrollBar()):
                self.assertTrue(widget.isVisible())
                self.assertFalse(bounds(widget).intersects(button))
            scroll = self.browser.verticalScrollBar()
            scroll.setValue(scroll.maximum())
            cursor = self.browser.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.assertLessEqual(self.browser.cursorRect(cursor).bottom(), self.browser.viewport().height())

    def test_corner_tracks_scrollbar_disappearance_and_reappearance(self):
        def check():
            APP.processEvents()
            button = self.panel.expand_button.geometry()
            viewport = self.browser.viewport()
            area = QRect(viewport.mapTo(self.panel, QPoint()), viewport.size())
            self.assertFalse(area.intersects(button))
            self.assertEqual(button.right(), area.right())
            self.assertTrue(self.browser.geometry().contains(button))
            return button
        self.browser.append_message('整页解释', self.long_text())
        check()
        bar = self.browser.verticalScrollBar()
        self.assertTrue(bar.isVisible())
        button = check()
        self.assertFalse(QRect(bar.mapTo(self.panel, QPoint()), bar.size()).intersects(button))
        self.browser.clear()
        self.browser.append_message('整页解释', '短回复。')
        check()
        self.assertFalse(bar.isVisible())
        self.browser.append_message('更多解释', self.long_text())
        button = check()
        self.assertTrue(bar.isVisible())
        self.assertFalse(QRect(bar.mapTo(self.panel, QPoint()), bar.size()).intersects(button))

    def test_keyboard_expand_preserves_drag_selection_and_restores_footer(self):
        self.browser.append_message('整页解释', '选择与复制这一段文字。\n第二行内容。')
        APP.processEvents()
        viewport = self.browser.viewport()
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=QPoint(8, 10))
        QTest.mouseMove(viewport, QPoint(120, 48), 20)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=QPoint(120, 48))
        selected = self.browser.textCursor().selectedText()
        self.assertTrue(selected)
        margin = self.browser.viewportMargins().bottom()
        self.panel.expand_button.setFocus()
        QTest.keyClick(self.panel.expand_button, Qt.Key.Key_Space)
        APP.processEvents()
        self.assertTrue(self.panel._detached)
        self.assertEqual(self.browser.textCursor().selectedText(), selected)
        self.assertEqual(self.browser.viewportMargins().bottom(), margin - 30)
        QTest.keyClick(self.browser, Qt.Key.Key_Escape)
        APP.processEvents()
        self.assertFalse(self.panel._detached)
        self.assertEqual(self.browser.textCursor().selectedText(), selected)
        self.assertEqual(self.browser.viewportMargins().bottom(), margin)

    def test_modeless_window_reuses_the_browser_and_docks_on_close(self):
        clicked = []
        self.other_action.clicked.connect(lambda: clicked.append(True))
        self.browser.append_message('整页解释', '已有输出。')
        document = self.browser.document()
        dialog = self.expand()
        self.assertIsNot(dialog, self.host)
        self.assertTrue(dialog.isVisible())
        self.assertEqual(dialog.windowModality(), Qt.WindowModality.NonModal)
        self.assertTrue(self.panel._placeholder.isVisible())
        self.assertIs(self.browser.document(), document)
        self.assertIs(self.expand(), dialog)
        QTest.mouseClick(self.other_action, Qt.MouseButton.LeftButton)
        self.assertEqual(clicked, [True])
        dialog.close()
        APP.processEvents()
        self.assertFalse(dialog.isVisible())
        self.assertIs(self.browser.parentWidget(), self.panel)
        self.assertIs(self.browser.document(), document)
        self.assertEqual(self.browser.toPlainText(), '整页解释\n已有输出。')
        self.assertFalse(self.panel._placeholder.isVisible())
        self.assertTrue(self.browser.isVisible())

    def test_preserves_selected_text_and_visible_text_position_after_reflow(self):
        self.browser.append_message('整页解释', self.long_text())
        APP.processEvents()
        selection = self.browser.document().find('42 明确')
        self.browser.setTextCursor(selection)
        bar = self.browser.verticalScrollBar()
        bar.setValue(bar.maximum() * 4 // 10)
        reading_cursor = self.browser.cursorForPosition(QPoint(0, 0))
        self.assertGreater(reading_cursor.position(), 0)
        original_y = self.browser.cursorRect(reading_cursor).top()
        original_width = self.browser.viewport().width()
        dialog = self.expand()
        QTest.qWait(110)
        self.assertGreater(self.browser.viewport().width(), original_width + 100)
        self.assertEqual(self.browser.textCursor().selectedText(), '42 明确')
        self.assertLessEqual(abs(self.browser.cursorRect(reading_cursor).top() - original_y), 22)
        QTest.keyClick(self.browser, Qt.Key.Key_Escape)
        APP.processEvents()
        self.assertFalse(dialog.isVisible())
        QTest.qWait(110)
        self.assertEqual(self.browser.textCursor().selectedText(), '42 明确')
        self.assertLessEqual(abs(self.browser.cursorRect(reading_cursor).top() - original_y), 22)

    def test_bottom_stays_pinned_and_floating_scroll_becomes_sidebar_position(self):
        self.browser.append_message('整页解释', self.long_text())
        bar = self.browser.verticalScrollBar()
        bar.setValue(bar.maximum())
        dialog = self.expand()
        self.assertGreater(bar.maximum(), bar.minimum())
        self.assertEqual(bar.value(), bar.maximum())
        bar.setValue(bar.maximum() // 2)
        reading_cursor = self.browser.cursorForPosition(QPoint(0, 0))
        dialog.close()
        APP.processEvents()
        self.assertLessEqual(abs(self.browser.cursorRect(reading_cursor).top()), 25)
        self.assertLess(bar.value(), bar.maximum())

    def test_pending_reply_and_formula_keep_running_through_both_moves(self):
        self.browser.append_message('', '可复制 $x^2$。', role='user',
                                    tags=('本页', '1 个选区'), tag_targets=(None, (26, 1)))
        APP.processEvents()
        document = self.browser.document()
        self.assertEqual(len(self.service.calls), 1)
        replies = []
        timer = QTimer(self.host)
        timer.setSingleShot(True)
        def deliver_reply():
            replies.append(True)
            self.service.resolve()
            self.browser.append_message('', '新到的回复。', role='assistant')
        timer.timeout.connect(deliver_reply)
        timer.start(5000)
        dialog = self.expand()
        dialog.close()
        self.assertTrue(timer.isActive())
        self.assertFalse(replies)
        dialog = self.expand()
        timer.start(0)
        QTest.qWait(165)
        self.assertEqual(replies, [True])
        self.assertEqual(self.service.cancels, 0)
        self.assertEqual(len(self.service.calls), 1)
        self.assertEqual(len(self.browser._resources), 1)
        self.assertIn('新到的回复', self.browser.toPlainText())
        history_point = self.browser.document().begin()
        while history_point.isValid() and '\ufffc \ufffc' not in history_point.text():
            history_point = history_point.next()
        self.assertTrue(history_point.isValid())
        cursor = QTextCursor(history_point)
        cursor.setPosition(history_point.position() + 2)
        left = self.browser.cursorRect(cursor)
        cursor.setPosition(history_point.position() + 3)
        right = self.browser.cursorRect(cursor)
        picked = []
        self.browser.tagActivated.connect(lambda message, tag: picked.append((message, tag)))
        QTest.mouseClick(self.browser.viewport(), Qt.MouseButton.LeftButton,
                         pos=QPoint((left.x() + right.x()) // 2, left.center().y()))
        self.assertEqual(picked, [(26, 1)])
        self.browser.selectAll()
        self.assertIn('$x^2$', self.browser._selected_source_text())
        self.assertIn('本页 1 个选区', self.browser._selected_source_text())
        dialog.close()
        QTest.qWait(110)
        self.assertFalse(dialog.isVisible())
        self.assertIs(self.browser.document(), document)
        self.assertEqual(len(self.service.calls), 1)
        self.assertIn('$x^2$', self.browser._selected_source_text())
        self.assertIn('本页 1 个选区', self.browser._selected_source_text())

    def test_can_resize_move_and_reopen_same_window(self):
        dialog = self.expand()
        self.assertTrue(dialog.isSizeGripEnabled())
        self.assertTrue(dialog.windowFlags() & Qt.WindowType.WindowTitleHint)
        minimum = dialog.minimumSize()
        dialog.resize(1, 1)
        self.assertEqual(dialog.size(), minimum)
        dialog.resize(minimum + QSize(110, 70))
        dialog.move(dialog.pos() + QPoint(22, 18))
        APP.processEvents()
        bounds = dialog.geometry()
        dialog.close()
        self.assertIs(self.expand(), dialog)
        self.assertEqual(dialog.geometry(), bounds)
        self.assertGreaterEqual(self.browser.width(), 300)

    def test_close_when_original_tab_is_hidden_then_return_to_tab(self):
        tabs = QTabWidget(self.host)
        self.layout.insertWidget(0, tabs, 1)
        page = QWidget()
        QVBoxLayout(page).addWidget(self.panel)
        tabs.addTab(page, '整页解释')
        tabs.addTab(QWidget(), '选词释义')
        APP.processEvents()
        dialog = self.expand()
        tabs.setCurrentIndex(1)
        APP.processEvents()
        self.assertTrue(dialog.isVisible())
        dialog.close()
        APP.processEvents()
        self.assertIs(self.browser.parentWidget(), self.panel)
        self.assertFalse(self.browser.isVisible())
        tabs.setCurrentIndex(0)
        self.assertTrue(self.browser.isVisible())

    def test_shutdown_closes_and_releases_dialog_without_ending_browser_service(self):
        dialog = self.expand()
        self.browser.append_message('整页解释', '保留内容。')
        self.panel.shutdown()
        self.panel.shutdown()
        self.assertFalse(dialog.isVisible())
        self.assertIs(self.browser.parentWidget(), self.panel)
        self.assertIn('保留内容', self.browser.toPlainText())
        self.assertFalse(self.panel.expand_button.isEnabled())
        self.assertEqual(self.service.cancels, 0)
        APP.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertFalse(isValid(dialog))
        self.panel.detach()
        self.assertIs(self.browser.window(), self.host)


if __name__ == '__main__':
    unittest.main()
