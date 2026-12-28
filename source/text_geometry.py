"""Native PDF character geometry for selection, without font substitution.

All public cursor offsets are UTF-16 offsets, like Qt text cursors. ``quad``
and ``bbox`` use displayed (page-rotated) coordinates. ``source_quad`` and
``source_bbox`` retain unrotated PDF coordinates for annotations. Quads always
use PyMuPDF's ul, ur, ll, lr order. No method modifies a document or raster.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
import math
import unicodedata

import pymupdf as fitz


def utf16_length(text):
    return len(text.encode("utf-16-le", errors="surrogatepass")) // 2


def _point(value):
    try:
        return float(value[0]), float(value[1])
    except TypeError:
        x, y = value.x, value.y
        return float(x() if callable(x) else x), float(y() if callable(y) else y)


def _quad(value):
    return tuple(_point(p) for p in value)


def _bounds(points):
    points = tuple(points)
    return (min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points))


def _transform(quad, matrix):
    return tuple(_point(fitz.Point(*p) * matrix) for p in quad)


def _direction(value):
    x, y = _point(value)
    length = math.hypot(x, y)
    return (x / length, y / length) if length else (1., 0.)


def _envelope(quads, direction):
    """Enclose one original PDF line, never neighboring lines or columns."""
    ux, uy = _direction(direction)
    points = [point for quad in quads for point in quad]
    along = [x * ux + y * uy for x, y in points]
    across = [-x * uy + y * ux for x, y in points]
    left, right, top, bottom = min(along), max(along), min(across), max(across)
    def point(a, b):
        return (a * ux - b * uy, a * uy + b * ux)
    return (point(left, top), point(right, top), point(left, bottom), point(right, bottom))


def _distance_squared(point, quad):
    """Distance to the actual quad, including skewed synthetic space glyphs."""
    px, py = _point(point)
    polygon = (quad[0], quad[1], quad[3], quad[2])
    signs, distances = [], []
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        signs.append(dx * (py - a[1]) - dy * (px - a[0]))
        length = dx * dx + dy * dy
        position = max(0., min(1., ((px - a[0]) * dx + (py - a[1]) * dy) / length)) if length else 0.
        distances.append((px - a[0] - position * dx) ** 2 + (py - a[1] - position * dy) ** 2)
    if (all(value >= -1e-8 for value in signs) or all(value <= 1e-8 for value in signs)) and any(
            abs(value) > 1e-8 for value in signs):
        return 0.
    return min(distances)


def _with_line_start_margin(quad, reversed_line):
    """Allow a short approach along the baseline, without extending between rows."""
    upper_left, upper_right, lower_left, lower_right = quad
    ux, uy = _direction((upper_right[0] - upper_left[0], upper_right[1] - upper_left[1]))
    margin = min(6., max(3., math.dist(upper_left, lower_left) * .25))
    if reversed_line:
        return (upper_left, (upper_right[0] + ux * margin, upper_right[1] + uy * margin),
                lower_left, (lower_right[0] + ux * margin, lower_right[1] + uy * margin))
    return ((upper_left[0] - ux * margin, upper_left[1] - uy * margin), upper_right,
            (lower_left[0] - ux * margin, lower_left[1] - uy * margin), lower_right)


@dataclass(frozen=True)
class TextGlyph:
    text: str
    start: int
    end: int
    line: int
    source_quad: tuple
    quad: tuple
    source_bbox: tuple
    bbox: tuple
    style: dict


@dataclass(frozen=True)
class _TextLine:
    start: int
    end: int
    glyphs: tuple
    direction: tuple
    source_quad: tuple
    quad: tuple
    hit_quad: tuple
    reversed: bool


class TextParagraph:
    def __init__(self, block, rotation_matrix=None, block_index=0):
        self.block_index = block_index
        self.block_number = block.get("number", block_index)
        self._matrix = fitz.Matrix(rotation_matrix) if rotation_matrix is not None else fitz.Matrix(1, 1)
        unrotated = tuple(self._matrix) == (1, 0, 0, 1, 0, 0)
        self.spans = []
        self.styles = self.spans
        self.line_directions = []
        self.directions = self.line_directions
        self.glyphs = []
        self._lines = []
        self._source_corrections = []
        pieces = []
        offset = 0
        source_lines = block.get("lines", [])
        for line_index, line in enumerate(source_lines):
            if line_index:
                pieces.append("\n")
                offset += 1
            line_start = offset
            direction = _direction(line.get("dir", (1, 0)))
            self.line_directions.append(tuple(line.get("dir", (1, 0))))
            glyphs = []
            for raw_span in line.get("spans", []):
                chars = raw_span.get("chars", [])
                style = {key: value for key, value in raw_span.items() if key != "chars"}
                style["text"] = "".join(char.get("c", "") for char in chars)
                style["dir"] = tuple(line.get("dir", (1, 0)))
                self.spans.append(style)
                for char in chars:
                    text = char.get("c", "")
                    if not text:
                        continue
                    try:
                        source_quad = _quad(fitz.recover_char_quad(direction, raw_span, char))
                    except (ValueError, KeyError, TypeError, ZeroDivisionError):
                        source_quad = _quad(fitz.Rect(char["bbox"]).quad)
                    display_quad = source_quad if unrotated else _transform(source_quad, self._matrix)
                    end = offset + utf16_length(text)
                    if 'raw_c' in char and char['raw_c'] != text:
                        self._source_corrections.append((offset, end, char['raw_c']))
                        style['recovered_math'] = True
                    glyph = TextGlyph(text, offset, end, line_index, source_quad, display_quad,
                                      tuple(char["bbox"]), _bounds(display_quad), style)
                    glyphs.append(glyph)
                    self.glyphs.append(glyph)
                    pieces.append(text)
                    offset = end
            if glyphs:
                source_quad = _envelope([g.source_quad for g in glyphs], direction)
                centers = [((g.source_quad[0][0] + g.source_quad[3][0]) / 2,
                            (g.source_quad[0][1] + g.source_quad[3][1]) / 2) for g in glyphs]
                # Most PDF lines advance along dir. RTL extractions can retain
                # logical character order while physical origins run backwards.
                progress = [(b[0] - a[0]) * direction[0] + (b[1] - a[1]) * direction[1]
                            for a, b in zip(centers, centers[1:])]
                reversed_line = sum(1 if d > .01 else -1 if d < -.01 else 0 for d in progress) < 0
                display_quad = _transform(source_quad, self._matrix)
                self._lines.append(_TextLine(line_start, offset, tuple(glyphs), direction,
                                             source_quad, display_quad,
                                             _with_line_start_margin(display_quad, reversed_line), reversed_line))
        self.text = "".join(pieces)
        self.utf16_length = offset
        if block.get("bbox") is not None:
            self.source_bbox = tuple(block["bbox"])
        elif self.glyphs:
            self.source_bbox = _bounds(p for glyph in self.glyphs for p in glyph.source_quad)
        else:
            self.source_bbox = (0., 0., 0., 0.)
        self.bbox = _bounds(_transform(_quad(fitz.Rect(self.source_bbox).quad), self._matrix))
        self.hit_bbox = _bounds([*fitz.Rect(self.bbox).quad,
                                 *(point for line in self._lines for point in line.hit_quad)])
        boundaries = {0, offset}
        for glyph in self.glyphs:
            boundaries.update((glyph.start, glyph.end))
        for line in self._lines:
            boundaries.update((line.start, line.end))
        # A combining mark / variation selector is not an independent caret
        # stop; one PDF glyph containing several codepoints is also indivisible.
        position, previous = 0, ""
        self._python_offsets = [0]
        for char in self.text:
            code = ord(char)
            attaches = (unicodedata.category(char).startswith("M") or char == "\u200d"
                        or previous == "\u200d" or 0xFE00 <= code <= 0xFE0F
                        or 0xE0100 <= code <= 0xE01EF or 0x1F3FB <= code <= 0x1F3FF)
            if attaches and position and previous != "\n":
                boundaries.discard(position)
            position += utf16_length(char)
            self._python_offsets.append(position)
            previous = char
        self.cursor_offsets = tuple(sorted(boundaries))

    @classmethod
    def from_block(cls, block, rotation_matrix=None, block_index=0):
        return cls(block, rotation_matrix, block_index)

    def snap_offset(self, offset, bias="nearest"):
        offset = max(0, min(self.utf16_length, int(offset)))
        index = bisect_left(self.cursor_offsets, offset)
        if index < len(self.cursor_offsets) and self.cursor_offsets[index] == offset:
            return offset
        left, right = self.cursor_offsets[index - 1], self.cursor_offsets[index]
        if bias == "left":
            return left
        if bias == "right":
            return right
        return left if offset - left <= right - offset else right

    def contains(self, point, padding=1.5, *, include_line_starts=True):
        return any(_distance_squared(point, line.quad) <= padding * padding
                   or (include_line_starts and _distance_squared(point, line.hit_quad) == 0.)
                   for line in self._lines)

    def hit_test(self, point):
        if not self._lines:
            return 0
        x, y = _point(point)
        def line_score(item):
            d = _distance_squared(point, item.quad)
            # Neighboring baselines can have intersecting ascender/descender boxes.
            x0, y0 = item.quad[0]
            dx, dy = item.quad[1][0] - x0, item.quad[1][1] - y0
            cx, cy = (x0 + item.quad[2][0]) / 2, (y0 + item.quad[2][1]) / 2
            baseline_distance = abs((x - cx) * dy - (y - cy) * dx) / max(math.hypot(dx, dy), 1e-9)
            return _distance_squared(point, item.hit_quad), d, baseline_distance
        line = min(self._lines, key=line_score)
        ux, uy = _direction((line.quad[1][0] - line.quad[0][0], line.quad[1][1] - line.quad[0][1]))
        def along_center(glyph):
            cx = sum(p[0] for p in glyph.quad) / 4
            cy = sum(p[1] for p in glyph.quad) / 4
            return (x - cx) * ux + (y - cy) * uy
        glyph = min(line.glyphs, key=lambda item: (_distance_squared(point, item.quad), abs(along_center(item))))
        along = along_center(glyph)
        after = along >= 0
        if line.reversed:
            after = not after
        return self.snap_offset(glyph.end if after else glyph.start)

    def caret(self, offset):
        if not self._lines:
            x0, y0, _, y1 = self.bbox
            return ((x0, y0), (x0, y1))
        offset = self.snap_offset(offset)
        line = min(self._lines, key=lambda item: max(item.start - offset, 0, offset - item.end))
        glyph = next((g for g in line.glyphs if g.start >= offset), line.glyphs[-1])
        at_end = offset >= glyph.end
        right_edge = at_end != line.reversed
        return (glyph.quad[1], glyph.quad[3]) if right_edge else (glyph.quad[0], glyph.quad[2])

    def word_range(self, offset):
        if not self.text:
            return (0, 0)
        offset = self.snap_offset(offset)
        index = max(0, min(len(self.text) - 1, bisect_right(self._python_offsets, offset) - 1))
        def kind(char):
            if char.isalnum() or char == "_" or unicodedata.category(char).startswith("M"):
                return "word"
            if char.isspace() and char != "\n":
                return "space"
            return char
        target = kind(self.text[index])
        start, end = index, index + 1
        while start and kind(self.text[start - 1]) == target:
            start -= 1
        while end < len(self.text) and kind(self.text[end]) == target:
            end += 1
        return (self.snap_offset(self._python_offsets[start], "left"),
                self.snap_offset(self._python_offsets[end], "right"))

    def selection(self, start, end):
        start, end = sorted((max(0, min(self.utf16_length, int(start))),
                             max(0, min(self.utf16_length, int(end)))))
        if start == end:
            start = end = self.snap_offset(start)
        else:
            start, end = self.snap_offset(start, "left"), self.snap_offset(end, "right")
        quads, display_quads = [], []
        for line in self._lines:
            chosen = [g.source_quad for g in line.glyphs if g.end > start and g.start < end]
            if chosen:
                quad = _envelope(chosen, line.direction)
                # Zero-width glyphs can carry Unicode without visible ink.
                across = (quad[2][0] - quad[0][0], quad[2][1] - quad[0][1])
                along = (quad[1][0] - quad[0][0], quad[1][1] - quad[0][1])
                if abs(along[0] * across[1] - along[1] * across[0]) > 1e-8:
                    quads.append(quad)
                    display_quads.append(_transform(quad, self._matrix))
        encoded = self.text.encode("utf-16-le", errors="surrogatepass")
        selected = encoded[start * 2:end * 2].decode("utf-16-le", errors="surrogatepass")
        payload = {"source": "pdf", "block_index": self.block_index,
                "text": selected, "paragraph": self.text, "start": start, "end": end,
                "quads": quads, "display_quads": display_quads,
                "rects": [_bounds(q) for q in quads],
                "display_rects": [_bounds(q) for q in display_quads]}
        # Boundaries index displayed UTF-16, including across lines and joined
        # paragraphs. Rebuild only the selected source slice for PDF matching.
        pieces = []
        previous = start
        for lo, hi, source in self._source_corrections:
            if lo >= end:
                break
            if lo >= start:
                pieces.append(encoded[previous * 2:lo * 2].decode("utf-16-le", errors="surrogatepass"))
                pieces.append(source)
                previous = hi
        if pieces:
            pieces.append(encoded[previous * 2:end * 2].decode("utf-16-le", errors="surrogatepass"))
            payload['source_text'] = ''.join(pieces)
        return payload


class PageTextGeometry:
    def __init__(self, rawdict, rotation_matrix=None, page_number=None):
        self.page_number = page_number
        self.paragraphs = []
        self._raw_lines = {}
        for index, block in enumerate(rawdict.get("blocks", [])):
            if block.get("type") != 0:
                continue
            groups = self._columns(block.get("lines", []))
            for lines in groups:
                paragraph = TextParagraph(block if len(groups) == 1 else {'lines': lines},
                                          rotation_matrix, index)
                paragraph.partial_block = len(groups) > 1
                self.paragraphs.append(paragraph)
                self._raw_lines[paragraph] = lines

    @staticmethod
    def _columns(lines):
        """Split side-by-side rows when a clear vertical gutter spans this block."""
        if len(lines) < 2 or any('bbox' not in l or tuple(l.get('dir', (1, 0))) != (1, 0)
                                 for l in lines):
            return [lines]
        ordered = sorted(lines, key=lambda line: line['bbox'][0])
        right = ordered[0]['bbox'][2]
        for index, line in enumerate(ordered[1:], 1):
            left, top, edge, bottom = line['bbox']
            if left - right >= max(4., .65 * (bottom - top)):
                previous = ordered[:index]
                following = ordered[index:]
                if any(min(a['bbox'][3], b['bbox'][3]) - max(a['bbox'][1], b['bbox'][1])
                       > .4 * min(a['bbox'][3] - a['bbox'][1], b['bbox'][3] - b['bbox'][1])
                       for a in previous for b in following):
                    left_column = [part for part in lines if part['bbox'][2] <= right]
                    remaining = [part for part in lines if part['bbox'][0] >= left]
                    return [left_column, *PageTextGeometry._columns(remaining)]
            right = max(right, edge)
        return [lines]

    @classmethod
    def from_page(cls, page):
        # Image data is irrelevant to text hit-testing and can be hundreds of
        # megabytes on lecture slides. Keep all raw text extraction flags.
        flags = fitz.TEXTFLAGS_RAWDICT & ~fitz.TEXT_PRESERVE_IMAGES
        from math_text_recovery import recover_math_text
        raw = page.get_text("rawdict", flags=flags)
        return cls(recover_math_text(page, raw), page.rotation_matrix, page.number)

    @classmethod
    def from_rawdict(cls, rawdict, rotation_matrix=None):
        return cls(rawdict, rotation_matrix)

    def paragraph_at(self, point):
        x, y = _point(point)
        candidates = [p for p in self.paragraphs
                      if p.hit_bbox[0] - 1.5 <= x <= p.hit_bbox[2] + 1.5
                      and p.hit_bbox[1] - 1.5 <= y <= p.hit_bbox[3] + 1.5 and p.contains(point)]
        if not candidates:
            return None
        if len(candidates) == 1:
            return candidates[0]
        def score(paragraph):
            return min((_distance_squared(point, g.quad),
                        (x - (g.bbox[0] + g.bbox[2]) / 2) ** 2
                        + (y - (g.bbox[1] + g.bbox[3]) / 2) ** 2,
                        -paragraph.block_index) for g in paragraph.glyphs)
        return min(candidates, key=score)

    @staticmethod
    def _continuation(upper, lower):
        if not upper._lines or not lower._lines:
            return False
        a, b = upper._lines[-1], lower._lines[0]
        before, after = a.glyphs[-1].style, b.glyphs[0].style
        if (before.get("font") != after.get("font") or lower.text.lstrip().startswith(("•", "●", "▪"))
                or abs(before.get("size", 0) - after.get("size", 0)) > .15 * max(before.get("size", 0), 1)):
            return False
        if any(abs(line.direction[0] - 1) > .01 or abs(line.direction[1]) > .01
               for line in (a, b)):
            return False
        ax, ay, ar, ab = _bounds(a.source_quad)
        bx, by, br, bb = _bounds(b.source_quad)
        h = min(ab - ay, bb - by)
        return (h > 0 and max(ab - ay, bb - by) <= 1.35 * h
                and -.25 * h <= by - ab <= .65 * h
                and abs(ax - bx) <= 1.5 * h
                and min(ar, br) - max(ax, bx) >= .5 * min(ar - ax, br - bx))

    def selection_flow(self, origin, target):
        """Join only unambiguous continuations in the same column, in reading order."""
        chain = [origin]
        seen = {origin}
        for forward in (True, False):
            current = origin
            while True:
                adjacent = [p for p in self.paragraphs if p not in seen and
                            (self._continuation(current, p) if forward else self._continuation(p, current))]
                if len(adjacent) != 1:
                    break
                neighbor = adjacent[0]
                if any((self._continuation(p, neighbor) if forward else self._continuation(neighbor, p))
                       for p in self.paragraphs if p is not current and p is not neighbor):
                    break
                seen.add(neighbor)
                chain.insert(len(chain) if forward else 0, neighbor)
                current = neighbor
        if target not in seen or len(chain) == 1:
            return None
        lines = [line for p in chain for line in self._raw_lines[p]]
        joined = TextParagraph({'lines': lines}, origin._matrix, origin.block_index)
        start = sum(p.utf16_length + 1 for p in chain[:chain.index(origin)])
        return joined, start
