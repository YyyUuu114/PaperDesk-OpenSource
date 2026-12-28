"""Paragraph IDs follow native text geometry across columns and display rotations."""
import unittest

import pymupdf as fitz

from parallel_segments import extract_page_segments
from tests_text_geometry import block_from_lines
from text_geometry import PageTextGeometry


class ParallelSegmentsTests(unittest.TestCase):
    def test_reading_columns_with_spanning_heading(self):
        with fitz.open() as doc:
            page = doc.new_page(width=600, height=420)
            # Deliberately put right-column records into the PDF stream first.
            for loc, text in (
                ((310, 100), 'Right first paragraph.'), ((310, 150), 'Right second paragraph.'),
                ((35, 150), 'Left second paragraph.'), ((35, 100), 'Left first paragraph.'),
                ((30, 52), 'A very wide heading about the layouts in both columns')):
                page.insert_text(loc, text, fontsize=15)
            records = extract_page_segments(page).segments
            self.assertEqual([r['text'] for r in records], [
                'A very wide heading about the layouts in both columns',
                'Left first paragraph.', 'Left second paragraph.',
                'Right first paragraph.', 'Right second paragraph.'])

    def test_rotation_roundtrip_and_subset_selects_correct_column(self):
        with fitz.open() as doc:
            page = doc.new_page(width=320, height=180)
            page.insert_text((25, 48), 'Identical words', fontsize=14)
            page.insert_text((195, 48), 'Identical words', fontsize=14)
            original = extract_page_segments(page)
            ids = tuple(r['id'] for r in original.segments)
            self.assertNotEqual(*ids)
            page.set_rotation(90)
            turned = extract_page_segments(page)
            self.assertEqual(tuple(r['id'] for r in turned.segments), ids)
            self.assertEqual(turned.segments[1]['source_rect'], original.segments[1]['source_rect'])
            choice = turned.selection(ids[1], 0, 9)
            self.assertEqual(choice['text'], 'Identical')
            self.assertEqual(turned.ids_for_selection(choice), (ids[1],))
            self.assertEqual(turned.ids_for_selection({**choice, 'page': 99}), ())
            display = fitz.Point(220, 44) * page.rotation_matrix
            self.assertEqual(turned.id_at(display), ids[1])
            self.assertEqual(turned.ids_for_selection(turned.selection(ids[0], 2, 2)), ())
            self.assertIsNone(turned.selection('nonexistent'))
            with fitz.open(stream=doc.tobytes(), filetype='pdf') as reopened:
                self.assertEqual(tuple(r['id'] for r in extract_page_segments(reopened[0]).segments), ids)

    def test_recovered_math_is_selectable_but_excluded_from_translation(self):
        block = block_from_lines(['AB𝑥CD'])
        first = block['lines'][0]['spans'][0]
        rows = first['chars']
        block['lines'][0]['spans'] = [
            {**first, 'chars': rows[:2]},
            {**first, 'font': 'CambriaMath', 'chars': [{**rows[2], 'raw_c': '\ufffd'}]},
            {**first, 'chars': rows[3:]},
        ]
        geometry = PageTextGeometry.from_rawdict({'blocks': [block]})
        with fitz.open() as doc:
            page = doc.new_page()
            mapping = extract_page_segments(page, geometry=geometry)
        left, formula, right = mapping.segments
        self.assertEqual(tuple(r['text'] for r in (left, formula, right)), ('AB', '𝑥', 'CD'))
        self.assertEqual([r['text'] for r in mapping.translation_records()], ['AB', 'CD'])
        math = mapping.selection(formula['id'], 0, 1)   # A partial surrogate is expanded to the glyph.
        self.assertEqual((math['text'], math['source_text']), ('𝑥', '\ufffd'))
        self.assertEqual(mapping.ids_for_selection(math), (formula['id'],))

    def test_empty_and_hidden_ocr_pages_have_no_request_records(self):
        with fitz.open() as doc:
            page = doc.new_page()
            mapping = extract_page_segments(page)
            self.assertEqual(mapping.segments, ())
            self.assertFalse(mapping.scanned)
            self.assertIsNone(mapping.id_at((0, 0)))
            page.insert_text((50, 70), 'Hidden OCR layer', render_mode=3)
            hidden = extract_page_segments(page)
            self.assertEqual(hidden.translation_records(), ())
            self.assertFalse(hidden.scanned)
            image = fitz.Pixmap(fitz.csRGB, 4, 4, bytes((50, 70, 90)) * 16, False)
            page.insert_image(page.rect, pixmap=image)
            self.assertTrue(extract_page_segments(page).scanned)

    def test_plain_font_equations_are_protected_but_hyphenated_words_translate(self):
        with fitz.open() as doc:
            page = doc.new_page()
            formulae = ['x + y', 'x + 1', 'y + 20', '2 * x', 'sin(x)']
            body = 'well-known results'
            for i, text in enumerate([*formulae, body]):
                y = 40 + i * 40
                page.insert_text((30, y), text, fontname='helv', fontsize=13)
            mapping = extract_page_segments(page)
            self.assertEqual([r['text'] for r in mapping.segments], [*formulae, body])
            self.assertEqual([r['text'] for r in mapping.translation_records()], [body])
