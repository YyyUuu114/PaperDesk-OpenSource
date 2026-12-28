"""One-shot cloud OCR process. Prepare a local PNG, then wait for a spend grant."""
from __future__ import annotations

import base64
from contextlib import redirect_stdout
import math
from pathlib import Path
import re
import sys
import time

from ai_client import AIError
from ai_ocr import model_details, request_cloud_ocr, request_prompt
from ai_worker import _read, _write
from credential_store import MissingAPIKeyError
from xiaomi_ocr import MAX_IMAGE_EDGE, MAX_IMAGE_PIXELS, _read_png, _validate_png


PLAN_KEYS = frozenset({'model', 'url', 'task', 'input'})
# Keeps the inline body below the shared HTTP transport's 24 MiB cap.
MAX_CLOUD_PNG = 16 * 1024 * 1024
MAX_PDF_SNAPSHOT = 512 * 1024 * 1024
_VALIDATION_CHALLENGE = re.compile(r'[0-9]{6}\Z')


def _validation_image(spec):
    """Draw only the local challenge. Validation cannot accept a file path."""
    import pymupdf as fitz

    if not isinstance(spec, dict) or set(spec) != {'kind', 'challenge'} or spec['kind'] != 'validation':
        raise ValueError('Invalid OCR validation input')
    challenge = spec['challenge']
    if not isinstance(challenge, str) or not _VALIDATION_CHALLENGE.fullmatch(challenge):
        raise ValueError('Invalid OCR validation challenge')
    with fitz.open() as doc:
        page = doc.new_page(width=240, height=96)
        page.insert_text((40, 64), challenge, fontname='cobo', fontsize=44, color=(0, 0, 0))
        return page.get_pixmap(colorspace=fitz.csRGB, alpha=False).tobytes('png')


def _prepare_image(spec, task):
    if task == 'validation':
        return _validation_image(spec)
    from ocr_region import MAX_REGION_IMAGE_EDGE, prepare_formula_png, prepare_region_png

    if not isinstance(spec, dict) or not isinstance(spec.get('path'), str):
        raise ValueError('Invalid OCR input')
    path = Path(spec['path'])
    if not path.is_absolute() or not path.is_file():
        raise ValueError('Invalid OCR file')
    size = path.stat().st_size
    kind = spec.get('kind')
    if kind == 'png' and set(spec) == {'kind', 'path'} and 0 < size <= MAX_CLOUD_PNG:
        return _read_png(path)[0]
    edge = spec.get('edge')
    if type(edge) is not int or not 960 <= edge <= MAX_REGION_IMAGE_EDGE:
        raise ValueError('Invalid OCR image edge')
    if (kind, task) in (('region', 'document'), ('formula-pdf', 'formula')):
        rect = spec.get('rect')
        if (set(spec) != {'kind', 'path', 'rect', 'edge'} or not 5 <= size <= MAX_PDF_SNAPSHOT
                or not isinstance(rect, list) or len(rect) != 4
                or any(type(n) not in (int, float) or not -1e7 <= n <= 1e7 for n in rect)):
            raise ValueError('Invalid OCR PDF crop')
        if kind == 'region':
            png = prepare_region_png(path, rect, image_edge=edge)
        else:
            png = prepare_formula_png(snapshot=path, rect=rect, image_edge=edge)
    elif kind == 'clipboard' and task == 'formula':
        from PySide6.QtGui import QImage

        w, h, stride = spec.get('width'), spec.get('height'), spec.get('stride')
        if (set(spec) != {'kind', 'path', 'edge', 'width', 'height', 'stride', 'format'}
                or any(type(n) is not int for n in (w, h, stride))
                or min(w, h) < 1 or max(w, h) > MAX_IMAGE_EDGE or w*h > MAX_IMAGE_PIXELS
                or spec['format'] != 'argb32' or stride != 4*w or size != stride*h):
            raise ValueError('Invalid OCR clipboard image')
        with path.open('rb') as file:
            raw = file.read(size + 1)
        if len(raw) != size:
            raise ValueError('OCR clipboard image changed')
        image = QImage(raw, w, h, stride, QImage.Format.Format_ARGB32)
        png = prepare_formula_png(image=image, image_edge=edge)
    else:
        raise ValueError('Invalid OCR input type')
    if len(png) > MAX_CLOUD_PNG:
        raise ValueError('OCR PNG too large')
    return _validate_png(png)[0]


def run(incoming, outgoing, *, credential_runner=None, post=None):
    request_id = 0
    entered_network = False
    try:
        request = _read(incoming)
        request_id = request['request_id']
        if type(request_id) is not int or request_id < 1 or request['type'] != 'prepare':
            raise ValueError('Invalid OCR prepare frame')
        plan = request['plan']
        if not isinstance(plan, dict) or set(plan) != PLAN_KEYS:
            raise ValueError('Invalid OCR plan')
        model, task = plan['model'], plan['task']
        _, url, _ = model_details(model)
        if plan['url'] != url:
            raise ValueError('OCR requires a matching official endpoint')
        request_prompt(task)
        png = _prepare_image(plan['input'], task)
        if len(png) > MAX_CLOUD_PNG:
            raise ValueError('OCR image too large')
        image = 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
        del png
        # The UI never receives image contents. After this frame the original
        # temporary image can be cleaned up; no file is held during networking.
        _write(outgoing, request_id, 'prepared')
        grant = _read(incoming)
        if grant.get('type') != 'grant' or grant.get('request_id') != request_id:
            raise ValueError('Missing OCR spend grant')
        timeout = grant['timeout_seconds']
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 120:
            raise ValueError('Invalid OCR timeout')
        if credential_runner is None:
            from api_credentials import with_saved_api_key
            credential_runner = with_saved_api_key

        def send(key):
            nonlocal entered_network
            started = time.time()
            entered_network = True
            result = request_cloud_ocr(model, task, image, key, timeout, post=post)
            if task == 'validation' and 'text' in result:
                # Do not expose the challenge or provider-produced output in
                # settings. A wrong answer still retains any reported usage.
                if result.pop('text').strip() == plan['input']['challenge']:
                    result['text'] = 'ok'
                else:
                    result['ocr_error'] = 'mismatch'
            return {**result, 'started_at': started, 'finished_at': time.time()}

        result = credential_runner(url, send)
        _write(outgoing, request_id, 'result', result=result)
        return 0
    except Exception as error:
        unknown = error.usage_unknown if isinstance(error, AIError) else entered_network
        try:
            error_code = ('missing_api_key' if not entered_network
                          and isinstance(error, MissingAPIKeyError) else '')
            _write(outgoing, request_id, 'error', usage_unknown=bool(unknown), error_code=error_code)
        except (OSError, ValueError):
            pass
        return 1


def main():
    from render_worker import _restore_standard_streams
    _restore_standard_streams()
    if sys.stdin is None or sys.stdout is None:
        return 2
    incoming, outgoing = sys.stdin.buffer, sys.stdout.buffer
    with redirect_stdout(sys.stderr):
        return run(incoming, outgoing)


if __name__ == '__main__':
    raise SystemExit(main())
