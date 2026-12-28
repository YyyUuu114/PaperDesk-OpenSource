"""Qt feedback surfaces and their dismissal, focus, and routing contracts."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QAbstractAnimation, QEvent, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QHelpEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication, QDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from feedback_ui import _NoticeSymbol, _SaveSymbol, choose_modal, confirm_at, install_tooltips, notify


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.window = QMainWindow()
        self.edit = QLineEdit('当前输入')
        self.window.setCentralWidget(self.edit)
        self.window.resize(450, 300)
        self.window.show()
        APP.processEvents()

    def tearDown(self):
        for widget in QApplication.topLevelWidgets():
            if widget is not self.window and self.window.isAncestorOf(widget):
                widget.close()
        self.window.close()
        self.window.deleteLater()
        APP.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def help_event(self, widget, point):
        event = QHelpEvent(QEvent.Type.ToolTip, point, widget.mapToGlobal(point))
        APP.sendEvent(widget, event)

    def test_tooltip_preserves_text_and_window_scope(self):
        manager = install_tooltips(self.window)
        self.assertIs(manager, install_tooltips(self.window))
        self.edit.setToolTip('打开 PDF')
        self.edit.setFocus()
        self.help_event(self.edit, QPoint(10, 10))
        self.assertTrue(manager.bubble.isVisible())
        self.assertEqual(manager.bubble.text(), '打开 PDF')
        self.assertTrue(self.edit.hasFocus())
        QTest.mouseClick(self.edit, Qt.MouseButton.LeftButton)
        self.assertFalse(manager.bubble.isVisible())
        other = QLineEdit()
        other.setToolTip('另一窗口')
        self.help_event(other, QPoint(5, 5))
        self.assertFalse(manager.bubble.isVisible())

    def test_tooltip_supports_existing_item_view_tips(self):
        items = QListWidget()
        row = QListWidgetItem('01')
        row.setToolTip('第 1 页')
        items.addItem(row)
        self.window.setCentralWidget(items)
        APP.processEvents()
        manager = install_tooltips(self.window)
        item_rect = items.visualItemRect(row)
        point = item_rect.topLeft() + QPoint(item_rect.width() // 2, 5)
        self.assertIs(items.itemAt(point), row)
        self.help_event(items.viewport(), point)
        self.assertEqual(manager.bubble.text(), '第 1 页')
        self.assertTrue(manager.bubble.isVisible())

    def assert_translucent_corners(self, widget):
        image = widget.grab().toImage()
        x, y = image.width() - 1, image.height() - 1
        for point in ((0, 0), (x, 0), (0, y), (x, y)):
            self.assertEqual(image.pixelColor(*point).alpha(), 0, point)
        self.assertEqual(image.pixelColor(x // 2, y // 2).alpha(), 255)
        ratio = image.devicePixelRatio()
        self.assertEqual(image.pixelColor(x // 2, 0).alpha(), 0)
        self.assertGreater(image.pixelColor(x // 2, y - round(ratio)).alpha(), 0)
        # At least one point in the rounded shoulder mixes with the backdrop.
        side = int(9 * image.devicePixelRatio())
        self.assertTrue(any(0 < image.pixelColor(px, py).alpha() < 255
                            for px in range(side) for py in range(side)))

    def test_tooltip_and_popup_have_antialiased_transparent_corners(self):
        manager = install_tooltips(self.window)
        self.edit.setToolTip('打开 PDF')
        self.help_event(self.edit, QPoint(10, 10))
        self.assert_translucent_corners(manager.bubble)
        manager.hide()
        popup = confirm_at(self.window, self.edit, '删除对象？', '', '删除', lambda: None, danger=True)
        APP.processEvents()
        self.assert_translucent_corners(popup)
        popup.reject()

    def test_embedded_alert_and_toast_corners_reveal_their_parent(self):
        bar = self.window.statusBar()
        bar.setStyleSheet('QStatusBar {background:#354861;}')
        for level in ('toast', 'alert'):
            card = notify(self.window, '保存结果', level=level)
            APP.processEvents()
            image = bar.grab().toImage()
            ratio = image.devicePixelRatio()
            corner = card.mapTo(bar, QPoint())
            x, y = (round(value * ratio) for value in (corner.x(), corner.y()))
            w = round(card.width() * ratio)
            backdrop = image.pixelColor(x, y - 1)
            self.assertEqual(image.pixelColor(x, y), backdrop)
            self.assertEqual(image.pixelColor(x + w - 1, y), backdrop)
            self.assertNotEqual(image.pixelColor(x + w // 2, y + 3), backdrop)
            self.window._feedback_notices.dismiss(card)

    def test_toast_deduplication_timeout_and_focus(self):
        self.edit.setFocus()
        first = notify(self.window, '保存成功')
        self.assertIs(first, notify(self.window, '保存成功'))
        APP.processEvents()
        self.assertTrue(self.edit.hasFocus())
        QTest.keyClicks(self.edit, 'PDF')
        self.assertIn('PDF', self.edit.text())
        first.timer.start(10)
        QTest.qWait(60)
        self.assertTrue(self.window._feedback_notices.isHidden())

    def test_notice_rebounds_without_moving_buttons_and_can_dismiss_immediately(self):
        self.edit.setFocus()
        actions = []
        with patch('feedback_ui.motion_enabled', return_value=True):
            toast = notify(self.window, '已保存', actions=(('打开', lambda: actions.append('open')),))
            APP.processEvents()
            intro = toast.findChild(_NoticeSymbol)._intro
            button = toast.findChild(QPushButton, 'feedbackButton')
            geometry = button.geometry()
            self.assertEqual(intro.state(), QAbstractAnimation.State.Running)
            intro.setCurrentTime(20)
            self.assertIs(toast, notify(self.window, '已保存', actions=(('打开', lambda: actions.append('new')),)))
            self.assertEqual(intro.currentTime(), 20)
            intro.setCurrentTime(85)
            self.assertGreater(intro.currentValue(), 1)
            self.assertEqual(button.geometry(), geometry)
            self.assertTrue(self.edit.hasFocus())
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            self.assertEqual(actions, ['new'])
            self.assertEqual(intro.state(), QAbstractAnimation.State.Stopped)
            alert = notify(self.window, '稍后重试', level='alert')
            APP.processEvents()
            alert_intro = alert.findChild(_NoticeSymbol)._intro
            self.assertEqual(alert_intro.state(), QAbstractAnimation.State.Running)
            self.window.hide()
            self.assertEqual(alert_intro.state(), QAbstractAnimation.State.Stopped)
            APP.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            QTest.qWait(145)

    def test_notices_stay_static_with_reduced_motion(self):
        with patch('ribbon_controls._windows_animations_enabled', return_value=False), \
                patch('ribbon_controls.sys.platform', 'win32'):
            for level in ('toast', 'alert'):
                card = notify(self.window, '反馈', level=level)
                APP.processEvents()
                self.assertTrue(card.isVisible())
                self.assertEqual(card.findChild(_NoticeSymbol)._intro.state(), QAbstractAnimation.State.Stopped)

    def test_save_check_draws_locally_and_replays_without_delaying_the_action(self):
        def count_ink(symbol):
            image = symbol.grab().toImage()
            dpr = image.devicePixelRatio()
            return sum(image.pixelColor(x, y).red() >= 245
                       for x in range(round(4 * dpr), round(14 * dpr))
                       for y in range(round(4 * dpr), round(14 * dpr)))

        self.edit.setFocus()
        actions = []
        with patch('feedback_ui.motion_enabled', return_value=True):
            save = notify(self.window, '已保存', '文档.pdf', save_success=True,
                          actions=(('打开', lambda: actions.append('old')),))
            APP.processEvents()
            symbol = save.findChild(_SaveSymbol)
            stroke = symbol._stroke
            button = save.findChild(QPushButton, 'feedbackButton')
            geometry = self.edit.geometry(), save.geometry(), button.geometry()
            self.assertEqual(stroke.state(), QAbstractAnimation.State.Running)
            stroke.setCurrentTime(0)
            self.assertEqual(count_ink(symbol), 0)
            stroke.setCurrentTime(44)
            partial = count_ink(symbol)
            self.assertGreater(partial, 0)
            stroke.setCurrentTime(stroke.duration())
            complete = count_ink(symbol)
            self.assertGreater(complete, partial)
            self.assertEqual((self.edit.geometry(), save.geometry(), button.geometry()), geometry)
            self.assertTrue(self.edit.hasFocus())

            again = notify(self.window, '已保存', '文档.pdf', save_success=True,
                           actions=(('打开', lambda: actions.append('new')),))
            self.assertIs(again, save)
            self.assertEqual(stroke.state(), QAbstractAnimation.State.Running)
            self.assertEqual(stroke.currentTime(), 0)
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            self.assertEqual(actions, ['new'])
            self.assertEqual(stroke.state(), QAbstractAnimation.State.Stopped)

    def test_save_check_first_frame_is_final_with_reduced_motion(self):
        with patch('feedback_ui.motion_enabled', return_value=False):
            card = notify(self.window, '已保存', save_success=True)
            APP.processEvents()
            symbol = card.findChild(_SaveSymbol)
            self.assertEqual(symbol._stroke.state(), QAbstractAnimation.State.Stopped)
            first = symbol.grab().toImage()
        with patch('feedback_ui.motion_enabled', return_value=True):
            self.assertIs(notify(self.window, '已保存', save_success=True), card)
            symbol._stroke.setCurrentTime(symbol._stroke.duration())
            self.assertEqual(symbol.grab().toImage(), first)
        alert = notify(self.window, '保存结果', level='alert', save_success=True)
        self.assertIsNone(alert.findChild(_SaveSymbol))
        self.assertTrue(alert.findChild(_NoticeSymbol).alert)

    def test_alerts_persist_and_actions_promote_next(self):
        actions = []
        notify(self.window, '已保存 PDF')
        alert = notify(self.window, '尚未保存', '请选择位置。',
                       level='alert', actions=(('另存为', lambda: actions.append('save')),))
        notify(self.window, '另一个任务', level='alert')
        notify(self.window, '另一个任务', level='alert')
        APP.processEvents()
        self.assertFalse(alert.timer.isActive())
        self.assertIsNone(self.window._feedback_notices.toast)
        self.assertIsNone(notify(self.window, '已保存 PDF'))
        self.assertGreaterEqual(alert.width(), 220)
        save = next(button for button in alert.findChildren(QPushButton) if button.text() == '另存为')
        QTest.mouseClick(save, Qt.MouseButton.LeftButton)
        self.assertEqual(actions, ['save'])
        current = self.window._feedback_notices.alert
        self.assertEqual(current.accessibleName(), '另一个任务')
        QTest.mouseClick(current.findChild(QPushButton, 'feedbackClose'), Qt.MouseButton.LeftButton)
        self.assertTrue(self.window._feedback_notices.isHidden())

    def test_long_toast_preserves_layout_and_existing_status_controls(self):
        counter = QLabel('1 / 24')
        cancel = QPushButton('取消识别')
        bar = self.window.statusBar()
        bar.addPermanentWidget(cancel)
        bar.addPermanentWidget(counter)
        APP.processEvents()
        before = self.edit.geometry()
        detail = 'D:/' + 'long_directory_' * 30 + '/file.pdf'
        card = notify(self.window, '已保存 PDF', detail, save_success=True)
        APP.processEvents()
        summary = card.findChild(QLabel, 'feedbackDetail')
        self.assertEqual(summary.accessibleDescription(), detail)
        self.assertIn('…', summary.text())
        self.assertTrue(summary.text().endswith('file.pdf'))
        self.assertEqual(self.edit.geometry(), before)
        self.assertTrue(bar.rect().contains(cancel.geometry()))
        self.assertTrue(bar.rect().contains(counter.geometry()))
        card.timer.start(10)
        QTest.qWait(70)
        self.assertEqual(self.edit.geometry(), before)

    def test_dialog_notice_keeps_actions_and_uses_latest_duplicate_callbacks(self):
        dialog = QDialog(self.window)
        layout = QVBoxLayout(dialog)
        existing = QPushButton('关闭窗口')
        layout.addWidget(existing)
        dialog.resize(330, 250)
        dialog.show()
        calls = []
        def alert(title, result):
            return notify(dialog, title, level='alert', actions=(('重试', lambda: calls.append(result)),))
        first = alert('保存未完成', 'old')
        self.assertIs(first, alert('保存未完成', 'new'))
        alert('另一个任务', 'old queued')
        alert('另一个任务', 'new queued')
        APP.processEvents()
        self.assertFalse(existing.geometry().intersects(dialog._feedback_notices.geometry()))
        for _ in range(2):
            card = dialog._feedback_notices.alert
            retry = next(button for button in card.findChildren(QPushButton) if button.text() == '重试')
            QTest.mouseClick(retry, Qt.MouseButton.LeftButton)
        self.assertEqual(calls, ['new', 'new queued'])
        dialog.close()

    def test_narrow_modal_long_detail_wraps_and_actions_remain_visible(self):
        self.window.resize(285, 270)
        detail = ('目标文件无法写入。请在保存前确认共享目录权限。' * 20
                  + 'D:/projects/' + 'long_directory_' * 40 + '/恢复记录.pdf')
        options = [('replace', '替换所选范围并保留其他编辑'),
                   ('save', '将尚未保存的修改另存为新文件'), ('cancel', '取消')]
        observed = {}
        def inspect_dialog():
            dialog = APP.activeModalWidget()
            field = dialog.findChild(QPlainTextEdit)
            field.moveCursor(field.textCursor().MoveOperation.End)
            buttons = dialog.findChildren(QPushButton, 'feedbackButton')
            observed.update(detail=field.toPlainText(), scroll=field.verticalScrollBar().maximum(),
                            width=dialog.width(), usable=all(dialog.rect().contains(
                                QRect(button.mapTo(dialog, QPoint()), button.size())) for button in buttons),
                            rows=len({button.mapTo(dialog, QPoint()).y() for button in buttons}))
            QTest.keyClick(dialog, Qt.Key.Key_Escape)
        QTimer.singleShot(0, inspect_dialog)
        self.assertEqual(choose_modal(self.window, '保存未完成', detail, options,
                                      default='cancel', cancel='cancel'), 'cancel')
        self.assertEqual(observed['detail'], detail)
        self.assertGreater(observed['scroll'], 0)
        self.assertLessEqual(observed['width'], 285)
        self.assertTrue(observed['usable'])
        self.assertEqual(observed['rows'], 3)

    def test_anchored_confirmation_escape_and_explicit_accept(self):
        calls = []
        def popup():
            dialog = confirm_at(self.window, self.edit, '删除对象？', '此操作将移除选中的图片。',
                                '删除', lambda: calls.append('accepted'), danger=True)
            APP.processEvents()
            return dialog
        first = popup()
        self.assertTrue(first.isVisible())
        self.assertTrue(self.window.screen().availableGeometry().contains(first.frameGeometry()))
        self.assertEqual(first.focusWidget().text(), '取消')
        QTest.keyClick(first, Qt.Key.Key_Escape)
        self.assertEqual(calls, [])
        second = popup()
        QTest.keyClick(second, Qt.Key.Key_Return)
        self.assertEqual(calls, [])
        third = popup()
        QTest.mouseClick(third, Qt.MouseButton.LeftButton, pos=QPoint(-10, -10))
        self.assertFalse(third.isVisible())
        self.assertEqual(calls, [])
        fourth = popup()
        accept = next(button for button in fourth.findChildren(QPushButton) if button.text() == '删除')
        QTest.mouseClick(accept, Qt.MouseButton.LeftButton)
        self.assertEqual(calls, ['accepted'])

    @unittest.skipUnless(APP.platformName() == 'offscreen', 'Tests the local drag fallback')
    def test_send_dialog_header_stays_compact_and_cancel_remains_default(self):
        observed = []
        for key in ('enter', 'send', 'close'):
            def inspect():
                dialog = APP.activeModalWidget()
                header = dialog.findChild(QWidget, 'feedbackHeader')
                close = header.findChild(QPushButton, 'feedbackClose')
                buttons = dialog.findChildren(QPushButton, 'feedbackButton')
                pixels = header.grab().toImage()
                observed.append((header.height(), pixels.pixelColor(pixels.rect().center()).name(),
                                 header.rect().contains(close.geometry()),
                                 close.accessibleName(), dialog.accessibleName(),
                                 dialog.height(), dialog.layout().totalHeightForWidth(dialog.width())))
                if key == 'enter':
                    QTest.keyClick(dialog, Qt.Key.Key_Return)
                else:
                    QTest.mouseClick(close if key == 'close' else buttons[0], Qt.MouseButton.LeftButton)
            QTimer.singleShot(0, inspect)
            result = choose_modal(self.window, '确认发送范围',
                                  '接收方 example.invalid · Model\n本页文字及对话上下文\n'
                                  '内容将离开本机，服务商可能留存并计费。本地预估不等于账单上限。',
                                  [('send', '发送'), ('cancel', '取消')], default='cancel', cancel='cancel')
            self.assertEqual(result, 'send' if key == 'send' else 'cancel')
        for height, color, contained, label, title, actual, measured in observed:
            self.assertEqual(color, '#3e4b58')
            self.assertTrue(30 <= height <= 32)
            self.assertTrue(contained)
            self.assertEqual((label, title), ('关闭', '确认发送范围'))
            self.assertEqual(actual, measured)

    def test_many_short_lines_remain_scrollable(self):
        detail = '\n'.join(f'第 {i} 页' for i in range(20))
        observed = []
        def inspect():
            dialog = APP.activeModalWidget()
            field = dialog.findChild(QPlainTextEdit)
            if field:
                observed.append((field.toPlainText(), field.verticalScrollBar().maximum()))
            dialog.reject()
        QTimer.singleShot(0, inspect)
        choose_modal(self.window, '页面范围', detail, [('cancel', '取消')],
                     default='cancel', cancel='cancel')
        self.assertEqual(observed[0][0], detail)
        self.assertGreater(observed[0][1], 0)

    def test_modal_header_can_move_the_frameless_window(self):
        offset = QPoint(30, 18)
        positions = []
        def drag():
            dialog = QApplication.activeModalWidget()
            header = dialog.findChild(QWidget, 'feedbackHeader')
            start = header.rect().center()
            positions.append(dialog.pos())
            QTest.mousePress(header, Qt.MouseButton.LeftButton, pos=start)
            QTest.mouseMove(header, start + offset, 15)
            QTest.mouseRelease(header, Qt.MouseButton.LeftButton, pos=start + offset)
            positions.append(dialog.pos())
            QTest.mouseClick(dialog.findChild(QPushButton, 'feedbackClose'), Qt.MouseButton.LeftButton)
        QTimer.singleShot(0, drag)
        self.assertEqual(choose_modal(self.window, '尚未保存', '', [('keep', '继续编辑')],
                                      default='keep', cancel='keep'), 'keep')
        self.assertEqual(positions[1] - positions[0], offset)

    def test_modal_returns_keys_on_enter_escape_and_close(self):
        choices = [('save', '保存'), ('discard', '放弃修改'), ('keep', '继续编辑')]
        def run(action):
            observed = []
            def interact():
                dialog = QApplication.activeModalWidget()
                observed.append((dialog.windowFlags(), dialog.frameGeometry(), dialog.windowTitle(),
                                 dialog.grab().toImage()))
                action(dialog)
            QTimer.singleShot(0, interact)
            result = choose_modal(self.window, '保存修改？', '更改尚未保存。', choices, default='save', cancel='keep')
            self.assertTrue(observed[0][0] & Qt.WindowType.FramelessWindowHint)
            self.assertTrue(self.window.screen().availableGeometry().contains(observed[0][1]))
            self.assertEqual(observed[0][2], '保存修改？')
            image = observed[0][3]
            self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
            self.assertGreater(image.pixelColor(image.width() // 2, image.height() - 2).alpha(), 0)
            return result

        self.assertEqual(run(lambda dialog: QTest.keyClick(dialog.focusWidget(), Qt.Key.Key_Return)), 'save')
        self.assertEqual(run(lambda dialog: QTest.keyClick(dialog, Qt.Key.Key_Escape)), 'keep')
        self.assertEqual(run(lambda dialog: dialog.close()), 'keep')
        self.assertEqual(run(lambda dialog: QTest.mouseClick(
            next(btn for btn in dialog.findChildren(QPushButton) if btn.text() == '放弃修改'),
            Qt.MouseButton.LeftButton)), 'discard')


if __name__ == '__main__':
    unittest.main()
