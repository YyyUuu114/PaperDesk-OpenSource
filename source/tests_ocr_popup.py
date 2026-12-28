"""Real Qt interaction checks for the selection-anchored OCR surface."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import unittest

import pymupdf as fitz
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from canvas import PageView
from ocr_popup import OCRPopup


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)


class OCRPopupTests(unittest.TestCase):
    def setUp(self):
        self.doc = fitz.open()
        self.page = self.doc.new_page(width=600, height=800)
        self.page.insert_text((50,100), 'Voltage and current', fontsize=18)
        self.view = PageView()
        self.view.resize(900, 660)
        self.view.show()
        self.view.set_page_source(self.page.rect, lambda scale, clip: self.page.get_pixmap(
            matrix=fitz.Matrix(scale,scale), clip=fitz.Rect(clip)))
        self.popup = OCRPopup(self.view)
        self.view.setFocus()
        self.pump()

    def tearDown(self):
        self.popup.hide_popup()
        self.view.clear_page()
        self.view.close()
        self.view.deleteLater()
        self.pump()
        self.doc.close()

    @staticmethod
    def pump():
        APP.processEvents()
        QTest.qWait(30)
        APP.processEvents()

    def assert_contained(self):
        self.assertTrue(self.view.viewport().rect().contains(self.popup.geometry()))

    def test_first_drag_is_not_intercepted_and_show_does_not_take_focus(self):
        self.view.set_interaction_mode('region')
        self.view.regionSelected.connect(self.popup.set_region)
        self.popup.set_state('warming')
        focus = QApplication.focusWidget()
        start = self.view.mapFromScene(QPointF(50,80))
        end = self.view.mapFromScene(QPointF(230,160))
        QTest.mousePress(self.view.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(self.view.viewport(), end, 20)
        self.assertFalse(self.popup.isVisible())
        QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, pos=end)
        self.pump()
        self.assertTrue(self.popup.isVisible())
        self.assertIs(QApplication.focusWidget(), focus)
        self.assertIsNotNone(self.view.selected_region())
        self.assert_contained()
        anchor = self.view.mapFromScene(self.popup._region).boundingRect()
        self.assertFalse(anchor.intersects(self.popup.geometry()))
        self.assertFalse(self.popup.retry_button.isVisible())
        self.assertTrue(self.popup.cancel_button.isVisible())

    def test_long_math_result_stays_plain_text_and_copy_export_preserve_all(self):
        text = '<img src=x onerror=alert(1)>\n\\frac{α+β}{x^2} = ∑_{n=0}^{∞} n\n' * 350
        self.popup.set_region((80,160,260,280))
        self.popup.set_state('done', text=text)
        self.pump()
        self.assertEqual(self.popup.result_text, text)
        self.assertLessEqual(self.popup.height(), 290)
        self.assertGreater(self.popup.text_edit.verticalScrollBar().maximum(), 0)
        copied = QSignalSpy(self.popup.copyRequested)
        exported = QSignalSpy(self.popup.exportRequested)
        QTest.mouseClick(self.popup.copy_button, Qt.MouseButton.LeftButton)
        QTest.mouseClick(self.popup.export_button, Qt.MouseButton.LeftButton)
        self.assertEqual(QApplication.clipboard().text(), text)
        self.assertEqual(copied.at(0), [text])
        self.assertEqual(exported.at(0), [text])

    def test_zoom_pan_resize_keep_popup_inside_view_and_no_persistent_timer(self):
        self.popup.set_region((170,250,330,350))
        self.popup.set_state('done',text='A local result\n' * 20)
        self.pump()
        initial = self.popup.geometry()
        self.view.zoom(1.6)
        self.pump()
        self.assertTrue(self.popup.isVisible())
        self.assert_contained()
        self.assertNotEqual(self.popup.geometry(),initial)
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().value()+60)
        self.pump()
        self.assert_contained()
        self.view.resize(300,230)
        self.view.fit_page()
        self.pump()
        self.assertTrue(self.popup.isVisible())
        self.assert_contained()
        self.popup.scroll.ensureWidgetVisible(self.popup.retry_button)
        self.pump()
        self.assertEqual(self.popup.retry_button.visibleRegion().boundingRect().size(),self.popup.retry_button.size())
        self.assertFalse(self.popup._position_timer.isActive())

    def test_retry_cancel_close_and_escape_are_signals_not_jobs(self):
        retry = QSignalSpy(self.popup.retryRequested)
        cancel = QSignalSpy(self.popup.cancelRequested)
        closed = QSignalSpy(self.popup.closeRequested)
        self.popup.set_region((100,160,220,230))
        self.popup.set_state('recognizing')
        normal_weight = self.popup.message_label.font().weight()
        QTest.mouseClick(self.popup.cancel_button, Qt.MouseButton.LeftButton)
        self.assertEqual(cancel.count(),1)
        self.popup.set_state('error',message='<b>Local failure</b>')
        self.assertEqual(self.popup.message_label.textFormat(),Qt.TextFormat.PlainText)
        self.assertIn('border-left', self.popup.message_label.styleSheet())
        self.assertEqual(self.popup.message_label.font().weight(), QFont.Weight.Medium)
        QTest.mouseClick(self.popup.retry_button, Qt.MouseButton.LeftButton)
        self.assertEqual(retry.count(),1)
        self.popup.set_state('recognizing')
        self.assertFalse(self.popup.message_label.styleSheet())
        self.popup.set_state('done',text='result', message='本次估算 0.001 CNY')
        self.assertFalse(self.popup.message_label.styleSheet())
        self.assertEqual(self.popup.message_label.font().weight(), normal_weight)
        self.popup.text_edit.setFocus()
        QTest.keyClick(self.popup.text_edit,Qt.Key.Key_Escape)
        self.assertEqual(closed.count(),1)
        self.assertFalse(self.popup.isVisible())
        self.view.zoom(1.1)
        self.pump()
        self.assertFalse(self.popup.isVisible())
        self.popup.set_region((100,160,220,230))
        self.popup.set_region(None)
        self.assertFalse(self.popup.isVisible())

    def test_compact_result_can_be_copied_by_keyboard_and_empty_result_can_retry(self):
        self.view.resize(230, 230)
        self.view.fit_page()
        self.popup.set_region((80, 80, 200, 150))
        self.popup.set_state('done', text='V = I × R')
        self.pump()
        self.assert_contained()
        self.assertEqual(self.popup.copy_button.toolButtonStyle(), Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.assertEqual(self.popup.copy_button.accessibleName(), '复制')
        copied = QSignalSpy(self.popup.copyRequested)
        self.popup.scroll.ensureWidgetVisible(self.popup.copy_button)
        self.view.activateWindow()
        self.popup.copy_button.setFocus(Qt.FocusReason.TabFocusReason)
        self.pump()
        self.assertTrue(self.popup.copy_button.hasFocus())
        QTest.keyClick(self.popup.copy_button, Qt.Key.Key_Space)
        self.assertEqual(copied.at(0), ['V = I × R'])
        self.popup.set_state('done')
        self.assertTrue(self.popup.copy_button.isHidden())
        self.assertTrue(self.popup.export_button.isHidden())
        retry = QSignalSpy(self.popup.retryRequested)
        self.popup.scroll.ensureWidgetVisible(self.popup.retry_button)
        QTest.mouseClick(self.popup.retry_button, Qt.MouseButton.LeftButton)
        self.assertEqual(retry.count(), 1)

    def test_scrolling_anchor_offscreen_hides_then_restores_without_new_job(self):
        self.popup.set_region((80,80,200,150))
        self.popup.set_state('done',text='retained result')
        self.view.zoom(4.)
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
        self.pump()
        self.assertFalse(self.popup.isVisible())
        self.view.centerOn(140,115)
        self.pump()
        self.assertTrue(self.popup.isVisible())
        self.assertEqual(self.popup.result_text,'retained result')
        self.assert_contained()


if __name__ == '__main__':
    unittest.main(verbosity=2)
