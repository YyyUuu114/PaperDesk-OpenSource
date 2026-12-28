import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from app import MainWindow
from tests_polish_host import HeldPreview
from tests_ai_async_ui import FakeAiProcessService


class AssistantPreferencesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = str(Path(directory) / 'assistant.ini')
        self.enterContext(patch.object(MainWindow, '_ai_preferences_store',
                                      lambda _: QSettings(self.path, QSettings.Format.IniFormat)))
        self.enterContext(patch('app.has_key', return_value=False))
        self.enterContext(patch('app.RenderService', HeldPreview))
        self.enterContext(patch('app.AiProcessService', FakeAiProcessService))

    def window(self):
        window = MainWindow(recovery_root=None)
        self.addCleanup(window.close)
        return window

    def test_default_and_user_changes_survive_new_window(self):
        w = self.window()
        self.assertEqual(w.api_model.currentData(), 'deepseek-flash')
        w.ai_budget.setValue(3)
        w.ai_budget.editingFinished.emit()
        w.api_provider.setCurrentIndex(0)
        w.api_provider.activated.emit(0)
        w.api_model.setCurrentIndex(1)
        w.api_model.activated.emit(1)
        w.ai_context_limit.setValue(64000)
        w.ai_context_limit.editingFinished.emit()
        w.include_image.click()
        restored = self.window()
        self.assertEqual(restored.api_model.currentData(), 'gpt-6.1-sol')
        self.assertEqual(restored.ai_context_limit.value(), 64000)
        self.assertFalse(restored.include_image.isChecked())
        restored.api_provider.setCurrentIndex(1)
        self.assertEqual(restored.ai_budget.value(), 3)
        data = json.loads(QSettings(self.path, QSettings.Format.IniFormat).value('config'))
        self.assertNotIn('key', data)
        self.assertNotIn('history', data)

    def test_corrupt_preferences_use_deepseek_default(self):
        settings = QSettings(self.path, QSettings.Format.IniFormat)
        settings.setValue('config', '{broken')
        settings.sync()
        self.assertEqual(self.window().api_model.currentData(), 'deepseek-flash')


if __name__ == '__main__':
    unittest.main()
