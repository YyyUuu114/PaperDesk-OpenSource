"""Compose a readable translated PDF view without modifying the original file."""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from contextlib import contextmanager
from dataclasses import dataclass
import math

import pymupdf as fitz

from math_text_recovery import _font_name, _math_face
from pdf_objects import matrix_value, operations, tokens
from text_geometry import _distance_squared


_PIXEL_LIMIT = 8_000_000
_FONT = 'china-s'  # MuPDF's embedded CJK fallback; no external font file.
_CELL_POINTS = 16
_TRACE_ROUNDING_PT = .00101
_PAINT_MARGIN_PT = 2.
_RETRY_BATCHES = 8
_IDENTITY = (1, 0, 0, 1, 0, 0)
_FIGURE_PAINT = frozenset({b'Do', b'S', b's', b'f', b'f*', b'F', b'B', b'B*', b'b', b'b*', b'sh'})


@dataclass(frozen=True)
class PageComposition:
    png: bytes
    width: float
    height: float
    rendered_ids: tuple[str, ...]
    boxes: dict


@dataclass(frozen=True)
class _Placement:
    record: dict
    rect: fitz.Rect
    text: str
    size: float
    glyphs: frozenset
    probe: fitz.Rect


def _trace_key(span, glyph):
    return (span['font'], span['type'], span['color'], span['opacity'], glyph[0], glyph[1],
            *(round(v, 3) for v in (*glyph[2], *glyph[3])))


def _text_glyphs(page):
    for span in page.get_texttrace():
        math_font = _math_face(_font_name(span['font']))
        for glyph in span['chars']:
            if not chr(glyph[0]).isspace() or math_font:
                yield span, glyph


def _cells(lo, hi):
    return range(math.floor(lo / _CELL_POINTS), math.floor(hi / _CELL_POINTS) + 1)


def _match_glyphs(record, by_character):
    selected = {}
    for char, quad in record['source_glyphs']:
        if len(char) != 1:
            return {}
        x, y = zip(*quad)
        hits = [(key, entry) for col in _cells(min(x) - .0001, max(x) + .0001)
                for row in _cells(min(y) - .0001, max(y) + .0001)
                for key, entry in by_character.get((ord(char), col, row), ())
                if _distance_squared(entry[2], quad) <= 1e-8]
        if len(hits) != 1 or hits[0][0] in selected:
            return {}
        selected[hits[0][0]] = hits[0][1]
    return selected


def _boxes_overlap(a, b):
    return (min(a.x1, b.x1) - max(a.x0, b.x0) > .15
            and min(a.y1, b.y1) - max(a.y0, b.y0) > .15)


def _line_hits(a, b, rect):
    """Test a straight segment against the axis-aligned stroke envelope."""
    lower, upper = 0., 1.
    for start, stop, low, high in ((a.x, b.x, rect.x0, rect.x1), (a.y, b.y, rect.y0, rect.y1)):
        step = stop - start
        if not step:
            if not low <= start <= high:
                return False
            continue
        u, v = sorted(((low - start) / step, (high - start) / step))
        lower, upper = max(lower, u), min(upper, v)
        if lower > upper:
            return False
    return True


def _overlays_text(sequence, kind, area, drawings, rect, first_paint):
    if not _boxes_overlap(rect, area):
        return False
    vector = kind in ('fill-path', 'stroke-path', 'fill-shade')
    if vector and sequence < first_paint:
        # Put translated text back over earlier background paint in the
        # same box. The background itself is never erased or replaced.
        return False
    drawing = drawings.get(sequence)
    if drawing and drawing['type'] == 's' and len(drawing['items']) == 1:
        item = drawing['items'][0]
        if item[0] == 'l':
            pad = max(.15, (drawing['width'] or 0) / 2 + .15)
            return _line_hits(item[1], item[2], rect + (-pad, -pad, pad, pad))
    return True


def _place_text(shape, rect, text, size, color):
    rgb = tuple(((color >> shift) & 0xff) / 255 for shift in (16, 8, 0))
    remainder = shape.insert_textbox(rect, text, fontsize=size, fontname=_FONT,
                                     color=rgb, lineheight=1.12)
    return remainder >= 0


def _choose_size(page, rect, text, original_size, color):
    initial = min(original_size, rect.height / 1.25, 96.)
    floor = max(5.5, initial * .62)
    size = initial
    shape = page.new_shape()
    while size >= floor - 1e-6:
        if _place_text(shape, rect, text, size, color):
            return size
        if size <= floor:
            break
        size = max(floor, size - max(.35, initial * .06))
    return None


def _write_translations(page, plan):
    shape = page.new_shape()
    for item in plan:
        if not _place_text(shape, item.rect, item.text, item.size, item.record['color']):
            return False
    shape.commit(overlay=True)
    return True


def _nontext_signature(page):
    return ([item for item in page.get_bboxlog()
             if item[0] not in ('fill-text', 'stroke-text', 'ignore-text', 'fill-path', 'stroke-path')
             and not fitz.Rect(item[1]).is_empty],
            [{k: v for k, v in row.items() if k != 'seqno'} for row in page.get_drawings()],
            [(item['bbox'], item['transform'], item['digest']) for item in page.get_image_info(hashes=True)])


def _same_paint(left, right):
    if left == right:
        return True
    if type(left) is not type(right):
        return False
    if isinstance(left, float):
        return abs(left - right) <= .00025
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            _same_paint(left[k], right[k]) if k in ('items', 'rect') else left[k] == right[k] for k in left)
    if isinstance(left, (list, tuple, fitz.Point, fitz.Rect, fitz.Quad)):
        return len(left) == len(right) and all(_same_paint(a, b) for a, b in zip(left, right))
    return False


def _retained_text_matches(page, expected):
    actual = Counter(_trace_key(span, glyph) for span, glyph in _text_glyphs(page))
    if actual == expected:
        return True
    if actual.total() != expected.total():
        return False
    # Redaction rewrites text operands. Match only the same glyph and paint
    # attributes, with tolerance for rounding of its origin and bbox.
    displaced = defaultdict(Counter)
    for key, count in (actual - expected).items():
        displaced[key[:6]][key[6:]] = count
    for key, count in (expected - actual).items():
        peers = displaced[key[:6]]
        for coordinates in tuple(peers):
            if all(abs(a - b) <= _TRACE_ROUNDING_PT for a, b in zip(key[6:], coordinates)):
                matched = min(count, peers[coordinates])
                count -= matched
                peers[coordinates] -= matched
                if not peers[coordinates]:
                    del peers[coordinates]
                if not count:
                    break
        if count:
            return False
    return True


def _figure_bounds(page):
    """Locate placed vector Forms, including their text painted below the art."""
    doc = page.parent
    forms = defaultdict(dict)
    for xref, name, parent, _ in page.get_xobjects():
        forms[parent][b'/' + name.encode('utf-8')] = xref
    found, contents = [], {}

    def walk(parent, base, clip, path):
        names = forms.get(parent)
        if not names or len(path) > 8:
            return
        data = page.read_contents() if not parent else doc.xref_stream(parent)
        transform, stack = base, []
        for operation in operations(data or b''):
            if operation.op == b'q':
                stack.append(transform)
            elif operation.op == b'Q' and stack:
                transform = stack.pop()
            elif operation.op == b'cm' and len(operation.args) == 6:
                transform = fitz.Matrix([float(v) for v in operation.args]) * transform
            elif operation.op == b'Do' and operation.args and (xref := names.get(operation.args[0])) and xref not in path:
                kind, value = doc.xref_get_key(xref, 'BBox')
                if kind != 'array':
                    continue
                rect = fitz.Rect([float(v) for _, _, v in tokens(value.encode()[1:-1])])
                form_matrix = matrix_value(doc, xref) * transform
                rect = (rect * form_matrix * page.transformation_matrix) & clip
                if rect.is_empty:
                    continue
                if rect.width >= .9 * page.rect.width and rect.height >= .9 * page.rect.height:
                    walk(xref, form_matrix, rect, (*path, xref))
                else:
                    if xref not in contents:
                        # Inline images are a visual Form even when the text
                        # operator parser cannot walk their binary stream.
                        try:
                            contents[xref] = any(o.op in _FIGURE_PAINT for o in operations(doc.xref_stream(xref) or b''))
                        except ValueError:
                            contents[xref] = True
                    if contents[xref]:
                        found.append(rect)

    try:
        walk(0, fitz.Matrix(_IDENTITY), page.rect, ())
    except (ValueError, RuntimeError, fitz.mupdf.FzErrorBase):
        # Raster and paint-order checks still apply to unsupported streams.
        pass
    return found


def _flat_art_bounds(drawings, page_rect):
    """Protect ruled tables and enclosed plots drawn directly on a page."""
    strokes = [d for d in drawings.values() if 's' in d['type']]
    plots = []
    rows = defaultdict(list)
    for drawing in strokes:
        items, rect = drawing['items'], drawing['rect']
        if len(items) != 1:
            continue
        item = items[0]
        if item[0] in ('re', 'qu') and 45 <= rect.width < .9 * page_rect.width and 30 <= rect.height < .7 * page_rect.height:
            interior = [d['rect'] for d in strokes if d is not drawing and rect.contains(d['rect'])]
            if (len(interior) >= 4 and any(b.width > .2 * rect.width and b.height > .12 * rect.height
                                          for b in interior)):
                # Axis tick labels and titles may be just outside the frame.
                plots.append((rect + (-18, -12, 10, 20)) & page_rect)
        elif item[0] == 'l' and abs(item[1].y - item[2].y) <= .15 and rect.width >= 26:
            rows[round(rect.y0, 1)].append((rect.x0, rect.x1))
    # Borderless tables usually put caption text outside three or more
    # parallel horizontal rules. Join the separated spans of header rules.
    bands = []
    for y, parts in sorted(rows.items()):
        cursor = start = min(a for a, _ in parts)
        covered = 0.
        for a, b in sorted(parts):
            covered += max(0., b - max(cursor, a))
            cursor = max(cursor, b)
        if cursor - start >= 80 and covered >= .82 * (cursor - start):
            bands.append((y, start, cursor))
    tables = []
    for i, (top, left, right) in enumerate(bands):
        aligned = [top]
        for y, a, b in bands[i + 1:]:
            if y - aligned[-1] > 80 or y - top > .4 * page_rect.height:
                break
            if abs(a - left) <= 2 and abs(b - right) <= 2 and y - aligned[-1] >= 3:
                aligned.append(y)
        if len(aligned) >= 3:
            candidate = fitz.Rect(left, top, right, aligned[-1])
            if not any(rect.contains(candidate) for rect in tables):
                tables.append(candidate)
    return plots + tables


def _plan(page, records, translations, annotations, drawings):
    by_character = defaultdict(list)
    expected = Counter()
    retained_rows = defaultdict(list)
    for span, glyph in _text_glyphs(page):
        key = _trace_key(span, glyph)
        box = fitz.Rect(glyph[3])
        center = (box.tl + box.br) / 2
        if span['type'] == 0 and span['opacity'] == 1:
            col = math.floor(center.x / _CELL_POINTS)
            row = math.floor(center.y / _CELL_POINTS)
            by_character[glyph[0], col, row].append((key, (span, box, center)))
        expected[key] += 1
        for row in _cells(box.y0, box.y1):
            retained_rows[row].append((key, box))
    obstructions = [(i, kind, fitz.Rect(box)) for i, (kind, box) in enumerate(page.get_bboxlog())
                    if kind not in ('fill-text', 'stroke-text', 'ignore-text')]
    font = fitz.Font(_FONT)
    candidates = []
    for record in records:
        if not record['translatable'] or not isinstance(text := translations.get(record['id']), str):
            continue
        text = text.strip().replace('\r\n', '\n').replace('\r', '\n').replace('\t', ' ')
        if (not text or text == record['text'].strip() or len(text) > 6000
                or any(not c.isspace() and not font.has_glyph(ord(c)) for c in text)):
            continue
        selected = _match_glyphs(record, by_character)
        if not selected:
            continue
        rect = fitz.Rect()
        for _, box, _ in selected.values():
            rect |= box
        if rect.is_empty or not page.rect.contains(rect):
            continue
        first_paint = min(e[0]['seqno'] for e in selected.values())
        # A raster can already contain the source words. Preserve that area
        # rather than painting translations over possible baked-in text.
        if (any(_boxes_overlap(rect, a) for a in annotations)
                or any(_overlays_text(seq, kind, area, drawings, rect, first_paint)
                       for seq, kind, area in obstructions)):
            continue
        if any(key not in selected and _boxes_overlap(rect, box)
               for row in _cells(rect.y0, rect.y1) for key, box in retained_rows.get(row, ())):
            continue
        if any(rect.intersects(old.rect) for old in candidates):
            continue
        size = _choose_size(page, rect, text, record['font_size'], record['color'])
        if size is None:
            continue
        # This box's interior was checked against retained glyphs above.
        # One annotation covers all selected centers in this placement.
        x, y = zip(*((pt.x, pt.y) for _, _, pt in selected.values()))
        probe = fitz.Rect(min(x) - .06, min(y) - .06, max(x) + .06, max(y) + .06)
        candidates.append(_Placement(record, rect, text, size, frozenset(selected), probe))
    return candidates, expected


def _is_highlight(page, annot):
    if annot.type[0] == fitz.PDF_ANNOT_HIGHLIGHT:
        return True
    return (annot.type[0] == fitz.PDF_ANNOT_INK
            and page.parent.xref_get_key(annot.xref, 'PaperDeskStyle') == ('name', '/FlatInkV1'))


@contextmanager
def _editable_page(document, index):
    page = document[index]
    xref = page.xref
    rotation = page.rotation
    annots = document.xref_get_key(xref, 'Annots')
    detached = False
    try:
        page.set_rotation(0)
        blocked = []
        for annot in page.annots() or ():
            if annot.type[0] == fitz.PDF_ANNOT_REDACT:
                raise ValueError('译页包含尚未应用的擦除批注。')
            if not _is_highlight(page, annot):
                blocked.append(annot.rect)
        blocked.extend(w.rect for w in page.widgets() or ())
        # Hide appearances for native character and artwork checks, then
        # restore the exact references before painting the translated page.
        if annots[0] != 'null':
            document.xref_set_key(xref, 'Annots', 'null')
            detached = True
            page = document.reload_page(page)
        yield page, blocked
    finally:
        if detached:
            document.xref_set_key(xref, 'Annots', annots[1])
            page = document.reload_page(page)
        page.set_rotation(rotation)


def _apply_layout(page, plan, expected, nontext, *, write=True):
    retained = expected.copy()
    try:
        for item in plan:
            page.add_redact_annot(item.probe, fill=False, cross_out=False)
            retained.subtract(item.glyphs)
        page.apply_redactions(images=0, graphics=0, text=0)
        return (_retained_text_matches(page, +retained) and _same_paint(nontext, _nontext_signature(page))
                and (not write or _write_translations(page, plan)))
    except (RuntimeError, ValueError, fitz.mupdf.FzErrorBase):
        return False


def _recover_layout(plan, attempt):
    if len(plan) < 2:
        return (), None

    def halves(batch):
        middle = len(batch) // 2
        return batch[:middle], batch[middle:]

    pending = deque(halves(plan))
    accepted = []
    for _ in range(_RETRY_BATCHES):
        if not pending:
            break
        batch = pending.popleft()
        if attempt(batch):
            accepted.append(batch)
        elif len(batch) > 1:
            pending.extend(halves(batch))
    if not accepted:
        return (), None
    keys = {item.record['id'] for batch in accepted for item in batch}
    combined = [item for item in plan if item.record['id'] in keys]
    result = attempt(combined, render=True)
    if result is not None:
        return combined, result
    if len(accepted) > 1:
        # Independent batches can still interact when redacted together.
        best = max(accepted, key=len)
        result = attempt(best, render=True)
        if result is not None:
            return best, result
    return (), None


def _subtract_pixels(rect, blocker):
    overlap = rect & blocker
    if overlap.is_empty:
        return (rect,)
    return tuple(piece for piece in (fitz.IRect(rect.x0, rect.y0, rect.x1, overlap.y0),
                 fitz.IRect(rect.x0, overlap.y1, rect.x1, rect.y1),
                 fitz.IRect(rect.x0, overlap.y0, overlap.x0, overlap.y1),
                 fitz.IRect(overlap.x1, overlap.y0, rect.x1, overlap.y1)) if not piece.is_empty)


def _paint_translations(original, translated, boxes, protected_boxes, matrix):
    protected = [(box * matrix).irect for box in protected_boxes]
    d = _PAINT_MARGIN_PT
    for rect in boxes.values():
        patch = ((fitz.Rect(rect) + (-d, -d, d, d)) * matrix).irect & original.irect
        pieces = [patch]
        for blocker in protected:
            if patch.intersects(blocker):
                pieces = [piece for prior in pieces for piece in _subtract_pixels(prior, blocker)]
        for piece in pieces:
            original.copy(translated, piece)


def compose_translated_page(snapshot_bytes, segments, translations, *, scale=1.5, page_index=0, password=''):
    """Render immutable PDF bytes in a worker; retained regions remain PDF content.

    A non-fit or non-separable segment keeps its original pixels. An image-only
    or invisible OCR layer is not turned into a text-only view.
    """
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError('译页缩放比例无效。')
    with fitz.open(stream=snapshot_bytes, filetype='pdf') as document:
        if document.needs_pass and not document.authenticate(password):
            raise ValueError('无法打开译页快照。')
        page = document[page_index]
        width, height = page.rect.width, page.rect.height
        scale = min(scale, math.sqrt(_PIXEL_LIMIT / max(1., width * height)),
                    8192 / max(1., width, height))
        matrix = fitz.Matrix(scale, scale)
        original = page.get_pixmap(matrix=matrix, alpha=False)
        if not segments or not translations:
            return PageComposition(original.tobytes('png'), width, height, (), {})
        display_matrix = page.rotation_matrix
        protected = [fitz.Rect(span['bbox']) * display_matrix for span in page.get_texttrace()
                     if _math_face(_font_name(span['font']))]
        del page  # Reloading a page's annotations requires a single MuPDF page handle.
        try:
            with _editable_page(document, page_index) as (working, blocked):
                drawings = {d['seqno']: d for d in working.get_drawings()}
                figures = _figure_bounds(working) + _flat_art_bounds(drawings, working.rect)
                protected.extend(rect * display_matrix for rect in figures)
                plan, expected = _plan(working, segments, translations, [*blocked, *figures], drawings)
                if not plan:
                    return PageComposition(original.tobytes('png'), width, height, (), {})
                nontext = _nontext_signature(working)
                applied = _apply_layout(working, plan, expected, nontext)
            if applied:
                translated = document[page_index].get_pixmap(matrix=matrix, alpha=False)
            else:
                def attempt(batch, *, render=False):
                    with fitz.open(stream=snapshot_bytes, filetype='pdf') as clean:
                        if clean.needs_pass and not clean.authenticate(password):
                            return None
                        with _editable_page(clean, page_index) as (working, _):
                            if not _apply_layout(working, batch, expected, nontext, write=render):
                                return None
                        return clean[page_index].get_pixmap(matrix=matrix, alpha=False) if render else True
                plan, translated = _recover_layout(plan, attempt)
        except (RuntimeError, ValueError, fitz.mupdf.FzErrorBase):
            plan = ()
        if not plan:
            return PageComposition(original.tobytes('png'), width, height, (), {})
        boxes = {p.record['id']: tuple(p.rect * display_matrix) for p in plan}
        # Native redaction can change raster hinting on an unrelated glyph
        # despite identical text paint operands at the verified precision.
        # Keep source pixels outside placements, including the other column.
        _paint_translations(original, translated, boxes, protected, matrix)
        return PageComposition(original.tobytes('png'), width, height, tuple(boxes), boxes)
