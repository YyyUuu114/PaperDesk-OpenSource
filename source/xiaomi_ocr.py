"""Optional Xiaomi-OCR-0 service adapter; does not load or install model weights.

The caller explicitly supplies the service endpoint and invokes recognition.
Only the selected PNG is sent, through the same transport policy as AI chat.
Whole-page model text has no trustworthy character coordinates: it must never
be turned into a searchable PDF layer by inventing bounding rectangles.

Model/task reference: https://huggingface.co/xiaomi-research/Xiaomi-OCR-0
The endpoint must already serve a compatible multimodal model. This adapter
alone is not a local model deployment or the official two-stage layout pipeline.
"""
from __future__ import annotations

import base64
import math
from pathlib import Path
import re
import struct

import pymupdf as fitz

from ai_client import AIError, chat
from ocr import OCRError


DEFAULT_MODEL = 'xiaomi-research/Xiaomi-OCR-0'
MAX_IMAGE_BYTES = 24 * 1024 * 1024
MAX_IMAGE_PIXELS = 16_777_216
MAX_IMAGE_EDGE = 8192
TASKS = {
    'document': (
        'Read the page in order and transcribe its body as Markdown. '
        'Express tables in OTSL and formulas in LaTeX. Exclude headers and footers.',
        'markdown',
    ),
    'text': ('Extract the text in the image.', 'text'),
    'formula': ('Identify the formula in the image and represent it using LATEX format.', 'latex'),
}

# The installed model's chat template and tokenizer define these boundaries.
_ASSISTANT_PREFIX = re.compile(r'\A\s*<\|im_start\|>assistant\r?\n')
_END_TOKENS = ('<|im_end|>', '<|endoftext|>')
_MARKDOWN_TAG = re.compile(r'</?md>')
_PIPE_LINE_START = re.compile(r'\A[ \t]*\|[ \t]*\r?\n')
_PIPE_LINE_END = re.compile(r'(?<=\n)[ \t]*\|[ \t]*(?:\r?\n[ \t]*)?\Z')


def _read_png(path: str | Path) -> tuple[bytes, int, int]:
    try:
        with Path(path).open('rb') as file:
            data = file.read(MAX_IMAGE_BYTES + 1)
    except (OSError, TypeError, ValueError) as error:
        raise OCRError('无法读取待识别的 PNG 图片。') from error
    return _validate_png(data)


def _validate_png(data: bytes) -> tuple[bytes, int, int]:
    if len(data) > MAX_IMAGE_BYTES:
        raise OCRError('待识别图片过大，请降低页面分辨率后重试。')
    if len(data) < 33 or data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR':
        raise OCRError('AI OCR 仅接受有效的 PNG 图片。')
    width, height = struct.unpack('>II', data[16:24])
    if not width or not height or max(width, height) > MAX_IMAGE_EDGE or width * height > MAX_IMAGE_PIXELS:
        raise OCRError('图片像素尺寸超出限制，请降低页面分辨率后重试。')
    try:
        decoded = fitz.Pixmap(data)
        if (decoded.width, decoded.height) != (width, height):
            raise ValueError('Inconsistent PNG dimensions')
    except Exception as error:
        raise OCRError('PNG 图片无法解码，未发送识别请求。') from error
    return data, width, height


def normalize_ocr_text(text: str, *, truncated: bool = False) -> str:
    """Unwrap a Xiaomi OCR result once, preserving the recognized document text."""
    if not isinstance(text, str):
        raise OCRError('AI OCR 服务返回了空结果。')

    text = _ASSISTANT_PREFIX.sub('', text, count=1)
    end = len(text)
    candidate_end = len(text.rstrip())
    while token := next((token for token in _END_TOKENS if text.endswith(token, 0, candidate_end)), ''):
        end = candidate_end - len(token)
        candidate_end = end
        while candidate_end and text[candidate_end - 1].isspace():
            candidate_end -= 1
    text = text[:end]

    start = len(text) - len(text.lstrip())
    end = len(text.rstrip())
    if text.startswith('<md>', start):
        start += len('<md>')
        depth = 1
        for marker in _MARKDOWN_TAG.finditer(text, start, end):
            depth += 1 if marker.group() == '<md>' else -1
            if depth == 0:
                if marker.end() == end:
                    text = _unwrap_markdown_body(text[start:marker.start()])
                break
        else:
            if truncated:
                text = _unwrap_markdown_body(text[start:], truncated=True)

    if not text.strip():
        raise OCRError('AI OCR 服务返回了空结果。')
    return text


def _unwrap_markdown_body(body: str, *, truncated: bool = False) -> str:
    # Drop the tag's opening line or a single inline separator. Keep Markdown
    # indentation, two-space line breaks, and the last newline before </md>.
    body = re.sub(r'\A[ \t]*\r?\n|\A (?=\S)', '', body, count=1)

    # Only standalone pipe lines provide a separate delimiter. Inline pipes
    # can be part of a formula or a Markdown table row.
    pipe_start = _PIPE_LINE_START.match(body)
    pipe_end = _PIPE_LINE_END.search(body)
    if pipe_start and (pipe_end or truncated):
        return body[pipe_start.end():pipe_end.start() if pipe_end else None]
    if not truncated and body.endswith(' ') and not body.endswith(('  ', '\n ', '\t ')):
        body = body[:-1]
    return body


def _result_text(message: dict, *, truncated: bool = False) -> str:
    if not isinstance(message, dict) or message.get('tool_calls') or message.get('refusal'):
        raise OCRError('AI OCR 服务未返回可用的识别文字。')
    content = message.get('content')
    if isinstance(content, list):
        if any(not isinstance(part, dict) or part.get('type') != 'text'
               or not isinstance(part.get('text'), str) for part in content):
            raise OCRError('AI OCR 服务返回了不支持的内容格式。')
        content = ''.join(part['text'] for part in content)
    return normalize_ocr_text(content, truncated=truncated or message.get('status') == 'incomplete')


def recognize_png(png_path: str | Path, *, base_url: str,
                  model: str = DEFAULT_MODEL, api_key: str = '',
                  task: str = 'document', timeout: float = 180) -> dict:
    """Recognize a page/crop via an already configured chat/completions server.

    Endpoint/model/key are independent of the reading assistant's settings.
    ``lines`` is deliberately empty and ``has_coordinates`` is always False,
    even if returned text resembles JSON boxes. Use this result for review,
    copying, or Markdown/LaTeX export, never for positioned text insertion.
    """
    if task not in TASKS:
        raise OCRError('请选择文档、普通文字或公式识别。')
    if not isinstance(base_url, str) or not base_url.strip():
        raise OCRError('请先配置 AI OCR 服务地址。')
    if not isinstance(model, str) or not model.strip():
        raise OCRError('请填写 AI OCR 模型名称。')
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout) or not 1 <= timeout <= 600):
        raise OCRError('OCR 超时应设置为 1 到 600 秒。')
    data, width, height = _read_png(png_path)
    prompt, output_format = TASKS[task]
    messages = [{'role': 'user', 'content': [
        {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(data).decode('ascii')}},
        {'type': 'text', 'text': prompt},
    ]}]
    try:
        message = chat(base_url, api_key, model.strip(), messages, tools=None, timeout=timeout,
                       extra_payload={'temperature': 0, 'max_tokens': 4096,
                                      'chat_template_kwargs': {'enable_thinking': False}})
    except AIError as error:
        detail = str(error)
        if isinstance(api_key, str) and api_key:
            detail = detail.replace(api_key, '[已隐藏]')
        raise OCRError('AI OCR 请求失败：' + detail) from None
    return {
        'provider': 'xiaomi', 'model': model.strip(), 'task': task,
        'text': _result_text(message), 'format': output_format,
        'lines': [], 'has_coordinates': False,
        'image_width': width, 'image_height': height,
    }
