"""Render OCR crops from canvas coordinates in PDF points."""
from __future__ import annotations

import math
from pathlib import Path

import pymupdf as fitz


MIN_REGION_POINTS = 3
MAX_REGION_IMAGE_EDGE = 3000


def validate_ocr_region(page: fitz.Page, display_rect) -> fitz.Rect:
    """Normalize the selection and clip it to the displayed page."""
    try:
        x0, y0, x1, y1 = display_rect
        coordinates = (x0, y0, x1, y1)
        if not all(math.isfinite(value) for value in coordinates):
            raise ValueError
        region = fitz.Rect(*coordinates)
    except (TypeError, ValueError, OverflowError):
        raise ValueError('OCR 选区坐标无效。') from None
    clip = region.normalize() & page.rect
    if clip.is_empty:
        raise ValueError('OCR 选区不在当前页面内。')
    if min(clip.width, clip.height) < MIN_REGION_POINTS:
        raise ValueError('OCR 选区太小，请扩大选框。')
    return clip


def render_region_png(page: fitz.Page, display_rect, *, image_edge: int = 1800) -> bytes:
    """Return a bounded RGB crop with the same orientation as the preview."""
    if type(image_edge) is not int or not 2 <= image_edge <= MAX_REGION_IMAGE_EDGE:
        raise ValueError(f'OCR 图像长边需在 2 到 {MAX_REGION_IMAGE_EDGE} 像素之间。')
    clip = validate_ocr_region(page, display_rect)
    # PDF clips round both edges out to device pixels. Reserve a pixel for
    # that rounding so the requested edge also caps the pixel area.
    scale = min(2.5, (image_edge - 1) / max(clip.width, clip.height))
    matrix = fitz.Matrix(scale, scale)
    bounds = (clip * matrix).irect
    if bounds.is_empty or max(bounds.width, bounds.height) > image_edge:
        raise ValueError('OCR 选区无法在当前分辨率下生成图像。')
    # PyMuPDF's clip is already in rotated page coordinates, like the canvas.
    pixmap = page.get_pixmap(matrix=matrix, clip=clip, colorspace=fitz.csRGB, alpha=False)
    return pixmap.tobytes('png')


def _open_snapshot(snapshot):
    if isinstance(snapshot, Path):
        return fitz.open(filename=snapshot, filetype='pdf')
    return fitz.open(stream=snapshot, filetype='pdf')


def prepare_region_png(snapshot: bytes | Path, display_rect, *, image_edge: int) -> bytes:
    """Render an immutable, single-page snapshot on the owning OCR worker."""
    with _open_snapshot(snapshot) as document:
        if len(document) != 1:
            raise ValueError('请重新选择识别区域。')
        return render_region_png(document[0], display_rect, image_edge=image_edge)


def prepare_formula_png(*, image=None, snapshot=None, rect=None, image_edge: int) -> bytes:
    """Encode a detached clipboard image or crop an immutable PDF snapshot.

    ``rect`` is in unrotated PDF points, matching the existing formula target.
    """
    if image is None:
        with _open_snapshot(snapshot) as document:
            if len(document) != 1:
                raise ValueError('请重新选择公式。')
            page = document[0]
            clip = fitz.Rect(rect) * page.rotation_matrix
            return render_region_png(page, clip, image_edge=image_edge)
    from PySide6.QtCore import QBuffer, QIODevice, Qt
    from formula_image import opaque_formula_image

    if image.isNull():
        raise ValueError('剪贴板图片为空。')
    if max(image.width(), image.height()) > image_edge:
        image = image.scaled(image_edge, image_edge, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    image = opaque_formula_image(image)
    buffer = QBuffer()
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly) or not image.save(buffer, 'PNG'):
        raise ValueError('无法准备剪贴板图片。')
    return bytes(buffer.data())
