"""Regression checks for native text next to independent artwork."""
from pathlib import Path
import tempfile
import unittest

import pymupdf as fitz

from engine import PDFEngine
import pdf_objects as objects


QA = Path(__file__).resolve().parents[1] / '.build/qa/native_text_movement/text'
TEXT = 'Adjacent native text'


class NativeTextMovementTests(unittest.TestCase):
    def setUp(self):
        self.engine = PDFEngine()
        self.engine.new()

    def tearDown(self):
        self.engine.doc.close()

    def insert_text(self):
        page = self.engine.doc[0]
        page.insert_text((70, 116), TEXT, fontsize=16, fontname='tiro')
        return fitz.Rect(next(block[:4] for block in page.get_text('blocks') if TEXT in block[4]))

    @staticmethod
    def bitmap():
        image = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 8, 8), False)
        image.clear_with(170)
        return image.tobytes('png')

    def test_move_inside_frame_with_owned_image_keeps_paint_order_and_fonts(self):
        page = self.engine.doc[0]
        page.draw_rect((25, 25, 285, 190), width=2, color=(.1, .5, .1))
        page.draw_rect((25, 25, 270, 102), color=None, fill=(.9, .93, 1))
        # Paint two separated segments as one path whose bounding box crosses text.
        shape = page.new_shape()
        shape.draw_line((35, 105), (66, 105))
        shape.draw_line((205, 105), (245, 105))
        shape.finish(width=.8)
        shape.commit()
        source = self.insert_text()
        image = self.engine.insert_image(0, (185, 102, 230, 145), image_bytes=self.bitmap())
        page = self.engine.doc[0]
        self.assertTrue(objects.intersects(source, image['rect']))
        before = objects.checked_pixmap(page)
        fonts = page.get_fonts(full=True)
        content = page.read_contents()
        plan = objects.native_plan(self.engine.doc, 0, source)
        self.assertEqual(len(plan['groups']), 1)
        insertion = plan['groups'][0][2]
        order = [kind for kind, _ in page.get_bboxlog()]

        capability = self.engine.text_block_capability(0, 0, source)
        self.assertTrue(capability['supported'], capability['reason'])
        target = source + (30, 40, 30, 40)
        self.engine.transform_text_block(0, 0, source, target, self.engine.revision)
        page = self.engine.doc[0]
        actual = page.read_contents()
        after = objects.checked_pixmap(page)
        self.assertEqual(actual[:insertion], content[:insertion])
        self.assertTrue(actual[insertion:].endswith(content[insertion:]))
        added = actual[insertion:len(actual) - (len(content) - insertion)]
        self.assertEqual([op.op for op in objects.operations(added)], [b'cm'])
        self.assertEqual(page.get_fonts(full=True), fonts)
        self.assertEqual([kind for kind, _ in page.get_bboxlog()], order)
        self.assertEqual(page.get_textbox(target).strip(), TEXT)
        self.assertFalse(page.get_textbox(source).strip())
        self.assertNotEqual(before.samples, after.samples)
        self.assertTrue(objects.outside_equal(before, after, source | target))

        QA.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=QA) as directory:
            result = Path(directory) / 'result.pdf'
            self.engine.save_copy(result)
            with fitz.open(result) as reopened:
                self.assertEqual(reopened[0].get_textbox(target).strip(), TEXT)
                self.assertEqual(objects.checked_pixmap(reopened[0]).samples, after.samples)
        self.assertTrue(self.engine.undo())
        self.assertEqual(objects.checked_pixmap(self.engine.doc[0]).samples, before.samples)

    def test_reflow_keeps_point_size_and_foreground_image(self):
        self.engine.doc[0].draw_rect((25, 25, 285, 210), color=(.1, .5, .1))
        source = self.insert_text()
        overlay = fitz.Rect(111, 100, 180, 170)
        self.engine.insert_image(0, overlay, image_bytes=self.bitmap())
        page = self.engine.doc[0]
        before = objects.checked_pixmap(page).samples
        foreground = page.get_pixmap(clip=overlay).samples
        target = fitz.Rect(source.x0, source.y0, source.x0 + 82, source.y0 + 80)
        block = self.engine.transform_text_block(0, 0, source, target, self.engine.revision)
        page = self.engine.doc[0]
        self.assertTrue(block['supported'], block['reason'])
        self.assertEqual(block['source']['size'], 16)
        self.assertEqual(page.get_textbox(target).split(), TEXT.split())
        self.assertEqual({round(span['size'], 2) for span in page.get_texttrace()}, {16.})
        self.assertEqual(page.get_pixmap(clip=overlay).samples, foreground)
        types = [kind for kind, _ in page.get_bboxlog()]
        self.assertLess(max(i for i, kind in enumerate(types) if kind == 'fill-text'), types.index('fill-image'))
        after = objects.checked_pixmap(page).samples
        self.assertNotEqual(before, after)
        QA.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=QA) as directory:
            result = Path(directory) / 'reflow.pdf'
            self.engine.save_copy(result)
            with fitz.open(result) as reopened:
                self.assertEqual(objects.checked_pixmap(reopened[0]).samples, after)
                self.assertEqual(reopened[0].get_pixmap(clip=overlay).samples, foreground)
        self.assertTrue(self.engine.undo())
        self.assertEqual(objects.checked_pixmap(self.engine.doc[0]).samples, before)

    def test_foreground_vector_hole_allows_native_move(self):
        source = self.insert_text()
        page = self.engine.doc[0]
        shape = page.new_shape()
        shape.draw_rect((25, 25, 300, 220))
        shape.draw_rect((50, 60, 260, 190))
        shape.finish(color=None, fill=(.1, .5, .7), even_odd=True)
        shape.commit()
        capability = self.engine.text_block_capability(0, 0, source)
        self.assertTrue(capability['supported'], capability['reason'])
        target = source + (10, 42, 10, 42)
        self.engine.transform_text_block(0, 0, source, target)
        self.assertEqual(self.engine.doc[0].get_textbox(target).strip(), TEXT)

    def test_rotated_native_text_can_move_but_cannot_reflow(self):
        page = self.engine.doc[0]
        page.insert_text((190, 295), TEXT, fontsize=16, fontname='tiro', rotate=90)
        doc = self.engine.doc
        xref = page.get_contents()[-1]
        original = doc.xref_stream(xref)
        # Keep the rotation in graphics state outside BT, where the object is isolatable.
        doc.update_stream(xref, original.replace(b'BT\n0 1 -1 0 0 0 cm', b'0 1 -1 0 0 0 cm\nBT', 1))
        source = fitz.Rect(page.get_text('blocks')[0][:4])
        self.assertFalse(objects.native_plan(self.engine.doc, 0, source)['horizontal'])
        before = objects.checked_pixmap(page).samples
        with self.assertRaisesRegex(ValueError, '旋转或倾斜'):
            self.engine.transform_text_block(0, 0, source, source + (0, 0, 20, 30))
        self.assertEqual(objects.checked_pixmap(self.engine.doc[0]).samples, before)
        target = source + (20, 30, 20, 30)
        self.engine.transform_text_block(0, 0, source, target)
        self.assertEqual(self.engine.doc[0].get_textbox(target).strip(), TEXT)
        self.assertEqual(self.engine.doc[0].get_texttrace()[0]['dir'], (0., -1.))

    def test_unrelated_image_clip_does_not_constrain_text(self):
        source = self.insert_text()
        page = self.engine.doc[0]
        page.insert_image((145, 90, 235, 128), stream=self.bitmap())
        doc = self.engine.doc
        xref = page.get_contents()[-1]
        original = doc.xref_stream(xref)
        # The triangular clipping path overlaps source coordinates but is scoped to the image.
        clip = b'q 145 695 m 235 695 l 195 755 l h W n\n'
        doc.update_stream(xref, clip + original + b'\nQ')
        plan = objects.native_plan(doc, 0, source)
        self.assertEqual(plan['clips'], [])
        before = objects.checked_pixmap(doc[0])
        target = source + (0, 90, 0, 90)
        self.engine.transform_text_block(0, 0, source, target, self.engine.revision)
        page = doc[0]
        self.assertTrue(page.read_contents().endswith(clip + original + b'\nQ'))
        self.assertEqual(page.get_textbox(target).strip(), TEXT)
        self.assertTrue(objects.outside_equal(before, objects.checked_pixmap(page), source | target))

    def test_native_preflight_preserves_annotations_links_and_widgets(self):
        source = self.insert_text()
        doc = self.engine.doc
        page = doc[0]
        page.add_freetext_annot((310, 190, 480, 260), 'Annotation kept')
        page.insert_link({'kind': fitz.LINK_URI, 'from': fitz.Rect(310, 293, 420, 321),
                          'uri': 'https://example.invalid/'})
        widget = fitz.Widget()
        widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
        widget.field_name = 'Field kept'
        widget.field_value = 'Local value'
        widget.rect = fitz.Rect(310, 350, 420, 376)
        page.add_widget(widget)
        page = doc.reload_page(page)
        image = self.engine.insert_image(0, (310, 450, 420, 500), image_bytes=self.bitmap())
        before = [doc.xref_object(xref) for xref in range(1, doc.xref_length())]
        capability = self.engine.text_block_capability(0, 0, source)
        self.assertTrue(capability['supported'], capability['reason'])
        self.assertTrue(any(obj['id'] == image['id'] for obj in self.engine.owned_objects(0)))
        self.assertEqual([doc.xref_object(xref) for xref in range(1, doc.xref_length())], before)

    def test_text_clip_stays_in_force(self):
        source = self.insert_text()
        doc = self.engine.doc
        xref = doc[0].get_contents()[-1]
        original = doc.xref_stream(xref)
        clipped = original.replace(b'BT', b'40 685 225 96 re W n BT', 1)
        doc.update_stream(xref, clipped)
        plan = objects.native_plan(doc, 0, source)
        self.assertEqual(plan['clips'], [(40., 61., 265., 157.)])
        before = objects.checked_pixmap(doc[0]).samples
        with self.assertRaisesRegex(ValueError, '目标超出'):
            self.engine.transform_text_block(0, 0, source, source + (0, 125, 0, 125))
        self.assertEqual(before, objects.checked_pixmap(doc[0]).samples)
        target = source + (20, 21, 20, 21)
        self.engine.transform_text_block(0, 0, source, target)
        self.assertIn(b'40 685 225 96 re W n', doc[0].read_contents())
        self.assertEqual(doc[0].get_textbox(target).strip(), TEXT)


if __name__ == '__main__':
    unittest.main()
