"""One-shot AI preparation/GRANT worker. No live GUI document or API key IPC."""
from __future__ import annotations

import base64
from contextlib import contextmanager, redirect_stdout
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from agent_context import (INDEX_LABEL, MAX_AGENT_TAGS, MAX_PDF_BYTES, MAX_CONTEXT, PDF_FILENAME, PDF_PREFIX,
                           PENDING_IMAGE, apply_prepared, check_placeholder, pdf_document_version, pdf_tool_billing_messages,
                           pdf_tool_context, pdf_tool_definitions, reference_terms, region_coordinates)
from ai_session import MODEL_CAPABILITIES, estimate_input

MAX_FRAME = 24 * 1024 * 1024
MAX_PDF = 512 * 1024 * 1024
PLACEHOLDER = PENDING_IMAGE
PLAN_KEYS = {'url', 'model', 'protocol', 'messages', 'output_limit', 'cache_mode',
             'reasoning', 'source', 'page', 'image_slot', 'agent', 'pdf_tools'}
PREPARE_ERRORS = {
    'agent_source_changed': '当前 PDF 或其修订已变化，请重新发送。',
    'agent_pdf_large': '整份 PDF 超过附件大小上限（12 MiB）。可选用全文 Markdown 或发送当前页。',
    'agent_scan_limit': '整份图文 PDF 超出附件或上下文上限。可改发「本页」，或从「＋」选择本地识别。',
    'agent_scan_text': '部分页面的正文是图片，当前模型只能读取文字。请切换到支持 PDF 的视觉模型，或从「＋」选择本地识别。',
    'agent_context_large': '资料超过上下文上限。可提高上限，或改发当前页并标记要查找的词。',
    'agent_blank_markdown': '全文没有可提取文字。可选用支持 PDF 的模型或发送当前页图片。',
    'agent_blank_page': '本页没有可提取文字，可改用支持图片的模型发送本页。',
    'agent_page_unsupported': '请选择支持图片的模型，或发送全文 Markdown。',
    'agent_pdf_unsupported': '发送整份 PDF 需要支持 PDF 的 OpenAI 模型，也可改发全文 Markdown。',
    'agent_region_invalid': '标记区域超出页面或太小，请移除该标记并重新框选。',
    'agent_region_text_only': '有标记区域没有可提取文字。请切换支持图片的模型，或移除该区域后重试。',
    'agent_region_image_limit': '图片选区过多，请减少标记或分次发送。',
    'agent_region_context_large': '标记区域超过本次上下文上限，请减少标记、缩小文字区域或提高上限。',
}


class _PrepareError(ValueError):
    def __init__(self, code):
        super().__init__(PREPARE_ERRORS[code])
        self.code = code


def _identity(stat):
    return [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns]


def _read(stream):
    line = stream.readline(MAX_FRAME + 2)
    if not line or len(line) > MAX_FRAME or not line.endswith(b'\n'):
        raise ValueError('Invalid frame')
    value = json.loads(line)
    if not isinstance(value, dict):
        raise ValueError('Invalid frame')
    return value


def _write(stream, request_id, kind, **payload):
    data = json.dumps(dict(request_id=request_id, type=kind, **payload),
                      ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf8') + b'\n'
    if len(data) > MAX_FRAME:
        raise ValueError('Frame too large')
    stream.write(data)
    stream.flush()


def validate_plan(plan):
    from ai_client import _endpoint, _model_name, _output_limit, context_stats
    if not isinstance(plan, dict) or set(plan) - PLAN_KEYS:
        raise ValueError('Invalid plan')
    if plan.get('protocol') not in ('responses', 'chat'):
        raise ValueError('Invalid protocol')
    _endpoint(plan['url'], '/responses' if plan['protocol'] == 'responses' else '/chat/completions')
    _model_name(plan['model'])
    _output_limit(plan['output_limit'])
    stats = context_stats(plan['messages'])
    if 'pdf_tools' in plan:
        edit = pdf_tool_context(plan['pdf_tools'])
        page = plan.get('page')
        last = plan['messages'][-1] if plan['messages'] else {}
        parts = last.get('content')
        question = parts[0].get('text') if isinstance(parts, list) and parts else None
        if (page is not None and (type(page) is not int or page + 1 != edit['page'])
                or last.get('role') != 'user' or not isinstance(question, str) or not question.strip()):
            raise ValueError('PDF editing scope is invalid')
        plan['pdf_tools'] = edit
        _check_tool_context_limit(plan)
    if plan.get('cache_mode', 'implicit') not in ('implicit', 'explicit'):
        raise ValueError('Invalid cache mode')
    if plan.get('reasoning', 'none') not in ('none', 'low', 'medium', 'high', 'xhigh', 'max'):
        raise ValueError('Invalid reasoning')
    source = plan.get('source')
    agent = plan.get('agent')
    if source is None:
        if plan.get('page') is not None or plan.get('image_slot') is not None or agent is not None:
            raise ValueError('Missing source')
        if plan.get('pdf_tools') is not None and (stats['file_count'] or stats['image_count']):
            raise _PrepareError('agent_source_changed')
        return
    if not isinstance(source, dict) or set(source) - {'path', 'password', 'expected_fingerprint'}:
        raise ValueError('Invalid source')
    if not isinstance(source.get('path'), str) or not source['path']:
        raise ValueError('Invalid source path')
    if not isinstance(source.get('password', ''), str) or len(source.get('password', '')) > 8192:
        raise ValueError('Invalid password')
    expected = source.get('expected_fingerprint')
    mixed = plan.get('pdf_tools') is not None
    if expected is not None:
        if (not isinstance(expected, list) or len(expected) not in ((4, 5) if mixed else (5,))
                or any(type(x) is not int for x in expected[:4])
                or len(expected) == 5 and (not isinstance(expected[4], str)
                                           or not re.fullmatch('[0-9a-fA-F]{64}', expected[4]))):
            raise ValueError('Invalid fingerprint')
    if mixed and (agent is None or expected is None):
        raise _PrepareError('agent_source_changed')
    if type(plan.get('page')) is not int or plan['page'] < 0:
        raise ValueError('Invalid page')
    if agent is not None:
        _validate_agent(plan, agent, stats)
        return
    slot = plan.get('image_slot')
    if not isinstance(slot, list) or len(slot) != 2 or any(type(i) is not int or i < 0 for i in slot):
        raise ValueError('Invalid image slot')
    part = plan['messages'][slot[0]]['content'][slot[1]]
    if part.get('type') != 'image_url' or part.get('image_url', {}).get('url') != PLACEHOLDER:
        raise ValueError('Invalid image placeholder')


def _agent_vision(plan, agent):
    known = MODEL_CAPABILITIES.get(plan['model'])
    return known['vision'] if known else agent.get('vision') is True


def _validate_agent(plan, agent, stats):
    from ai_client import MAX_IMAGES

    if (not isinstance(agent, dict) or set(agent) - {'mode', 'slot', 'reference_slot', 'tags',
            'index_path', 'origin_page', 'limit', 'input_budget', 'vision', 'pdf', 'regions', 'document_version',
            'text_only_pdf'}
            or plan.get('image_slot') is not None):
        raise ValueError('Invalid document attachment')
    edit = plan.get('pdf_tools')
    if edit is not None:
        if not edit.get('document_version') or not agent.get('document_version'):
            raise _PrepareError('agent_source_changed')
        if pdf_document_version(agent['document_version']) != edit['document_version']:
            raise _PrepareError('agent_source_changed')
    elif 'document_version' in agent:
        raise ValueError('Unexpected document version')
    mode = agent.get('mode')
    if mode not in ('page', 'page_text', 'pdf', 'markdown', 'references', 'regions'):
        raise ValueError('Invalid document attachment mode')
    if 'text_only_pdf' in agent and (type(agent['text_only_pdf']) is not bool or mode != 'markdown'):
        raise ValueError('Invalid PDF-to-text attachment mode')
    if edit is not None and (stats['file_count'] != (mode == 'pdf') or stats['image_count'] != (mode == 'page')):
        raise _PrepareError('agent_source_changed')
    declared = _agent_vision(plan, agent)
    if mode == 'page' and not declared:
        raise _PrepareError('agent_page_unsupported')
    if mode == 'pdf' and (not declared or agent.get('pdf') is not True or plan['protocol'] != 'responses'):
        raise _PrepareError('agent_pdf_unsupported')
    if mode not in ('references', 'regions'):
        check_placeholder(plan['messages'], agent.get('slot'), mode)
    elif 'slot' in agent:
        raise ValueError('Unexpected attachment slot')
    terms = reference_terms(agent.get('tags', ()))
    if terms:
        check_placeholder(plan['messages'], agent.get('reference_slot'), 'references')
    elif mode == 'references' or 'reference_slot' in agent:
        raise ValueError('Missing reference terms')
    regions = agent.get('regions', [])
    if not isinstance(regions, list) or len(regions) > MAX_AGENT_TAGS or (mode == 'regions' and not regions):
        raise ValueError('Invalid selection count')
    if declared and len(regions) + (mode == 'page') > MAX_IMAGES:
        raise _PrepareError('agent_region_image_limit')
    for region in regions:
        if (not isinstance(region, dict) or set(region) != {'slot', 'page', 'rect'}
                or type(region.get('page')) is not int or region['page'] < 0):
            raise _PrepareError('agent_region_invalid')
        region_coordinates(region['rect'])
        check_placeholder(plan['messages'], region['slot'], 'region')
    index = agent.get('index_path')
    if ((terms or index is not None) and (not isinstance(index, str) or len(index) > 4096
            or not Path(index).is_absolute() or Path(index).suffix.lower() not in ('.db', '.sqlite', '.sqlite3'))):
        raise ValueError('Invalid document index path')
    origin = agent.get('origin_page')
    if origin is not None and (type(origin) is not int or origin < 1):
        raise ValueError('Invalid reference page')
    limit = agent.get('limit', 32000)
    if type(limit) is not int or not 1 <= limit <= MAX_CONTEXT:
        raise ValueError('Invalid document context limit')
    budget = agent.get('input_budget', limit)
    if type(budget) is not int or not 0 <= budget <= MAX_CONTEXT:
        raise ValueError('Invalid document cost budget')


@contextmanager
def _source_snapshot(source, directory, release_source):
    """Copy/hash off-GUI and close the source before preparing any network data."""
    path = Path(source['path'])
    snapshot = Path(directory)/'page-source.pdf'
    try:
        digest = hashlib.sha256()
        size = 0
        with path.open('rb') as incoming, snapshot.open('xb') as outgoing:
            before = _identity(os.fstat(incoming.fileno()))
            if not 5 <= before[2] <= MAX_PDF:
                raise ValueError('PDF too large')
            expected = source.get('expected_fingerprint')
            if expected is not None and before != expected[:4]:
                raise _PrepareError('agent_source_changed')
            while chunk := incoming.read(1024*1024):
                size += len(chunk)
                if size > MAX_PDF:
                    raise ValueError('PDF too large')
                digest.update(chunk)
                outgoing.write(chunk)
            if before != _identity(os.fstat(incoming.fileno())) or before != _identity(path.stat()):
                raise _PrepareError('agent_source_changed')
            if size != before[2] or (expected is not None and len(expected) == 5
                                     and digest.hexdigest() != expected[4].lower()):
                raise _PrepareError('agent_source_changed')
        release_source()
        yield snapshot
    finally:
        snapshot.unlink(missing_ok=True)


@contextmanager
def _open_pdf(source, snapshot):
    import pymupdf as fitz

    fitz.TOOLS.mupdf_display_errors(False)
    fitz.TOOLS.mupdf_display_warnings(False)
    with fitz.open(snapshot) as document:
        if not document.is_pdf or (document.needs_pass and not document.authenticate(source.get('password', ''))):
            raise ValueError('PDF could not be read')
        yield document


def _page_image(page):
    import pymupdf as fitz

    edge = max(page.rect.width, page.rect.height)
    if not math.isfinite(edge) or edge <= 0:
        raise ValueError('Invalid page size')
    scale = min(1.6, 1800 / edge)
    if (math.ceil(page.rect.width * scale)+2)*(math.ceil(page.rect.height * scale)+2) > 3_250_000:
        raise ValueError('Page too large')
    png = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False).tobytes('png')
    return 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')


def prepare_image(plan, directory, release_source):
    source = plan.get('source')
    if source is None:
        release_source()
        return None
    with _source_snapshot(source, directory, release_source) as snapshot, _open_pdf(source, snapshot) as document:
        image = _page_image(document[plan['page']])
        slot = plan['image_slot']
        plan['messages'][slot[0]]['content'][slot[1]]['image_url']['url'] = image
        return image


def _numbered_pages(document, *, markdown=False):
    if markdown:
        from markdown_export import markdown_page_text
    for page in document:
        text = markdown_page_text(page) if markdown else page.get_text(sort=True)
        yield page.number + 1, text.strip()


def _whole_document(document, snapshot, mode, limit, *, high_detail=False):
    # File detail applies to every page. Include a conservative visual allowance
    # alongside extracted text, then use the provider's reported usage for billing.
    visual_units = document.page_count * (4000 if high_detail else 1000) if mode == 'pdf' else 0
    if visual_units > limit:
        raise _PrepareError('agent_context_large')
    extracted, markdown = [], []
    units = visual_units
    for number, text in _numbered_pages(document, markdown=mode == 'markdown'):
        extracted.append((number, text))
        entry = f'## 第 {number} 页\n\n' + (text or '（本页无可提取文字）')
        markdown.append(entry)
        units += len(entry.encode('utf-8')) + 2
        if units > limit:
            raise _PrepareError('agent_context_large')
    if mode == 'markdown':
        if not any(text for _, text in extracted):
            raise _PrepareError('agent_blank_markdown')
        return {'type': 'text', 'text': '\n\n'.join(markdown)}, extracted

    import pymupdf as fitz
    data = snapshot.read_bytes()
    if document.metadata.get('encryption') or document.needs_pass or not data.startswith(b'%PDF-'):
        data = document.tobytes(encryption=fitz.PDF_ENCRYPT_NONE)
    if len(data) > MAX_PDF_BYTES:
        raise _PrepareError('agent_pdf_large')
    return {'type': 'input_file', 'filename': PDF_FILENAME,
            'file_data': PDF_PREFIX + base64.b64encode(data).decode('ascii'),
            'detail': 'high' if high_detail else 'low', 'input_units': units}, extracted


def _reference_part(agent, pages):
    from agent_references import find_references

    hits = find_references(agent['index_path'], pages, reference_terms(agent['tags']),
                           origin_page=agent.get('origin_page'))
    text = '\n'.join(f"第 {hit['page']} 页：{hit['text']}" for hit in hits)
    return {'type': 'text', 'text': '文档检索结果：\n' + (text or '未找到匹配的可提取文字。')}


def _region_text(page, clip):
    import pymupdf as fitz

    flags = fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES
    blocks = page.get_text('dict', clip=clip, flags=flags, sort=True)['blocks']
    lines = [''.join(span['text'] for span in line['spans'] if span.get('alpha', 255) > 0)
             for block in blocks for line in block.get('lines', ())]
    return '\n'.join(lines).strip()


def _prepare_regions(document, regions, vision):
    import pymupdf as fitz
    from ocr_region import render_region_png, validate_ocr_region

    parts = []
    for number, region in enumerate(regions, start=1):
        if region['page'] >= document.page_count:
            raise _PrepareError('agent_region_invalid')
        page = document[region['page']]
        try:
            display = validate_ocr_region(page, fitz.Rect(region['rect']) * page.rotation_matrix)
        except (TypeError, ValueError, OverflowError):
            raise _PrepareError('agent_region_invalid') from None
        label = f'第 {region["page"] + 1} 页 · 区域 {number}'
        text = _region_text(page, display * page.derotation_matrix)
        if not vision and not text.strip(' \t\r\n\ufffd'):
            raise _PrepareError('agent_region_text_only')
        if len(text) > 4096:
            text = text[:4096] + '…（选区文字过长，已截取）'
        entry = {'slot': region['slot'], 'part': {'type': 'text', 'text': label + ('\n选区文字：\n' + text if text else '')}}
        if vision:
            try:
                png = render_region_png(page, display, image_edge=700)
            except ValueError:
                raise _PrepareError('agent_region_invalid') from None
            url = 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
            entry['image'] = {'type': 'image_url', 'image_url': {'url': url, 'detail': 'low'}}
        parts.append(entry)
    return parts


def _index_excerpt(document, agent, work_directory, budget):
    from agent_references import build_index

    db = agent.get('index_path') or Path(work_directory) / 'pages.sqlite'
    build_index(db, _numbered_pages(document))
    if not any(text for _, text in _numbered_pages(document)):
        raise _PrepareError('agent_blank_markdown')
    label = INDEX_LABEL + '\n完整附件超过当前请求上限。依据本地索引提供摘录。'
    if reference_terms(agent.get('tags', ())):
        return {'type': 'text', 'text': label}

    count = document.page_count
    sample_count = min(count, 5)
    page_indices = [i * (count - 1) // max(1, sample_count - 1) for i in range(sample_count)]
    # Preserve page labels even when individual samples are image-only.
    per_page_bytes = max(0, min(768, (budget - len(label.encode('utf-8'))) // sample_count - 96))
    if per_page_bytes < 80:
        raise _PrepareError('agent_context_large')
    rows = [label + f' 全文共 {count} 页，以下为分布在全书的抽样。']
    for index in page_indices:
        text = ' '.join(document[index].get_text(sort=True).split())
        excerpt = text.encode('utf-8')[:per_page_bytes].decode('utf-8', errors='ignore')
        if len(excerpt) < len(text):
            excerpt += '…'
        rows.append(f'第 {index + 1} 页：' + (excerpt or '（本页无可提取文字）'))
    return {'type': 'text', 'text': '\n'.join(rows)}


def _check_delivery(plan, parts, delivery, limit):
    payload = {'agent_parts': parts, 'agent_delivery': delivery}
    try:
        apply_prepared(plan['messages'], payload, limit=limit)
    except ValueError as error:
        if '超过上下文上限' in str(error):
            code = 'agent_region_context_large' if plan['agent'].get('regions') else 'agent_context_large'
            raise _PrepareError(code) from None
        raise
    return payload


def _check_tool_context_limit(plan):
    edit = plan.get('pdf_tools')
    if edit is not None and estimate_input(pdf_tool_billing_messages(plan['messages'], edit)) > edit['limit']:
        raise _PrepareError('agent_context_large')


def prepare_agent(plan, directory, release_source):
    agent, source = plan['agent'], plan['source']
    mode = agent['mode']
    limit = min(agent.get('limit', 32000), agent.get('input_budget', MAX_CONTEXT))
    edit = plan.get('pdf_tools')
    if edit is not None:
        limit = min(limit, edit['limit'])
        limit -= estimate_input(pdf_tool_billing_messages([], edit)) - estimate_input([])
    if limit <= 0 and mode != 'pdf' and not agent.get('text_only_pdf'):
        raise _PrepareError('agent_context_large')
    result = []
    regions = agent.get('regions', [])
    if edit is None and mode == 'references' and not regions and Path(agent['index_path']).is_file():
        expected = source.get('expected_fingerprint')
        if expected is not None and _identity(Path(source['path']).stat()) != expected[:4]:
            raise ValueError('Source changed')
        release_source()
        result.append({'slot': agent['reference_slot'], 'part': _reference_part(agent, ())})
        return _check_delivery(plan, result, mode, limit)
    with _source_snapshot(source, directory, release_source) as snapshot, _open_pdf(source, snapshot) as document:
        if edit is not None:
            if plan['page'] >= document.page_count:
                raise _PrepareError('agent_source_changed')
            page = document[plan['page']]
            extent = page.rect * page.derotation_matrix
            if not all(math.isclose(actual, expected, abs_tol=.01)
                       for actual, expected in zip((extent.width, extent.height), edit['page_size'])):
                raise _PrepareError('agent_source_changed')
        crops = _prepare_regions(document, regions, _agent_vision(plan, agent)) if regions else []
        if mode in ('pdf', 'markdown'):
            return _prepare_book(plan, document, snapshot, directory, limit, crops)
        result = [*_prepare_references(agent, _numbered_pages(document)), *crops]
        if mode in ('references', 'regions'):
            return _check_delivery(plan, result, mode, limit)
        if mode == 'page':
            part = {'type': 'image_url', 'image_url': {'url': _page_image(document[plan['page']]), 'detail': 'low'}}
        else:
            page = document[plan['page']]
            text = page.get_text(sort=True).strip()
            if not text:
                raise _PrepareError('agent_blank_page')
            part = {'type': 'text', 'text': f'## 第 {page.number + 1} 页\n\n{text}'}
        return _check_delivery(plan, [*result, {'slot': agent['slot'], 'part': part}], mode, limit)


def _prepare_references(agent, pages):
    if 'reference_slot' not in agent:
        return []
    return [{'slot': agent['reference_slot'], 'part': _reference_part(agent, pages)}]


def _prepare_book(plan, document, snapshot, directory, limit, crops):
    from agent_references import build_index

    agent = plan['agent']
    mode = agent['mode']
    high_detail = False
    if mode == 'pdf' or agent.get('text_only_pdf'):
        from scan_content import image_dominant

        high_detail = any(image_dominant(page) for page in document)
    if agent.get('text_only_pdf') and high_detail:
        raise _PrepareError('agent_scan_text')
    pages = _numbered_pages(document)
    try:
        if mode == 'pdf' and snapshot.stat().st_size > MAX_PDF_BYTES:
            raise _PrepareError('agent_pdf_large')
        part, pages = _whole_document(document, snapshot, mode, limit, high_detail=high_detail)
        result = _prepare_references(agent, pages)
        payload = _check_delivery(plan, [*result, {'slot': agent['slot'], 'part': part}, *crops], mode, limit)
    except _PrepareError as error:
        if error.code not in ('agent_context_large', 'agent_region_context_large', 'agent_pdf_large'):
            raise
        if mode == 'pdf' and (high_detail or any(page.get_image_info() for page in document)):
            raise _PrepareError('agent_scan_limit') from None
        result = _prepare_references(agent, pages)
        budget = limit - estimate_input(plan['messages'])
        part = _index_excerpt(document, agent, directory, budget)
        return _check_delivery(plan, [*result, {'slot': agent['slot'], 'part': part}, *crops], 'index', limit)
    if agent.get('index_path'):
        build_index(agent['index_path'], pages)
    return payload


def run(incoming, outgoing, *, credential_runner=None):
    """Injected runner is a Python-only test seam, never a CLI/env credential."""
    request_id = 0
    network_entered = False
    granted = False
    phase = 'prepare'
    try:
        request = _read(incoming)
        request_id = request.get('request_id')
        if type(request_id) is not int or request_id < 1 or request.get('type') != 'prepare':
            raise ValueError('Invalid prepare')
        plan = request['plan']
        validate_plan(plan)
        directory = Path(request['work_dir']).resolve(strict=True)
        if not directory.is_dir():
            raise ValueError('Missing directory')
        def release_source():
            _write(outgoing, request_id, 'source_released')

        if plan.get('agent') is None:
            preparation = {'image_data_url': prepare_image(plan, directory, release_source)}
        else:
            preparation = prepare_agent(plan, directory, release_source)
        _check_tool_context_limit(plan)
        _write(outgoing, request_id, 'prepared', page=plan.get('page'), **preparation)
        grant = _read(incoming)
        if grant.get('type') != 'grant' or grant.get('request_id') != request_id:
            raise ValueError('Invalid grant')
        timeout = grant['timeout_seconds']
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 120:
            raise ValueError('Invalid timeout')
        granted = True
        phase = 'request'
        from ai_client import chat, pdf_tool_result, respond
        edit = plan.get('pdf_tools')
        tools = pdf_tool_definitions(edit)
        if credential_runner is None:
            from api_credentials import with_saved_api_key
            credential_runner = with_saved_api_key

        def send(key):
            nonlocal network_entered
            started_at = time.time()
            network_entered = True
            if plan['protocol'] == 'responses':
                result = respond(plan['url'], key, plan['model'], plan['messages'], tools,
                    max_output_tokens=plan['output_limit'], reasoning=plan.get('reasoning', 'none'),
                    cache_mode=plan.get('cache_mode', 'implicit'), timeout=timeout)
            else:
                extra = {'max_tokens': plan['output_limit']}
                if plan['model'].startswith('deepseek'):
                    extra['thinking'] = {'type': 'disabled'}
                result = chat(plan['url'], key, plan['model'], plan['messages'], tools,
                              timeout=timeout, extra_payload=extra)
            return {**pdf_tool_result(result, edit), 'started_at': started_at, 'finished_at': time.time()}

        result = credential_runner(plan['url'], send)
        _write(outgoing, request_id, 'result', result=result)
        return 0
    except BaseException as error:
        from ai_client import AIError
        from credential_store import MissingAPIKeyError
        unknown = bool(granted and network_entered)
        if isinstance(error, AIError):
            unknown = bool(error.usage_unknown)
        message = ('页面准备未完成：快照可能已变化、无法读取或超过限制，请刷新页面后重试。'
                   if phase == 'prepare' else 'AI 请求未完成，请检查密钥、连接配置和服务状态。')
        try:
            error_code = ('missing_api_key' if granted and not network_entered
                          and isinstance(error, MissingAPIKeyError) else '')
            if not granted and isinstance(error, _PrepareError):
                error_code = error.code
            _write(outgoing, request_id, 'error', error=message, usage_unknown=unknown, error_code=error_code)
        except BaseException:
            pass
        return 1


def main(*, credential_runner=None):
    from render_worker import _restore_standard_streams
    _restore_standard_streams()
    if sys.stdin is None or sys.stdout is None:
        return 2
    incoming, outgoing = sys.stdin.buffer, sys.stdout.buffer
    # Reserve stdout for protocol, including third-party diagnostics.
    with redirect_stdout(sys.stderr):
        return run(incoming, outgoing, credential_runner=credential_runner)


if __name__ == '__main__':
    raise SystemExit(main())
