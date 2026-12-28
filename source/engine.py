"""Loss-minimizing PDF operations. Coordinates are unrotated PDF points."""
from __future__ import annotations

from contextlib import contextmanager
from collections import Counter, OrderedDict
from copy import deepcopy
from functools import wraps
from itertools import count
import errno
import hashlib
import html
import math
import os
import re
from pathlib import Path
import tempfile
from typing import Callable

import pymupdf as fitz
import pdf_objects as objects
import image_placements
import text_style as styling
from text_geometry import _distance_squared


class SavePathError(ValueError):
    """The chosen destination failed; the live document can be saved elsewhere."""


class PdfAccessError(ValueError):
    """Opening requires a valid password or permission for the requested mode."""


def _requires_write(method):
    @wraps(method)
    def checked(self, *args, **kwargs):
        if self.read_only:
            raise ValueError("当前 PDF 以只读方式打开。")
        return method(self, *args, **kwargs)
    return checked


class FormulaSeparationError(ValueError):
    """The attempted replacement was rolled back; its source must be preserved."""


class _SaveAccessError(PermissionError, SavePathError):
    """Keep compatibility with callers handling Windows sharing / ACL failures."""


@contextmanager
def _destination_io():
    """Classify destination I/O only. PDF serialization and validation stay distinct."""
    try:
        yield
    except PermissionError as exc:
        raise _SaveAccessError("无法写入此位置。请检查文件占用和写入权限，或选择其他位置。") from exc
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError) as exc:
        raise SavePathError("保存位置已移动或不可用，请选择其他位置。") from exc
    except FileExistsError as exc:
        raise SavePathError("目标文件已被其他程序创建，请另存为新文件。") from exc
    except OSError as exc:
        if exc.errno in (errno.ENOSPC, errno.EROFS, errno.ENAMETOOLONG):
            raise SavePathError(f"无法写入此位置，请选择其他位置。{exc}") from exc
        raise


class PDFEngine:
    HISTORY_LIMIT = 20
    HISTORY_BYTES = 128 * 1024 * 1024
    _visual_ids = count(1)

    def __init__(self):
        self.doc = None
        self._read_only = False
        self.path = ""
        self.source_path = ""
        self.dirty = False
        self._undo = []
        self._redo = []
        self._password = ""
        self._permissions = -1
        self._source_fingerprint = None
        self._fonts = None
        self.revision = 0
        self._visual_revision = None
        self._text_profiles = OrderedDict()

    @property
    def read_only(self):
        return self._read_only

    @property
    def visual_revision(self):
        """Process-local preview identity; undo/redo can revisit the same content."""
        return self._visual_revision

    @property
    def page_count(self):
        return len(self.doc) if self.doc is not None else 0

    @property
    def can_undo(self):
        return bool(self._undo)

    @property
    def can_redo(self):
        return bool(self._redo)

    def _require(self):
        if self.doc is None:
            raise ValueError("请先打开 PDF。")

    def _install(self, doc, *, visual_revision=None, read_only=False):
        old = self.doc
        self.doc = doc
        self._read_only = read_only
        self._text_profiles.clear()
        self.revision += 1
        self._visual_revision = next(self._visual_ids) if visual_revision is None else visual_revision
        if old is not None:
            old.close()

    @staticmethod
    def _stat_identity(stat):
        return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns

    @classmethod
    def _read_source(cls, path):
        # Memory-backed documents do not retain a Windows file handle. Saving
        # can therefore replace the source without replacing the live Document
        # object (or invalidating page geometry and undo/redo state).
        with path.open("rb") as stream:
            before = cls._stat_identity(os.fstat(stream.fileno()))
            data = stream.read()
            after = cls._stat_identity(os.fstat(stream.fileno()))
        if before != after or after != cls._stat_identity(path.stat()) or len(data) != after[2]:
            raise ValueError("PDF 在读取时被其他程序修改，请重新打开。")
        return data, (*after, hashlib.sha256(data).digest())

    @classmethod
    def _fingerprint(cls, path, changed_error=ValueError):
        try:
            with path.open("rb") as stream:
                before = cls._stat_identity(os.fstat(stream.fileno()))
                digest = hashlib.sha256()
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                after = cls._stat_identity(os.fstat(stream.fileno()))
            if before != after or after != cls._stat_identity(path.stat()):
                raise changed_error("PDF 正被其他程序修改，请稍后重试。")
            return (*after, digest.digest())
        except FileNotFoundError:
            return None

    def _target_fingerprint(self, path):
        with _destination_io():
            return self._fingerprint(path, changed_error=SavePathError)

    @staticmethod
    def _same_path(first, second):
        if not first or not second:
            return False
        if os.path.normcase(str(Path(first).resolve())) == os.path.normcase(str(Path(second).resolve())):
            return True
        try:
            return os.path.samefile(first, second)
        except OSError:
            return False

    def verify_source_unchanged(self):
        """Raise before overwriting a source changed/deleted by another app."""
        if self.source_path:
            current = self._target_fingerprint(Path(self.source_path))
            if current is None:
                raise SavePathError("在原位置找不到 PDF，文件可能已移动或删除。")
            if current != self._source_fingerprint:
                raise SavePathError("原 PDF 已被其他程序修改。已保留磁盘上的版本。")
        return True

    @staticmethod
    def _encrypted(document):
        # An owner-protected PDF with an empty user password is auto-opened by
        # MuPDF, so needs_pass alone does not describe its encryption/rights.
        # Do not call needs_pass on an already authenticated live document:
        # MuPDF may retry the empty password after a full save and invalidate
        # its in-memory encryption key. Metadata is present after authentication.
        metadata = document.metadata
        return bool(metadata.get("encryption")) if metadata is not None else bool(document.needs_pass)

    @classmethod
    def authenticate_access(cls, document, password, *, read_only=False):
        encrypted = cls._encrypted(document)
        if encrypted:
            authentication = document.authenticate(password)
            if not authentication:
                raise PdfAccessError("PDF 需要密码，或输入的密码不正确。")
            if not read_only and not (authentication & 4 or document.permissions & fitz.PDF_PERM_MODIFY):
                raise PdfAccessError("此 PDF 未授权修改，请使用具有编辑权限的密码打开。")
        return encrypted

    def open(self, path, password="", *, read_only=False):
        source = Path(path).resolve()
        data, fingerprint = self._read_source(source)
        candidate = fitz.open(stream=data, filetype="pdf")
        try:
            if not candidate.is_pdf:
                raise ValueError("请选择 PDF 文件。")
            encrypted = self.authenticate_access(candidate, password, read_only=read_only)
            if len(candidate) == 0:
                raise ValueError("PDF 没有可显示的页面。")
        except Exception:
            candidate.close()
            raise
        self._install(candidate, read_only=read_only)
        self.path = self.source_path = str(source)
        self._source_fingerprint = fingerprint
        self._password = password if encrypted else ""
        self._permissions = candidate.permissions
        self.dirty = False
        self._undo.clear()
        self._redo.clear()

    def new(self):
        doc = fitz.open()
        doc.new_page()
        self._install(doc)
        self.path = self.source_path = ""
        self._password = ""
        self._permissions = -1
        self._source_fingerprint = None
        self.dirty = True
        self._undo.clear()
        self._redo.clear()

    def restore_recovery(self, pdf_bytes, password=""):
        """Open a recovery snapshot in memory; Save must ask for a new path.

        Never bind recovered contents to the recorded original pathname: it may
        have changed while PaperDesk was stopped. Passwords remain memory-only.
        """
        if not isinstance(pdf_bytes, bytes):
            raise ValueError('恢复快照无效。')
        candidate = fitz.open(stream=pdf_bytes, filetype='pdf')
        try:
            encrypted = self._encrypted(candidate)
            authentication = candidate.authenticate(password) if encrypted else 0
            if encrypted and not authentication:
                raise ValueError('恢复加密 PDF 需要重新输入文档密码。')
            if not candidate.is_pdf or len(candidate) == 0:
                raise ValueError('恢复快照没有有效 PDF 页面。')
            if encrypted and not (authentication & 4) and not (candidate.permissions & fitz.PDF_PERM_MODIFY):
                raise ValueError('恢复的 PDF 未授权修改，请使用具有编辑权限的密码。')
        except Exception:
            candidate.close()
            raise
        self._install(candidate)
        self.path = self.source_path = ''
        self._source_fingerprint = None
        self._password = password if encrypted else ''
        self._permissions = candidate.permissions
        self.dirty = True
        self._undo.clear()
        self._redo.clear()

    def _snapshot(self):
        self._require()
        return (self.doc.tobytes(encryption=fitz.PDF_ENCRYPT_KEEP), self.dirty, self.visual_revision)

    def _restore(self, snapshot):
        data, dirty, visual_revision = snapshot
        restored = fitz.open(stream=data, filetype="pdf")
        if self._encrypted(restored) and not restored.authenticate(self._password):
            restored.close()
            raise ValueError("无法恢复加密 PDF 的编辑历史。")
        self._install(restored, visual_revision=visual_revision)
        self.dirty = dirty

    def _trim(self, stack):
        while len(stack) > self.HISTORY_LIMIT or (len(stack) > 1 and sum(len(s[0]) for s in stack) > self.HISTORY_BYTES):
            stack.pop(0)

    @_requires_write
    def mutate(self, callback: Callable):
        before = self._snapshot()
        try:
            result = callback()
        except Exception:
            self._restore(before)
            raise
        self._undo.append(before)
        self._trim(self._undo)
        self._redo.clear()
        self.dirty = True
        self.revision += 1
        self._visual_revision = next(self._visual_ids)
        self._text_profiles.clear()
        return result

    @_requires_write
    def undo(self):
        if not self._undo:
            return False
        self._redo.append(self._snapshot())
        self._trim(self._redo)
        self._restore(self._undo.pop())
        # A history state's old dirty flag predates any later Save. Conservatively
        # ask to save after navigation so undoing a saved edit cannot be lost.
        self.dirty = True
        return True

    @_requires_write
    def redo(self):
        if not self._redo:
            return False
        self._undo.append(self._snapshot())
        self._trim(self._undo)
        self._restore(self._redo.pop())
        self.dirty = True
        return True

    def render(self, index, scale=1.5, clip=None):
        self._require()
        return self.doc[index].get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip,
                                         alpha=False, colorspace=fitz.csRGB)

    def _check_output(self, path):
        if not path:
            raise ValueError("请先选择 PDF 保存位置。")
        with _destination_io():
            target = Path(path).resolve()
        if target.suffix.lower() != ".pdf":
            raise ValueError("输出文件必须使用 .pdf 扩展名。")
        return target

    def _check_copy_output(self, path):
        target = self._check_output(path)
        if self._same_path(target, self.source_path):
            raise SavePathError("保存副本或导出页面需要使用另一个文件名。")
        return target

    def _atomic_save_stage(self, stage, temporary, target):
        """Subprocess fault-injection seam; normal saves do no extra work."""

    def _write_atomic(self, document, path, expected):
        target = self._check_output(path)
        if not target.parent.is_dir():
            raise SavePathError("输出文件夹不存在。")
        if self._target_fingerprint(target) != expected:
            raise SavePathError("目标 PDF 已被其他程序修改，请另存为新文件。")
        # Collect unused objects, but do not renumber / merge xrefs: the live
        # scene may still refer to a selected annotation or image after saving.
        kwargs = dict(garbage=1, deflate=True, encryption=fitz.PDF_ENCRYPT_KEEP)
        with _destination_io():
            fd, temporary = tempfile.mkstemp(prefix=".paperdesk-", suffix=".pdf", dir=target.parent)
        os.close(fd)
        try:
            self._atomic_save_stage('temporary_created', temporary, target)
            document.save(temporary, **kwargs)
            self._atomic_save_stage('written', temporary, target)
            with _destination_io(), open(temporary, "r+b") as stream:
                stream.flush()
                os.fsync(stream.fileno())
            self._atomic_save_stage('flushed', temporary, target)
            with fitz.open(temporary) as check:
                if self._encrypted(check) and not check.authenticate(self._password):
                    raise ValueError("保存后的 PDF 密码验证失败，原文件未修改。")
                if (len(check) != len(document) or self._encrypted(check) != self._encrypted(document)
                        or check.permissions != document.permissions):
                    raise ValueError("保存验证失败，原文件未修改。")
            self._atomic_save_stage('validated', temporary, target)
            fingerprint = self._fingerprint(Path(temporary))
            if fingerprint is None:
                raise ValueError("保存验证失败，临时文件已丢失。")
            # Recheck immediately before the atomic replacement: writing a
            # large PDF may take long enough for another application to save.
            self._atomic_save_stage('before_replace', temporary, target)
            if self._target_fingerprint(target) != expected:
                raise SavePathError("目标 PDF 在保存期间被其他程序修改，请另存为新文件。")
            with _destination_io():
                if expected is not None:
                    os.replace(temporary, target)
                elif os.name == "nt":
                    # Windows rename fails atomically if another writer won.
                    os.rename(temporary, target)
                else:
                    os.link(temporary, target)
            self._atomic_save_stage('replaced', temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return str(target), fingerprint

    @_requires_write
    def save(self, path=None):
        """Save or Save As; only a committed atomic replacement changes state."""
        self._require()
        target = self._check_output(self.path if path is None else path)
        current = self._same_path(target, self.source_path)
        if current:
            self.verify_source_unchanged()
            if not self.dirty:
                return self.path
            expected = self._source_fingerprint
        else:
            expected = self._target_fingerprint(target)
        saved, fingerprint = self._write_atomic(self.doc, target, expected)
        self.path = self.source_path = saved
        self._source_fingerprint = fingerprint
        self.dirty = False
        return saved

    @_requires_write
    def save_copy(self, path):
        """Write a separate PDF without changing the current document state."""
        self._require()
        target = self._check_copy_output(path)
        saved, _ = self._write_atomic(self.doc, target, self._target_fingerprint(target))
        return saved

    @staticmethod
    def _clean_toc(toc):
        result = []
        previous = 0
        for entry in toc:
            level, title, page = entry[:3]
            level = max(1, min(level, previous + 1))
            result.append([level, title, page])
            previous = level
        return result

    @_requires_write
    def reorder(self, order):
        self._require()
        if sorted(order) != list(range(self.page_count)):
            raise ValueError("页面排序必须包含每一页，且不能重复。")
        if order == list(range(self.page_count)):
            return
        toc = self.doc.get_toc()
        inverse = {old: new for new, old in enumerate(order)}
        def edit():
            self.doc.select(order)
            self.doc.set_toc(self._clean_toc([[l, t, inverse[p-1]+1 if p > 0 else p] for l, t, p in toc]))
        self.mutate(edit)

    @_requires_write
    def delete_pages(self, indices):
        self._require()
        remove = set(indices)
        if not remove or any(i < 0 or i >= self.page_count for i in remove):
            raise ValueError("请选择有效页面。")
        keep = [i for i in range(self.page_count) if i not in remove]
        if not keep:
            raise ValueError("至少需要保留一页。")
        toc = self.doc.get_toc()
        inverse = {old: new for new, old in enumerate(keep)}
        def edit():
            self.doc.select(keep)
            updated = [[l, t, inverse[p-1]+1 if p > 0 else p] for l, t, p in toc if p <= 0 or p-1 in inverse]
            self.doc.set_toc(self._clean_toc(updated))
        self.mutate(edit)

    @_requires_write
    def rotate(self, indices, angle=90):
        self._require()
        if angle % 90:
            raise ValueError("旋转角度须为 90 的倍数。")
        def edit():
            for i in sorted(set(indices)):
                self.doc[i].set_rotation((self.doc[i].rotation + angle) % 360)
        self.mutate(edit)

    @_requires_write
    def insert_pdf(self, path, at, password=""):
        self._require()
        if at < 0 or at > self.page_count:
            raise ValueError("插入位置无效。")
        with fitz.open(str(path)) as other:
            if not other.is_pdf:
                raise ValueError("请选择 PDF 文件。")
            if other.needs_pass and not other.authenticate(password):
                raise ValueError("待插入 PDF 需要正确密码。")
            count = len(other)
            if not count:
                raise ValueError("待插入 PDF 没有页面。")
            original_toc = self.doc.get_toc()
            imported_toc = other.get_toc()
            def edit():
                self.doc.insert_pdf(other, start_at=at)
                shifted = [[l, t, p + count if p > at else p] for l, t, p in original_toc]
                additions = [[1, Path(path).stem, at + 1]]
                additions += [[l+1, t, p+at if p > 0 else p] for l, t, p in imported_toc]
                # Insert a complete bookmark subtree, preserving existing subtree order.
                split = next((j for j, e in enumerate(shifted) if e[0] == 1 and e[2] > at), len(shifted))
                self.doc.set_toc(self._clean_toc(shifted[:split] + additions + shifted[split:]))
            self.mutate(edit)

    @_requires_write
    def add_blank(self, at, reference_index=None):
        self._require()
        if not 0 <= at <= self.page_count:
            raise ValueError("插入位置无效。")
        reference_index = max(0, at-1) if reference_index is None else reference_index
        if not isinstance(reference_index, int) or not 0 <= reference_index < self.page_count:
            raise ValueError("参考页面不存在。")
        # A fresh page has no crop offset or hidden rotation. Match the visible
        # paper dimensions, including landscape pages and cropped documents.
        reference = self.doc[reference_index].rect
        width, height = reference.width, reference.height
        toc = self.doc.get_toc()
        def edit():
            self.doc.new_page(pno=at, width=width, height=height)
            self.doc.set_toc([[l, t, p+1 if p > at else p] for l, t, p in toc])
        self.mutate(edit)
        return at

    def sections(self):
        if self.doc is None:
            return {}
        return dict(sorted((p-1, t) for l, t, p in self.doc.get_toc() if l == 1 and p > 0))

    @_requires_write
    def set_section(self, index, title):
        self._require()
        if not 0 <= index < self.page_count:
            raise ValueError("页面不存在。")
        toc = self.doc.get_toc()
        found = next((i for i, e in enumerate(toc) if e[0] == 1 and e[2] == index+1), None)
        if found is not None:
            if title.strip():
                toc[found][1] = title.strip()
            else:
                # Promote children when removing the section heading.
                toc.pop(found)
                j = found
                while j < len(toc) and toc[j][0] > 1:
                    toc[j][0] -= 1
                    j += 1
        elif title.strip():
            position = next((i for i, e in enumerate(toc) if e[0] == 1 and e[2] > index+1), len(toc))
            toc.insert(position, [1, title.strip(), index+1])
        self.mutate(lambda: self.doc.set_toc(self._clean_toc(toc)))

    @_requires_write
    def export_pages(self, indices, path):
        self._require()
        indices = list(indices)
        if not indices or any(i < 0 or i >= self.page_count for i in indices):
            raise ValueError("请选择有效页面。")
        target = self._check_copy_output(path)
        expected = self._target_fingerprint(target)
        with fitz.open(stream=self.doc.tobytes(encryption=fitz.PDF_ENCRYPT_KEEP), filetype="pdf") as output:
            if self._encrypted(output) and not output.authenticate(self._password):
                raise ValueError("无法读取加密 PDF。")
            toc = output.get_toc()
            output.select(indices)
            inverse = {old: new for new, old in enumerate(indices)}
            output.set_toc(self._clean_toc([[l, t, inverse[p-1]+1 if p > 0 else p] for l, t, p in toc if p <= 0 or p-1 in inverse]))
            self._write_atomic(output, target, expected)

    def extract_text(self, index):
        self._require()
        return self.doc[index].get_text(sort=True)

    def _font_catalog(self):
        if self._fonts is None:
            fonts_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            candidates = [("body", "msyh.ttc"), ("math", "cambria.ttc"), ("symbols", "seguisym.ttf"), ("latin", "arial.ttf")]
            self._fonts = [(name, fonts_dir / filename, fitz.Font(fontfile=str(fonts_dir / filename)))
                           for name, filename in candidates if (fonts_dir / filename).is_file()]
        return self._fonts

    def _html_text(self, text, size, color, fontname, style=None, runs=None, wrap_width=None):
        # Explicit font coverage checks prevent silent tofu / substituted math symbols.
        if style is not None:
            return styling.text_html(text, style, styling.normalize_runs(text,style,runs),wrap_width)
        catalog = self._font_catalog()
        if not catalog:
            raise ValueError("缺少 Windows 字体，无法可靠嵌入中文及数学字符。")
        if fontname.lower() in ("math", "cambria", "cambria math"):
            catalog = sorted(catalog, key=lambda f: f[0] != "math")
        parts = []
        current = None
        run = ""
        for char in text:
            if char in "\n\r\t":
                selected = current or catalog[0][0]
            else:
                selected = next((name for name, _, font in catalog if font.has_glyph(ord(char))), None)
                if selected is None:
                    raise ValueError(f"字体不支持字符 U+{ord(char):04X}（{char}），请换用已有 PDF 中的公式或插入公式图片。")
            if selected != current and run:
                parts.append(f'<span class="{current}">{html.escape(run).replace(chr(10), "<br>")}</span>')
                run = ""
            current = selected
            run += char
        if run:
            parts.append(f'<span class="{current}">{html.escape(run).replace(chr(10), "<br>")}</span>')
        css = "".join(f'@font-face{{font-family:{name};src:url({path.name});}} .{name}{{font-family:{name};}}' for name, path, _ in catalog)
        rgb = ",".join(str(max(0, min(255, round(v*255)))) for v in color)
        css += f"body{{margin:0;padding:0;font-size:{size}pt;line-height:1.12;color:rgb({rgb});}}"
        archive = fitz.Archive(str(catalog[0][1].parent))
        return "<div>" + "".join(parts) + "</div>", css, archive

    @staticmethod
    def _valid_rect(page, rect):
        rect = fitz.Rect(rect)
        bounds = page.rect * page.derotation_matrix
        rect = rect & bounds
        if rect.is_empty or rect.width < 1 or rect.height < 1:
            raise ValueError("请在页面内选择有效区域。")
        return rect

    @contextmanager
    def _unrotated_page(self, index):
        page = self.doc[index]
        rotation = page.rotation
        try:
            page.set_rotation(0)
            yield page
        finally:
            page.set_rotation(rotation)

    def _place_text(self, page, rect, text, size, color, fontname, rotate, invisible=False, *, style=None, runs=None):
        if not text.strip():
            raise ValueError("请输入文字。")
        if not 4 <= size <= 300:
            raise ValueError("字号需在 4 到 300 之间。")
        if rotate not in (0, 90, 180, 270):
            raise ValueError("文字旋转须为 0、90、180 或 270 度。")
        width = rect.height if rotate in (90,270) else rect.width
        markup, css, archive = self._html_text(text, size, color, fontname,style,runs,width)
        decorations=(text,runs or styling.normalize_runs(text,style)) if style else None
        return self._place_html(page, rect, markup, css, archive, rotate, invisible, shrink=False,decorations=decorations)

    def _place_html(self, page, rect, markup, css, archive, rotate, invisible, shrink, decorations=None):
        # Subset only the new text's fonts in an isolated document; never rewrite
        # original formula fonts. This also keeps undo snapshots reasonably small.
        with fitz.open() as text_pdf:
            text_page = text_pdf.new_page(width=rect.width, height=rect.height)
            first_xref = text_pdf.xref_length()
            space, scale = text_page.insert_htmlbox(text_page.rect, markup, css=css, archive=archive,
                                                    scale_low=0 if shrink else 1, rotate=rotate,
                                                    opacity=0 if invisible else 1)
            if space < 0:
                raise ValueError("文字超出所选区域；请扩大选区、减小字号或缩短内容。")
            self._repair_generated_cmaps(text_pdf, first_xref)
            if decorations and '\xa0' not in decorations[0]:
                # Story may label the shared space glyph as NBSP. For authored
                # ordinary spaces preserve extraction without changing glyphs.
                for font in text_page.get_fonts(full=True):
                    kind,value=text_pdf.xref_get_key(font[0],'ToUnicode')
                    if kind=='xref':
                        cmap=int(value.split()[0]); data=text_pdf.xref_stream(cmap)
                        repaired=re.sub(rb'(?m)^(<[0-9a-fA-F]+>\s+)<00[aA]0>\s*$',rb'\g<1><0020>',data)
                        def space_range(match):
                            first,last=int(match[1],16),int(match[2],16)
                            if last<first or last-first>65535:return match[0]
                            destinations=[b'<0020>']+[f'<{0xa0+offset:04x}>'.encode() for offset in range(1,last-first+1)]
                            return b'<'+match[1]+b'> <'+match[2]+b'> ['+b' '.join(destinations)+b']'
                        repaired=re.sub(rb'(?m)^<([0-9a-fA-F]+)>\s+<([0-9a-fA-F]+)>\s+<00[aA]0>[ \t]*$',space_range,repaired)
                        if repaired!=data:text_pdf.update_stream(cmap,repaired)
            if decorations:styling.draw_decorations(text_page,*decorations)
            text_pdf.subset_fonts()
            # Reopening with garbage collection drops full pre-subset font streams.
            with fitz.open(stream=text_pdf.tobytes(garbage=3, deflate=True), filetype="pdf") as compact:
                # show_pdf_page computes the destination transform from page.rect;
                # normalize /Rotate temporarily so all API coordinates stay unrotated.
                page_rotation = page.rotation
                previous = {x[0] for x in page.get_xobjects() if not x[2]}
                try:
                    page.set_rotation(0)
                    page.show_pdf_page(rect, compact, 0, overlay=True)
                finally:
                    page.set_rotation(page_rotation)
                return objects.placement_after(page, previous)

    @staticmethod
    def _repair_generated_cmaps(document, first_xref):
        """MuPDF 1.26 writes astral Unicode as <1d465>, not UTF-16 <d835dc65>.

        Only touch newly authored ToUnicode streams, never source document fonts.
        Contiguous ranges are safe when they stay inside a UTF-16 surrogate block.
        """
        pattern = re.compile(rb"(?m)^(<[0-9a-fA-F]+>\s+(?:<[0-9a-fA-F]+>\s+)?)<([0-9a-fA-F]{5,6})>\s*$")
        for xref in range(first_xref, document.xref_length()):
            if document.xref_get_key(xref, "Type") != ("name", "/Font"):
                continue
            kind, value = document.xref_get_key(xref, "ToUnicode")
            if kind != "xref":
                continue
            cmap_xref = int(value.split()[0])
            if cmap_xref < first_xref:
                continue
            data = document.xref_stream(cmap_xref)
            if not data:
                continue
            def convert(match):
                codepoint = int(match[2], 16)
                if codepoint <= 0xFFFF or codepoint > 0x10FFFF:
                    return match[0]
                return match[1] + b"<" + chr(codepoint).encode("utf-16-be").hex().encode("ascii") + b">\n"
            repaired = pattern.sub(convert, data)
            if repaired != data:
                document.update_stream(cmap_xref, repaired)

    @staticmethod
    def available_font_families():
        return styling.available_font_families()

    font_style_capabilities = staticmethod(styling.font_style_capabilities)
    style_for_text_span = staticmethod(styling.style_for_text_span)

    def accept_text_profile(self, index, profile, *, expected_document, expected_revision):
        """Accept a bounded worker suggestion only for this exact live document state."""
        if (self.doc is not expected_document or self.revision != expected_revision or
                self.doc is None or not 0 <= index < len(self.doc)):
            return False
        profile = styling.validate_text_profile(profile)
        key = (id(self.doc), self.revision, index)
        self._text_profiles[key] = profile
        self._text_profiles.move_to_end(key)
        while len(self._text_profiles) > 32:
            self._text_profiles.popitem(last=False)
        return True

    def cached_text_profile(self, index):
        """No document/font scanning; callers receive their own mutable copy."""
        profile = self._text_profiles.get((id(self.doc), self.revision, index))
        return deepcopy(profile) if profile is not None else None

    def page_text_defaults(self, index, *, cached_only=False):
        self._require()
        profile = self.cached_text_profile(index)
        if profile is None and not cached_only:
            profile = styling.page_text_profile(self.doc[index])
            self.accept_text_profile(index, profile, expected_document=self.doc, expected_revision=self.revision)
        return deepcopy(profile['style'] if profile else styling.DEFAULT)

    def suggest_text_style(self, index, text, *, style=None, explicit_size=False, runs=None):
        """Pure cached advisory API for a new draft; never applies a document edit."""
        profile = self.cached_text_profile(index)
        if profile is None:return None
        base = {**profile['style'], **(style or {})}
        return styling.suggest_text_style(profile,text,base,explicit_size=explicit_size,runs=runs)

    def layout_text(self, index, rect, text, size=None, color=None, fontname=None, rotate=0,
                    *, style=None, runs=None, auto_grow=True, source_rect=None):
        self._require()
        if not isinstance(text,str) or not text.strip():raise ValueError('请输入文字。')
        if rotate not in (0,90,180,270):raise ValueError('文字旋转须为 0、90、180 或 270 度。')
        target=objects.strict_rect(self.doc[index],rect)
        defaults = styling.DEFAULT if size is not None or (style and 'size' in style) else self.page_text_defaults(index)
        base={**defaults,**(style or {})}
        if size is not None:base['size']=size
        if color is not None:base['color']=color
        if fontname is not None:base['font_family']=fontname
        base=styling.normalize_style(base)
        runs=styling.normalize_runs(text,base,runs)
        bounds=self.doc[index].rect*self.doc[index].derotation_matrix
        quarter=rotate in (90,270)
        width=target.height if quarter else target.width
        maximum=(bounds.x1-target.x0 if quarter else bounds.y1-target.y0) if auto_grow else (target.width if quarter else target.height)
        markup,css,archive=styling.text_html(text,base,runs,width)
        story=fitz.Story(markup,user_css=css,archive=archive)
        more,filled=story.place(fitz.Rect(0,0,width,maximum))
        if more:
            raise ValueError('文字按当前字号无法容纳到页边界，请扩大宽度或缩短内容；草稿尚未提交。')
        needed=fitz.Rect(filled).y1+.25
        if needed>maximum+.01:
            raise ValueError('文字超出页面，无法保持当前字号。')
        if quarter:target.x1=max(target.x1,target.x0+needed)
        else:target.y1=max(target.y1,target.y0+needed)
        if source_rect is not None:
            objects.check_text_growth(self.doc[index],fitz.Rect(source_rect),target)
        return {'rect':list(target),'size':base['size'],'style':base,'runs':runs,'rotate':rotate}

    @_requires_write
    def add_text(self, index, rect, text, size=None, color=None, fontname=None, rotate=0,
                 *, style=None, runs=None, auto_grow=True):
        self._require()
        layout=self.layout_text(index,rect,text,size,color,fontname,rotate,style=style,runs=runs,auto_grow=auto_grow)
        rect=fitz.Rect(layout['rect']); style=layout['style']; runs=layout['runs']
        size,color,fontname=style['size'],style['color'],style['font_family']
        def edit():
            xref = self._place_text(self.doc[index], rect, text, size, color, fontname, rotate,style=style,runs=runs)
            return objects.tag(self.doc, xref, 'text', rect,
                               self._text_source(text, size, color, fontname, rotate,style,runs))['id']
        object_id = self.mutate(edit)
        return next(o for o in self.owned_objects(index) if o['id'] == object_id)

    @staticmethod
    def _text_source(text, size, color, fontname, rotate, style=None, runs=None):
        style=styling.normalize_style(style,{'font_family':fontname,'size':size,'color':color})
        return {'format':'plain-text', 'text':text, 'size':float(size),
                'color':list(color), 'fontname':fontname, 'rotate':rotate,
                'style':style,'runs':styling.normalize_runs(text,style,runs)}

    def _check_revision(self, revision):
        self._require()
        if revision is not None and revision != self.revision:
            raise ValueError('文档已变化，请重新选择对象。')

    def owned_objects(self, index):
        self._require()
        import copy
        key = (id(self.doc), self.revision, index)
        cache = getattr(self, '_objects_cache', {})
        if key not in cache:
            # Keep only this revision. UI callers may mutate their returned handle.
            cache = {k:v for k,v in cache.items() if k[:2] == key[:2]}
            cache[key] = objects.list_owned(self.doc, index, self.revision)
            self._objects_cache = cache
        return copy.deepcopy(cache[key])

    def object_at(self, index, rect):
        import copy
        self._require()
        key = (id(self.doc),self.revision,index)
        full = getattr(self,'_objects_cache',{}).get(key)
        candidates = full if full is not None else objects.list_owned(self.doc,index,self.revision,verify=False)
        matches = [o for o in candidates if objects.intersects(o['rect'], rect)]
        if len(matches)!=1: return None
        if full is not None: return copy.deepcopy(matches[0])
        obj=matches[0]; hitkey=(*key,obj['xref'])
        cache=getattr(self,'_object_hit_cache',{})
        if hitkey not in cache:
            cache={k:v for k,v in cache.items() if k[:2]==key[:2]}
            cache[hitkey]=objects.validate_owned(self.doc,obj)
            self._object_hit_cache=cache
        return copy.deepcopy(cache[hitkey])

    def _owned_handle(self, handle, expected_revision=None):
        self._check_revision(handle.get('revision'))
        self._check_revision(expected_revision)
        # Commit boundary validates actual resources, even if a UI lookup was cached.
        matches = [o for o in objects.list_owned(self.doc, handle['page'], self.revision,verify=False)
                   if o['id'] == handle.get('id') and o['xref'] == handle.get('xref')]
        if len(matches) != 1:
            raise ValueError('对象已变化，请重新选择。')
        obj = objects.validate_owned(self.doc,matches[0])
        if not obj['supported']:
            raise ValueError(obj['reason'])
        objects.exclusive_placement(self.doc, obj['page'], obj['xref'], obj['name'])
        return obj

    def _protect_owned(self, index, rect):
        if any(objects.intersects(o['rect'], rect) for o in self.owned_objects(index)):
            raise ValueError('此区域含独立文本框或公式，请使用对象编辑。')

    def _replace_placement(self, obj, creator, source, rect):
        """Build a new vector, transplant its wrapper, remove only its new call."""
        page = self.doc[obj['page']]
        before = set(page.get_contents())
        new_xref = creator(page)
        new_name = next(x[1] for x in page.get_xobjects() if x[0] == new_xref and not x[2])
        added = [x for x in page.get_contents() if x not in before]
        calls = [x for x in added if any(o.op == b'Do' and o.args == (('/'+new_name).encode(),)
                                          for o in objects.operations(self.doc.xref_stream(x)))]
        if len(calls) != 1:
            raise ValueError('无法隔离新对象的绘制指令。')
        self.doc.update_object(obj['xref'], self.doc.xref_object(new_xref))
        self.doc.update_stream(obj['xref'], self.doc.xref_stream(new_xref))
        keep = [x for x in page.get_contents() if x not in calls]
        self.doc.xref_set_key(page.xref, 'Contents', '['+' '.join(f'{x} 0 R' for x in keep)+']')
        # Clone resource dictionaries before dropping our temporary placement
        # name: imported pages can share Resources. Its nested source is now
        # reachable from the transplanted original wrapper.
        typ,value = self.doc.xref_get_key(page.xref,'Resources')
        resources = self.doc.xref_object(int(value.split()[0])) if typ=='xref' else value
        resource_xref = self.doc.get_new_xref(); self.doc.update_object(resource_xref,resources)
        typ,value = self.doc.xref_get_key(resource_xref,'XObject')
        xobjects = self.doc.xref_object(int(value.split()[0])) if typ=='xref' else value
        xobjects_xref = self.doc.get_new_xref(); self.doc.update_object(xobjects_xref,xobjects)
        self.doc.xref_set_key(xobjects_xref,new_name,'null')
        self.doc.xref_set_key(resource_xref,'XObject',f'{xobjects_xref} 0 R')
        self.doc.xref_set_key(page.xref,'Resources',f'{resource_xref} 0 R')
        objects.tag(self.doc, obj['xref'], obj['kind'], rect, source, obj['id'])

    @_requires_write
    def edit_owned_text(self, handle, text, *, size=None, color=None, rotate=None,
                        fontname=None, style=None, runs=None, auto_grow=True, target_rect=None):
        obj = self._owned_handle(handle)
        if obj['kind'] != 'text': raise ValueError('请选择独立文本框。')
        old=obj['source']; rect=fitz.Rect(target_rect if target_rect is not None else obj['rect'])
        previous=old.get('style',{'font_family':old['fontname'],'size':old['size'],'color':old['color']})
        if runs is None and text==old['text'] and old.get('runs'):
            delta=dict(style or {})
            if size is not None:delta['size']=size
            if color is not None:delta['color']=list(color)
            if fontname is not None:delta['font_family']=fontname
            runs=[{**run,'style':{**run['style'],**delta}} for run in old['runs']]
        if text.strip():
            layout=self.layout_text(obj['page'],rect,text,size,color,fontname,
                old['rotate'] if rotate is None else rotate,style={**previous,**(style or {})},runs=runs,
                auto_grow=auto_grow,source_rect=obj['rect'])
            rect=fitz.Rect(layout['rect']); base=layout['style']
            source=self._text_source(text,base['size'],base['color'],base['font_family'],layout['rotate'],base,layout['runs'])
        def edit():
            if not text.strip():
                self.doc.update_stream(obj['xref'], b'')
                self.doc.xref_set_key(obj['xref'], objects.KEY, 'null')
            else:
                self._replace_placement(obj, lambda p:self._place_text(p, rect, text,
                    source['size'], source['color'], source['fontname'], source['rotate'],
                    style=source['style'],runs=source['runs']), source, rect)
        self.mutate(edit)
        return next(o for o in self.owned_objects(obj['page']) if o['id']==obj['id']) if text.strip() else None

    @_requires_write
    def transform_object(self, handle, target_rect, expected_revision=None):
        obj = self._owned_handle(handle, expected_revision)
        page = self.doc[obj['page']]
        old = fitz.Rect(obj['rect']); target = objects.strict_rect(page, target_rect)
        resize = abs(old.width-target.width) > .01 or abs(old.height-target.height) > .01
        source = obj['source']
        if obj['kind']=='text' and resize:
            return self.edit_owned_text(obj,source['text'],target_rect=target)
        affine = objects.affinity(old, target, proportional=obj['kind'] != 'text')
        def edit():
            with self._unrotated_page(obj['page']) as p:
                t = p.transformation_matrix
                matrix = objects.matrix_value(self.doc, obj['xref'])*t*affine*~t
                self.doc.xref_set_key(obj['xref'], 'Matrix', objects.pdf_array(matrix))
                objects.tag(self.doc, obj['xref'], obj['kind'], target, source, obj['id'])
        self.mutate(edit)
        return next(o for o in self.owned_objects(obj['page']) if o['id'] == obj['id'])

    @staticmethod
    def _formula_pdf(pdf_bytes, source):
        import json
        if not isinstance(pdf_bytes, bytes) or len(pdf_bytes) > 16*1024*1024:
            raise ValueError('公式 PDF 无效或过大。')
        if not isinstance(source, dict) or source.get('format') not in ('latex','mathml','unicodemath'):
            raise ValueError('公式源码格式无效。')
        if not isinstance(source.get('text'), str) or not source['text'].strip():
            raise ValueError('公式源码为空。')
        if len(json.dumps(source, allow_nan=False)) > 190000:
            raise ValueError('公式源码过大。')
        d = fitz.open(stream=pdf_bytes, filetype='pdf')
        if len(d) != 1 or d.is_encrypted or d[0].rect.is_empty or d[0].rotation:
            d.close(); raise ValueError('渲染器必须输出单页、未旋转的公式 PDF。')
        if not d[0].get_contents():
            d.close(); raise ValueError('公式渲染结果为空。')
        return d

    def _place_vector(self, page, rect, vector):
        previous = {x[0] for x in page.get_xobjects() if not x[2]}
        rotation = page.rotation
        try:
            page.set_rotation(0)
            page.show_pdf_page(rect, vector, 0, keep_proportion=True, overlay=True)
        finally: page.set_rotation(rotation)
        return objects.placement_after(page, previous)

    @staticmethod
    def _formula_rect(page, rect, vector):
        rect = objects.strict_rect(page, rect)
        if abs(rect.width/rect.height - vector[0].rect.width/vector[0].rect.height) > .002:
            raise ValueError('公式边框须保持渲染结果的纵横比。')
        return rect

    @_requires_write
    def insert_formula(self, index, rect, pdf_bytes, source, expected_revision=None):
        self._check_revision(expected_revision)
        with self._formula_pdf(pdf_bytes, source) as vector:
            rect = self._formula_rect(self.doc[index], rect, vector)
            source = {**source, 'natural_width':vector[0].rect.width, 'natural_height':vector[0].rect.height}
            def edit():
                x = self._place_vector(self.doc[index], rect, vector)
                return objects.tag(self.doc, x, 'formula', rect, source)['id']
            object_id = self.mutate(edit)
        return next(o for o in self.owned_objects(index) if o['id'] == object_id)

    @_requires_write
    def append_formula_page(self, index, pdf_bytes, source, expected_revision):
        """Insert a new last page and its editable vector as a single undo step."""
        self._check_revision(expected_revision)
        size = self.doc[index].rect
        with self._formula_pdf(pdf_bytes, source) as vector:
            natural = vector[0].rect
            scale = min(1., size.width * .9 / natural.width, size.height * .9 / natural.height)
            x, y = (size.width - natural.width * scale) / 2, (size.height - natural.height * scale) / 2
            rect = fitz.Rect(x, y, size.width - x, size.height - y)
            metadata = {**source, 'natural_width': natural.width, 'natural_height': natural.height}

            def edit():
                page = self.doc.new_page(width=size.width, height=size.height)
                wrapper = self._place_vector(page, rect, vector)
                objects.tag(self.doc, wrapper, 'formula', rect, metadata)

            self.mutate(edit)

    @_requires_write
    def convert_owned_text_to_formula(self, handle, rect, pdf_bytes, source):
        """Replace one authored text object's placement, retaining its identity and z-order."""
        obj = self._owned_handle(handle)
        if obj['kind'] != 'text':
            raise ValueError('请选择完整的独立文本框。')
        bounds = objects.strict_rect(self.doc[obj['page']], rect)
        with self._formula_pdf(pdf_bytes, source) as vector:
            natural = vector[0].rect
            scale = min(1., bounds.width / natural.width, bounds.height / natural.height)
            center = (bounds.tl + bounds.br) / 2
            half = fitz.Point(natural.width * scale / 2, natural.height * scale / 2)
            target = fitz.Rect(center - half, center + half)
            metadata = {**source, 'natural_width': natural.width, 'natural_height': natural.height}
            self.mutate(lambda: self._replace_placement(
                {**obj, 'kind': 'formula'}, lambda page: self._place_vector(page, target, vector), metadata, target))
        return next(item for item in self.owned_objects(obj['page']) if item['id'] == obj['id'])

    @_requires_write
    def replace_owned_formula(self, handle, pdf_bytes, source):
        obj = self._owned_handle(handle)
        if obj['kind'] != 'formula': raise ValueError('请选择已存源码的公式。')
        with self._formula_pdf(pdf_bytes, source) as vector:
            old = fitz.Rect(obj['rect'])
            natural = obj['source'].get('natural_width')
            if isinstance(natural,(int,float)) and natural > 0:
                scale = old.width/natural
            else:
                # Legacy records did not store natural dimensions. Preserve the
                # old width at equal font size, applying any explicit size ratio.
                oldsize = float(obj['source'].get('size',24))
                scale = old.width/vector[0].rect.width * float(source.get('size',oldsize))/oldsize
            target = fitz.Rect(old.x0,old.y0,old.x0+vector[0].rect.width*scale,old.y0+vector[0].rect.height*scale)
            source = {**source,'natural_width':vector[0].rect.width,'natural_height':vector[0].rect.height}
            objects.strict_rect(self.doc[obj['page']], target)
            self.mutate(lambda:self._replace_placement(obj, lambda p:self._place_vector(p,target,vector),source,target))
        return next(o for o in self.owned_objects(obj['page']) if o['id'] == obj['id'])

    def text_block_capability(self, index, block_index, source_rect, expected_revision=None):
        try:
            self._check_revision(expected_revision)
            plan = objects.native_plan(self.doc, index, source_rect)
            return {'supported':True,'reason':'','rect':plan['rect'],'page':index,
                    'block_index':block_index,'revision':self.revision}
        except ValueError as exc:
            return {'supported':False,'reason':str(exc),'rect':list(source_rect),
                    'page':index,'block_index':block_index,'revision':self.revision}

    @_requires_write
    def transform_text_block(self, index, block_index, source_rect, target_rect, expected_revision=None,
                             *, style=None, runs=None):
        self._check_revision(expected_revision)
        plan = objects.native_plan(self.doc,index,source_rect)
        old,target=fitz.Rect(source_rect),fitz.Rect(target_rect)
        if abs(old.width-target.width)>.01 or abs(old.height-target.height)>.01:
            if not plan['horizontal']:
                raise ValueError('旋转或倾斜的文字请保留原字形移动。')
            text=self.doc[index].get_textbox(source_rect)
            base=self.text_region_style(index,source_rect)
            return self._reflow_native_block(index, plan, target, text, {**base, **(style or {})}, runs)
        data = objects.transformed_native_stream(self.doc[index],plan,target_rect)
        before = objects.checked_pixmap(self.doc[index])
        changed = (fitz.Rect(source_rect)|fitz.Rect(target_rect))*self.doc[index].rotation_matrix
        def edit():
            x = self.doc.get_new_xref(); self.doc.update_object(x,'<<>>')
            self.doc.update_stream(x,data); self.doc[index].set_contents(x)
            after = objects.checked_pixmap(self.doc[index])
            if not objects.outside_equal(before,after,changed):
                raise ValueError('变换影响到框外内容，已撤销本次操作。')
        self.mutate(edit)
        return list(fitz.Rect(target_rect))

    def _reflow_native_block(self, index, plan, target, text, style, runs):
        """Replace the isolated text at its existing paint position and point size."""
        layout = self.layout_text(index, target, text, style=style, runs=runs)
        target = objects.strict_rect(self.doc[index], layout['rect'])
        style, runs = layout['style'], layout['runs']
        if any(not fitz.Rect(clip).contains(target) for clip in plan.get('clips', ())):
            raise ValueError('文字超出原来的裁剪范围，请缩小文本框。')
        data = plan['data']
        groups = plan['groups']
        for previous, following in zip(groups, groups[1:]):
            if objects.operations(data[previous[1]:following[0]]):
                raise ValueError('多行文字之间还有其他绘制内容，请分别调整。')
        size, color, family = style['size'], style['color'], style['font_family']
        before = objects.checked_pixmap(self.doc[index])
        changed = (fitz.Rect(plan['rect']) | target) * self.doc[index].rotation_matrix

        def edit():
            with self._unrotated_page(index) as page:
                xref = self._place_text(page, target, text, size, color, family, 0, style=style, runs=runs)
                name = next(name for ref, name, parent, _ in page.get_xobjects() if ref == xref and not parent)
                chunks, cursor = [], 0
                for i, (_, end, bt, matrix) in enumerate(groups):
                    stop = next(op.end for op in objects.operations(data[bt:end]) if op.op == b'ET') + bt
                    chunks.append(data[cursor:bt])
                    if i == 0:
                        if abs(matrix.a * matrix.d - matrix.b * matrix.c) < 1e-9:
                            raise ValueError('文字的页面坐标无法还原。')
                        inverse = ' '.join(format(v, '.10g') for v in ~matrix)
                        chunks.append(f'\nq {inverse} cm /{name} Do Q\n'.encode('ascii'))
                    cursor = stop
                chunks.append(data[cursor:])
                stream = self.doc.get_new_xref()
                self.doc.update_object(stream, '<<>>')
                self.doc.update_stream(stream, b''.join(chunks))
                page.set_contents(stream)
                source = self._text_source(text, size, color, family, 0, style, runs)
                object_id = objects.tag(self.doc, xref, 'text', target, source)['id']
            if not objects.outside_equal(before, objects.checked_pixmap(self.doc[index]), changed):
                raise ValueError('调整涉及框外内容，已恢复原页。')
            return object_id

        object_id = self.mutate(edit)
        return next(obj for obj in self.owned_objects(index) if obj['id'] == object_id)

    @staticmethod
    def fraction_rule_glyphs(drawing, runs):
        """Identify the numerator and denominator sharing a solid rectangular rule."""
        rect, items = drawing['rect'], drawing['items']
        if (drawing['type'] != 'f' or rect.height <= 0 or rect.width < 5 * rect.height
                or drawing.get('fill_opacity') != 1):
            return False
        if not (len(items) == 1 and items[0][0] == 're'):
            if len(items) not in (3, 4) or any(item[0] != 'l' for item in items):
                return False
            points = [items[0][1], *(item[2] for item in items)]
            if (any(a[2] != b[1] for a, b in zip(items, items[1:]))
                    or set(map(tuple, points)) != set(map(tuple, rect.quad))
                    or any(a.x != b.x and a.y != b.y for a, b in zip(points, points[1:] + points[:1]))):
                return False
        above, below = [], []
        for span, chars in runs:
            size = span['size']
            if (not objects.math_trace((span,)) or span['color'] != drawing['fill']
                    or rect.height > size * .15):
                continue
            for char in chars:
                glyph = fitz.Rect(char[3])
                if not (rect.x0 - .15 <= glyph.x0 and glyph.x1 <= rect.x1 + .15):
                    continue
                if 0 <= rect.y0 - glyph.y1 <= size * .65 and span['seqno'] < drawing['seqno']:
                    above.append((glyph, span['seqno'], char))
                if 0 <= glyph.y0 - rect.y1 <= size * .65 and span['seqno'] > drawing['seqno']:
                    below.append((glyph, span['seqno'], char))
        if not above or not below:
            return False
        if drawing['seqno'] - max(v[1] for v in above) > 2 or min(v[1] for v in below) - drawing['seqno'] > 2:
            return False
        if any(abs(min(v[0].x0 for v in row) - rect.x0) <= 1 and
               abs(max(v[0].x1 for v in row) - rect.x1) <= 1 for row in (above, below)):
            return frozenset(v[2] for v in above + below)
        return False

    @staticmethod
    def _polygon_clear_of(drawing, rect, allow_uniform_interior=False):
        """Classify the fill at the target using each subpath's actual closing edge."""
        items = drawing['items']
        if drawing['type'] != 'f' or not items or any(i[0] != 'l' for i in items):
            return False
        edges = []
        first = previous = items[0][1]
        for _, start, end in items:
            if previous != start:
                edges.append((previous, first))
                first = start
            edges.append((start, end))
            previous = end
        edges.append((previous, first))
        center = (rect.tl + rect.br) / 2
        winding = 0
        for a, b in edges:
            # Padding includes zero-width edges and antialiasing at 2x.
            bounds = fitz.Rect(a, b).normalize() + (-.5, -.5, .5, .5)
            if bounds.intersects(rect):
                return False
            if min(a.y, b.y) <= center.y < max(a.y, b.y):
                x = a.x + (center.y - a.y) * (b.x - a.x) / (b.y - a.y)
                if x > center.x:
                    winding += 1 if b.y > a.y else -1
        outside = winding % 2 == 0 if drawing['even_odd'] else winding == 0
        return outside or allow_uniform_interior

    @staticmethod
    def _formula_path(drawing, runs):
        """Recognize a fraction rule or a small glyph accent painted with math text."""
        items = drawing['items']
        rect = drawing['rect']
        horizontal = (drawing['type'] == 's' and len(items) == 1 and items[0][0] == 'l'
                      and abs(items[0][1].y - items[0][2].y) < .05)
        polygon = drawing['type'] == 'f' and all(item[0] in ('l', 're') for item in items)
        if not (horizontal or polygon):
            return False
        for span, chars in runs:
            size = span['size']
            color = drawing.get('color' if horizontal else 'fill')
            if color != span['color'] or abs(span['seqno'] - drawing['seqno']) > 2:
                continue
            if horizontal:
                left = min(char[3][0] for char in chars) - size
                right = max(char[3][2] for char in chars) + size
                if rect.x0 < left or rect.x1 > right or drawing['width'] > max(1, size * .15):
                    continue
            for char in chars:
                glyph = fitz.Rect(char[3])
                if min(rect.x1, glyph.x1) <= max(rect.x0, glyph.x0):
                    continue
                if max(rect.y0-glyph.y1, glyph.y0-rect.y1) > size * .6:
                    continue
                if horizontal:
                    return True
                if (polygon and objects.math_trace((span,))
                        and rect.width <= size * 1.25 and rect.height <= size * .35):
                    return True
        return False

    @staticmethod
    def _formula_text_keys(traces):
        return Counter(
            (span['font'], span['type'], span['color'], span['opacity'], char[0], char[1],
             *(round(v, 3) for v in (*char[2], *char[3])))
            for span, chars in traces for char in chars
        )

    @staticmethod
    def _formula_drawing_keys(drawings):
        return Counter(tuple(sorted((key, repr(value)) for key, value in drawing.items()
                                    if key != 'seqno')) for drawing in drawings)

    @staticmethod
    def _formula_annotation_rects(page):
        yield from (annot.rect for annot in page.annots() or ())
        yield from (widget.rect for widget in page.widgets() or ())
        yield from (link['from'] * page.derotation_matrix for link in page.get_links())

    def _scan_formula_plan(self, index, rect, retained):
        page = self.doc[index]
        self._protect_owned(index, rect)
        if page.rect.get_area() * 4 > 8_000_000:
            raise ValueError('页面过大，无法核对图片公式的替换范围。')
        hits = [(i, kind, fitz.Rect(bounds)) for i, (kind, bounds) in enumerate(page.get_bboxlog())
                if fitz.Rect(bounds).intersects(rect)]
        images = [(i, bounds) for i, kind, bounds in hits if kind == 'fill-image']
        if len(images) != 1 or not images[0][1].contains(rect):
            raise ValueError('请框选一张图片中的完整公式。')
        drawings = page.get_drawings()
        backgrounds = {d['seqno'] for d in drawings if d['seqno'] < images[0][0]
                       and d['type'] == 'f' and d['rect'].contains(rect)
                       and len(d['items']) == 1 and d['items'][0][0] == 're'}
        if any(kind != 'fill-image' and seq not in backgrounds for seq, kind, _ in hits):
            raise ValueError('图片公式区域还有其他页面内容。')
        if any(a.intersects(rect) for a in self._formula_annotation_rects(page)):
            raise ValueError('图片公式区域与批注重叠。')
        clip = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=rect * page.rotation_matrix)
        data, stride = clip.samples, clip.stride
        if clip.width < 4 or clip.height < 4 or clip.is_unicolor:
            raise ValueError('请框选完整图片公式并留出白边。')
        if (min(data[:stride]) < 250 or min(data[-stride:]) < 250
                or any(min(data[y:y+3] + data[y+stride-3:y+stride]) < 250
                       for y in range(0, len(data), stride))):
            raise ValueError('图片边界仍有墨迹，请为完整公式留出白边。')
        return rect, retained, drawings, [], [], True

    @staticmethod
    def _uniform_image_under_text(page, rect):
        """Discard text in an isolated one-page copy and inspect the visible background."""
        with fitz.open() as scratch:
            scratch.insert_pdf(page.parent, from_page=page.number, to_page=page.number,
                               links=False, annots=False, widgets=False)
            copy = scratch[0]
            copy.set_rotation(0)
            copy.add_redact_annot(rect, fill=False, cross_out=False)
            copy.apply_redactions(images=0, graphics=0, text=0)
            return copy.get_pixmap(matrix=fitz.Matrix(2, 2), clip=rect, alpha=False).is_unicolor

    def formula_painted_spaces(self, index, traces):
        """Return whitespace mappings whose original font glyph can paint ink."""
        page = self.doc[index]
        wanted = {(span['font'], c[1]) for span in traces for c in span['chars']
                  if chr(c[0]).isspace()}
        key = (self.revision, id(self.doc), index, frozenset(wanted))
        if getattr(self, '_formula_spaces_key', None) == key:
            return self._formula_spaces
        spaces = set()
        identity = fitz.mupdf.FzMatrix(1, 0, 0, 1, 0, 0)
        fonts = page.get_fonts(full=True) if wanted else ()
        def family_key(name):
            return re.sub(r'[\s_-]', '', name.split('+')[-1]).casefold()
        for name in {name for name, gid in wanted}:
            gids = {gid for font, gid in wanted if font == name}
            refs = {font[0] for font in fonts if family_key(font[3]) == family_key(name)}
            # With ambiguous resources only a glyph proved empty in every
            # matching face is disposable. Unknown glyphs remain protected.
            empty = set(gids)
            for ref in refs or {0}:
                try:
                    data = self.doc.extract_font(ref)[3] if ref else b''
                    face = fitz.Font(fontbuffer=data) if data else fitz.Font(fontname=name)
                    for gid in tuple(empty):
                        outline = fitz.mupdf.fz_outline_glyph(face.this, gid, identity)
                        if not outline.m_internal:
                            empty.discard(gid)
                            continue
                        bounds = fitz.mupdf.fz_bound_path(outline, fitz.mupdf.FzStrokeState(), identity)
                        if bounds.x1 > bounds.x0 and bounds.y1 > bounds.y0:
                            empty.discard(gid)
                except (ValueError, RuntimeError, fitz.mupdf.FzErrorBase):
                    empty.clear()
            spaces.update((name, gid) for gid in gids - empty)
        self._formula_spaces_key, self._formula_spaces = key, spaces
        return spaces

    def _formula_region_plan(self, index, rect, selection=None):
        page = self.doc[index]
        rect = objects.strict_rect(page, rect)
        objects.check_no_redactions(page)
        margin = (-.1, -.1, .1, .1)
        runs, retained, probes = [], [], []
        traces = page.get_texttrace()
        painted_spaces = self.formula_painted_spaces(index, traces)
        areas = [(fitz.Quad(q).rect, q) for q in selection.get('quads', ())] if selection else []
        identities = selection.get('glyphs') if selection else None
        selected_text = []
        clipped_neighbor = False
        for span in traces:
            hits, rest = [], []
            for char in span['chars']:
                if chr(char[0]).isspace() and (span['font'], char[1]) not in painted_spaces:
                    continue
                glyph = fitz.Rect(char[3])
                center = (glyph.tl + glyph.br) / 2
                if identities is not None:
                    selected = char in identities
                elif selection:
                    selected = center in rect and any(
                        center in bound and _distance_squared(center, quad) == 0 for bound, quad in areas)
                else:
                    selected = objects.intersects(glyph, rect)
                if selected:
                    if not selection and not (rect + margin).contains(glyph):
                        if center not in rect and (glyph & rect).get_area() <= .26 * glyph.get_area():
                            clipped_neighbor = True
                            rest.append(char)
                            continue
                        raise ValueError('边框切到了相邻文字，请调整公式框。')
                    hits.append(char)
                    if selection:
                        if not chr(char[0]).isspace():
                            selected_text.append(chr(char[0]))
                        probes.append(fitz.Rect(center.x-.1, center.y-.1, center.x+.1, center.y+.1) & glyph)
                else:
                    rest.append(char)
            if hits:
                if span['type'] != 0:
                    raise ValueError('公式与隐藏或描边文字重叠，请调整公式框。')
                runs.append((span, hits))
            if rest:
                retained.append((span, rest))
        if not runs:
            if clipped_neighbor:
                raise ValueError('边框切到了相邻文字，请调整公式框。')
            if selection is None:
                return self._scan_formula_plan(index, rect, retained)
            raise ValueError('无法从此区域分离可替换的公式字形。')
        # Copy text may contain Unicode recovered from the embedded font. Match
        # this selection to the PDF using the same raw characters it supplied.
        expected = ''.join(selection.get('source_text', selection['text']).split()) if selection else ''
        if selection and ''.join(selected_text) != expected:
            # RawDict exposes an unmapped glyph's CID on some embedded math
            # fonts. Trace uses U+FFFD. Match the actual font and origin.
            flags = fitz.TEXTFLAGS_RAWDICT & ~fitz.TEXT_PRESERVE_IMAGES
            aliases = {(s['font'], tuple(c['origin']), c['c'])
                       for b in page.get_text('rawdict', flags=flags)['blocks']
                       for line in b.get('lines', ()) for s in line['spans'] for c in s['chars']}
            actual = [(span['font'], c) for span, chars in runs for c in chars if not chr(c[0]).isspace()]
            if len(actual) != len(expected) or not all(
                    ord(letter) == c[0] or (c[0] == 0xfffd and ord(letter) == c[1]
                                            and (font, tuple(c[2]), letter) in aliases)
                    for (font, c), letter in zip(actual, expected)):
                raise ValueError('所选文字与页面字形无法逐字对应。')
        math_runs = [objects.math_trace((span,)) for span, _ in runs]
        if clipped_neighbor:
            if not all(math_runs):
                raise ValueError('边框切到了相邻文字，请调整公式框。')
            chars = [char for _, hits in runs for char in hits]
            return self._formula_region_plan(index, rect, {
                'glyphs': frozenset(chars), 'text': ''.join(chr(c[0]) for c in chars)})
        if not selection and any(math_runs) and not all(math_runs):
            raise ValueError('公式框同时包含正文，请只框选公式。')
        if objects.overlapping_text_runs([chars for _, chars in runs]):
            raise ValueError('公式框含重叠文字，无法安全替换。')
        ink = fitz.Rect()
        for _, chars in runs:
            for char in chars:
                ink |= fitz.Rect(char[3])
        paint_log = page.get_bboxlog()
        neighbor_ink = []
        if selection:
            # The selection quads can include line leading and a sliver of the
            # next character. Only the proven glyphs define the replacement.
            rect = objects.strict_rect(page, ink)
            for _, chars in retained:
                for char in chars:
                    glyph = fitz.Rect(char[3])
                    overlap = glyph & rect
                    if overlap.is_empty:
                        continue
                    if (overlap.width > .2 * glyph.width and overlap.height > .2 * glyph.height
                            or any(glyph.intersects(probe) for probe in probes)):
                        raise ValueError('所选公式和相邻文字的位置重叠。')
            # Trace boxes describe font advances. Descenders such as β can
            # paint beyond them. The display list records the actual painted
            # extent when the complete text run belongs to this selection.
            painted = fitz.Rect(rect)
            partial_ops = {span['seqno'] for span, _ in retained}
            for span, _ in runs:
                if span['seqno'] not in partial_ops:
                    kind, bounds = paint_log[span['seqno']]
                    if kind == 'fill-text':
                        painted |= fitz.Rect(bounds)
            for span, chars in retained:
                neighbor_ink.append(fitz.Rect(paint_log[span['seqno']][1]))
                for char in chars:
                    other = fitz.Rect(char[3])
                    if not painted.intersects(other):
                        continue
                    if other.x1 <= rect.x0:
                        painted.x0 = max(painted.x0, other.x1)
                    elif other.x0 >= rect.x1:
                        painted.x1 = min(painted.x1, other.x0)
                    elif other.y1 <= rect.y0:
                        painted.y0 = max(painted.y0, other.y1)
                    elif other.y0 >= rect.y1:
                        painted.y1 = min(painted.y1, other.y0)
            rect = painted & (page.rect * page.derotation_matrix)
        self._protect_owned(index, rect)

        protected = []
        remaining_drawings = []
        first_text = min(span['seqno'] for span, _ in runs)
        for drawing in page.get_drawings():
            shape = drawing['rect']
            pad = max(.1, (drawing.get('width') or 0) / 2)
            bound = shape + (-pad, -pad, pad, pad)
            if objects.intersects(bound, rect):
                if rect.contains(shape) and self.fraction_rule_glyphs(drawing, runs):
                    ink |= shape
                    continue
                if rect.contains(bound) and self._formula_path(drawing, runs):
                    ink |= bound
                    continue
                # A fill painted below the formula may cover the whole region.
                backdrop = (drawing['type'] == 'f' and shape.contains(rect) and
                            drawing['seqno'] < first_text and len(drawing['items']) == 1 and
                            drawing['items'][0][0] == 're')
                under_text = drawing['seqno'] < first_text and shape.contains(rect)
                if not backdrop and not self._polygon_clear_of(drawing, rect, under_text):
                    protected.append(bound)
            remaining_drawings.append(drawing)
        image_ops = [seq for seq, (kind, bounds) in enumerate(paint_log)
                     if kind == 'fill-image' and objects.intersects(bounds, rect)]
        uniform_backdrop = (len(image_ops) == 1 and image_ops[0] < first_text
                            and page.rect.get_area() * 4 <= 8_000_000
                            and self._uniform_image_under_text(page, rect))
        for kind, bounds in paint_log:
            if kind == 'fill-image' and uniform_backdrop:
                continue
            if kind in ('fill-image', 'fill-shade') and objects.intersects(bounds, rect):
                protected.append(fitz.Rect(bounds))
        for annotation in self._formula_annotation_rects(page):
            if objects.intersects(annotation, rect):
                protected.append(annotation)
        if protected:
            tight = (ink + (-.5, -.5, .5, .5)) & rect
            if any(objects.intersects(bounds, tight) for bounds in protected):
                raise ValueError('公式与图形、图像或批注重叠，无法安全替换。')
            rect = tight
        return rect, retained, remaining_drawings, probes, neighbor_ink, False

    def formula_region_capability(self, index, rect, selection=None):
        try:
            self._require()
            if self.doc[index].rect.get_area() * 4 > 8_000_000:
                raise ValueError('页面过大，无法核对原位替换后的字形。')
            region, _, _, probes, _, _ = self._formula_region_plan(index, rect, selection)
            if selection is None and probes:
                # Reconstruct the same explicit box and character probes on confirmation.
                region = fitz.Rect(rect)
            return {'supported':True,'reason':'','rect':list(region),'page':index,'revision':self.revision}
        except ValueError as exc:
            return {'supported':False,'reason':str(exc),'rect':list(rect),'page':index,'revision':self.revision}

    @staticmethod
    def _remaining_text_layers(page, display_clip):
        """Isolate visible surviving text inside a possible ink overlap."""
        matrix = fitz.Matrix(2, 2)
        with fitz.open() as scratch:
            scratch.insert_pdf(page.parent, from_page=page.number, to_page=page.number,
                               annots=False, widgets=False, links=False)
            copy = scratch[0]
            painted = copy.get_pixmap(matrix=matrix, clip=display_clip, alpha=False)
            rotation = copy.rotation
            copy.set_rotation(0)
            copy.add_redact_annot(copy.rect, fill=False, cross_out=False)
            copy.apply_redactions(images=0, graphics=0, text=0)
            copy.set_rotation(rotation)
            background = copy.get_pixmap(matrix=matrix, clip=display_clip, alpha=False)
        return painted, background

    @staticmethod
    def _remaining_text_equal(before, after, painted, background):
        old, new = before.samples_mv, after.samples_mv
        ink, bare = painted.samples_mv, background.samples_mv
        for y in range(painted.height):
            row = y * painted.stride
            if ink[row:row+painted.stride] == bare[row:row+painted.stride]:
                continue
            full = (painted.y + y) * before.stride + painted.x * before.n
            for dx in range(0, painted.width * painted.n, painted.n):
                i, j = row + dx, full + dx
                if ink[i:i+3] != bare[i:i+3] and old[j:j+3] != new[j:j+3]:
                    return False
        return True

    @_requires_write
    def replace_formula_region(self, index, rect, pdf_bytes, source, expected_revision, confirmed=False,
                               selection=None):
        self._check_revision(expected_revision)
        if not confirmed: raise ValueError('请先预览并明确确认替换公式。')
        with self._formula_region_replacement(index, rect, pdf_bytes, source, selection) as replace:
            object_id = self.mutate(replace)
        return next(o for o in self.owned_objects(index) if o['id'] == object_id)

    @contextmanager
    def _formula_region_replacement(self, index, rect, pdf_bytes, source, selection, *, placement_rect=None):
        """Prepare a replacement to run inside the caller's PDF transaction."""
        region, retained, drawings, probes, neighbor_ink, scan = self._formula_region_plan(index, rect, selection)
        placement = region if placement_rect is None else objects.strict_rect(self.doc[index], placement_rect)
        if placement_rect is not None and not placement.contains(region):
            raise FormulaSeparationError('所选字形超出框选区域，请扩大框选范围。')
        expected_text = self._formula_text_keys(retained)
        painted_spaces = self._formula_spaces
        expected_drawings = self._formula_drawing_keys(drawings)
        with self._formula_pdf(pdf_bytes,source) as vector:
            natural = vector[0].rect
            scale = min(1.,placement.width/natural.width,placement.height/natural.height)
            w,h = natural.width*scale,natural.height*scale
            center = (placement.tl+placement.br)/2
            target = fitz.Rect(center.x-w/2,center.y-h/2,center.x+w/2,center.y+h/2)
            source = {**source,'natural_width':natural.width,'natural_height':natural.height}
            before = objects.checked_pixmap(self.doc[index])
            display_matrix = self.doc[index].rotation_matrix
            changed = placement * display_matrix
            overlap = fitz.Rect()
            for bound in neighbor_ink:
                overlap |= bound & region
            def edit():
                with self._unrotated_page(index) as page:
                    if probes:
                        for probe in probes:
                            page.add_redact_annot(probe, fill=False, cross_out=False)
                        page.apply_redactions(images=0, graphics=0, text=0)
                    page.add_redact_annot(region,fill=False,cross_out=False)
                    page.apply_redactions(images=2 if scan else 0, graphics=0 if scan else 1,
                                          text=1 if probes or scan else 0)
                    if scan:
                        cleared = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=region)
                        if not cleared.is_unicolor or min(cleared.pixel(0, 0)) < 250:
                            raise FormulaSeparationError('图片公式未能完整擦除，已保留原页。')
                    actual_text = self._formula_text_keys(
                        (span, (char for char in span['chars'] if not chr(char[0]).isspace()
                                or (span['font'], char[1]) in painted_spaces))
                        for span in page.get_texttrace()
                    )
                    if (actual_text != expected_text
                            or self._formula_drawing_keys(page.get_drawings()) != expected_drawings):
                        raise FormulaSeparationError('无法单独替换所选公式，已恢复原页面。')
                page = self.doc[index]
                layers = self._remaining_text_layers(page, overlap * display_matrix) if not overlap.is_empty else None
                if placement_rect is not None:
                    destination = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=target * display_matrix)
                    if not destination.is_unicolor:
                        raise FormulaSeparationError('新公式会遮挡框内剩余内容，已保留原页。')
                x = self._place_vector(page,target,vector)
                object_id = objects.tag(self.doc,x,'formula',target,source)['id']
                after = objects.checked_pixmap(self.doc[index])
                if not objects.outside_equal(before,after,changed):
                    raise FormulaSeparationError('替换影响到框外内容，已恢复原公式。')
                # An adjacent glyph can overhang its advance box. Protect the
                # painted pixels even where the two bounding boxes overlap.
                if layers and not self._remaining_text_equal(before, after, *layers):
                    raise FormulaSeparationError('相邻字形与公式重叠，已保留原文。')
                return object_id
            yield edit

    def text_region_style(self, index, rect):
        flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES
        spans=[span for block in self.doc[index].get_text('dict',clip=fitz.Rect(rect),flags=flags)['blocks']
               for line in block.get('lines',[]) for span in line['spans'] if span.get('text','').strip()]
        if not spans:raise ValueError('选区没有可编辑正文。')
        span=max(spans,key=lambda s:len(s['text']))
        return styling.style_for_text_span(span)

    def _check_native_text_edit(self, index, rect):
        page=self.doc[index]; selected=[]; spans=[]
        for span in page.get_texttrace():
            hits=[c for c in span['chars'] if c[0] not in (9,10,13,32,160) and objects.intersects(c[3],rect)]
            if not hits:continue
            if objects.math_trace([span]):raise ValueError('此区域含数学字体或公式，请使用公式编辑，不能按正文重排。')
            if span.get('type',0)!=0:raise ValueError('隐藏或描边文字不能安全重排。')
            if any(not (fitz.Rect(rect)+(-.5,-.5,.5,.5)).contains(fitz.Rect(c[3])) for c in hits):
                raise ValueError('选区截断原文字形，请选择完整文字区域。')
            if abs(span.get('dir',(1,0))[0]-1)>.01 or abs(span.get('dir',(1,0))[1])>.01:
                raise ValueError('旋转或倾斜的原生文字暂不能安全重排，请保留字形移动。')
            selected.append(hits)
            spans.append(span)
        if not selected:raise ValueError('选区没有可安全编辑的正文。')
        if objects.overlapping_text_runs(selected):
            raise ValueError('选区包含重叠文字，无法安全重排。')
        objects.check_native_text_paths(page, rect, spans)

    @_requires_write
    def replace_text(self, index, rect, text, size=None, color=None, fontname=None, rotate=0,
                     *, style=None, runs=None, auto_grow=True):
        return self.replace_text_at(index, rect, rect, text, size, color, fontname, rotate,
                                    style=style,runs=runs,auto_grow=auto_grow)

    @_requires_write
    def replace_text_at(self, index, old_rect, new_rect, text, size=None, color=None, fontname=None, rotate=0,
                        *, style=None, runs=None, auto_grow=True, expected_revision=None, original_text=None):
        """Replace/move a text region as one undo step; an empty value deletes it.

        Both rectangles use unrotated PDF point coordinates. Images, vector
        graphics and other page content remain untouched. This is plain text
        replacement, not a rich formula-layout editor.
        """
        self._check_revision(expected_revision)
        old_rect = self._valid_rect(self.doc[index], old_rect)
        new_rect = self._valid_rect(self.doc[index], new_rect)
        objects.check_independent_page(self.doc[index])
        objects.check_no_redactions(self.doc[index])
        owned = self.object_at(index, old_rect)
        if owned is not None and owned['kind'] == 'text' and old_rect.contains(fitz.Rect(owned['rect'])):
            return self.edit_owned_text(owned,text,size=size,color=color,fontname=fontname,rotate=rotate,
                style=style,runs=runs,auto_grow=auto_grow,target_rect=new_rect)
        self._protect_owned(index,old_rect)
        self._check_native_text_edit(index,old_rect)
        if original_text and text and not rotate and all(abs(old_rect[i]-new_rect[i]) < .5 for i in (0,1,2)):
            try:
                stream = objects.native_word_stream(self.doc[index],old_rect,original_text,text)
            except (ValueError, IndexError):
                stream = None
            if stream is not None:
                self.mutate(lambda: objects.set_page_stream(self.doc[index],stream))
                return None
        has_text = bool(text.strip())
        if has_text:
            if style is None and fontname is None:style=self.text_region_style(index,old_rect)
            layout=self.layout_text(index,new_rect,text,size,color,fontname,rotate,style=style,runs=runs,
                                    auto_grow=auto_grow,source_rect=old_rect)
            new_rect=fitz.Rect(layout['rect']); style=layout['style']; runs=layout['runs']
            size,color,fontname=style['size'],style['color'],style['font_family']
        before=objects.checked_pixmap(self.doc[index])
        changed=(old_rect|new_rect)*self.doc[index].rotation_matrix
        def edit():
            with self._unrotated_page(index) as page:
                # Validate fit and glyph coverage on a temporary page before redaction.
                if has_text:
                    with fitz.open() as scratch:
                        test_page = scratch.new_page(width=page.mediabox.width, height=page.mediabox.height)
                        self._place_text(test_page, new_rect, text, size, color, fontname, rotate,style=style,runs=runs)
                page.add_redact_annot(old_rect, fill=False, cross_out=False)
                page.apply_redactions(images=0, graphics=0, text=0)
                if has_text:
                    x = self._place_text(page, new_rect, text, size, color, fontname, rotate,style=style,runs=runs)
                    object_id=objects.tag(self.doc,x,'text',new_rect,self._text_source(text,size,color,fontname,rotate,style,runs))['id']
            if not objects.outside_equal(before,objects.checked_pixmap(self.doc[index]),changed):
                raise ValueError('编辑影响到选区外内容，已恢复原页面。')
            return object_id if has_text else None
        object_id=self.mutate(edit)
        return next(o for o in self.owned_objects(index) if o['id']==object_id) if object_id else None

    def render_without_text(self, index, rect, scale=1.5, clip=None):
        """Preview with a text region hidden, without touching document/history.

        Intended as a canvas background underneath a live editor. The full page
        is cloned so page geometry and rotation match render(). No source PDF
        pixels, graphics or images are rewritten.
        """
        self._require()
        rect = self._valid_rect(self.doc[index], rect)
        if not math.isfinite(scale) or not 0 < scale <= 64:
            raise ValueError("预览缩放比例无效。")
        with fitz.open() as preview:
            preview.insert_pdf(self.doc, from_page=index, to_page=index)
            page = preview[0]
            rotation = page.rotation
            page.set_rotation(0)
            page.add_redact_annot(rect, fill=False, cross_out=False)
            page.apply_redactions(images=0, graphics=0, text=0)
            page.set_rotation(rotation)
            return page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip,
                                   alpha=False, colorspace=fitz.csRGB)

    @_requires_write
    def add_highlighter_stroke(self, index, points, width=14, color=(1, 0.84, 0.08), *, straight=False):
        """Add translucent PDF Ink with flat ends, retaining editable vertices."""
        self._require()
        if not isinstance(points, (list, tuple)) or not 2 <= len(points) <= 10000:
            raise ValueError("荧光笔笔迹需要 2 到 10000 个点。")
        if not isinstance(width, (int, float)) or not math.isfinite(width) or not 1 <= width <= 100:
            raise ValueError("荧光笔宽度需在 1 到 100 pt 之间。")
        if (len(color) != 3 or any(not isinstance(c, (int, float)) or
                                  not math.isfinite(c) or not 0 <= c <= 1 for c in color)):
            raise ValueError("荧光笔颜色无效。")
        page = self.doc[index]
        bounds = page.rect * page.derotation_matrix
        validated = []
        for value in points:
            if len(value) != 2:
                raise ValueError("笔迹坐标无效。")
            x, y = value
            if (not isinstance(x, (int, float)) or not isinstance(y, (int, float)) or
                    not math.isfinite(x) or not math.isfinite(y) or
                    not bounds.x0 <= x <= bounds.x1 or not bounds.y0 <= y <= bounds.y1):
                raise ValueError("笔迹坐标超出页面或包含无效数值。")
            point = (float(x), float(y))
            if not validated or point != validated[-1]:
                validated.append(point)
        if len(validated) < 2:
            raise ValueError("请拖动鼠标画出荧光笔笔迹。")
        def edit():
            with self._unrotated_page(index) as current_page:
                annot = current_page.add_ink_annot([validated])
                annot.set_border(width=float(width))
                annot.set_colors(stroke=tuple(color))
                annot.set_opacity(0.35)
                annot.set_blendmode("Multiply")
                annot.set_info(title="PaperDesk", subject="直线荧光笔" if straight else "自由荧光笔")
                annot.update()
                self.doc.xref_set_key(annot.xref, "PaperDeskStyle", "/FlatInkV1")
                self._flat_ink_appearance(current_page, annot)
        self.mutate(edit)

    @staticmethod
    def _pdf_number(value):
        return f"{float(value):.6f}".rstrip("0").rstrip(".") or "0"

    def _annotation_appearance(self, page, annot, commands, source_bounds):
        """Install a persistent AP without painting into the page's contents.

        Both AP/BBox and Annot/Rect use PDF user space, including crop offsets.
        Keeping them identical avoids the appearance-to-rectangle scaling that
        otherwise subtly moves glyph edges. Page rotation is normalized by the
        caller; the page's PDF transformation handles top/bottom coordinates.
        """
        to_pdf = ~page.transformation_matrix
        bounds = fitz.Rect(source_bounds) * to_pdf
        box = "[" + " ".join(self._pdf_number(v) for v in bounds) + "]"
        kind, value = self.doc.xref_get_key(annot.xref, "AP/N")
        appearance = int(value.split()[0]) if kind == "xref" else self.doc.get_new_xref()
        opacity = annot.opacity if annot.opacity >= 0 else 1.
        alpha = self._pdf_number(opacity)
        self.doc.update_object(appearance,
            f"<< /Type /XObject /Subtype /Form /BBox {box} /Matrix [1 0 0 1 0 0] "
            f"/Resources << /ExtGState << /PD << /CA {alpha} /ca {alpha} /BM /Multiply >> >> >> >>")
        self.doc.update_stream(appearance, ("q\n/PD gs\n" + commands + "\nQ\n").encode("ascii"))
        self.doc.xref_set_key(annot.xref, "Rect", box)
        self.doc.xref_set_key(annot.xref, "AP/N", f"{appearance} 0 R")

    def _square_highlight_appearance(self, page, annot):
        vertices = annot.vertices or []
        if not vertices or len(vertices) % 4:
            raise ValueError("文字高亮的四边形坐标无效。")
        to_pdf = ~page.transformation_matrix
        color = annot.colors.get("stroke") or (1, .84, .08)
        commands = [" ".join(self._pdf_number(v) for v in color) + " rg"]
        bounds = fitz.Rect(vertices[0], vertices[0])
        # One compound filled path avoids darker seams at touching/overlapping
        # glyph quads. There are no Bezier curves and no added edge padding.
        for start in range(0, len(vertices), 4):
            quad = fitz.Quad(vertices[start:start + 4])
            bounds |= quad.rect
            points = [fitz.Point(vertices[start + i]) * to_pdf for i in (0, 1, 3, 2)]
            for index, point in enumerate(points):
                commands.append(f"{self._pdf_number(point.x)} {self._pdf_number(point.y)} " + ("m" if index == 0 else "l"))
            commands.append("h")
        commands.append("f")
        self._annotation_appearance(page, annot, "\n".join(commands), bounds)

    def _flat_ink_appearance(self, page, annot):
        strokes = annot.vertices or []
        points = [fitz.Point(point) for stroke in strokes for point in stroke]
        if not points:
            raise ValueError("荧光笔笔迹坐标无效。")
        width = float(annot.border.get("width", 1))
        color = annot.colors.get("stroke") or (1, .84, .08)
        commands = [f"{self._pdf_number(width)} w", "0 J", "1 j",
                    " ".join(self._pdf_number(v) for v in color) + " RG"]
        to_pdf = ~page.transformation_matrix
        for stroke in strokes:
            for index, point in enumerate(stroke):
                point = fitz.Point(point) * to_pdf
                commands.append(f"{self._pdf_number(point.x)} {self._pdf_number(point.y)} " + ("m" if index == 0 else "l"))
        commands.append("S")
        radius = width / 2
        bounds = fitz.Rect(min(p.x for p in points) - radius, min(p.y for p in points) - radius,
                           max(p.x for p in points) + radius, max(p.y for p in points) + radius)
        self._annotation_appearance(page, annot, "\n".join(commands), bounds)
        self.doc.xref_set_key(annot.xref, "RD", "null")

    @_requires_write
    def highlight_quads(self, index, quads):
        """Highlight exact original PDF quadrilaterals with square edges."""
        self._require()
        if not isinstance(quads, (list, tuple)) or not 1 <= len(quads) <= 10000:
            raise ValueError("请选择有效的文字高亮区域。")
        page = self.doc[index]
        bounds = page.rect * page.derotation_matrix
        validated = []
        for value in quads:
            try:
                quad = fitz.Quad(value)
                finite = all(math.isfinite(v) for point in quad for v in point)
                if not finite or not quad.is_convex or quad.rect.is_empty or not bounds.intersects(quad.rect):
                    raise ValueError
            except (TypeError, ValueError, RuntimeError):
                raise ValueError("文字高亮坐标无效或位于页面之外。") from None
            validated.append(quad)
        return self._add_highlight_quads(index, validated, "文字高亮")

    @_requires_write
    def highlight_region(self, index, source_rect):
        """Highlight the dragged rectangle in unrotated page coordinates."""
        self._require()
        rect = fitz.Rect(source_rect)
        if not all(math.isfinite(v) for v in rect):
            raise ValueError("区域高亮坐标无效。")
        rect = self._valid_rect(self.doc[index], rect)
        return self._add_highlight_quads(index, [rect.quad], "区域高亮")

    def _add_highlight_quads(self, index, quads, subject):
        def edit():
            with self._unrotated_page(index) as current_page:
                annot = current_page.add_highlight_annot(quads)
                annot.set_colors(stroke=(1, .84, .08))
                annot.set_opacity(.4)
                annot.set_blendmode("Multiply")
                annot.set_info(title="PaperDesk", subject=subject)
                annot.update()
                self.doc.xref_set_key(annot.xref, "PaperDeskStyle", "/SquareHighlightV1")
                self._square_highlight_appearance(current_page, annot)
                return annot.xref
        return self.mutate(edit)

    @_requires_write
    def highlight(self, index, rect):
        self._require()
        page = self.doc[index]
        rect = self._valid_rect(page, rect)
        # One quad per intersecting word gives line-aware highlights; a rectangle is
        # retained for image-only scans where the user deliberately marks a region.
        words = page.get_text("words")
        quads = [fitz.Rect(w[:4]).quad for w in words if fitz.Rect(w[:4]).intersects(rect)]
        return self.highlight_quads(index, quads or [rect.quad])

    @_requires_write
    def update_annotation_content(self, index, xref, text):
        """Update comments without reverting our AP to MuPDF's rounded caps."""
        self._require()
        def edit():
            with self._unrotated_page(index) as page:
                annot = page.load_annot(xref)
                style = self.doc.xref_get_key(xref, "PaperDeskStyle")[1]
                annot.set_info(content=text)
                annot.update()
                if style == "/SquareHighlightV1":
                    self._square_highlight_appearance(page, annot)
                elif style == "/FlatInkV1":
                    self._flat_ink_appearance(page, annot)
        self.mutate(edit)

    @_requires_write
    def add_note(self, index, point, text):
        self._require()
        if not text.strip():
            raise ValueError("请输入批注内容。")
        def edit():
            with self._unrotated_page(index) as current_page:
                annot = current_page.add_text_annot(fitz.Point(point), text, icon="Comment")
                annot.set_info(title="PaperDesk", content=text)
                annot.update()
        self.mutate(edit)

    @staticmethod
    def _image_vector(path=None, image_bytes=None):
        if (path is None) == (image_bytes is None):
            raise ValueError('请提供一种图片来源。')
        if path is not None:
            with open(path, 'rb') as stream:
                data = stream.read(32*1024*1024+1)
        else:
            if not isinstance(image_bytes, (bytes, bytearray, memoryview)):
                raise ValueError('图片数据无效。')
            data = bytes(image_bytes)
        if not data or len(data) > 32*1024*1024:
            raise ValueError('图片为空或超过 32 MB。')
        try:
            raster = fitz.Pixmap(data)
            if raster.width*raster.height > 16_000_000:
                raise ValueError('图片像素过多，请缩小至 1600 万像素以内。')
            if raster.colorspace is None:
                raise ValueError('图片没有可用颜色。')
            if raster.colorspace.n not in (1, 3):
                raster = fitz.Pixmap(fitz.csRGB, raster)
            with fitz.open() as image_doc:
                image_page=image_doc.new_page(width=raster.width,height=raster.height)
                image_page.insert_image(image_page.rect,pixmap=raster)
                pdf=image_doc.tobytes(deflate=True)
            source = {'format':'image', 'pixel_width':raster.width, 'pixel_height':raster.height,
                      'sha256':hashlib.sha256(data).hexdigest()}
            return fitz.open(stream=pdf, filetype='pdf'), source
        except (RuntimeError, fitz.FileDataError) as error:
            raise ValueError('图片数据无法读取。') from error

    @staticmethod
    def _image_rotation(value):
        if type(value) is not int or value not in (0,90,180,270):
            raise ValueError('图片方向须为 0、90、180 或 270 度。')
        return value

    def _place_image_vector(self, page, rect, vector, image_rotation):
        previous={x[0] for x in page.get_xobjects() if not x[2]}
        page_rotation=page.rotation
        try:
            page.set_rotation(0)
            # Positive show_pdf_page rotation is counter-clockwise. The host
            # supplies the page's clockwise /Rotate for a newly pasted image.
            # Keep the original pixels; only the Form placement is rotated.
            page.show_pdf_page(rect,vector,0,keep_proportion=True,overlay=True,rotate=image_rotation)
        finally:
            page.set_rotation(page_rotation)
        return objects.placement_after(page,previous)

    @staticmethod
    def _fit_image_rect(page, rect, vector, image_rotation=0):
        rect = objects.strict_rect(page, rect)
        natural = vector[0].rect
        width,height=natural.width,natural.height
        if image_rotation in (90,270):width,height=height,width
        ratio = min(rect.width/width, rect.height/height)
        width, height = width*ratio, height*ratio
        center = (rect.tl+rect.br)/2
        return fitz.Rect(center.x-width/2, center.y-height/2, center.x+width/2, center.y+height/2)

    @_requires_write
    def insert_image(self, index, rect, path=None, *, image_bytes=None, expected_revision=None,
                     image_rotation=0):
        self._check_revision(expected_revision)
        image_rotation=self._image_rotation(image_rotation)
        vector, source = self._image_vector(path, image_bytes)
        source['image_rotation']=image_rotation
        with vector:
            rect = self._fit_image_rect(self.doc[index], rect, vector,image_rotation)
            def edit():
                xref = self._place_image_vector(self.doc[index], rect, vector,image_rotation)
                return objects.tag(self.doc, xref, 'image', rect, source)['id']
            object_id = self.mutate(edit)
        return next(o for o in self.owned_objects(index) if o['id'] == object_id)

    def images_at(self, index, point):
        self._require()
        point = fitz.Point(point)
        key = (id(self.doc), self.revision, index)
        if getattr(self, '_image_hits_key', None) != key:
            try:
                native, calls = image_placements.placements(self.doc,index,self.revision)
            except ValueError:
                native, calls = [], {}
            hits = [(h['start'],h) for h in native]
            for h in self.owned_objects(index):
                if h['kind'] == 'image' and h['supported']:
                    hits.append((calls.get(('/'+h['name']).encode(), -1),h))
            self._image_hits = [h for _,h in sorted(hits,key=lambda item:item[0],reverse=True)]
            self._image_hits_key = key
        return [deepcopy(h) for h in self._image_hits if image_placements.contains(h, point)]

    def image_at(self, index, point):
        matches = self.images_at(index, point)
        if matches:
            return matches[0]
        if any(fitz.Point(point) in fitz.Rect(i['bbox']) for i in self.doc[index].get_image_info()):
            return {'kind':'native-image','page':index,'revision':self.revision,'supported':False,
                    'reason':'此处的图片无法与页面绘制指令单独分离。'}
        return None

    @_requires_write
    def transform_image(self, handle, target_rect, expected_revision=None):
        self._check_revision(handle.get('revision'));self._check_revision(expected_revision)
        if handle.get('kind')=='image':return self.transform_object(handle,target_rect,expected_revision)
        if not handle.get('supported'):raise ValueError(handle.get('reason','图片不能安全编辑。'))
        actual = self._native_image_handle(handle)
        target=objects.strict_rect(self.doc[actual['page']],target_rect)
        affine=objects.affinity(fitz.Rect(actual['rect']),target)
        if actual.get('direct'):
            return self.mutate(lambda: image_placements.move_group(
                self.doc,actual,affine,target,self.revision+1))
        def edit():
            with self._unrotated_page(actual['page']) as page:
                obj=objects.adopt_image(self.doc,actual)
                t=page.transformation_matrix
                matrix=objects.matrix_value(self.doc,obj['xref'])*t*affine*~t
                self.doc.xref_set_key(obj['xref'],'Matrix',objects.pdf_array(matrix))
                objects.tag(self.doc,obj['xref'],'image',target,obj['source'],obj['id'])
                return obj['id']
        object_id=self.mutate(edit)
        return next(o for o in self.owned_objects(actual['page']) if o['id']==object_id)

    def _native_image_handle(self, handle):
        candidates, _ = image_placements.placements(self.doc,handle['page'],self.revision)
        for actual in candidates:
            if all(actual[key] == handle.get(key) for key in ('id','xref','content_digest')):
                return actual
        raise ValueError('原图片已变化，请重新选择。')

    @_requires_write
    def delete_object(self, handle):
        """Remove the selected image invocation or authored text box at its paint position."""
        if handle.get('revision') is None:
            raise ValueError('请重新选择对象。')
        self._check_revision(handle['revision'])
        page = self.doc[handle['page']]
        kind = handle['kind']
        if kind == 'native-image':
            obj = self._native_image_handle(handle)
            pos = obj.get('draw_start',obj['start'])
            data = page.read_contents()
            calls = [op for op in objects.operations(data) if op.start == pos and op.op == b'Do']
        elif kind in ('text','image'):
            obj = self._owned_handle(handle)
            if obj['kind'] != kind:
                raise ValueError('对象类型已变化，请重新选择。')
            data = page.read_contents()
            calls = [op for op in objects.operations(data)
                     if op.op == b'Do' and op.args == (('/'+obj['name']).encode(),)]
        else:
            raise ValueError('请选择图片或文本框。')
        if len(calls) != 1:
            raise ValueError('无法单独定位所选对象。')
        def edit():
            objects.omit_operations(page,data,calls)
            if kind != 'native-image':
                objects.set_page_xobject(self.doc,page,obj['name'],'null')
        self.mutate(edit)

    @_requires_write
    def delete_text_block(self, index, block_index, source_rect, expected_revision):
        """Delete only the text-show operators belonging to the chosen native paragraph."""
        if expected_revision is None:
            raise ValueError('请重新选择原文文本框。')
        self._check_revision(expected_revision)
        page = self.doc[index]
        box = objects.strict_rect(page,source_rect)
        flags = fitz.TEXTFLAGS_RAWDICT & ~fitz.TEXT_PRESERVE_IMAGES
        blocks = page.get_text('rawdict',flags=flags)['blocks']
        if not 0 <= block_index < len(blocks) or blocks[block_index].get('type') != 0:
            raise ValueError('原文文本框已变化，请重新选择。')
        from text_geometry import PageTextGeometry, TextParagraph
        block = blocks[block_index]
        columns = PageTextGeometry._columns(block['lines'])
        selected = []
        for lines in columns:
            paragraph = TextParagraph(block if len(columns)==1 else {'lines':lines})
            if (box + (-.5,-.5,.5,.5)).contains(paragraph.source_bbox):
                selected.append((lines, paragraph.source_bbox))
        if len(selected) != 1:
            raise ValueError('请重新选择完整的原文文本框。')
        lines, bounds = selected[0]
        from math_text_recovery import recover_math_text
        region = {'blocks':[{'lines':lines}]}
        if recover_math_text(page,region) is not region:
            raise ValueError('此块含数学字体或公式，请使用公式编辑。')
        origins = Counter((s['font'],tuple(c['origin'])) for line in lines for s in line['spans']
                          for c in s['chars'] if not c.get('synthetic') and not c['c'].isspace())
        plan = objects.native_plan(self.doc,index,bounds,expected_origins=origins)
        ops = objects.operations(plan['data'])
        ranges = iter(plan['groups'])
        group = next(ranges,None)
        remove = []
        for op in ops:
            if group and op.start >= group[1]:
                group = next(ranges,None)
            if group and op.start >= group[2] and op.op in (b'Tj',b'TJ',b"'",b'"'):
                remove.append(op)
        if not remove:
            raise ValueError('未找到所选原文。')
        before = objects.checked_pixmap(page)
        def edit():
            objects.omit_operations(page,plan['data'],remove)
            if not objects.outside_equal(before,objects.checked_pixmap(page),box*page.rotation_matrix):
                raise ValueError('删除涉及框外内容，已恢复原页。')
        self.mutate(edit)

    @_requires_write
    def replace_owned_image(self, handle, path=None, *, image_bytes=None, image_rotation=None):
        self._check_revision(handle.get('revision'))
        matches=[o for o in objects.list_owned(self.doc,handle['page'],self.revision,verify=False)
                 if o['id']==handle.get('id') and o['xref']==handle.get('xref')]
        if len(matches)!=1:raise ValueError('图片对象已变化，请重新选择。')
        obj=matches[0]
        if obj['digest']!=objects.content_digest(self.doc,obj['xref']):raise ValueError('图片内容已变化，无法安全替换。')
        objects.exclusive_placement(self.doc,obj['page'],obj['xref'],obj['name'],allow_shared_pages=True)
        if obj['kind']!='image':raise ValueError('请选择独立图片对象。')
        image_rotation=self._image_rotation(obj['source'].get('image_rotation',0) if image_rotation is None else image_rotation)
        vector,source=self._image_vector(path,image_bytes)
        source['image_rotation']=image_rotation
        with vector:
            rect=self._fit_image_rect(self.doc[obj['page']],obj['rect'],vector,image_rotation)
            def edit():
                target=objects.clone_placement_for_page(self.doc,obj)
                self._replace_placement(target,lambda p:self._place_image_vector(p,rect,vector,image_rotation),source,rect)
            self.mutate(edit)
        return next(o for o in self.owned_objects(obj['page']) if o['id']==obj['id'])

    @_requires_write
    def replace_image(self, index, rect, path, handle=None):
        self._require()
        page = self.doc[index]
        rect = self._valid_rect(page, rect)
        objects.check_no_redactions(page)
        owned = self.owned_objects(index)
        native, _ = image_placements.placements(self.doc, index, self.revision)
        matches = [obj for obj in owned + native
                   if obj['kind'] in ('image', 'native-image')
                   and all(abs(a-b) < .05 for a,b in zip(obj['rect'], rect))]
        if handle is not None:
            self._check_revision(handle.get('revision'))
            matches = [m for m in matches if m['id'] == handle.get('id')
                       and m.get('content_digest') == handle.get('content_digest')]
            if len(matches) != 1:
                raise ValueError('图片已变化，请重新选择。')
        if len(matches) > 1:
            raise ValueError('此处有重叠图片，请从未重叠部分选择。')
        if matches and matches[0]['kind'] == 'image':
            return self.replace_owned_image(matches[0], path)
        if matches:
            # Isolate one top-level placement so neighbors keep their original
            # pixels and paint order, even if their rectangles overlap.
            vector, source = self._image_vector(path)
            with vector:
                target = self._fit_image_rect(page, rect, vector, 0)
                source['image_rotation'] = 0
                def edit_placement():
                    with self._unrotated_page(index):
                        if matches[0].get('direct'):
                            return image_placements.replace_group(self.doc,matches[0],target,vector)
                        obj = objects.adopt_image(self.doc, matches[0])
                        self._replace_placement(obj, lambda p: self._place_image_vector(p, target, vector, 0),
                                                source, target)
                return self.mutate(edit_placement)
        self._protect_owned(index, rect)
        if sum(objects.intersects(i['bbox'], rect) for i in page.get_image_info()) > 1:
            raise ValueError('选区包含多张图片，无法单独替换。')
        # Fallback for a single image that cannot be isolated as a placement.
        def edit():
            with self._unrotated_page(index) as page:
                page.add_redact_annot(rect, fill=False, cross_out=False)
                page.apply_redactions(images=2, graphics=0, text=1)
                page.insert_image(rect, filename=str(path), keep_proportion=True, overlay=True)
        self.mutate(edit)

    @_requires_write
    def add_ocr_layer(self, index, lines):
        self._require()
        def edit():
            page = self.doc[index]
            for line in lines:
                text = line["text"].strip()
                if not text:
                    continue
                rect = self._valid_rect(page, line["rect"])
                rotate = int(line.get("rotate", page.rotation))
                effective_height = rect.width if rotate in (90, 270) else rect.height
                size = max(4, min(72, effective_height / 1.35))
                markup, css, archive = self._html_text(text, size, (0, 0, 0), "china-s")
                self._place_html(page, rect, markup, css, archive, rotate, True, shrink=True)
        self.mutate(edit)
