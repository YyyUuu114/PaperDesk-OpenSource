"""Offline Windows OCR adapter. Coordinates returned are PNG pixel coordinates.

Windows' recognizer is intended for ordinary printed text, not mathematical
transcription. Keep the original PDF appearance and review recognized text.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from typing import Callable


class OCRError(RuntimeError):
    pass


_MAX_RESULT_BYTES = 4 * 1024 * 1024
_MEMORY_ERROR = 'OCR 内存或系统资源不足。请关闭占用内存的程序后重试。'


def _memory_failure(detail='', *, exit_code=None, winerror=None):
    if winerror in (8, 14, 1455):
        return True
    if exit_code is not None and (exit_code & 0xffffffff) in (0xc0000017, 0xc000009a, 0xc000012d):
        return True
    detail = detail.casefold()
    return any(marker in detail for marker in (
        'memoryerror', 'out of memory', 'allocate memory', 'not enough memory', '页面文件太小', '内存不足',
    ))


def _script_path() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "ocr_windows.ps1"


def recognize_png(png_path: str | Path, language: str = "", timeout: float | None = 90,
                  *, cancelled: Callable[[], bool] | None = None) -> dict:
    """Recognize one image locally using an installed Windows OCR language.

    The caller should render PDF pages with maximum dimension <= 2400 pixels.
    This function never sends images to a network service. Missing OCR language
    packages are reported without downloading or installing anything.
    """
    if cancelled is not None and cancelled():
        raise OCRError("已取消 Windows OCR。")
    path = Path(png_path).resolve()
    if not path.is_file():
        raise OCRError(f"找不到待识别图片：{path}")
    if os.name != "nt":
        raise OCRError("此离线 OCR 适配器需要 Windows 10/11。")
    powershell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = _script_path()
    if not script.is_file():
        raise OCRError("缺少 OCR 脚本 ocr_windows.ps1，请重新解压完整软件目录。")
    with tempfile.TemporaryDirectory(prefix="paperdesk-ocr-", ignore_cleanup_errors=True) as scratch:
        output = Path(scratch) / "result.json"
        command = [str(powershell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                   "-File", str(script), "-ImagePath", str(path), "-OutputPath", str(output)]
        if language:
            command += ["-Language", language]
        try:
            with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  creationflags=subprocess.CREATE_NO_WINDOW) as process:
                try:
                    deadline = None if timeout is None else time.monotonic() + timeout
                    while True:
                        if cancelled is not None and cancelled():
                            raise OCRError("已取消 Windows OCR。")
                        remaining = None if deadline is None else deadline - time.monotonic()
                        if remaining is not None and remaining <= 0:
                            raise subprocess.TimeoutExpired(command, timeout)
                        wait = remaining
                        if cancelled is not None:
                            wait = .2 if remaining is None else min(.2, remaining)
                        try:
                            _, stderr = process.communicate(timeout=wait)
                            break
                        except subprocess.TimeoutExpired:
                            if cancelled is None:
                                raise
                except BaseException:
                    # Windows' pipe readers may still be active after a timed
                    # communicate, even if the process has already exited.
                    process.kill()
                    process.communicate()
                    raise
        except subprocess.TimeoutExpired as exc:
            raise OCRError("OCR 识别超时，请降低页面分辨率后重试。") from exc
        except MemoryError:
            raise OCRError(_MEMORY_ERROR) from None
        except OSError as exc:
            if _memory_failure(winerror=getattr(exc, 'winerror', None)):
                raise OCRError(_MEMORY_ERROR) from None
            raise OCRError(f"无法启动 Windows OCR：{exc}") from exc
        if process.returncode:
            detail = stderr.decode("utf-8", errors="replace").strip()
            if _memory_failure(detail, exit_code=process.returncode):
                raise OCRError(_MEMORY_ERROR)
            if 'No suitable Windows OCR language is installed' in detail:
                raise OCRError('未找到可用的 Windows OCR 语言。请检查系统是否已安装相应语言的 OCR 功能。')
            message = f'Windows OCR 进程异常退出（退出码 {process.returncode}）。'
            raise OCRError(message + ('\n' + detail[:1400] if detail else ''))
        try:
            with output.open('rb') as stream:
                raw = stream.read(_MAX_RESULT_BYTES + 1)
            if len(raw) > _MAX_RESULT_BYTES:
                raise OCRError('Windows OCR 结果过大。')
            result = json.loads(raw.decode('utf-8-sig'))
            if not isinstance(result, dict) or not isinstance(result.get("lines"), list):
                raise ValueError("lines is not an array")
            # Windows inserts a separator between every recognized Chinese word.
            # Remove only separators bounded by CJK characters/punctuation;
            # preserve English spaces and the raw text for diagnostics/review.
            cjk = r"\u3400-\u9fff\uff00-\uffef\u3000-\u303f"
            for line in result["lines"]:
                if not isinstance(line, dict) or not isinstance(line.get('text'), str):
                    raise ValueError('invalid OCR text')
                rect = line.get('rect')
                if (not isinstance(rect, list) or len(rect) != 4
                        or not all(type(value) in (int, float) and math.isfinite(value) for value in rect)
                        or rect[0] > rect[2] or rect[1] > rect[3]):
                    raise ValueError('invalid OCR coordinates')
                line['raw_text'] = line['text']
                line['text'] = re.sub(fr"(?<=[{cjk}])\s+(?=[{cjk}])", "", line['text'])
            return result
        except FileNotFoundError:
            raise OCRError('Windows OCR 未返回结果文件。') from None
        except OSError:
            raise OCRError('无法读取 Windows OCR 结果文件。') from None
        except MemoryError:
            raise OCRError(_MEMORY_ERROR) from None
        except (ValueError, OverflowError, RecursionError) as exc:
            raise OCRError("Windows OCR 返回了无效结果。") from exc
