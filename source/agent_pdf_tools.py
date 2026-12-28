"""Allowlisted, single-operation edits on the PDF currently authorized by the host."""
import base64
import json
from pathlib import Path
import re
import subprocess
import sys

import pymupdf as fitz


_FIELDS = {
    'highlight_text': set(),
    'highlight_region': {'rect'},
    'highlight_line': {'points', 'width'},
    'note': {'point', 'text'},
    'text_box': {'rect', 'text', 'size'},
    'formula': {'rect', 'text', 'format', 'size'},
    'convert_formula': {'text', 'format', 'size'},
    'image': {'rect', 'asset_id'},
}


def _scope(engine, document, revision):
    if document is None or engine.doc is not document or type(revision) is not int or revision != engine.revision:
        raise ValueError('文档已更换或修改，请重新确认操作。')
    if engine.read_only:
        raise ValueError('当前文档为只读。')


def _number(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError('操作的坐标、字号或线宽超出范围。')
    return float(value)


def _point(value, bounds):
    if not isinstance(value, (tuple, list, fitz.Point)) or len(value) != 2:
        raise ValueError('点坐标无效。')
    return (_number(value[0], bounds.x0, bounds.x1), _number(value[1], bounds.y0, bounds.y1))


def _rect(value, bounds):
    if not isinstance(value, (list, tuple, fitz.Rect)) or len(value) != 4:
        raise ValueError('矩形坐标无效。')
    result = fitz.Rect(*_point(value[:2], bounds), *_point(value[2:], bounds))
    if result.is_empty:
        raise ValueError('矩形选区为空。')
    return result


def _selection(selection, index, bounds):
    if not isinstance(selection, dict) or type(selection.get('page')) is not int or selection['page'] != index:
        raise ValueError('请选择本页原文。')
    if selection.get('source', 'pdf') != 'pdf':
        raise ValueError('请选择 PDF 原文。')
    quads = selection.get('quads')
    if quads is None:
        rects = selection.get('rects')
        if not isinstance(rects, (list, tuple)) or not 1 <= len(rects) <= 10000:
            raise ValueError('原文选区为空或过大。')
        quads = [_rect(value, bounds).quad for value in rects]
    if not isinstance(quads, (list, tuple)) or not 1 <= len(quads) <= 10000:
        raise ValueError('原文选区为空或过大。')
    result = []
    area = fitz.Rect()
    for value in quads:
        if not isinstance(value, (tuple, list, fitz.Quad)) or len(value) != 4:
            raise ValueError('文字选区坐标无效。')
        quad = fitz.Quad([_point(point, bounds) for point in value])
        if not quad.is_convex or quad.rect.is_empty:
            raise ValueError('文字选区坐标无效。')
        result.append(quad)
        area |= quad.rect
    return area, result


def _draft(action):
    from formula_render import normalize_input
    if (not isinstance(action, dict) or action.get('op') not in ('formula', 'convert_formula')
            or set(action) - {'op', 'page'} - _FIELDS[action['op']]
            or type(action.get('text')) is not str or type(action.get('format', 'latex')) is not str):
        raise ValueError('公式操作无效。')
    return normalize_input({'text': action['text'], 'format': action.get('format', 'latex'),
                            'size': _number(action.get('size', 24), 6, 144)})


def prepare_pdf_formula(action):
    """Prepare on a background thread without accessing the user's document."""
    from formula_render import RenderedFormula
    draft = _draft(action)
    args = ['--formula-worker'] if getattr(sys, 'frozen', False) else [str(Path(__file__).with_name('formula_worker.py'))]
    try:
        process = subprocess.run([sys.executable, *args], input=json.dumps(draft).encode() + b'\n',
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10,
                                 creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=True)
    except (OSError, subprocess.SubprocessError) as err:
        raise ValueError('本地公式渲染失败或超时。') from err
    if len(process.stdout) > 18_000_000:
        raise ValueError('公式渲染结果过大。')
    payload = json.loads(process.stdout)
    if 'error' in payload:
        raise ValueError(payload['error'])
    return RenderedFormula(payload['source'], base64.b64decode(payload['svg'], validate=True),
                           base64.b64decode(payload['pdf'], validate=True), payload['width'], payload['height'])


def execute_pdf_tool(engine, action, *, expected_document, expected_revision, selection=None, assets=None,
                     prepared_formula=None):
    """Run one confirmed JSON action. Pages are one-based and coordinates are unrotated PDF points.

    Document, revision, selection and image bytes come from local application state.
    The engine creates exactly one undo record on success.
    """
    _scope(engine, expected_document, expected_revision)
    if not isinstance(action, dict):
        raise ValueError('PDF 操作格式无效。')
    op = action.get('op')
    if type(op) is not str or op not in _FIELDS or set(action) - {'op', 'page'} - _FIELDS[op]:
        raise ValueError('PDF 操作或字段不受支持。')
    page_number = action.get('page')
    if type(page_number) is not int or not 1 <= page_number <= engine.page_count:
        raise ValueError('页码超出文档范围。')
    index = page_number - 1
    page = engine.doc[index]
    bounds = page.rect * page.derotation_matrix
    if 'rect' in _FIELDS[op]:
        rect = _rect(action.get('rect'), bounds)
    if 'text' in _FIELDS[op]:
        text = action.get('text')
        if type(text) is not str or not text.strip() or len(text) > 32000 or '\x00' in text:
            raise ValueError('文字为空、过长或包含无效字符。')
    if op in ('highlight_text', 'convert_formula'):
        rect, quads = _selection(selection, index, bounds)
    if op == 'highlight_text':
        return engine.highlight_quads(index, quads)
    if op == 'highlight_region':
        return engine.highlight_region(index, rect)
    if op == 'highlight_line':
        points = action.get('points')
        if not isinstance(points, (list, tuple)) or not 2 <= len(points) <= 10000:
            raise ValueError('请指定线条的起点和终点。')
        return engine.add_highlighter_stroke(index, [_point(p, bounds) for p in points],
                                             width=_number(action.get('width', 14), 1, 100), straight=len(points) == 2)
    if op == 'note':
        return engine.add_note(index, _point(action.get('point'), bounds), text)
    if op == 'text_box':
        return engine.add_text(index, rect, text, size=_number(action.get('size', 12), 6, 144), auto_grow=False)
    if op == 'image':
        handle = action.get('asset_id')
        if type(handle) is not str or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', handle):
            raise ValueError('请选择已授权的本地图片。')
        data = (assets or {}).get(handle)
        if type(data) is not bytes:
            raise ValueError('图片授权无效或已过期。')
        return engine.insert_image(index, rect, image_bytes=data, expected_revision=expected_revision)
    from formula_render import RenderedFormula
    draft = _draft(action)
    formula_selection = None
    if op == 'convert_formula':
        selected_text = selection.get('text')
        if isinstance(selected_text, str) and selected_text.strip():
            formula_selection = {'quads': quads, 'text': selected_text,
                                 'source_text': selection.get('source_text', selected_text)}
        elif len(quads) != 1:
            raise ValueError('请为公式选择单个区域。')
    result = prepare_pdf_formula(action) if prepared_formula is None else prepared_formula
    if (not isinstance(result, RenderedFormula)
            or any(result.source.get(k) != v for k, v in draft.items())):
        raise ValueError('公式预览与已确认的内容不一致。')
    _scope(engine, expected_document, expected_revision)
    if op == 'formula':
        scale = min(rect.width / result.width, rect.height / result.height, 1)
        rect = fitz.Rect(rect.x0, rect.y0, rect.x0 + result.width * scale, rect.y0 + result.height * scale)
        return engine.insert_formula(index, rect, result.pdf_bytes, result.source, expected_revision)
    return engine.replace_formula_region(index, rect, result.pdf_bytes, result.source, expected_revision,
                                         confirmed=True, selection=formula_selection)
