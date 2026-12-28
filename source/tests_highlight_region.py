"""Check exact rectangle coverage, native objects and translated-page compositing."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pymupdf as fitz

from engine import PDFEngine
from parallel_page import compose_translated_page
from parallel_segments import extract_page_segments


def diff_box(a, b):
    first, second = a.samples, b.samples
    left, top, right, bottom = a.width, a.height, 0, 0
    for y in range(a.height):
        offset = y * a.stride
        row = first[offset:offset + a.stride]
        other = second[offset:offset + b.stride]
        if row != other:
            positions = [i // a.n for i, (p, q) in enumerate(zip(row, other)) if p != q]
            left, right = min(left, positions[0]), max(right, positions[-1] + 1)
            top, bottom = min(top, y), y + 1
    return left, top, right, bottom


class RegionHighlightTests(unittest.TestCase):
    def test_cropped_rotated_pages_save_reopen_and_undo(self):
        with TemporaryDirectory() as temp:
            for rotation in (0, 90, 180, 270):
                with self.subTest(rotation=rotation):
                    source = Path(temp) / f'source-{rotation}.pdf'
                    target = Path(temp) / f'saved-{rotation}.pdf'
                    with fitz.open() as doc:
                        page = doc.new_page(width=320, height=250)
                        page.set_cropbox((24, 16, 296, 224))
                        picture = fitz.Pixmap(fitz.csRGB, 12, 12, bytes((95, 136, 177)) * 144, False)
                        page.insert_image((100, 50, 172, 122), pixmap=picture)
                        page.insert_text((30, 77), 'abcdefg', fontsize=18)
                        page.set_rotation(rotation)
                        doc.save(source)
                    eng = PDFEngine()
                    eng.open(source)
                    try:
                        page = eng.doc[0]
                        rect = fitz.Rect(55, 55, 145, 101)
                        matrix = fitz.Matrix(2, 2)
                        expected = tuple((rect * page.rotation_matrix * matrix).irect)
                        before = page.get_pixmap(matrix=matrix)
                        glyphs = page.get_texttrace()
                        contents = page.read_contents()
                        image = eng.doc.extract_image(page.get_images()[0][0])['image']
                        xref = eng.highlight_region(0, rect)
                        marked = eng.doc[0].get_pixmap(matrix=matrix)
                        self.assertEqual(diff_box(before, marked), expected)
                        self.assertEqual(eng.doc[0].get_pixmap(matrix=matrix, annots=False).samples, before.samples)
                        self.assertEqual(eng.doc[0].get_texttrace(), glyphs)
                        self.assertEqual(eng.doc[0].load_annot(xref).type[0], fitz.PDF_ANNOT_HIGHLIGHT)
                        eng.save(target)
                        with fitz.open(target) as saved:
                            reopened = saved[0]
                            annot, = list(reopened.annots())
                            self.assertEqual(annot.info['subject'], '区域高亮')
                            self.assertAlmostEqual(annot.opacity, .4)
                            self.assertEqual(annot.blendmode, 'Multiply')
                            self.assertEqual(reopened.rotation, rotation)
                            persisted = reopened.get_pixmap(matrix=matrix)
                            restored_base = reopened.get_pixmap(matrix=matrix, annots=False)
                            self.assertEqual(diff_box(restored_base, persisted), expected)
                            self.assertEqual(persisted.pixel(expected[0] + 2, expected[1] + 2),
                                             marked.pixel(expected[0] + 2, expected[1] + 2))
                            self.assertEqual(reopened.get_texttrace(), glyphs)
                            self.assertEqual(reopened.read_contents(), contents)
                            self.assertEqual(saved.extract_image(reopened.get_images()[0][0])['image'], image)
                        self.assertTrue(eng.undo())
                        self.assertFalse(eng.can_undo)
                        self.assertEqual(list(eng.doc[0].annots()), [])
                        self.assertEqual(eng.doc[0].read_contents(), contents)
                        self.assertTrue(eng.redo())
                        redone = eng.doc[0]
                        self.assertEqual(diff_box(redone.get_pixmap(matrix=matrix),
                                                  redone.get_pixmap(matrix=matrix, annots=False)), expected)
                    finally:
                        eng.doc.close()

    def test_translated_text_renders_under_rectangle(self):
        eng = PDFEngine()
        eng.new()
        try:
            page = eng.doc[0]
            page.set_mediabox((0, 0, 300, 150))
            page.insert_text((35, 72), 'A long paragraph for translation', fontsize=14)
            seg, = extract_page_segments(page).segments
            translations = {seg['id']: '译文标记'}
            plain = compose_translated_page(eng.doc.tobytes(), [seg], translations, scale=2)
            rect = fitz.Rect(28, 44, 241, 87)
            eng.highlight_region(0, rect)
            marked = compose_translated_page(eng.doc.tobytes(), [seg], translations, scale=2)
            self.assertEqual(marked.rendered_ids, (seg['id'],))
            before, after = fitz.Pixmap(plain.png), fitz.Pixmap(marked.png)
            self.assertEqual(diff_box(before, after), tuple((rect * fitz.Matrix(2, 2)).irect))
            # Multiply over black translation strokes must preserve their black pixels.
            region = (rect * fitz.Matrix(2, 2)).irect
            dark = [(x,y) for y in range(region.y0, region.y1) for x in range(region.x0, region.x1)
                    if max(before.pixel(x, y)) < 24]
            self.assertGreater(len(dark), 20)
            self.assertTrue(all(max(after.pixel(x, y)) < 24 for x, y in dark))
        finally:
            eng.doc.close()

    def test_invalid_rect_does_not_create_undo_step(self):
        eng = PDFEngine()
        eng.new()
        try:
            revision = eng.revision
            for rect in [(10, 10, 10, 11), (-20, -20, -10, -10), (0, 0, float('nan'), 1)]:
                with self.assertRaises(ValueError):
                    eng.highlight_region(0, rect)
            self.assertEqual(eng.revision, revision)
            self.assertFalse(eng.can_undo)
        finally:
            eng.doc.close()


if __name__ == '__main__':
    unittest.main()
