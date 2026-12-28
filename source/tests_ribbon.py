"""Real Qt ribbon command, focus, layout and high-DPI regressions."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import unittest
from contextlib import ExitStack
from unittest.mock import Mock, patch
from PySide6.QtCore import QAbstractAnimation, QCoreApplication, QEvent, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFontDatabase, QIcon, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import app
import api_credentials
import credential_store
from ribbon_controls import COMMANDS, RibbonButton
from ribbon_icons import ribbon_icon

QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)
for font in ('msyh.ttc', 'msyhbd.ttc', 'segoeui.ttf'):
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/' + font)


class RibbonTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(QT.setStyleSheet, QT.styleSheet())
        QT.setStyleSheet(app.STYLE)
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.vault = self.enterContext(patch.object(credential_store, '_get_api',
                                                   side_effect=AssertionError('vault forbidden')))
        self.key = self.enterContext(patch.object(api_credentials, 'load_key',
                                                 side_effect=AssertionError('key read forbidden')))
        self.ai_start = self.enterContext(patch.object(app.AiProcessService, 'start',
                                                     side_effect=AssertionError('AI service forbidden')))
        for name in ('get_session', 'recognize_png'):
            self.enterContext(patch.object(app, name, side_effect=AssertionError('service forbidden')))
        self.w = app.MainWindow()
        self.w.resize(1080, 800)
        self.w.show()
        QT.processEvents()

    def tearDown(self):
        if self.w.view.has_inline:
            self.w.cancel_inline()
        self.w.engine.dirty = False
        self.w.close()
        self.w.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.vault.assert_not_called()
        self.key.assert_not_called()
        self.ai_start.assert_not_called()

    def control(self, command):
        return self.w.top_chrome.findChild(RibbonButton, 'ribbon_' + command)

    @staticmethod
    def tab_fill(bar, index):
        image = bar.grab().toImage()
        dpr = image.devicePixelRatio()
        tab = bar.tabRect(index)
        return image.pixelColor(round((tab.left() + 8) * dpr), round(tab.center().y() * dpr))

    @staticmethod
    def ink_y(image, rect):
        dpr = image.devicePixelRatio()
        rows = [y for y in range(round(rect.top() * dpr), round(rect.bottom() * dpr))
                for x in range(round(rect.left() * dpr), round(rect.right() * dpr))
                if image.pixelColor(x, y).red() < 125]
        if not rows:
            raise AssertionError('No label or icon ink was painted in the capture region')
        return sum(rows) / (len(rows) * dpr)

    def test_flat_command_changes_color_without_moving_ink(self):
        self.page()
        self.w.ribbon.setCurrentIndex(1)
        command = self.control('insert_text')
        QTest.mouseClick(command, Qt.MouseButton.LeftButton)
        self.assertTrue(command.isChecked())
        selected = command.grab().toImage()
        pos = command.pos()
        inner = command.rect().adjusted(5, 5, -5, -5)
        dpr = selected.devicePixelRatio()
        middle_x = round(command.rect().center().x() * dpr)
        def assert_flat(image):
            top = image.pixelColor(middle_x, round(3*dpr))
            bottom = image.pixelColor(middle_x, image.height()-1-round(3*dpr))
            self.assertEqual(top, bottom)
            return top
        with patch('ribbon_controls.motion_enabled', return_value=False):
            QTest.mousePress(command, Qt.MouseButton.LeftButton)
            pressed = command.grab().toImage()
            self.assertEqual(command.pos(), pos)
            self.assertEqual(pressed.size(), selected.size())
            self.assertNotEqual(assert_flat(selected), assert_flat(pressed))
            self.assertAlmostEqual(self.ink_y(pressed, inner), self.ink_y(selected, inner), delta=.2)
            QTest.mouseRelease(command, Qt.MouseButton.LeftButton)
        self.assertFalse(command.isDown())
        self.assertFalse(command.isChecked())

    def test_flat_sidebar_tab_keeps_label_in_place(self):
        self.w.show_panel(0)
        bar = self.w.panel.tabBar()
        geometry = bar.tabRect(0)
        inner = geometry.adjusted(8, 5, -8, -5)
        with patch('ribbon_controls.motion_enabled', return_value=False):
            selected = bar.grab().toImage()
            QTest.mousePress(bar, Qt.MouseButton.LeftButton, pos=geometry.center())
            pressed = bar.grab().toImage()
            self.assertEqual(geometry, bar.tabRect(0))
            self.assertEqual(pressed.size(), selected.size())
            self.assertAlmostEqual(self.ink_y(pressed, inner), self.ink_y(selected, inner), delta=.2)
            QTest.mouseRelease(bar, Qt.MouseButton.LeftButton, pos=geometry.center())
            self.assertIs(self.w.panel.currentWidget(), self.w.editor_panel_scroll)
            bar.setFocus(Qt.FocusReason.TabFocusReason)
            QTest.keyClick(bar, Qt.Key.Key_Right)
            self.assertIs(self.w.panel.currentWidget(), self.w.ai_panel_scroll)
            self.assertTrue(bar.hasFocus())
            self.assertEqual(bar._fade.state(), QAbstractAnimation.State.Stopped)

    def test_indicator_slides_rebounds_and_keeps_new_tab_clickable(self):
        ribbon = self.w.ribbon
        bar = ribbon.tabBar()
        start = bar._line(0)
        indicator_color = QColor('#53625c')

        def line_color(point):
            image = bar.grab().toImage()
            ratio = image.devicePixelRatio()
            return image.pixelColor(round(point.x() * ratio), round(point.y() * ratio))

        self.assertEqual(line_color(start.center()), indicator_color)
        with patch('ribbon_controls.motion_enabled', return_value=True):
            QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=bar.tabRect(4).center())
            self.assertEqual(ribbon.currentIndex(), 4)
            self.assertEqual(bar._slide.state(), QAbstractAnimation.State.Running)
            target = bar._line(4)
            bar._slide.setCurrentTime(40)
            moving = bar._indicator(4)
            self.assertLess(start.x(), moving.x())
            self.assertLess(moving.x(), target.x())
            self.assertEqual(line_color(moving.center()), indicator_color)
            self.assertNotEqual(line_color(target.center()), indicator_color)
            self.assertNotEqual(line_color(start.center()), indicator_color)
            bar._slide.setCurrentTime(110)
            rebound = bar._indicator(4).left() - target.left()
            self.assertGreater(rebound, 0)
            self.assertLessEqual(rebound, 2)
            prior = bar._indicator(4)
            ribbon.setCurrentIndex(1)
            self.assertEqual(bar._start, prior)
            self.assertEqual(ribbon.currentIndex(), 1)
            command = self.control('insert_image')
            calls = []
            command.clicked.connect(lambda: calls.append(True))
            window_pos = command.mapTo(self.w, command.rect().center())
            QTest.mouseClick(self.w.windowHandle(), Qt.MouseButton.LeftButton, pos=window_pos)
            self.assertEqual(calls, [True])
            self.assertEqual(self.w.view.mode, 'image')
            QTest.qWait(185)
            self.assertEqual(bar._indicator(1), bar._line(1))

    def test_indicator_remains_static_with_reduced_motion_and_clears_on_hide(self):
        ribbon = self.w.ribbon
        bar = ribbon.tabBar()
        with patch('ribbon_controls._windows_animations_enabled', return_value=False), \
                patch('ribbon_controls.sys.platform', 'win32'):
            bar.setFocus()
            QTest.keyClick(bar, Qt.Key.Key_Right)
            self.assertEqual(ribbon.currentIndex(), 1)
            self.assertEqual(bar._indicator(1), bar._line(1))
            self.assertEqual(bar._slide.state(), QAbstractAnimation.State.Stopped)
            focused = bar.grab().toImage()
            bar.clearFocus()
            self.assertNotEqual(focused, bar.grab().toImage())
        with patch('ribbon_controls.motion_enabled', return_value=True):
            ribbon.setCurrentIndex(2)
            self.assertEqual(bar._slide.state(), QAbstractAnimation.State.Running)
            ribbon.hide()
            self.assertEqual(bar._slide.state(), QAbstractAnimation.State.Stopped)
            ribbon.show()
            self.assertEqual(bar._indicator(2), bar._line(2))
            ribbon.setCurrentIndex(0)
            ribbon.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            QTest.qWait(165)

    def test_switch_keeps_command_surface_stable_from_first_frame(self):
        ribbon = self.w.ribbon
        with patch('ribbon_controls.motion_enabled', return_value=True):
            for index in (2, 1, 4):
                ribbon.setCurrentIndex(index)
            page = ribbon.currentWidget()
            bounds = QRect(page.mapTo(ribbon, QPoint()), page.size())
            first = ribbon.grab(bounds).toImage()
            QTest.qWait(185)
            self.assertEqual(first, ribbon.grab(bounds).toImage())

    def test_sidebar_switch_commits_immediately_and_reverses_the_visible_fill(self):
        panel = self.w.panel
        bar = panel.tabBar()
        with patch('ribbon_controls.motion_enabled', return_value=True):
            QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=bar.tabRect(1).center())
            self.assertIs(panel.currentWidget(), self.w.ai_panel_scroll)
            bar._fade.setCurrentTime(30)
            moving = bar._selection_weights(1)
            self.assertTrue(all(0 < weight < 1 for weight in moving.values()))
            self.assertAlmostEqual(sum(moving.values()), 1)
            panel.setCurrentIndex(0)
            self.assertEqual(bar._fading_from, moving)
            self.assertIs(panel.currentWidget(), self.w.editor_panel_scroll)
        with patch('ribbon_controls.motion_enabled', return_value=False):
            panel.setCurrentIndex(1)
            self.assertEqual(bar._fade.state(), QAbstractAnimation.State.Stopped)
            self.assertEqual(self.tab_fill(bar, 1), QColor('#e1e4e0'))

    def page(self):
        self.w.engine.new()
        page = self.w.engine.doc[0]
        self.w.center.setCurrentWidget(self.w.parallel_reader)
        self.w.view.set_page_source(page.rect, lambda scale, clip: page.get_pixmap(
            matrix=app.fitz.Matrix(scale, scale), clip=app.fitz.Rect(clip)))
        QT.processEvents()

    def test_all_commands_fit_and_are_accessible_at_supported_widths(self):
        controls = self.w.top_chrome.findChildren(RibbonButton)
        self.assertEqual(len(controls), len(COMMANDS))
        self.assertEqual({c.objectName() for c in controls}, {'ribbon_' + k for k in COMMANDS})
        for width in (1080, 1460):
            self.w.resize(width, 800)
            for tab in range(self.w.ribbon.count()):
                self.w.ribbon.setCurrentIndex(tab)
                QT.processEvents()
                scroll = self.w.ribbon.currentWidget()
                self.assertEqual(self.w.ribbon.height(), 72)
                self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)
                self.assertEqual(scroll.verticalScrollBar().maximum(), 0)
                for control in scroll.findChildren(RibbonButton):
                    command = COMMANDS[control.objectName().removeprefix('ribbon_')]
                    self.assertEqual(control.accessibleName(), command.description)
                    self.assertIn(command.description, control.toolTip())
                    if command.shortcut:
                        self.assertIn(command.shortcut, control.toolTip())
                    self.assertEqual(control.focusPolicy(), Qt.FocusPolicy.TabFocus)
                    self.assertTrue(scroll.viewport().rect().contains(
                        control.mapTo(scroll.viewport(), control.rect().bottomRight())))

    def test_all_commands_dispatch_once_to_the_original_target(self):
        # Capture bound-method commands before constructing this second window.
        methods = ('open_file', 'new_file', 'save_file', 'save_as', 'save_copy',
                   'undo_action', 'redo_action', 'show_panel', 'mode',
                   'move_page', 'delete_selected', 'merge_files', 'blank_page', 'section',
                   'rotate_selected', 'extract_pages', 'start_ocr', 'open_region_ocr',
                   'configure_ocr', 'export_text', 'show_updates', 'check_installation', 'show_recovery',
                   'toggle_fullscreen', 'start_presentation', 'toggle_parallel_reader')
        with ExitStack() as stack:
            calls = {name: stack.enter_context(patch.object(app.MainWindow, name)) for name in methods}
            window = app.MainWindow()
            try:
                calls['fit'] = stack.enter_context(patch.object(window.view, 'fit_page'))
                calls['zoom'] = stack.enter_context(patch.object(window.view, 'zoom'))
                calls['formula'] = stack.enter_context(patch.object(window.formulas, 'activate'))
                expected = [
                    ('parallel_read', 'toggle_parallel_reader', (), {}),
                    ('view_fullscreen', 'toggle_fullscreen', (), {}),
                    ('present_first', 'start_presentation', (), {'from_start': True}),
                    ('present_current', 'start_presentation', (), {}),
                    ('file_open', 'open_file', (), {}), ('file_new', 'new_file', (), {}),
                    ('file_save', 'save_file', (), {}), ('file_save_as', 'save_as', (), {}),
                    ('file_save_copy', 'save_copy', (), {}), ('undo', 'undo_action', (), {}),
                    ('redo', 'redo_action', (), {}), ('view_fit', 'fit', (), {}),
                    ('view_zoom_in', 'zoom', (1.25,), {}), ('view_zoom_out', 'zoom', (.8,), {}),
                    ('show_edit', 'show_panel', (0,), {}), ('show_ai', 'show_panel', (1,), {}),
                    ('insert_text', 'mode', ('text',), {}),
                    ('insert_image', 'mode', ('image',), {}), ('insert_formula', 'formula', (), {}),
                    ('edit_formula', 'formula', (), {'region': True}),
                    ('marker', 'mode', ('highlight',), {}),
                    ('highlight_text', 'mode', ('highlight_text',), {}), ('note', 'mode', ('note',), {}),
                    ('edit_panel', 'show_panel', (0,), {}), ('page_up', 'move_page', (-1,), {}),
                    ('page_down', 'move_page', (1,), {}), ('page_delete', 'delete_selected', (), {}),
                    ('page_merge', 'merge_files', (), {}), ('page_blank', 'blank_page', (), {}),
                    ('section', 'section', (), {}), ('rotate', 'rotate_selected', (), {}),
                    ('extract', 'extract_pages', (), {}), ('ocr_windows', 'start_ocr', (), {}),
                    ('ocr_xiaomi', 'open_region_ocr', (), {}), ('export_text', 'export_text', (), {}),
                    ('ocr_config', 'configure_ocr', (), {}),
                    ('ai_panel', 'show_panel', (1,), {}), ('update', 'show_updates', (), {}),
                    ('verify_install', 'check_installation', (), {}), ('recovery', 'show_recovery', (), {}),
                ]
                for command, target, args, kwargs in expected:
                    for mock in calls.values():
                        mock.reset_mock()
                    window.top_chrome.findChild(RibbonButton, 'ribbon_' + command).click()
                    calls[target].assert_called_once_with(*args, **kwargs)
                    self.assertEqual(sum(mock.call_count for mock in calls.values()), 1, command)
            finally:
                window.close()
                window.deleteLater()

    def test_mouse_toggle_escape_and_tab_exit_synchronize_tool_state(self):
        self.page()
        self.w.ribbon.setCurrentIndex(1)
        marker = self.control('marker')
        for command, mode in (('marker', 'highlight'), ('insert_text', 'text'), ('note', 'note')):
            control = self.control(command)
            QTest.mouseClick(control, Qt.MouseButton.LeftButton)
            self.assertEqual(self.w.view.mode, mode)
            self.assertTrue(control.isChecked())
            QTest.mouseClick(control, Qt.MouseButton.LeftButton)
            self.assertEqual(self.w.view.mode, 'select')
            self.assertFalse(control.isChecked())
        QTest.mouseClick(marker, Qt.MouseButton.LeftButton)
        QTest.keyClick(self.w.view, Qt.Key.Key_Escape)
        self.assertEqual(self.w.view.mode, 'select')
        self.assertFalse(marker.isChecked())
        QTest.mouseClick(marker, Qt.MouseButton.LeftButton)
        self.w.ribbon.setCurrentIndex(0)
        self.assertEqual(self.w.view.mode, 'select')
        self.assertFalse(marker.isChecked())

    def test_collapsed_ribbon_keeps_quick_tools_and_restores_tab(self):
        self.page()
        self.w.ribbon.setCurrentIndex(2)
        height = self.w.view.height()
        toggle = self.w.ribbon_toggle
        QTest.mouseClick(toggle, Qt.MouseButton.LeftButton)
        QT.processEvents()
        self.assertFalse(self.w.ribbon.isVisible())
        self.assertGreater(self.w.view.height(), height)
        self.assertTrue(self.w.search.isVisible())
        text = self.control('insert_text')
        self.assertTrue(text.isVisible())
        QTest.mouseClick(text, Qt.MouseButton.LeftButton)
        self.assertEqual(self.w.view.mode, 'text')
        QTest.keyClick(toggle, Qt.Key.Key_Space)
        QT.processEvents()
        self.assertTrue(self.w.ribbon.isVisible())
        self.assertEqual(self.w.ribbon.currentIndex(), 2)
        self.assertEqual(self.w.view.mode, 'text')
        self.assertEqual(self.w.view.height(), height)

    def test_keyboard_navigation_space_and_disabled_activation(self):
        first, second = self.control('view_zoom_in'), self.control('view_zoom_out')
        with patch.object(self.w.view, 'zoom') as zoom:
            first.setFocus(Qt.FocusReason.TabFocusReason)
            QTest.keyClick(first, Qt.Key.Key_Tab)
            self.assertTrue(second.hasFocus())
            QTest.keyClick(second, Qt.Key.Key_Space)
            zoom.assert_called_once_with(.8)
            second.setEnabled(False)
            QTest.mouseClick(second, Qt.MouseButton.LeftButton)
            zoom.assert_called_once()

    def test_mouse_zoom_and_rejected_tool_preserve_inline_draft_focus_and_selection(self):
        self.page()
        self.w.start_inline({'kind': 'newtext', 'rect': [70, 90, 250, 150], 'text': 'Ribbon draft stays'})
        editor = self.w.view.inline_editor
        cursor = editor.textCursor()
        cursor.setPosition(2)
        cursor.setPosition(8, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        editor.setFocus()
        before = (editor.toPlainText(), tuple(self.w.view.inline_rect()), self.w.engine.revision)
        with patch.object(self.w, 'commit_inline', side_effect=AssertionError('unexpected submit')):
            for command in ('view_zoom_in', 'view_zoom_out', 'view_fit'):
                QTest.mouseClick(self.control(command), Qt.MouseButton.LeftButton)
                QT.processEvents()
                self.assertIs(self.w.view.inline_editor, editor)
                self.assertTrue(editor.hasFocus())
                self.assertEqual((editor.toPlainText(), tuple(self.w.view.inline_rect()),
                                  self.w.engine.revision), before)
                self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), (2, 8))
            self.w.ribbon.setCurrentIndex(1)
            QTest.mouseClick(self.control('marker'), Qt.MouseButton.LeftButton)
            self.assertTrue(editor.hasFocus())
            self.assertFalse(self.control('marker').isChecked())
            self.assertEqual(self.w.view.mode, 'select')
            self.assertEqual(editor.toPlainText(), before[0])

    def test_vector_icons_render_fresh_at_each_dpr_and_state(self):
        for name in {command.icon for command in COMMANDS.values()}:
            icon = ribbon_icon(name)
            for dpr in (1, 1.5, 2):
                for mode, state in ((QIcon.Mode.Normal, QIcon.State.Off),
                                    (QIcon.Mode.Normal, QIcon.State.On),
                                    (QIcon.Mode.Disabled, QIcon.State.Off)):
                    pix = icon.pixmap(QSize(18, 18), dpr, mode, state)
                    self.assertEqual(pix.size(), QSize(round(18 * dpr), round(18 * dpr)))
                    self.assertEqual(pix.devicePixelRatioF(), dpr)
                    img = pix.toImage()
                    self.assertTrue(any(img.pixelColor(x, y).alpha() for x in range(img.width())
                                        for y in range(img.height())), name)
            normal = icon.pixmap(QSize(18, 18), 2, QIcon.Mode.Normal, QIcon.State.Off).toImage()
            checked = icon.pixmap(QSize(18, 18), 2, QIcon.Mode.Normal, QIcon.State.On).toImage()
            disabled = icon.pixmap(QSize(18, 18), 2, QIcon.Mode.Disabled, QIcon.State.Off).toImage()
            self.assertNotEqual(normal, checked)
            self.assertNotEqual(normal, disabled)


if __name__ == '__main__':
    unittest.main()
