"""Read-only paragraph IDs and source/display coordinates for parallel reading."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
import re

import pymupdf as fitz

from math_text_recovery import _font_name, _math_face
from text_geometry import PageTextGeometry, _distance_squared


_OPERAND = r'(?:[A-Za-z]\d*|\d+(?:\.\d+)?)'
_AMBIGUOUS_FORMULA = re.compile(rf'[=^]|\b{_OPERAND}\s*[-+*/]\s*{_OPERAND}\b'
                                r'|\b(?:sin|cos|tan|log|sqrt|exp)\s*\(')


def _top(item):
    x0, y0, x1, y1 = item.source_bbox
    return y0, x0, y1, x1, item.block_index


def _reading_order(paragraphs):
    """Resolve clear vertical gutters in unrotated source coordinates."""
    paragraphs = sorted(paragraphs, key=_top)
    if len(paragraphs) < 2:
        return paragraphs
    # Each candidate separates complete boxes. Spanning headings cut the
    # surrounding columns into independent reading bands.
    edges = sorted({edge for p in paragraphs for edge in (p.source_bbox[0], p.source_bbox[2])})
    best = None
    for a, b in zip(edges, edges[1:]):
        if b - a < 8:
            continue
        left = [p for p in paragraphs if p.source_bbox[2] <= a]
        right = [p for p in paragraphs if p.source_bbox[0] >= b]
        if not left or not right:
            continue
        lo = max(min(p.source_bbox[1] for p in left), min(p.source_bbox[1] for p in right))
        hi = min(max(p.source_bbox[3] for p in left), max(p.source_bbox[3] for p in right))
        if hi <= lo:
            continue
        score = (len(left) + len(right), min(len(left), len(right)), b - a)
        if best is None or score > best[0]:
            best = score, left, right
    if best is None:
        return paragraphs
    _, left, right = best
    side = set(left + right)
    result = []
    for heading in (p for p in paragraphs if p not in side):
        center = (heading.source_bbox[1] + heading.source_bbox[3]) / 2
        upper_left = [p for p in left if (p.source_bbox[1] + p.source_bbox[3]) / 2 < center]
        upper_right = [p for p in right if (p.source_bbox[1] + p.source_bbox[3]) / 2 < center]
        result.extend(_reading_order(upper_left))
        result.extend(_reading_order(upper_right))
        result.append(heading)
        left = [p for p in left if p not in upper_left]
        right = [p for p in right if p not in upper_right]
    return result + _reading_order(left) + _reading_order(right)


def _protected(glyph):
    style = glyph.style
    font = _font_name(style.get('font', ''))
    return (style.get('recovered_math') or _math_face(font)
            or any(token in font for token in ('wingdings', 'dingbat', 'msam', 'msbm'))
            or style.get('flags', 0) & 1
            or style.get('alpha', 255) != 255
            or glyph.text in ('•', '●', '▪', '◦', '‣')
            or any(ord(c) == 0xfffd or 0xd800 <= ord(c) <= 0xf8ff
                   or 0xf0000 <= ord(c) <= 0x10fffd or 0x2200 <= ord(c) <= 0x22ff
                   or 0x03b1 <= ord(c) <= 0x03c9
                   or 0x2070 <= ord(c) <= 0x209f or ord(c) in (0xb2, 0xb3, 0xb9)
                   or 0x1d400 <= ord(c) <= 0x1d7ff for c in glyph.text))


def _ranges(paragraph):
    """Split explicit formula runs from nearby prose; keep ambiguous ordinary-font equations."""
    rows = []
    for line in paragraph._lines:
        glyphs = line.glyphs
        protected = [bool(_protected(g)) for g in glyphs]
        ordinary = ''.join(' ' if flag else glyph.text for glyph, flag in zip(glyphs, protected))
        if _AMBIGUOUS_FORMULA.search(ordinary) or any(c in ordinary for c in ('×', '÷', '±')):
            protected = [True] * len(glyphs)
        groups = []
        for glyph, flag in zip(glyphs, protected):
            if groups and groups[-1][0] == flag:
                groups[-1][1].append(glyph)
            else:
                groups.append((flag, [glyph]))
        rows.append(groups)
    # A mixed row's prose may not borrow space from a neighboring formula.
    if rows and all(len(row) == 1 and row[0][0] == rows[0][0][0] for row in rows):
        groups = [(rows[0][0][0], [glyph for row in rows for glyph in row[0][1]])]
    else:
        groups = [group for row in rows for group in row]
    for flag, glyphs in groups:
        lo = next((i for i, glyph in enumerate(glyphs) if not glyph.text.isspace()), len(glyphs))
        if lo < len(glyphs):
            trim = next(i for i, glyph in enumerate(reversed(glyphs)) if not glyph.text.isspace())
            glyphs = glyphs[lo:len(glyphs) - trim]
            yield glyphs[0].start, glyphs[-1].end, flag, glyphs


def _union(rectangles):
    return (min(r[0] for r in rectangles), min(r[1] for r in rectangles),
            max(r[2] for r in rectangles), max(r[3] for r in rectangles))


def _center(quad):
    return tuple(sum(p[axis] for p in quad) / 4 for axis in (0, 1))


class PageSegments:
    """The page's local mapping; only translation_records should leave the reader."""

    def __init__(self, geometry, page_number, *, scanned=False):
        self.page = page_number
        self.scanned = scanned
        self._geometry = geometry
        self._records = {}
        self._ranges = {}
        self._by_paragraph = {}
        duplicates = Counter()
        for paragraph in _reading_order(geometry.paragraphs):
            for start, end, protected, glyphs in _ranges(paragraph):
                selection = paragraph.selection(start, end)
                if not selection['text'].strip() or not selection['quads']:
                    continue
                signature = json.dumps([selection['text'],
                    [[tuple(round(v, 3) for v in point) for point in q] for q in selection['quads']]],
                    ensure_ascii=True, separators=(',', ':'))
                key = f'p{page_number + 1}-{sha256(signature.encode("ascii")).hexdigest()[:16]}'
                duplicates[key] += 1
                segment_id = key if duplicates[key] == 1 else f'{key}-{duplicates[key]}'
                style = glyphs[0].style
                self._records[segment_id] = {
                    'id': segment_id, 'page': page_number, 'block_index': paragraph.block_index,
                    'text': selection['text'],
                    'source_rect': _union(selection['rects']), 'display_rect': _union(selection['display_rects']),
                    'source_quads': tuple(selection['quads']), 'display_quads': tuple(selection['display_quads']),
                    'translatable': not protected and len(selection['text'].strip()) > 1
                                    and any(c.isalpha() for c in selection['text'])
                                    and all(g.style['dir'] == (1., 0.) for g in glyphs),
                    'source_glyphs': tuple((g.text, g.source_quad) for g in glyphs if not g.text.isspace()),
                    'font_size': float(style.get('size', 12)), 'color': int(style.get('color', 0)),
                }
                self._ranges[segment_id] = paragraph, start, end
                self._by_paragraph.setdefault(paragraph, []).append(segment_id)
        self.segments = tuple(self._records.values())

    def translation_records(self):
        return tuple({'id': record['id'], 'text': record['text']} for record in self.segments
                     if record['translatable'])

    def id_at(self, display_point):
        paragraph = self._geometry.paragraph_at(display_point)
        for segment_id in self._by_paragraph.get(paragraph, ()):
            if any(_distance_squared(display_point, q) <= 1.5 ** 2
                   for q in self._records[segment_id]['display_quads']):
                return segment_id
        return None

    def ids_for_selection(self, payload):
        if not payload or payload.get('page', self.page) != self.page:
            return ()
        quads = payload.get('quads', ())
        if not quads:
            return ()
        envelope = fitz.Rect(_union([tuple(fitz.Quad(q).rect) for q in quads]))
        block = None if payload.get('multi_block') else payload.get('block_index')
        return tuple(record['id'] for record in self.segments
                     if (block is None or record['block_index'] == block)
                     and envelope.intersects(record['source_rect']) and any(
                         _distance_squared(_center(glyph), quad) <= 1e-8
                         for _, glyph in record['source_glyphs'] for quad in quads))

    def selection(self, segment_id, start=0, end=None):
        """Return existing editor selection payload; offsets are segment-relative UTF-16."""
        if segment_id not in self._ranges:
            return None
        paragraph, lo, hi = self._ranges[segment_id]
        length = hi - lo
        a, b = sorted((max(0, min(length, start)), length if end is None else max(0, min(length, end))))
        selected = paragraph.selection(lo + a, lo + b)
        selected.update(page=self.page)
        return selected


def extract_page_segments(page, *, geometry=None):
    """Use the same recovered glyph text and exact geometry as native selection."""
    if geometry is None:
        geometry = PageTextGeometry.from_page(page)
    if geometry.page_number is not None and geometry.page_number != page.number:
        raise ValueError('文字几何属于其他页面。')
    visible = any(g.text.strip() and g.style.get('alpha', 255) > 0
                  for p in geometry.paragraphs for g in p.glyphs)
    # Image-only and hidden OCR pages retain their raster. No image payloads
    # are requested just to distinguish them from an empty vector page.
    scanned = not visible and bool(page.get_images() or any(kind == 'fill-image'
                                                           for kind, _ in page.get_bboxlog()))
    return PageSegments(geometry, page.number, scanned=scanned)
