"""Real Qt controls and host boundaries for the shared color picker."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtGui import QColor, QContextMenuEvent, QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QColorDialog, QDialog, QMenu

from app import STYLE
from color_picker import ColorPicker
from formula_editor import FormulaEditorDialog
from text_format_bar import TextFormatBar


APP = QApplication.instance() or QApplication([])
CLICK = Qt.MouseButton.LeftButton


def type_text(field, value):
    field.setFocus()
    field.selectAll()
    QTest.keyClicks(field, value)


class ColorPickerTests(unittest.TestCase):
    def setUp(self):
        APP.setStyle('Fusion')
        self.previous_style = APP.styleSheet()
        APP.setStyleSheet(STYLE)
        self.addCleanup(APP.setStyleSheet, self.previous_style)

    def picker(self, color='#2463c2'):
        dialog = ColorPicker(QColor(color))
        dialog.show()
        APP.processEvents()
        self.addCleanup(dialog.close)
        return dialog

    def test_visible_rgb_editing_hex_validation_and_keyboard_confirmation(self):
        picker = self.picker()
        rgb = picker.rgb_inputs
        self.assertEqual([f.text() for f in rgb], ['36', '99', '194'])
        self.assertTrue(all(f.contentsRect().width() > 25 for f in rgb))
        type_text(picker.hex_input, '#1122')
        self.assertFalse(picker.ok.isEnabled())
        QTest.keyClick(picker.hex_input, Qt.Key.Key_Return)
        self.assertTrue(picker.isVisible())
        type_text(picker.hex_input, '112233')
        self.assertEqual([f.text() for f in rgb], ['17', '34', '51'])
        type_text(rgb[0], '200')
        QTest.keyClick(rgb[0], Qt.Key.Key_Up)
        self.assertEqual(picker.hex_input.text(), '#C92233')
        QTest.keyClick(rgb[0], Qt.Key.Key_Return)
        self.assertEqual(picker.result(), QDialog.DialogCode.Accepted)

    def test_visual_drag_and_palette_keep_rgb_hex_in_sync(self):
        picker = self.picker('#000000')
        surface = picker.surface
        QTest.mousePress(surface, CLICK, pos=QPoint(16, 29))
        QTest.mouseMove(surface, QPoint(surface.width() - 10, 12))
        QTest.mouseRelease(surface, CLICK, pos=QPoint(surface.width() - 10, 12))
        visual = QColor(picker.hex_input.text())
        self.assertGreater(visual.red(), 220)
        self.assertLess(visual.green(), 20)
        QTest.keyClick(surface, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
        self.assertLess(QColor(picker.hex_input.text()).value(), visual.value())
        QTest.mouseClick(picker.basic_buttons[5], CLICK)
        self.assertEqual(picker.hex_input.text(), '#FFFFFF')
        self.assertEqual([f.text() for f in picker.rgb_inputs], ['255'] * 3)

    def test_custom_slots_use_empty_positions_and_commit_only_on_accept(self):
        original = [QColorDialog.customColor(i) for i in range(QColorDialog.customCount())]
        self.addCleanup(lambda: [QColorDialog.setCustomColor(i, c) for i, c in enumerate(original)])
        for i in range(len(original)):
            QColorDialog.setCustomColor(i, QColor('white'))
        QColorDialog.setCustomColor(0, QColor('#102030'))
        picker = self.picker()
        for code in ('#730022', '#1A7394'):
            type_text(picker.hex_input, code)
            QTest.mouseClick(picker.add_favorite_button, CLICK)
        self.assertIn('#102030', picker.favorite_buttons[0].accessibleName())
        self.assertIn('#730022', picker.favorite_buttons[1].accessibleName())
        self.assertIn('#1A7394', picker.favorite_buttons[2].accessibleName())
        self.assertEqual(QColorDialog.customColor(1), QColor('white'))
        QTest.mouseClick(picker.ok, CLICK)
        self.assertEqual(QColorDialog.customColor(1), QColor('#730022'))
        self.assertEqual(QColorDialog.customColor(2), QColor('#1a7394'))
        second = self.picker()
        QTest.mouseClick(second.favorite_buttons[1], CLICK)
        self.assertEqual(second.hex_input.text(), '#730022')
        type_text(second.hex_input, '#4422D1')
        QTest.mouseClick(second.add_favorite_button, CLICK)
        QTest.keyClick(second, Qt.Key.Key_Escape)
        self.assertEqual(QColorDialog.customColor(1), QColor('#730022'))

    def test_chinese_edit_context_menus_preserve_copy_shortcut(self):
        picker = self.picker()
        for field in (picker.hex_input, picker.rgb_inputs[0]):
            seen = []

            def inspect():
                for menu in field.findChildren(QMenu):
                    if menu.isVisible():
                        seen.extend((action.text(), action.shortcuts()) for action in menu.actions())
                        menu.close()

            field.selectAll()
            QTimer.singleShot(0, inspect)
            field.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Reason.Mouse,
                                                      field.rect().center(), field.mapToGlobal(QPoint(4, 4))))
            self.assertEqual([title for title, _ in seen], ['撤销', '重做', '剪切', '复制', '粘贴', '删除', '全选'])
            self.assertIn(QKeySequence('Ctrl+C'), dict(seen)['复制'])
            QTest.keyClick(field, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(APP.clipboard().text(), field.text())

    def test_eyedropper_overlay_cancel_failure_and_selected_pixel(self):
        picker = self.picker()
        with patch('color_picker._screen_color', return_value=QColor('#12AB34')) as pixel:
            QTest.mouseClick(picker.screen_button, CLICK)
            target = picker._overlays[0]
            pixel.assert_not_called()
            QTest.keyClick(target, Qt.Key.Key_Escape)
            self.assertTrue(picker.isVisible())
            self.assertFalse(picker._overlays)
            self.assertEqual(picker.hex_input.text(), '#2463C2')
            pixel.assert_not_called()
            QTest.mouseClick(picker.screen_button, CLICK)
            target = picker._overlays[0]
            QTest.mouseClick(target, CLICK, pos=QPoint(20, 30))
            for _ in range(20):
                if pixel.called:
                    break
                QTest.qWait(10)
            pixel.assert_called_once()
            self.assertFalse(picker._overlays)
            self.assertEqual(picker.hex_input.text(), '#12AB34')
            pixel.return_value = QColor()
            QTest.mouseClick(picker.screen_button, CLICK)
            QTest.mouseClick(picker._overlays[0], CLICK, pos=QPoint(20, 30))
            for _ in range(20):
                if '重试' in picker.hint.text():
                    break
                QTest.qWait(10)
            self.assertIn('重试', picker.hint.text())
            self.assertEqual(picker.hex_input.text(), '#12AB34')

    def drive_modal(self, button, title, accept):
        problems = []

        def abort():
            for widget in APP.topLevelWidgets():
                if isinstance(widget, ColorPicker) and widget.isVisible():
                    problems.append(AssertionError('未能操作选色窗口'))
                    widget.reject()

        def drive():
            dialog = APP.activeModalWidget()
            try:
                self.assertIsInstance(dialog, ColorPicker)
                self.assertEqual(dialog.windowTitle(), title)
                type_text(dialog.hex_input, '#12AB34')
                QTest.mouseClick(dialog.ok if accept else dialog.cancel_button, CLICK)
            except Exception as error:
                problems.append(error)
                if isinstance(dialog, QDialog):
                    dialog.reject()
        QTimer.singleShot(0, drive)
        watchdog = QTimer(singleShot=True, interval=1500)
        watchdog.timeout.connect(abort)
        watchdog.start()
        QTest.mouseClick(button, CLICK)
        watchdog.stop()
        if problems:
            raise problems[0]

    def test_text_and_formula_buttons_update_only_on_confirmation(self):
        bar = TextFormatBar()
        bar.show()
        self.addCleanup(bar.close)
        formula = FormulaEditorDialog(draft={'format': 'latex', 'text': 'x', 'color': '#000000', 'size': 24})
        self.addCleanup(formula.close)
        styles, edits = [], []
        bar.styleChanged.connect(styles.append)
        formula.draftEdited.connect(lambda: edits.append(formula.draft()['color']))
        self.drive_modal(bar.color_button, '文字颜色', False)
        self.drive_modal(bar.color_button, '文字颜色', True)
        formula.show()
        self.drive_modal(formula.color_button, '公式颜色', False)
        self.assertEqual(edits, [])
        self.assertEqual(formula.draft()['color'], '#000000')
        self.drive_modal(formula.color_button, '公式颜色', True)
        self.assertEqual(len(styles), 1)
        self.assertEqual(QColor.fromRgbF(*styles[0]['color']), QColor('#12AB34'))
        self.assertEqual(edits, ['#12ab34'])
