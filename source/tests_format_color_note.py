"""Exercise the formatting indicators and note editor with actual Qt events."""
import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPlainTextEdit, QPushButton

from note_dialog import note_text
from text_format_bar import TextFormatBar

APP = QApplication.instance() or QApplication([])


class ColorAndNoteTests(unittest.TestCase):
    def test_preset_ring_custom_color_and_mixed_are_distinct(self):
        bar = TextFormatBar(font_families=['Arial'])
        self.addCleanup(bar.close)
        bar.show()
        bar.styleChanged.connect(lambda delta: bar.set_style(delta))
        blue = bar._swatches[1]
        QTest.mouseClick(blue, Qt.MouseButton.LeftButton)
        APP.processEvents()
        self.assertTrue(blue.property('selectedColor'))
        selected = blue.grab().toImage()
        bar.set_style({'color': (.12, .64, .36)})
        custom = bar.color_button.grab().toImage()
        off = blue.grab().toImage()
        dpr = selected.devicePixelRatio()
        ring = [(x, y) for y in range(selected.height()) for x in range(selected.width())
                if 6 <= ((x / dpr - blue.width()/2)**2 + (y / dpr - blue.height()/2)**2)**.5 <= 8
                and selected.pixelColor(x, y) != off.pixelColor(x, y)]
        self.assertGreater(len(ring), 8)
        indicator = bar.color_button.indicator
        position = (int(bar.color_button.width() / 2 * dpr), int((bar.color_button.height()-4) * dpr))
        self.assertEqual(custom.pixelColor(*position).name(), indicator.name())
        bar.set_style({'color': (.12, .64, .36)}, {'color'})
        self.assertEqual(bar.color_button.toolTip(), '混合颜色')
        self.assertFalse(any(b.property('selectedColor') for b in bar._swatches))
        self.assertNotEqual(bar.color_button.grab().toImage().pixelColor(*position).name(), indicator.name())

    def test_note_preserves_multiline_input_and_cancel_discards(self):
        for mode in ('accept', 'cancel', 'escape'):
            with self.subTest(mode=mode):
                state = {}
                def interact():
                    dialog = APP.activeModalWidget()
                    editor = dialog.findChild(QPlainTextEdit)
                    buttons = {b.text(): b for b in dialog.findChildren(QPushButton)}
                    accept, cancel = buttons['确定'], buttons['取消']
                    state['ordered'] = cancel.x() < accept.x()
                    state['empty_disabled'] = not accept.isEnabled()
                    state['focused'] = editor.hasFocus()
                    editor.setPlainText('第一行')
                    editor.moveCursor(editor.textCursor().MoveOperation.End)
                    QTest.keyClick(editor, Qt.Key.Key_Return)
                    editor.insertPlainText('第二行')
                    state['ready'] = accept.isEnabled()
                    if mode == 'escape':
                        QTest.keyClick(editor, Qt.Key.Key_Escape)
                    else:
                        QTest.mouseClick(accept if mode == 'accept' else cancel, Qt.MouseButton.LeftButton)
                QTimer.singleShot(40, interact)
                self.assertEqual(note_text(None), ('第一行\n第二行', True) if mode == 'accept' else ('', False))
                self.assertTrue(all(state.values()), state)
