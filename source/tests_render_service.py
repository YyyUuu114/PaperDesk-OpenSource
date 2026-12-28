"""Rendering IPC regression tests; fixtures are generated, never user PDFs."""
import json
import os
from pathlib import Path
import sys
import subprocess
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer, QProcess

from render_service import RenderService


APPLICATION = QCoreApplication.instance() or QCoreApplication([])


def wait_for(predicate, timeout=10):
    deadline = time.perf_counter() + timeout
    while not predicate():
        if time.perf_counter() >= deadline:
            raise AssertionError("Timed out waiting for raster worker")
        loop = QEventLoop()
        QTimer.singleShot(5, loop.quit)
        loop.exec()


class ProfileSchedulingTests(unittest.TestCase):
    """Queue-only checks: no worker process, rasterization, or timing benchmark."""
    def setUp(self):
        self.service=RenderService();self.service._source=('unused.pdf','')
        self.service._opening=True
    def tearDown(self):self.service.shutdown()
    def test_superseded_and_explicitly_cancelled_profiles_complete_once(self):
        first=[];second=[]
        self.service.request_text_profile(0,first.append)
        self.service.request_text_profile(1,second.append)
        self.assertEqual(len(self.service._queue),1)
        self.service.cancel_pending('profile')
        wait_for(lambda:bool(first) and bool(second))
        self.assertEqual(len(first),1);self.assertEqual(len(second),1)
        self.assertTrue(first[0]['cancelled']);self.assertTrue(second[0]['cancelled'])
    def test_queue_limit_discards_profile_before_page_work(self):
        result=[];self.service.request_text_profile(0,result.append)
        for page in range(20):self.service.request_page_info(page,lambda result:None)
        wait_for(lambda:bool(result))
        self.assertTrue(result[0]['cancelled']);self.assertLessEqual(len(self.service._queue),10)
    def test_document_replace_release_and_shutdown_clear_pending_markers(self):
        for operation in ('replace','release','shutdown'):
            with self.subTest(operation=operation):
                self.service._closed=False;self.service._source=('unused.pdf','')
                self.service._opening=True;result=[]
                self.service.request_text_profile(0,result.append)
                if operation=='replace':
                    with patch.object(self.service,'_replace_process'):
                        self.service.set_document('another-unused.pdf',generation=self.service.generation)
                elif operation=='release':self.service.release_document()
                else:self.service.shutdown()
                wait_for(lambda:bool(result))
                self.assertTrue(result[0]['cancelled']);self.assertEqual(len(result),1)

    def test_open_failure_callback_can_install_another_document(self):
        process=Mock();process.state.return_value=QProcess.ProcessState.NotRunning
        self.service._process=process;errors=[];self.service.failed.connect(errors.append)
        def recover(result):self.service.set_document('recover.pdf')
        self.service.request_text_profile(0,recover)
        old_epoch=self.service._epoch
        with patch.object(self.service,'_replace_process'):
            self.service._message(process,{'type':'error','error':'Open failed',
                                           'generation':self.service.generation,'epoch':old_epoch})
        self.assertGreater(self.service._epoch,old_epoch)
        self.assertIsNone(self.service._document_error);self.assertFalse(errors)
        self.service._process=None

    def test_profile_grace_finishes_fast_work_and_bounds_slow_work(self):
        self.service._opening=False;process=Mock();self.service._process=process
        cancelled=[];active=self.service._new_request('text_profile',0,cancelled.append,'profile')
        self.service._active=active;timers=[]
        with patch.object(QTimer,'singleShot',side_effect=lambda ms,callback:timers.append((ms,callback))), \
             patch.object(self.service,'_replace_process') as restart,patch.object(self.service,'_write'):
            self.service.request_render(1,1,None,lambda result:None)
            self.service.request_render(2,1,None,lambda result:None)
            self.assertEqual([ms for ms,_ in timers].count(self.service.PROFILE_GRACE_MS),1)
            self.assertFalse(restart.called)
            for ms,callback in timers:
                if ms==0:callback()
            self.assertEqual(len(cancelled),1)
            self.service._message(process,{'type':'result','profile':{},'generation':self.service.generation,
                                           'epoch':self.service._epoch,'job_id':active['job_id']})
            self.assertEqual(self.service._active['page'],2)
            for ms,callback in timers:
                if ms:callback()
            self.assertFalse(restart.called)
            # A new blocked analysis still gets only a single, bounded grace.
            self.service._active=self.service._new_request('text_profile',0,lambda result:None,'profile')
            timers.clear();self.service.request_render(1,1,None,lambda result:None)
            next(callback for ms,callback in timers if ms)()
            self.assertEqual(restart.call_count,1)
        self.service._active=None;self.service._process=None

    def test_profile_open_grace_ignores_old_epoch_and_success(self):
        process=Mock();self.service._process=process;self.service._opening=True
        with patch.object(self.service,'_replace_process') as restart:
            self.service._profile_open_grace(process,self.service._epoch-1)
            self.assertFalse(restart.called)
            self.service._opening=False
            self.service._profile_open_grace(process,self.service._epoch)
            self.assertFalse(restart.called)
            self.service._opening=True
            self.service._profile_open_grace(process,self.service._epoch)
            self.assertEqual(restart.call_count,1)
        self.service._process=None


class RenderServiceTests(unittest.TestCase):
    def setUp(self):
        self.files = tempfile.TemporaryDirectory(prefix="paperdesk-render-test-")
        self.path = Path(self.files.name) / "sample.pdf"
        with fitz.open() as doc:
            for index in range(3):
                page = doc.new_page(width=600, height=400)
                page.insert_text((60, 80), "Electrical engineering / x + y = 42", fontsize=18)
                page.draw_rect(fitz.Rect(80, 120, 400, 260), color=(1, 0, 0), width=3)
                if index == 1:
                    page.set_rotation(90)
            doc.set_toc([[1, "Section A", 1], [1, "Section B", 3]])
            doc.save(self.path)
        self.service = RenderService()
        self.ready = []
        self.errors = []
        self.service.ready.connect(self.ready.append)
        self.service.failed.connect(self.errors.append)

    def tearDown(self):
        self.service.shutdown()
        self.files.cleanup()

    def open(self, path=None, password=""):
        self.service.set_document(path or self.path, password)
        wait_for(lambda: bool(self.ready) or bool(self.errors))
        self.assertFalse(self.errors)

    def render(self, page=0, scale=1.25, clip=None, hide_rect=None):
        results = []
        self.service.request_render(page, scale, clip, results.append, hide_rect=hide_rect)
        wait_for(lambda: bool(results))
        return results[0]

    def test_metadata_and_original_pixels_with_rotation_and_clip(self):
        self.open()
        self.assertEqual(self.ready[0]["page_count"], 3)
        self.assertEqual(self.ready[0]["sections"], {0: "Section A", 2: "Section B"})
        clip = [20, 40, 250, 350]
        result = self.render(1, 1.25, clip)
        with fitz.open(self.path) as doc:
            pixmap = doc[1].get_pixmap(matrix=fitz.Matrix(1.25, 1.25), clip=fitz.Rect(clip),
                                      alpha=False, colorspace=fitz.csRGB)
            self.assertEqual(result["samples"], pixmap.samples)
            self.assertEqual((result["x"], result["y"]), (pixmap.x, pixmap.y))
        info = []
        self.service.request_page_info(1, info.append)
        wait_for(lambda: bool(info))
        self.assertEqual(info[0]["rotation"], 90)
        self.assertEqual(info[0]["rect"], [0, 0, 400, 600])
        self.assertFalse(list(Path(self.service._temporary.name).rglob("*.rgb")))

    def test_hidden_text_matches_preview_and_does_not_modify_document(self):
        self.open()
        hidden = [55, 55, 400, 90]
        result = self.render(1, hide_rect=hidden)
        with fitz.open(self.path) as original, fitz.open() as preview:
            preview.insert_pdf(original, from_page=1, to_page=1)
            page = preview[0]
            page.set_rotation(0)
            page.add_redact_annot(fitz.Rect(hidden), fill=False, cross_out=False)
            page.apply_redactions(images=0, graphics=0, text=0)
            page.set_rotation(90)
            expected = page.get_pixmap(matrix=fitz.Matrix(1.25, 1.25), alpha=False,
                                       colorspace=fitz.csRGB)
            self.assertEqual(result["samples"], expected.samples)
            expected_original = original[1].get_pixmap(matrix=fitz.Matrix(1.25, 1.25), alpha=False,
                                                       colorspace=fitz.csRGB)
            self.assertEqual(self.render(1)["samples"], expected_original.samples)

    def test_viewport_queue_coalesces_and_is_bounded(self):
        self.open()
        first, later = [], []
        self.service.request_render(0, 1.0, None, first.append)
        for scale in [1.1, 1.2, 1.3, 1.4]:
            self.service.request_render(0, scale, None, later.append)
        for page in range(30):
            self.service.request_render(page, .1, None, lambda result: None, priority="thumbnail")
        self.assertLessEqual(self.service.queued, 10)
        self.service.cancel_pending("thumbnail")
        self.assertEqual(self.service.queued, 1)
        wait_for(lambda: bool(later))
        self.assertEqual(len(first), 1)
        self.assertEqual(len(later), 1)
        self.assertEqual(later[0]["scale"], 1.4)

    def test_page_change_preempts_and_generation_drops_old_results(self):
        self.open()
        cancelled, current = [], []
        self.service.request_render(0, 4.0, None, cancelled.append)
        self.service.request_render(1, 1.0, None, current.append)
        wait_for(lambda: bool(current))
        self.assertFalse(cancelled)
        self.assertEqual(len(self.ready), 1)
        old, new = [], []
        self.service.request_render(0, 4.0, None, old.append)
        self.service.set_document(self.path)
        self.service.request_render(2, 1.0, None, new.append)
        wait_for(lambda: bool(new))
        self.assertFalse(old)
        self.assertEqual(len(self.ready), 2)
        self.assertEqual(new[0]["generation"], 2)

    def test_missing_file_completes_pending_callbacks_with_error(self):
        completed = []
        self.service.set_document(Path(self.files.name) / "missing.pdf")
        self.service.request_render(0, 1, None, completed.append)
        wait_for(lambda: bool(completed))
        self.assertIn("error", completed[0])
        self.assertTrue(self.errors)
        self.assertFalse(self.service.busy)
        again = []
        self.service.request_render(0, 1, None, again.append)
        self.assertIn("error", again[0])
        self.assertEqual(self.service.queued, 0)

    def test_idle_document_refresh_reuses_process_and_clears_raster_cache(self):
        self.open();old=self.render()['samples'];process=self.service._process;pid=process.processId()
        replacement=Path(self.files.name)/'new-content.pdf'
        with fitz.open() as document:
            document.new_page(width=600,height=400).insert_text((60,80),'New content')
            document.save(replacement)
        old_epoch=self.service._epoch;generation=self.service.generation
        self.service.set_document(replacement,generation=generation)
        # Even a reused external generation cannot admit an old ready/result.
        self.service._message(process,{'type':'ready','generation':generation,'epoch':old_epoch})
        self.assertTrue(self.service._opening)
        wait_for(lambda:len(self.ready)==2)
        self.assertEqual(self.service._process.processId(),pid)
        self.assertNotEqual(self.render()['samples'],old)
        moved=self.path.with_name('previous-source-released.pdf')
        self.path.rename(moved);moved.rename(self.path)

    def test_idle_reopen_failure_and_reentrant_ready_recover(self):
        self.open();pid=self.service._process.processId()
        self.service.set_document(Path(self.files.name)/'absent.pdf')
        results=[];self.service.request_render(0,1,None,results.append)
        wait_for(lambda:bool(results));self.assertIn('error',results[0])
        self.assertEqual(self.service._process.processId(),pid)
        self.errors.clear();self.service.set_document(self.path)
        wait_for(lambda:len(self.ready)==2)
        self.assertNotEqual(self.service._process.processId(),pid)
        generation=self.service.generation
        def reopen_once(message):
            if message['generation']==generation+1:self.service.set_document(self.path)
        self.service.ready.connect(reopen_once)
        self.service.set_document(self.path)
        wait_for(lambda:len(self.ready)==4)
        self.assertFalse(self.service._opening);self.assertIn('samples',self.render())

    def test_profile_reply_and_page_preemption(self):
        self.open();profiles=[]
        self.service.request_text_profile(0,profiles.append)
        wait_for(lambda:bool(profiles))
        self.assertEqual(profiles[0]['profile']['body_size'],18)
        self.assertEqual(profiles[0]['profile']['body_language'],'en')
        old=[];current=[];pid=self.service._process.processId();write=self.service._write
        with patch.object(self.service,'_write',side_effect=lambda message:None if message['op']=='text_profile' else write(message)):
            self.service.request_text_profile(0,old.append)
            self.service.request_render(0,1,None,current.append)
            wait_for(lambda:bool(current))
        self.assertEqual(len(old),1);self.assertTrue(old[0]['cancelled'])
        self.assertIn('samples',current[0])
        self.assertNotEqual(self.service._process.processId(),pid)

    def test_profile_timeout_preserves_rendering_and_pending_queue_is_bounded(self):
        self.open();self.service.PROFILE_TIMEOUT_MS=50
        results=[];write=self.service._write
        with patch.object(self.service,'_write',side_effect=lambda message:None if message['op']=='text_profile' else write(message)):
            self.service.request_text_profile(0,results.append)
            for index in range(20):self.service.request_text_profile(index,lambda result:None)
            self.assertEqual(sum(j['priority']=='profile' for j in self.service._queue),1)
            self.service.cancel_pending('profile')
            wait_for(lambda:bool(results))
        self.assertIn('error',results[0]);self.assertFalse(self.errors)
        self.assertIn('samples',self.render())

    def test_fast_profile_overlap_keeps_worker_for_pages_and_new_snapshots(self):
        self.open();pid=self.service._process.processId()
        for page in (0,1,2,0,1,2):
            cancelled=[];rendered=[]
            self.service.request_text_profile(page,cancelled.append)
            self.service.request_render(page,1,None,rendered.append)
            wait_for(lambda:bool(rendered) and bool(cancelled))
            self.assertTrue(cancelled[0]['cancelled']);self.assertIn('samples',rendered[0])
            self.assertEqual(self.service._process.processId(),pid)
        cancelled=[];count=len(self.ready)
        self.service.request_text_profile(0,cancelled.append)
        self.service.set_document(self.path)
        wait_for(lambda:len(self.ready)>count and bool(cancelled))
        self.assertTrue(cancelled[0]['cancelled']);self.assertEqual(self.service._process.processId(),pid)
        self.assertIn('samples',self.render())

    def test_slow_profile_document_reopen_grace_restarts_and_rejects_old_results(self):
        self.open();pid=self.service._process.processId();old=[];current=[]
        write=self.service._write;process=self.service._process;epoch=self.service._epoch
        with patch.object(self.service,'_write',side_effect=lambda message:None if (
                message['op']=='text_profile' or (message['op']=='open' and self.service._process is process)) else write(message)):
            self.service.request_text_profile(0,old.append)
            self.service.set_document(self.path)
            self.service._message(process,{'type':'result','profile':{},'epoch':epoch,
                                           'generation':self.service.generation})
            self.service.request_render(0,1,None,current.append)
            wait_for(lambda:bool(current) and bool(old))
        self.assertEqual(len(old),1);self.assertTrue(old[0]['cancelled'])
        self.assertIn('samples',current[0]);self.assertNotEqual(self.service._process.processId(),pid)

    def test_invalid_render_reports_error_and_worker_remains_usable(self):
        self.open()
        self.assertIn("error", self.render(scale=64))
        self.assertIn("samples", self.render())

    def test_one_crash_restart_then_clear_failure(self):
        self.open()
        self.service._process.kill()
        wait_for(lambda: self.service._restarts == 1 and not self.service._opening)
        self.assertIn("samples", self.render())
        self.service._process.kill()
        wait_for(lambda: bool(self.errors))
        self.assertFalse(self.service.busy)
        self.assertIn("error", self.render())

    def test_open_and_render_deadlines_terminate_stalled_owned_worker(self):
        # A real child is left waiting on stdin, modeling a lost command or a
        # suspended/unresponsive backend. The GUI event loop must remain live.
        self.service.OPEN_TIMEOUT_MS = 200
        completed, beats = [], []
        heartbeat = QTimer()
        heartbeat.timeout.connect(lambda: beats.append(1))
        heartbeat.start(10)
        try:
            with patch.object(self.service, '_write'):
                self.service.set_document(self.path)
                self.service.request_render(0, 1, None, completed.append)
                wait_for(lambda: bool(completed), timeout=3)
            self.assertIn('超时', completed[0]['error'])
            self.assertFalse(self.service.busy)
            self.assertIsNone(self.service._process)
            self.assertGreater(len(beats), 2)
            self.service.OPEN_TIMEOUT_MS = 30_000
            self.errors.clear()
            self.open()
            self.service.JOB_TIMEOUT_MS = 100
            completed.clear()
            with patch.object(self.service, '_write'):
                self.service.request_render(0, 1, None, completed.append)
                wait_for(lambda: bool(completed), timeout=3)
            self.assertIn('超时', completed[0]['error'])
            self.assertFalse(self.service.busy)
            self.assertIsNone(self.service._process)
        finally:
            heartbeat.stop()

    def test_raster_memory_error_completes_request_without_losing_worker(self):
        self.open()
        pid = self.service._process.processId()
        original = Path.read_bytes
        def limited_read(path):
            if path.suffix == '.rgb':
                raise MemoryError()
            return original(path)
        with patch.object(Path, 'read_bytes', limited_read):
            result = self.render()
        self.assertIn('内存不足', result['error'])
        self.assertFalse(self.service.busy)
        self.assertEqual(self.service._process.processId(), pid)
        self.assertIn('samples', self.render())
        self.assertFalse(list(Path(self.service._temporary.name).rglob('*.rgb')))

    def test_password_only_through_stdin_and_cache_cleanup(self):
        encrypted = Path(self.files.name) / "encrypted.pdf"
        password = "test-password\nwith-line"
        with fitz.open(self.path) as doc:
            doc.save(encrypted, encryption=fitz.PDF_ENCRYPT_AES_256,
                     user_pw=password, owner_pw=password)
        self.open(encrypted, password)
        self.assertNotIn(password, " ".join(self.service._process.arguments()))
        self.assertIn("samples", self.render())
        root = Path(self.service._temporary.name)
        self.service.shutdown()
        self.assertFalse(root.exists())

    def test_shutdown_during_startup_and_preemption_releases_all_file_handles(self):
        # Repeated replacement deliberately leaves retired/Starting processes.
        # All of them must really exit before the caller removes its snapshots.
        for _ in range(6):
            self.service.set_document(self.path)
        wait_for(lambda: bool(self.ready) or bool(self.errors))
        self.assertFalse(self.errors)
        self.service.request_render(0, 4, None, lambda result: None)
        self.service.request_render(1, 4, None, lambda result: None)
        self.service.shutdown()
        self.assertTrue(self.service._shutdown_complete)
        self.assertFalse(self.service._retired)
        self.assertFalse(Path(self.service._temporary.name).exists())
        # On Windows this rename immediately fails if even the redirector's
        # hidden interpreter child still has MuPDF's source handle open.
        moved = self.path.with_name('released.pdf')
        self.path.rename(moved)
        moved.rename(self.path)

    def test_release_document_unlocks_file_and_service_can_open_replacement(self):
        self.open()
        original = self.render()["samples"]
        self.service.request_render(0, 4, None, lambda result: None)
        self.service.release_document()
        self.assertFalse(self.service.busy)
        self.assertFalse(self.service._closed)
        self.assertIsNone(self.service._source)
        self.assertIsNone(self.service._process)
        self.assertFalse(self.service._retired)
        # Replacing the actual opened source is a stronger Windows handle
        # assertion than inspecting a process state or mocking kill().
        replacement = self.path.with_name("replacement.pdf")
        with fitz.open() as document:
            document.new_page(width=600, height=400).insert_text((60, 80), "Saved replacement")
            document.save(replacement)
        os.replace(replacement, self.path)
        self.ready.clear()
        self.open()
        self.assertEqual(self.ready[0]["page_count"], 1)
        self.assertNotEqual(self.render()["samples"], original)
        self.assertFalse(self.errors)

    @unittest.skipUnless(os.name == 'nt', 'Windows venv redirector process tree')
    def test_venv_worker_supervises_real_interpreter_with_environment_packages(self):
        base = Path(getattr(sys, '_base_executable', sys.executable)).resolve()
        if base == Path(sys.executable).resolve() or getattr(sys, 'frozen', False):
            self.skipTest('No venv redirector in this environment')
        self.open()
        self.assertEqual(Path(self.service._process.program()).resolve(), base)
        self.assertEqual(self.service._process.arguments()[0], '-c')
        self.assertIn('samples', self.render())
        self.service.shutdown()
        self.path.unlink()

    @unittest.skipUnless(os.name == "nt", "Windows GUI interpreter handles")
    def test_windowed_interpreter_inherited_pipes(self):
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        if not pythonw.exists():
            self.skipTest("pythonw.exe unavailable")
        with patch.object(sys, "executable", str(pythonw)):
            self.open()
            self.assertIn("samples", self.render())

    @unittest.skipUnless(os.name == "nt", "Windows inherited standard handles")
    def test_rebuilds_streams_when_windowed_bootloader_sets_them_to_none(self):
        bootstrap = Path(self.files.name) / "windowed_worker.py"
        bootstrap.write_text(
            "import sys\n"
            f"sys.path.insert(0, {str(Path(__file__).parent)!r})\n"
            "import render_worker\n"
            "sys.stdin = sys.stdout = sys.stderr = None\n"
            "raise SystemExit(render_worker.main())\n", encoding="utf-8")
        requests = [
            {"op": "open", "path": str(self.path), "generation": 1,
             "output_dir": self.files.name},
            {"op": "render", "page": 0, "scale": .3, "clip": None, "job_id": 1},
            {"op": "shutdown"},
        ]
        process = subprocess.run([sys.executable, str(bootstrap)],
                                 input="".join(json.dumps(item) + "\n" for item in requests),
                                 capture_output=True, encoding="utf-8", timeout=15,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(process.returncode, 0, process.stderr)
        responses = [json.loads(line) for line in process.stdout.splitlines()]
        self.assertEqual(responses[0]["type"], "ready")
        self.assertEqual(responses[1]["width"], 180)
        self.assertEqual(Path(responses[1]["path"]).stat().st_size,
                         responses[1]["height"] * responses[1]["stride"])


if __name__ == "__main__":
    unittest.main()
