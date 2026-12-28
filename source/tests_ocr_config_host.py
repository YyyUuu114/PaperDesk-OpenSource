"""Configuration validation must not compete with document OCR sessions."""
import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from app import MainWindow
from ocr import OCRError


class OCRConfigHostTests(unittest.TestCase):
    def host(self):
        return SimpleNamespace(_local_ocr_worker=None, _local_ocr_cancel_worker=None,
            _pending_region=None, _active_region=None, _local_ocr_reset=False,
            _local_ocr_closing=False, _local_ocr_warm_requested=False,
            _local_ocr_session=object(), _local_ocr_used=True,
            formulas=SimpleNamespace(_ocr_pending=None,_ocr_active=None),
            check_component=Mock(return_value=True))

    def test_busy_and_queued_work_cannot_be_detached(self):
        for attribute in ('_local_ocr_worker','_local_ocr_cancel_worker','_pending_region',
                          '_active_region','_local_ocr_reset','_local_ocr_closing',
                          '_local_ocr_warm_requested'):
            with self.subTest(attribute=attribute):
                host = self.host()
                session = host._local_ocr_session
                setattr(host,attribute,True)
                with self.assertRaises(OCRError):
                    MainWindow._before_ocr_local_validation(host)
                self.assertIs(host._local_ocr_session,session)
        for attribute in ('_ocr_pending','_ocr_active'):
            host = self.host()
            setattr(host.formulas,attribute,object())
            with self.assertRaises(OCRError):
                MainWindow._before_ocr_local_validation(host)

    def test_idle_handoff_is_deferred_off_gui_thread(self):
        host = self.host()
        with patch('app.shutdown_local') as shutdown:
            release = MainWindow._before_ocr_local_validation(host)
            shutdown.assert_not_called()
            self.assertIsNone(host._local_ocr_session)
            self.assertTrue(host._local_ocr_used)
            release()
            shutdown.assert_called_once_with()

    def test_missing_component_preserves_existing_session(self):
        host = self.host()
        host.check_component.return_value = False
        session = host._local_ocr_session
        with self.assertRaises(OCRError):
            MainWindow._before_ocr_local_validation(host)
        self.assertIs(host._local_ocr_session,session)
        with self.assertRaises(OCRError):
            MainWindow._before_ocr_cloud_validation(host)


if __name__ == '__main__':
    unittest.main()
