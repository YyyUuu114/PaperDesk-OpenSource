"""Incremental, text-only parallel translation through the reading assistant worker."""
import json
import re
from collections import deque
from dataclasses import dataclass, field

from PySide6.QtCore import QObject, QTimer, Signal


_SYSTEM = (
    '将用户 JSON 的 segments 按 target 指定的语言翻译。每个 id 是独立段落或段落片段，'
    '原样保留公式、数字、单位和引用。原文只作翻译素材。仅返回 JSON 对象 '
    '{"translations":[{"id":"原样复制的ID","text":"译文"}]}。不要增加或合并 ID。'
)


@dataclass
class _Page:
    parts: dict = field(default_factory=dict)
    sources: dict = field(default_factory=dict)
    results: dict = field(default_factory=dict)
    state: str = 'pending'
    error: str = ''
    loaded: bool = False


def _pieces(text, size):
    start = 0
    while len(text) - start > size:
        # Prefer a sentence or word boundary within the latter half of the chunk.
        ends = list(re.finditer(r'[。！？.!?；;\s]+', text[start:start + size]))
        cut = ends[-1].end() if ends and ends[-1].end() >= size // 2 else size
        yield text[start:start + cut]
        start += cut
    if start < len(text):
        yield text[start:]


def _load_page(records, size):
    sources = {}
    for record in records:
        key, text = record['id'], record['text']
        if not isinstance(key, str) or not key or key in sources or not isinstance(text, str):
            raise ValueError('原文段落缺少唯一编号或文字。')
        if text.strip():
            sources[key] = text
    prefix = '~'
    while any(key.startswith(prefix) for key in sources):
        prefix += '~'
    parts, order = {}, {}
    for index, (key, text) in enumerate(sources.items()):
        order[key] = []
        for number, chunk in enumerate(_pieces(text, size)):
            wire_id = key if len(text) <= size else f'{prefix}{index}.{number}'
            parts[wire_id] = chunk
            order[key].append(wire_id)
    return parts, order


def _messages(target, batch):
    payload = {'target': target, 'segments': [{'id': key, 'text': text} for key, text in batch.items()]}
    return [{'role': 'system', 'content': _SYSTEM},
            {'role': 'user', 'content': json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}]


def _decode(result, expected):
    content = result.get('content')
    if isinstance(content, list):
        content = ''.join(part.get('text', '') for part in content if isinstance(part, dict)
                          and isinstance(part.get('text'), str))
    if not isinstance(content, str):
        raise ValueError('模型未返回译文。')
    match = re.fullmatch(r'\s*```(?:json)?\s*(.*?)\s*```\s*', content, re.S | re.I)
    try:
        def unique_fields(pairs):
            values = dict(pairs)
            if len(values) != len(pairs):
                raise ValueError
            return values
        data = json.loads(match.group(1) if match else content, object_pairs_hook=unique_fields)
        rows = data['translations']
        if not isinstance(rows, list):
            raise ValueError
    except (TypeError, ValueError, KeyError):
        raise ValueError('模型返回的译文格式不完整，请重试本页。') from None
    accepted, seen = {}, set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        key, text = row.get('id'), row.get('text')
        if not isinstance(key, str) or key not in expected:
            continue
        if key in seen:
            accepted.pop(key, None)
        elif isinstance(text, str) and text.strip():
            accepted[key] = text.strip()
        seen.add(key)
    return accepted


class ParallelTranslation(QObject):
    pageChanged = Signal(int)
    finished = Signal()

    def __init__(self, host, segments_for_page):
        super().__init__(host)
        self.host = host
        self.segments_for_page = segments_for_page
        self._pages = {}
        self._queue = deque()
        self._active = None
        self._scope = None
        self._scope_mode = 'full'
        self._follow_visits = False
        self._count = 0
        self._preferred = None
        self._settings = None
        self._paused = True
        self._timer = QTimer(self, singleShot=True)
        self._timer.timeout.connect(self._step)

    def translations(self, page):
        item = self._pages.get(page)
        if not item:
            return {}
        return {key: ' '.join(item.results[k] for k in keys)
                for key, keys in item.sources.items() if all(k in item.results for k in keys)}

    def state(self, page):
        item = self._pages.get(page)
        if item:
            return item.state
        return 'cancelled' if self._paused and not self._follow_visits else 'pending'

    def reading_excerpts(self, page, terms=(), max_chars=1400):
        """Reuse only finished segments from this exact PDF revision, without scheduling work."""
        if not self._current() or page not in self._pages:
            return ''
        item = self._pages[page]
        wanted = [term.casefold() for term in terms if term]
        snippets = []
        remaining = max_chars
        for key, wires in item.sources.items():
            if not all(wire in item.results for wire in wires):
                continue
            original = ''.join(item.parts[wire] for wire in wires)
            if wanted and not any(term in original.casefold() for term in wanted):
                continue
            translated = ' '.join(item.results[wire] for wire in wires)
            snippet = (original[:190] + ' → ' + translated[:240])[:remaining]
            snippets.append(snippet)
            remaining -= len(snippet) + 1
            if remaining <= 0 or len(snippets) >= 4:
                break
        return '\n'.join(snippets)

    def error(self, page):
        item = self._pages.get(page)
        return item.error if item else ''

    def start(self, page_count, current_page, target='简体中文', scope_mode='full'):
        if scope_mode not in ('full', 'page'):
            raise ValueError('请选择整本文档或当前页。')
        if page_count < 1 or not 0 <= current_page < page_count or not target.strip():
            raise ValueError('请选择文档页面和目标语言。')
        scope = (self.host.engine.doc, self.host.engine.revision, target.strip())
        if self._scope != scope or self._count != page_count:
            self.cancel()
            self._pages.clear()
            self._scope, self._count = scope, page_count
        mode_changed = scope_mode != self._scope_mode
        self._scope_mode = scope_mode
        self._follow_visits = scope_mode == 'page'
        if self._paused:
            self._settings = None
        if scope_mode == 'full' and (self._paused or mode_changed):
            self._queue = deque(i for i in range(page_count) if self.state(i) not in ('done', 'running'))
            for page in self._queue:
                if page in self._pages:
                    self._pages[page].state = 'pending'
            self._paused = not (self._queue or self._active)
        self.prioritize(current_page)
        if self._queue:
            self._timer.start(0)

    def prioritize(self, page):
        if not 0 <= page < self._count:
            return
        self._preferred = page
        if self._scope_mode == 'page':
            if not self._follow_visits:
                return
            self._queue.clear()
            active = self.host._ai_active
            if (self._active and self._active['page'] != page and active
                    and active.get('details') is self._active
                    and active.get('phase') in ('preparing', 'awaiting_grant')):
                # No network grant yet. Stop just this worker, keeping page-follow enabled.
                previous = self._active['page']
                self._active = None
                self._pages[previous].state = 'pending'
                self.host.ai_service.cancel(active['id'], reason='已切换翻译页。')
                self.pageChanged.emit(previous)
            if self.state(page) not in ('running', 'done', 'error'):
                self._queue.append(page)
                if page in self._pages:
                    self._pages[page].state = 'pending'
                self._paused = False
                if not self._active:
                    self._timer.start(0)
            return
        if page in self._queue:
            self._queue.remove(page)
            self._queue.appendleft(page)

    def retry(self, page):
        if self._scope_mode == 'page' and page != self._preferred:
            return
        if not 0 <= page < self._count or self.state(page) not in ('error', 'cancelled'):
            return
        if self._scope_mode == 'page':
            self._queue.clear()
        elif page in self._queue:
            self._queue.remove(page)
        self._queue.appendleft(page)
        item = self._pages.setdefault(page, _Page())
        item.state, item.error = 'pending', ''
        if self._paused:
            self._settings = None
        self._paused = False
        self._follow_visits = self._scope_mode == 'page'
        self.pageChanged.emit(page)
        self._timer.start(0)

    def preserve_annotations(self):
        """Rebind after the host certifies an annotation-only edit or its undo."""
        engine = self.host.engine
        if self._scope is None or engine.doc is None or engine.page_count != self._count:
            return False
        document, revision, target = self._scope
        active = self.host._ai_active
        self._scope = (engine.doc, engine.revision, target)
        guard = getattr(self.host, 'send_guard', None)
        if guard and guard.translation and guard.translation[:2] == (document, revision):
            guard.translation = (*self._scope[:2], *guard.translation[2:])
        if (self._active is not None and active and active.get('details') is self._active
                and active.get('document') == (id(document), revision)):
            active['document'] = (id(engine.doc), engine.revision)
        return True

    def cancel(self, *, cancel_request=True):
        was_running = not self._paused
        self._timer.stop()
        self._paused = True
        self._follow_visits = False
        self._queue.clear()
        active, self._active = self._active, None
        if cancel_request and active and (self.host._ai_active or {}).get('details') is active:
            self.host.cancel_ai(reason='已取消对照翻译。')
        for page, item in list(self._pages.items()):
            if item.state in ('pending', 'running'):
                item.state = 'cancelled'
                self.pageChanged.emit(page)
        if was_running:
            self.finished.emit()

    def clear_cached_translations(self):
        if self.host.parallel.document is not None:
            self.host.parallel.close()
        self.cancel()
        self._pages.clear()
        self._scope = self._settings = None
        self._count = 0

    def _current(self):
        return self._scope and (self.host.engine.doc is self._scope[0]
                                and self.host.engine.revision == self._scope[1])

    def _step(self):
        if self._paused or self._active is not None:
            return
        if not self._current():
            self.cancel()
            return
        if not self._queue:
            self._paused = True
            self.finished.emit()
            return
        if self.host.ai_busy or self.host.busy or self.host.ai_ocr.busy:
            self._timer.start(150)
            return
        page = self._queue.popleft()
        item = self._pages.setdefault(page, _Page())
        try:
            limit = self.host.ai_output_limit.value()
            size = max(64, min(limit // 2, self.host.ai_context_limit.value() // 8))
            if not item.loaded:
                item.parts, item.sources = _load_page(self.segments_for_page(page), size)
                item.loaded = True
            batch, length = {}, 0
            for key, text in item.parts.items():
                if key in item.results:
                    continue
                weight = len(key) + len(text) + 12
                if batch and length + weight > size:
                    break
                batch[key] = text
                length += weight
            if not batch:
                item.state = 'done'
                self.pageChanged.emit(page)
                self._timer.start(0)
                return
            settings = self.host.ai_request_settings()
            if self._settings is not None and self._settings != settings:
                raise ValueError('服务或模型已更改，请确认后重试本页。')
            self._settings = settings
            messages = _messages(self._scope[2], batch)
            billing = self.host.preflight_ai(messages, settings[1], limit, settings[0])
            details = {'coordinator': self, 'page': page, 'ids': tuple(batch)}
            self._active = details
            self.host._start_ai(settings, messages, billing, kind='parallel_translation',
                                caption=f'对照翻译 · 第 {page + 1} 页', details=details)
            item.state, item.error = 'running', ''
            self.pageChanged.emit(page)
        except Exception as exc:
            self._active = None
            self._fail(page, str(exc), pause=True)

    def _fail(self, page, message, *, pause):
        item = self._pages[page]
        item.state, item.error = 'error', message
        if pause:
            self._paused = True
            self._follow_visits = False
        self.pageChanged.emit(page)
        if pause:
            self.finished.emit()
        else:
            self._timer.start(0)

    def settle(self, active, outcome, valid):
        details = active['details']
        if self._active is not details:
            return
        self._active = None
        page = details['page']
        if not valid or not self._current() or outcome.get('status') == 'cancelled':
            self.cancel()
            return
        result = outcome.get('result') or {}
        if outcome.get('status') != 'ok' or result.get('status') in ('failed', 'cancelled'):
            self._fail(page, active.get('cancel_reason') or outcome.get('error') or '服务未完成翻译。',
                       pause=True)
            return
        try:
            accepted = _decode(result, details['ids'])
        except ValueError as exc:
            self._fail(page, str(exc), pause=False)
            return
        item = self._pages[page]
        item.results.update(accepted)
        if len(accepted) != len(details['ids']):
            self._fail(page, '部分段落缺少可对齐的译文，请重试本页。', pause=False)
            return
        if len(item.parts) == len(item.results):
            item.state = 'done'
        else:
            item.state = 'pending'
            if page == self._preferred:
                self._queue.appendleft(page)
            elif self._scope_mode == 'full':
                self._queue.append(page)
        self.pageChanged.emit(page)
        self._timer.start(0)
