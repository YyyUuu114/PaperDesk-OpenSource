"""Square text highlights and flat freehand caps remain editable annotations."""
from pathlib import Path
import tempfile
import unittest

import pymupdf as fitz

from engine import PDFEngine


def appearance(document, annot):
    xref = int(document.xref_get_key(annot.xref, "AP/N")[1].split()[0])
    return xref, document.xref_stream(xref)


def pixel(page, source_point, scale=4):
    point = fitz.Point(source_point) * page.rotation_matrix
    raster = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False, colorspace=fitz.csRGB)
    return raster.pixel(int(point.x * scale), int(point.y * scale))


class HighlightGeometryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="paperdesk-square-highlights-")
        self.engine = PDFEngine()
        self.engine.new()

    def tearDown(self):
        self.engine.doc.close()
        self.directory.cleanup()

    def assertYellow(self, color):
        self.assertEqual(color[0], 255)
        self.assertGreater(color[1], 200)
        self.assertLess(color[2], 220)

    def test_text_highlight_has_four_filled_corners_and_exact_rectangle(self):
        rect = fitz.Rect(40, 60, 180, 84)
        self.engine.highlight_quads(0, [rect.quad])
        page = self.engine.doc[0]
        annot = next(page.annots())
        self.assertEqual(annot.type[0], fitz.PDF_ANNOT_HIGHLIGHT)
        for actual, expected in zip(annot.rect, rect):
            self.assertAlmostEqual(actual, expected, places=4)
        for point in [(40.25, 60.25), (179.25, 60.25), (40.25, 83.25), (179.25, 83.25)]:
            self.assertYellow(pixel(page, point))
        for point in [(39.5, 72), (180.5, 72), (80, 59.5), (80, 84.5)]:
            self.assertEqual(pixel(page, point), (255, 255, 255))
        self.assertEqual(annot.blendmode, "Multiply")
        self.assertAlmostEqual(annot.opacity, .4, places=5)
        xref, stream = appearance(self.engine.doc, annot)
        self.assertNotIn(b" c", stream)
        self.assertIn(b"h\nf", stream)
        self.assertEqual(self.engine.doc.xref_get_key(xref, "BBox")[1],
                         self.engine.doc.xref_get_key(annot.xref, "Rect")[1])

    def test_oblique_quad_uses_exact_edges_without_rounding_or_axis_aligned_fill(self):
        quad = fitz.Quad((40, 70), (160, 40), (46, 94), (166, 64))
        self.engine.highlight_quads(0, [quad])
        page = self.engine.doc[0]
        annot = next(page.annots())
        for actual, expected in zip(annot.vertices, quad):
            self.assertAlmostEqual(actual[0], expected.x, places=4)
            self.assertAlmostEqual(actual[1], expected.y, places=4)
        for point in [(42, 71), (159, 42), (47, 92), (163, 64)]:
            self.assertYellow(pixel(page, point))
        self.assertEqual(pixel(page, (42, 42)), (255, 255, 255))
        self.assertEqual(pixel(page, (165, 92)), (255, 255, 255))

    def test_separate_columns_and_overlaps_do_not_add_dark_seams(self):
        quads = [fitz.Rect(40, 60, 100, 80).quad, fitz.Rect(200, 60, 260, 80).quad,
                 fitz.Rect(70, 60, 130, 80).quad]
        self.engine.highlight_quads(0, quads)
        page = self.engine.doc[0]
        self.assertEqual(pixel(page, (150, 70)), (255, 255, 255))
        self.assertEqual(pixel(page, (50, 70)), pixel(page, (80, 70)))
        self.assertEqual(len(next(page.annots()).vertices), 12)

    def test_square_appearance_survives_comment_save_reopen_delete_and_undo(self):
        page = self.engine.doc[0]
        page.insert_text((45, 76), "Text remains searchable", fontsize=14)
        streams = [self.engine.doc.xref_stream(xref) for xref in page.get_contents()]
        clean = page.get_pixmap().samples
        xref = self.engine.highlight_quads(0, [fitz.Rect(40, 60, 220, 84).quad])
        marked = self.engine.doc[0].get_pixmap().samples
        self.engine.update_annotation_content(0, xref, "Changed annotation comment")
        self.assertEqual(marked, self.engine.doc[0].get_pixmap().samples)
        page = self.engine.doc[0]
        ap_before = appearance(self.engine.doc, page.load_annot(xref))[1]
        destination = Path(self.directory.name) / "square.pdf"
        self.engine.save(destination)
        with fitz.open(destination) as saved:
            page = saved[0]
            annot = next(page.annots())
            self.assertEqual(annot.info["content"], "Changed annotation comment")
            self.assertEqual(appearance(saved, annot)[1], ap_before)
            # Reopening can round text antialiasing under Multiply by two RGB
            # level; the exact AP geometry and original content streams remain.
            self.assertLessEqual(max(abs(a-b) for a,b in zip(marked, page.get_pixmap().samples)), 2)
            self.assertIn("Text remains searchable", page.get_text())
            self.assertEqual(streams, [saved.xref_stream(x) for x in page.get_contents()])
        def remove():
            page = self.engine.doc[0]
            page.delete_annot(page.load_annot(xref))
        self.engine.mutate(remove)
        self.assertEqual(clean, self.engine.doc[0].get_pixmap().samples)
        self.engine.undo()
        self.assertLessEqual(max(abs(a-b) for a,b in zip(marked, self.engine.doc[0].get_pixmap().samples)), 2)
        self.engine.redo()
        self.assertEqual(clean, self.engine.doc[0].get_pixmap().samples)

    def test_rotated_cropped_page_keeps_native_pdf_quad_position(self):
        self.engine.doc[0].set_cropbox(fitz.Rect(20, 30, 520, 700))
        self.engine.rotate([0], 90)
        rect = fitz.Rect(40, 60, 140, 80)
        self.engine.highlight_quads(0, [rect.quad])
        page = self.engine.doc[0]
        self.assertEqual(page.rotation, 90)
        self.assertEqual(next(page.annots()).vertices, [tuple(p) for p in rect.quad])
        self.assertYellow(pixel(page, (40.5, 60.5)))
        self.assertYellow(pixel(page, (139.5, 79.5)))
        self.assertEqual(pixel(page, (39, 70)), (255, 255, 255))

    def test_freehand_has_flat_end_pixels_and_persists_after_comment_update(self):
        self.engine.add_highlighter_stroke(0, [(40, 100), (180, 100)], width=20)
        page = self.engine.doc[0]
        annot = next(page.annots())
        xref = annot.xref
        for point in [(40.5, 90.5), (40.5, 109.5), (179.5, 90.5), (179.5, 109.5)]:
            self.assertYellow(pixel(page, point))
        for point in [(39.5, 100), (180.5, 100), (80, 89.5), (80, 110.5)]:
            self.assertEqual(pixel(page, point), (255, 255, 255))
        marked = page.get_pixmap().samples
        self.engine.update_annotation_content(0, xref, "Flat marker")
        self.assertEqual(marked, self.engine.doc[0].get_pixmap().samples)
        destination = Path(self.directory.name) / "flat-ink.pdf"
        self.engine.save(destination)
        with fitz.open(destination) as saved:
            page = saved[0]
            self.assertEqual(marked, page.get_pixmap().samples)
            annot = next(page.annots())
            self.assertEqual(annot.type[0], fitz.PDF_ANNOT_INK)
            self.assertEqual(annot.vertices, [[(40., 100.), (180., 100.)]])
            self.assertIn(b"0 J", appearance(saved, annot)[1])

    def test_rect_highlight_and_scan_region_use_same_square_appearance(self):
        self.engine.highlight(0, (40, 60, 180, 84))
        page = self.engine.doc[0]
        self.assertYellow(pixel(page, (40.25, 60.25)))
        self.assertEqual(self.engine.doc.xref_get_key(next(page.annots()).xref, "PaperDeskStyle")[1],
                         "/SquareHighlightV1")
        self.engine.undo()
        self.engine.doc[0].insert_text((40, 100), "one two", fontsize=18)
        self.engine.highlight(0, (35, 75, 160, 105))
        page = self.engine.doc[0]
        self.assertEqual(len(next(page.annots()).vertices), 8)
        self.assertNotIn(b" c", appearance(self.engine.doc, next(page.annots()))[1])

    def test_invalid_quads_do_not_mutate_or_create_undo_state(self):
        before = self.engine.doc[0].get_pixmap().samples
        steps = len(self.engine._undo)
        for quads in [[], [(float("nan"), 0, 10, 10)], [fitz.Rect(-100, -100, -50, -50).quad],
                      [((0, 0), (10, 10), (10, 0), (0, 10))]]:
            with self.assertRaises(ValueError):
                self.engine.highlight_quads(0, quads)
        self.assertEqual(len(self.engine._undo), steps)
        self.assertEqual(before, self.engine.doc[0].get_pixmap().samples)


if __name__ == "__main__":
    unittest.main()
