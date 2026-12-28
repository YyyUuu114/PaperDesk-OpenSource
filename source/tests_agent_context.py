"""Agent transport tests use local fixtures and an intercepted provider call."""
import base64
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pymupdf as fitz

from agent_context import AgentContext, CustomModels, INDEX_LABEL, MAX_CUSTOM_MODELS, apply_prepared
from ai_session import PROVIDERS, estimate_input
from ai_worker import _source_snapshot, run


def _frames(*frames):
    return io.BytesIO(b''.join(json.dumps(frame).encode('utf-8') + b'\n' for frame in frames))


class AgentContextTests(unittest.TestCase):
    def test_hydrated_history_is_bounded_and_stale_answers_do_not_commit(self):
        context = AgentContext()
        old = [{'role': role, 'content': str(index) + ('x' * 650)}
               for index in range(18) for role in ('user', 'assistant')]
        pending = context.prepare('question', scope='first', restored=old, limit=4200)
        self.assertGreater(pending.dropped, 0)
        self.assertLessEqual(estimate_input(pending.messages), 4200)
        context.clear()
        current = context.prepare('second question', scope='second', restored=old, limit=4200)
        context.commit(pending, 'stale')
        context.commit(current, 'available before switching models')
        switched = context.prepare('new model', scope='third', limit=4200,
            restored=[{'role': 'user', 'content': 'second question'},
                      {'role': 'assistant', 'content': 'restored after switching models'}])
        self.assertEqual(switched.messages[-2]['content'], 'restored after switching models')
        self.assertNotIn('stale', str(switched.messages))

    def test_custom_model_configuration_round_trips_and_stays_provider_scoped(self):
        models = CustomModels('corrupt settings')
        models.add(0, 'example-vision-123', pdf=True)
        models.add(1, 'example-text')
        loaded = CustomModels(models.dump())
        self.assertEqual(loaded.options(0), (('example-vision-123', 'example-vision-123'),))
        self.assertFalse(loaded.contains(1, 'example-vision-123'))
        self.assertEqual(loaded.capabilities(0, 'example-vision-123'), {'vision': True, 'pdf': True})
        self.assertEqual(loaded.capabilities(1, 'example-text'), {'vision': False, 'pdf': False})
        self.assertTrue(loaded.capabilities(0, 'gpt-6.1-terra')['pdf'])
        with self.assertRaises(ValueError):
            loaded.add(1, 'cannot-send-pdf', pdf=True)
        with self.assertRaises(ValueError):
            loaded.add(1, 'https://api.deepseek.com\nkey')
        loaded.remove(0, 'example-vision-123')
        self.assertFalse(loaded.contains(0, 'example-vision-123'))

    def test_full_custom_model_catalog_survives_reload(self):
        models = CustomModels()
        for number in range(MAX_CUSTOM_MODELS):
            models.add(number % 2, f'{number:04d}' + 'x' * 124)
        with self.assertRaises(ValueError):
            models.add(0, 'one-too-many')
        raw = models.dump()
        self.assertGreater(len(raw), 32000)
        loaded = CustomModels(raw)
        self.assertEqual(loaded.dump(), raw)
        self.assertEqual(sum(len(loaded.options(i)) for i in (0, 1)), MAX_CUSTOM_MODELS)


class AgentTransportTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'agent_context' / 'ai'
        root.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=root)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'source.pdf'
        self.index = self.root / 'references.sqlite'
        with fitz.open() as doc:
            doc.new_page().insert_text((72, 75), 'First page contains the introduction.')
            doc.new_page().insert_text((72, 100), 'Page two: spectral radius is defined as a measure.')
            doc.new_page()
            doc.save(self.source)

    def _worker(self, mode, *, provider=0, tags=(), page=0, limit=32000, input_budget=None,
                grant=True, vision=True, context=None, password='', model=None, regions=(),
                pdf_tools=None, agent_version=None, stale_snapshot=False, text_only_pdf=None):
        context = context or AgentContext()
        _, url, default, protocol = PROVIDERS[provider]
        key = ('source', mode)
        turn = context.prepare('Explain the document.', scope=url,
                               mode=None if mode in ('references', 'regions') else mode,
                               attachment_key=key, tags=tags, limit=limit, region_count=len(regions),
                               region_vision=vision, pdf_tools=pdf_tools)
        agent = dict(mode=mode, vision=vision, pdf=provider == 0, tags=list(tags), origin_page=page + 1,
                     limit=limit, index_path=str(self.index))
        if turn.slot is not None:
            agent['slot'] = turn.slot
        if turn.reference_slot is not None:
            agent['reference_slot'] = turn.reference_slot
        if regions:
            agent['regions'] = [dict(slot=slot, page=index, rect=rect)
                                for slot, (index, rect) in zip(turn.region_slots, regions)]
        if input_budget is not None:
            agent['input_budget'] = input_budget
        if text_only_pdf is not None:
            agent['text_only_pdf'] = text_only_pdf
        plan = dict(url=url, model=model or default, protocol=protocol, messages=turn.messages, output_limit=512,
                    source={'path': str(self.source), 'password': password}, page=page, agent=agent)
        if pdf_tools is not None:
            plan['pdf_tools'] = pdf_tools
            agent['document_version'] = agent_version or pdf_tools['document_version']
            info = self.source.stat()
            plan['source']['expected_fingerprint'] = [info.st_dev, info.st_ino, info.st_size,
                                                      info.st_mtime_ns + stale_snapshot]
        actions = [dict(request_id=3, type='prepare', plan=plan, work_dir=str(self.root))]
        if grant:
            actions.append(dict(request_id=3, type='grant', timeout_seconds=5))
        outgoing = io.BytesIO()
        response = ({'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': 'Answer'}]}]}
                    if provider == 0 else {'choices': [{'message': {'role': 'assistant', 'content': 'Answer'}}]})
        if pdf_tools is not None:
            arguments = json.dumps({'page': page + 1, 'point': [100, 120], 'text': 'fixture note'})
            if provider == 0:
                response['output'].append(dict(type='function_call', call_id='fixture', name='note', arguments=arguments))
            else:
                response['choices'][0]['message']['tool_calls'] = [dict(type='function', id='fixture',
                    function=dict(name='note', arguments=arguments))]
        opened_credentials = []

        def fake_credentials(url, send):
            opened_credentials.append(url)
            return send('test-only')

        with patch('ai_client._post', return_value=response) as post:
            status = run(_frames(*actions), outgoing, credential_runner=fake_credentials)
            self.payload = post.call_args.args[3] if post.called else None
        self.events = [json.loads(line) for line in outgoing.getvalue().splitlines()]
        self.credentials_called = bool(opened_credentials)
        self.assertFalse((self.root / 'page-source.pdf').exists())
        return status, turn

    def test_edit_attachments_share_one_input_snapshot_in_both_protocols(self):
        edit = {'enabled': True, 'page': 1, 'page_size': [595, 842], 'document_version': [75741, 9]}
        for provider, mode in ((0, 'page'), (0, 'pdf'), (0, 'markdown'), (1, 'page'), (1, 'markdown')):
            with self.subTest(provider=provider, mode=mode), patch('ai_worker._source_snapshot', wraps=_source_snapshot) as snapshot:
                status, turn = self._worker(mode, provider=provider, pdf_tools=edit)
                snapshot.assert_called_once()
                self.assertEqual(status, 0)
                self.assertEqual(self.events[1]['agent_delivery'], mode)
                result = self.events[-1]['result']
                self.assertEqual(result['content'], 'Answer')
                self.assertEqual(result['edit_action'], {'op': 'note', 'page': 1, 'point': [100, 120],
                                                        'text': 'fixture note'})
                wire = json.dumps(self.payload, ensure_ascii=False)
                self.assertNotIn('document_version', wire)
                self.assertNotIn(str(self.source), wire)
                self.assertIn('唯一编辑目标是当前打开的 PDF', wire)
                if mode == 'pdf':
                    part = self.payload['input'][-1]['content'][turn.slot[1]]
                    self.assertEqual(base64.b64decode(part['file_data'].split(',', 1)[1]), self.source.read_bytes())
                elif mode == 'markdown':
                    self.assertIn('First page contains the introduction.', wire)

    def test_mixed_request_rejects_document_revision_file_and_geometry_mismatches_before_grant(self):
        edit = {'enabled': True, 'page': 1, 'page_size': [595, 842], 'document_version': [75741, 9]}
        for label, options in [('other document', {'agent_version': [75742, 9]}),
                               ('stale revision', {'agent_version': [75741, 8]}),
                               ('replaced snapshot', {'stale_snapshot': True}),
                               ('wrong page extent', {'pdf_tools': {**edit, 'page_size': [600, 842]}})]:
            with self.subTest(label=label):
                status, _ = self._worker('page', **{'pdf_tools': edit, **options})
                self.assertEqual(status, 1)
                self.assertEqual(self.events[-1].get('error_code'), 'agent_source_changed')
                self.assertFalse(self.credentials_called)
                self.assertIsNone(self.payload)

    def test_real_pdf_bytes_responses_payload_and_follow_up_does_not_repeat_attachment(self):
        context = AgentContext()
        status, turn = self._worker('pdf', tags=('spectral radius',), context=context)
        self.assertEqual(status, 0)
        self.assertEqual([e['type'] for e in self.events], ['source_released', 'prepared', 'result'])
        self.assertEqual(self.events[1]['agent_delivery'], 'pdf')
        parts = self.payload['input'][-1]['content']
        file = next(part for part in parts if part['type'] == 'input_file')
        self.assertTrue(base64.b64decode(file['file_data'].split(',', 1)[1]) == self.source.read_bytes())
        self.assertEqual(file['detail'], 'low')
        self.assertEqual(set(file), {'type', 'filename', 'file_data', 'detail'})
        self.assertTrue(any('第 2 页：Page two' in part.get('text', '') for part in parts))
        self.assertGreater(self.events[1]['agent_parts'][-1]['part']['input_units'], 900)
        apply_prepared(turn.messages, self.events[1])
        context.commit(turn, 'Answer')
        follow = context.prepare('What about the definition?', scope=PROVIDERS[0][1], translation='known translation')
        self.assertIsNone(follow.slot)
        self.assertEqual(turn.messages[:2], follow.messages[:2])
        self.assertNotIn('base64', str(follow.messages))
        self.assertIn('known translation', str(follow.messages))

    def test_native_pdf_can_use_unencrypted_copy_without_sending_password(self):
        with fitz.open(self.source) as doc:
            protected = self.root / 'locked.pdf'
            password = 'fixture PDF password only'
            doc.save(protected, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=password)
        self.source = protected
        status, _ = self._worker('pdf', password=password)
        self.assertEqual(status, 0)
        file = next(part for part in self.payload['input'][-1]['content'] if part['type'] == 'input_file')
        blob = base64.b64decode(file['file_data'].split(',', 1)[1])
        with fitz.open(stream=blob, filetype='pdf') as doc:
            self.assertFalse(doc.needs_pass)
            self.assertEqual(doc.page_count, 3)
        self.assertNotIn(password, json.dumps(self.payload))

    def test_full_text_uses_both_protocols_and_preserves_even_blank_page_numbers(self):
        for provider in (0, 1):
            with self.subTest(provider=provider):
                status, _ = self._worker('markdown', provider=provider)
                self.assertEqual(status, 0)
                self.assertEqual(self.events[1]['agent_delivery'], 'markdown')
                messages = self.payload['input' if provider == 0 else 'messages']
                self.assertIn('## 第 1 页', messages[-1]['content'][-1]['text'])
                self.assertIn('## 第 3 页\n\n（本页无可提取文字）', messages[-1]['content'][-1]['text'])
                self.assertEqual(messages[-1]['content'][-1]['type'], 'input_text' if provider == 0 else 'text')

    def test_page_attachments_use_only_the_requested_image_or_text(self):
        status, _ = self._worker('page', page=1)
        self.assertEqual(status, 0)
        self.assertEqual(self.events[1]['agent_delivery'], 'page')
        self.assertTrue(self.payload['input'][-1]['content'][-1]['image_url'].startswith('data:image/png;base64,iVBOR'))
        status, _ = self._worker('page_text', provider=1, model='deepseek-v4-pro', vision=False, page=1)
        self.assertEqual(status, 0)
        self.assertEqual(self.events[1]['agent_delivery'], 'page_text')
        text = self.payload['messages'][-1]['content'][-1]['text']
        self.assertIn('## 第 2 页', text)
        self.assertNotIn('introduction', text)

    def test_budget_fallback_uses_verified_index_and_references_next_turn(self):
        status, turn = self._worker('pdf', input_budget=2600, tags=('spectral radius',))
        self.assertEqual(status, 0)
        prepared = self.events[1]
        self.assertEqual(prepared['agent_delivery'], 'index')
        self.assertTrue(self.index.is_file())
        with self.assertRaises(ValueError):
            apply_prepared(turn.messages, {**prepared, 'agent_delivery': 'pdf'})
        apply_prepared(turn.messages, prepared)
        self.assertLess(estimate_input(turn.messages), 2600)
        parts = self.payload['input'][-1]['content']
        self.assertTrue(any(part.get('text', '').startswith(INDEX_LABEL) for part in parts))
        self.assertTrue(any('第 2 页：Page two' in part.get('text', '') for part in parts))
        with patch('ai_worker._source_snapshot', side_effect=AssertionError('cache miss')):
            status, _ = self._worker('references', tags=('spectral radius',))
        self.assertEqual(status, 0)
        self.assertEqual(self.events[1]['agent_delivery'], 'references')

    def test_pdf_size_limit_falls_back_to_explicit_numbered_samples(self):
        with patch('ai_worker.MAX_PDF_BYTES', 64):
            status, _ = self._worker('pdf')
        self.assertEqual(status, 0)
        self.assertEqual(self.events[1]['agent_delivery'], 'index')
        content = self.payload['input'][-1]['content'][-1]
        self.assertEqual(content['type'], 'input_text')
        for page in range(1, 4):
            self.assertIn(f'第 {page} 页', content['text'])

    def test_image_only_book_with_no_text_does_not_claim_index_delivery(self):
        image = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 20, 20), False)
        image.clear_with(200)
        with fitz.open() as doc:
            doc.new_page().insert_image(fitz.Rect(10, 10, 50, 50), pixmap=image)
            self.source = self.root / 'scan.pdf'
            doc.save(self.source)
        with patch('ai_worker.MAX_PDF_BYTES', 64):
            status, _ = self._worker('pdf')
        self.assertEqual(status, 1)
        self.assertFalse(self.credentials_called)
        self.assertEqual(self.events[-1]['error_code'], 'agent_scan_limit')

    def _scan_book(self, *, native_footer=False, body_text=False):
        image = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 20, 20), False)
        image.clear_with(200)
        self.source = self.root / 'scanned-book.pdf'
        with fitz.open() as doc:
            doc.new_page().insert_text((72, 75), 'This first page contains the introduction.')
            scanned = doc.new_page()
            rect = fitz.Rect(40, 75, 550, 740) if not body_text else fitz.Rect(80, 300, 480, 540)
            scanned.insert_image(rect, pixmap=image)
            if native_footer:
                scanned.insert_text((73, 795), 'Page 2 - internal publication')
            if body_text:
                scanned.insert_text((73, 108), 'Native body text accompanies this figure.')
            doc.save(self.source)

    def test_responses_sends_scanned_and_footer_only_pages_at_high_detail(self):
        for footer in (False, True):
            with self.subTest(footer=footer):
                self._scan_book(native_footer=footer)
                status, turn = self._worker('pdf')
                self.assertEqual(status, 0)
                prepared = self.events[1]
                part = prepared['agent_parts'][0]['part']
                self.assertGreaterEqual(part['input_units'], 8000)
                self.assertEqual(part['detail'], 'high')
                apply_prepared(turn.messages, prepared)
                self.assertLessEqual(estimate_input(turn.messages), 32000)
                sent = self.payload['input'][-1]['content'][-1]
                self.assertEqual(sent['detail'], 'high')
                self.assertNotIn('input_units', sent)
                self.assertEqual(base64.b64decode(sent['file_data'].split(',', 1)[1]), self.source.read_bytes())

    def test_responses_never_substitutes_index_for_oversize_visual_pdf(self):
        for body_text in (False, True):
            with self.subTest(body_text=body_text):
                self._scan_book(body_text=body_text)
                if body_text:
                    self.assertEqual(self._worker('pdf')[0], 0)
                    self.assertEqual(self.payload['input'][-1]['content'][-1]['detail'], 'low')
                for options in ({'input_budget': 1500}, {'limit': 1700}, {}):
                    with self.subTest(options=options):
                        limit = 64 if not options else 12 * 1024 * 1024
                        with patch('ai_worker.MAX_PDF_BYTES', limit):
                            status, _ = self._worker('pdf', **options)
                        self.assertEqual(status, 1)
                        self.assertFalse(self.credentials_called)
                        self.assertIsNone(self.payload)
                        self.assertEqual(self.events[-1]['error_code'], 'agent_scan_limit')
                        self.assertNotIn('prepared', [event['type'] for event in self.events])

    def test_deepseek_auto_pdf_to_text_blocks_scan_but_explicit_markdown_stays_available(self):
        self._scan_book(native_footer=True)
        self.assertEqual(self._worker('markdown', provider=1, text_only_pdf=True)[0], 1)
        self.assertEqual(self.events[-1]['error_code'], 'agent_scan_text')
        self.assertFalse(self.credentials_called)
        self.assertIsNone(self.payload)
        self.assertEqual(self._worker('markdown', provider=1)[0], 0)
        self.assertIn('internal publication', self.payload['messages'][-1]['content'][-1]['text'])

    def test_deepseek_auto_pdf_to_text_keeps_extractable_equations_and_ruled_tables(self):
        for kind in ('formula', 'table'):
            with self.subTest(kind=kind):
                self.source = self.root / f'{kind}.pdf'
                with fitz.open() as doc:
                    page = doc.new_page()
                    if kind == 'formula':
                        page.insert_text((80, 130), 'f(x) = x^2 + 1')
                    else:
                        for y in (100, 130, 160):
                            page.draw_line((60, y), (280, y))
                        for x in (60, 160, 280):
                            page.draw_line((x, 100), (x, 160))
                        for position, label in [((70, 118), 'Name'), ((170, 118), 'Value'),
                                                ((70, 148), 'Count'), ((170, 148), '10')]:
                            page.insert_text(position, label)
                    doc.save(self.source)
                self.assertEqual(self._worker('markdown', provider=1, text_only_pdf=True)[0], 0)
                text = self.payload['messages'][-1]['content'][-1]['text']
                self.assertIn('f(x)' if kind == 'formula' else 'Value', text)

    def test_regions_send_rotated_crop_pixels_and_clipped_text_with_main_attachment(self):
        marked, image_source = self.root / 'mixed.pdf', self.root / 'image-source.pdf'
        with fitz.open() as doc:
            canvas = doc.new_page(width=480, height=320)
            canvas.draw_rect((12, 12, 130, 95), color=None, fill=(1, 0, 0))
            canvas.draw_rect((250, 140, 460, 275), color=None, fill=(0, 1, 0))
            doc.save(image_source)
        with fitz.open(self.source) as doc, fitz.open(image_source) as painter:
            image = painter[0].get_pixmap()
            scan = doc.new_page(width=480, height=320)
            scan.insert_image(scan.rect, pixmap=image)
            scan.set_rotation(90)
            doc.save(marked)
        self.source = marked
        options = dict(tags=('spectral radius',), regions=((3, (22, 24, 100, 58)), (1, (66, 82, 410, 112))))
        self.assertEqual(self._worker('pdf', limit=32000, **options)[0], 1)
        self.assertEqual(self.events[-1]['error_code'], 'agent_scan_limit')
        self.assertFalse(self.credentials_called)
        self.assertIsNone(self.payload)
        self.assertNotIn('prepared', [event['type'] for event in self.events])

        status, turn = self._worker('pdf', limit=48000, **options)
        self.assertEqual(status, 0)
        parts = self.payload['input'][-1]['content']
        self.assertEqual(self.events[1]['agent_delivery'], 'pdf')
        ordered = [part['type'] for part in parts]
        self.assertEqual(ordered[-5:], ['input_file', 'input_text', 'input_image', 'input_text', 'input_image'])
        self.assertEqual(parts[-5]['detail'], 'high')
        self.assertEqual(parts[-4]['text'], '第 4 页 · 区域 1')
        self.assertIn('spectral radius', parts[-2]['text'])
        self.assertNotIn('introduction', parts[-2]['text'])
        crop = base64.b64decode(parts[-3]['image_url'].split(',', 1)[1])
        pixmap = fitz.Pixmap(crop)
        self.assertLess(pixmap.width, pixmap.height)  # Unrotated rect is wider than tall.
        self.assertEqual(pixmap.pixel(pixmap.width // 2, pixmap.height // 2), (255, 0, 0))
        pixels = pixmap.samples
        self.assertEqual({pixels[i:i + 3] for i in range(0, len(pixels), 3)}, {b'\xff\x00\x00'})
        apply_prepared(turn.messages, self.events[1], limit=48000)
        self.assertGreater(estimate_input(turn.messages), 32000)
        self.assertLessEqual(estimate_input(turn.messages), 48000)

    def test_text_model_only_gets_region_words_and_rejects_nondisplayable_tags(self):
        options = dict(provider=1, model='deepseek-v4-pro', vision=False)
        status, _ = self._worker('regions', regions=((1, (65, 85, 430, 112)),), **options)
        self.assertEqual(status, 0)
        self.assertEqual(self.events[1]['agent_delivery'], 'regions')
        parts = self.payload['messages'][-1]['content']
        self.assertTrue(all(p['type'] == 'text' for p in parts))
        self.assertIn('第 2 页 · 区域 1', parts[-1]['text'])
        self.assertIn('spectral radius', parts[-1]['text'])
        self.assertNotIn('introduction', parts[-1]['text'])
        for regions, reason in [(((1, (65, 85, 430, 112)), (2, (15, 15, 30, 50))), 'agent_region_text_only'),
                                (((2, (800, 800, 900, 900)),), 'agent_region_invalid')]:
            status, _ = self._worker('regions', regions=regions, **options)
            self.assertEqual(status, 1)
            self.assertFalse(self.credentials_called)
            self.assertIsNone(self.payload)
            self.assertEqual(self.events[-1]['error_code'], reason)

    def test_region_image_count_context_and_grant_are_all_checked_before_credentials(self):
        region = (0, (20, 20, 110, 70))
        for args, reason in [({'regions': (region,) * 5}, 'agent_region_image_limit'),
                             ({'regions': (region,) * 3, 'limit': 20000}, 'agent_region_context_large'),
                             ({'regions': (region,), 'grant': False}, '')]:
            status, _ = self._worker('regions', **args)
            self.assertEqual(status, 1)
            self.assertFalse(self.credentials_called)
            self.assertIsNone(self.payload)
            self.assertEqual(self.events[-1]['error_code'], reason)

    def test_unsigned_or_unsupported_or_empty_context_never_reads_credentials(self):
        options = [('pdf', {'provider': 1}, 'agent_pdf_unsupported'),
                   ('page', {'provider': 1, 'model': 'deepseek-v4-pro'}, 'agent_page_unsupported'),
                   ('page_text', {'page': 2}, 'agent_blank_page'),
                   ('pdf', {'input_budget': 400}, 'agent_context_large'),
                   ('pdf', {'grant': False}, '')]
        for mode, kwargs, code in options:
            with self.subTest(mode=mode, kwargs=kwargs):
                status, _ = self._worker(mode, **kwargs)
                self.assertEqual(status, 1)
                self.assertFalse(self.credentials_called)
                self.assertIsNone(self.payload)
                self.assertEqual(self.events[-1]['error_code'], code)


if __name__ == '__main__':
    unittest.main()
