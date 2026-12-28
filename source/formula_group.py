"""Plan and replace an explicitly boxed group without deleting its neighbors."""
from __future__ import annotations

import pymupdf as fitz

import pdf_objects as objects
from engine import FormulaSeparationError


def boxed_objects(engine, index, bounds):
    """Take whole, individually editable text/formula placements only."""
    selected = []
    for obj in engine.owned_objects(index):
        rect = fitz.Rect(obj['rect'])
        if not rect.intersects(bounds):
            continue
        if not bounds.contains(rect):
            raise ValueError('框选边界切到了独立对象，请完整框选公式所用的文本框。')
        if not obj['supported'] or obj['kind'] not in ('text', 'formula'):
            raise ValueError('框内有无法分离的对象，请调整框选范围。')
        selected.append(obj)
    return tuple(selected)


def boxed_glyphs(engine, index, bounds):
    """Select paint identities in PDF order, including ordinary-font labels."""
    traces = engine.doc[index].get_texttrace()
    painted_spaces = engine.formula_painted_spaces(index, traces)
    limit = fitz.Rect(bounds) + (-.1, -.1, .1, .1)
    glyphs = []
    for span in traces:
        for ch in span['chars']:
            if chr(ch[0]).isspace() and (span['font'], ch[1]) not in painted_spaces:
                continue
            rect = fitz.Rect(ch[3])
            if rect.intersects(bounds):
                if not limit.contains(rect):
                    raise ValueError('框选边界切到了文字，请完整框选公式并避开相邻文字。')
                glyphs.append(ch)
    if not glyphs:
        return None
    return {'glyphs': frozenset(glyphs), 'text': ''.join(chr(ch[0]) for ch in glyphs)}


def boxed_fraction_rules(page, bounds):
    """Find thin, fully boxed rules with same-color, centered glyph rows on both sides."""
    spans = page.get_texttrace()
    candidates = []
    for drawing in page.get_drawings():
        r, items = drawing['rect'], drawing['items']
        stroke = drawing['type'] == 's' and len(items) == 1 and items[0][0] == 'l' and r.height < .05
        fill = drawing['type'] == 'f' and len(items) == 1 and items[0][0] == 're' and r.height > 0
        if not (stroke or fill):
            continue
        thickness = drawing['width'] if stroke else r.height
        if not 0 < thickness <= 2.5 or r.width < thickness * 5:
            continue
        color = drawing['color'] if stroke else drawing['fill']
        opacity = drawing['stroke_opacity'] if stroke else drawing['fill_opacity']
        padding = (thickness / 2 if stroke else 0) + .15
        coverage = r + (-padding, -padding, padding, padding)
        if opacity != 1 or not bounds.contains(coverage):
            continue
        above, below = fitz.Rect(), fitz.Rect()
        for span in spans:
            size = span['size']
            if span['type'] != 0 or span['color'] != color or thickness > size * .18:
                continue
            for ch in span['chars']:
                glyph = fitz.Rect(ch[3])
                if chr(ch[0]).isspace() or not bounds.contains(glyph) or not (
                        r.x0 - 1 <= glyph.x0 and glyph.x1 <= r.x1 + 1):
                    continue
                upper_gap, lower_gap = r.y0 - glyph.y1, glyph.y0 - r.y1
                if -.15 <= upper_gap <= size * 1.15:
                    above |= glyph
                if -.15 <= lower_gap <= size * 1.15:
                    below |= glyph
        midpoint = (r.x0 + r.x1) / 2
        if (not above.is_empty and not below.is_empty
                and all(abs((row.x0 + row.x1) / 2 - midpoint) <= max(1, .18 * r.width)
                        for row in (above, below))
                and max(above.width, below.width) >= .35 * r.width):
            candidates.append((drawing, coverage))
    return candidates


def _erase_rules(engine, index, rules):
    if not rules:
        return
    remove = engine._formula_drawing_keys(drawing for drawing, _ in rules)
    current = engine._formula_drawing_keys(engine.doc[index].get_drawings())
    if not remove <= current:
        raise FormulaSeparationError('分数线已变化，已保留原页。')
    expected = current - remove
    with engine._unrotated_page(index) as page:
        for _, bounds in rules:
            page.add_redact_annot(bounds, fill=False, cross_out=False)
        page.apply_redactions(images=0, graphics=1, text=1)
        if engine._formula_drawing_keys(page.get_drawings()) != expected:
            raise FormulaSeparationError('无法单独擦除分数线，已保留原页。')


def replace_group(engine, index, bounds, handles, pdf_bytes, source, revision):
    """Remove complete owned placements and native glyphs in one undo step."""
    engine._check_revision(revision)
    page = engine.doc[index]
    bounds = objects.strict_rect(page, bounds)
    objects.check_no_redactions(page)
    selected = boxed_objects(engine, index, bounds)
    rules = boxed_fraction_rules(page, bounds)
    if (not selected and not rules) or {o['id'] for o in selected} != {o['id'] for o in handles}:
        raise ValueError('框选的对象已变化，请重新选择公式。')
    # Check placement exclusivity and metadata at commit, regardless of cached UI handles.
    selected = [engine._owned_handle(handle, revision) for handle in handles]
    if any(box.intersects(bounds) for box in engine._formula_annotation_rects(page)):
        raise FormulaSeparationError('框选区域与批注或链接重叠，已保留原页。')
    before = objects.checked_pixmap(page)
    display = page.rotation_matrix

    def edit():
        # This is the same deletion convention as editing an owned text to empty.
        for obj in selected:
            engine.doc.update_stream(obj['xref'], b'')
            engine.doc.xref_set_key(obj['xref'], objects.KEY, 'null')
        engine._objects_cache.pop((id(engine.doc), engine.revision, index), None)
        try:
            # Redaction can clone Form XObjects. Empty the verified wrappers first.
            _erase_rules(engine, index, rules)
            remaining = boxed_glyphs(engine, index, bounds)
            if remaining:
                with engine._formula_region_replacement(
                        index, bounds, pdf_bytes, source, remaining, placement_rect=bounds) as replace:
                    object_id = replace()
            else:
                clipped = engine.doc[index].get_pixmap(matrix=fitz.Matrix(2, 2), clip=bounds * display)
                if not clipped.is_unicolor:
                    raise FormulaSeparationError('框内还有无法分离的图形，已保留原页。')
                with engine._formula_pdf(pdf_bytes, source) as vector:
                    natural = vector[0].rect
                    scale = min(1., bounds.width / natural.width, bounds.height / natural.height)
                    center = (bounds.tl + bounds.br) / 2
                    half = fitz.Point(natural.width * scale / 2, natural.height * scale / 2)
                    target = fitz.Rect(center - half, center + half)
                    metadata = {**source, 'natural_width': natural.width, 'natural_height': natural.height}
                    xref = engine._place_vector(engine.doc[index], target, vector)
                    object_id = objects.tag(engine.doc, xref, 'formula', target, metadata)['id']
        except ValueError as error:
            raise FormulaSeparationError(str(error)) from error
        finally:
            # The native guard repopulates the cache inside this same revision.
            engine._objects_cache.pop((id(engine.doc), engine.revision, index), None)
        if not objects.outside_equal(before, objects.checked_pixmap(engine.doc[index]), bounds * display):
            raise FormulaSeparationError('替换影响到框外内容，已保留原页。')
        return object_id

    return engine.mutate(edit)
