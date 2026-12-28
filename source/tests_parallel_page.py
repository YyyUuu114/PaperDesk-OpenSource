"""Pixel checks for removal, preservation, rotation, and safe text fitting."""
import json
import unittest
from unittest.mock import patch

import pymupdf as fitz

from parallel_page import compose_translated_page
from parallel_segments import extract_page_segments
from pdf_objects import outside_equal
from engine import PDFEngine


def raster(block):
    return fitz.Pixmap(block.png)


class ParallelPageTests(unittest.TestCase):
    def test_replaces_text_without_ghosts_or_covering_background_graphics_or_image(self):
        with fitz.open() as doc:
            page = doc.new_page(width=320, height=240)
            page.draw_rect(page.rect, color=None, fill=(.80, .90, .95))
            page.insert_text((46, 70), 'Device response measurement', fontsize=14)
            page.draw_line((30, 113), (100, 113), color=(.8, .2, .1), width=3)
            image = fitz.Pixmap(fitz.csRGB, 8, 8, bytes((40, 110, 145)) * 64, False)
            page.insert_image((180, 110, 276, 204), pixmap=image)
            before = page.get_pixmap()
            source = doc.tobytes(no_new_id=True)
            segment, = extract_page_segments(page).segments
            result = compose_translated_page(source, [segment], {segment['id']: '设备响应'}, scale=1)
            self.assertEqual(result.rendered_ids, (segment['id'],))
            after = raster(result)
            self.assertTrue(outside_equal(before, after, segment['display_rect'], 1))
            self.assertNotEqual(before.samples, after.samples)
            # The tail of the longer English source must return to the
            # original blue backing after placing the short translation.
            x0, y0, x1, y1 = map(int, segment['source_rect'])
            tail = [(x, y) for x in range(x1 - 40, x1 - 2) for y in range(y0 + 2, y1 - 2)]
            background = before.pixel(x1 + 2, y0 + 2)
            self.assertTrue(any(before.pixel(x, y) != background for x, y in tail))
            self.assertTrue(all(after.pixel(x, y) == background for x, y in tail))
            self.assertTrue(any(after.pixel(x, y) != background for x in range(x0, x0 + 45)
                                for y in range(y0 + 2, y1 - 2)))
            self.assertEqual(doc.tobytes(no_new_id=True), source)

    def test_inline_formula_and_rotation_keep_original_geometry(self):
        with fitz.open() as doc:
            page = doc.new_page(width=310, height=215)
            page.insert_text((33, 82), 'The current level', fontsize=14)
            page.insert_text((165, 82), 's', fontname='symb', fontsize=15)
            page.insert_text((185, 82), ' is measured here.', fontsize=14)
            page.set_rotation(90)
            map_ = extract_page_segments(page)
            self.assertEqual(len(map_.translation_records()), 2)
            formula, = [r for r in map_.segments if not r['translatable']]
            translations = {r['id']: '实验' for r in map_.translation_records()}
            result = compose_translated_page(doc.tobytes(), map_.segments, translations, scale=1)
            self.assertEqual((result.width, result.height), (215, 310))
            self.assertEqual(set(result.rendered_ids), set(translations))
            x0, y0, x1, y1 = map(int, formula['display_rect'])
            before, after = page.get_pixmap(), raster(result)
            self.assertTrue(any(before.pixel(x, y) != (255,) * 3
                                for x in range(x0, x1) for y in range(y0, y1)))
            self.assertTrue(all(before.pixel(x, y) == after.pixel(x, y)
                                for x in range(x0, x1) for y in range(y0, y1)))

    def test_overflow_keeps_original_instead_of_erasing_it(self):
        with fitz.open() as doc:
            page = doc.new_page()
            page.insert_text((30, 64), 'One word', fontsize=12)
            record, = extract_page_segments(page).segments
            original = page.get_pixmap()
            result = compose_translated_page(doc.tobytes(), [record], {record['id']: '过长的译文' * 180}, scale=1)
            self.assertFalse(result.rendered_ids)
            self.assertEqual(raster(result).samples, original.samples)

    def test_page_with_scanned_image_and_hidden_text_stays_visually_identical(self):
        with fitz.open() as doc:
            doc.new_page()
            page = doc.new_page(width=80, height=80)
            image = fitz.Pixmap(fitz.csRGB, 8, 8, bytes((90, 130, 110)) * 64, False)
            page.insert_image(page.rect, pixmap=image)
            page.insert_text((8, 35), 'OCR', fontsize=12, render_mode=3)
            mapping = extract_page_segments(page)
            self.assertTrue(mapping.scanned)
            record, = mapping.segments
            result = compose_translated_page(doc.tobytes(), [record], {record['id']: '文字'},
                                             scale=1, page_index=1)
            self.assertFalse(result.rendered_ids)
            self.assertEqual(raster(result).samples, page.get_pixmap().samples)

    def test_text_and_flat_ink_highlights_render_at_exact_positions_after_translation(self):
        eng = PDFEngine()
        eng.new()
        expected = PDFEngine()
        expected.new()
        try:
            page = eng.doc[0]
            page.set_mediabox(fitz.Rect(0, 0, 320, 240))
            page.draw_rect(page.rect, color=None, fill=(.88, .92, .97))
            page.insert_text((43, 73), 'A long source paragraph', fontsize=14)
            segment, = extract_page_segments(page).segments
            records = json.loads(json.dumps([segment]))  # Identical to the layout worker input.
            translations = {segment['id']: '译文标记'}
            plain = compose_translated_page(eng.doc.tobytes(), records, translations, scale=2)
            self.assertEqual(plain.rendered_ids, (segment['id'],))
            path = [(62, 69), (120, 73), (225, 75)]
            eng.highlight_quads(0, records[0]['source_quads'])
            eng.add_highlighter_stroke(0, path, width=9, color=(.4, .9, .2))
            marked = compose_translated_page(eng.doc.tobytes(), records, translations, scale=2)
            self.assertEqual(marked.rendered_ids, (segment['id'],))
            # Independent expected raster: place the unmarked translated image
            # at exact size, then draw the same two native annotation appearances.
            image = expected.doc[0]
            image.set_mediabox(fitz.Rect(0, 0, 320, 240))
            image.insert_image(image.rect, stream=plain.png)
            expected.highlight_quads(0, records[0]['source_quads'])
            expected.add_highlighter_stroke(0, path, width=9, color=(.4, .9, .2))
            proof = expected.doc[0].get_pixmap(matrix=fitz.Matrix(2, 2))
            self.assertEqual(raster(marked).samples, proof.samples)
        finally:
            eng.doc.close()
            expected.doc.close()

    def test_protected_picture_overlap_does_not_block_a_separate_paragraph(self):
        with fitz.open() as doc:
            page = doc.new_page(width=320, height=240)
            img = fitz.Pixmap(fitz.csRGB, 8, 8, bytes((90, 130, 110)) * 64, False)
            page.insert_image((20, 20, 295, 104), pixmap=img)
            page.insert_text((36, 66), 'Printed over raster', fontsize=14)
            page.insert_text((36, 145), 'Ordinary body text here', fontsize=14)
            first, second = extract_page_segments(page).segments
            safe = compose_translated_page(doc.tobytes(), [first, second],
                    {first['id']: '图中文字', second['id']: '正文译文'}, scale=1)
            self.assertEqual(safe.rendered_ids, (second['id'],))
            self.assertTrue(outside_equal(page.get_pixmap(), raster(safe), second['display_rect'], 1))

    def test_embedded_vector_figure_keeps_labels_and_leaves_caption_translatable(self):
        with fitz.open() as doc, fitz.open() as figure:
            art = figure.new_page(width=180, height=105)
            art.draw_rect((17, 8, 164, 67), fill=(.88, .94, .95))
            art.draw_line((22, 56), (150, 21), color=(.2, .3, .6), width=3)
            art.insert_text((40, 87), 'Internal series label', fontsize=12)
            page = doc.new_page(width=360, height=310)
            bounds = fitz.Rect(65, 30, 245, 135)
            page.show_pdf_page(bounds, figure, 0)
            page.insert_text((65, 158), 'Figure caption outside the graphic', fontsize=12)
            page.insert_text((65, 212), 'Independent body paragraph', fontsize=12)
            entries = extract_page_segments(page).segments
            caption = next(r['id'] for r in entries if r['text'].startswith('Figure caption'))
            body = next(r['id'] for r in entries if r['text'].startswith('Independent body'))
            translations = {r['id']: '模型绘制结果' for r in entries}
            result = compose_translated_page(doc.tobytes(), entries, translations, scale=1.5)
            self.assertEqual(set(result.rendered_ids), {caption, body})
            a, b = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5)), raster(result)
            patch_bounds = (bounds * 1.5).irect
            self.assertTrue(all(a.pixel(x, y) == b.pixel(x, y)
                for y in range(patch_bounds.y0, patch_bounds.y1) for x in range(patch_bounds.x0, patch_bounds.x1)))

    def test_failed_batch_isolates_the_conflicting_paragraph(self):
        with fitz.open() as doc:
            page = doc.new_page(width=385, height=300)
            for y, text in [(48, 'First ordinary paragraph'), (120, 'Problem paragraph'),
                            (210, 'Last ordinary paragraph')]:
                page.insert_text((45, y), text, fontsize=15)
            entries = extract_page_segments(page).segments
            by_text = {r['text']: r['id'] for r in entries}
            translations = {key: '安全译文' for key in by_text.values()}
            native_apply = fitz.Page.apply_redactions

            def corrupt_only_problem(working, **options):
                result = native_apply(working, **options)
                if 'Problem paragraph' not in working.get_text():
                    working.insert_text((42, 255), 'Unexpected retained glyphs')
                return result

            with patch.object(fitz.Page, 'apply_redactions', corrupt_only_problem):
                result = compose_translated_page(doc.tobytes(), entries, translations, scale=1.5)
            self.assertEqual(set(result.rendered_ids), {by_text['First ordinary paragraph'],
                                                       by_text['Last ordinary paragraph']})
            a, b = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5)), raster(result)
            before, after = a.samples, b.samples
            for lo, hi in ((150, 200), (350, a.height)):
                self.assertTrue(before[a.stride*lo:a.stride*hi] == after[b.stride*lo:b.stride*hi])

    def test_directly_painted_plot_and_table_keep_labels_and_render_captions(self):
        with fitz.open() as doc:
            page = doc.new_page(width=395, height=280)
            plot = fitz.Rect(35, 45, 170, 145)
            table = fitz.Rect(230, 50, 368, 132)
            page.draw_rect(plot)
            for y in (63, 82, 110, 124):
                page.draw_line((44, y), (156, y), width=.25)
            page.draw_line((46, 113), (151, 57), width=1)
            page.insert_text((71, 132), 'Series legend', fontsize=10)
            for y in (50, 77, 132):
                page.draw_line((table.x0, y), (table.x1, y), width=.45)
            page.insert_text((241, 66), 'Column label', fontsize=10)
            page.insert_text((41, 191), 'Independent plot caption', fontsize=12)
            page.insert_text((234, 191), 'Independent table caption', fontsize=12)
            entries = extract_page_segments(page).segments
            translations = {r['id']: '安全译文' for r in entries}
            result = compose_translated_page(doc.tobytes(), entries, translations, scale=1)
            self.assertEqual(set(result.rendered_ids), {r['id'] for r in entries if 'caption' in r['text']})
            a, b = page.get_pixmap(), raster(result)
            for region in (plot.irect, table.irect):
                self.assertTrue(all(a.pixel(x, y) == b.pixel(x, y)
                                for y in range(region.y0, region.y1) for x in range(region.x0, region.x1)))

    def test_solid_banner_and_adjacent_bullets_keep_ordinary_title_and_body_translatable(self):
        with fitz.open() as doc:
            page = doc.new_page(width=320, height=220)
            page.draw_rect((0, 0, 320, 51), color=None, fill=(.3, .45, .7))
            page.insert_text((31, 64), 'The Z-score method', fontsize=19)
            # The built-in WinAnsi face writes U+2022 through its byte 0x95.
            page.insert_text((31, 119), '\x95 First complete line', fontsize=18)
            page.insert_text((31, 141), '\x95 Second complete line', fontsize=18)
            mapping = extract_page_segments(page)
            by_text = {r['text']: r['id'] for r in mapping.translation_records()}
            translations = {by_text['The Z-score method']: '标准分数法',
                            by_text['First complete line']: '第一行',
                            by_text['Second complete line']: '第二行'}
            result = compose_translated_page(doc.tobytes(), mapping.segments, translations, scale=1)
            self.assertEqual(set(result.rendered_ids), set(translations))
            source, translated = page.get_pixmap(), raster(result)
            self.assertEqual(translated.pixel(5, 37), source.pixel(5, 37))
            for mark in (r for r in mapping.segments if r['text'] == '•'):
                x0, y0, x1, y1 = map(int, mark['display_rect'])
                self.assertTrue(all(source.pixel(x, y) == translated.pixel(x, y)
                                    for x in range(x0, x1) for y in range(y0, y1)))
