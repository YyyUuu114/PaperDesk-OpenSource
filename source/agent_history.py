"""Human-readable PDF companion transcripts. Reading a transcript has no side effects."""
from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
from uuid import uuid4

from PySide6.QtCore import QLockFile
from agent_context import REGION_TAG_TEXT, region_coordinates


class HistoryError(ValueError):
    """History is unreadable or could not be saved. The caller retains its draft."""


class HistoryConflict(HistoryError):
    """The on-disk version changed since discovery or the preceding save."""


@dataclass
class HistorySession:
    path: Path
    messages: list = field(default_factory=list)
    notes: str = ''
    _version: tuple = field(default=(), repr=False)
    _owner: Path | None = field(default=None, repr=False)


_MAX_BYTES = 16 * 1024 * 1024
_HEADER = '<!-- PaperDesk Agent History v1 '
_TITLE = '# Agent 会话记录'
_LABELS = {'notes': '导入笔记', 'user': '用户', 'assistant': '助手'}
_SERVICES = ('openai', 'deepseek')


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def _read(path):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or path.is_symlink():
        raise HistoryError('请选择普通 Markdown 文件。')
    if before.st_size > _MAX_BYTES:
        raise HistoryError('会话文件超过 16 MiB。')
    with path.open('rb') as stream:
        data = stream.read(_MAX_BYTES + 1)
        after = _identity(os.fstat(stream.fileno()))
    if _identity(before) != after or after != _identity(path.lstat()) or len(data) != after[2]:
        raise HistoryConflict('读取期间文件已变化，请重新打开。')
    return data, (*after, hashlib.sha256(data).digest())


def _decode(data):
    try:
        value = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        raise HistoryError('会话文件需要使用 UTF-8 编码。') from None
    if '\0' in value:
        raise HistoryError('文件中包含无效文本。')
    return value


def _metadata(message):
    fields = {}
    if message.get('role') == 'assistant' and message.get('local_edit') is True:
        fields['local_edit'] = True
    if 'tags' in message:
        tags = message['tags']
        if not isinstance(tags, list):
            raise HistoryError('会话标签需要使用列表。')
        fields['tags'] = []
        for tag in tags:
            if (not isinstance(tag, dict) or type(tag.get('page')) is not int or tag['page'] < 1
                    or not isinstance(tag.get('text'), str)):
                raise HistoryError('会话标签需要页码和文字。')
            if tag.get('kind') == 'region':
                try:
                    coords = region_coordinates(tag.get('rect'))
                except ValueError as error:
                    raise HistoryError(str(error)) from None
                fields['tags'].append({'kind': 'region', 'page': tag['page'],
                                       'rect': list(coords), 'text': REGION_TAG_TEXT})
            else:
                fields['tags'].append({'page': tag['page'], 'text': tag['text']})
            saved = fields['tags'][-1]
            if 'rects' in tag and tag.get('kind') != 'region':
                rects = tag['rects']
                if not isinstance(rects, (list, tuple)) or not 1 <= len(rects) <= 4096:
                    raise HistoryError('文字标记范围无效。')
                try:
                    saved['rects'] = [list(region_coordinates(r)) for r in rects]
                except ValueError as exc:
                    raise HistoryError(str(exc)) from None
            key = tag.get('page_key')
            if isinstance(key, str) and re.fullmatch(r'(id|stream):[a-f0-9]{64}', key):
                saved['page_key'] = key
            if tag.get('detached') is True:
                saved['detached'] = True
    if 'attachment' in message:
        if message['attachment'] not in ('page', 'pdf', 'md', 'none'):
            raise HistoryError('会话附件类型无效。')
        fields['attachment'] = message['attachment']
        if message.get('delivery') in ('blocked', 'text', 'index'):
            fields['delivery'] = message['delivery']
    if message.get('origin_service') in _SERVICES:
        fields['origin_service'] = message['origin_service']
    if (message.get('role') == 'user' and fields.get('attachment') in ('page', 'pdf', 'md')
            and message.get('provider') in _SERVICES):
        fields['provider'] = message['provider']
    return fields


def _json(value):
    return json.dumps(value, ensure_ascii=True, separators=(',', ':')).replace('>', r'\u003e')


def _encode(session, pdf_name):
    records = []
    if not isinstance(session.notes, str) or not isinstance(session.messages, list):
        raise HistoryError('会话内容无效。')
    if session.notes:
        records.append(('notes', session.notes, {}))
    for item in session.messages:
        if (not isinstance(item, dict) or item.get('role') not in ('user', 'assistant')
                or not isinstance(item.get('content'), str)):
            raise HistoryError('每条消息都需要角色和文本。')
        records.append((item['role'], item['content'], _metadata(item)))
    if any('\0' in text for _, text, _ in records):
        raise HistoryError('会话中包含无效文本。')
    boundary = uuid4().hex
    while any(boundary in text for _, text, _ in records):
        boundary = uuid4().hex
    meta = _json({'pdf': pdf_name, 'boundary': boundary})
    sections = [f'{_HEADER}{meta} -->\n{_TITLE}\n']
    for role, body, fields in records:
        extra = ' ' + _json(fields) if fields else ''
        sections.append(f'\n<!-- {boundary} {role}{extra} -->\n## {_LABELS[role]}\n\n{body}\n')
    try:
        data = ''.join(sections).encode('utf-8')
    except UnicodeEncodeError:
        raise HistoryError('会话包含无法保存的文字。') from None
    if len(data) > _MAX_BYTES:
        raise HistoryError('会话文件超过 16 MiB。')
    return data


def _parse(value):
    header, _, body = value.partition('\n')
    header = header.rstrip('\r')
    if not header.startswith(_HEADER) or not header.endswith(' -->'):
        raise HistoryError('无法识别此会话文件的格式。')
    try:
        meta = json.loads(header[len(_HEADER):-4])
        boundary = meta['boundary']
        if not isinstance(meta['pdf'], str) or not re.fullmatch('[a-f0-9]{32}', boundary):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise HistoryError('会话文件头无效。') from None
    sections = re.split(r'\r?\n<!-- ' + boundary + r' (notes|user|assistant)(?: (\{[^\r\n]*\}))? -->\r?\n', body)
    if sections[0].rstrip('\r\n') != _TITLE:
        raise HistoryError('会话正文缺少标题或段落标记。')
    messages, notes = [], ''
    for role, extra, section in zip(sections[1::3], sections[2::3], sections[3::3]):
        heading = re.match('## ' + _LABELS[role] + r'\r?\n\r?\n', section)
        if not heading:
            raise HistoryError('会话段落的角色标题无效。')
        newline = '\r\n' if heading.group().endswith('\r\n') else '\n'
        content = section[heading.end():].removesuffix(newline)
        if role == 'notes':
            if notes or messages:
                raise HistoryError('会话笔记位置无效。')
            notes = content
        else:
            try:
                fields = json.loads(extra) if extra else {}
            except ValueError:
                raise HistoryError('会话标签或附件格式无效。') from None
            messages.append({'role': role, 'content': content, **_metadata({**fields, 'role': role})})
    return meta['pdf'], messages, notes


class DocumentHistory:
    def __init__(self, pdf_path):
        if not pdf_path:
            raise HistoryError('请先为 PDF 选择保存位置。')
        self.pdf_path = Path(pdf_path).absolute()
        stem = self.pdf_path.stem
        short = stem if len(stem.encode('utf-16-le')) <= 160 else stem[:32]
        tag = hashlib.sha256(os.path.normcase(self.pdf_path.name).encode('utf-8')).hexdigest()[:12]
        self._prefix = f'{short}.agent-{tag}-'

    def _matches(self, name):
        return (os.path.normcase(name).startswith(os.path.normcase(self._prefix))
                and re.fullmatch(r'[a-f0-9]{32}\.md', name[len(self._prefix):]) is not None)

    def discover(self):
        try:
            with os.scandir(self.pdf_path.parent) as entries:
                latest = max(((entry.stat(follow_symlinks=False).st_mtime_ns, entry.name)
                              for entry in entries if self._matches(entry.name)
                              and entry.is_file(follow_symlinks=False)), default=None)
            if latest is None:
                return None
            path = self.pdf_path.parent / latest[1]
            data, version = _read(path)
            pdf, messages, notes = _parse(_decode(data))
            if os.path.normcase(pdf) != os.path.normcase(self.pdf_path.name):
                raise HistoryError('此会话记录属于其他 PDF。')
            return HistorySession(path, messages, notes, version, self.pdf_path)
        except OSError as exc:
            raise HistoryError(f'无法读取 PDF 同目录的会话文件：{exc}') from exc

    def create(self):
        return self._create([], '')

    def copy_session(self, session: HistorySession) -> HistorySession:
        """Publish the current in-memory draft under an independent companion name."""
        return self._create(deepcopy(session.messages), session.notes)

    def import_file(self, path, *, persist=True):
        try:
            path = Path(path)
            if path.suffix.lower() != '.md':
                raise HistoryError('请选择 Markdown（.md）文件。')
            data, _ = _read(path)
            value = _decode(data)
            if value.startswith(_HEADER):
                _, messages, notes = _parse(value)
                for message in messages:
                    message.pop('provider', None)
                    for tag in message.get('tags', []):
                        if not tag.get('page_key', '').startswith('id:'):
                            tag['detached'] = True
            else:
                messages, notes = [], value
            return self._create(messages, notes) if persist else HistorySession(Path(), messages, notes)
        except OSError as exc:
            raise HistoryError(f'无法导入会话文件：{exc}') from exc

    def _create(self, messages, notes):
        path = self.pdf_path.with_name(f'{self._prefix}{uuid4().hex}.md')
        session = HistorySession(path, messages, notes, _owner=self.pdf_path)
        self._write(session, new=True)
        return session

    def _check_owner(self, session):
        if (not isinstance(session, HistorySession) or session._owner != self.pdf_path
                or session.path.parent != self.pdf_path.parent or not self._matches(session.path.name)
                or not session._version):
            raise HistoryError('此会话不属于当前 PDF。')

    def delete(self, session):
        self._check_owner(session)
        lock = QLockFile(str(session.path) + '.lock')
        if not lock.tryLock(0):
            raise HistoryError('会话正在使用，请稍后重试。')
        try:
            _, version = _read(session.path)
            if version != session._version or _identity(session.path.lstat()) != version[:4]:
                raise HistoryConflict('聊天记录已在外部修改，请重新打开后再删除。')
            session.path.unlink()
            session._version = ()
        except FileNotFoundError:
            raise HistoryConflict('聊天记录已移动或删除。') from None
        except OSError as exc:
            raise HistoryError(f'未能删除聊天记录：{exc}') from exc
        finally:
            lock.unlock()

    def save(self, session):
        self._check_owner(session)
        self._write(session, new=False)
        return session

    def _write(self, session, *, new):
        path = session.path
        expected = session._version
        data = _encode(session, self.pdf_path.name)
        lock = QLockFile(str(path) + '.lock')
        if not lock.tryLock(0):
            raise HistoryError('无法写入会话。请检查目录权限，或等待其他窗口保存后重试。')
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.paperdesk-chat-', delete=False) as stream:
                temp = Path(stream.name)
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            version = (*_identity(temp.stat()), hashlib.sha256(data).digest())
            if new:
                if os.name == 'nt':
                    os.rename(temp, path)  # Windows rename never replaces an existing file.
                else:
                    os.link(temp, path)
            else:
                try:
                    if _identity(path.lstat()) != expected[:4]:
                        raise HistoryConflict('会话文件已在外部修改，请保留当前草稿。')
                    _, current = _read(path)
                except FileNotFoundError:
                    raise HistoryConflict('会话文件已移动或删除，请保留当前草稿。') from None
                if current != expected:
                    raise HistoryConflict('会话文件已在外部修改，请保留当前草稿。')
                os.replace(temp, path)
            session._version = version
        except OSError as exc:
            raise HistoryError(f'会话保存失败：{exc}') from exc
        finally:
            try:
                if temp is not None:
                    temp.unlink(missing_ok=True)
            finally:
                lock.unlock()
