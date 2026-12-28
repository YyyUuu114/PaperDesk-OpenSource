"""Compose one translated display page in an isolated PDF process."""
import json
import math
from pathlib import Path
import sys

import pymupdf as fitz


def main():
    from render_worker import _restore_standard_streams
    from parallel_page import compose_translated_page
    _restore_standard_streams()
    request = json.loads(sys.stdin.buffer.read())
    target = Path(request['target'])
    with fitz.open(request['path']) as document:
        if request.get('identity'):
            stat = Path(request['path']).stat()
            if list(request['identity']) != [stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns]:
                return 1
        if document.needs_pass and not document.authenticate(request['password']):
            return 1
        page = document[request['page']]
        width, height = page.rect.width, page.rect.height
        scale = min(request['scale'], math.sqrt(6_000_000 / max(1, width * height)),
                    6000 / max(1, width, height))
        ids, boxes = [], {}
        if request['translations']:
            with fitz.open() as isolated:
                isolated.insert_pdf(document, from_page=page.number, to_page=page.number)
                result = compose_translated_page(isolated.tobytes(), request['segments'],
                                                 request['translations'], scale=scale)
            image, ids, boxes = result.png, result.rendered_ids, result.boxes
        else:
            image = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).tobytes('png')
        (target / 'page.png').write_bytes(image)
        (target / 'layout.json').write_text(json.dumps([width, height, list(ids), boxes]), encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
