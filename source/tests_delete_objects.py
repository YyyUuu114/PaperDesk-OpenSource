"""Verify deletion of one placement against the PDF that was underneath it."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pymupdf as fitz

from engine import PDFEngine
import pdf_objects as objects
from text_geometry import PageTextGeometry


def gray(value):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0,0,24,24),False)
    pix.clear_with(value)
    return pix.tobytes('png')


def raster(page):
    return page.get_pixmap(matrix=fitz.Matrix(2,2)).digest


class DeleteObjectTests(unittest.TestCase):
    def setUp(self):
        self.e = PDFEngine()
        self.e.new()
        self.addCleanup(lambda: self.e.doc.close())
        qa = Path(__file__).resolve().parents[1]/'.build/qa/delete_objects/core'
        qa.mkdir(parents=True,exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=qa)
        self.addCleanup(self.tmp.cleanup)

    def verify_commit(self, before, expected, history):
        e = self.e
        self.assertEqual(len(e._undo),history+1)
        self.assertEqual(raster(e.doc[0]),expected)
        path = Path(self.tmp.name)/'deleted.pdf'
        e.save_copy(path)
        with fitz.open(path) as result:
            self.assertEqual(raster(result[0]),expected)
        self.assertTrue(e.undo())
        self.assertEqual(raster(e.doc[0]),before)
        self.assertTrue(e.redo())
        self.assertEqual(raster(e.doc[0]),expected)

    def test_owned_image_and_text_reveal_the_underlying_content(self):
        e = self.e
        for kind in ('text','image'):
            with self.subTest(kind=kind):
                e.new()
                p = e.doc[0]
                p.insert_image((40,40,180,180),stream=gray(155))
                p.insert_text((50,80),'Underneath')
                expected = raster(p)
                h = (e.add_text(0,(42,55,140,85),'Authored') if kind=='text'
                     else e.insert_image(0,(55,55,145,145),image_bytes=gray(50)))
                before = raster(p)
                history = len(e._undo)
                e.delete_object(h)
                self.assertFalse(e.owned_objects(0))
                self.verify_commit(before,expected,history)
                with self.assertRaises(ValueError):
                    e.delete_object(h)

    def test_native_shared_image_removes_only_selected_call(self):
        e = self.e
        p = e.doc[0]
        xref = p.insert_image((35,50,125,140),stream=gray(70))
        p.insert_text((45,82),'Cover')
        expected = raster(p)
        p.insert_image((65,65,155,155),xref=xref)
        e.doc.fullcopy_page(0)
        before = raster(e.doc[0])
        top,bottom = e.images_at(0,(86,90))
        self.assertEqual(top['xref'],bottom['xref'])
        history = len(e._undo)
        e.delete_object(top)
        self.assertEqual(raster(e.doc[1]),before)
        self.assertEqual(len(e.doc[0].get_image_info()),1)
        self.verify_commit(before,expected,history)

    def test_native_block_checks_block_identity_and_math_and_restores_on_failure(self):
        e = self.e
        p = e.doc[0]
        p.insert_image((40,20,190,160),stream=gray(180))
        p.insert_text((80,70),'Neighbour')
        p.insert_text((80,200),'x²')
        expected = raster(p)
        p.insert_text((80,130),'Remove this line')
        before = raster(p)
        paragraphs = {s.text:s for s in PageTextGeometry.from_page(p).paragraphs}
        chosen = paragraphs['Remove this line']
        history = len(e._undo)
        rev = e.revision
        with self.assertRaises(ValueError):
            e.delete_text_block(0,paragraphs['Neighbour'].block_index,chosen.source_bbox,rev)
        with self.assertRaises(ValueError):
            e.delete_text_block(0,paragraphs['x²'].block_index,paragraphs['x²'].source_bbox,rev)
        with patch.object(objects,'outside_equal',return_value=False), self.assertRaises(ValueError):
            e.delete_text_block(0,chosen.block_index,chosen.source_bbox,rev)
        self.assertEqual(len(e._undo),history)
        self.assertEqual(raster(e.doc[0]),before)
        e.delete_text_block(0,chosen.block_index,chosen.source_bbox,e.revision)
        self.assertNotIn('Remove',e.doc[0].get_text())
        self.verify_commit(before,expected,history)


if __name__ == '__main__':
    unittest.main()
