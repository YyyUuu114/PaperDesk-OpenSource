"""Transaction and fidelity regressions for owned/native object editing."""
import hashlib
from pathlib import Path
import tempfile
import unittest

import pymupdf as fitz
from engine import PDFEngine
import pdf_objects as objects

QA=Path(__file__).resolve().parents[1]/'.build/qa/pdf_objects'
QA.mkdir(parents=True,exist_ok=True)


def vector(w=120,h=60):
    d=fitz.open(); p=d.new_page(width=w,height=h)
    p.draw_line((10,h/2),(w-10,h/2),width=1)
    p.insert_text((w/3,h/3),'x',fontsize=12)
    data=d.tobytes(); d.close(); return data


def pixels(page):
    return page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).samples


class ObjectTests(unittest.TestCase):
    def setUp(self):
        self.e=PDFEngine(); self.e.new()
        self.temp=tempfile.TemporaryDirectory(dir=QA)
        self.source={'format':'latex','text':r'\frac{x}{1}','renderer':'synthetic'}

    def tearDown(self):
        self.e.doc.close(); self.temp.cleanup()

    def test_formula_lifecycle_and_stale_handle(self):
        original=pixels(self.e.doc[0])
        h=self.e.insert_formula(0,(50,70,170,130),vector(),self.source,self.e.revision)
        inserted=pixels(self.e.doc[0]); self.assertNotEqual(original,inserted)
        self.assertTrue(h['supported'])
        moved=self.e.transform_object(h,(80,170,260,260))
        with self.assertRaisesRegex(ValueError,'变化'): self.e.transform_object(h,(80,170,260,260))
        newsource={**self.source,'text':r'\frac{y}{2}'}
        replaced=self.e.replace_owned_formula(moved,vector(),newsource)
        self.assertEqual(replaced['source']['text'],newsource['text'])
        after=pixels(self.e.doc[0])
        path=Path(self.temp.name)/'roundtrip.pdf'; self.e.save(path)
        self.e.open(path)
        h=self.e.owned_objects(0)[0]
        self.assertTrue(h['supported']); self.assertEqual(h['source']['text'],newsource['text'])
        self.assertEqual(after,pixels(self.e.doc[0]))
        self.e.transform_object(h,(80,270,260,360))
        self.e.undo(); self.assertEqual(after,pixels(self.e.doc[0]))
        self.e.redo(); self.assertNotEqual(after,pixels(self.e.doc[0]))

    def test_text_reflow_keeps_size_and_rolls_back_overflow(self):
        h=self.e.add_text(0,(50,70,350,140),'A paragraph with enough words to wrap onto another line.',size=14)
        h=self.e.transform_object(h,(50,70,220,220))
        self.assertEqual(h['source']['size'],14)
        self.assertEqual(len(self.e.owned_objects(0)),1)
        before=pixels(self.e.doc[0]); undo=len(self.e._undo)
        with self.assertRaises(ValueError): self.e.transform_object(h,(50,70,60,80))
        self.assertEqual(before,pixels(self.e.doc[0])); self.assertEqual(undo,len(self.e._undo))
        h=self.e.owned_objects(0)[0]
        h=self.e.edit_owned_text(h,'Edited text')
        self.assertEqual(h['source']['text'],'Edited text')
        self.assertIn('Edited',self.e.doc[0].get_text())

    def test_convert_text_object_to_formula_keeps_overlying_content_and_identity(self):
        engine = self.e
        text = engine.add_text(0, (42, 70, 250, 120), 'x+1', size=14)
        foreground = fitz.Rect(65, 75, 85, 110)
        engine.doc[0].draw_rect(foreground, fill=(0, .4, .7), overlay=True)
        page = engine.doc[0]
        old_pixels = pixels(page)
        covered = page.get_pixmap(clip=foreground).samples
        history = len(engine._undo)
        converted = engine.convert_owned_text_to_formula(text, text['rect'], vector(), self.source)
        self.assertEqual((converted['kind'], converted['id']), ('formula', text['id']))
        self.assertTrue(converted['supported'])
        self.assertEqual(len(engine._undo), history + 1)
        self.assertEqual(page.get_pixmap(clip=foreground).samples, covered)
        self.assertFalse(page.search_for('x+1'))
        self.assertTrue(engine.undo())
        self.assertEqual(pixels(engine.doc[0]), old_pixels)
        self.assertEqual(engine.owned_objects(0)[0]['kind'], 'text')
        self.assertTrue(engine.redo())
        path = Path(self.temp.name) / 'converted.pdf'
        engine.save(path)
        engine.open(path)
        self.assertEqual(engine.owned_objects(0)[0]['source']['text'], self.source['text'])

    def test_integrity_clean_import_and_protection(self):
        h=self.e.insert_formula(0,(50,70,170,130),vector(),self.source)
        with self.assertRaisesRegex(ValueError,'对象编辑'):
            self.e.replace_text_at(0,(55,75,165,125),(55,75,165,125),'erase')
        self.e.mutate(lambda:self.e.doc[0].clean_contents())
        self.assertTrue(self.e.owned_objects(0)[0]['supported'])
        copied=fitz.open(); copied.insert_pdf(self.e.doc)
        self.assertTrue(objects.list_owned(copied,0,0)[0]['supported']); copied.close()
        h=self.e.owned_objects(0)[0]
        self.e.mutate(lambda:self.e.doc.update_stream(h['xref'],b'q Q'))
        self.assertFalse(self.e.owned_objects(0)[0]['supported'])
        with self.assertRaises(ValueError): self.e.transform_object(h,(50,170,170,230))

    def test_shared_placement_rejected(self):
        h=self.e.insert_formula(0,(50,70,170,130),vector(),self.source)
        self.e.doc.fullcopy_page(0)
        # fullcopy may clone outer resources: explicitly add a second invocation.
        p=self.e.doc[0]; x=self.e.doc.get_new_xref(); self.e.doc.update_object(x,'<<>>')
        self.e.doc.update_stream(x,('/'+h['name']+' Do').encode())
        self.e.doc.xref_set_key(p.xref,'Contents','['+' '.join(f'{v} 0 R' for v in p.get_contents()+[x])+']')
        with self.assertRaises(ValueError): self.e.transform_object(h,(50,170,170,230))

    def test_rotated_cropped_move_and_source_font_bytes(self):
        for rotation in (0,90,180,270):
            with self.subTest(rotation=rotation):
                self.e.new(); p=self.e.doc[0]
                p.set_cropbox(fitz.Rect(20,30,570,800)); p.set_rotation(rotation)
                h=self.e.add_text(0,(50,70,300,140),'Font retained',size=14)
                old=[hashlib.sha256(self.e.doc.xref_stream(x[0])).hexdigest() for x in p.get_xobjects() if x[2]]
                h=self.e.transform_object(h,(80,170,330,240))
                self.assertEqual(p.rotation,rotation)
                self.assertEqual(old,[hashlib.sha256(self.e.doc.xref_stream(x[0])).hexdigest() for x in p.get_xobjects() if x[2]])
                self.assertTrue(h['supported'])

    def test_native_text_transform_preserves_fonts_and_background(self):
        p=self.e.doc[0]; p.draw_rect(p.rect,fill=(.9,.95,1),color=None)
        p.insert_text((70,100),'Original serif',fontname='tiro',fontsize=18)
        p.insert_text((70,200),'Unchanged neighbor',fontname='helv',fontsize=12)
        rect=fitz.Rect(p.get_text('blocks')[0][:4])+(-1,-1,1,1)
        before=pixels(p); fonts=p.get_fonts(full=True)
        capability=self.e.text_block_capability(0,0,rect,self.e.revision)
        self.assertTrue(capability['supported'],capability)
        target=rect+(30,30,30,30)
        self.e.transform_text_block(0,0,rect,target,self.e.revision)
        self.assertEqual(fonts,self.e.doc[0].get_fonts(full=True))
        self.assertIn('Original serif',self.e.doc[0].get_text())
        self.e.undo(); self.assertEqual(before,pixels(self.e.doc[0]))

    def test_native_partial_and_formula_mixed_rejected(self):
        p=self.e.doc[0]; p.insert_text((70,100),'Original line',fontsize=18)
        rect=fitz.Rect(p.get_text('blocks')[0][:4])+(-1,-1,1,1)
        partial=fitz.Rect(rect.x0,rect.y0,rect.x0+20,rect.y1)
        self.assertFalse(self.e.text_block_capability(0,0,partial)['supported'])
        p.draw_line((rect.x0-10,95),(rect.x1+10,95))
        self.assertFalse(self.e.text_block_capability(0,0,rect)['supported'])

    def test_formula_region_confirm_and_pending_redaction(self):
        p=self.e.doc[0]; p.insert_text((80,100),'x',fontsize=12)
        p.draw_line((76,110),(95,110),width=1)
        rect=(50,70,170,130)
        self.assertTrue(self.e.formula_region_capability(0,rect)['supported'])
        before=pixels(p)
        with self.assertRaisesRegex(ValueError,'确认'):
            self.e.replace_formula_region(0,rect,vector(),self.source,self.e.revision)
        self.assertEqual(before,pixels(p))
        p.add_redact_annot((300,300,350,350))
        self.assertFalse(self.e.formula_region_capability(0,rect)['supported'])
        for a in list(p.annots()): p.delete_annot(a)
        h=self.e.replace_formula_region(0,rect,vector(),self.source,self.e.revision,confirmed=True)
        self.assertEqual(h['kind'],'formula')
        self.e.undo(); self.assertEqual(before,pixels(self.e.doc[0]))

    def test_arbitrary_formula_roi_and_font_size_changes(self):
        p=self.e.doc[0]; p.insert_text((80,100),'x',fontsize=12)
        region=(50,70,250,150)  # ROI ratio 2.5; renderer ratio 2.
        h=self.e.replace_formula_region(0,region,vector(),self.source,self.e.revision,confirmed=True)
        self.assertEqual(fitz.Rect(h['rect']).width,120)
        self.assertTrue(fitz.Rect(region).contains(fitz.Rect(h['rect'])))
        h=self.e.replace_owned_formula(h,vector(240,120),{**self.source,'size':48})
        self.assertEqual(fitz.Rect(h['rect']).width,240)
        self.assertEqual(fitz.Rect(h['rect']).height,120)

    def test_scan_replacement_preserves_other_placement_and_all_outside_pixels(self):
        roi = fitz.Rect(34, 32, 111, 82)
        with fitz.open() as artwork:
            p = artwork.new_page(width=180, height=120)
            p.insert_text((42, 65), 'x + 1', fontsize=20)
            p.insert_text((115, 65), 'tail')
            image = p.get_pixmap(matrix=fitz.Matrix(3, 3))
        page = self.e.doc[0]
        xref = page.insert_image((0, 0, 180, 120), pixmap=image)
        other = self.e.doc.new_page(width=180, height=120)
        other.insert_image(other.rect, xref=xref)
        before = self.e.doc[0].get_pixmap(matrix=fitz.Matrix(2, 2))
        other_before = pixels(other)
        cap = self.e.formula_region_capability(0, roi)
        self.assertTrue(cap['supported'], cap)
        self.e.replace_formula_region(0, roi, vector(), self.source, self.e.revision, confirmed=True)
        path = Path(self.temp.name) / 'scan-replaced.pdf'
        self.e.save_copy(path)
        with fitz.open(path) as saved:
            self.assertTrue(objects.outside_equal(before, saved[0].get_pixmap(matrix=fitz.Matrix(2,2)), roi))
            self.assertEqual(other_before, pixels(saved[1]))
            self.assertTrue(saved[0].search_for('x'))
        self.assertTrue(self.e.undo())
        self.assertEqual(before.samples, pixels(self.e.doc[0]))
        self.e.doc[0].insert_text((42,65), 'x+1', render_mode=3)
        self.assertFalse(self.e.formula_region_capability(0, roi)['supported'])

    def test_native_formula_on_uniform_image_preserves_background_image(self):
        page = self.e.doc[0]
        backdrop = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 100, 80), False)
        backdrop.clear_with(225)
        page.insert_image((0,0,200,160), pixmap=backdrop)
        page.insert_text((50,70), 'x+1')
        region = fitz.Rect(40,50,90,80)
        before = page.get_image_info(hashes=True)[0]['digest']
        self.e.replace_formula_region(0, region, vector(), self.source, self.e.revision, confirmed=True)
        after = self.e.doc[0].get_image_info(hashes=True)[0]['digest']
        self.assertEqual(before, after)

    def test_foreground_polygon_enclosing_formula_is_protected_even_with_disjoint_edges(self):
        page = self.e.doc[0]
        page.insert_text((75,65), 'x+1')
        page.draw_polyline([(10,10), (200,10), (100,200)], color=None, fill=(1,0,0), closePath=True)
        cap = self.e.formula_region_capability(0, (70,48,98,70))
        self.assertFalse(cap['supported'], cap)

    def test_formula_with_nearby_figure_roundtrips_without_removing_figure(self):
        p = self.e.doc[0]
        p.insert_text((80, 100), 'x+1', fontsize=14)
        p.draw_line((75, 107), (106, 107), width=1)
        p.draw_circle((170, 104), 12, color=(0, 0, 1), fill=(.2, .8, .8))
        region = fitz.Rect(65, 75, 178, 125)
        figure = fitz.Rect(150, 85, 191, 123)
        before = p.get_pixmap(matrix=fitz.Matrix(3, 3), clip=figure).samples
        cap = self.e.formula_region_capability(0, region)
        self.assertTrue(cap['supported'], cap)
        self.assertLess(cap['rect'][2], figure.x0)
        h = self.e.replace_formula_region(0, region, vector(), self.source, self.e.revision, confirmed=True)
        self.assertTrue(h['supported'], h)
        path = Path(self.temp.name) / 'formula-and-figure.pdf'
        self.e.save_copy(path)
        with fitz.open(path) as result:
            self.assertEqual(before, result[0].get_pixmap(matrix=fitz.Matrix(3, 3), clip=figure).samples)
            self.assertFalse(result[0].search_for('x+1'))
        self.assertTrue(self.e.undo())
        self.assertTrue(self.e.doc[0].search_for('x+1'))

    def test_overlapping_text_and_formula_rollback_preserve_page(self):
        p = self.e.doc[0]
        p.insert_text((80, 100), 'Level', fontsize=15)
        p.insert_text((80, 100), 'Label', fontsize=15)
        region = fitz.Rect(65, 74, 155, 121)
        before, revision = pixels(p), self.e.revision
        self.assertFalse(self.e.text_block_capability(0, 0, region)['supported'])
        with self.assertRaisesRegex(ValueError, '重叠文字'):
            self.e.replace_text(0, region, 'Other', size=15)
        with self.assertRaisesRegex(ValueError, '重叠文字'):
            self.e.replace_formula_region(0, region, vector(), self.source, revision, confirmed=True)
        self.assertEqual(self.e.revision, revision)
        self.assertEqual(pixels(self.e.doc[0]), before)

    def test_plain_font_superscript_remains_protected(self):
        p = self.e.doc[0]
        p.insert_text((80, 100), 'x²', fontsize=14)
        region = fitz.Rect(65, 74, 155, 121)
        before = pixels(p)
        with self.assertRaisesRegex(ValueError, '数学字体或公式'):
            self.e.replace_text(0, region, 'Other', size=14)
        self.assertEqual(pixels(self.e.doc[0]), before)

    def test_replacing_native_image_preserves_partially_overlapping_neighbor(self):
        p = self.e.doc[0]
        pic = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 24, 24), False)
        first, second = fitz.Rect(40, 60, 150, 170), fitz.Rect(133, 90, 243, 200)
        replacement = Path(self.temp.name) / 'replacement.png'
        pic.clear_with(70)
        p.insert_image(first, stream=pic.tobytes('png'))
        pic.clear_with(150)
        p.insert_image(second, stream=pic.tobytes('png'))
        pic.clear_with(225)
        pic.save(replacement)
        original = pixels(p)
        neighbor = p.get_pixmap(matrix=fitz.Matrix(2, 2), clip=second).samples
        unique = self.e.image_at(0, (90, 110))
        self.assertTrue(unique['supported'])
        self.assertEqual(self.e.image_at(0, (140, 110))['rect'], list(second))
        rev = self.e.revision
        self.e.replace_image(0, unique['rect'], replacement)
        self.assertEqual(self.e.revision, rev + 1)
        saved = Path(self.temp.name) / 'two-nearby-images.pdf'
        self.e.save_copy(saved)
        with fitz.open(saved) as result:
            self.assertEqual(neighbor, result[0].get_pixmap(matrix=fitz.Matrix(2, 2), clip=second).samples)
            self.assertNotEqual(original, pixels(result[0]))
        self.assertTrue(self.e.undo())
        self.assertEqual(pixels(self.e.doc[0]), original)

    def test_raster_page_with_outer_transform_clip_and_background(self):
        page = self.e.doc[0]
        pic = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 12, 12), False)
        pic.clear_with(80)
        page.insert_image(fitz.Rect(0, 0, 100, 100), stream=pic.tobytes('png'))
        name = page.get_images()[0][7]
        stream = (f'2 0 0 2 0 0 cm q 10 10 60 60 re W* n '
                  f'q .9 g 0 0 80 80 re f Q q 80 0 0 80 0 0 cm /{name} Do Q Q')
        self.e.doc.update_stream(page.get_contents()[0], stream.encode())
        before = pixels(page)
        point = fitz.Point(50, 50) * page.transformation_matrix
        handle = self.e.image_at(0, point)
        self.assertTrue(handle['supported'])
        original_rect = fitz.Rect(handle['rect'])
        self.assertEqual(original_rect.width, 120)
        owned = self.e.transform_image(handle, original_rect)
        self.assertEqual(before, pixels(self.e.doc[0]))
        moved = self.e.transform_image(owned, original_rect + (160, 0, 160, 0))
        pix = self.e.doc[0].get_pixmap()
        self.assertGreater(pix.pixel(int(point.x), int(point.y))[0], 220)
        self.assertEqual(pix.pixel(int(point.x+160), int(point.y))[0], 80)
        self.assertTrue(moved['supported'])
        self.assertTrue(self.e.undo())
        self.assertEqual(before, pixels(self.e.doc[0]))

    def test_native_repeated_moves(self):
        p=self.e.doc[0]; p.insert_text((70,100),'Original line',fontsize=18)
        rect=fitz.Rect(p.get_text('blocks')[0][:4])+(-1,-1,1,1)
        for i in range(2):
            self.assertTrue(self.e.text_block_capability(0,0,rect)['supported'])
            target=rect+(10,10,10,10)
            self.e.transform_text_block(0,0,rect,target,self.e.revision)
            rect=target

    def test_unrelated_redaction_keeps_formula_editable(self):
        self.e.doc[0].insert_text((70,300),'Original paragraph',fontsize=12)
        h=self.e.insert_formula(0,(50,70,170,130),vector(),self.source)
        before=self.e.doc[0].get_pixmap(clip=fitz.Rect(h['rect']),alpha=False).samples
        self.e.replace_text(0,(60,280,250,320),'New paragraph',size=12)
        h=next(o for o in self.e.owned_objects(0) if o['kind']=='formula')
        self.assertTrue(h['supported'],h['reason'])
        self.assertEqual(before,self.e.doc[0].get_pixmap(clip=fitz.Rect(h['rect']),alpha=False).samples)
        h=self.e.replace_owned_formula(h,vector(),self.source)
        self.assertTrue(h['supported'])

    def test_reedit_does_not_accumulate_reachable_wrappers(self):
        h=self.e.add_text(0,(50,70,350,140),'First text',size=14)
        expected=len(self.e.doc[0].get_xobjects())
        for i in range(4):
            h=self.e.edit_owned_text(h,f'Edited {i}')
            self.assertEqual(len(self.e.doc[0].get_xobjects()),expected)
            self.assertEqual(len(self.e.owned_objects(0)),1)

    def test_native_text_with_unrelated_owned_formula(self):
        self.e.doc[0].insert_text((70,300),'Native paragraph',fontsize=12)
        self.e.insert_formula(0,(50,70,170,130),vector(),self.source)
        rect=fitz.Rect(65,280,190,310)
        cap=self.e.text_block_capability(0,0,rect)
        self.assertTrue(cap['supported'],cap)
        self.e.transform_text_block(0,0,rect,rect+(20,20,20,20),self.e.revision)

    def test_native_transform_rotated_cropped_and_proportional(self):
        for rotation in (0,90,180,270):
            self.e.new(); p=self.e.doc[0]
            p.set_cropbox(fitz.Rect(20,30,570,800)); p.set_rotation(rotation)
            p.insert_text((70,100),'Native glyphs',fontname='tiro',fontsize=18)
            rect=fitz.Rect(p.get_text('blocks')[0][:4])+(-1,-1,1,1)
            target=fitz.Rect(100,150,100+rect.width*1.2,150+rect.height*1.2)
            before=objects.checked_pixmap(p)
            self.e.transform_text_block(0,0,rect,target,self.e.revision)
            after=objects.checked_pixmap(self.e.doc[0])
            self.assertTrue(objects.outside_equal(before,after,(rect|target)*p.rotation_matrix))
            self.assertEqual(self.e.doc[0].rotation,rotation)
            self.assertIn('Native glyphs',self.e.doc[0].get_text())

    def test_large_page_pixel_budget_and_image_overlap(self):
        self.e.doc[0].insert_text((70,100),'x')
        p=self.e.doc.new_page(width=3000,height=3000); p.insert_text((70,100),'native')
        rect=fitz.Rect(p.get_text('blocks')[0][:4])+(-1,-1,1,1)
        with self.assertRaisesRegex(ValueError,'预算'):
            self.e.transform_text_block(1,0,rect,rect+(20,20,20,20),self.e.revision)


if __name__=='__main__': unittest.main()
