"""Run: python -m unittest tests_engine -v (Windows, installed system fonts)."""
import hashlib
from pathlib import Path
import tempfile
import unittest

import pymupdf as fitz
from engine import PDFEngine


def pixels(page, clip=None):
    return page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), clip=clip, alpha=False).samples


class PDFEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.directory = Path(self.tmp.name)
        self.engine = PDFEngine()
        self.engine.new()

    def tearDown(self):
        if self.engine.doc is not None:
            self.engine.doc.close()
        self.tmp.cleanup()

    def test_math_unicode_and_save_roundtrip(self):
        formula = "数学：∑ ∫ ∞ ≤ ≥ ≠ α β γ √ → ℝ 𝑥 𝒜 𝛼 ⊗ ∂ ∇ ² ₁"
        self.engine.add_text(0, [30, 30, 570, 140], formula, size=18)
        actual = self.engine.extract_text(0).replace("\n", " ")
        for symbol in formula.replace(" ", ""):
            self.assertIn(symbol, actual)
        before = pixels(self.engine.doc[0])
        destination = self.directory / "formula.pdf"
        self.engine.save(destination)
        with fitz.open(destination) as saved:
            self.assertEqual(before, pixels(saved[0]))
            self.assertIn("𝑥", saved[0].get_text())
        self.assertLess(destination.stat().st_size, 500_000)

    def test_formula_pixels_unchanged_by_edit_outside_region(self):
        self.engine.add_text(0, [30, 40, 560, 130], "∫₀¹ 𝑥² dx = 1/3    ℝ ∑ αᵢ ≤ ∞", size=24)
        # A source-style fraction and vector line must also survive text redaction.
        self.engine.doc[0].draw_line((300, 150), (360, 150), width=0.8)
        region = fitz.Rect(20, 20, 575, 170)
        before = pixels(self.engine.doc[0], region)
        self.engine.add_text(0, [30, 240, 450, 285], "Original paragraph", size=14)
        self.engine.replace_text(0, [25, 235, 460, 290], "已替换的中文内容", size=14)
        self.engine.add_note(0, (50, 340), "查看公式")
        self.assertEqual(before, pixels(self.engine.doc[0], region))
        self.assertNotIn("Original paragraph", self.engine.extract_text(0))
        self.assertIn("已替换的中文内容", self.engine.extract_text(0))
        self.engine.save(self.directory / "edited.pdf")
        with fitz.open(self.directory / "edited.pdf") as saved:
            self.assertEqual(before, pixels(saved[0], region))

    def test_too_small_replacement_rolls_back(self):
        self.engine.add_text(0, [20, 20, 300, 70], "Keep this", size=15)
        before = pixels(self.engine.doc[0])
        text = self.engine.extract_text(0)
        with self.assertRaises(ValueError):
            self.engine.replace_text(0, [20, 20, 30, 25], "far too much text", size=30)
        self.assertEqual(text, self.engine.extract_text(0))
        self.assertEqual(before, pixels(self.engine.doc[0]))

    def test_unsupported_character_rolls_back(self):
        before = pixels(self.engine.doc[0])
        with self.assertRaisesRegex(ValueError, "U\\+"):
            self.engine.add_text(0, [10, 10, 400, 100], "missing \U0010fffd")
        self.assertEqual(before, pixels(self.engine.doc[0]))

    def test_order_sections_delete_and_undo(self):
        self.engine.add_blank(1)
        self.engine.add_blank(2)
        for index in range(3):
            self.engine.add_text(index, [30, 30, 400, 80], f"PAGE {index + 1}")
        self.engine.set_section(0, "第一节")
        self.engine.set_section(2, "第二节")
        self.engine.reorder([2, 0, 1])
        self.assertEqual(self.engine.sections(), {0: "第二节", 1: "第一节"})
        self.assertIn("PAGE 3", self.engine.extract_text(0))
        self.engine.delete_pages([1])
        self.assertEqual(self.engine.page_count, 2)
        self.assertEqual(self.engine.sections(), {0: "第二节"})
        self.engine.undo()
        self.assertEqual(self.engine.page_count, 3)
        self.assertEqual(self.engine.sections(), {0: "第二节", 1: "第一节"})
        self.engine.redo()
        self.assertEqual(self.engine.page_count, 2)
        with self.assertRaises(ValueError):
            self.engine.delete_pages([0, 1])

    def test_merge_shift_export(self):
        self.engine.add_blank(1)
        self.engine.set_section(1, "Tail")
        with fitz.open() as other:
            other.new_page().insert_text((40, 40), "IMPORTED")
            other.set_toc([[1, "Imported chapter", 1]])
            other.save(self.directory / "other.pdf")
        self.engine.insert_pdf(self.directory / "other.pdf", 1)
        self.assertEqual(self.engine.page_count, 3)
        self.assertEqual(self.engine.sections()[2], "Tail")
        self.assertIn("IMPORTED", self.engine.extract_text(1))
        self.engine.export_pages([1, 2], self.directory / "extract.pdf")
        with fitz.open(self.directory / "extract.pdf") as exported:
            self.assertEqual(len(exported), 2)
            self.assertIn("IMPORTED", exported[0].get_text())
            self.assertTrue(any(e[1] == "Tail" and e[2] == 2 for e in exported.get_toc()))

    def test_rotation_cycle_preserves_pixels(self):
        self.engine.add_text(0, [40, 40, 500, 100], "∑ 𝑥 ∈ ℝ 中文", size=24)
        before = pixels(self.engine.doc[0])
        for _ in range(4):
            self.engine.rotate([0])
        self.assertEqual(before, pixels(self.engine.doc[0]))
        self.engine.rotate([0])
        before_rotated = pixels(self.engine.doc[0])
        self.engine.save(self.directory / "rotated.pdf")
        with fitz.open(self.directory / "rotated.pdf") as saved:
            self.assertEqual(before_rotated, pixels(saved[0]))

    def test_insert_on_rotated_and_cropped_page(self):
        self.engine.doc[0].set_cropbox(fitz.Rect(20, 20, 550, 780))
        self.engine.rotate([0])
        self.engine.add_text(0, [40, 40, 360, 100], "ROTATED", size=16)
        rects = self.engine.doc[0].search_for("ROTATED")
        self.assertEqual(len(rects), 1)
        self.assertTrue(fitz.Rect(35, 30, 365, 110).contains(rects[0]), rects)

    def test_ocr_layer_is_invisible_but_searchable(self):
        before = pixels(self.engine.doc[0])
        self.engine.add_ocr_layer(0, [{"text": "扫描文字 𝑥 ∫", "rect": [30, 30, 400, 70]}])
        self.assertEqual(before, pixels(self.engine.doc[0]))
        self.assertIn("扫描文字", self.engine.extract_text(0))
        self.assertIn("𝑥", self.engine.extract_text(0))
        self.engine.undo()
        self.assertEqual("", self.engine.extract_text(0))

    def test_highlight_and_note_survive_save(self):
        self.engine.add_text(0, [20, 20, 350, 80], "Highlight these words", size=18)
        self.engine.highlight(0, [20, 20, 350, 80])
        self.engine.add_note(0, (60, 120), "中文批注 ∫")
        self.engine.save(self.directory / "annotations.pdf")
        with fitz.open(self.directory / "annotations.pdf") as saved:
            page = saved[0]
            annotations = list(page.annots())
            self.assertEqual(len(annotations), 2)
            self.assertEqual(annotations[0].type[0], fitz.PDF_ANNOT_HIGHLIGHT)
            self.assertEqual(saved.xref_get_key(annotations[0].xref, "PaperDeskStyle")[1], "/SquareHighlightV1")
            self.assertEqual(annotations[1].info["content"], "中文批注 ∫")

    def test_image_position_on_rotated_cropped_page(self):
        image = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 80, 80), False)
        image.clear_with(100)
        image_path = self.directory / "image.png"
        image.save(image_path)
        self.engine.doc[0].set_cropbox(fitz.Rect(20, 20, 550, 780))
        self.engine.rotate([0])
        self.engine.insert_image(0, [40, 40, 120, 120], image_path)
        self.assertEqual(self.engine.doc[0].get_image_info()[0]["bbox"], (40.0, 40.0, 120.0, 120.0))

    def test_replace_image_preserves_text_and_other_page_occurrence(self):
        image = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 80, 80), False)
        image.clear_with(220)
        image_path = self.directory / "image.png"
        image.save(image_path)
        self.engine.insert_image(0, [20, 20, 180, 180], image_path)
        self.engine.doc.fullcopy_page(0)
        self.engine.add_text(0, [20, 200, 300, 240], "Text stays", size=12)
        other_page = pixels(self.engine.doc[1])
        image.clear_with(80)
        image.save(image_path)
        self.engine.replace_image(0, [20, 20, 180, 180], image_path)
        self.assertIn("Text stays", self.engine.extract_text(0))
        self.assertEqual(other_page, pixels(self.engine.doc[1]))

    def test_unchanged_save_and_failed_open_retains_current(self):
        path = self.directory / "source.pdf"
        self.engine.save(path)
        self.engine.open(path)
        before = path.read_bytes()
        self.assertEqual(self.engine.save(path), str(path))
        self.assertEqual(before, path.read_bytes())
        with self.assertRaises(Exception):
            self.engine.open(self.directory / "missing.pdf")
        self.assertEqual(self.engine.page_count, 1)

    def test_undo_after_save_still_prompts_for_unsaved_changes(self):
        self.engine.add_text(0, [20, 20, 400, 80], "Save then undo")
        self.engine.save(self.directory / "saved.pdf")
        self.assertFalse(self.engine.dirty)
        self.engine.undo()
        self.assertTrue(self.engine.dirty)
        self.engine.redo()
        self.assertTrue(self.engine.dirty)

    def test_move_resize_text_is_one_step_and_retains_formula(self):
        self.engine.add_text(0, [30, 30, 550, 130], "∫₀¹ 𝑥² dx = 1/3  ∑ αᵢ ≤ ∞", size=22)
        formula_clip = fitz.Rect(20, 20, 575, 160)
        formula_pixels = pixels(self.engine.doc[0], formula_clip)
        self.engine.add_text(0, [30, 220, 300, 280], "Move this", size=16)
        original = pixels(self.engine.doc[0])
        steps = len(self.engine._undo)
        self.engine.replace_text_at(0, [25, 215, 310, 290], [180, 350, 560, 450], "Moved and resized 中文", size=24)
        self.assertEqual(len(self.engine._undo), steps + 1)
        self.assertNotIn("Move this", self.engine.extract_text(0))
        matches = self.engine.doc[0].search_for("Moved and resized")
        self.assertEqual(len(matches), 1)
        # Font metric bounding boxes may extend above a clipped HTML form's ink.
        self.assertTrue(fitz.Rect(180, 340, 560, 455).contains(matches[0]))
        self.assertEqual(formula_pixels, pixels(self.engine.doc[0], formula_clip))
        changed = pixels(self.engine.doc[0])
        self.engine.undo()
        self.assertEqual(original, pixels(self.engine.doc[0]))
        self.engine.redo()
        self.assertEqual(changed, pixels(self.engine.doc[0]))

    def test_move_failure_rolls_back_and_empty_text_deletes(self):
        self.engine.add_text(0, [30, 200, 380, 270], "Delete or move", size=18)
        original = pixels(self.engine.doc[0])
        steps = len(self.engine._undo)
        with self.assertRaises(ValueError):
            self.engine.replace_text_at(0, [25, 190, 390, 280], [400, 200, 410, 210], "Too long", size=24)
        self.assertEqual(original, pixels(self.engine.doc[0]))
        self.assertEqual(steps, len(self.engine._undo))
        self.engine.replace_text(0, [25, 190, 390, 280], "")
        self.assertNotIn("Delete or move", self.engine.extract_text(0))
        self.engine.undo()
        self.assertEqual(original, pixels(self.engine.doc[0]))
        with self.assertRaises(ValueError):
            self.engine.add_text(0, [30, 300, 380, 370], "")

    def test_freehand_highlighter_roundtrip_and_undo(self):
        self.engine.add_text(0, [30, 30, 550, 130], "∫ 𝑥 ∈ ℝ remains", size=22)
        before = pixels(self.engine.doc[0])
        formula_clip = fitz.Rect(20, 20, 575, 160)
        formula_pixels = pixels(self.engine.doc[0], formula_clip)
        content_streams = [self.engine.doc.xref_stream(x) for x in self.engine.doc[0].get_contents()]
        points = [(30, 230), (110, 240), (180, 220), (260, 250)]
        self.engine.add_highlighter_stroke(0, points, width=14)
        page = self.engine.doc[0]
        annot = next(page.annots())
        self.assertEqual(annot.type[0], fitz.PDF_ANNOT_INK)
        self.assertAlmostEqual(annot.opacity, 0.35, places=5)
        self.assertEqual(annot.blendmode, "Multiply")
        self.assertEqual(annot.border["width"], 14)
        self.assertEqual(len(annot.vertices[0]), len(points))
        appearance = int(self.engine.doc.xref_get_key(annot.xref, "AP/N")[1].split()[0])
        self.assertIn(b"0 J", self.engine.doc.xref_stream(appearance))
        # Transparent annotation rendering can round an antialiased edge by one
        # RGB level. The actual source streams must remain byte-for-byte intact.
        self.assertEqual(content_streams, [self.engine.doc.xref_stream(x) for x in page.get_contents()])
        self.assertLessEqual(max(abs(a-b) for a,b in zip(formula_pixels, pixels(page, formula_clip))), 1)
        after = pixels(page)
        self.assertNotEqual(before, after)
        destination = self.directory / "ink.pdf"
        self.engine.save(destination)
        with fitz.open(destination) as saved:
            page = saved[0]
            self.assertEqual(after, pixels(page))
            self.assertEqual(next(page.annots()).type[0], fitz.PDF_ANNOT_INK)
        self.engine.undo()
        self.assertEqual(before, pixels(self.engine.doc[0]))
        self.engine.redo()
        self.assertEqual(after, pixels(self.engine.doc[0]))

    def test_freehand_invalid_points_do_not_mutate(self):
        original = pixels(self.engine.doc[0])
        steps = len(self.engine._undo)
        for points in [[(10, 10)], [(10, 10), (float("nan"), 20)], [(10, 10), (-2, 20)], [(10, 10)]*10001]:
            with self.assertRaises(ValueError):
                self.engine.add_highlighter_stroke(0, points)
        self.assertEqual(original, pixels(self.engine.doc[0]))
        self.assertEqual(steps, len(self.engine._undo))

    def test_freehand_rotated_and_cropped_coordinates(self):
        self.engine.doc[0].set_cropbox(fitz.Rect(20, 20, 550, 780))
        self.engine.rotate([0])
        self.engine.add_highlighter_stroke(0, [(40, 50), (120, 50), (150, 80)])
        page = self.engine.doc[0]
        annot = next(page.annots())
        self.assertEqual(annot.vertices[0], [(40.0, 50.0), (120.0, 50.0), (150.0, 80.0)])
        self.assertEqual(page.rotation, 90)

    def test_hidden_text_preview_does_not_mutate(self):
        self.engine.doc[0].draw_rect(fitz.Rect(25, 190, 390, 280), color=(.2, .6, .2), fill=(.8, .9, .8))
        self.engine.add_text(0, [30, 200, 380, 270], "Hide temporarily", size=18)
        self.engine.doc[0].set_rotation(90)
        before = pixels(self.engine.doc[0])
        text = self.engine.extract_text(0)
        steps = len(self.engine._undo)
        hidden = self.engine.render_without_text(0, [25, 190, 390, 280])
        self.assertNotEqual(before, hidden.samples)
        self.assertEqual((hidden.width, hidden.height), (1263, 893))
        self.assertEqual(before, pixels(self.engine.doc[0]))
        self.assertEqual(text, self.engine.extract_text(0))
        self.assertEqual(steps, len(self.engine._undo))


if __name__ == "__main__":
    unittest.main()
