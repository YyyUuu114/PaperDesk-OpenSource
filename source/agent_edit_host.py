"""Bind an approved chat proposal to the live PDF and its normal edit history."""
from collections import OrderedDict
from pathlib import Path
from uuid import uuid4

import pymupdf as fitz
from PySide6.QtCore import QTimer

from recovery_ui import background


_NAMES = {
    'highlight_text': '文字高亮', 'highlight_region': '区域高亮', 'highlight_line': '荧光笔画线',
    'note': '添加批注', 'text_box': '插入文本框', 'formula': '插入公式',
    'convert_formula': '转换选区为公式', 'image': '插入图片',
}
_IMAGE_LIMIT = 12 * 1024 * 1024


class AgentEditHost:
    def __init__(self, window, sidebar):
        self.window = window
        self.sidebar = sidebar
        self.assets = {}
        self.image_name = ''
        self.sent_image_path = None
        self.pending = None
        self.preparing = None
        self.generation = None
        self.had_session = False
        self.receipts = OrderedDict()
        self.applied_revision = None
        sidebar.editToolsToggled.connect(self.toggled)
        sidebar.editApplyRequested.connect(self.apply)
        sidebar.editDiscardRequested.connect(self.discard)
        sidebar.editUndoRequested.connect(self.undo)
        self.sync()

    def enabled(self):
        engine = self.window.engine
        return bool(engine.doc is not None and not engine.read_only and self.sidebar.edit_tools_enabled)

    def sync(self):
        h = self.window
        self.sidebar.set_edit_available(h.engine.doc is not None and not h.engine.read_only)
        if self.pending is not None and (self.pending.document is not h.engine.doc
                                         or self.pending.revision != h.engine.revision):
            self.invalidate()
        if self.applied_revision is not None and self.applied_revision != h.engine.visual_revision:
            self.applied_revision = None
            self.sidebar.clear_edit_proposal()

    def invalidate(self):
        self.pending = self.preparing = self.applied_revision = None
        self.assets.clear()
        self.image_name = ''
        self.sent_image_path = None
        self.sidebar.clear_edit_proposal()
        if self.window._agent is not None:
            self.window._agent.invalidate_pdf_tools()

    def reset(self):
        self.invalidate()
        self.sidebar.reset_edit_tools()
        self.receipts.clear()
        self.generation = None
        self.had_session = False

    def session_changed(self, generation, has_session):
        if self.had_session and self.generation != generation:
            self.invalidate()
            self.sidebar.reset_edit_tools()
        self.generation = generation
        self.had_session = has_session

    def toggled(self, enabled):
        if not enabled:
            self.invalidate()
            active = self.window._ai_active
            if active and active['plan'].get('pdf_tools'):
                self.window.cancel_ai(reason='编辑工具已关闭。')

    def _selection(self, agent):
        h = self.window
        current = [(i, tag) for i, tag in enumerate(agent.tags) if tag['page'] == h.index + 1]
        if len(current) == 1:
            i, tag = current[0]
            located = agent.locate_tag(-1, i)
            if located:
                region = tag.get('kind') == 'region'
                return dict(page=h.index, rects=[list(r) for r in located[1]],
                            text='' if region else tag['text'], kind='region' if region else 'text')
        if current:
            return None
        payload = h.view.original_selection_payload()
        if payload and payload.get('text') and payload.get('page', h.index) == h.index:
            rects = payload.get('rects') or [fitz.Quad(q).rect for q in payload.get('quads', ())]
            if rects:
                selected = dict(page=h.index, rects=[list(r) for r in rects],
                                text=payload['text'], kind='text')
                if payload.get('quads'):
                    selected['quads'] = [[list(p) for p in fitz.Quad(q)] for q in payload['quads']]
                if payload.get('source_text'):
                    selected['source_text'] = payload['source_text']
                return selected
        return None

    def send(self, agent, question, attachment):
        if not self.enabled():
            return agent.send(question, attachment)
        if self.pending is not None or self.preparing is not None:
            self.window.status.setText('请先应用或放弃当前编辑建议。')
            return False
        assets = {}
        name = ''
        path = self.sidebar.edit_image_path
        if path:
            file = Path(path)
            try:
                if not file.is_file() or file.stat().st_size > _IMAGE_LIMIT:
                    raise ValueError('请选择不超过 12 MiB 的图片。')
                with file.open('rb') as stream:
                    data = stream.read(_IMAGE_LIMIT + 1)
                if not 0 < len(data) <= _IMAGE_LIMIT:
                    raise ValueError('图片为空或超过 12 MiB。')
            except (OSError, ValueError) as error:
                self.window.error(error)
                return False
            assets['image_' + uuid4().hex] = data
            name = file.name
        context = dict(enabled=True, selection=self._selection(agent), asset_ids=list(assets))
        if not agent.send(question, attachment, tool_context=context):
            return False
        self.assets, self.image_name, self.sent_image_path = assets, name, path
        self.applied_revision = None
        self.sidebar.clear_edit_proposal()
        return True

    def settled(self, success):
        if success and self.sent_image_path and self.sent_image_path == self.sidebar.edit_image_path:
            self.sidebar.clear_edit_image()
        self.sent_image_path = None
        if self.pending is None or self.pending.action['op'] != 'image':
            self.assets.clear()
            self.image_name = ''

    def summary(self, proposal):
        action = proposal.action
        parts = []
        if action['op'] == 'image':
            parts.append(self.image_name)
        if action['op'] in ('highlight_text', 'convert_formula') and proposal.selection:
            selection = proposal.selection
            rects = selection.get('rects', ())
            if rects:
                parts.append('选区 ' + str(rects[0]) + (f' 等 {len(rects)} 行' if len(rects) > 1 else ''))
            parts.append(selection.get('text') or '已标记区域')
        for key, label in (('point', '位置'), ('rect', '范围'), ('points', '端点'),
                           ('size', '字号'), ('width', '线宽')):
            if key in action:
                parts.append(label + ' ' + str(action[key]))
        if action.get('text'):
            parts.append(action['text'])
        return ' · '.join(parts)

    def proposed(self, proposal):
        if not self.enabled():
            return False
        self.pending = proposal
        action = proposal.action
        self.sidebar.show_edit_proposal(proposal, [(_NAMES[action['op']], action['page'],
                                                   self.summary(proposal))])
        return True

    def discard(self, proposal):
        if proposal is self.pending:
            self.invalidate()
            self.window.status.setText('已放弃编辑建议。')

    def undo(self):
        h = self.window
        if (self.applied_revision is not None and self.applied_revision == h.engine.visual_revision
                and not self.has_draft()):
            h.undo_action()

    def has_draft(self):
        h = self.window
        return h.view.has_inline or h._sidebar_text_draft() or h.formula_quick_edit.has_draft()

    def apply(self, proposal):
        h = self.window
        if proposal is not self.pending or self.preparing is not None:
            return
        if self.has_draft() or h.busy or h.ai_busy:
            self.proposed(proposal)
            h.status.setText('请先完成当前编辑或等待任务结束，再应用建议。')
            return
        if not self.enabled() or not h._agent.take_pdf_tool(proposal):
            self.invalidate()
            h.status.setText('编辑建议已失效，请重新发送。')
            return
        if proposal.action['op'] not in ('formula', 'convert_formula'):
            self._commit(proposal)
            return
        from agent_pdf_tools import prepare_pdf_formula

        job = self.preparing = background(lambda: prepare_pdf_formula(proposal.action))
        h.status.setText('正在排版公式…')
        def finish():
            if self.preparing is not job:
                return
            if not job.done():
                QTimer.singleShot(40, h, finish)
                return
            self.preparing = None
            try:
                rendered = job.result()
            except Exception as exc:
                self.invalidate()
                h.error(exc)
                return
            self._commit(proposal, rendered)
        QTimer.singleShot(0, h, finish)

    def _commit(self, proposal, rendered=None):
        from agent_pdf_tools import execute_pdf_tool

        h = self.window
        if (proposal is not self.pending or not self.enabled() or h.busy or h.ai_busy or self.has_draft()
                or proposal.document is not h.engine.doc or proposal.revision != h.engine.revision):
            self.invalidate()
            h.status.setText('文档或编辑状态已变化，请重新发送。')
            return
        action = proposal.action
        op, page = action['op'], action['page']
        summary = self.summary(proposal)
        assets = self.assets.copy()
        before = h.engine.visual_revision
        self.invalidate()
        applied = False
        def write():
            nonlocal applied
            execute_pdf_tool(h.engine, action, expected_document=proposal.document,
                             expected_revision=proposal.revision, assets=assets, selection=proposal.selection,
                             prepared_formula=rendered)
            applied = True
        annotation = op.startswith('highlight_') or op == 'note'
        h.edit(write, preserve_view=True, annotation_only=annotation, annotation_page=page - 1,
               changed_pages={page - 1})
        if not applied:
            return
        after = h.engine.visual_revision
        receipt_id = uuid4().hex[:12]
        reference = f'{_NAMES[op]} · 第 {page} 页〔{receipt_id}〕'
        receipt = reference + ('\n' + summary if summary else '')
        self.receipts[after] = (before, reference, proposal.provider)
        while len(self.receipts) > h.engine.HISTORY_LIMIT * 2:
            self.receipts.popitem(last=False)
        self.applied_revision = after
        h._agent.record_edit('已应用 · ' + receipt, proposal.provider)
        self.sidebar.show_edit_applied()
        h.status.setText('PDF 修改已应用，可撤销。')

    def history_changed(self, before, after, *, redo):
        receipt = self.receipts.get(after if redo else before)
        if receipt and receipt[0] == (before if redo else after) and self.window._agent:
            label = '已重做' if redo else '已撤销'
            self.window._agent.record_edit(label + ' · ' + receipt[1], receipt[2])
