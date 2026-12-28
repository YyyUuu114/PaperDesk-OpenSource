"""Extract Markdown page bodies without interleaving clear prose columns."""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from statistics import median

import pymupdf as fitz


@dataclass(frozen=True)
class _Line:
    text: str
    box: tuple
    block: int
    horizontal: bool
    letters: int

    @property
    def middle(self):
        return (self.box[1] + self.box[3]) / 2


def _blocks(text):
    for index, block in enumerate(text['blocks']):
        lines = []
        for row in block.get('lines', ()):
            value = ''.join(span['text'] for span in row['spans']).strip()
            box = row['bbox']
            if value:
                lines.append(_Line(value, box, index, row['dir'] == (1., 0.),
                                   sum(char.isalpha() for char in value)))
        if lines:
            yield lines


def _prose(line, height):
    return line.horizontal and line.letters >= 14 and line.box[2] - line.box[0] >= 4.5 * height


def _paired_rows(left, right, height):
    """Count distinct rows on each side with a nearby row in the other lane."""
    def rows(lines):
        return sorted({round(line.middle / (height / 2)) for line in lines})

    def hits(values, peers):
        return sum(bisect_left(peers, row - 2) < bisect_right(peers, row + 2) for row in values)

    a, b = rows(left), rows(right)
    return hits(a, b), hits(b, a)


def _gutter(blocks, height):
    lines = [line for block in blocks for line in block if _prose(line, height)]
    edges = sorted({line.box[axis] for line in lines for axis in (0, 2)})
    best = None
    for start, end in zip(edges, edges[1:]):
        if end - start < max(6, height / 2):
            continue
        left = [line for line in lines if line.box[2] <= start]
        right = [line for line in lines if line.box[0] >= end]
        if min(len(left), len(right)) < 4:
            continue
        a, b = _paired_rows(left, right, height)
        if min(a, b) >= 4:
            score = (min(a, b), a + b, end - start)
            if best is None or score > best[0]:
                best = score, (start, end)
    return best[1] if best is not None else None


def _line_key(line):
    return line.box[1], line.box[0], line.block


def _ordered_band(lines, boundary, height):
    left, right = [], []
    for line in lines:
        (left if line.box[2] <= boundary else right).append(line)
    a, b = _paired_rows([line for line in left if _prose(line, height)],
                        [line for line in right if _prose(line, height)], height)
    if min(a, b) >= 2:
        return [sorted(left, key=_line_key), sorted(right, key=_line_key)]
    return [sorted(lines, key=_line_key)]


def _order_columns(blocks, gutter, height):
    start, end = gutter
    boundary = (start + end) / 2
    regular, spanning = [], []
    for block in blocks:
        if any(line.box[0] < boundary < line.box[2]
               or start <= line.box[0] < line.box[2] <= end for line in block):
            spanning.append(sorted(block, key=_line_key))
        else:
            regular.extend(block)

    spanning.sort(key=lambda block: (block[0].middle, *_line_key(block[0])))
    # A wide heading or figure caption separates the prose on either side into
    # bands. Split on line positions, including when the extractor reused the
    # same source block for text above and below the heading.
    breaks = [block[0].middle for block in spanning]
    bands = [[] for _ in range(len(spanning) + 1)]
    for line in regular:
        bands[bisect_right(breaks, line.middle)].append(line)
    for index, band in enumerate(bands):
        yield from _ordered_band(band, boundary, height)
        if index < len(spanning):
            yield spanning[index]


def _body(lines):
    parts = []
    previous = None
    for line in lines:
        if previous is not None:
            if line.block != previous.block:
                parts.append('\n\n')
            elif (line.horizontal and previous.horizontal and line.box[0] >= previous.box[2]
                  and abs(line.middle - previous.middle) <= .3 * min(line.box[3] - line.box[1],
                                                                    previous.box[3] - previous.box[1])):
                parts.append(' ')
            else:
                parts.append('\n')
        parts.append(line.text)
        previous = line
    return ''.join(parts)


def markdown_page_text(page, *, ocr_lines=None):
    """Return a page body, leaving page headings and file output to the caller."""
    if ocr_lines:
        # Pending OCR lines can already combine words from adjacent columns.
        # The recognizer supplies only the whole line box, so keep the reviewed text.
        return '\n'.join(line['text'] for line in ocr_lines)

    text = page.get_textpage(flags=fitz.TEXTFLAGS_TEXT)
    blocks = list(_blocks(page.get_text('dict', textpage=text)))
    heights = [line.box[3] - line.box[1] for block in blocks for line in block
               if line.horizontal and line.box[3] > line.box[1]]
    if heights:
        height = median(heights)
        gutter = _gutter(blocks, height)
        if gutter is not None:
            return '\n\n'.join(_body(group) for group in _order_columns(blocks, gutter, height) if group)
    return page.get_text(sort=True, textpage=text)
