"""Placement, paint order and undo with overlapping text, vector marks and images."""
import unittest
import tempfile
from pathlib import Path

import pymupdf as fitz

from engine import PDFEngine


def bitmap(value):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0,0,20,20), False)
    pix.clear_with(value)
    return pix.tobytes('png')


def raster(page):
    return page.get_pixmap(matrix=fitz.Matrix(2,2)).samples


class ImagePlacementTests(unittest.TestCase):
    def setUp(self):
        self.e = PDFEngine()
        self.e.new()
        self.addCleanup(lambda: self.e.doc.close())

    def test_mixed_native_and_owned_layers_and_independent_reference(self):
        e = self.e
        page = e.doc[0]
        first = fitz.Rect(30,40,130,140)
        target = fitz.Rect(70,70,150,150)
        front = fitz.Rect(90,80,170,160)
        page.insert_image(first, stream=bitmap(45))
        page.insert_text((60,110), 'Foreground label', fontsize=19)
        page.draw_line((40,105),(180,105),color=(1,0,0),width=3)
        owned = e.insert_image(0, front, image_bytes=bitmap(180))
        original = raster(e.doc[0])
        top, bottom = e.images_at(0,(110,115))
        self.assertEqual(top['id'], owned['id'])
        self.assertEqual(bottom['kind'],'native-image')
        result = e.transform_image(bottom,target)
        self.assertTrue(result['supported'])
        with fitz.open() as doc:
            ref=doc.new_page(width=page.rect.width,height=page.rect.height)
            ref.insert_image(target,stream=bitmap(45))
            ref.insert_text((60,110), 'Foreground label', fontsize=19)
            ref.draw_line((40,105),(180,105),color=(1,0,0),width=3)
            ref.insert_image(front,stream=bitmap(180))
            self.assertEqual(raster(e.doc[0]),raster(ref))
        self.assertEqual([h['id'] for h in e.images_at(0,(110,115))],[top['id'],result['id']])
        with fitz.open(stream=e.doc.tobytes(), filetype='pdf') as saved:
            self.assertEqual(raster(saved[0]), raster(e.doc[0]))
        self.assertTrue(e.undo())
        self.assertEqual(original, raster(e.doc[0]))

    def test_shared_image_with_local_clip_flips_and_unrelated_page_clip(self):
        e = self.e
        page = e.doc[0]
        page.insert_image((0,0,50,50),stream=bitmap(55))
        resource = page.get_images()[0][7]
        height = page.rect.height
        def program(x, y):
            return (f'q 1 0 0 -1 0 {height} cm 0 0 {page.rect.width} {height} re W n '
                    f'q {x+5} {y+10} 40 30 re W* n q 50 0 0 -50 {x} {y+50} cm /{resource} Do Q Q '
                    f'q 100 0 0 -50 90 130 cm /{resource} Do Q '
                    '1 0 0 RG 3 w 12 84 m 203 84 l S Q').encode()
        e.doc.update_stream(page.get_contents()[0],program(40,50))
        original = raster(page)
        handle = e.image_at(0,(60,70))
        self.assertEqual(handle['rect'],[45,60,85,90])
        e.transform_image(handle,(65,77,105,107))
        with fitz.open(stream=e.doc.tobytes(), filetype='pdf') as ref:
            pg = ref[0]
            ref.update_stream(pg.get_contents()[0],program(60,67))
            self.assertEqual(raster(e.doc[0]),raster(pg))
        self.assertTrue(e.undo())
        self.assertEqual(original,raster(e.doc[0]))

    def test_polygon_cutout_moves_with_original_call_and_can_be_replaced(self):
        e = self.e
        p = e.doc[0]
        p.insert_image((20,20,120,120), stream=bitmap(70))
        name = p.get_images()[0][7]
        pg_height = p.rect.height
        def program(x,y):
            return (f'q 1 0 0 -1 0 {pg_height} cm q 1 0 0 1 {x} {y} cm '
                    f'0 0 m 100 0 l 0 100 l h W n q 100 0 0 -100 0 100 cm /{name} Do Q Q '
                    '1 0 0 RG 3 w 24 90 m 160 90 l S Q').encode()
        e.doc.update_stream(p.get_contents()[0],program(20,20))
        before = raster(p)
        self.assertFalse(e.images_at(0,(110,110)))
        handle, = e.images_at(0,(30,30))
        for x,y in ((30,40),(45,60)):
            handle = e.transform_image(handle,(x,y,x+100,y+100))
            self.assertEqual(e.doc[0].read_contents().count(b'%PaperDeskImagePlacement'),1)
            with fitz.open(stream=e.doc.tobytes(),filetype='pdf') as doc:
                pg = doc[0]
                doc.update_stream(pg.get_contents()[0],program(x,y))
                self.assertEqual(raster(e.doc[0]),raster(pg))
        moved = raster(e.doc[0])
        qa = Path(__file__).resolve().parents[1]/'.build/qa/image_placements/image'
        qa.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=qa) as temp:
            replacement = Path(temp)/'replacement.png'
            replacement.write_bytes(bitmap(170))
            e.replace_image(0,handle['rect'],replacement,handle)
        self.assertEqual(e.doc[0].get_pixmap().pixel(52,74),(170,170,170))
        self.assertEqual(e.doc[0].get_pixmap().pixel(138,155),(255,255,255))
        self.assertTrue(e.undo())
        self.assertEqual(moved,raster(e.doc[0]))
        self.assertTrue(e.undo())
        self.assertTrue(e.undo())
        self.assertEqual(before,raster(e.doc[0]))


if __name__ == '__main__':
    unittest.main()
