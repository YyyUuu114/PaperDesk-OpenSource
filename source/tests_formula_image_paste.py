"""Formula clipboard workflows through real Qt with controlled OCR fixtures."""
from dataclasses import replace
import os
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from threading import Event, get_ident
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QMimeData, QObject, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QImage, QInputMethodEvent, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import app
import credential_store
import xiaomi_local
from ai_ocr import AIOCRConfig


QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)
QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'formula_image_paste'
MATHML = '<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>x</mi></math>'


class FakeLocalOCR:
    def __init__(self, temporary_root):
        self.temporary_root = Path(temporary_root)
        self.state = 'idle'
        self.warmup_entered = Event()
        self.warmup_gate = Event()
        self.warmup_gate.set()
        self.cancel_entered = Event()
        self.cancel_gate = Event()
        self.cancel_gate.set()
        self.cancel_thread = None
        self.cancel_error = None
        self.responses = Queue()
        self.calls = []

    def status(self):
        return {'state': self.state}

    def warmup(self, *, cancelled):
        self.state = 'loading'
        self.warmup_entered.set()
        while not self.warmup_gate.wait(.01):
            if cancelled():
                raise RuntimeError('fixture warmup cancelled')
        self.state = 'ready'

    def cancel_warmup(self):
        self.cancel_thread = get_ident()
        self.cancel_entered.set()
        self.cancel_gate.wait(4)
        if self.cancel_error is not None:
            raise self.cancel_error
        self.state = 'idle'
        return True

    def recognize(self, path, *, task, max_tokens, cancelled):
        self.state = 'recognizing'
        self.calls.append((path, QImage(str(path)), task, max_tokens, cancelled, get_ident()))
        try:
            # Deliberately allow late success after cancellation to exercise the
            # controller guard independently of the backend's cancellation.
            return self.responses.get(timeout=8)
        finally:
            self.state = 'ready'


class FakeCloudOCR(QObject):
    """Deliberately permits late responses, even after a caller cancels."""
    stateChanged = Signal(int, str)
    settled = Signal(int, object)

    def __init__(self):
        super().__init__()
        self.active = None
        self.calls = {}
        self.cancelled = []
        self.synchronous_cancel = False
        self.draining = False
        self.can_resume = True

    @property
    def busy(self):
        return self.active is not None or self.draining

    def resume(self):
        return self.can_resume

    def start_formula(self, config, **payload):
        assert not self.busy and payload['is_current']()
        self.active = len(self.calls) + 1
        self.calls[self.active] = (config, payload)
        return self.active

    def finish(self, request_id, *, status='ok', result=None, error='', fee=''):
        if self.active == request_id:
            self.active = None
        self.settled.emit(request_id, dict(status=status, result=result, error=error, fee=fee,
                                           usage_unknown=False, may_have_billed=False))

    def cancel(self, request_id):
        assert request_id == self.active
        self.cancelled.append(request_id)
        if self.synchronous_cancel:
            self.finish(request_id, status='cancelled')
        return True

    def shutdown(self, total_ms=1500):
        return True


def screenshot(color='black', *, dpr=1):
    image = QImage(64, 30, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    for x in range(10, 58):
        image.setPixelColor(x, 16, QColor(color))
    image.setDevicePixelRatio(dpr)
    return image


class FormulaImagePasteTests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        self.files = TemporaryDirectory(dir=QA, prefix='formula-ocr-')
        self.addCleanup(self.files.cleanup)
        self.ocr = FakeLocalOCR(self.files.name)
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        key_guard = self.enterContext(patch.object(credential_store, '_get_api',
                                                 side_effect=AssertionError('real credential access')))
        self.addCleanup(key_guard.assert_not_called)
        self.enterContext(patch.object(xiaomi_local, 'get_session', return_value=self.ocr))
        self.window = app.MainWindow()
        self.window.engine.new()
        self.window.refresh()
        self.window.show()
        self.dialog = self.open_editor()

    def tearDown(self):
        window = self.window
        if window.formulas.dialog is not None:
            window.formulas.dialog.reject()
        self.ocr.warmup_gate.set()
        self.ocr.cancel_gate.set()
        self.ocr.responses.put({'text': 'teardown'})
        self.wait_for(lambda: window._local_ocr_worker is None, 'worker cleanup')
        window._local_ocr_used = False  # No real runtime was opened.
        window._update_close_approved = True
        window.close()
        window.engine.doc.close()
        window.engine.doc = None
        window.deleteLater()
        QApplication.clipboard().clear()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def wait_for(self, condition, label, timeout=6):
        deadline = monotonic() + timeout
        while not condition() and monotonic() < deadline:
            QTest.qWait(10)
        self.assertTrue(condition(), f'Timed out waiting for {label}')

    def open_editor(self):
        view = self.window.view
        self.wait_for(lambda: view.render_count > 0 and not view.page_transition_pending,
                      'blank page first frame')
        self.window.formulas.activate()
        self.assertTrue(self.window.formulas.drawn((42, 58, 370, 175)))
        dialog = self.window.formulas.dialog
        self.assertIsNotNone(dialog)
        dialog.source_edit.setFocus()
        return dialog

    def paste(self, image=None, *, mathml=None, text=None, method='key'):
        mime = QMimeData()
        if image is not None:
            mime.setImageData(image)
        if text is not None:
            mime.setText(text)
        if mathml is not None:
            mime.setData('application/mathml+xml', mathml.encode('utf8'))
        QApplication.clipboard().setMimeData(mime)
        if method == 'menu':
            menu = self.dialog.source_edit.createStandardContextMenu()
            action = next(action for action in menu.actions()
                          if action.text().split('\t')[0].replace('&', '').strip().lower() in {'paste', '粘贴'})
            self.assertTrue(action.isEnabled())
            action.trigger()
            menu.deleteLater()
        elif method == 'button':
            QTest.mouseClick(self.dialog.paste_button, Qt.MouseButton.LeftButton)
        else:
            QTest.keyClick(self.dialog.source_edit, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)

    def respond(self, text, *, truncated=False):
        self.ocr.responses.put({'text': text, 'truncated': truncated})
        self.wait_for(lambda: self.window._local_ocr_worker is None, 'finished recognition')

    def test_ctrl_v_stages_image_on_white_background_and_undo_keeps_pdf_intact(self):
        dialog = self.dialog
        before = dialog.draft()
        revision = self.window.engine.revision
        pdf = self.window.engine.doc.tobytes(no_new_id=True)
        self.ocr.warmup_gate.clear()
        self.paste(screenshot(dpr=2), text='clipboard text fallback')
        self.wait_for(lambda: '正在启动服务' in dialog.ocr_status.text(), 'startup status')
        self.assertEqual(dialog.draft(), before)
        self.assertFalse(dialog.commit_button.isEnabled())
        self.assertTrue(dialog.original_preview.isVisible())
        self.assertIn('剪贴板', dialog.original_label.text())
        beats = []
        timer = QTimer()
        timer.timeout.connect(lambda: beats.append(1))
        timer.start(15)
        QTest.qWait(120)
        timer.stop()
        self.assertGreater(len(beats), 3)
        self.ocr.warmup_gate.set()
        self.wait_for(lambda: '正在识别' in dialog.ocr_status.text() and self.ocr.calls, 'recognizing status')
        path, image, task, max_tokens, _, worker_thread = self.ocr.calls[0]
        self.assertTrue(path.is_relative_to(self.ocr.temporary_root))
        self.assertEqual((image.width(), image.height()), (64, 30))
        self.assertEqual(image.pixelColor(0, 0).name(), '#ffffff')
        self.assertEqual(image.pixelColor(54, 16).name(), '#000000')
        self.assertEqual((task, max_tokens), ('formula', 512))
        self.assertNotEqual(worker_thread, get_ident())
        equation = r'\left|x\right| = |y|'
        self.respond('<md>\n|\n```latex\n\\[' + equation + '\\]\n```\n|\n</md>')
        self.assertEqual(dialog.draft()['text'], equation)
        self.assertFalse(path.exists())
        self.wait_for(dialog.commit_button.isEnabled, 'OCR formula preview', timeout=12)
        self.assertEqual(self.window.engine.revision, revision)
        self.assertEqual(self.window.engine.doc.tobytes(no_new_id=True), pdf)
        QTest.keyClick(dialog.source_edit, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(dialog.draft(), before)
        self.assertEqual(self.window.engine.revision, revision)
        dialog.source_edit.redo()
        self.wait_for(dialog.commit_button.isEnabled, 'restored formula preview', timeout=12)
        QTest.mouseClick(dialog.commit_button, Qt.MouseButton.LeftButton)
        self.assertIsNone(self.window.formulas.dialog)
        self.assertEqual(self.window.engine.owned_objects(0)[0]['source']['text'], equation)
        self.assertTrue(self.window.engine.undo())
        self.assertFalse(self.window.engine.owned_objects(0))

    def test_native_context_paste_and_undo_restore_previous_format(self):
        dialog = self.dialog
        dialog.apply_clipboard('mathml', MATHML)
        old = dialog.draft()
        self.paste(screenshot(), method='menu')
        self.wait_for(lambda: self.ocr.calls, 'context-menu OCR')
        self.respond('$x^2$')
        self.assertEqual((dialog.draft()['format'], dialog.draft()['text']), ('latex', 'x^2'))
        QTest.keyClick(dialog.source_edit, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(dialog.draft(), old)
        dialog.source_edit.redo()
        self.assertEqual((dialog.draft()['format'], dialog.draft()['text']), ('latex', 'x^2'))

    def test_structured_office_wins_and_plain_text_keeps_native_insert(self):
        dialog = self.dialog
        self.paste(screenshot(), mathml=MATHML, text='fallback')
        self.assertEqual((dialog.draft()['format'], dialog.draft()['text']), ('mathml', MATHML))
        self.assertIsNone(self.window._local_ocr_worker)
        dialog.apply_clipboard('latex', 'A+B')
        cursor = dialog.source_edit.textCursor()
        cursor.setPosition(1)
        cursor.setPosition(2, QTextCursor.MoveMode.KeepAnchor)
        dialog.source_edit.setTextCursor(cursor)
        self.paste(text=' - ')
        self.assertEqual(dialog.draft()['text'], 'A - B')
        self.assertIsNone(self.window._local_ocr_worker)

    def test_cancel_warmup_waits_for_background_startup_cleanup(self):
        self.ocr.warmup_gate.clear()
        self.ocr.cancel_gate.clear()
        before = self.dialog.draft()
        self.paste(screenshot(), method='button')
        self.wait_for(lambda: '正在启动服务' in self.dialog.ocr_status.text(), 'startup status')
        QTest.mouseClick(self.dialog.ocr_cancel_button, Qt.MouseButton.LeftButton)
        self.wait_for(self.ocr.cancel_entered.is_set, 'startup cleanup')
        self.assertIn('正在取消', self.dialog.ocr_status.text())
        self.assertTrue(self.dialog.ocr_activity.isVisible())
        self.assertIsNotNone(self.window._local_ocr_worker)
        self.assertNotEqual(self.ocr.cancel_thread, get_ident())
        self.ocr.cancel_gate.set()
        self.wait_for(lambda: self.window._local_ocr_worker is None, 'cancel completion')
        self.assertIn('识别已取消', self.dialog.ocr_status.text())
        self.assertFalse(self.dialog.ocr_activity.isVisible())
        self.assertEqual(self.dialog.draft(), before)
        self.assertEqual(self.ocr.calls, [])

    def test_failed_startup_cleanup_has_its_own_terminal_error(self):
        self.ocr.warmup_gate.clear()
        self.ocr.cancel_error = RuntimeError('fixture could not stop startup')
        before = self.dialog.draft()
        self.paste(screenshot())
        self.wait_for(lambda: '正在启动服务' in self.dialog.ocr_status.text(), 'startup status')
        QTest.mouseClick(self.dialog.ocr_cancel_button, Qt.MouseButton.LeftButton)
        self.wait_for(lambda: self.window._local_ocr_worker is None, 'failed cleanup')
        self.assertIn('取消未完成', self.dialog.ocr_status.text())
        self.assertIn('fixture could not stop startup', self.dialog.ocr_status.text())
        self.assertEqual(self.dialog.draft(), before)
        self.assertEqual(self.ocr.calls, [])

    def test_late_preview_cannot_enable_pdf_commit_during_ocr(self):
        dialog = self.dialog
        before = dialog.draft()
        revision = self.window.engine.revision
        dialog.request_preview()
        self.paste(screenshot())
        self.wait_for(lambda: self.ocr.calls, 'recognition')
        preview = SimpleNamespace(source=before, width=80, height=24,
            svg_bytes=b'<svg xmlns="http://www.w3.org/2000/svg" width="80" height="24">'
                      b'<path d="M0 12H80" stroke="black"/></svg>')
        self.assertTrue(dialog.set_render_result(preview))
        self.assertFalse(dialog.commit_button.isEnabled())
        QTest.keyClick(dialog.source_edit, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.window.engine.revision, revision)
        self.assertIs(self.window.formulas.dialog, dialog)
        QTest.mouseClick(dialog.ocr_cancel_button, Qt.MouseButton.LeftButton)
        self.respond('LATE')
        self.assertEqual(dialog.draft(), before)
        self.assertTrue(dialog.commit_button.isEnabled())

    def test_new_image_waits_for_previous_worker_and_discards_its_result(self):
        original = self.dialog.draft()
        self.paste(screenshot())
        self.wait_for(lambda: len(self.ocr.calls) == 1, 'first recognition')
        self.paste(screenshot('blue'))
        self.assertIn('正在取消', self.dialog.ocr_status.text())
        self.assertEqual(len(self.ocr.calls), 1)
        self.assertTrue(self.ocr.calls[0][4]())
        self.assertEqual(self.dialog.original_preview.image.pixelColor(54, 16).name(), '#0000ff')
        self.ocr.responses.put({'text': 'STALE'})
        self.wait_for(lambda: len(self.ocr.calls) == 2, 'latest recognition')
        self.assertEqual(self.dialog.draft(), original)
        self.respond(r'\sqrt{x}')
        self.assertEqual(self.dialog.draft()['text'], r'\sqrt{x}')

    def test_typing_then_undo_invalidates_older_recognition(self):
        dialog = self.dialog
        edit = dialog.source_edit
        ctrl = Qt.KeyboardModifier.ControlModifier
        self.paste(screenshot())
        self.wait_for(lambda: len(self.ocr.calls) == 1, 'first recognition')
        earlier = r'\hat{y}^{i}'
        self.respond(earlier)
        self.paste(screenshot())
        self.wait_for(lambda: len(self.ocr.calls) == 2, 'second recognition')
        self.respond('b=4')
        self.paste(screenshot())
        self.wait_for(lambda: len(self.ocr.calls) == 3, 'recognition pending before typing')
        edit.moveCursor(QTextCursor.MoveOperation.End)
        QTest.keyClicks(edit, '78')
        self.assertEqual(edit.toPlainText(), 'b=478')
        self.assertIn('正在取消', dialog.ocr_status.text())
        QTest.keyClick(edit, Qt.Key.Key_Z, ctrl)
        self.assertEqual(edit.toPlainText(), 'b=4')
        self.respond('STALE')
        self.assertEqual(edit.toPlainText(), 'b=4')
        self.assertIn('识别已取消', dialog.ocr_status.text())
        QTest.keyClick(edit, Qt.Key.Key_Z, ctrl)
        self.assertEqual(edit.toPlainText(), earlier)
        QTest.keyClick(edit, Qt.Key.Key_Y, ctrl)
        self.assertEqual(edit.toPlainText(), 'b=4')

    def test_plain_paste_and_ime_remain_separate_from_ocr_in_empty_draft(self):
        dialog = self.dialog
        edit = dialog.source_edit
        ctrl = Qt.KeyboardModifier.ControlModifier
        for entry in ('keyboard', 'paste', 'ime'):
            with self.subTest(entry=entry):
                dialog.apply_clipboard('latex', '')
                dialog.apply_recognized_latex('b=4')
                if entry == 'keyboard':
                    QTest.keyClicks(edit, '7')
                elif entry == 'paste':
                    self.paste(text='7')
                else:
                    event = QInputMethodEvent()
                    event.setCommitString('7')
                    QT.sendEvent(edit, event)
                self.assertEqual(edit.toPlainText(), 'b=47')
                QTest.keyClick(edit, Qt.Key.Key_Z, ctrl)
                self.assertEqual(edit.toPlainText(), 'b=4')
                QTest.keyClick(edit, Qt.Key.Key_Z, ctrl)
                self.assertEqual(edit.toPlainText(), '')
                QTest.keyClick(edit, Qt.Key.Key_Y, ctrl)
                self.assertEqual(edit.toPlainText(), 'b=4')

    def test_closed_dialog_and_document_revision_discard_old_result(self):
        self.paste(screenshot())
        self.wait_for(lambda: len(self.ocr.calls) == 1, 'old-dialog recognition')
        self.dialog.reject()
        self.dialog = self.open_editor()
        before = self.dialog.draft()
        self.respond('CLOSED')
        self.assertEqual(self.dialog.draft(), before)
        self.paste(screenshot())
        self.wait_for(lambda: len(self.ocr.calls) == 2, 'current-dialog recognition')
        self.window.engine.add_note(0, (25, 25), 'Changed document')
        self.respond('OLD REVISION')
        self.assertEqual(self.dialog.draft(), before)
        self.assertIn('文档或识别配置已变化', self.dialog.ocr_status.text())

    def test_blank_and_oversize_images_do_not_invoke_model(self):
        before = self.dialog.draft()
        oversize = QImage(8193, 1, QImage.Format.Format_RGB32)
        oversize.fill(Qt.GlobalColor.black)
        self.paste(oversize)
        self.assertIn('图片过大', self.dialog.status_label.text())
        self.assertIsNone(self.window._local_ocr_worker)
        blank = QImage(64, 32, QImage.Format.Format_ARGB32)
        blank.fill(Qt.GlobalColor.transparent)
        self.paste(blank)
        self.wait_for(lambda: self.window._local_ocr_worker is None, 'blank-image validation')
        self.assertIn('没有可识别的内容', self.dialog.ocr_status.text())
        self.assertFalse(self.ocr.warmup_entered.is_set())
        self.assertEqual(self.ocr.calls, [])
        self.assertEqual(self.dialog.draft(), before)

    def test_truncated_result_preserves_previous_draft(self):
        before = self.dialog.draft()
        self.paste(screenshot())
        self.wait_for(lambda: self.ocr.calls, 'recognition')
        self.respond(r'\frac{a}', truncated=True)
        self.assertIn('结果不完整', self.dialog.ocr_status.text())
        self.assertEqual(self.dialog.draft(), before)

    def cloud(self):
        self.window.ocr_config = AIOCRConfig(backend='cloud')
        service = FakeCloudOCR()
        self.enterContext(patch.object(self.window, 'ai_ocr', service))
        return service

    def test_cloud_clipboard_supersedes_only_its_id_and_writes_draft_only(self):
        service = self.cloud()
        before = self.dialog.draft()
        engine = self.window.engine
        pdf, revision = engine.doc.tobytes(no_new_id=True), engine.revision
        self.paste(screenshot('blue'), method='button')
        self.assertEqual(service.active, 1)
        config, payload = service.calls[1]
        self.assertEqual(config, self.window.ocr_config)
        self.assertFalse(payload['image'].isNull())
        self.assertIsNone(payload['snapshot'])
        self.assertIsNone(payload['rect'])
        service.stateChanged.emit(77, 'cancelling')
        self.assertIn('正在准备图片', self.dialog.ocr_status.text())
        service.stateChanged.emit(1, 'recognizing')
        self.assertIn('正在识别', self.dialog.ocr_status.text())
        self.paste(screenshot('red'), method='button')
        self.assertEqual(service.cancelled, [1])
        self.assertEqual(list(service.calls), [1])
        self.assertFalse(payload['is_current']())
        service.draining = True
        service.finish(1, result={'text': 'OLD'})
        self.assertEqual(self.dialog.draft(), before)
        QTest.qWait(130)
        self.assertEqual(list(service.calls), [1])
        service.draining = False
        self.wait_for(lambda: service.active == 2, 'replacement cloud request')
        service.finish(1, result={'text': 'DUPLICATE'})
        self.assertEqual(self.dialog.draft(), before)
        service.finish(2, result={'text': r'\[x^2+1\]'}, fee='本次估算 0.010000 USD')
        self.assertEqual(self.dialog.draft()['text'], 'x^2+1')
        self.assertEqual(self.dialog.draft()['format'], 'latex')
        self.assertIn('0.010000 USD', self.dialog.ocr_status.text())
        self.assertEqual(engine.doc.tobytes(no_new_id=True), pdf)
        self.assertEqual(engine.revision, revision)
        self.assertIsNone(self.window._local_ocr_worker)
        self.assertEqual(self.ocr.calls, [])

    def test_cloud_waiting_formula_cancel_does_not_cancel_region(self):
        service = self.cloud()
        service.active = 91  # Occupied by the other entry point.
        before = self.dialog.draft()
        self.paste(screenshot(), method='button')
        self.assertEqual(service.calls, {})
        QTest.mouseClick(self.dialog.ocr_cancel_button, Qt.MouseButton.LeftButton)
        self.assertEqual(service.cancelled, [])
        self.assertEqual(service.active, 91)
        service.finish(91, result={'text': 'REGION'})
        QTest.qWait(130)
        self.assertEqual(service.calls, {})
        self.assertEqual(self.dialog.draft(), before)
        self.assertIn('取消', self.dialog.ocr_status.text())

    def test_cloud_errors_and_configuration_change_keep_existing_formula(self):
        service = self.cloud()
        before = self.dialog.draft()
        with patch.object(self.window, 'check_component', return_value=False) as check:
            self.paste(screenshot(), method='button')
        check.assert_called_once_with('ai')
        self.assertIn('请检查安装文件', self.dialog.ocr_status.text())
        self.assertEqual(service.calls, {})
        service.can_resume = False
        self.paste(screenshot(), method='button')
        self.assertIn('上一项 AI OCR 正在结束', self.dialog.ocr_status.text())
        self.assertEqual(service.calls, {})
        service.can_resume = True
        self.paste(screenshot(), method='button')
        service.finish(1, status='error', error='未返回有效识别结果。')
        self.assertEqual(self.dialog.draft(), before)
        self.assertIn('未返回有效识别结果', self.dialog.ocr_status.text())
        self.paste(screenshot(), method='button')
        service.synchronous_cancel = True
        self.window.ocr_config = replace(self.window.ocr_config, image_edge=1680)
        self.window.formulas.invalidate_ocr()
        self.assertEqual(service.cancelled, [2])
        self.assertFalse(service.busy)
        service.finish(2, result={'text': 'OLD CONFIG'})
        self.assertEqual(self.dialog.draft(), before)
        self.assertIn('识别配置已变化', self.dialog.ocr_status.text())

    def test_cloud_closed_and_stale_revision_cannot_change_next_dialog(self):
        service = self.cloud()
        self.paste(screenshot(), method='button')
        self.dialog.reject()
        self.assertEqual(service.cancelled, [1])
        self.dialog = self.open_editor()
        before = self.dialog.draft()
        service.finish(1, result={'text': 'CLOSED'})
        self.assertEqual(self.dialog.draft(), before)
        self.paste(screenshot(), method='button')
        self.window.engine.add_note(0, (25, 25), 'Next revision')
        self.assertFalse(service.calls[2][1]['is_current']())
        self.wait_for(lambda: service.cancelled == [1, 2], 'stale revision cancellation')
        service.finish(2, result={'text': 'OLD REVISION'})
        self.assertEqual(self.dialog.draft(), before)
        self.assertIn('文档或识别配置已变化', self.dialog.ocr_status.text())

    def test_cloud_original_formula_uses_single_page_snapshot_and_unrotated_rect(self):
        service = self.cloud()
        self.dialog.reject()
        engine = self.window.engine
        def fixture():
            page = engine.doc[0]
            page.insert_text((90, 90), 'Original formula', fontsize=14)
            page.set_rotation(90)
        engine.mutate(fixture)
        self.window.refresh()
        view = self.window.view
        self.wait_for(lambda: not view.page_transition_pending, 'rotated page first frame')
        self.window.formulas.activate(region=True)
        source = fitz.Rect(55, 48, 385, 155)
        self.assertTrue(self.window.formulas.drawn(tuple(source * engine.doc[0].rotation_matrix)))
        self.dialog = self.window.formulas.dialog
        self.assertIsNotNone(self.dialog)
        _, payload = service.calls[1]
        self.assertIsNone(payload['image'])
        self.assertEqual(payload['rect'], list(source))
        with fitz.open(stream=payload['snapshot'], filetype='pdf') as snapshot:
            self.assertEqual(snapshot.page_count, 1)
            self.assertEqual(snapshot[0].rotation, 90)
            self.assertIn('Original formula', snapshot[0].get_text())
        self.assertIsNone(self.window._local_ocr_worker)
        service.finish(1, result={'text': 'x+2'})
        self.assertEqual(self.dialog.draft()['text'], 'x+2')
        self.assertIn('Original formula', engine.doc[0].get_text())


if __name__ == '__main__':
    unittest.main()
