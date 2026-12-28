"""Equation draft sessions; PDF writes happen only after explicit Apply."""
from __future__ import annotations
from dataclasses import dataclass
import re
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import pymupdf as fitz
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from formula_group import boxed_fraction_rules, boxed_glyphs, boxed_objects, replace_group
from formula_image import clipboard_image, formula_ocr_latex, has_office_formula, opaque_formula_image
from engine import FormulaSeparationError
from pdf_objects import math_trace
from formula_render import normalize_input, read_formula_clipboard
from formula_service import FormulaService
from ocr import OCRError
from xiaomi_ocr import MAX_IMAGE_BYTES

if TYPE_CHECKING:
    from ai_ocr import AIOCRConfig


@dataclass(frozen=True, eq=False)
class _FormulaOCRRequest:
    dialog: object
    target: dict
    runtime: tuple[str, str]
    image: QImage | None
    config: AIOCRConfig | None

    @property
    def cloud(self):
        return self.config is not None and self.config.backend == 'cloud'


class FormulaController(QObject):
    quickStatusChanged = Signal(str)
    quickDraftReturned = Signal(str, bool)
    quickSessionStarted = Signal(str, object)
    quickFocusRequested = Signal()
    quickSessionEnded = Signal(bool)
    quickPreviewReady = Signal(object)
    quickPreviewFailed = Signal(str)

    @staticmethod
    def _ordinary_math_runs(span):
        # Ordinary fonts can paint an equation and a whole sentence in one
        # operation. Bound it at prose words, punctuation and inter-word gaps.
        chars = span['chars']
        text = ''.join(chr(c[0]) for c in chars)
        tokens = list(re.finditer(r'[A-Za-z]+|[0-9]+(?:\.[0-9]+)?|\s+|.', text))
        ops = '+−-*/=<>×÷≤≥≈≠∈∉→±∑∫'
        start = 0
        for i in range(len(tokens) + 1):
            token = tokens[i].group() if i < len(tokens) else ''
            if token.isspace():
                if (i and i+1 < len(tokens) and
                        (tokens[i-1].group() in ops or tokens[i+1].group() in ops)):
                    continue
            elif token and (len(token) == 1 and (token in ops + '()[]{}^_'
                           or token.isascii() and token.isalnum() or 'α' <= token <= 'ω')
                           or token in ('sin','cos','tan','log','ln','exp','min','max')
                           or token[0].isdigit()
                           or math_trace(({**span, 'chars': chars[tokens[i].start():tokens[i].end()]},))):
                continue
            if i > start:
                part = chars[tokens[start].start():tokens[i-1].end()]
                if math_trace(({**span, 'chars': part},)):
                    bounds = fitz.Rect()
                    for char in part:
                        bounds |= fitz.Rect(char[3])
                    yield bounds, part
            start = i + 1

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.service = FormulaService(self)
        self.service.ready.connect(self._ready)
        self.service.failed.connect(self._failed)
        self.dialog = None
        self.target = None
        self.job = None
        self._submitting = False
        self._quick_placement = None
        self._quick_target = None
        self._quick_job = None
        self._quick_result = None
        self._quick_service = FormulaService(self)
        self._quick_service.ready.connect(self._quick_ready)
        self._quick_service.failed.connect(self._quick_failed)
        self._ocr_worker = None
        self._ocr_active = None
        self._ocr_pending = None
        self._ocr_cancelling = False
        self._cloud_service = None
        self._cloud_id = None
        self._ocr_wait = QTimer(self)
        self._ocr_wait.setSingleShot(True)
        self._ocr_wait.setInterval(100)
        self._ocr_wait.timeout.connect(self._pump_ocr)
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def activate(self, region=False):
        h = self.host
        if not h._page_ready_for_edit():
            return
        if not h.check_component('formula'):
            return
        if not h.require_doc(commit=False):
            return
        if h.view.has_inline:
            h.status.setText('请先完成或取消文字编辑。')
            return
        if self.dialog is not None:
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        self._clear_quick_placement()
        self._activate_canvas(region)

    def _activate_canvas(self, region):
        h = self.host
        h.cancel_region_ocr()
        h.view.clear_region_selection()
        h.view.finish_original_selection()
        h._set_tool_mode('formula_region' if region else 'formula')
        if region:
            h._request_local_ocr_warmup()

    @staticmethod
    def _sidebar_draft(value):
        if isinstance(value, str):
            value = {'text':value}
        return {k:value.get(k,v) for k,v in (
            ('format','latex'), ('text',''), ('size',24.0), ('color','#000000'))}

    def insert_quick_formula(self, draft):
        draft = self._sidebar_draft(draft)
        if draft['text'].strip():
            self._start_quick_placement('insert', draft)

    def edit_quick_formula(self):
        self._start_quick_placement('edit')

    def _start_quick_placement(self, operation, draft=None):
        h = self.host
        if (not self._quick_writable() or not h._page_ready_for_edit()
                or not h.check_component('formula')):
            return
        if self.dialog is not None:
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        if self._quick_target is not None:
            self.quickStatusChanged.emit('请先应用或取消当前公式。')
            return
        self._quick_placement = (operation, draft, h.engine.doc, h.engine.revision, h.index)
        self._activate_canvas(False)
        h.view.setFocus(Qt.FocusReason.OtherFocusReason)
        self.quickStatusChanged.emit('在页面上放置公式。' if operation == 'insert' else '请选择已有的 PaperDesk 公式。')

    def _quick_writable(self):
        h = self.host
        if not h._require_writable_doc(commit=False):
            return False
        if h.view.has_inline or h._sidebar_text_draft():
            h.status.setText('请先完成或取消文字编辑。')
            return False
        return True

    def quick_draft_changed(self, draft):
        draft = self._sidebar_draft(draft)
        if self._quick_target is not None and self._quick_target['draft'] != draft:
            self._quick_target['draft'] = draft
            self._quick_job = self._quick_result = None
            self._quick_service.cancel()
        placement = self._quick_placement
        if placement is not None and placement[0] == 'insert' and placement[1] != draft:
            self._clear_quick_placement()
            self.host._set_tool_mode('select')

    def _clear_quick_placement(self):
        if self._quick_placement is not None:
            self._quick_placement = None
            self.quickStatusChanged.emit('')

    def quick_mode_changed(self, mode):
        """Discard only the pending page gesture when its canvas tool exits."""
        if mode != 'formula':
            self._clear_quick_placement()

    def drawn(self, coords):
        h = self.host
        if not h._page_ready_for_edit():
            return False
        mode = h.view.mode
        if mode not in {'formula','formula_region'}:
            return False
        page = h.engine.doc[h.index]
        region = mode == 'formula_region'
        rect = fitz.Rect(coords) * page.derotation_matrix
        placement = self._quick_placement
        quick_draft = None
        if placement is not None and not region:
            operation, draft, document, revision, index = placement
            if document is not h.engine.doc or (revision, index) != (h.engine.revision, h.index):
                self._clear_quick_placement()
                h._set_tool_mode('select')
                h.status.setText('页面已变化，请重新选择公式位置。')
                return True
            if not self._quick_writable():
                self._clear_quick_placement()
                h._set_tool_mode('select')
                return True
            if operation == 'edit':
                return self._pick_quick_formula(rect)
            quick_draft = draft
        h._set_tool_mode('select')
        if region and (rect.width < 5 or rect.height < 5):
            h.status.setText('请框选完整公式。')
            return True
        if not region and (rect.width < 5 or rect.height < 5):
            rect = fitz.Rect(rect.x0, rect.y0, min(rect.x0+260, page.cropbox.width),
                             min(rect.y0+100, page.cropbox.height))
        if rect.width < 5 or rect.height < 5:
            h.status.setText('请在页面内预留公式空间。')
            return True
        if quick_draft is not None:
            return self._begin_quick('insert', rect, quick_draft)
        return self._open_page_region(rect, region, explicit_box=region)

    def _pick_quick_formula(self, rect):
        h = self.host
        if rect.is_empty:
            rect = fitz.Rect(rect.tl - fitz.Point(.1, .1), rect.br + fitz.Point(.1, .1))
        handle = h.engine.object_at(h.index, rect)
        if not handle or handle.get('kind') != 'formula':
            self.quickStatusChanged.emit('请选择 PaperDesk 公式。识别原公式请用「框选公式」。')
            return True
        if not handle.get('supported', True):
            self.quickStatusChanged.emit(handle.get('reason') or '公式源数据不可用。')
            return True
        h._set_tool_mode('select')
        self.open_owned(handle, quick=True)
        return True

    def open_selected_region(self, rect):
        if not self.host.check_component('formula'):
            return
        if self.dialog is not None:
            self.dialog.raise_()
            return
        if rect.width < 5 or rect.height < 5:
            self.host.status.setText('请框选完整公式。')
            return
        self._open_page_region(rect, True, explicit_box=True)

    def convert_selection(self):
        h = self.host
        sel = h.selection
        if (not sel or not sel.get('formula_ocr') or not h.require_doc(commit=False)
                or sel.get('page') != h.index or sel.get('revision') != h.engine.revision
                or not h._page_ready_for_edit() or not h.check_component('formula')):
            return
        if h.view.has_inline or h.text_edit.document().isModified() or h._sidebar_style_delta:
            h.status.setText('请先完成或取消文字编辑。')
            return
        if self.dialog is not None:
            self.dialog.raise_()
            return
        payload = h.view.original_selection_payload()
        if payload and payload.get('text', '').strip():
            return self.convert_text_selection(payload)
        try:
            page = h.engine.doc[h.index]
            rect = fitz.Rect(sel['rect'])
            point = fitz.Point(sel.get('pick_point', (rect.tl + rect.br) / 2))
            runs = []
            traces = page.get_texttrace()
            painted_spaces = h.engine.formula_painted_spaces(h.index, traces)
            painted_chars = {c for span in traces for c in span['chars']
                             if (span['font'], c[1]) in painted_spaces}
            for span in traces:
                if not math_trace((span,)):
                    continue
                if not math_trace(({**span, 'chars': ()},)):
                    # A single operator can flag a whole ordinary-font sentence.
                    # Its prose must not become part of the automatic selection.
                    runs.extend(self._ordinary_math_runs(span))
                    continue
                # Math spaces and commas inside tuples bridge parts of one
                # equation, even when the PDF stores each in a separate span.
                runs.append((fitz.Rect(span['bbox']), span['chars']))
            candidates = [run for run in runs if run[0].intersects(rect)]
            if not candidates:
                return self._open_page_region(rect, True, conversion=True)
            seed = min(candidates, key=lambda run: point.distance_to(run[0]))
            box = fitz.Rect(seed[0])
            chosen = [seed]
            band = fitz.Rect(seed[0])
            # A click on either row of a fraction identifies the same equation.
            # An explicit drag selection has already taken its separate path.
            for drawing in page.get_drawings():
                rule = drawing['rect']
                reach = max(12, seed[0].height)
                if not (rule + (-1, -reach, 1, reach)).intersects(seed[0]):
                    continue
                near = rule + (-1, -reach * 2, 1, reach * 2)
                rows = h.engine.fraction_rule_glyphs(
                    drawing, ((s, s['chars']) for s in traces if fitz.Rect(s['bbox']).intersects(near)))
                if rows and not rows.isdisjoint(seed[1]):
                    for run in runs:
                        if run not in chosen and not rows.isdisjoint(run[1]):
                            chosen.append(run)
                            box |= run[0]
                    band = fitz.Rect(rule.x0, rule.y0-reach/2, rule.x1, rule.y1+reach/2)
                    break
            while True:
                nearby = [run for run in runs if run not in chosen and
                          (box + (-14, -7, 14, 7)).intersects(run[0]) and
                          band.y0 - 12 <= (run[0].y0 + run[0].y1) / 2 <= band.y1 + 12]
                if not nearby:
                    break
                for run in nearby:
                    box |= run[0]
                chosen.extend(nearby)
            chars = [char for run in runs if run in chosen for char in run[1]
                     if not chr(char[0]).isspace() or char in painted_chars]
            if not chars:
                return self._open_page_region(rect, True, conversion=True)
            right = max(char[3][2] for char in chars)
            chars = [char for char in chars if char[3][2] < right - .1
                     or chr(char[0]) not in '.,;:!?，。；：！？']
            selection = dict(text=''.join(chr(c[0]) for c in chars), glyphs=frozenset(chars))
            return self._open_page_region(box, True, selection=selection, conversion=True)
        except Exception as error:
            h.error(error)

    def convert_text_selection(self, payload):
        h = self.host
        if (not payload or not payload.get('text', '').strip() or not h.require_doc(commit=False)
                or payload.get('page', h.index) != h.index or not h._page_ready_for_edit()
                or not h.check_component('formula')):
            return False
        if self.dialog:
            self.dialog.raise_()
            return False
        page = h.engine.doc[h.index]
        inline = payload.get('source') == 'inline'
        context = h.inline_context if inline else h.selection
        if (not context or context.get('page') != h.index or context.get('revision') != h.engine.revision
                or inline != h.view.has_inline):
            return False
        if not inline and (h.text_edit.document().isModified() or h._sidebar_style_delta):
            h.status.setText('请先完成或取消文字编辑。')
            return False
        bounds = fitz.Rect()
        for r in payload.get('display_rects' if inline else 'rects', ()):
            bounds |= fitz.Rect(r) * page.derotation_matrix if inline else fitz.Rect(r)
        if inline:
            cursor = h.view.inline_editor.textCursor()
            if (h.view.inline_text() != payload.get('paragraph') or
                    (cursor.selectionStart(), cursor.selectionEnd()) != (payload.get('start'), payload.get('end'))):
                return False
            text = payload['text']
            target = self._inline_target(context, payload, bounds)
            target.update(document=h.engine.doc, revision=h.engine.revision, page=h.index,
                          inline=h.view.inline_editor, paragraph=payload['paragraph'],
                          cursor=(cursor.anchor(), cursor.position()),
                          inline_runs=h.view.inline_runs(), inline_rect=h.view.inline_rect())
            self._open(target, {'format': 'latex' if '\\' in text else 'unicodemath', 'text': text})
            return self.dialog is not None
        if bounds.is_empty or payload.get('source') != 'pdf':
            return False
        return self._open_page_region(bounds, True, selection=payload, conversion=True)

    def _inline_target(self, context, payload, bounds):
        h = self.host
        original = context['initial_text']
        current = payload['paragraph']
        # QTextCursor counts UTF-16 units, rich-text run ranges count Python characters.
        raw = current.encode('utf-16-le')
        prefix = raw[:payload['start'] * 2].decode('utf-16-le')
        suffix = raw[payload['end'] * 2:].decode('utf-16-le')
        target = dict(operation='append', rect=list(bounds),
                      replace_reason='选区外还有文字修改，请先完成文字编辑。')
        owned = context.get('owned_text')
        if owned or context['kind'] == 'newtext':
            if prefix or suffix:
                target['replace_reason'] = '请选择文本框的全部内容，或新建插入公式。'
            elif bounds.is_empty or h.view.inline_overflow:
                target['replace_reason'] = '请调整文本框，让选中文字完整显示在页面内。'
            elif owned:
                target.update(operation='replace', owned_inline=owned)
            else:
                target.update(operation='replace', insert_inline=True)
            return target
        paragraph = context.get('paragraph')
        if paragraph is None:
            target['replace_reason'] = '选区无法与原文字形对应，可新建插入。'
            return target
        if (paragraph.text.replace('\xa0', ' ') != original
                or not original.startswith(prefix) or not original.endswith(suffix)
                or len(prefix) + len(suffix) >= len(original)):
            return target

        def styles_outside(runs, length):
            # Compare run boundaries relative to each unselected slice.
            return [(side, max(lo, r['start']) - lo, min(hi, r['end']) - lo, r['style'])
                    for side, (lo, hi) in enumerate(((0, len(prefix)), (length-len(suffix), length)))
                    for r in runs if max(lo, r['start']) < min(hi, r['end'])]

        if styles_outside(context['initial_runs'], len(original)) != styles_outside(h.view.inline_runs(), len(current)):
            return target
        end = len(original.encode('utf-16-le')) // 2 - len(suffix.encode('utf-16-le')) // 2
        selected = paragraph.selection(payload['start'], end)
        if (selected['start'], selected['end']) != (payload['start'], end) or not selected['rects']:
            target['replace_reason'] = '选区无法与原文字形对应，可新建插入。'
            return target
        rect = fitz.Rect()
        for area in selected['rects']:
            rect |= fitz.Rect(area)
        capability = h.engine.formula_region_capability(h.index, rect, selected)
        if capability['supported']:
            target.update(operation='replace', selection=selected, rect=capability['rect'])
        else:
            target['replace_reason'] = capability.get('reason') or '无法安全替换原区域。'
        return target

    def _open_page_region(self, rect, region, *, selection=None, conversion=False, explicit_box=False):
        h = self.host
        page = h.engine.doc[h.index]
        image = None
        snapshot = None
        reason = ''
        group = None
        ocr_rect = fitz.Rect(rect) if explicit_box else None
        if region:
            owned = h.engine.object_at(h.index, rect)
            if owned and owned.get('kind') == 'formula' and (not (conversion or explicit_box) or
                    (fitz.Rect(owned['rect']) + (-1,-1,1,1)).contains(rect)):
                self.open_owned(owned)
                return True
            if explicit_box:
                try:
                    handles = boxed_objects(h.engine, h.index, rect)
                    if handles:
                        group = handles
                except ValueError as error:
                    reason = str(error)
            if group is None and not reason:
                capability = h.engine.formula_region_capability(h.index, rect, selection)
                if explicit_box and not capability['supported']:
                    try:
                        grouped_selection = boxed_glyphs(h.engine, h.index, rect)
                    except ValueError:
                        grouped_selection = None
                    if grouped_selection:
                        if boxed_fraction_rules(page, rect):
                            group = ()
                        else:
                            grouped_capability = h.engine.formula_region_capability(h.index, rect, grouped_selection)
                            if grouped_capability['supported']:
                                capability, selection = grouped_capability, grouped_selection
                if group is None:
                    if not capability['supported']:
                        reason = capability.get('reason') or '无法安全替换原区域。'
                    rect = fitz.Rect(capability['rect'])
            ocr_rect = rect if ocr_rect is None else ocr_rect
            # MuPDF may rewrite annotation /P references on the *source*
            # during insert_pdf. Recognize the visible pixels in that case.
            if page.first_annot is None and page.first_widget is None and page.first_link is None:
                with fitz.open() as doc:
                    doc.insert_pdf(h.engine.doc, from_page=h.index, to_page=h.index)
                    snapshot = doc.tobytes()
            scale = min(2, (8_000_000 / max(1, ocr_rect.get_area())) ** .5)
            pm = page.get_pixmap(matrix=fitz.Matrix(scale,scale), clip=ocr_rect * page.rotation_matrix, alpha=False)
            image = QImage(pm.samples, pm.width, pm.height, pm.stride, QImage.Format.Format_RGB888).copy()
        operation = 'append' if reason else 'replace' if region else 'insert'
        target = {'document': h.engine.doc, 'revision': h.engine.revision, 'page': h.index,
                  'rect': list(rect), 'operation': operation, 'snapshot': snapshot,
                  'ocr_rect': list(ocr_rect) if ocr_rect is not None else None, 'group': group,
                  'ocr_image': image if snapshot is None else None,
                  'selection': selection, 'replace_reason': reason}
        draft = {'format':'latex','text':'' if region else r'\frac{a}{b}', 'size':24.0,'color':'#000000'}
        self._open(target, draft, image)
        if region:
            self._recognize_original(self.dialog, target)
        return True

    def pick(self, point):
        h = self.host
        p = fitz.Point(point)
        handle = h.engine.object_at(h.index, fitz.Rect(p.x-.1,p.y-.1,p.x+.1,p.y+.1))
        if handle and handle.get('kind') == 'formula':
            self.open_owned(handle, quick=True)
            return True
        return False

    def open_owned(self, handle, *, quick=False):
        if not handle.get('supported', True):
            self.host.status.setText(handle.get('reason') or '公式源数据不可用。')
            return
        h = self.host
        if quick:
            self._begin_quick('edit', handle['rect'], handle['source'], handle)
            return
        self._open({'document':h.engine.doc,'revision':h.engine.revision,'page':h.index,
                    'rect':handle['rect'],'operation':'edit','handle':handle}, handle['source'])

    def _begin_quick(self, operation, rect, draft, handle=None):
        h = self.host
        if (self.dialog is not None or not self._quick_writable()
                or not h._page_ready_for_edit() or not h.check_component('formula')):
            return False
        if handle and (handle.get('page'), handle.get('revision')) != (h.index, h.engine.revision):
            self.quickStatusChanged.emit('页面已变化，请重新选择公式。')
            return False
        self.quick_context_changed()
        t = self._quick_target
        if t is not None:
            if handle and t['handle'] and handle['id'] == t['handle']['id']:
                self.quickFocusRequested.emit()
                return True
            if t['operation'] == 'insert' or t['draft'] != t['initial']:
                self.quickFocusRequested.emit()
                self.quickStatusChanged.emit('请先应用或取消当前公式。')
                return False
            self.cancel_quick_formula()
        draft = self._sidebar_draft(draft)
        self._quick_target = dict(document=h.engine.doc, page=h.index, revision=h.engine.revision,
                                  operation=operation, rect=list(rect), handle=handle,
                                  initial=draft.copy(), draft=draft.copy())
        self.quickSessionStarted.emit(operation, draft)
        return True

    def _current_quick_target(self):
        h, t = self.host, self._quick_target
        return (t is not None and not h.engine.read_only and t['document'] is h.engine.doc
                and (t['page'], t['revision']) == (h.index, h.engine.revision))

    def quick_recovery_draft(self):
        """Snapshot a changed, still-bound sidebar draft without touching UI state."""
        t = self._quick_target
        if self._current_quick_target() and t['draft'] != t['initial']:
            return dict(kind='formula', page=t['page'], rect=list(t['rect']), **t['draft'])
        return None

    def quick_context_changed(self):
        h = self.host
        t = self._quick_target
        if t and not self._current_quick_target():
            self.cancel_quick_formula()
            self.quickStatusChanged.emit('页面已变化，请重新选择公式。')
        placement = self._quick_placement
        if placement and (h.engine.read_only or placement[2] is not h.engine.doc
                          or placement[3:] != (h.engine.revision, h.index)):
            self._clear_quick_placement()
            h._set_tool_mode('select')

    def preview_quick_formula(self, draft):
        self.quick_context_changed()
        t = self._quick_target
        if t and self._sidebar_draft(draft) == t['draft']:
            self._quick_result = None
            self._quick_job = self._quick_service.render(t['draft'])

    def _quick_ready(self, serial, result):
        self.quick_context_changed()
        t = self._quick_target
        if t and serial == self._quick_job and normalize_input(t['draft']) == normalize_input(result.source):
            self._quick_result = result
            self.quickPreviewReady.emit(result)

    def _quick_failed(self, serial, message):
        self.quick_context_changed()
        if self._quick_target and serial == self._quick_job:
            self._quick_result = None
            self.quickPreviewFailed.emit(message)

    def _finish_quick(self, committed):
        if self._quick_target is not None:
            self._quick_target = self._quick_job = self._quick_result = None
            self._quick_service.cancel()
            self.quickSessionEnded.emit(committed)

    def cancel_quick_formula(self):
        self._finish_quick(False)
        if self._quick_placement is not None:
            self._clear_quick_placement()
            self.host._set_tool_mode('select')

    def commit_quick_formula(self, result):
        self.quick_context_changed()
        h, t = self.host, self._quick_target
        if (not t or result is None or result is not self._quick_result or self._submitting
                or self.dialog is not None or not self._quick_writable() or not h._page_ready_for_edit()):
            return False
        self._submitting = True
        try:
            if t['operation'] == 'edit':
                h.engine.replace_owned_formula(t['handle'], result.pdf_bytes, result.source)
            else:
                self._insert_rendered(t, result)
        except Exception as error:
            self.quick_context_changed()
            self.quickStatusChanged.emit(str(error))
            return False
        finally:
            self._submitting = False
        self._finish_quick(True)
        h.refresh(preserve_view=True, changed_pages={t['page']})
        h.status.setText('公式已更新。')
        return True

    def _insert_rendered(self, target, result):
        box = fitz.Rect(target['rect'])
        scale = min(1.0, box.width/result.width, box.height/result.height)
        rect = fitz.Rect(box.x0, box.y0, box.x0+result.width*scale, box.y0+result.height*scale)
        self.host.engine.insert_formula(target['page'], rect, result.pdf_bytes, result.source,
                                        expected_revision=target['revision'])

    def _open(self, target, draft, image=None):
        if not self.host.check_component('formula'):
            return
        try:
            from formula_editor import FormulaEditorDialog
        except (ImportError, OSError) as error:
            self.host.status.setText('公式组件无法加载，请检查安装文件：' + str(error))
            return
        if self.dialog is not None:
            self.dialog.raise_()
            return
        self.target = target
        dialog = FormulaEditorDialog(self.host, draft=draft, operation=target['operation'],
                                     original_image=image)
        if target['operation'] == 'append':
            dialog.set_replace_unavailable(target['replace_reason'])
        self.dialog = dialog
        # Resolve one document draft at a time. Ctrl+Z remains in source input.
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.draftChanged.connect(self._render)
        dialog.draftEdited.connect(self._cancel_ocr)
        dialog.commitRequested.connect(self._commit)
        dialog.appendRequested.connect(self._append)
        dialog.cancelRequested.connect(self.cancel)
        dialog.pasteRequested.connect(self._paste)
        dialog.sourcePasteRequested.connect(self._paste)
        dialog.ocrCancelRequested.connect(self._cancel_ocr)
        dialog.finished.connect(self._closed)
        dialog.show()
        if draft.get('text'):
            dialog.request_preview()

    def _current(self):
        h, t = self.host, self.target
        return (t is not None and t['document'] is h.engine.doc
                and t['revision'] == h.engine.revision and t['page'] == h.index)

    def _render(self, draft):
        if not self.host.check_component('formula'):
            if self.dialog:
                self.dialog.set_render_error('公式组件缺失，请保存工作后检查安装文件。')
            return
        self.job = self.service.render(draft)

    def _ready(self, serial, result):
        if self.dialog is not None and serial == self.job:
            if not self._current():
                self.dialog.set_render_error('文档已变化，请关闭后重新选择公式。')
            else:
                self.dialog.set_render_result(result)

    def _failed(self, serial, message):
        if self.dialog is not None and serial == self.job:
            self.dialog.set_render_error(message)

    def _paste(self, mime=None):
        dialog = self.dialog
        if dialog is None:
            return
        if mime is None:
            mime = QApplication.clipboard().mimeData()
        try:
            if mime is not None and mime.hasImage() and not has_office_formula(mime):
                image = clipboard_image(mime)
                if not self._current():
                    dialog.set_render_error('文档已变化，请关闭后重新选择公式。')
                    return
                dialog.set_original_image(image, pasted=True)
                self._queue_ocr(image)
                return
            parsed = read_formula_clipboard(mime) if mime is not None else None
            if parsed:
                dialog.apply_clipboard(*parsed)
            else:
                dialog.status_label.setText('剪贴板中没有可用公式或图片。')
        except Exception as error:
            dialog.status_label.setText(str(error))

    def _commit(self, result):
        self._submit(result, append=False)

    def _append(self, result):
        self._submit(result, append=True)

    def _submit(self, result, *, append):
        if self.dialog is None or self.sender() is not self.dialog or self._submitting:
            return
        if not self._current():
            self.dialog.set_render_error('文档已变化，请关闭后重新选择公式。')
            return
        h, t, dialog = self.host, self.target, self.dialog
        operation = t['operation']
        if (append and operation not in ('replace', 'append')) or (not append and operation == 'append'):
            return
        self._submitting = True
        try:
            if 'inline' in t:
                editor = h.view.inline_editor
                if (editor is not t['inline'] or h.view.inline_text() != t['paragraph']
                        or h.view.inline_runs() != t['inline_runs'] or h.view.inline_rect() != t['inline_rect']):
                    raise ValueError('文字草稿已变化，请重新选择。')
                cursor = editor.textCursor()
                if (cursor.anchor(), cursor.position()) != t['cursor']:
                    raise ValueError('选区已变化，请重新选择。')
            if append:
                h.engine.append_formula_page(t['page'], result.pdf_bytes, result.source, t['revision'])
            elif t.get('owned_inline'):
                h.engine.convert_owned_text_to_formula(t['owned_inline'], t['rect'], result.pdf_bytes, result.source)
            elif t.get('group') is not None:
                replace_group(h.engine, t['page'], t['rect'], t['group'], result.pdf_bytes, result.source, t['revision'])
            elif operation == 'replace' and not t.get('insert_inline'):
                h.engine.replace_formula_region(t['page'], t['rect'], result.pdf_bytes, result.source,
                                                t['revision'], confirmed=True, selection=t.get('selection'))
            elif operation == 'edit':
                h.engine.replace_owned_formula(t['handle'], result.pdf_bytes, result.source)
            else:
                self._insert_rendered(t, result)
        except Exception as error:
            if (operation in ('replace', 'append') and h.engine.doc is not t['document']
                    and h.engine.revision == t['revision'] + 1):
                # mutate() restored the pre-submit PDF in a new Document.
                t.update(document=h.engine.doc, revision=h.engine.revision)
                if 'inline' in t:
                    h.rebind_inline_revision()
                    if t.get('owned_inline'):
                        t['owned_inline'] = h.inline_context['owned_text']
            if isinstance(error, FormulaSeparationError):
                t['operation'] = 'append'
                dialog.set_replace_unavailable(str(error))
                dialog.set_render_result(result)
            else:
                dialog.set_render_error(str(error))
            return
        finally:
            self._submitting = False
        dialog.accept()
        if 'inline' in t:
            if append:
                h.formula_page_appended_with_inline()
                return
            h.view.finish_inline(restore_base=True)
            h.inline_context = None
            h._set_tool_mode(h._base_mode)
        if append:
            h.index = h.engine.page_count - 1
        h.refresh(preserve_view=True, changed_pages=None if append else {t['page']})
        h.status.setText('公式已更新。')

    def _recognize_original(self, expected_dialog=None, expected_target=None):
        dialog, target = self.dialog, self.target
        if (dialog is None or not self._current()
                or (expected_dialog is not None and dialog is not expected_dialog)
                or (expected_target is not None and target is not expected_target)
                or target.get('operation') not in ('replace', 'append')
                or (not target.get('snapshot') and target.get('ocr_image') is None)):
            return
        if not dialog.draft().get('text'):
            self._queue_ocr(target.get('ocr_image'))

    def _ocr_runtime(self):
        return self.host.ocr_python, self.host.ocr_model_path

    def _same_ocr_dialog(self, request):
        return self.dialog is request.dialog and self.target is request.target

    def _current_ocr(self, request):
        h = self.host
        return (self._same_ocr_dialog(request) and self._current()
                and request.config == getattr(h, 'ocr_config', None)
                and (request.cloud or
                     (not h._local_ocr_closing and request.runtime == self._ocr_runtime())))

    def _queue_ocr(self, image):
        request = _FormulaOCRRequest(self.dialog, self.target, self._ocr_runtime(),
                                     QImage(image) if image is not None else None,
                                     getattr(self.host, 'ocr_config', None))
        self._ocr_pending = request
        if self._ocr_active is not None:
            request.dialog.set_ocr_state('cancelling', restart=True)
            self._cancel_active_ocr()
        else:
            request.dialog.set_ocr_state('queued', restart=True)
        self._pump_ocr()

    def invalidate_ocr(self):
        """Cancel stale formula work; shared region OCR is owned by the host."""
        pending = self._ocr_pending
        if pending is not None and not self._current_ocr(pending):
            self._ocr_pending = None
            if self._same_ocr_dialog(pending):
                pending.dialog.set_ocr_state('done', '文档或识别配置已变化，识别已停止。')
        active = self._ocr_active
        if active is not None and not self._current_ocr(active):
            if self._same_ocr_dialog(active) and self._ocr_pending is None:
                active.dialog.set_ocr_state('cancelling', cancellable=False)
            self._cancel_active_ocr()

    def _pump_ocr(self):
        self.invalidate_ocr()
        if self._ocr_active is not None:
            if not self._ocr_cancelling:
                self._ocr_wait.start()  # also guard direct document mutations during OCR
            return
        h, request = self.host, self._ocr_pending
        if request is None:
            return
        if request.cloud:
            self._start_cloud_ocr(request)
            return
        if h._local_ocr_worker is not None or h._local_ocr_reset:
            self._ocr_wait.start()
            return
        self._ocr_wait.stop()
        self._ocr_pending = None
        if not h.check_component('xiaomi_ocr'):
            request.dialog.set_ocr_state('done', 'AI OCR 组件无法加载，请检查安装文件。')
            return
        self._ocr_active = request
        request.dialog.set_ocr_state('preparing')
        h._local_ocr_used = True
        session = h._local_ocr_session
        try:
            h._launch_local_ocr(lambda worker: self._run_ocr(request, session, worker),
                                lambda worker: self._ocr_finished(request, worker),
                                progress=lambda _value, state: self._ocr_progress(request, state))
        except Exception as error:
            self._ocr_active = None
            request.dialog.set_ocr_state('done', f'无法启动公式识别：{error}')
            return
        self._ocr_worker = h._local_ocr_worker
        self._ocr_wait.start()

    def _start_cloud_ocr(self, request):
        h = self.host
        service = h.ai_ocr
        if service.busy:
            self._ocr_wait.start()
            return
        self._ocr_wait.stop()
        self._ocr_pending = None
        if not h.check_component('ai'):
            request.dialog.set_ocr_state('done', 'AI OCR 组件缺失，请检查安装文件。')
            return
        if not service.resume():
            request.dialog.set_ocr_state('done', '上一项 AI OCR 正在结束，请稍后重试。')
            return
        if self._cloud_service is not service:
            if self._cloud_service is not None:
                self._cloud_service.stateChanged.disconnect(self._cloud_progress)
                self._cloud_service.settled.disconnect(self._cloud_finished)
            service.stateChanged.connect(self._cloud_progress)
            service.settled.connect(self._cloud_finished)
            self._cloud_service = service
        self._ocr_active = request
        request.dialog.set_ocr_state('preparing')
        target = request.target
        try:
            self._cloud_id = service.start_formula(
                request.config, image=request.image,
                snapshot=target.get('snapshot') if request.image is None else None,
                rect=(target.get('ocr_rect') or target.get('rect')) if request.image is None else None,
                is_current=lambda: self._cloud_current(request))
        except OCRError as error:
            self._ocr_active = None
            request.dialog.set_ocr_state('done', f'无法启动公式识别：{error}')
            return
        except Exception:
            self._ocr_active = None
            request.dialog.set_ocr_state('done', '无法启动公式识别，请重试。')
            return
        self._ocr_wait.start()

    def _cloud_current(self, request):
        return (self._ocr_active is request and not self._ocr_cancelling
                and self._ocr_pending is None and self._current_ocr(request))

    def _cloud_progress(self, request_id, state):
        request = self._ocr_active
        if request_id == self._cloud_id and request is not None and self._cloud_current(request):
            request.dialog.set_ocr_state(state)

    def _take_finished_ocr(self):
        was_cancelled = self._ocr_cancelling
        self._ocr_active = self._ocr_worker = self._cloud_id = None
        self._ocr_cancelling = False
        self._ocr_wait.stop()
        return was_cancelled

    def _wait_for_latest_ocr(self):
        if self._ocr_pending is None:
            return False
        if self._same_ocr_dialog(self._ocr_pending):
            self._ocr_pending.dialog.set_ocr_state('queued')
        self._ocr_wait.start()
        return True

    def _cloud_finished(self, request_id, outcome):
        request = self._ocr_active
        if request_id != self._cloud_id or request is None:
            return
        was_cancelled = self._take_finished_ocr()
        if self._wait_for_latest_ocr() or not self._same_ocr_dialog(request):
            return
        if not self._current_ocr(request):
            message = '文档或识别配置已变化，识别结果已丢弃。'
        elif was_cancelled or outcome['status'] == 'cancelled':
            message = '识别已取消。'
        elif outcome['status'] == 'ok':
            message = self._apply_ocr_text(request, outcome['result'])
        else:
            message = outcome.get('error') or '识别未完成，请重试。'
        if fee := outcome.get('fee'):
            message = f'{message} · {fee}'
        request.dialog.set_ocr_state('done', message)

    @staticmethod
    def _run_ocr(request, session, worker):
        from xiaomi_local import get_session

        if worker.cancelled:
            return None
        image = opaque_formula_image(request.image) if request.image is not None else None
        if worker.cancelled:
            return None
        session = session or get_session(*request.runtime)
        session.temporary_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='paperdesk-formula-', dir=session.temporary_root) as tmp:
            path = Path(tmp) / 'formula.png'
            if image is None:
                with fitz.open(stream=request.target['snapshot'], filetype='pdf') as doc:
                    page = doc[0]
                    clip = fitz.Rect(request.target.get('ocr_rect') or request.target['rect']) * page.rotation_matrix
                    page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5), clip=clip, alpha=False).save(path)
            elif not image.save(str(path), 'PNG'):
                raise ValueError('无法准备剪贴板图片。')
            if worker.cancelled:
                return None
            if path.stat().st_size > MAX_IMAGE_BYTES:
                raise ValueError('公式图片过大，请裁剪识别区域。')
            if session.status()['state'] != 'ready':
                worker.progress.emit(0, 'warming')
                try:
                    session.warmup(cancelled=lambda: worker.cancelled)
                finally:
                    if worker.cancelled:
                        try:
                            session.cancel_warmup()
                        except Exception as error:
                            worker.formula_cancel_error = str(error) or type(error).__name__
                            raise
            if worker.cancelled:
                return None
            worker.progress.emit(0, 'recognizing')
            return session.recognize(path, task='formula', max_tokens=512, cancelled=lambda: worker.cancelled)

    def _ocr_progress(self, request, state):
        if (self._ocr_active is request and self._ocr_worker is not None
                and not self._ocr_worker.cancelled and self._current_ocr(request)):
            request.dialog.set_ocr_state(state)

    def _ocr_finished(self, request, worker):
        if self._ocr_active is not request:
            return
        self._take_finished_ocr()
        cancel_error = getattr(worker, 'formula_cancel_error', '')
        if cancel_error:
            pending, self._ocr_pending = self._ocr_pending, None
            self._ocr_wait.stop()
            recipient = pending or request
            message = f'取消未完成：{cancel_error}'
            if self._same_ocr_dialog(recipient):
                recipient.dialog.set_ocr_state('done', message)
            else:
                self.host.status.setText(message)
            return
        if self._wait_for_latest_ocr() or not self._same_ocr_dialog(request):
            return
        dialog = request.dialog
        if not self._current_ocr(request):
            message = '文档或识别配置已变化，识别结果已丢弃。'
        elif worker.cancelled:
            message = '识别已取消。'
        elif worker.error_text:
            message = f'识别未完成：{worker.error_text}'
        else:
            message = self._apply_ocr_text(request, worker.result_value)
        dialog.set_ocr_state('done', message)

    @staticmethod
    def _apply_ocr_text(request, result):
        try:
            text = formula_ocr_latex(result)
            request.dialog.apply_recognized_latex(text)
            return '已生成 LaTeX 草稿，请核对参考图后应用。'
        except Exception as error:
            return f'识别未完成：{error}'

    def _cancel_active_ocr(self):
        if self._ocr_active is None or self._ocr_cancelling:
            return
        self._ocr_cancelling = True
        if self._cloud_id is not None:
            self._cloud_service.cancel(self._cloud_id)
        elif self._ocr_worker is not None:
            self._ocr_worker.cancelled = True

    def _cancel_ocr(self):
        pending, self._ocr_pending = self._ocr_pending, None
        self._ocr_wait.stop()
        if self._ocr_active is not None:
            if self._same_ocr_dialog(self._ocr_active):
                self.dialog.set_ocr_state('cancelling', cancellable=False)
            elif pending is not None and self._same_ocr_dialog(pending):
                pending.dialog.set_ocr_state('done', '识别已取消。')
            self._cancel_active_ocr()
            return
        if pending is not None and self._same_ocr_dialog(pending):
            self.dialog.set_ocr_state('done', '识别已取消。')

    def cancel(self):
        self.service.cancel()
        self._cancel_ocr()

    def _closed(self, result):
        self.cancel()
        dialog, self.dialog = self.dialog, None
        self.target = None
        self.job = None
        if dialog is not None:
            dialog.deleteLater()

    def shutdown(self):
        self.cancel_quick_formula()
        self._quick_service.shutdown()
        self.cancel()
        self.service.shutdown()
