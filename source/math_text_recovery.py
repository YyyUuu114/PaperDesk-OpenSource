"""Recover display characters without changing PDF glyphs, layout or selection identities."""
from functools import lru_cache
import re
from struct import unpack_from, error as StructError
import unicodedata

import pymupdf as fitz


def _font_name(name):
    return re.sub(r'[\s_-]', '', name.split('+')[-1]).casefold()


def _math_face(name):
    return any(part in name for part in ('math', 'symbol', 'cmmi', 'cmex', 'cmsy', 'stix'))


_SUSPECT = re.compile(r'[\ufffd\ud400-\udfff\ue000-\uf8ff\U000f0000-\U0010fffd]')
_MATH_CONTEXT = re.compile(r'[=±×÷\u2200-\u22ff\U0001d400-\U0001d7ff]')


def _subtable(data):
    """Read the ordinary Unicode cmaps used by OpenType math fonts."""
    fmt, = unpack_from('>H', data)
    if fmt == 4:
        length, _, twice = unpack_from('>3H', data, 2)
        data = data[:length]
        n = twice // 2
        if not n or twice % 2 or 16 + 8*n > len(data):
            raise ValueError('invalid segment count')
        previous = -1
        for i in range(n):
            end, = unpack_from('>H', data, 14+2*i)
            start, = unpack_from('>H', data, 16+2*n+2*i)
            delta, = unpack_from('>h', data, 16+4*n+2*i)
            offset_pos = 16+6*n+2*i
            offset, = unpack_from('>H', data, offset_pos)
            if start <= previous or start > end:
                raise ValueError('invalid segments')
            previous = end
            for code in range(start, min(end+1, 0xffff)):
                if offset:
                    gid, = unpack_from('>H', data, offset_pos+offset+2*(code-start))
                    if not gid:
                        continue
                else:
                    gid = code
                yield code, (gid+delta) & 0xffff
    elif fmt in (12, 13):
        length, _, count = unpack_from('>III', data, 4)
        data = data[:length]
        if count > 65536 or 16+12*count > len(data):
            raise ValueError('invalid group count')
        previous = -1
        for i in range(count):
            start, end, gid = unpack_from('>III', data, 16+12*i)
            if start <= previous or start > end or end > 0x10ffff:
                raise ValueError('invalid groups')
            previous = end
            for code in range(start, end+1):
                yield code, gid + (code-start if fmt == 12 else 0)
    else:
        raise ValueError('unsupported Unicode cmap')


@lru_cache(maxsize=4)
def _reverse_cmap(font):
    """Keep a GID only if every embedded Unicode subtable agrees on one scalar."""
    reverse = {}
    if font[:4] not in (b'\x00\x01\x00\x00', b'OTTO', b'true'):
        return {}
    try:
        table_count, = unpack_from('>H', font, 4)
        for i in range(table_count):
            tag, _, base, size = unpack_from('>4sIII', font, 12+16*i)
            if tag == b'cmap':
                break
        else:
            return {}
        if base+size > len(font):
            return {}
        data = memoryview(font)[base:base+size]
        version, count = unpack_from('>HH', data)
        if version != 0:
            return {}
        offsets = set()
        for i in range(count):
            platform, encoding, offset = unpack_from('>HHI', data, 4+8*i)
            if platform == 0 or (platform == 3 and encoding in (1,10)):
                if unpack_from('>H', data, offset)[0] != 14:  # variation sequences
                    offsets.add(offset)
        budget = 262144
        for offset in offsets:
            for code, gid in _subtable(data[offset:]):
                budget -= 1
                if budget < 0:
                    return {}
                if gid > 65535:
                    return {}
                if gid and reverse.setdefault(gid, code) != code:
                    reverse[gid] = None
    except (StructError, ValueError):
        return {}
    return reverse


def _font_map(doc, xref):
    # An edited document can have replaced objects under an existing xref.
    # Share immutable font bytes across calls but only cache xrefs on clean PDFs.
    cache = getattr(doc, '_paperdesk_math_cmaps', None)
    if cache is None:
        cache = doc._paperdesk_math_cmaps = {}
    key = (doc.version_count, xref)
    if not doc.is_dirty and key in cache:
        return cache[key]
    font = doc.extract_font(xref)[3]
    mapping = _reverse_cmap(font) if font and len(font) <= 12*1024*1024 else {}
    has_math = False
    if mapping:
        for i in range(unpack_from('>H', font, 4)[0]):
            tag, _, offset, length = unpack_from('>4sIII', font, 12 + 16*i)
            if tag == b'MATH' and length >= 10 and offset+length <= len(font):
                has_math = font[offset:offset+4] == b'\x00\x01\x00\x00'
                break
    result = (mapping, has_math)
    if not doc.is_dirty and len(cache) < 16:
        cache[key] = result
    return result


def _postscript_names(doc, xref):
    """RawDict may use the embedded PostScript name (ArialMT) instead of PDF BaseFont."""
    cache = getattr(doc, '_paperdesk_math_font_names', None)
    if cache is None:
        cache = doc._paperdesk_math_font_names = {}
    key = (doc.version_count, xref)
    if not doc.is_dirty and key in cache:
        return cache[key]
    names = set()
    data = doc.extract_font(xref)[3]
    if data and data[:4] in (b'\x00\x01\x00\x00', b'OTTO', b'true'):
        for i in range(unpack_from('>H', data, 4)[0]):
            tag, _, base, size = unpack_from('>4sIII', data, 12+16*i)
            if tag != b'name':
                continue
            table = memoryview(data)[base:base+size]
            _, count, strings = unpack_from('>3H', table)
            for j in range(count):
                platform, _, _, ident, length, offset = unpack_from('>6H', table, 6+12*j)
                if ident == 6 and platform in (0,1,3) and strings+offset+length <= len(table):
                    value = bytes(table[strings+offset:strings+offset+length])
                    try:
                        names.add(_font_name(value.decode('mac_roman' if platform == 1 else 'utf-16-be')))
                    except UnicodeDecodeError:
                        continue
            break
    if not doc.is_dirty and len(cache) < 256:
        cache[key] = names
    return names


def _replacement(raw, trace, gid, code):
    if code is None or len(raw) != 1 or ord(raw) == code:
        return None
    target = chr(code)
    if unicodedata.category(target)[0] in 'CZ' or trace == code:
        return None
    if ord(raw) != trace and not (trace == 0xfffd and ord(raw) in (gid, 0xfffd)):
        return None
    if (trace == 0xfffd or chr(trace).isspace() or unicodedata.category(chr(trace)) == 'Co'
            or (code > 0xffff and trace == (code & 0xffff))):
        return target
    return None


def recover_math_text(page, rawdict):
    """Return copy-on-write rawdict text. Corrected chars retain raw_c for PDF operations."""
    spans = []
    for block in rawdict.get('blocks', ()):
        for line in block.get('lines', ()):
            line_spans = line['spans']
            text = ''.join(c['c'] for s in line_spans for c in s['chars'])
            suspicious = _SUSPECT.search(text) or _MATH_CONTEXT.search(text)
            spans.extend(s for s in line_spans if suspicious or _math_face(_font_name(s['font'])))
    if not spans:
        return rawdict
    eligible_spans = {id(span) for span in spans}
    names = {_font_name(span['font']) for span in spans}
    faces = {name: set() for name in names}
    try:
        for font in page.get_fonts(full=True):
            aliases = {_font_name(font[3])}
            if font[0] and font[1] in ('ttf','otf'):
                aliases.update(_postscript_names(page.parent, font[0]))
            for name in names.intersection(aliases):
                faces[name].add(font[0])
        # A trace names its font but carries no resource xref. Multiple
        # subsets with the same name therefore need separate disambiguation.
        maps = {name: _font_map(page.parent, next(iter(refs)))
                for name, refs in faces.items() if len(refs) == 1}
        maps = {name: entry for name, entry in maps.items() if entry[0]}
        if not maps:
            return rawdict
        glyphs = {}
        for span in page.get_texttrace():
            name = _font_name(span['font'])
            if name not in maps:
                continue
            for trace, gid, origin, _ in span['chars']:
                key = (name, *origin)
                glyphs[key] = None if key in glyphs else (trace, gid)
    except (StructError, ValueError, RuntimeError, fitz.mupdf.FzErrorBase):
        return rawdict

    # One PDF glyph can yield multiple raw characters at a ligature or a
    # combining mark. Only a one-to-one position can establish provenance.
    seen = set()
    collisions = set()
    for span in spans:
        name = _font_name(span['font'])
        for char in span['chars']:
            key = (name, *char['origin'])
            if key in seen:
                collisions.add(key)
            seen.add(key)
    for key in collisions:
        glyphs.pop(key, None)

    blocks = []
    changed = False
    for block in rawdict['blocks']:
        lines = []
        for line in block.get('lines', ()):
            updated = []
            for span in line['spans']:
                name = _font_name(span['font'])
                chars = None
                if id(span) in eligible_spans and name in maps:
                    for i, char in enumerate(span['chars']):
                        match = glyphs.get((name, *char['origin']))
                        if not match or char.get('synthetic') or 'raw_c' in char:
                            continue
                        trace, gid = match
                        mapping, has_math = maps[name]
                        code = mapping.get(gid)
                        if code is None:
                            continue
                        if not (_math_face(name) or has_math or 0x1d400 <= code <= 0x1d7ff
                                or unicodedata.category(chr(code)) == 'Sm'):
                            continue
                        text = _replacement(char['c'], trace, gid, code)
                        if text:
                            if chars is None:
                                chars = list(span['chars'])
                            chars[i] = {**char, 'raw_c': char['c'], 'c': text}
                updated.append(span if chars is None else {**span, 'chars': chars, 'recovered_math': True})
            if any(a is not b for a, b in zip(updated, line['spans'])):
                line = {**line, 'spans': updated}
            lines.append(line)
        if any(a is not b for a,b in zip(lines,block.get('lines', ()))):
            block = {**block, 'lines': lines}
            changed = True
        blocks.append(block)
    return {**rawdict, 'blocks': blocks} if changed else rawdict
