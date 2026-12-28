"""PDF write and fidelity checks for formula regions spanning multiple paint operations."""
import unittest

import pymupdf as fitz

from engine import PDFEngine
from tests_pdf_objects import pixels, vector


class FormulaRegionGeometryTests(unittest.TestCase):
    def setUp(self):
        self.engine = PDFEngine()
        self.engine.new()
        self.addCleanup(lambda: self.engine.doc.close())
        self.source = {'format': 'latex', 'text': 'x', 'renderer': 'synthetic'}

    def replace(self, box):
        return self.engine.replace_formula_region(0, box, vector(), self.source,
                                                  self.engine.revision, confirmed=True)

    def test_multisubpath_background_keeps_hole_and_visible_fill(self):
        p = self.engine.doc[0]
        shape = p.new_shape()
        for points in [[(12,12),(260,12),(260,150),(12,150),(12,12)],
                       [(170,35),(220,35),(220,115),(170,115),(170,35)]]:
            shape.draw_polyline(points)
        shape.finish(color=None, fill=(.3,.6,.8), even_odd=True)
        shape.commit()
        p.insert_text((55,75), 'x+1')
        p.insert_text((178,75), 'y+1')
        original = pixels(p)
        for box in [(51,60,82,82), (174,60,205,82)]:
            self.assertTrue(self.replace(box)['supported'])
            self.assertTrue(self.engine.undo())
            self.assertEqual(original, pixels(self.engine.doc[0]))

    def test_slightly_clipped_neighbor_is_retained_but_cut_target_is_rejected(self):
        p = self.engine.doc[0]
        p.insert_text((50,85), 'x²', fontsize=18)
        p.insert_text((72,85), 'Next', fontsize=18)
        original = pixels(p)
        self.assertTrue(self.replace((45,62,73,95))['supported'])
        self.assertTrue(self.engine.doc[0].search_for('Next'))
        self.assertTrue(self.engine.undo())
        self.assertEqual(original, pixels(self.engine.doc[0]))
        self.assertFalse(self.engine.formula_region_capability(0, (55,62,73,95))['supported'])

    def test_annotations_protect_region_and_background_analysis_preserves_source(self):
        p = self.engine.doc[0]
        image = fitz.Pixmap(fitz.csRGB, fitz.IRect(0,0,80,80), False)
        image.clear_with(240)
        p.insert_image((0,0,200,200), pixmap=image)
        p.insert_text((50,85), 'x²', fontsize=18)
        annot = p.add_rect_annot((45,65,74,90))
        ref = annot.xref
        before = self.engine.doc.xref_object(ref)
        self.assertFalse(self.engine.formula_region_capability(0, (40,60,80,95))['supported'])
        self.assertEqual(before, self.engine.doc.xref_object(ref))
        annot.set_rect((90,100,110,120))
        annot.update()
        before = self.engine.doc.xref_object(ref)
        self.assertTrue(self.engine.formula_region_capability(0, (40,60,80,95))['supported'])
        self.engine._remaining_text_layers(p, fitz.Rect(40,60,80,95))
        self.assertEqual(before, self.engine.doc.xref_object(ref))


if __name__ == '__main__':
    unittest.main()
