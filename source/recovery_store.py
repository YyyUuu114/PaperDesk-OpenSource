"""Per-user, crash-tolerant recovery. No Qt, PDF parser, or plugin dependency.

The UI lends an already-produced immutable render PDF; this module opens it
before returning, encrypts it off-thread, and atomically publishes a small state.
No password/API credential is accepted. Every on-disk payload uses user DPAPI.
"""
from __future__ import annotations

from collections import OrderedDict
from concurrent.futures import Future
import ctypes
from ctypes import wintypes
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import struct
import threading
import time
import uuid

CHUNK = 1024*1024
MAX_PDF = 512*1024*1024
MAX_STATE = 4*1024*1024
MAGIC = b'PDREC1\x00'
SESSION = re.compile(r'[0-9a-f]{32}\Z')
STATE = re.compile(r'state-[0-9]{20}-[0-9a-f]{32}\.rec\Z')
BLOB = re.compile(r'pdf-[0-9a-f]{32}\.rec\Z')
META_KEYS = {'source_path','display_name','dirty','page_count','encrypted','page_index','page','revision'}
DRAFT_KEYS = {'kind','page','rect','source_rect','text','size','color','rotate','initial_text',
              'initial_rect','original_size','original_color','fontname','cursor_position',
              'cursor_anchor','owned_id','selection_kind','format','mathml','renderer',
              'renderer_version','mode','target_kind','latex','extras_json','style','runs',
              'initial_style','initial_runs'}
STYLE_KEYS = {'font_family','size','color','bold','italic','underline','strikeout'}


class RecoveryError(RuntimeError):
    pass


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [('cbData',wintypes.DWORD),('pbData',ctypes.POINTER(ctypes.c_ubyte))]


class DPAPI:
    def __init__(self):
        if os.name!='nt': raise RecoveryError('自动恢复需要当前用户的 Windows 数据保护服务。')
        self.crypt=ctypes.WinDLL('Crypt32.dll',use_last_error=True,winmode=0x00000800)
        self.kernel=ctypes.WinDLL('Kernel32.dll',use_last_error=True,winmode=0x00000800)
        blob=ctypes.POINTER(_DATA_BLOB)
        self.crypt.CryptProtectData.argtypes=[blob,wintypes.LPCWSTR,blob,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,blob]
        self.crypt.CryptUnprotectData.argtypes=[blob,ctypes.c_void_p,blob,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,blob]
        self.crypt.CryptProtectData.restype=self.crypt.CryptUnprotectData.restype=wintypes.BOOL
        self.kernel.LocalFree.argtypes=[ctypes.c_void_p];self.kernel.LocalFree.restype=ctypes.c_void_p

    def _apply(self,data,entropy,decrypt):
        raw=ctypes.create_string_buffer(data);extra=ctypes.create_string_buffer(entropy)
        incoming=_DATA_BLOB(len(data),ctypes.cast(raw,ctypes.POINTER(ctypes.c_ubyte)))
        additional=_DATA_BLOB(len(entropy),ctypes.cast(extra,ctypes.POINTER(ctypes.c_ubyte)))
        output=_DATA_BLOB()
        fn=self.crypt.CryptUnprotectData if decrypt else self.crypt.CryptProtectData
        if not fn(ctypes.byref(incoming),None,ctypes.byref(additional),None,None,1,ctypes.byref(output)):
            raise RecoveryError('当前 Windows 用户无法保护或读取恢复数据。')
        try: return ctypes.string_at(output.pbData,output.cbData)
        finally: self.kernel.LocalFree(output.pbData)

    def protect(self,data,entropy): return self._apply(data,entropy,False)
    def unprotect(self,data,entropy): return self._apply(data,entropy,True)


def _draft_style(value):
    if not isinstance(value,dict) or set(value)!=STYLE_KEYS:
        raise ValueError
    family,size,color=value['font_family'],value['size'],value['color']
    if (not isinstance(family,str) or not 0<len(family)<=120 or '\x00' in family
            or type(size) not in (int,float) or not math.isfinite(size) or not 4<=size<=300
            or not isinstance(color,list) or len(color)!=3
            or not all(type(n) in (int,float) and 0<=n<=1 for n in color)
            or any(type(value[key]) is not bool for key in ('bold','italic','underline','strikeout'))):
        raise ValueError


def _draft_runs(runs,text):
    if not isinstance(text,str) or not isinstance(runs,list) or len(runs)>2000:
        raise ValueError
    last=0
    for run in runs:
        if not isinstance(run,dict) or set(run)!={'start','end','style'}:
            raise ValueError
        start,end=run['start'],run['end']
        if type(start) is not int or type(end) is not int or not last<=start<end<=len(text):
            raise ValueError
        _draft_style(run['style'])
        last=end


def _validate_fields(value,allowed,*,allow_extras=True):
    if not isinstance(value,dict) or set(value)-allowed:
        raise ValueError
    if allowed is DRAFT_KEYS and set(value)&{'style','runs','initial_style','initial_runs'}:
        for key in ('rect','source_rect','initial_rect'):
            if key not in value:
                continue
            rect=value[key]
            if (not isinstance(rect,list) or len(rect)!=4
                    or not all(type(n) in (int,float) and math.isfinite(n) for n in rect)
                    or not rect[0]<rect[2] or not rect[1]<rect[3]):
                raise ValueError
        if value.get('kind')=='inline':
            required={'style','runs','initial_style','initial_runs','rect','source_rect',
                      'initial_rect','text','initial_text','page','selection_kind'}
            if (not required<=set(value) or value['selection_kind'] not in ('text','newtext')
                    or type(value['page']) is not int or value['page']<0
                    or any(type(value[key]) is not int or value[key]<0
                           for key in ('cursor_position','cursor_anchor') if key in value)):
                raise ValueError
    for key, item in value.items():
        if allowed is DRAFT_KEYS and key in ('style','initial_style'):
            _draft_style(item)
        elif allowed is DRAFT_KEYS and key in ('runs','initial_runs'):
            _draft_runs(item,value.get('initial_text' if key=='initial_runs' else 'text'))
        elif allowed is DRAFT_KEYS and key=='extras_json':
            if not allow_extras or not isinstance(item,str):
                raise ValueError
            extras=json.loads(item)
            if not isinstance(extras,list) or len(extras)>32:
                raise ValueError
            for draft in extras:
                _validate_fields(draft,DRAFT_KEYS,allow_extras=False)
        elif isinstance(item,dict) or (isinstance(item,list) and any(isinstance(x,(dict,list)) for x in item)):
            raise ValueError


def _json_copy(value,allowed,label):
    if not isinstance(value,dict) or set(value)-allowed:
        raise RecoveryError(f'{label}字段无效；不能传入密码、凭据或界面对象。')
    try:
        encoded=json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
        if len(encoded)>MAX_STATE//2: raise ValueError
        decoded=json.loads(encoded)
        _validate_fields(decoded,allowed)
        return decoded
    except (TypeError,ValueError,OverflowError,RecursionError,MemoryError):
        raise RecoveryError(f'{label}无法安全序列化或过大。') from None


def _lease(path):
    import msvcrt
    stream=open(path,'a+b')
    if stream.seek(0,2)==0: stream.write(b'0');stream.flush()
    stream.seek(0)
    try: msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        stream.close();return None
    return stream


class RecoveryStore:
    def __init__(self,root,*,max_pdf_bytes=MAX_PDF):
        self.root=Path(root).resolve()
        self.root.mkdir(parents=True,exist_ok=True)
        self._crypto=DPAPI()
        self.max_pdf_bytes=int(max_pdf_bytes)
        self._condition=threading.Condition()
        self._pending=OrderedDict()
        self._sessions={}
        self._latest={}
        self._generation={}
        self._retired=set()
        self._active=False
        self._stopping=False
        self._thread=threading.Thread(target=self._run,name='PaperDesk recovery',daemon=True)
        self._thread.start()

    def _directory(self,session_id):
        if not isinstance(session_id,str) or not SESSION.fullmatch(session_id):
            raise RecoveryError('恢复会话标识无效。')
        directory=self.root/session_id
        if directory.resolve().parent!=self.root or directory.is_symlink():
            raise RecoveryError('恢复路径不在指定目录内。')
        return directory

    def _file(self,directory,name,pattern):
        if not pattern.fullmatch(name): raise RecoveryError('恢复文件标识无效。')
        path=directory/name
        if path.resolve().parent!=directory.resolve() or path.is_symlink():
            raise RecoveryError('恢复文件路径无效。')
        return path

    def begin_session(self):
        with self._condition:
            if self._stopping: raise RecoveryError('恢复服务已关闭。')
            session_id=uuid.uuid4().hex
            directory=self._directory(session_id);directory.mkdir()
            lock=_lease(directory/'owner.lock')
            if lock is None: raise RecoveryError('不能锁定恢复会话。')
            self._sessions[session_id]=lock
            self._generation[session_id]=0
            return session_id

    def checkpoint_file(self,session_id,revision,path,metadata,draft=None):
        """Open a read lease NOW; queue encryption, never touch a live fitz.Doc."""
        meta=_json_copy(metadata,META_KEYS,'文档恢复信息')
        draft=None if draft is None else _json_copy(draft,DRAFT_KEYS,'文字草稿')
        if not isinstance(revision,int) or revision<0: raise RecoveryError('文档版本无效。')
        source=open(path,'rb')
        try:
            size=os.fstat(source.fileno()).st_size
            if not 5<=size<=self.max_pdf_bytes or source.read(5)!=b'%PDF-':
                raise RecoveryError('恢复快照不是有效 PDF，或超过恢复大小限制。')
            source.seek(0)
            return self._enqueue(session_id,revision,source,meta,draft)
        except BaseException:
            source.close();raise

    def update_draft(self,session_id,revision,metadata,draft):
        meta=_json_copy(metadata,META_KEYS,'文档恢复信息')
        draft=None if draft is None else _json_copy(draft,DRAFT_KEYS,'文字草稿')
        if not isinstance(revision,int) or revision<0: raise RecoveryError('文档版本无效。')
        return self._enqueue(session_id,revision,None,meta,draft)

    def _enqueue(self,session_id,revision,source,meta,draft):
        if meta.get('revision',revision)!=revision:
            raise RecoveryError('恢复信息与文档版本不一致。')
        future=Future()
        with self._condition:
            if self._stopping or session_id not in self._sessions or session_id in self._retired:
                raise RecoveryError('恢复会话已结束。')
            previous=self._pending.get(session_id)
            if previous:
                if source is None and previous['revision']!=revision:
                    raise RecoveryError('草稿与待写文档版本不一致，请等待新快照。')
                if source is None:
                    source=previous['source'];previous['source']=None
                elif previous['source']:
                    previous['source'].close()
                previous['future'].cancel()
            self._pending[session_id]={'session':session_id,'revision':revision,'source':source,
                'meta':meta,'draft':draft,'future':future,'discard':False}
            self._condition.notify_all()
        return future

    def discard(self,session_id):
        """Explicit save/discard decision only; never called merely by close()."""
        directory=self._directory(session_id)
        future=Future()
        with self._condition:
            if self._stopping: raise RecoveryError('恢复服务已关闭。')
            if session_id not in self._sessions:
                lock=_lease(directory/'owner.lock')
                if lock is None: raise RecoveryError('此恢复会话仍由另一个进程使用。')
                self._sessions[session_id]=lock
            self._retired.add(session_id)
            previous=self._pending.pop(session_id,None)
            if previous:
                if previous['source']: previous['source'].close()
                previous['future'].cancel()
            self._pending[session_id]={'session':session_id,'source':None,'future':future,'discard':True}
            self._condition.notify_all()
        return future

    def _stage(self,name):
        """Fault-injection seam for subprocess tests; no production callback."""

    def _entropy(self,session_id,name,index=0):
        return b'PaperDeskRecovery1\0'+session_id.encode()+b'\0'+name.encode()+struct.pack('<Q',index)

    def _write_pdf(self,session_id,source):
        directory=self._directory(session_id)
        name='pdf-'+uuid.uuid4().hex+'.rec';target=directory/name;temp=directory/(name+'.part')
        digest=hashlib.sha256();size=0;stat=os.fstat(source.fileno())
        try:
            with open(temp,'xb') as stream:
                stream.write(MAGIC)
                index=0
                while chunk:=source.read(CHUNK):
                    size+=len(chunk)
                    if size>self.max_pdf_bytes: raise RecoveryError('恢复快照超过大小限制。')
                    digest.update(chunk)
                    encrypted=self._crypto.protect(chunk,self._entropy(session_id,name,index))
                    stream.write(struct.pack('<I',len(encrypted)));stream.write(encrypted)
                    self._stage('pdf_chunk_written');index+=1
                stream.write(struct.pack('<I',0));stream.flush();os.fsync(stream.fileno())
            after=os.fstat(source.fileno())
            if size!=stat.st_size or (stat.st_size,stat.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
                raise RecoveryError('快照在复制期间发生变化。')
            self._stage('pdf_flushed')
            os.replace(temp,target)
            self._stage('pdf_published')
            return {'name':name,'size':size,'sha256':digest.hexdigest()}
        finally:
            if temp.exists(): temp.unlink()

    def _write_state(self,request,pdf):
        sid=request['session'];directory=self._directory(sid)
        self._generation[sid]=self._generation.get(sid,0)+1
        generation=self._generation[sid]
        name=f'state-{generation:020d}-{uuid.uuid4().hex}.rec'
        state={'schema':1,'session_id':sid,'revision':request['revision'],'generation':generation,
               'created_ns':time.time_ns(),'pdf':pdf,'metadata':request['meta'],'draft':request['draft']}
        data=json.dumps(state,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
        if len(data)>MAX_STATE-65536: raise RecoveryError('恢复状态过大。')
        encrypted=self._crypto.protect(data,self._entropy(sid,name))
        temp=directory/(name+'.part');target=directory/name
        try:
            with open(temp,'xb') as stream:
                stream.write(encrypted);self._stage('state_written')
                stream.flush();os.fsync(stream.fileno())
            # Verify the actual bytes that will become visible to recovery.
            if self._crypto.unprotect(temp.read_bytes(),self._entropy(sid,name))!=data:
                raise RecoveryError('恢复记录校验失败。')
            self._stage('state_flushed')
            os.replace(temp,target)
            self._stage('state_published')
            self._latest[sid]=state
            self._prune(sid)
            return {'session_id':sid,'revision':state['revision'],'generation':generation,'created_ns':state['created_ns']}
        finally:
            if temp.exists(): temp.unlink()

    def _state_files(self,sid):
        directory=self._directory(sid)
        return sorted((p for p in directory.glob('state-*.rec') if STATE.fullmatch(p.name)),reverse=True)

    def _read_state(self,sid,path):
        directory=self._directory(sid);path=self._file(directory,path.name,STATE)
        if path.stat().st_size>MAX_STATE: raise RecoveryError('恢复记录过大。')
        data=self._crypto.unprotect(path.read_bytes(),self._entropy(sid,path.name))
        state=json.loads(data)
        if state.get('schema')!=1 or state.get('session_id')!=sid:
            raise RecoveryError('恢复记录版本或会话无效。')
        _json_copy(state['metadata'],META_KEYS,'文档恢复信息')
        if state['draft'] is not None: _json_copy(state['draft'],DRAFT_KEYS,'文字草稿')
        pdf=state['pdf'];self._file(directory,pdf['name'],BLOB)
        if not 5<=pdf['size']<=self.max_pdf_bytes: raise RecoveryError('恢复 PDF 大小无效。')
        return state

    def _read_pdf(self,sid,pdf,collect=True):
        path=self._file(self._directory(sid),pdf['name'],BLOB)
        output=io.BytesIO() if collect else None;digest=hashlib.sha256();size=0
        with open(path,'rb') as stream:
            if stream.read(len(MAGIC))!=MAGIC: raise RecoveryError('恢复 PDF 文件头损坏。')
            index=0
            while True:
                header=stream.read(4)
                if len(header)!=4: raise RecoveryError('恢复 PDF 不完整。')
                length=struct.unpack('<I',header)[0]
                if not length:
                    if stream.read(1): raise RecoveryError('恢复 PDF 尾部无效。')
                    break
                if length>CHUNK+65536: raise RecoveryError('恢复 PDF 分块过大。')
                encoded=stream.read(length)
                if len(encoded)!=length: raise RecoveryError('恢复 PDF 分块不完整。')
                chunk=self._crypto.unprotect(encoded,self._entropy(sid,pdf['name'],index))
                size+=len(chunk)
                if size>pdf['size']: raise RecoveryError('恢复 PDF 长度无效。')
                digest.update(chunk)
                if output is not None: output.write(chunk)
                index+=1
        if size!=pdf['size'] or digest.hexdigest()!=pdf['sha256']:
            raise RecoveryError('恢复 PDF 校验失败。')
        return output.getvalue() if output is not None else None

    def load(self,session_id):
        """Explicit restore; returns bytes in RAM, never writes over an original."""
        directory=self._directory(session_id)
        lock=None
        if session_id not in self._sessions:
            lock=_lease(directory/'owner.lock')
            if lock is None: raise RecoveryError('此恢复会话仍在另一个进程中编辑。')
        try:
            for path in self._state_files(session_id):
                try:
                    state=self._read_state(session_id,path)
                    data=self._read_pdf(session_id,state['pdf'])
                    return {**state,'pdf_bytes':data}
                except (OSError,ValueError,KeyError,TypeError,RecoveryError): continue
            raise RecoveryError('没有可读取的完整恢复点；原 PDF 未修改。')
        finally:
            if lock: lock.close()

    def list_recoverable(self):
        """Decrypt small manifests only. Skip live sessions, never load PDFs here."""
        result=[]
        for directory in self.root.iterdir():
            if not directory.is_dir() or not SESSION.fullmatch(directory.name): continue
            sid=directory.name
            if sid in self._sessions: continue
            try:
                directory=self._directory(sid)
                lock=_lease(directory/'owner.lock')
                if lock is None: continue
                try:
                    for path in self._state_files(sid):
                        try:
                            state=self._read_state(sid,path)
                            if not self._file(directory,state['pdf']['name'],BLOB).is_file(): continue
                            result.append({k:state[k] for k in ('session_id','revision','generation','created_ns','metadata')})
                            break
                        except (OSError,ValueError,KeyError,TypeError,RecoveryError): continue
                finally: lock.close()
            except (OSError,RecoveryError): continue
        return sorted(result,key=lambda s:s['created_ns'],reverse=True)

    def _prune(self,sid):
        # Two complete published states survive. Orphans/old ciphertext are
        # removed only after publication; a crash during pruning loses no head.
        directory=self._directory(sid);files=self._state_files(sid)
        try:
            keep=files[:2]
            referenced={self._read_state(sid,p)['pdf']['name'] for p in keep}
            for path in files[2:]: self._file(directory,path.name,STATE).unlink(missing_ok=True)
            for path in directory.glob('pdf-*.rec'):
                if BLOB.fullmatch(path.name) and path.name not in referenced:
                    self._file(directory,path.name,BLOB).unlink(missing_ok=True)
        except (OSError,ValueError,KeyError,RecoveryError): pass

    def _delete(self,sid):
        directory=self._directory(sid)
        # Known files only, no recursive deletion of arbitrary user directories.
        for path in directory.iterdir():
            if STATE.fullmatch(path.name) or BLOB.fullmatch(path.name) or path.name.endswith('.rec.part'):
                if path.resolve().parent!=directory or path.is_symlink(): raise RecoveryError('恢复文件路径无效。')
                path.unlink()
        with self._condition:
            lock=self._sessions.pop(sid,None)
            if lock: lock.close()
        (directory/'owner.lock').unlink(missing_ok=True)
        try: directory.rmdir()
        except OSError: pass
        self._latest.pop(sid,None)
        return True

    def _run(self):
        try:
            while True:
                with self._condition:
                    self._condition.wait_for(lambda:self._pending or self._stopping)
                    if not self._pending and self._stopping: return
                    _,request=self._pending.popitem(last=False);self._active=True
                future=request['future']
                try:
                    if request['discard']: result=self._delete(request['session'])
                    else:
                        if request['source']:
                            pdf=self._write_pdf(request['session'],request['source'])
                            self._read_pdf(request['session'],pdf,collect=False)
                            self._stage('pdf_verified')
                        else:
                            latest=self._latest.get(request['session'])
                            if not latest or latest['revision']!=request['revision']:
                                raise RecoveryError('草稿尚无对应版本的完整 PDF 恢复点。')
                            pdf=latest['pdf']
                        result=self._write_state(request,pdf)
                    if not future.cancelled(): future.set_result(result)
                except BaseException as exc:
                    if not future.cancelled():
                        message=str(exc) if isinstance(exc,RecoveryError) else f'恢复写入失败（{type(exc).__name__}，错误码 {getattr(exc,"errno",0) or 0}）。'
                        future.set_exception(RecoveryError(message))
                finally:
                    if request['source']: request['source'].close()
                    with self._condition:
                        self._active=False;self._condition.notify_all()
        finally:
            with self._condition:
                for lock in self._sessions.values(): lock.close()
                self._sessions.clear()
                self._condition.notify_all()

    def flush(self,timeout=2.0):
        deadline=time.monotonic()+max(0,timeout)
        with self._condition:
            while self._active or self._pending:
                remaining=deadline-time.monotonic()
                if remaining<=0: return False
                self._condition.wait(remaining)
            return True

    def close(self,timeout=2.0):
        with self._condition:
            self._stopping=True;self._condition.notify_all()
        self._thread.join(max(0,timeout))
        return not self._thread.is_alive()
