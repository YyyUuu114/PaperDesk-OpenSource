import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import tempfile
import unittest
from pathlib import Path
from PySide6.QtCore import QSettings, QTimer, Qt, QPoint, QEventLoop
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtWidgets import QApplication, QMenu
from ai_ocr import AIOCRConfig, load_ocr_config, save_ocr_config
from canvas import PageView


class PreferencesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_reopen_saved_preferences_and_recover_corrupt_data(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'preferences.ini')
            def settings():
                return QSettings(path, QSettings.Format.IniFormat)
            config = AIOCRConfig(backend='cloud', model='deepseek-flash', budget=2.5,
                                 image_edge=1920, python_path='D:/OCR/env/python.exe',
                                 model_path='D:/OCR/模型')
            save_ocr_config(config, settings())
            self.assertEqual(load_ocr_config(settings()), config)
            broken = settings()
            broken.setValue('config', '{broken')
            broken.sync()
            self.assertEqual(load_ocr_config(settings()), AIOCRConfig())

    def test_native_scrollbar_menu_is_chinese_and_still_navigates(self):
        view = PageView()
        view.resize(400, 300)
        view.setSceneRect(0, 0, 1000, 2000)
        view.show()
        self.app.processEvents()
        bar = view.verticalScrollBar()
        captured = []
        def inspect():
            for widget in self.app.topLevelWidgets():
                if isinstance(widget, QMenu) and widget.isVisible():
                    captured.extend(a.text() for a in widget.actions() if not a.isSeparator())
                    for action in widget.actions():
                        if action.text() == '底部':
                            action.trigger()
                    widget.close()
        QTimer.singleShot(20, inspect)
        event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(5, 20),
                                 bar.mapToGlobal(QPoint(5, 20)))
        self.app.sendEvent(bar, event)
        loop = QEventLoop()
        QTimer.singleShot(100, loop.quit)
        loop.exec()
        self.assertEqual(captured, ['滚动到此处', '顶部', '底部', '向上翻页', '向下翻页', '向上滚动', '向下滚动'])
        self.assertEqual(bar.value(), bar.maximum())
        view.close()


if __name__ == '__main__':
    unittest.main()
