from contextlib import ExitStack
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import pymupdf as fitz

from agent_chat import AgentChat
from agent_context import apply_prepared
from ai_session import PROVIDERS
from ai_worker import run


class _Host:
    def __init__(self, root):
        self.index = 1
        self.provider = 0
        self.busy = self.ai_busy = False
        self.path = str(Path(root) / 'lecture.pdf')
        Path(self.path).touch()
        doc = fitz.open()
        for _ in range(12):
            doc.new_page()
        self.engine = SimpleNamespace(doc=doc, revision=7, page_count=12, source_path=self.path,
                                      dirty=False, _source_fingerprint=(1, 1, 0, 0, bytes(32)))
        self._render_files = SimpleNamespace(name=root)
        self._render_source = self.path, '', id(self.engine.doc), 7
        self.ai_context_limit = SimpleNamespace(value=lambda: 32000)
        self.ai_output_limit = SimpleNamespace(value=lambda: 1280)
        self.status = SimpleNamespace(setText=lambda text: None)
        self.ai_prompt = SimpleNamespace(toPlainText=lambda: '', setPlainText=lambda text: setattr(self, 'draft', text))
        self.tools_enabled = False
        self.proposals = []

    def require_doc(self, **kwargs):
        return True

    def ai_request_settings(self):
        return PROVIDERS[self.provider][1:]

    def agent_capabilities(self):
        return {'vision': True, 'pdf': self.provider == 0}

    def agent_show(self, messages, has_session):
        self.messages = messages

    def agent_tag_added(self, label):
        pass

    def agent_tags_clear(self):
        pass

    def preflight_ai(self, *args):
        self.estimated_messages = args[0]
        return {}

    def _start_ai(self, settings, messages, billing, **fields):
        self.active = fields
        self.sent_messages = messages

    def agent_pdf_tools_enabled(self):
        return self.tools_enabled

    def agent_pdf_tool_proposed(self, proposal):
        self.proposals.append((proposal, self.messages[-1]['content']))

    def error(self, error):
        raise error


class AgentChatTests(unittest.TestCase):
    def test_manual_requests_after_edits_read_latest_revision_without_resending_old_attachment(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as cleanup:
            host = _Host(tmp)
            host.provider = 1
            host.tools_enabled = True
            chat = AgentChat(host)
            chat.bind(host.path)
            cleanup.callback(chat._drop_index)
            options = {'enabled': True}

            def snapshot():
                path = str(Path(tmp) / f'revision-{id(host.engine.doc)}-{host.engine.revision}.pdf')
                host.engine.doc.save(path)
                host.engine.dirty = True
                host._render_source = path, '', id(host.engine.doc), host.engine.revision

            def finish_attached_turn(question):
                self.assertTrue(chat.send(question, 'markdown', tool_context=options))
                active = host.active
                self.assertEqual(active['agent']['document_version'], active['pdf_tools']['document_version'])
                self.assertEqual(active['agent']['document_version'], [id(host.engine.doc), host.engine.revision])
                plan = {key: active[key] for key in ('agent', 'page', 'source', 'pdf_tools')}
                plan.update(url='http://127.0.0.1:1', model='deepseek-flash', protocol='chat',
                            output_limit=1280, messages=host.sent_messages)
                events = [dict(type='prepare', request_id=1, plan=plan, work_dir=tmp),
                          dict(type='grant', request_id=1, timeout_seconds=3)]
                frames = io.BytesIO(b''.join((json.dumps(event) + '\n').encode() for event in events))
                outgoing = io.BytesIO()
                result = {'choices': [{'message': {'role': 'assistant', 'content': '已准备建议。', 'tool_calls': [
                    {'type': 'function', 'id': 'call_1', 'function': {'name': 'note', 'arguments':
                      json.dumps({'page': 2, 'point': [50, 80], 'text': '文档内便签'})}}]}}]}
                with active['source_lease'], patch('ai_client._post', return_value=result) as transport:
                    self.assertEqual(run(frames, outgoing, credential_runner=lambda _url, send: send('fixture')), 0)
                prepared, settled = [json.loads(line) for line in outgoing.getvalue().splitlines()][-2:]
                apply_prepared(host.sent_messages, prepared)
                chat.completed(active, {'status': 'ok', 'result': settled['result']}, True)
                proposal = host.proposals[-1][0]
                self.assertTrue(chat.take_pdf_tool(proposal))
                self.assertFalse(chat.take_pdf_tool(proposal))
                return transport.call_args.args[3]['messages']

            host.engine.doc[1].insert_text((30, 60), 'Initial source content')
            snapshot()
            first = finish_attached_turn('添加首个便签。')
            first_index = host.active['agent']['index_path']
            self.assertIn('Initial source content', str(first))
            self.assertNotIn('Updated source content', str(first))

            host.engine.doc[1].insert_text((30, 90), 'Updated source content')
            host.engine.revision += 1
            snapshot()
            chat.record_edit('已应用 · PRIVATE RECEIPT', 'deepseek')
            self.assertTrue(chat.send('继续提议。', tool_context=options))
            self.assertIsNone(host.active['source'])
            self.assertIsNone(host.active['agent'])
            self.assertIn('当前 PDF 已更新', str(host.sent_messages))
            self.assertNotIn('Initial source content', str(host.sent_messages))
            self.assertNotIn('PRIVATE RECEIPT', str(host.sent_messages))

            second = finish_attached_turn('用当前资料提出后续便签。')
            second_index = host.active['agent']['index_path']
            self.assertNotEqual(first_index, second_index)
            self.assertEqual(str(second).count('Updated source content'), 1)
            self.assertEqual(str(second).count('Initial source content'), 1)
            self.assertIn('当前 PDF 已更新', str(second))
            self.assertEqual(len(host.proposals), 2)

            old = host.engine.doc
            # Undo/redo can reinstall the in-memory document.
            host.engine.doc = fitz.open(stream=Path(host._render_source[0]).read_bytes(), filetype='pdf')
            old.close()
            cleanup.callback(host.engine.doc.close)
            self.assertTrue(chat.send('再看当前版。', tool_context=options))
            self.assertIn('当前 PDF 已更新', str(host.sent_messages))
            snapshot()
            finish_attached_turn('对已重载的文档继续提出便签。')
            self.assertNotEqual(second_index, host.active['agent']['index_path'])

    def test_edit_turn_is_aborted_if_document_changes_during_budget_check(self):
        for change in ('new revision', 'other document'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                host = _Host(tmp)
                host.tools_enabled = True
                chat = AgentChat(host)
                chat.bind(host.path)

                def preflight(*_):
                    if change == 'new revision':
                        host.engine.revision += 1
                    else:
                        host.engine.doc = fitz.open()
                    return {}

                with patch.object(host, 'preflight_ai', side_effect=preflight):
                    with self.assertRaisesRegex(ValueError, '当前 PDF 已变化'):
                        chat.send('根据本页添加便签。', 'page', tool_context={'enabled': True})
                self.assertFalse(hasattr(host, 'active'))
                self.assertEqual(chat.session.messages, [])

    def test_proposal_and_answer_persist_before_host_confirmation_and_consume_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = _Host(tmp)
            host.tools_enabled = True
            chat = AgentChat(host)
            chat.bind(host.path)
            options = {'enabled': True, 'selection': {'page': 1, 'kind': 'region',
                       'rects': [[10, 20, 60, 75]], 'text': 'private selection text'}}
            self.assertTrue(chat.send('把框选内容改成公式。', tool_context=options))
            self.assertIsNone(host.active['source'])
            self.assertEqual(host.active['pdf_tools']['selection'], {'kind': 'region', 'rect': [10, 20, 60, 75]})
            self.assertNotIn('private selection text', str(host.sent_messages))
            self.assertGreater(len(host.estimated_messages), len(host.sent_messages))
            options['selection']['rects'][0][0] = 50
            action = {'op': 'convert_formula', 'page': 2, 'text': r'\sqrt{x^2+1}'}
            outcome = {'status': 'ok', 'result': {'status': 'completed', 'content': '我已准备公式。',
                                                  'edit_action': action}}
            chat.completed(host.active, outcome, True)
            chat.completed(host.active, outcome, True)
            [(proposal, text)] = host.proposals
            self.assertEqual(proposal.action, action)
            self.assertEqual(proposal.selection['rects'], [[10, 20, 60, 75]])
            self.assertIs(proposal.document, host.engine.doc)
            self.assertEqual(proposal.revision, host.engine.revision)
            self.assertIn('我已准备公式。', text)
            self.assertIn('转换选区公式', text)
            self.assertTrue(chat.take_pdf_tool(proposal))
            self.assertFalse(chat.take_pdf_tool(proposal))
            chat.record_edit('已应用公式修改。', proposal.provider)
            self.assertEqual(chat.session.messages[-1]['content'], '已应用公式修改。')
            self.assertTrue(chat.session.messages[-1]['local_edit'])
            chat.context.clear()  # Force the next turn to hydrate history from disk-style records.
            self.assertTrue(chat.send('继续解释。'))
            self.assertNotIn('已应用公式修改', str(host.sent_messages))

    def test_explicit_native_tag_text_and_precise_selection_have_separate_payloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = _Host(tmp)
            host.tools_enabled = True
            page = host.engine.doc[host.index]
            page.insert_text((56, 180), 'x + 1')
            quad = next(iter(page.search_for('x + 1', quads=True)))
            host.engine.doc.tobytes()
            selection = {'page': host.index, 'kind': 'text', 'source': 'pdf',
                         'text': 'x + 1', 'source_text': 'x+1', 'quads': [quad]}
            chat = AgentChat(host)
            chat.bind(host.path)
            chat.tag(selection)
            self.assertTrue(chat.send('请转成公式。', tool_context={'enabled': True, 'selection': selection}))
            self.assertIn('x + 1', str(host.sent_messages))
            self.assertNotIn('x+1', str(host.sent_messages))
            request = host.active['details']['pdf_tool_request']
            self.assertEqual(request['selection']['source_text'], 'x+1')
            self.assertEqual(request['selection']['quads'], [[list(point) for point in quad]])

    def test_stale_disabled_cancelled_and_cross_document_results_never_propose(self):
        for state in ('disabled', 'revoked', 'model', 'revision', 'different document', 'cancel', 'late apply'):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as tmp:
                host = _Host(tmp)
                host.tools_enabled = True
                chat = AgentChat(host)
                chat.bind(host.path)
                self.assertTrue(chat.send('添加便签', tool_context={'enabled': True}))
                active = host.active
                outcome = {'status': 'ok', 'result': {'status': 'completed', 'content': None,
                    'edit_action': {'op': 'note', 'page': 2, 'point': [30, 60], 'text': '示例便签'}}}
                if state == 'disabled':
                    host.tools_enabled = False
                elif state == 'revoked':
                    chat.invalidate_pdf_tools()
                elif state == 'model':
                    host.provider = 1
                elif state == 'revision':
                    host.engine.revision += 1
                elif state == 'different document':
                    host.engine.doc = fitz.open()
                elif state == 'cancel':
                    active['cancel_reason'] = 'cancelled'
                if state == 'late apply':
                    chat.completed(active, outcome, True)
                    [(proposal, text)] = host.proposals
                    self.assertIn('添加便签', text)
                    host.engine.revision += 1
                    self.assertFalse(chat.take_pdf_tool(proposal))
                else:
                    chat.completed(active, outcome, True)
                    self.assertEqual(host.proposals, [])

    def test_tool_cost_is_checked_before_worker_and_spoofed_action_without_opt_in_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = _Host(tmp)
            host.tools_enabled = True
            chat = AgentChat(host)
            chat.bind(host.path)
            with patch.object(host, 'preflight_ai', side_effect=ValueError('额度不足')):
                with self.assertRaisesRegex(ValueError, '额度不足'):
                    chat.send('添加便签', tool_context={'enabled': True})
            self.assertFalse(hasattr(host, 'active'))
            self.assertTrue(chat.send('读一下当前页。'))
            self.assertNotIn('pdf_tools', host.active)
            result = {'status': 'completed', 'content': '普通回答。',
                      'edit_action': {'op': 'note', 'page': 2, 'point': [30, 60], 'text': '示例便签'}}
            chat.completed(host.active, {'status': 'ok', 'result': result}, True)
            self.assertEqual(host.proposals, [])
            self.assertEqual(chat.session.messages[-1]['content'], '普通回答。')

    def test_native_inline_and_region_locations_survive_reload_and_never_enter_text_attachment(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = _Host(tmp)
            page = host.engine.doc[1]
            page.insert_text((50, 70), 'same   same')
            page.set_rotation(90)
            host.engine.doc.tobytes()  # establish PDF identity for this in-memory fixture
            a, b = page.search_for('same')
            chat = AgentChat(host)
            chat.bind(host.path)
            chat.tag(dict(source='pdf', text='same', page=1, quads=[a.quad]))
            chat.tag(dict(source='inline', text='same', page=1, display_rects=[tuple(b * page.rotation_matrix)]))
            for idx, expected in enumerate((a, b)):
                number, (rect,) = chat.locate_tag(-1, idx)
                self.assertEqual(number, 1)
                self.assertLess(max(abs(i-j) for i, j in zip(rect, expected)), .001)
            chat.tag_region(1, (10, 20, 60, 75))
            old = chat._document_state()
            host.engine.revision += 1
            chat.annotations_changed((old[0], old[1] - 1))
            self.assertIsNone(chat.locate_tag(-1, 2))
            chat.annotations_changed(old)
            host._render_source = host.path, '', id(host.engine.doc), host.engine.revision
            self.assertEqual(chat.locate_tag(-1, 2), (1, ((10,20,60,75),)))
            self.assertTrue(chat.send('解释区域'))
            self.assertNotIn('page_key', str(host.active['agent']))
            chat.bind(host.path)
            self.assertEqual(chat.locate_tag(0, 0)[1], (tuple(a),))
            self.assertEqual(chat.locate_tag(0, 2), (1, ((10,20,60,75),)))
            history = chat.session.path
            other = fitz.open()
            other.new_page()
            other.new_page().insert_text((50, 70), 'same')
            other.tobytes()
            host.engine.doc = other
            chat.bind(str(Path(tmp) / 'another.pdf'))
            chat.import_chat(history)
            self.assertIsNone(chat.locate_tag(0, 0))
            self.assertIsNone(chat.locate_tag(0, 2))

    def test_legacy_text_requires_unique_match_and_delete_preserves_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = _Host(tmp)
            h.engine.doc[0].insert_text((30, 80), 'one twin twin')
            chat = AgentChat(h)
            chat.bind(h.path)
            chat.new()
            for text in ('one', 'twin'):
                chat.tag({'page': 0, 'text': text})
            self.assertTrue(chat.locate_tag(-1, 0))
            self.assertIsNone(chat.locate_tag(-1, 1))
            chat.send('解释')
            self.assertTrue(chat.delete_tag(0, 1))
            chat.bind(h.path)
            self.assertEqual(len(chat.session.messages[0]['tags']), 1)
            self.assertTrue(chat.locate_tag(0, 0))
            file = chat.session.path
            file.write_text('external', encoding='utf8')
            with patch('agent_chat.notify') as alert:
                self.assertTrue(chat.delete_tag(0, 0))
            self.assertTrue(chat.pending_save)
            self.assertEqual(file.read_text(encoding='utf8'), 'external')
            alert.call_args.kwargs['actions'][0][1]()
            self.assertEqual(chat.store.discover().messages[0]['tags'], [])
            chat.tag({'page': 0, 'text': 'one'})
            self.assertTrue(chat.delete_tag(-1, 0))
            self.assertFalse(chat.delete_tag(-1, 0))

    def test_text_only_pdf_guard_and_blocked_history_survive_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = _Host(tmp)
            host.provider = 1
            chat = AgentChat(host)
            chat.bind(host.path)
            self.assertTrue(chat.send('公式在哪？', 'pdf'))
            self.assertTrue(host.active['agent']['text_only_pdf'])
            self.assertEqual(host.active['agent']['mode'], 'markdown')
            chat.completed(host.active, {'status': 'error', 'error_code': 'agent_scan_text',
                                        'error': '需要视觉模型'}, True)
            self.assertEqual(host.draft, '公式在哪？')
            chat.bind(host.path)
            self.assertEqual(chat.session.messages[-1]['delivery'], 'blocked')
            self.assertTrue(chat.send('仅提取文字', 'markdown'))
            self.assertNotIn('text_only_pdf', host.active['agent'])
            chat.bind('')

    def test_full_scope_requires_explicit_provider_and_plain_followups_do_no_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = _Host(tmp)
            chat = AgentChat(host)
            chat.bind(host.path)
            self.assertTrue(chat.send('概述全文', 'pdf'))
            chat.completed(host.active, {'status': 'ok', 'result': {'content': '测试答案'}}, True)
            chat.bind(host.path)
            self.assertTrue(chat.send('再说简单一点'))
            self.assertIsNone(host.active['agent'])
            # A restored transcript cannot renew book access. The user must
            # attach the PDF again in this session before cross-page lookup.
            self.assertTrue(chat.tag({'page': 1, 'text': 'impedance'}))
            self.assertTrue(chat.send('其他页如何定义？'))
            self.assertIsNone(host.active['agent'])
            self.assertTrue(chat.send('继续阅读整本', 'pdf'))
            chat.completed(host.active, {'status': 'ok', 'result': {'content': '继续阅读'}}, True)
            self.assertTrue(chat.tag({'page': 1, 'text': 'impedance'}))
            self.assertTrue(chat.send('其他页如何定义？'))
            self.assertEqual(host.active['agent']['mode'], 'references')
            self.assertEqual(host.active['agent']['tags'], ['impedance'])
            host.provider = 1
            self.assertTrue(chat.tag({'page': 1, 'text': 'impedance'}))
            self.assertTrue(chat.send('解释这个词'))
            self.assertIsNone(host.active['agent'])
            chat.bind('')

    def test_explicit_quoted_term_and_new_pdf_do_not_inherit_old_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = _Host(tmp)
            chat = AgentChat(host)
            chat.bind(host.path)
            chat.new()
            self.assertEqual(chat._lookup_terms('哪些页提到了「阻抗」？', []), ['阻抗'])
            self.assertEqual(chat._lookup_terms('哪些页定义了电流？', []), ['电流'])
            self.assertEqual(chat._lookup_terms('请用简单的话解释', []), [])
            chat.document_scope = True
            chat.bind(str(Path(tmp) / 'other.pdf'))
            self.assertFalse(chat.document_scope)
            self.assertIsNone(chat.session)

    def test_region_tags_are_deferred_and_restored_to_composer_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = _Host(tmp)
            chat = AgentChat(host)
            chat.bind(host.path)
            self.assertTrue(chat.tag_region(0, (12, 13, 77, 85)))
            self.assertTrue(chat.tag_region(2, (1, 2, 23, 35)))
            self.assertTrue(chat.tag_region(0, (12, 13, 77, 85)))
            self.assertEqual(len(chat.tags), 2)
            self.assertFalse(hasattr(host, 'active'))
            self.assertTrue(chat.send('Compare these two regions.'))
            self.assertFalse(chat.tags)
            plan = host.active['agent']
            self.assertEqual(plan['mode'], 'regions')
            self.assertEqual([r['page'] for r in plan['regions']], [0, 2])
            self.assertNotIn('index_path', plan)
            self.assertNotIn('_source', chat.session.messages[-1]['tags'][0])
            chat.completed(host.active, {'status': 'cancelled', 'error': 'fixture'}, True)
            self.assertEqual(host.draft, 'Compare these two regions.')
            self.assertEqual([t['kind'] for t in chat.tags], ['region', 'region'])
            self.assertTrue(chat.send(host.draft))
            self.assertEqual(plan['regions'], host.active['agent']['regions'])

    def test_region_tag_cannot_be_reused_after_document_revision_or_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = _Host(tmp)
            chat = AgentChat(host)
            chat.bind(host.path)
            chat.tag_region(1, (0, 0, 80, 70))
            host.engine.revision += 1
            with self.assertRaisesRegex(ValueError, '重新框选'):
                chat.send('stale tag')
            self.assertFalse(hasattr(host, 'active'))
            chat.bind(str(Path(tmp) / 'other.pdf'))
            self.assertEqual(chat.tags, [])

class PrivacyTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(folder)
        self.host = _Host(folder)
        self.addCleanup(self.host.engine.doc.close)
        self.chat = AgentChat(self.host)
        self.chat.bind(self.host.path)
        self.addCleanup(self.chat._drop_index)
        self.chat.new()
        self.chat.record_edit('original', 'openai')
        self.original = self.chat.session
        self.before = self.original.path.read_bytes()

    def test_temporary_import_delete_and_late_result(self):
        c = self.chat
        old = c.generation
        c.set_temporary(True)
        c.completed({'details': {'generation': old}}, {}, True)
        self.assertEqual(c.session.messages, [])
        c.record_edit('temporary', 'openai')
        c.import_chat(self.original.path)
        c.record_edit('private', 'openai')
        db = Path(c._index_path((1, 2)))
        db.write_bytes(b'index')
        c.delete_current()
        self.assertFalse(db.exists())
        c.set_temporary(False)
        self.assertIs(c.session, self.original)
        self.assertEqual(self.original.path.read_bytes(), self.before)
        self.assertEqual(list(self.root.glob('*.md')), [self.original.path])

    def test_paused_auto_save_and_save_as(self):
        c = self.chat
        c.set_auto_save(False)
        c.record_edit('paused', 'openai')
        c.saved_as(self.root / 'new.pdf')
        self.assertEqual(self.original.path.read_bytes(), self.before)
        self.assertEqual(list(self.root.glob('*.md')), [self.original.path])
        c.set_auto_save(True)
        self.assertIn('paused', c.session.path.read_text(encoding='utf8'))
        self.assertNotEqual(c.session.path, self.original.path)
        c.set_temporary(True)
        c.record_edit('private', 'openai')
        c.saved_as(self.root / 'private.pdf')
        c.new()
        c.set_temporary(False)
        self.assertIsNone(c.session)
        self.assertEqual(len(list(self.root.glob('*.md'))), 2)

    def test_clear_only_own_index(self):
        c = self.chat
        db = Path(c._index_path((1, 1)))
        db.write_bytes(b'cache')
        other = self.root / 'pages.sqlite'
        other.write_bytes(b'other')
        self.host.ai_busy = True
        with self.assertRaises(ValueError):
            c.clear_index()
        self.assertTrue(db.exists())
        self.host.ai_busy = False
        c.clear_index()
        self.assertFalse(db.parent.exists())
        self.assertEqual(other.read_bytes(), b'other')
        self.assertIs(c.session, self.original)

    def test_declined_storage_preserves_files_and_temporary_never_prompts(self):
        c = self.chat
        with patch.object(self.host, 'confirm_chat_storage', create=True, return_value=False) as ask:
            self.assertFalse(c.new())
            self.assertFalse(c.import_chat(self.original.path))
            self.assertIs(c.session, self.original)
            self.assertEqual(ask.call_count, 2)
            c.set_temporary(True)
            self.assertTrue(c.new())
            self.assertTrue(c.import_chat(self.original.path))
            c.record_edit('private', 'openai')
            self.assertEqual(ask.call_count, 2)
            c.set_temporary(False)
            c.saved_as(self.root / 'new.pdf')
            self.assertFalse(c.auto_save)
            c.set_auto_save(True)
            self.assertFalse(c.auto_save)
            self.assertEqual(self.original.path.read_bytes(), self.before)
            self.assertEqual(list(self.root.glob('*.md')), [self.original.path])
