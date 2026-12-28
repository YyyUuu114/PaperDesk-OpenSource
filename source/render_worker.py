"""Sequential PDF raster worker. No Qt GUI objects or shared PyMuPDF documents.

The parent owns this process and its temporary directory. stdout is reserved
for JSON lines; PDF diagnostics go to stderr. Passwords only arrive on stdin.
"""
from __future__ import annotations

from collections import OrderedDict
from contextlib import redirect_stdout
import json
import math
import os
from pathlib import Path
import sys
import time
import uuid

import pymupdf as fitz


class RasterWorker:
    CACHE_LIMIT = 4
    MAX_PIXELS = 32_000_000

    def __init__(self):
        self.doc = None
        self.output_dir = None
        self.generation = None
        self.display_lists = OrderedDict()
        self.hidden_docs = OrderedDict()

    def close(self):
        self.display_lists.clear()
        for document in self.hidden_docs.values():
            document.close()
        self.hidden_docs.clear()
        if self.doc is not None:
            self.doc.close()
            self.doc = None

    def open(self, message):
        self.close()
        candidate = fitz.open(str(message["path"]))
        try:
            if not candidate.is_pdf or not len(candidate):
                raise ValueError("PDF 没有可显示的页面。")
            if candidate.needs_pass and not candidate.authenticate(message.get("password", "")):
                raise ValueError("PDF 密码不正确。")
            output_dir = Path(message["output_dir"]).resolve(strict=True)
            if not output_dir.is_dir():
                raise ValueError("预览缓存目录不可用。")
            self.doc = candidate
            self.output_dir = output_dir
            self.generation = message["generation"]
            return {
                "type": "ready", "generation": self.generation,
                "page_count": len(candidate), "first_rect": list(candidate[0].rect),
                "sections": dict(sorted((p - 1, title) for level, title, p
                                        in candidate.get_toc() if level == 1 and p > 0)),
            }
        except Exception:
            candidate.close()
            self.doc = None
            raise

    def page_info(self, message):
        page = self._page(message["page"])
        return {"rect": list(page.rect), "rotation": page.rotation, "page": page.number}

    def text_profile(self, message):
        # Imported on demand: neither font analysis nor style imports delay Open.
        from text_style import page_text_profile
        return {'page':message['page'], 'profile':page_text_profile(self._page(message['page']))}

    def _page(self, index):
        if self.doc is None:
            raise ValueError("预览文档尚未打开。")
        if not isinstance(index, int) or not 0 <= index < len(self.doc):
            raise ValueError("页面不存在。")
        return self.doc[index]

    @staticmethod
    def _rect(value):
        if len(value) != 4 or any(not math.isfinite(float(v)) for v in value):
            raise ValueError("预览区域无效。")
        rect = fitz.Rect(value)
        if rect.is_empty or rect.is_infinite:
            raise ValueError("预览区域为空。")
        return rect

    def _display_list(self, index, hidden):
        key = (index, tuple(hidden) if hidden is not None else None)
        if key in self.display_lists:
            self.display_lists.move_to_end(key)
            return self.display_lists[key]
        page = self._page(index)
        if hidden is not None:
            rect = self._rect(hidden)
            bounds = page.rect * page.derotation_matrix
            if not bounds.contains(rect):
                raise ValueError("编辑区域超出页面。")
            preview = fitz.open()
            try:
                preview.insert_pdf(self.doc, from_page=index, to_page=index)
                page = preview[0]
                rotation = page.rotation
                page.set_rotation(0)
                page.add_redact_annot(rect, fill=False, cross_out=False)
                page.apply_redactions(images=0, graphics=0, text=0)
                page.set_rotation(rotation)
                display = page.get_displaylist(annots=True)
            except Exception:
                preview.close()
                raise
            self.hidden_docs[key] = preview
        else:
            display = page.get_displaylist(annots=True)
        self.display_lists[key] = display
        while len(self.display_lists) > self.CACHE_LIMIT:
            expired, _ = self.display_lists.popitem(last=False)
            document = self.hidden_docs.pop(expired, None)
            if document is not None:
                document.close()
        return display

    def render(self, message):
        start = time.perf_counter()
        index = message["page"]
        page = self._page(index)
        scale = float(message["scale"])
        if not math.isfinite(scale) or not 0 < scale <= 64:
            raise ValueError("预览缩放比例无效。")
        clip = page.rect if message.get("clip") is None else self._rect(message["clip"]) & page.rect
        if clip.is_empty or clip.is_infinite:
            raise ValueError("预览区域为空。")
        if (math.ceil(clip.width * scale) + 2) * (math.ceil(clip.height * scale) + 2) > self.MAX_PIXELS:
            raise ValueError("预览分辨率过大，请缩小视图。")
        display = self._display_list(index, message.get("hide_rect"))
        pixmap = display.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip,
                                   colorspace=fitz.csRGB, alpha=False)
        output = self.output_dir / (uuid.uuid4().hex + ".rgb")
        try:
            with output.open("wb") as stream:
                stream.write(pixmap.samples_mv)
        except Exception:
            output.unlink(missing_ok=True)
            raise
        return {
            "path": str(output), "width": pixmap.width, "height": pixmap.height,
            "stride": pixmap.stride, "x": pixmap.x, "y": pixmap.y, "alpha": False,
            "page": index, "scale": scale, "elapsed": time.perf_counter() - start,
        }


def _restore_standard_streams():
    """PyInstaller --windowed sets streams to None despite inherited pipes.

    QProcess supplies real Windows standard handles. Wrap those handles in CRT
    file descriptors without allocating a console or opening any visible window.
    """
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes
    import msvcrt

    get_handle = ctypes.WinDLL("kernel32", use_last_error=True).GetStdHandle
    get_handle.argtypes = [wintypes.DWORD]
    get_handle.restype = wintypes.HANDLE
    for name, identifier, mode, flags in (
        ("stdin", -10, "r", os.O_RDONLY),
        ("stdout", -11, "w", os.O_WRONLY),
        ("stderr", -12, "w", os.O_WRONLY),
    ):
        if getattr(sys, name) is not None:
            continue
        handle = get_handle(identifier & 0xFFFFFFFF)
        if handle in (None, 0, ctypes.c_void_p(-1).value):
            if name == "stderr":
                setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
            continue
        descriptor = msvcrt.open_osfhandle(handle, flags | os.O_BINARY)
        setattr(sys, name, os.fdopen(descriptor, mode, buffering=1, encoding="utf-8", newline="\n"))


def main():
    """Run until stdin closes; safe to call before creating QApplication."""
    _restore_standard_streams()
    fitz.TOOLS.mupdf_display_errors(False)
    fitz.TOOLS.mupdf_display_warnings(False)
    protocol = sys.stdout
    incoming = sys.stdin
    if protocol is None or incoming is None:
        return 2
    worker = RasterWorker()
    try:
        for line in incoming:
            message = {}
            try:
                message = json.loads(line)
                operation = message.get("op")
                if operation == "shutdown":
                    break
                with redirect_stdout(sys.stderr):
                    if operation in ("open", "set_snapshot"):
                        result = worker.open(message)
                    elif operation == "render":
                        result = worker.render(message)
                    elif operation == "page_info":
                        result = worker.page_info(message)
                    elif operation == "text_profile":
                        result = worker.text_profile(message)
                    else:
                        raise ValueError("未知预览操作。")
                result.setdefault("type", "result")
                result.update(job_id=message.get("job_id"), generation=worker.generation, epoch=message.get('epoch'))
            except Exception as error:
                # Never include the request or password in diagnostics.
                result = {"type": "error", "error": str(error),
                          "job_id": message.get("job_id"),
                          "generation": message.get("generation", worker.generation), 'epoch':message.get('epoch')}
            protocol.write(json.dumps(result, ensure_ascii=True, allow_nan=False) + "\n")
            protocol.flush()
    finally:
        worker.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
