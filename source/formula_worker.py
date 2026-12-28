"""One render per process: malformed input cannot hang the editor."""
import base64
from contextlib import redirect_stdout
import json
import sys


def main():
    from render_worker import _restore_standard_streams
    _restore_standard_streams()
    if sys.stdin is None or sys.stdout is None:
        return 2
    output = sys.stdout
    try:
        line = sys.stdin.buffer.readline(180_001)
        if len(line) > 180_000:
            raise ValueError('公式输入过长。')
        draft = json.loads(line)
        with redirect_stdout(sys.stderr):
            from formula_render import render_formula
            result = render_formula(draft)
        payload = {'source': result.source, 'width': result.width, 'height': result.height,
                   'svg': base64.b64encode(result.svg_bytes).decode('ascii'),
                   'pdf': base64.b64encode(result.pdf_bytes).decode('ascii')}
    except Exception as error:
        payload = {'error': str(error)[:400] or '公式无法渲染。'}
    output.write(json.dumps(payload, ensure_ascii=True) + '\n')
    output.flush()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
