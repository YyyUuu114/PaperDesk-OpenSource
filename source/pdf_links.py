"""Read PDF link annotations in rotated, crop-relative display coordinates."""
import math
from urllib.parse import urlsplit

import pymupdf as fitz


def _web_uri(value):
    if not value or '\\' in value or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        return None
    try:
        url = urlsplit(value)
        if url.scheme in ('http', 'https') and url.hostname and url.port != 0:
            return value
    except ValueError:
        pass
    return None


def _geometry(pdf, page_index):
    # The native transform includes the CropBox offset, UserUnit and rotation.
    m = fitz.mupdf
    matrix, box = m.FzMatrix(), m.FzRect()
    m.pdf_page_obj_transform(m.pdf_lookup_page_obj(pdf, page_index), box, matrix)
    transform = fitz.Matrix(matrix.a, matrix.b, matrix.c, matrix.d, matrix.e, matrix.f)
    return transform, fitz.Rect(box.x0, box.y0, box.x1, box.y1)


def _destination(pdf, dest, count, geometry):
    if dest.pdf_is_name() or dest.pdf_is_string():
        dest = fitz.mupdf.pdf_lookup_dest(pdf, dest)
    if dest.pdf_is_dict():
        dest = dest.pdf_dict_gets('D')
    if not dest.pdf_is_array() or dest.pdf_array_len() < 2:
        return None
    target = dest.pdf_array_get(0)
    if target.pdf_is_dict():
        index = fitz.mupdf.pdf_lookup_page_number(pdf,target)
    elif target.pdf_is_int():
        index = target.pdf_to_int()
    else:
        return None
    if not 0 <= index < count:
        return None
    mode = dest.pdf_array_get_name(1)
    if mode not in ('XYZ','Fit','FitB','FitR','FitH','FitBH','FitV','FitBV'):
        return None
    def number(i):
        obj = dest.pdf_array_get(i)
        return obj.pdf_to_real() if obj.pdf_is_number() else None
    x = y = None
    if mode == 'XYZ':
        x, y = number(2), number(3)
    elif mode in ('FitH','FitBH'):
        y = number(2)
    elif mode in ('FitV','FitBV'):
        x = number(2)
    elif mode == 'FitR':
        coords = [number(i) for i in range(2,6)]
        if any(v is None or not math.isfinite(v) for v in coords):
            return None
        matrix, box = geometry(index)
        region = fitz.Rect(coords).normalize() & box
        if region.is_empty:
            return None
        return {'kind':'goto','page':index,'point':tuple((region * matrix).tl)}
    point = None
    if x is not None or y is not None:
        matrix, box = geometry(index)
        x = box.x0 if x is None else x
        y = box.y1 if y is None else y
        if not math.isfinite(x) or not math.isfinite(y):
            return None
        point = tuple(fitz.Point(max(box.x0,min(box.x1,x)),max(box.y0,min(box.y1,y))) * matrix)
    return {'kind':'goto','page':index,'point':point}


def page_links(document, page_index):
    """Return actionable links on one page; resolve only names used by that page."""
    if not 0 <= page_index < document.page_count:
        return []
    page = document[page_index]
    pdf = fitz.mupdf.PdfDocument(document.this)
    geometries = {}
    def geometry(index):
        if index not in geometries:
            geometries[index] = _geometry(pdf,index)
        return geometries[index]
    result = []
    for xref, subtype, _ in page.annot_xrefs():
        if subtype != fitz.PDF_ANNOT_LINK:
            continue
        try:
            obj = fitz.mupdf.pdf_new_indirect(pdf,xref,0)
            if obj.pdf_dict_gets('F').pdf_to_int() & (1 | 2 | 32):
                continue
            raw = obj.pdf_dict_gets('Rect').pdf_to_rect()
            rect = (fitz.Rect(raw.x0,raw.y0,raw.x1,raw.y1).normalize() * geometry(page_index)[0]) & page.rect
            if rect.is_empty or not all(map(math.isfinite,rect)):
                continue
            action = obj.pdf_dict_gets('A')
            if action.pdf_is_null():
                link = _destination(pdf,obj.pdf_dict_gets('Dest'),document.page_count,geometry)
            else:
                kind = action.pdf_dict_gets('S').pdf_to_name()
                if kind == 'GoTo':
                    link = _destination(pdf,action.pdf_dict_gets('D'),document.page_count,geometry)
                elif kind == 'URI':
                    uri = _web_uri(action.pdf_dict_gets('URI').pdf_to_text_string())
                    link = {'kind':'uri','uri':uri} if uri else None
                else:
                    continue
            if link:
                result.append({**link,'rect':tuple(rect)})
        except (RuntimeError, ValueError, OverflowError):
            # Ignore an unreadable annotation without hiding its valid siblings.
            continue
    return result
