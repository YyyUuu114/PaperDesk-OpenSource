"""DPAPI recovery and actual killed-writer tests, entirely under task QA root."""
import errno
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import pymupdf as fitz
from engine import PDFEngine
from recovery_store import RecoveryStore,RecoveryError

QA=Path(__file__).resolve().parents[1]/'.build/qa/recovery_store'
QA.mkdir(parents=True,exist_ok=True)


def pdf(path,text,password=None,payload=False):
    with fitz.open() as doc:
        doc.new_page().insert_text((40,70),text)
        if payload: doc.embfile_add('synthetic.bin',os.urandom(2*1024*1024))
        kw={'encryption':fitz.PDF_ENCRYPT_AES_256,'owner_pw':password,'user_pw':password} if password else {}
        doc.save(path,**kw)
    return Path(path).read_bytes()


def metadata(revision):
    return {'display_name':'synthetic.pdf','source_path':'D:/synthetic-not-a-real-document.pdf',
            'revision':revision,'page':0,'dirty':True}


def next_line(process,timeout=15):
    results=queue.Queue()
    threading.Thread(target=lambda:results.put(process.stdout.readline()),daemon=True).start()
    result=results.get(timeout=timeout)
    if not result: raise AssertionError('Child exited without reaching the requested stage: '+process.stderr.read())
    return json.loads(result)


def start_child(mode,folder,stage):
    # Bypass the Windows venv redirector so Popen.pid is the writer itself.
    environment=os.environ.copy()
    environment['__PYVENV_LAUNCHER__']=sys.executable
    return subprocess.Popen([getattr(sys,'_base_executable',sys.executable),__file__,
        '--kill-child',mode,str(folder),stage],env=environment,
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)


def stage_message(name):
    print(json.dumps({'stage':name,'pid':os.getpid()}),flush=True)
    sys.stdin.read(1)


def kill_child(mode,root,stage):
    root=Path(root)
    if mode=='recovery':
        class GatedStore(RecoveryStore):
            armed=False
            def _stage(self,name):
                if self.armed and name==stage:
                    stage_message(name)
        store=GatedStore(root/'recoveries');sid=store.begin_session()
        store.checkpoint_file(sid,1,root/'one.pdf',metadata(1),{'kind':'inline','text':'old draft'}).result(15)
        print(json.dumps({'session':sid}),flush=True)
        store.armed=True
        store.checkpoint_file(sid,2,root/'two.pdf',metadata(2),{'kind':'inline','text':'new draft'}).result(30)
        store.close()
    else:
        class GatedEngine(PDFEngine):
            def _atomic_save_stage(self,name,temporary,target):
                if name==stage:
                    stage_message(name)
        engine=GatedEngine();engine.open(root/'target.pdf')
        engine.add_text(0,(40,100,300,150),'new complete revision',size=12)
        if stage=='writing':
            # Real MuPDF output into a real file; pause after an actual partial
            # write instead of just killing before/after Document.save().
            class GateFile:
                # Hide .name: PyMuPDF otherwise bypasses the stream and writes
                # directly to that path, preventing a genuine mid-write gate.
                def __init__(self,stream):self.stream=stream
                def seek(self,*args):return self.stream.seek(*args)
                def tell(self):return self.stream.tell()
                def write(self,data):
                    if len(data)>20:
                        self.stream.write(data[:len(data)//2]);self.stream.flush()
                        stage_message('writing')
                        return len(data)//2+self.stream.write(data[len(data)//2:])
                    return self.stream.write(data)
            class DocumentProxy:
                def __getattr__(self,name):return getattr(engine.doc,name)
                def __len__(self):return len(engine.doc)
                def save(self,path,**kwargs):
                    with open(path,'w+b') as stream:engine.doc.save(GateFile(stream),**kwargs)
            engine._write_atomic(DocumentProxy(),root/'target.pdf',engine._source_fingerprint)
        else:engine.save()


@unittest.skipUnless(os.name=='nt','Real current-user DPAPI and Windows process termination required')
class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=QA)
        self.root=Path(self.temp.name);self.store=RecoveryStore(self.root/'store')
        self.one=pdf(self.root/'one.pdf','original')
        self.two=pdf(self.root/'two.pdf','changed')

    def tearDown(self):
        self.store.close(5);self.temp.cleanup()

    def test_draft_only_reuses_pdf_and_never_writes_plaintext(self):
        sid=self.store.begin_session()
        self.store.checkpoint_file(sid,1,self.root/'one.pdf',metadata(1)).result(10)
        for i in range(4):
            self.store.update_draft(sid,1,metadata(1),{'kind':'inline','text':f'private draft {i}'}).result(10)
        point=self.store.load(sid)
        self.assertEqual(point['pdf_bytes'],self.one)
        self.assertEqual(point['draft']['text'],'private draft 3')
        self.assertEqual(len(list((self.store.root/sid).glob('pdf-*.rec'))),1)
        self.assertEqual(len(list((self.store.root/sid).glob('state-*.rec'))),2)
        for path in (self.store.root/sid).glob('*.rec'):
            self.assertNotIn(b'private draft',path.read_bytes())
            self.assertNotIn(b'%PDF-',path.read_bytes())
        with self.assertRaises(RecoveryError):
            self.store.update_draft(sid,1,{'password':'not-real'},None)

    def test_rich_draft_round_trip_and_rejects_invalid_nested_fields(self):
        sid = self.store.begin_session()
        style = dict(font_family='Arial', size=13., color=[0., 0., 0.], bold=False,
                     italic=False, underline=False, strikeout=False)
        bold = dict(style, bold=True)
        rect = [20., 30., 210., 130.]
        draft = dict(kind='inline', selection_kind='text', page=0, text='A😀B',
                     initial_text='A😀B', rect=rect, source_rect=rect, initial_rect=rect,
                     style=style, initial_style=style, initial_runs=[dict(start=0,end=3,style=style)],
                     runs=[dict(start=0,end=1,style=style), dict(start=1,end=3,style=bold)])
        self.store.checkpoint_file(sid,1,self.root/'one.pdf',metadata(1),draft).result(10)
        self.assertEqual(self.store.load(sid)['draft'],draft)
        for bad in (
            dict(draft, style=dict(style, credential='forbidden')),
            dict(draft, runs=[dict(start=1,end=4,style=style)]),
            dict(draft, runs=[dict(start=0,end=2,style=style), dict(start=1,end=3,style=bold)]),
            dict(draft, rect=[0,1,0,2]),
            dict(draft, initial_style=dict(style,color=[0,1])),
            dict(draft, extras_json='[{"password":"forbidden"}]'),
        ):
            with self.subTest(bad=bad), self.assertRaises(RecoveryError):
                self.store.update_draft(sid,1,metadata(1),bad)
        self.assertEqual(self.store.load(sid)['draft'],draft)

    def test_corrupt_latest_manifest_falls_back_with_older_generation(self):
        sid=self.store.begin_session()
        old=self.store.checkpoint_file(sid,1,self.root/'one.pdf',metadata(1)).result(10)
        latest=self.store.checkpoint_file(sid,2,self.root/'two.pdf',metadata(2)).result(10)
        files=sorted((self.store.root/sid).glob('state-*.rec'))
        files[-1].write_bytes(b'torn ciphertext')
        point=self.store.load(sid)
        self.assertEqual(point['generation'],old['generation'])
        self.assertLess(point['generation'],latest['generation'])
        self.assertEqual(point['pdf_bytes'],self.one)

    def test_write_failure_keeps_previous_point_and_wrong_revision_is_rejected(self):
        sid=self.store.begin_session()
        self.store.checkpoint_file(sid,1,self.root/'one.pdf',metadata(1)).result(10)
        with patch('recovery_store.os.fsync',side_effect=OSError(errno.ENOSPC,'synthetic full disk')):
            with self.assertRaises(RecoveryError):
                self.store.checkpoint_file(sid,2,self.root/'two.pdf',metadata(2)).result(10)
        self.assertEqual(self.store.load(sid)['pdf_bytes'],self.one)
        with self.assertRaises(RecoveryError):self.store.update_draft(sid,2,metadata(2),{'text':'wrong'}).result(10)

    def test_corrupt_latest_pdf_falls_back_and_all_corrupt_is_reported(self):
        sid=self.store.begin_session()
        self.store.checkpoint_file(sid,1,self.root/'one.pdf',metadata(1)).result(10)
        self.store.checkpoint_file(sid,2,self.root/'two.pdf',metadata(2)).result(10)
        point=self.store.load(sid)
        (self.store.root/sid/point['pdf']['name']).write_bytes(b'torn encrypted PDF')
        point=self.store.load(sid)
        self.assertEqual(point['revision'],1);self.assertEqual(point['pdf_bytes'],self.one)
        (self.store.root/sid/point['pdf']['name']).write_bytes(b'also torn')
        with self.assertRaises(RecoveryError):self.store.load(sid)
        self.assertEqual((self.root/'one.pdf').read_bytes(),self.one)
        self.assertEqual((self.root/'two.pdf').read_bytes(),self.two)

    def test_memory_failure_releases_source_and_worker_accepts_next_checkpoint(self):
        sid=self.store.begin_session()
        self.store.checkpoint_file(sid,1,self.root/'one.pdf',metadata(1)).result(10)
        with patch.object(self.store._crypto,'protect',side_effect=MemoryError):
            with self.assertRaises(RecoveryError):
                self.store.checkpoint_file(sid,2,self.root/'two.pdf',metadata(2)).result(10)
            self.assertTrue(self.store.flush(5))
        self.assertEqual(self.store.load(sid)['pdf_bytes'],self.one)
        # Windows deletion proves the failed request no longer holds its input.
        (self.root/'two.pdf').unlink();(self.root/'two.pdf').write_bytes(self.two)
        self.store.checkpoint_file(sid,2,self.root/'two.pdf',metadata(2)).result(10)
        self.assertEqual(self.store.load(sid)['pdf_bytes'],self.two)

    def test_other_live_instance_is_not_offered_or_discarded(self):
        sid=self.store.begin_session()
        self.store.checkpoint_file(sid,1,self.root/'one.pdf',metadata(1)).result(10)
        other=RecoveryStore(self.store.root)
        try:
            self.assertEqual(other.list_recoverable(),[])
            with self.assertRaises(RecoveryError):other.load(sid)
            with self.assertRaises(RecoveryError):other.discard(sid)
            self.store.close(5)
            self.assertEqual(other.list_recoverable()[0]['session_id'],sid)
            self.assertEqual(other.load(sid)['pdf_bytes'],self.one)
            other.discard(sid).result(10)
            self.assertEqual(other.list_recoverable(),[])
        finally:other.close(5)

    def test_encrypted_pdf_recovery_requires_password_and_forces_save_as(self):
        secret='only-a-synthetic-test-password'
        encrypted=pdf(self.root/'encrypted.pdf','protected text',password=secret)
        sid=self.store.begin_session()
        self.store.checkpoint_file(sid,1,self.root/'encrypted.pdf',metadata(1),{'text':'private draft'}).result(10)
        point=self.store.load(sid);self.assertEqual(point['pdf_bytes'],encrypted)
        engine=PDFEngine();engine.new();before=engine.doc
        try:
            with self.assertRaises(ValueError):engine.restore_recovery(point['pdf_bytes'])
            self.assertIs(before,engine.doc)
            engine.restore_recovery(point['pdf_bytes'],secret)
            self.assertTrue(engine.dirty);self.assertEqual(engine.path,'');self.assertEqual(engine.source_path,'')
            with self.assertRaises(ValueError):engine.save()
            self.assertIn('protected text',engine.extract_text(0))
        finally:engine.doc.close()
        for path in (self.store.root/sid).glob('*.rec'): self.assertNotIn(secret.encode(),path.read_bytes())

    def test_pending_checkpoint_keeps_latest_matching_draft(self):
        entered=threading.Event();release=threading.Event()
        def gate(name):
            if name=='pdf_chunk_written' and not entered.is_set():entered.set();release.wait(10)
        self.store._stage=gate
        sid=self.store.begin_session()
        first=self.store.checkpoint_file(sid,1,self.root/'one.pdf',metadata(1))
        self.assertTrue(entered.wait(5))
        second=self.store.checkpoint_file(sid,2,self.root/'two.pdf',metadata(2))
        third=self.store.update_draft(sid,2,metadata(2),{'text':'latest draft'})
        self.assertTrue(second.cancelled());self.assertFalse(self.store.flush(.01))
        release.set();first.result(10);third.result(10)
        point=self.store.load(sid)
        self.assertEqual(point['revision'],2);self.assertEqual(point['pdf_bytes'],self.two)
        self.assertEqual(point['draft']['text'],'latest draft')

    def test_actual_process_kill_during_recovery_publication(self):
        stages=('pdf_chunk_written','pdf_flushed','pdf_published','pdf_verified','state_written','state_flushed','state_published')
        for stage in stages:
            with self.subTest(stage=stage):
                folder=self.root/stage;folder.mkdir()
                pdf(folder/'one.pdf','old');pdf(folder/'two.pdf','new',payload=True)
                process=start_child('recovery',folder,stage)
                try:
                    sid=next_line(process)['session'];message=next_line(process)
                    self.assertEqual(message['stage'],stage);self.assertEqual(message['pid'],process.pid)
                    process.kill();process.wait(10)
                    self.assertNotEqual(process.returncode,0)
                    reader=RecoveryStore(folder/'recoveries')
                    try:
                        self.assertEqual(reader.list_recoverable()[0]['session_id'],sid)
                        point=reader.load(sid)
                        expected=2 if stage=='state_published' else 1
                        self.assertEqual(point['revision'],expected)
                        self.assertEqual(point['draft']['text'],'new draft' if expected==2 else 'old draft')
                        with fitz.open(stream=point['pdf_bytes'],filetype='pdf') as check:self.assertEqual(len(check),1)
                    finally:reader.close(5)
                finally:
                    if process.poll() is None:process.kill();process.wait(10)
                    process.stdin.close();process.stdout.close();process.stderr.close()

    def test_actual_process_kill_during_atomic_save(self):
        stages=('temporary_created','writing','written','flushed','validated','before_replace','replaced')
        for stage in stages:
            with self.subTest(stage=stage):
                folder=self.root/('save-'+stage);folder.mkdir()
                old=pdf(folder/'target.pdf','old complete revision')
                process=start_child('save',folder,stage)
                try:
                    message=next_line(process)
                    self.assertEqual(message['stage'],stage);self.assertEqual(message['pid'],process.pid)
                    process.kill();process.wait(10)
                    actual=(folder/'target.pdf').read_bytes()
                    if stage!='replaced':self.assertEqual(actual,old)
                    with fitz.open(folder/'target.pdf') as check:
                        self.assertEqual(len(check),1)
                        if stage=='replaced':self.assertIn('new complete revision',check[0].get_text().replace('\xa0',' '))
                finally:
                    if process.poll() is None:process.kill();process.wait(10)
                    process.stdin.close();process.stdout.close();process.stderr.close()


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--kill-child':kill_child(*sys.argv[2:])
    else:unittest.main()
