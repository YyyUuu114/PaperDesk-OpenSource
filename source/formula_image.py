"""Clipboard image validation and local formula OCR output cleanup."""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter, QPixmap

from formula_render import MAX_SOURCE
from xiaomi_ocr import MAX_IMAGE_EDGE, MAX_IMAGE_PIXELS, normalize_ocr_text


def has_office_formula(mime):
    for name in mime.formats():
        name = name.lower()
        if (name in {'application/mathml+xml', 'application/mathml-presentation+xml'}
                or 'value="mathml"' in name or 'value="mathml presentation"' in name):
            return True
    return False


def clipboard_image(mime):
    image = mime.imageData()
    if not isinstance(image, (QImage, QPixmap)) or image.isNull():
        raise ValueError('剪贴板图片为空。')
    width, height = image.width(), image.height()
    if max(width, height) > MAX_IMAGE_EDGE or width * height > MAX_IMAGE_PIXELS:
        raise ValueError('剪贴板图片过大，请裁剪公式区域后再粘贴。')
    return image.toImage() if isinstance(image, QPixmap) else QImage(image)


def opaque_formula_image(image):
    """Composite on white and reject a uniform image before invoking OCR."""
    opaque = QImage(image.size(), QImage.Format.Format_RGB32)
    if opaque.isNull():
        raise ValueError('无法分配图片内存，请裁剪公式区域后重试。')
    opaque.fill(Qt.GlobalColor.white)
    with QPainter(opaque) as painter:
        painter.drawImage(opaque.rect(), image)
    pixels = opaque.constBits()
    stride = opaque.bytesPerLine()
    uniform_row = bytes(pixels[:4]) * opaque.width()
    if all(bytes(pixels[offset:offset + stride]) == uniform_row
           for offset in range(0, len(pixels), stride)):
        raise ValueError('图片没有可识别的内容。')
    return opaque


_FENCE = re.compile(r'```(?:latex|tex|math)?[ \t]*\r?\n(.*?)\r?\n```', re.IGNORECASE | re.DOTALL)


def formula_ocr_latex(result):
    if not isinstance(result, dict):
        raise ValueError('未识别到可用公式。')
    if result.get('truncated'):
        raise ValueError('识别结果不完整，请裁剪公式区域后重试。')
    text = normalize_ocr_text(result.get('text')).strip()
    if len(text) > MAX_SOURCE or '\x00' in text:
        raise ValueError('识别结果无效或过长。')
    for _ in range(8):
        if not text:
            break
        fence = _FENCE.fullmatch(text)
        if fence:
            text = fence[1].strip()
            continue
        if text.startswith('<md>'):
            unwrapped = normalize_ocr_text(text).strip()
            if unwrapped != text:
                text = unwrapped
                continue
        for left, right in (('$$', '$$'), (r'\[', r'\]'), (r'\(', r'\)'), ('$', '$')):
            if (text.startswith(left) and text.endswith(right)
                    and len(text) >= len(left) + len(right)):
                text = text[len(left):-len(right)].strip()
                break
        else:
            return text
    raise ValueError('未识别到可用公式。')
