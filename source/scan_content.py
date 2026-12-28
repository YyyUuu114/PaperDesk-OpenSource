"""Page-local scan heuristic using text geometry and displayed image metadata."""
from math import ceil
import unicodedata

import pymupdf as fitz


def image_dominant(page) -> bool:
    """Whether images cover much of the visible sheet and it lacks readable body text."""
    bounds = page.rect * page.derotation_matrix
    if bounds.is_empty:
        return False
    # A fixed grid counts overlapping placements only once and bounds memory even
    # for PDFs exported as hundreds of image tiles. Sample each cell's centre.
    cells = 64
    rows = [0] * cells
    for image in page.get_image_info(hashes=False, xrefs=False):
        box = fitz.Rect(image['bbox']) & bounds
        if box.is_empty:
            continue
        left, right = (ceil((x - bounds.x0) * cells / bounds.width - .5) for x in (box.x0, box.x1))
        top, bottom = (ceil((y - bounds.y0) * cells / bounds.height - .5) for y in (box.y0, box.y1))
        mask = ((1 << (right - left)) - 1) << left
        for row in range(top, bottom):
            rows[row] |= mask
    if sum(row.bit_count() for row in rows) < .40 * cells * cells:
        return False

    body_chars = 0
    total_chars = 0
    for x0, y0, x1, y1, word, *_ in page.get_text('words', clip=bounds):
        # Broken encodings, ornamental rules and replacement characters are
        # poor evidence of a usable OCR layer. Count letters and numbers.
        n = sum(unicodedata.category(c)[0] in 'LN' for c in word)
        total_chars += n
        y = ((y0 + y1) / 2 - bounds.y0) / bounds.height
        if .15 <= y <= .85:
            body_chars += n
        if body_chars >= 8 or total_chars >= 110:
            return False
    return True
