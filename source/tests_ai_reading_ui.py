"""Translation popup remains bounded, literal, and safe after early close."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QWidget
from shiboken6 import isValid

from ai_reading_ui import TranslationPopup


QT = QApplication.instance() or QApplication([])


class TranslationPopupTests(unittest.TestCase):
    def setUp(self):
        self.parent = QWidget()
        self.parent.resize(400, 300)
        self.parent.show()
        self.popup = TranslationPopup(self.parent, width=440)

    def tearDown(self):
        if isValid(self.popup):
            self.popup.close()
        self.parent.close()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def test_long_output_stays_within_fixed_width_and_maximum_height(self):
        self.popup.show_pending("selected" * 500)
        self.popup.set_result({"basic": "基本释义" * 5000, "context": "语境释义" * 5000})
        QT.processEvents()
        self.assertEqual(self.popup.width(), 440)
        self.assertLessEqual(self.popup.height(), 360)
        self.assertLessEqual(len(self.popup.basic_view.toPlainText()), 80)
        self.assertLessEqual(len(self.popup.context_view.toPlainText()), 80)
        for view in (self.popup.basic_view, self.popup.context_view):
            self.assertGreater(view.viewport().width(), 100)
            self.assertGreater(view.viewport().height(), 24)
            self.assertEqual(view.horizontalScrollBarPolicy(), Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.assertLessEqual(view.geometry().right(), self.popup.width())
            self.assertLessEqual(view.geometry().bottom(), self.popup.height())

    def test_html_and_markdown_are_displayed_as_plain_text(self):
        text = '<img src="https://example.invalid/track"> **literal**'
        self.popup.show_pending("<script>original selection</script>")
        self.popup.set_result({"basic": text, "context": "[click](https://example.invalid)"})
        self.assertEqual(self.popup.basic_view.toPlainText(), text)
        self.assertNotIn("\ufffc", self.popup.basic_view.toPlainText())
        self.assertFalse(self.popup.basic_view.openExternalLinks())
        self.assertFalse(self.popup.basic_view.openLinks())
        self.assertEqual(self.popup.selection_label.textFormat(), Qt.TextFormat.PlainText)

    def test_close_while_waiting_then_result_callback_does_not_access_deleted_qt(self):
        self.popup.show_pending("voltage")
        self.popup.close()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertFalse(isValid(self.popup))
        self.assertFalse(self.popup.set_result({"basic": "电压", "context": "电势差"}, fee='本次估算 0.001 USD'))
        self.assertFalse(self.popup.set_error("dummy error", fee='本次费用未知（USD）'))

    def test_fee_is_shown_as_plain_text_only_after_completion(self):
        self.popup.show_pending('voltage')
        self.assertTrue(self.popup.fee_label.isHidden())
        self.popup.set_result({'basic': '电压', 'context': '电势差'}, fee='本次估算 0.001 CNY')
        self.assertFalse(self.popup.fee_label.isHidden())
        self.assertEqual(self.popup.fee_label.text(), '本次估算 0.001 CNY')
        self.assertEqual(self.popup.fee_label.textFormat(), Qt.TextFormat.PlainText)
        self.popup.set_error('fixture', fee='本次费用未知（CNY）')
        self.assertIn('未知', self.popup.fee_label.text())
        self.popup.show_pending('retry')
        self.assertTrue(self.popup.fee_label.isHidden())

    def test_error_is_plain_and_bounded(self):
        self.popup.show_pending("voltage")
        normal_height = self.popup.height()
        normal_weight = self.popup.context_view.document().defaultFont().weight()
        settings = QSignalSpy(self.popup.settingsRequested)
        self.popup.set_error("<b>" + "failure " * 1000, offer_settings=True)
        self.assertLessEqual(len(self.popup.context_view.toPlainText()), 160)
        self.assertTrue(self.popup.context_view.toPlainText().startswith("<b>"))
        self.assertEqual(self.popup.context_view.document().defaultFont().weight(), QFont.Weight.Medium)
        self.assertLess(self.popup.height(), normal_height)
        self.assertTrue(self.popup.basic_view.isHidden())
        QTest.mouseClick(self.popup.settings_button, Qt.MouseButton.LeftButton)
        self.assertEqual(settings.count(), 1)
        self.popup.show_pending('voltage')
        self.assertEqual(self.popup.height(), normal_height)
        self.assertFalse(self.popup.basic_view.isHidden())
        self.assertFalse(self.popup.context_view.styleSheet())
        self.assertEqual(self.popup.context_view.document().defaultFont().weight(), normal_weight)
        self.assertTrue(self.popup.settings_button.isHidden())


if __name__ == "__main__":
    unittest.main()
