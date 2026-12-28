"""Atomic saving contracts. All files are isolated fixtures, never user PDFs."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

import pymupdf as fitz

from engine import PDFEngine, PdfAccessError, SavePathError


@contextmanager
def deny_replace(path):
    """Hold the actual Windows file open without FILE_SHARE_DELETE."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                  wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.CreateFileW(str(path), 0x80000000, 3, None, 3, 0x80, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        kernel.CloseHandle(handle)


class SavingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary.name).resolve()
        self.source = self.directory / "original.pdf"
        with fitz.open() as doc:
            doc.new_page().insert_text((40, 60), "Original text")
            doc.new_page().insert_text((40, 60), "Second page")
            doc.save(self.source)
        self.engine = PDFEngine()
        self.engine.open(self.source)

    def tearDown(self):
        if self.engine.doc is not None:
            self.engine.doc.close()
        self.temporary.cleanup()

    def edit(self, message="Saved note"):
        self.engine.add_note(0, (100, 120), message)

    def state(self):
        return (id(self.engine.doc), self.engine.path, self.engine.source_path,
                self.engine.dirty, self.engine.revision, list(self.engine._undo),
                list(self.engine._redo), self.engine._source_fingerprint)

    def assert_no_temporary(self):
        self.assertEqual(list(self.directory.glob(".paperdesk-*")), [])

    def test_overwrite_preserves_live_doc_and_history(self):
        original = self.source.read_bytes()
        self.edit()
        document = self.engine.doc
        page = document[0]
        revision = self.engine.revision
        history = list(self.engine._undo)
        self.assertEqual(self.engine.save(), str(self.source))
        self.assertIs(self.engine.doc, document)
        self.assertIn("Original text", page.get_text())
        self.assertEqual(self.engine.revision, revision)
        self.assertEqual(self.engine._undo, history)
        self.assertFalse(self.engine.dirty)
        self.assertNotEqual(self.source.read_bytes(), original)
        self.assertTrue(self.engine.verify_source_unchanged())
        with fitz.open(self.source) as saved:
            self.assertEqual(next(saved[0].annots()).info["content"], "Saved note")
        self.edit("Second save")
        self.engine.save()
        self.assertTrue(self.engine.verify_source_unchanged())
        with fitz.open(self.source) as saved:
            self.assertEqual(len(list(saved[0].annots())), 2)
        self.assert_no_temporary()

    def test_clean_save_same_path_does_not_rewrite(self):
        before = self.source.stat().st_mtime_ns, self.source.read_bytes()
        with patch.object(fitz.Document, "save", side_effect=AssertionError("Unexpected rewrite")):
            self.engine.save()
            self.engine.save(self.source)
        self.assertEqual(before, (self.source.stat().st_mtime_ns, self.source.read_bytes()))

    def test_new_document_requires_path_then_becomes_current(self):
        self.engine.new()
        with self.assertRaisesRegex(ValueError, "保存位置"):
            self.engine.save()
        target = self.directory / "new.pdf"
        self.engine.save(target)
        self.assertEqual(self.engine.path, str(target))
        self.assertEqual(self.engine.source_path, str(target))
        self.assertFalse(self.engine.dirty)
        self.engine.save()

    def test_copy_keeps_current_path_dirty_and_undo_redo(self):
        self.edit()
        self.engine.undo()
        self.engine.redo()
        before = self.state()
        original = self.source.read_bytes()
        target = self.directory / "copy.pdf"
        self.assertEqual(self.engine.save_copy(target), str(target))
        self.assertEqual(before, self.state())
        self.assertEqual(original, self.source.read_bytes())
        with fitz.open(target) as copied:
            self.assertEqual(next(copied[0].annots()).info["content"], "Saved note")

    def test_clean_copy_stays_clean_and_unnamed_copy_stays_unnamed(self):
        self.engine.save_copy(self.directory / "clean-copy.pdf")
        self.assertFalse(self.engine.dirty)
        self.assertEqual(self.engine.path, str(self.source))
        self.engine.new()
        self.engine.save_copy(self.directory / "unnamed-copy.pdf")
        self.assertEqual(self.engine.path, "")
        self.assertEqual(self.engine.source_path, "")
        self.assertTrue(self.engine.dirty)

    def test_save_as_switches_current_and_original_stays_intact(self):
        original = self.source.read_bytes()
        self.edit()
        target = self.directory / "save-as.pdf"
        target.write_bytes(original)
        self.engine.save(target)
        self.assertEqual(self.engine.path, str(target))
        self.assertEqual(self.engine.source_path, str(target))
        self.assertEqual(self.source.read_bytes(), original)
        self.source.write_bytes(b"Changed externally after Save As")
        self.edit("Next current save")
        self.engine.save()
        self.assertTrue(self.engine.verify_source_unchanged())
        with fitz.open(target) as saved:
            self.assertEqual(len(list(saved[0].annots())), 2)

    def test_copy_and_subset_export_cannot_replace_current(self):
        original = self.source.read_bytes()
        with self.assertRaisesRegex(ValueError, "另一个文件名"):
            self.engine.save_copy(self.source)
        with self.assertRaisesRegex(ValueError, "另一个文件名"):
            self.engine.export_pages([0], self.source)
        self.assertEqual(original, self.source.read_bytes())

    def test_same_size_and_mtime_external_change_is_detected(self):
        saved_stat = self.source.stat()
        original = self.source.read_bytes()
        changed = original.replace(b"%PDF-1.7", b"%PDF-1.6", 1)
        self.assertNotEqual(original, changed)
        self.source.write_bytes(changed)
        os.utime(self.source, ns=(saved_stat.st_atime_ns, saved_stat.st_mtime_ns))
        self.edit()
        before = self.state()
        with self.assertRaisesRegex(SavePathError, "^原 PDF 已被其他程序修改。已保留磁盘上的版本。$"):
            self.engine.save()
        self.assertEqual(before, self.state())
        self.assertEqual(changed, self.source.read_bytes())
        # The retained edits can still be recovered to a different file.
        self.engine.save(self.directory / "recovered.pdf")
        self.assertFalse(self.engine.dirty)

    def test_deleted_source_is_reported_missing_on_clean_save(self):
        self.source.unlink()
        with self.assertRaisesRegex(SavePathError, "^在原位置找不到 PDF，文件可能已移动或删除。$"):
            self.engine.save()
        self.assertFalse(self.source.exists())

    def test_moved_source_can_be_recovered_by_copy_then_save_as(self):
        self.edit()
        before = self.state()
        original = self.source.read_bytes()
        moved = self.source.with_name("moved.pdf")
        self.source.rename(moved)
        with self.assertRaisesRegex(SavePathError, "^在原位置找不到 PDF，文件可能已移动或删除。$"):
            self.engine.save()
        self.assertFalse(self.source.exists())
        self.assertEqual(self.state(), before)
        copy = self.directory / "draft-copy.pdf"
        self.engine.save_copy(copy)
        self.assertEqual(self.state(), before)
        with fitz.open(copy) as doc:
            self.assertEqual(next(doc[0].annots()).info["content"], "Saved note")
        saved = self.directory / "recovered.pdf"
        self.engine.save(saved)
        self.assertEqual(self.engine.path, str(saved))
        self.assertFalse(self.engine.dirty)
        self.assertEqual(moved.read_bytes(), original)
        self.assert_no_temporary()

    def test_external_replacement_immediately_before_commit_preserves_draft(self):
        self.edit()
        before = self.state()
        external = self.directory / "external.pdf"
        external.write_bytes(b"external revision")

        def replace_at_commit(stage, temporary, target):
            if stage == "before_replace":
                os.replace(external, target)

        with patch.object(self.engine, "_atomic_save_stage", replace_at_commit):
            with self.assertRaises(SavePathError):
                self.engine.save()
        self.assertEqual(self.source.read_bytes(), b"external revision")
        self.assertEqual(self.state(), before)
        self.assert_no_temporary()

    def test_new_destination_race_at_publish_does_not_replace_other_file(self):
        self.edit()
        before = self.state()
        target = self.directory / "new.pdf"
        method = "rename" if os.name == "nt" else "link"
        publish = getattr(os, method)

        def competing_publish(temp, path):
            path.write_bytes(b"newly created elsewhere")
            return publish(temp, path)

        with patch.object(os, method, competing_publish):
            with self.assertRaises(SavePathError):
                self.engine.save(target)
        self.assertEqual(target.read_bytes(), b"newly created elsewhere")
        self.assertEqual(self.state(), before)
        self.assert_no_temporary()

    def test_change_during_save_is_not_overwritten(self):
        self.edit()
        before = self.state()
        external = self.source.read_bytes() + b"\n% another application's save\n"
        native_save = fitz.Document.save

        def changing_save(document, filename, **options):
            result = native_save(document, filename, **options)
            self.source.write_bytes(external)
            return result

        with patch.object(fitz.Document, "save", changing_save):
            with self.assertRaisesRegex(ValueError, "保存期间"):
                self.engine.save()
        self.assertEqual(external, self.source.read_bytes())
        self.assertEqual(before, self.state())
        self.assert_no_temporary()

    def test_new_target_appearing_during_save_is_not_overwritten(self):
        target = self.directory / "created-concurrently.pdf"
        before = self.state()
        native_save = fitz.Document.save

        def changing_save(document, filename, **options):
            result = native_save(document, filename, **options)
            target.write_bytes(b"Someone else's new file")
            return result

        with patch.object(fitz.Document, "save", changing_save):
            with self.assertRaisesRegex(ValueError, "保存期间"):
                self.engine.save(target)
        self.assertEqual(target.read_bytes(), b"Someone else's new file")
        self.assertEqual(before, self.state())
        self.assert_no_temporary()

    def test_replace_failure_leaves_original_and_draft_unchanged(self):
        self.edit()
        before = self.state()
        original = self.source.read_bytes()
        with patch("engine.os.replace", side_effect=PermissionError("fixture locked")):
            with self.assertRaises(PermissionError):
                self.engine.save()
        self.assertEqual(original, self.source.read_bytes())
        self.assertEqual(before, self.state())
        self.assert_no_temporary()
        self.engine.save()

    def test_saved_objects_keep_xrefs_for_live_selection(self):
        # Leave an unreachable object before the annotation: garbage>=2 would
        # compact this gap and invalidate a selected annotation's xref.
        unused = self.engine.doc.get_new_xref()
        self.engine.doc.update_object(unused, "<< /Unused true >>")
        self.edit()
        page = self.engine.doc[0]
        annotation = next(page.annots())
        identity = page.xref, annotation.xref
        self.engine.save()
        self.assertEqual(identity, (self.engine.doc[0].xref, next(self.engine.doc[0].annots()).xref))
        self.assertEqual(annotation.info["content"], "Saved note")
        self.engine.save_copy(self.directory / "xref-copy.pdf")
        self.assertEqual(identity, (self.engine.doc[0].xref, next(self.engine.doc[0].annots()).xref))

    def test_invalid_temporary_file_is_never_committed(self):
        self.edit()
        before = self.state()
        original = self.source.read_bytes()

        def broken_save(document, filename, **options):
            Path(filename).write_bytes(b"An interrupted PDF write")

        with patch.object(fitz.Document, "save", broken_save):
            with self.assertRaises(Exception) as failure:
                self.engine.save()
        self.assertNotIsInstance(failure.exception, SavePathError)
        self.assertEqual(original, self.source.read_bytes())
        self.assertEqual(before, self.state())
        self.assert_no_temporary()

    @unittest.skipUnless(os.name == "nt", "Actual Windows sharing and read-only semantics")
    def test_real_file_lock_and_read_only_fail_without_data_loss(self):
        self.edit()
        original = self.source.read_bytes()
        before = self.state()
        with deny_replace(self.source):
            with self.assertRaises(SavePathError) as failure:
                self.engine.save()
        self.assertIsInstance(failure.exception, PermissionError)
        self.assertEqual(before, self.state())
        self.assertEqual(original, self.source.read_bytes())
        os.chmod(self.source, stat.S_IREAD)
        try:
            with self.assertRaises(PermissionError):
                self.engine.save()
        finally:
            os.chmod(self.source, stat.S_IREAD | stat.S_IWRITE)
        self.assertEqual(before, self.state())
        self.assertEqual(original, self.source.read_bytes())
        self.assert_no_temporary()
        self.engine.save()

    def encrypted_source(self, user="reader", permissions=None, encryption=fitz.PDF_ENCRYPT_AES_256):
        path = self.directory / "encrypted.pdf"
        if permissions is None:
            permissions = fitz.PDF_PERM_MODIFY | fitz.PDF_PERM_PRINT
        with fitz.open() as document:
            document.new_page().insert_text((40, 60), "Protected text")
            document.new_page()
            document.save(path, encryption=encryption,
                          user_pw=user, owner_pw="distinct-owner", permissions=permissions)
        return path

    def assert_encryption(self, path, user="reader", permission=None):
        with fitz.open(path) as saved:
            self.assertEqual(saved.authenticate(user), 2)
            self.assertIsNotNone(saved.metadata["encryption"])
            self.assertIn("Protected text", saved[0].get_text())
            if permission is not None:
                self.assertEqual(saved.permissions, permission)
            self.assertEqual(saved.authenticate("distinct-owner"), 4)

    def test_encryption_permissions_and_distinct_owner_survive_history_save_copy_export(self):
        path = self.encrypted_source()
        self.engine.open(path, "reader")
        permission = self.engine.doc.permissions
        self.edit()
        self.engine.undo()
        self.engine.redo()
        raster = self.engine.doc[0].get_pixmap().samples
        self.engine.save()
        self.assert_encryption(path, permission=permission)
        self.assertEqual(raster, self.engine.doc[0].get_pixmap().samples)
        self.assertIn("Protected text", self.engine.extract_text(0))
        self.edit("Second encrypted save")
        self.engine.save()
        self.assert_encryption(path, permission=permission)
        self.engine.undo()
        self.engine.save()
        self.assertEqual(raster, self.engine.doc[0].get_pixmap().samples)
        self.assert_encryption(path, permission=permission)
        self.engine.save_copy(self.directory / "encrypted-copy.pdf")
        self.assert_encryption(self.directory / "encrypted-copy.pdf", permission=permission)
        self.assertIn("Protected text", self.engine.extract_text(0))
        self.engine.export_pages([0], self.directory / "encrypted-export.pdf")
        self.assert_encryption(self.directory / "encrypted-export.pdf", permission=permission)

    def test_restricted_user_rejected_owner_can_save_without_removing_restrictions(self):
        path = self.encrypted_source(permissions=fitz.PDF_PERM_PRINT)
        before = self.state()
        with self.assertRaisesRegex(ValueError, "未授权修改"):
            self.engine.open(path, "reader")
        self.assertEqual(before, self.state())
        self.engine.open(path, "distinct-owner")
        permission = self.engine.doc.permissions
        self.edit()
        self.engine.save()
        self.assert_encryption(path, permission=permission)
        with self.assertRaisesRegex(ValueError, "未授权修改"):
            PDFEngine().open(path, "reader")

    def test_empty_user_password_still_preserves_owner_restrictions(self):
        path = self.encrypted_source(user="", permissions=fitz.PDF_PERM_PRINT)
        with self.assertRaisesRegex(ValueError, "未授权修改"):
            self.engine.open(path)
        self.engine.open(path, "distinct-owner")
        permission = self.engine.doc.permissions
        self.edit()
        self.engine.save()
        self.assert_encryption(path, user="", permission=permission)

    def test_read_only_authentication_and_switching_documents(self):
        for reader in ("reader", ""):
            with self.subTest(empty_password=not reader):
                path = self.encrypted_source(user=reader, permissions=fitz.PDF_PERM_PRINT)
                self.edit()
                previous = self.state()
                for password, readonly in ((reader, False), ("invalid", True)):
                    with self.assertRaises(PdfAccessError):
                        self.engine.open(path, password, read_only=readonly)
                    self.assertEqual(previous, self.state())
                    self.assertFalse(self.engine.read_only)
                if reader:
                    with self.assertRaises(PdfAccessError):
                        self.engine.open(path, read_only=True)
                self.engine.open(path, reader, read_only=True)
                self.assertTrue(self.engine.read_only)
                self.assertFalse(self.engine.dirty or self.engine.can_undo or self.engine.can_redo)
                self.assertIn("Protected text", self.engine.extract_text(0))
                self.assertFalse(self.engine.render(0).is_unicolor)
                previous = self.state()
                with self.assertRaises(PdfAccessError):
                    self.engine.open(path, "invalid")
                self.assertTrue(self.engine.read_only)
                self.assertEqual(previous, self.state())
                self.engine.open(path, "distinct-owner")
                self.assertFalse(self.engine.read_only)
                self.edit()
                self.assertTrue(self.engine.can_undo)

    def test_read_only_rejects_writes_before_history_disk_or_callback(self):
        self.engine.open(self.source, read_only=True)
        before = self.state()
        disk = self.source.read_bytes()
        dest = self.directory / "forbidden.pdf"
        writes = [
            (self.engine.save, ()), (self.engine.save, (dest,)), (self.engine.save_copy, (dest,)),
            (self.engine.export_pages, ([0], dest)), (self.engine.undo, ()), (self.engine.redo, ()),
            (self.engine.mutate, (lambda: self.fail("callback ran"),)),
            (self.engine.rotate, ([0],)), (self.engine.add_blank, (0,)), (self.engine.reorder, ([0,1],)),
            (self.engine.insert_pdf, (dest,0)), (self.engine.delete_pages, ([1],)),
            (self.engine.set_section, (0,"Section")), (self.engine.add_note, (0,(10,10),"note")),
            (self.engine.highlight_region, (0,(10,10,20,20))), (self.engine.add_ocr_layer, (0,[])),
            (self.engine.add_text,(0,(10,10,80,40),"new")), (self.engine.insert_image,(0,(10,10,80,40),dest)),
            (self.engine.insert_formula,(0,(10,10,80,40),b"",{})),
        ]
        for method, args in writes:
            with self.subTest(method=method.__name__), self.assertRaisesRegex(ValueError,"只读"):
                method(*args)
        self.assertEqual(before,self.state())
        self.assertFalse(dest.exists())
        self.assertEqual(disk,self.source.read_bytes())
        self.engine.restore_recovery(disk)
        self.assertFalse(self.engine.read_only)
        self.engine.open(self.source,read_only=True)
        self.engine.new()
        self.assertFalse(self.engine.read_only)

    def test_preview_snapshot_keep_does_not_change_live_encryption(self):
        path = self.encrypted_source()
        self.engine.open(path, "reader")
        self.edit()
        preview = self.directory / "render-snapshot.pdf"
        self.engine.doc.save(preview, encryption=fitz.PDF_ENCRYPT_KEEP)
        data = self.engine.doc.tobytes(encryption=fitz.PDF_ENCRYPT_KEEP)
        with fitz.open(stream=data, filetype="pdf") as ocr:
            self.assertTrue(ocr.authenticate("reader"))
            self.assertIn("Protected text", ocr[0].get_text())
        self.engine.save()
        self.assert_encryption(path, permission=self.engine._permissions)

    def test_older_encryption_methods_keep_passwords_and_content(self):
        for method in [fitz.PDF_ENCRYPT_AES_128, fitz.PDF_ENCRYPT_RC4_128]:
            with self.subTest(encryption=method):
                path = self.encrypted_source(encryption=method)
                self.engine.open(path, "reader")
                encryption = self.engine.doc.metadata["encryption"]
                self.edit()
                self.engine.save()
                self.engine.undo()
                self.engine.save()
                self.assert_encryption(path, permission=self.engine._permissions)
                with fitz.open(path) as saved:
                    saved.authenticate("reader")
                    self.assertEqual(encryption, saved.metadata["encryption"])

    def test_overwrite_keeps_math_raster_and_unicode_exact(self):
        self.engine.new()
        formula = "∑ ∫ ∞ ≤ ≥ ≠ α β γ √ → ℝ 𝑥 𝒜 𝛼 ⊗ ∂ ∇ ² ₁"
        self.engine.add_text(0, [30, 30, 570, 160], formula, size=18)
        path = self.directory / "math-source.pdf"
        self.engine.save(path)
        self.engine.open(path)
        clip = fitz.Rect(20, 20, 580, 170)
        before = self.engine.doc[0].get_pixmap(matrix=fitz.Matrix(2.125, 2.125), clip=clip).samples
        self.engine.add_text(0, [30, 250, 500, 310], "Edit outside original formula", size=14)
        self.engine.save()
        with fitz.open(path) as saved:
            after = saved[0].get_pixmap(matrix=fitz.Matrix(2.125, 2.125), clip=clip).samples
            self.assertEqual(before, after)
            self.assertIn("𝛼", saved[0].get_text())
        self.engine.undo()
        self.assertTrue(self.engine.dirty)
        self.engine.save()
        with fitz.open(path) as saved:
            self.assertEqual(before, saved[0].get_pixmap(matrix=fitz.Matrix(2.125, 2.125), clip=clip).samples)
            self.assertNotIn("Edit outside", saved[0].get_text())


if __name__ == "__main__":
    unittest.main()
