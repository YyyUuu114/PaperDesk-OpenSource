"""Bind one reading conversation, its source references and sidecar to the open PDF."""
from collections import OrderedDict
from dataclasses import dataclass
from itertools import islice
from pathlib import Path
import hashlib
import os
import re
import tempfile

import pymupdf as fitz
from PySide6.QtWidgets import QFileDialog

from agent_context import (AgentContext, MAX_AGENT_TAGS, MAX_HISTORY, REGION_TAG_TEXT, normalize_pdf_tool_action,
                           pdf_tool_billing_messages, pdf_tool_context, region_coordinates)
from agent_history import DocumentHistory, HistoryError, HistorySession
from feedback_ui import notify
from text_geometry import PageTextGeometry


_EDIT_CAPTIONS = {'highlight_text': '高亮选中文字', 'highlight_region': '高亮区域',
                  'highlight_line': '添加荧光笔划线', 'note': '添加便签', 'text_box': '添加文本框',
                  'formula': '插入公式', 'convert_formula': '转换选区公式', 'image': '放置图片'}


@dataclass(frozen=True)
class PdfToolProposal:
    action: dict
    document: object
    revision: int
    selection: dict | None
    asset_ids: tuple[str, ...]
    provider: str


def _page_key(page, *, use_stream=False):
    """The permanent PDF ID and page xref survive annotation edits and Save As."""
    ident = re.match(r'\[\s*<([a-fA-F0-9]+)>', page.parent.xref_get_key(-1, 'ID')[1])
    digest = hashlib.sha256(str((page.xref, tuple(page.cropbox))).encode('ascii'))
    if ident and not use_stream:
        digest.update(ident[1].upper().encode('ascii'))
        return 'id:' + digest.hexdigest()
    digest.update(page.read_contents())
    return 'stream:' + digest.hexdigest()


def _selection_rects(page, payload):
    if payload.get('source') == 'inline':
        rects = [fitz.Rect(r) * page.derotation_matrix for r in payload.get('display_rects', ())]
    elif payload.get('quads'):
        rects = [fitz.Quad(q).rect for q in payload['quads']]
    else:
        rects = [fitz.Rect(r) for r in payload.get('rects', ())]
    bounds = page.rect * page.derotation_matrix
    return [list(region_coordinates(r)) for r in (rect & bounds for rect in rects) if not r.is_empty]


def _unique_text_rects(page, text):
    if not text.strip():
        return ()
    match = None
    for paragraph in PageTextGeometry.from_page(page).paragraphs:
        start = paragraph.text.find(text)
        if start < 0:
            continue
        if match is not None or paragraph.text.find(text, start + 1) >= 0:
            return ()
        match = paragraph, start
    if match is None:
        return ()
    paragraph, start = match
    offset = len(paragraph.text[:start].encode('utf-16-le', errors='surrogatepass')) // 2
    end = offset + len(text.encode('utf-16-le', errors='surrogatepass')) // 2
    selected = paragraph.selection(offset, end)
    return selected['rects'] if selected['text'] == text else ()


class AgentChat:
    def __init__(self, host):
        self.host = host
        self.path = None
        self.store = self.session = None
        self.tags = []
        self.glossary = OrderedDict()
        self.index_dir = None
        self.index_document_state = None
        self.generation = 0
        self.auto_save = True
        self.temporary = False
        self._suspended = None
        self.pending_save = False
        self.document_scope = False
        self.scope_provider = None
        self.context = None
        self._pdf_tools_epoch = 0
        self._pdf_tool_pending = None
        self._last_answered_document = None

    def bind(self, path):
        self._suspended = None
        self.invalidate_pdf_tools()
        self.generation += 1
        self._drop_index()
        self.path = str(path or '')
        self.store = DocumentHistory(self.path) if self.path else None
        self.tags.clear()
        self.glossary.clear()
        self.pending_save = False
        self.session = self.context = None
        self._last_answered_document = None
        self.document_scope = False
        self.scope_provider = None
        if self.temporary:
            self.session = HistorySession(Path())
        elif self.store:
            try:
                self.session = self.store.discover()
            except HistoryError:
                # Discovery is silent. Explicit import reports actionable errors.
                pass

    def _drop_index(self):
        if self.index_dir:
            self.index_dir.cleanup()
            self.index_dir = None
        self.index_document_state = None

    def _index_path(self, state):
        if self.index_document_state != state or self.index_dir is None:
            self._drop_index()
            self.index_dir = tempfile.TemporaryDirectory(prefix='agent-index-',
                dir=self.host._render_files.name, ignore_cleanup_errors=True)
            self.index_document_state = state
        return str(Path(self.index_dir.name) / 'pages.sqlite')

    def opened(self):
        if self.path is None:
            self.bind(self.host.engine.source_path)
        messages = []
        if self.session:
            if self.session.notes:
                messages.append({'role': 'notes', 'content': self.session.notes})
            messages.extend(self.session.messages)
        self.host.agent_show(messages, self.session is not None)

    def new(self):
        if self._persisting() and not self._confirm_storage():
            return False
        try:
            session = self.store.create() if self._persisting() else HistorySession(Path())
        except (HistoryError, OSError) as exc:
            self.host.error(exc)
            return False
        self._switch(session)
        return True

    def _switch(self, session):
        self.invalidate_pdf_tools()
        if getattr(self.host, '_ai_active', None) and self.host._ai_active['kind'] == 'agent_chat':
            self.host.cancel_ai(reason='已切换对话。')
        self.generation += 1
        self._drop_index()
        self.session = session
        self.pending_save = False
        self.context = None
        self._last_answered_document = None
        # An editable Markdown transcript can describe past attachments, but
        # only an explicit attachment in this session can enable book lookup.
        self.document_scope = False
        self.scope_provider = None
        self.tags.clear()
        self.host.agent_tags_clear()
        self.opened()

    def _persisting(self):
        return self.store is not None and self.auto_save and not self.temporary

    def _confirm_storage(self):
        return getattr(self.host, 'confirm_chat_storage', lambda: True)()

    def set_temporary(self, enabled):
        if enabled == self.temporary:
            return
        if enabled:
            self._suspended = (self.session, self.pending_save, self.glossary)
            self.glossary = OrderedDict()
            self.temporary = True
            self._switch(HistorySession(Path()))
        else:
            if self._suspended is None:
                session = self.store.discover() if self.store else None
                pending, glossary = False, OrderedDict()
            else:
                session, pending, glossary = self._suspended
            self._suspended = None
            self.temporary = False
            self.glossary = glossary
            self._switch(session)
            self.pending_save = pending

    def set_auto_save(self, enabled):
        if self.temporary or self.auto_save == enabled:
            return
        if enabled and self.session and self.store:
            if not self._confirm_storage():
                return
            # A paused conversation may have diverged from its companion.
            # Resume under a fresh name without overwriting external edits.
            self.session = self.store.copy_session(self.session)
            self.pending_save = False
        self.auto_save = enabled

    def clear_index(self):
        if getattr(self.host, 'ai_busy', False):
            raise HistoryError('请等待当前请求结束后再清除索引。')
        if self.index_dir:
            directory = Path(self.index_dir.name)
            self.index_dir.cleanup()
            if directory.exists():
                raise HistoryError('索引正在使用，请稍后重试。')
        self.index_dir = self.index_document_state = None

    def delete_current(self):
        if not self.session:
            return
        if getattr(self.host, 'ai_busy', False):
            raise HistoryError('请等待当前请求结束后再删除聊天。')
        if not self.temporary and self.session._version:
            self.store.delete(self.session)
        self.glossary.clear()
        self._switch(HistorySession(Path()) if self.temporary else None)

    def import_chat(self, path=None):
        if not self.store:
            self.host.error(ValueError('请先保存 PDF，再导入对话。'))
            return False
        if not path:
            path = QFileDialog.getOpenFileName(self.host, '导入对话', str(self.store.pdf_path.parent),
                                               'Markdown (*.md)')[0]
        if not path:
            return False
        if self._persisting() and not self._confirm_storage():
            return False
        try:
            self._switch(self.store.import_file(path, persist=self._persisting()))
        except (HistoryError, OSError) as exc:
            self.host.error(exc)
            return False
        return True

    def saved_as(self, path):
        if not path or str(path) == self.path:
            return
        if self.auto_save and not self.temporary and self.session and not self._confirm_storage():
            self.auto_save = False
            privacy = getattr(self.host, 'agent_privacy', None)
            if privacy:
                privacy.refresh()
        if self.temporary or not self.auto_save:
            self.path, self.store = str(path), DocumentHistory(path)
            self._suspended = None
            if not self.temporary and self.session:
                self.session = HistorySession(Path(), self.session.messages, self.session.notes)
            return
        previous = self.session
        if not previous:
            self.bind(path)
            return
        try:
            store = DocumentHistory(path)
            session = store.copy_session(previous)
        except (HistoryError, OSError) as exc:
            self.host.error(exc)
            return
        self.path, self.store, self.session = str(path), store, session
        self.pending_save = False

    def _save(self):
        if not self._persisting() or self.session is None:
            return
        try:
            self.store.save(self.session)
            self.pending_save = False
        except (HistoryError, OSError) as exc:
            self.pending_save = True
            # Preserve the in-memory draft and any externally edited file.
            store, session = self.store, self.session
            def save_copy():
                if not self._persisting() or self.session is not session or self.store is not store:
                    return
                if not self._confirm_storage():
                    return
                try:
                    copy = store.copy_session(session)
                    if self.session is session:
                        self.session, self.pending_save = copy, False
                except (HistoryError, OSError) as error:
                    self.host.error(error)
            notify(self.host, '对话记录未保存', str(exc), level='alert', actions=[('保存新副本', save_copy)])

    def tag(self, payload):
        text = str(payload.get('text') or '').strip()
        page = payload.get('page', self.host.index)
        if not text or type(page) is not int or not 0 <= page < self.host.engine.page_count:
            return False
        if len(text) > 4096:
            self.host.error(ValueError('每个文字标记最多 4096 字。'))
            return False
        tag = {'page': page + 1, 'text': text}
        if any(payload.get(k) for k in ('quads', 'rects', 'display_rects')):
            source = self.host.engine.doc[page]
            try:
                rects = _selection_rects(source, payload)
                if not 1 <= len(rects) <= 4096:
                    raise ValueError
            except (TypeError, ValueError, RuntimeError):
                self.host.error(ValueError('选中文字的位置无效，请重新选择。'))
                return False
            tag.update(rects=rects, page_key=_page_key(source))
        return self._add_tag(tag)

    def _document_state(self):
        engine = self.host.engine
        return id(engine.doc), engine.revision

    def tag_region(self, page, rect):
        """Register an unrotated PDF-point rectangle without starting a request."""
        if type(page) is not int or not 0 <= page < self.host.engine.page_count:
            return False
        try:
            coords = region_coordinates(rect)
        except ValueError as error:
            self.host.error(error)
            return False
        return self._add_tag({'kind': 'region', 'page': page + 1, 'text': REGION_TAG_TEXT,
                              'rect': list(coords), '_source': self._document_state(),
                              'page_key': _page_key(self.host.engine.doc[page])})

    def _add_tag(self, tag, *, restore=False):
        if not self.session and not self.new():
            return False
        if tag in self.tags:
            return True
        if not restore and len(self.tags) >= MAX_AGENT_TAGS:
            self.host.error(ValueError(f'每次最多附加 {MAX_AGENT_TAGS} 个选区。'))
            return False
        self.tags.append(tag)
        self.host.agent_tag_added(f'第 {tag["page"]} 页 · {tag["text"][:32]}')
        return True

    def remove_tag(self, index):
        if isinstance(index, int) and 0 <= index < len(self.tags):
            del self.tags[index]

    def annotations_changed(self, before_state):
        current = self._document_state()
        for tag in self.tags:
            if tag.get('kind') == 'region' and tag.get('_source') == before_state:
                tag['_source'] = current

    def _message_tags(self, message_index):
        if type(message_index) is int:
            if message_index == -1:
                return self.tags
            if self.session and 0 <= message_index < len(self.session.messages):
                return self.session.messages[message_index].get('tags', [])
        return []

    def locate_tag(self, message_index, tag_index):
        tags = self._message_tags(message_index)
        if type(tag_index) is not int or not 0 <= tag_index < len(tags):
            return None
        tag = tags[tag_index]
        index = tag['page'] - 1
        engine = self.host.engine
        if tag.get('detached') or not 0 <= index < engine.page_count:
            return None
        page = engine.doc[index]
        key = tag.get('page_key')
        if key and _page_key(page, use_stream=key.startswith('stream:')) != key:
            return None
        if tag.get('kind') == 'region':
            if '_source' in tag and tag['_source'] != self._document_state():
                return None
            rects = [tag['rect']]
        else:
            rects = tag.get('rects') or _unique_text_rects(page, tag['text'])
        bounds = page.rect * page.derotation_matrix
        located = tuple(tuple(fitz.Rect(r) & bounds) for r in rects)
        if not located or any(fitz.Rect(r).is_empty for r in located):
            return None
        return index, located

    def delete_tag(self, message_index, tag_index):
        tags = self._message_tags(message_index)
        if type(tag_index) is not int or not 0 <= tag_index < len(tags):
            return False
        if message_index != -1 and self._persisting() and not self._confirm_storage():
            return False
        del tags[tag_index]
        if message_index == -1:
            self.host.agent_tags_clear()
            for tag in tags:
                self.host.agent_tag_added(f'第 {tag["page"]} 页 · {tag["text"][:32]}')
        else:
            active = getattr(self.host, '_ai_active', None)
            if (active and active.get('kind') == 'agent_chat' and message_index == len(self.session.messages) - 1
                    and active['details']['generation'] == self.generation):
                del active['details']['tags'][tag_index]
            self._save()
            self.opened()
        return True

    def _lookup_terms(self, question, tags):
        terms = [tag['text'] for tag in tags if tag.get('kind') != 'region' and len(tag['text']) <= 160]
        if terms or not re.search(r'哪.{0,4}页|跨页|哪些地方|哪里.{0,4}(提到|定义)|'
                                  r'其他.{0,3}页|which (?:other )?pages?|elsewhere', question, re.I):
            return terms
        quoted = re.findall(r'[「“"‘`]([^」”"’`]{1,160})[」”"’`]', question)
        if quoted:
            return quoted[:8]
        named = re.search(r'(?:提到(?:了)?|定义(?:了)?|讨论(?:了)?|mentions?|discuss(?:es)?|define[sd]?)'
                          r'\s*([^？?。！!，,；;\n]{1,100})[？?。！!\s]*$', question, re.I)
        if named:
            term = named[1].strip(' ：:。.?？')
            if term and term.casefold() not in ('它', '该词', '这个词', '这个术语', 'it', 'this term'):
                return [term]
        for message in reversed(self.session.messages[-12:]):
            previous = message.get('tags')
            if previous:
                terms = [t['text'] for t in previous if t.get('kind') != 'region' and len(t['text']) <= 160]
                if terms:
                    return terms[:8]
        return []

    def remember_translation(self, page, text, meanings):
        key = (self.host.engine.revision, page, text.strip().casefold())
        self.glossary[key] = str(meanings.get('context') or meanings.get('basic') or '')[:350]
        self.glossary.move_to_end(key)
        while len(self.glossary) > 64:
            self.glossary.popitem(last=False)

    def _references(self, tags, question, attachment):
        h = self.host
        rows = [f'第 {tag["page"]} 页选区：{tag["text"]}' for tag in tags]
        for (revision, page, text), meaning in reversed(self.glossary.items()):
            if revision == h.engine.revision and text and (
                    any(text == tag['text'].casefold() for tag in tags) or text in question.casefold()):
                rows.append(f'第 {page + 1} 页已有释义：{meaning}')
                break
        parallel = getattr(h, 'parallel', None)
        if parallel and (tags or attachment == 'page'):
            pages = list(dict.fromkeys(t['page'] - 1 for t in tags)) or [h.index]
            for page in pages[:3]:
                terms = [t['text'] for t in tags if t['page'] - 1 == page]
                excerpt = parallel.translation.reading_excerpts(page, terms, max_chars=800)
                if excerpt:
                    rows.append(f'第 {page + 1} 页已有译文：{excerpt}')
        return '\n'.join(rows)

    def _check_document_state(self, state):
        if state != self._document_state():
            raise ValueError('当前 PDF 已变化，请重新发送。')

    def _snapshot(self, state, *, bind_tools=False):
        host = self.host
        self._check_document_state(state)
        snapshot = host._render_source
        if not snapshot or snapshot[2:] != state:
            raise ValueError('文档快照尚未就绪，请稍后重试。')
        path, password = snapshot[:2]
        clean = host.engine.source_path and not host.engine.dirty and path == host.engine.source_path
        fingerprint = None
        lease = None
        if clean:
            stamp = host.engine._source_fingerprint
            fingerprint = [*stamp[:4], stamp[4].hex()]
        else:
            lease = open(path, 'rb')
            if bind_tools:
                try:
                    info = os.fstat(lease.fileno())
                    fingerprint = [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]
                except OSError:
                    lease.close()
                    raise
        return dict(path=path, password=password, expected_fingerprint=fingerprint), lease

    def invalidate_pdf_tools(self):
        self._pdf_tools_epoch += 1
        self._pdf_tool_pending = None

    def pdf_tools_request_current(self, details):
        request = details.get('pdf_tool_request')
        if request is None:
            return True
        h = self.host
        if (request['epoch'] != self._pdf_tools_epoch or details.get('generation') != self.generation
                or h.engine.doc is not request['document'] or h.engine.revision != request['revision']
                or not h.agent_pdf_tools_enabled()):
            return False
        try:
            return tuple(h.ai_request_settings()) == request['settings']
        except ValueError:
            return False

    def take_pdf_tool(self, proposal):
        pending = self._pdf_tool_pending
        if pending is None or pending[0] is not proposal:
            return False
        self._pdf_tool_pending = None
        return self.pdf_tools_request_current(pending[1])

    def _pdf_tool_request(self, options, question, settings, limit, page_index):
        h = self.host
        if not question or not isinstance(options, dict) or options.get('enabled') is not True:
            return None
        if not getattr(h, 'agent_pdf_tools_enabled', lambda: False)():
            return None
        document = h.engine.doc
        page = document[page_index]
        extent = page.rect * page.derotation_matrix
        context = {'enabled': True, 'page': page_index + 1, 'page_size': [extent.width, extent.height],
                   'asset_ids': options.get('asset_ids', []), 'limit': limit,
                   'document_version': self._document_state()}
        selection = options.get('selection')
        if selection is None:
            regions = [tag for tag in self.tags if tag.get('kind') == 'region' and tag['page'] == page_index + 1
                       and tag.get('_source') == self._document_state()]
            if len(regions) == 1:
                selection = {'kind': 'region', 'page': page_index, 'rects': [regions[0]['rect']]}
        selected = None
        if isinstance(selection, dict) and type(selection.get('page')) is int and selection['page'] == page_index:
            kind = selection.get('kind', 'text')
            if kind not in ('text', 'region') or kind == 'text' and selection.get('source', 'pdf') != 'pdf':
                raise ValueError('编辑选区无效，请重新选择。')
            rects = _selection_rects(page, selection)
            if not 1 <= len(rects) <= 4096 or kind == 'region' and len(rects) != 1:
                raise ValueError('编辑选区无效，请重新选择。')
            bounds = fitz.Rect(rects[0])
            for rect in rects[1:]:
                bounds |= fitz.Rect(rect)
            context['selection'] = {'kind': kind, 'rect': list(bounds)}
            selected = {'page': page_index, 'kind': kind, 'rects': rects}
            if kind == 'text':
                selected['source'] = 'pdf'
                for key in ('text', 'source_text'):
                    if isinstance(selection.get(key), str):
                        selected[key] = selection[key]
                if selection.get('quads'):
                    selected['quads'] = [[list(point) for point in fitz.Quad(value)] for value in selection['quads']]
        wire = pdf_tool_context(context)
        return {'wire': wire, 'document': document, 'revision': h.engine.revision,
                'epoch': self._pdf_tools_epoch, 'settings': tuple(settings), 'selection': selected}

    def send(self, question, attachment=None, *, tool_context=None):
        h = self.host
        if h.busy or h.ai_busy or not h.require_doc(commit=False):
            return False
        question = question.strip()
        if not question and not attachment and not self.tags:
            return False
        if attachment not in (None, 'pdf', 'page', 'markdown'):
            return False
        if self.session and self._persisting() and not self._confirm_storage():
            return False
        if not self.session and not self.new():
            return False
        if self.context is None:
            self.context = AgentContext()
        lease = None
        try:
            document_state = self._document_state()
            page_index = h.index
            settings = h.ai_request_settings()
            caps = h.agent_capabilities()
            pdf_capable = settings[2] == 'responses' and caps.get('pdf', False)
            mode = 'markdown' if attachment == 'pdf' and not pdf_capable else attachment
            if attachment == 'page' and not caps.get('vision'):
                mode = 'page_text'
            tags = list(self.tags)
            if len(tags) > MAX_AGENT_TAGS:
                raise ValueError(f'每次最多附加 {MAX_AGENT_TAGS} 个选区，请移除部分标记。')
            regions = [t for t in tags if t.get('kind') == 'region']
            if any(t.get('_source') != document_state for t in regions):
                raise ValueError('标记后文档已更改，请移除原区域标记并重新框选。')
            text_tags = [t for t in tags if t.get('kind') != 'region']
            provider = 'openai' if settings[2] == 'responses' else 'deepseek'
            whole_book = attachment in ('pdf', 'markdown') or (
                self.document_scope and self.scope_provider == provider and attachment is None)
            terms = self._lookup_terms(question, tags) if whole_book else []
            label = {'pdf': '整个 PDF', 'markdown': '全文 Markdown',
                     'page': f'第 {page_index + 1} 页', 'page_text': f'第 {page_index + 1} 页文字'}.get(mode, '')
            prompt = question or ('解释选中的内容。' if tags else f'请概述{label}。')
            scope = (*document_state, settings[0], settings[1])
            attachment_key = (*scope[:2], mode, page_index if attachment == 'page' else None) if mode else None
            references = self._references(text_tags, question, attachment)
            if self.session.notes:
                references = '\n'.join(filter(None, [references, '导入的对话笔记摘录：' + self.session.notes[:1500]]))
            limit = h.ai_context_limit.value()
            self._check_document_state(document_state)
            tool_request = self._pdf_tool_request(tool_context, question, settings, limit, page_index)
            pdf_tools = tool_request['wire'] if tool_request else None
            previous = self._last_answered_document
            document_updated = previous is not None and previous != document_state
            matching = (m for m in reversed(self.session.messages) if not m.get('local_edit')
                        and m.get('origin_service', provider) == provider)
            restored = list(islice(matching, MAX_HISTORY))
            turn = self.context.prepare(prompt, scope=scope, attachment_key=attachment_key, mode=mode,
                attachment_label=label, send_attachment=bool(mode), tags=terms, translation=references,
                restored=reversed(restored), region_count=len(regions), region_vision=bool(caps.get('vision')),
                limit=limit, pdf_tools=pdf_tools, document_updated=document_updated)
            billing = h.preflight_ai(pdf_tool_billing_messages(turn.messages, pdf_tools), settings[1],
                                     h.ai_output_limit.value(), settings[0])
            source = agent = None
            if turn.slot is not None or turn.reference_slot is not None or turn.region_slots:
                source, lease = self._snapshot(document_state, bind_tools=pdf_tools is not None)
                agent = {'mode': mode or ('regions' if regions else 'references'),
                         'vision': bool(caps.get('vision')), 'pdf': pdf_capable,
                         'limit': limit,
                         'tags': terms, 'origin_page': tags[0]['page'] if tags else page_index + 1}
                if pdf_tools is not None:
                    agent['document_version'] = list(document_state)
                if attachment == 'pdf' and mode == 'markdown':
                    agent['text_only_pdf'] = True
                if mode in ('pdf', 'markdown') or terms:
                    agent['index_path'] = self._index_path(document_state)
                if turn.slot is not None:
                    agent['slot'] = list(turn.slot)
                if turn.reference_slot is not None:
                    agent['reference_slot'] = list(turn.reference_slot)
                if regions:
                    agent['regions'] = [{'slot': list(slot), 'page': tag['page'] - 1, 'rect': tag['rect']}
                                        for slot, tag in zip(turn.region_slots, regions)]
            message = {'role': 'user', 'content': prompt, 'origin_service': provider}
            if attachment:
                message['attachment'] = 'md' if attachment == 'markdown' else attachment
                message['provider'] = provider
                if attachment == 'pdf' and mode == 'markdown':
                    message['delivery'] = 'text'
            if tags:
                message['tags'] = [{key: value for key, value in tag.items() if key != '_source'} for tag in tags]
            details = dict(generation=self.generation, turn=turn, submitted=question, attachment=attachment,
                           tags=tags, whole_book=whole_book, provider=provider, limit=limit,
                           user_message=message)
            fields = {}
            if tool_request is not None:
                details['pdf_tool_request'] = tool_request
                fields['pdf_tools'] = pdf_tools
            self._check_document_state(document_state)
            if not self.pdf_tools_request_current(details):
                raise ValueError('编辑工具或模型设置已变化，请重新发送。')
            h._start_ai(settings, turn.messages, billing, kind='agent_chat', caption='AI 对话', details=details,
                        agent=agent, source=source, source_lease=lease, page=page_index if source else None, **fields)
            self._pdf_tool_pending = None
            lease = None
        except Exception as exc:
            if lease is not None:
                lease.close()
            h.error(exc)
            return False
        self.session.messages.append(message)
        self.tags.clear()
        h.agent_tags_clear()
        self._save()
        self.opened()
        return True

    def completed(self, active, outcome, valid):
        details = active['details']
        if details['generation'] != self.generation or not self.session:
            return
        sent = details.get('user_message')
        if sent and sent.get('attachment') and any(m is sent for m in self.session.messages):
            if outcome.get('error_code') in ('agent_scan_text', 'agent_scan_limit'):
                sent['delivery'] = 'blocked'
                self._save()
                self.opened()
            elif details.get('indexed'):
                sent['delivery'] = 'index'
        if details.get('pdf_tool_request') is not None:
            if details.get('pdf_tool_settled'):
                return
            details['pdf_tool_settled'] = True
            valid = valid and details['turn'].scope[:2] == self._document_state()
        result = outcome.get('result') or {}
        answer = result.get('content')
        answer = answer.strip() if isinstance(answer, str) else ''
        request = details.get('pdf_tool_request')
        action = None
        if (valid and not active.get('cancel_reason') and outcome.get('status') == 'ok'
                and request is not None and self.pdf_tools_request_current(details)):
            if 'edit_action' in result:
                try:
                    if result.get('status') != 'completed' or result.get('edit_action_invalid'):
                        raise ValueError
                    action = normalize_pdf_tool_action(result['edit_action'], request['wire'])
                except ValueError:
                    result['edit_action_invalid'] = True
            if action is not None:
                caption = f'编辑建议 · 第 {action["page"]} 页 · {_EDIT_CAPTIONS[action["op"]]}。'
                answer = '\n\n'.join(filter(None, (answer, caption)))
            elif result.get('edit_action_invalid') and answer:
                answer += '\n\n本次编辑建议无效。'
        if (not valid or active.get('cancel_reason') or outcome.get('status') != 'ok'
                or not answer or result.get('status') in ('cancelled', 'failed')):
            if valid or (any(t.get('kind') == 'region' for t in details['tags'])
                         and details['turn'].scope[:2] == self._document_state()):
                fallback = '本次编辑建议无效，请重试。' if result.get('edit_action_invalid') else '本次回答未完成。'
                self.host.status.setText(active.get('cancel_reason') or outcome.get('error') or fallback)
                if not self.host.ai_prompt.toPlainText().strip():
                    self.host.ai_prompt.setPlainText(details['submitted'])
                for tag in details['tags']:
                    self._add_tag(tag, restore=True)
            return
        self.context.commit(details['turn'].pending, answer)
        self._last_answered_document = details['turn'].scope[:2]
        self.document_scope = details['whole_book']
        self.scope_provider = details['provider'] if self.document_scope else None
        if details.get('indexed') or details.get('delivery') == 'index':
            answer = '整书索引 · 本次发送相关摘录\n\n' + answer
        self.session.messages.append({'role': 'assistant', 'content': answer,
                                      'origin_service': details['provider']})
        self._save()
        self.opened()
        self.host.status.setText('回答已完成。' if result.get('status') != 'incomplete' else '回答达到输出上限。')
        if action is not None and self.pdf_tools_request_current(details):
            proposal = PdfToolProposal(action, request['document'], request['revision'], request['selection'],
                                       tuple(request['wire'].get('asset_ids', ())), details['provider'])
            self._pdf_tool_pending = (proposal, {'pdf_tool_request': request, 'generation': self.generation})
            self.host.agent_pdf_tool_proposed(proposal)

    def record_edit(self, text, provider):
        if self.session is None or provider not in ('openai', 'deepseek') or not isinstance(text, str) or not text.strip():
            return
        self.session.messages.append({'role': 'assistant', 'content': text.strip()[:4000], 'origin_service': provider,
                                      'local_edit': True})
        self._save()
        self.opened()
