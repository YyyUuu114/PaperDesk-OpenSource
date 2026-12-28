"""Original PDF selection geometry: no text widget or font reflow involved."""
from copy import deepcopy
import math
import unittest

import pymupdf as fitz

from text_geometry import PageTextGeometry, TextParagraph, utf16_length


def block_from_lines(lines, coordinates=None):
    """Generate rawdict-like fixtures including Unicode impossible in Base14."""
    result = {"type": 0, "number": 9, "lines": []}
    for index, characters in enumerate(lines):
        x, y = (coordinates[index] if coordinates else (20, 20 + index * 30))
        chars = []
        for char in characters:
            chars.append({"c": char, "bbox": (x, y, x + 10, y + 20), "origin": (x, y + 15)})
            x += 10
        result["lines"].append({"dir": (1, 0), "spans": [{
            "font": "FixtureFont", "size": 20, "ascender": .75, "descender": -.25,
            "flags": 0, "color": 0, "chars": chars}]})
    return result


class TextGeometryTests(unittest.TestCase):
    def test_split_rows_join_in_both_directions_without_neighboring_column(self):
        blocks = [block_from_lines([text], [(x, y)]) for text, x, y in
                  [('first', 20, 20), ('right', 120, 20), ('second', 20, 48), ('other', 120, 48)]]
        page = PageTextGeometry.from_rawdict({'blocks': blocks})
        first, right, second, other = page.paragraphs
        for anchor, target, offset in ((first, second, 0), (second, first, 6)):
            joined, anchor_offset = page.selection_flow(anchor, target)
            self.assertEqual(anchor_offset, offset)
            self.assertEqual(joined.text, 'first\nsecond')
            self.assertEqual(len(joined.selection(0, 12)['quads']), 2)
            self.assertIsNone(page.selection_flow(anchor, right))
            self.assertIsNone(page.selection_flow(anchor, other))

    def test_overlapping_glyphs_choose_nearest_center_and_top_extracted_block_on_tie(self):
        blocks = [block_from_lines([word], [(x, 20)]) for word, x in [('A', 20), ('B', 24), ('C', 24)]]
        page = PageTextGeometry.from_rawdict({'blocks': blocks})
        self.assertEqual(page.paragraph_at((25, 30)).text, 'A')
        self.assertEqual(page.paragraph_at((29, 30)).text, 'C')

    def test_interleaved_rows_in_one_pdf_block_respect_column_gutter(self):
        block = block_from_lines(['left', 'right', 'again', 'other'],
                                 [(20, 20), (120, 20), (20, 48), (120, 48)])
        for line in block['lines']:
            glyphs = line['spans'][0]['chars']
            line['bbox'] = (*glyphs[0]['bbox'][:2], *glyphs[-1]['bbox'][2:])
        page = PageTextGeometry.from_rawdict({'blocks': [block]})
        left, right = page.paragraphs
        self.assertEqual(left.text, 'left\nagain')
        self.assertEqual(right.text, 'right\nother')
        self.assertTrue(left.partial_block)
        self.assertIsNone(page.selection_flow(left, right))

    def setUp(self):
        self.doc = fitz.open()
        self.page = self.doc.new_page(width=600, height=400)

    def tearDown(self):
        self.doc.close()

    def test_line_start_margin_does_not_extend_between_rows_or_win_over_real_glyphs(self):
        main = block_from_lines(['abc', 'def'], [(20, 20), (35, 50)])
        nearby = block_from_lines(['x'], [(7, 20)])
        model = PageTextGeometry.from_rawdict({'blocks': [main, nearby]})
        paragraph, neighbor = model.paragraphs
        self.assertTrue(paragraph.contains((16, 30)))
        self.assertFalse(paragraph.contains((16, 30), include_line_starts=False))
        self.assertIs(model.paragraph_at((16, 30)), neighbor)
        self.assertIsNone(model.paragraph_at((16, 44)))
        self.assertEqual(paragraph.hit_test((31, 60)), 4)

        self.page.set_rotation(90)
        rotated = PageTextGeometry.from_rawdict({'blocks': [main]}, self.page.rotation_matrix)
        point = fitz.Point(31, 60) * self.page.rotation_matrix
        self.assertIs(rotated.paragraph_at(tuple(point)), rotated.paragraphs[0])
        self.assertEqual(rotated.paragraphs[0].hit_test(tuple(point)), 4)

    def test_repeated_word_selection_uses_offsets_and_original_glyphs(self):
        text = "voltage stays voltage"
        self.page.insert_text((30, 80), text, fontsize=20)
        original = self.page.get_pixmap().samples
        paragraph = PageTextGeometry.from_page(self.page).paragraphs[0]
        start = paragraph.text.rindex("voltage")
        selection = paragraph.selection(start, start + 7)
        self.assertEqual(selection["text"], "voltage")
        self.assertEqual(selection["paragraph"], text)
        self.assertEqual(len(selection["quads"]), 1)
        rect = fitz.Quad(selection["quads"][0]).rect
        first, second = self.page.search_for("voltage")
        self.assertTrue(rect.intersects(second))
        self.assertFalse(rect.intersects(first))
        self.assertEqual(self.page.get_pixmap().samples, original)
        self.assertIsNone(self.page.first_annot)

    def test_mixed_font_style_and_source_block_bounds_are_retained(self):
        self.page.insert_text((30, 80), "Bold", fontname="hebo", fontsize=24)
        self.page.insert_text((95, 80), "regular", fontname="helv", fontsize=24)
        self.page.insert_text((190, 80), "italic", fontname="heit", fontsize=24)
        model = PageTextGeometry.from_page(self.page)
        paragraph = model.paragraphs[0]
        self.assertEqual({span["font"] for span in paragraph.spans},
                         {"Helvetica-Bold", "Helvetica", "Helvetica-Oblique"})
        self.assertTrue(all(span["size"] == 24 for span in paragraph.spans))
        raw = self.page.get_text("rawdict")["blocks"][0]
        self.assertEqual(paragraph.source_bbox, tuple(raw["bbox"]))
        self.assertEqual(paragraph.block_index, 0)
        self.assertEqual(paragraph.line_directions, [tuple(line["dir"]) for line in raw["lines"]])
        self.assertTrue(all("text" in span for span in paragraph.spans))

    def test_corrected_glyph_selection_keeps_source_across_lines_and_blocks(self):
        upper = block_from_lines(["A𝑥", "∂B"], [(20, 20), (20, 48)])
        lower = block_from_lines(["C∞"], [(20, 76)])
        upper["lines"][0]["spans"][0]["chars"][1]["raw_c"] = " "
        upper["lines"][1]["spans"][0]["chars"][0]["raw_c"] = "가"
        lower["lines"][0]["spans"][0]["chars"][1]["raw_c"] = "𐀀"
        model = PageTextGeometry.from_rawdict({"blocks": [upper, lower]})
        first, last = model.paragraphs
        joined, offset = model.selection_flow(last, first)
        self.assertEqual(offset, utf16_length("A𝑥\n∂B\n"))
        selection = joined.selection(joined.utf16_length, 2)
        self.assertEqual(selection["text"], "𝑥\n∂B\nC∞")
        self.assertEqual(selection["source_text"], " \n가B\nC𐀀")
        self.assertEqual(len(selection["quads"]), 3)
        self.assertEqual(first.selection(1, 3)["source_text"], " ")
        self.assertNotIn("source_text", first.selection(0, 1))
        self.assertNotIn("source_text", first.selection(1, 1))
        self.assertTrue(first.spans[0]["recovered_math"])

    def test_non_bmp_utf16_offsets_never_split_a_surrogate_pair(self):
        paragraph = TextParagraph(block_from_lines([["A", "𝑥", "B"]]))
        self.assertEqual(paragraph.text, "A𝑥B")
        self.assertEqual(paragraph.cursor_offsets, (0, 1, 3, 4))
        self.assertEqual(paragraph.utf16_length, 4)
        self.assertEqual(paragraph.hit_test((32, 30)), 1)
        self.assertEqual(paragraph.hit_test((38, 30)), 3)
        self.assertEqual(paragraph.selection(1, 3)["text"], "𝑥")
        self.assertEqual(paragraph.selection(2, 3)["text"], "𝑥")
        self.assertEqual(paragraph.selection(2, 2)["text"], "")

    def test_ligature_and_multi_codepoint_glyph_are_indivisible(self):
        paragraph = TextParagraph(block_from_lines([["ﬁ", " ", "fi"]]))
        self.assertEqual(paragraph.text, "ﬁ fi")
        self.assertEqual(paragraph.cursor_offsets, (0, 1, 2, 4))
        self.assertEqual(paragraph.selection(3, 4)["text"], "fi")
        self.assertEqual(paragraph.word_range(3), (2, 4))
        self.assertEqual(paragraph.hit_test((42, 30)), 2)
        self.assertEqual(paragraph.hit_test((48, 30)), 4)

    def test_line_initial_combining_marks_are_selectable_without_a_base(self):
        model = TextParagraph(block_from_lines(["\u0730", "\u073de"]))
        self.assertEqual(model.cursor_offsets, (0, 1, 2, 3, 4))
        self.assertEqual(model.selection(0, 1)["text"], "\u0730")
        self.assertEqual(model.selection(2, 3)["text"], "\u073d")
        self.assertEqual(model.selection(0, 4)["text"], "\u0730\n\u073de")

    def test_combining_mark_is_selected_with_its_base_character(self):
        paragraph = TextParagraph(block_from_lines([["e", "\u0301", " ", "x"]]))
        self.assertEqual(paragraph.cursor_offsets, (0, 2, 3, 4))
        self.assertEqual(paragraph.selection(1, 2)["text"], "e\u0301")
        self.assertEqual(paragraph.word_range(0), (0, 2))

    def test_spaces_nbsp_and_line_break_offsets_are_preserved(self):
        paragraph = TextParagraph(block_from_lines([list("A \u00a0B"), list("C D")]))
        self.assertEqual(paragraph.text, "A \u00a0B\nC D")
        self.assertEqual(paragraph.selection(1, 3)["text"], " \u00a0")
        newline = paragraph.selection(4, 5)
        self.assertEqual(newline["text"], "\n")
        self.assertFalse(newline["quads"])
        self.assertEqual(len(paragraph.selection(2, 7)["quads"]), 2)
        self.assertLess(paragraph.caret(4)[0][1], paragraph.caret(5)[0][1])

    def test_page_rotation_maps_display_geometry_but_preserves_source_quads(self):
        self.page.insert_text((30, 80), "voltage", fontsize=20)
        original = PageTextGeometry.from_page(self.page).paragraphs[0]
        self.page.set_rotation(90)
        rotated = PageTextGeometry.from_page(self.page).paragraphs[0]
        self.assertEqual(rotated.selection(0, 7)["quads"], original.selection(0, 7)["quads"])
        original_quad = original.glyphs[0].source_quad
        expected = [tuple(fitz.Point(*p) * self.page.rotation_matrix) for p in original_quad]
        for actual, wanted in zip(rotated.glyphs[0].quad, expected):
            self.assertAlmostEqual(actual[0], wanted[0], places=4)
            self.assertAlmostEqual(actual[1], wanted[1], places=4)
        source_point = fitz.Point(original_quad[0]) * self.page.rotation_matrix
        self.assertEqual(rotated.hit_test(source_point), 0)
        self.assertGreater(abs(rotated.caret(0)[0][0] - rotated.caret(0)[1][0]), 1)

    def test_rotated_text_line_keeps_an_oblique_annotation_quad(self):
        self.page.insert_text((100, 160), "sloping text", fontsize=20,
                              morph=(fitz.Point(100, 160), fitz.Matrix(30)))
        paragraph = PageTextGeometry.from_page(self.page).paragraphs[0]
        selection = paragraph.selection(0, 7)
        quad = fitz.Quad(selection["quads"][0])
        self.assertTrue(quad.is_convex)
        self.assertNotAlmostEqual(quad.ul.y, quad.ur.y)
        glyph = paragraph.glyphs[1]
        midpoint = tuple((a+b)/2 for a,b in zip(glyph.quad[0], glyph.quad[2]))
        self.assertEqual(paragraph.hit_test(midpoint), glyph.start)

    def test_columns_on_same_baseline_never_merge_into_one_highlight(self):
        block = block_from_lines([list("abc"), list("def"), list("ghi")],
                                 coordinates=[(20, 20), (180, 20), (350, 20)])
        model = PageTextGeometry.from_rawdict({"blocks": [block]})
        paragraph = model.paragraphs[0]
        self.assertEqual(paragraph.text, "abc\ndef\nghi")
        self.assertEqual(len(paragraph.selection(0, paragraph.utf16_length)["quads"]), 3)
        self.assertIsNone(model.paragraph_at((110, 30)))
        self.assertIs(model.paragraph_at((185, 30)), paragraph)
        self.assertIn(paragraph.hit_test((185, 30)), (4, 5))

    def test_original_bbox_hit_test_and_caret_ignore_font_substitution(self):
        block = block_from_lines([list("Wii")])
        chars = block["lines"][0]["spans"][0]["chars"]
        chars[0]["bbox"] = (20, 20, 48, 40)
        chars[1]["bbox"] = (48, 20, 51, 40)
        chars[2]["bbox"] = (51, 20, 54, 40)
        paragraph = TextParagraph(block)
        self.assertEqual(paragraph.hit_test((46, 30)), 1)
        self.assertEqual(paragraph.hit_test((50, 30)), 2)
        self.assertAlmostEqual(paragraph.caret(1)[0][0], 48)
        self.assertAlmostEqual(paragraph.caret(2)[0][0], 51)

    def test_reversed_physical_order_uses_right_edge_for_logical_start(self):
        block = block_from_lines([list("abc")])
        chars = block["lines"][0]["spans"][0]["chars"]
        for char, x in zip(chars, [60, 40, 20]):
            char["bbox"] = (x, 20, x+10, 40)
        paragraph = TextParagraph(block)
        self.assertEqual(paragraph.hit_test((69, 30)), 0)
        self.assertEqual(paragraph.hit_test((61, 30)), 1)
        self.assertAlmostEqual(paragraph.caret(0)[0][0], 70)

    def test_skewed_space_between_different_baselines_does_not_steal_next_glyph(self):
        # MuPDF can synthesize a sloping space between a baseline and an upper
        # math glyph. Treating its quad as an orthogonal rectangle expands its
        # hit region over that following glyph.
        block = block_from_lines([list("A 1")])
        chars = block["lines"][0]["spans"][0]["chars"]
        for char, bounds in zip(chars, [(0, 20, 10, 40), (10, 0, 20, 40), (20, 0, 30, 20)]):
            char["bbox"] = bounds
        paragraph = TextParagraph(block)
        self.assertEqual(paragraph.hit_test((12.5, 25)), 1)
        self.assertEqual(paragraph.hit_test((17.5, 15)), 2)
        self.assertEqual(paragraph.hit_test((22, 10)), 2)
        self.assertEqual(paragraph.hit_test((28, 10)), 3)

    def test_unicode_mapping_and_raw_fixture_remain_unchanged(self):
        block = block_from_lines([["x", "\ufffd", "\ue001", "𝑥"]])
        block["lines"][0]["spans"][0]["font"] = "CambriaMath"
        before = deepcopy(block)
        paragraph = TextParagraph(block)
        self.assertEqual(paragraph.text, "x\ufffd\ue001𝑥")
        self.assertEqual(paragraph.spans[0]["font"], "CambriaMath")
        self.assertEqual(paragraph.selection(0, 5)["text"], paragraph.text)
        self.assertEqual(block, before)

    def test_from_page_extracts_once_without_image_payloads(self):
        calls = []
        block = block_from_lines([list("abc")])
        class FakePage:
            rotation_matrix = fitz.Matrix(1, 1)
            number = 17
            def get_text(self, mode, flags):
                calls.append((mode, flags))
                return {"blocks": [block]}
        model = PageTextGeometry.from_page(FakePage())
        for _ in range(10):
            paragraph = model.paragraph_at((25, 30))
            paragraph.selection(0, 2)
            paragraph.hit_test((28, 30))
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "rawdict")
        self.assertFalse(calls[0][1] & fitz.TEXT_PRESERVE_IMAGES)
        self.assertEqual(model.page_number, 17)

    def test_empty_paragraph_and_outside_hits_are_safe(self):
        paragraph = TextParagraph({"type": 0, "lines": [], "bbox": (0, 0, 10, 10)})
        self.assertEqual(paragraph.hit_test((0, 0)), 0)
        self.assertEqual(paragraph.selection(-8, 90)["text"], "")
        self.assertEqual(paragraph.word_range(0), (0, 0))
        self.assertFalse(paragraph.contains((5, 5)))
        self.assertEqual(utf16_length("A𝑥B"), 4)


if __name__ == "__main__":
    unittest.main()
