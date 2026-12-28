"""core_editing: persisted styles, fixed-size reflow, safe image ownership."""
from pathlib import Path
import json
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib
import pymupdf as fitz
from engine import PDFEngine
import pdf_objects as objects

QA=Path(__file__).resolve().parents[1]/'.build/qa/core_editing'
QA.mkdir(parents=True,exist_ok=True)

def raster(value=170):
    pix=fitz.Pixmap(fitz.csRGB,fitz.IRect(0,0,80,40),False)
    pix.clear_with(value)
    return pix.tobytes('png')

def pixels(page):
    return page.get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).samples


def two_color_png(reverse=False,alpha=140):
    colors=[bytes((230,80,20,alpha)),bytes((10,120,220,alpha))]
    if alpha==255:colors=[color[:3] for color in colors]
    if reverse:colors.reverse()
    row=b'\0'+colors[0]*60+colors[1]*60
    def chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',120,60,8,2 if alpha==255 else 6,0,0,0))+
            chunk(b'IDAT',zlib.compress(row*60))+chunk(b'IEND',b''))

class EditingTests(unittest.TestCase):
    def setUp(self):
        self.e=PDFEngine();self.e.new()
        self.directory=tempfile.TemporaryDirectory(dir=QA)
    def tearDown(self):
        self.e.doc.close();self.directory.cleanup()
    def reopen(self):
        path=Path(self.directory.name)/'roundtrip.pdf'
        self.e.save(path);self.e.open(path)
    def test_owned_image_bytes_transform_save_undo_and_replace(self):
        original=pixels(self.e.doc[0])
        h=self.e.insert_image(0,(40,70,200,150),image_bytes=raster())
        self.assertEqual(h['kind'],'image');self.assertTrue(h['supported'])
        self.assertNotIn('path',h['source'])
        h=self.e.transform_image(h,(70,180,270,280))
        before=pixels(self.e.doc[0]);self.reopen()
        h=self.e.owned_objects(0)[0];self.assertTrue(h['supported'])
        self.assertEqual(before,pixels(self.e.doc[0]))
        self.e.replace_owned_image(h,image_bytes=raster(40))
        self.assertNotEqual(before,pixels(self.e.doc[0]))
        self.e.undo();self.assertEqual(before,pixels(self.e.doc[0]))
        self.assertNotEqual(original,before)
    def test_native_images_shared_resource_rotation_crop_and_undo(self):
        for rotation in (0,90,180,270):
            with self.subTest(rotation=rotation):
                self.e.new();page=self.e.doc[0]
                page.set_cropbox(fitz.Rect(20,30,570,800))
                page.insert_image((40,70,200,150),stream=raster())
                page.set_rotation(rotation)
                self.e.doc.fullcopy_page(0)
                before=pixels(self.e.doc[0]);other=pixels(self.e.doc[1])
                h=self.e.image_at(0,(100,100))
                self.assertEqual(h['kind'],'native-image')
                for value,expected in zip(h['rect'],(40,70,200,150)):
                    self.assertAlmostEqual(value,expected,places=3)
                h=self.e.transform_image(h,(70,200,310,320))
                self.assertEqual(h['kind'],'image');self.assertTrue(h['supported'])
                bbox=self.e.doc[0].get_image_info()[0]['bbox']
                for value,expected in zip(bbox,(70,200,310,320)):
                    self.assertAlmostEqual(value,expected,places=3)
                self.assertEqual(other,pixels(self.e.doc[1]))
                self.e.undo();self.assertEqual(before,pixels(self.e.doc[0]))
    def test_native_complex_clip_is_rejected_without_mutation(self):
        self.e.doc[0].insert_image((40,70,200,150),stream=raster())
        page=self.e.doc[0];xref=self.e.doc.get_new_xref()
        self.e.doc.update_object(xref,'<<>>')
        self.e.doc.update_stream(xref,b'q 0 0 500 500 re W n '+page.read_contents()+b' Q')
        page.set_contents(xref)
        before=pixels(page);count=len(self.e._undo)
        handle=self.e.image_at(0,(100,100));self.assertFalse(handle['supported'])
        with self.assertRaises(ValueError):self.e.transform_image(handle,(70,200,310,320))
        self.assertEqual(before,pixels(self.e.doc[0]));self.assertEqual(count,len(self.e._undo))
    def test_blank_matches_visible_size_and_preserves_sections(self):
        p=self.e.doc[0];p.set_cropbox(fitz.Rect(20,30,570,800));p.set_rotation(90)
        expected=(p.rect.width,p.rect.height)
        self.e.set_section(0,'Original')
        self.e.add_blank(0,reference_index=0)
        self.assertEqual((self.e.doc[0].rect.width,self.e.doc[0].rect.height),expected)
        self.assertEqual(self.e.sections(),{1:'Original'})
        self.assertEqual(self.e.doc[1].rotation,90)
        self.e.undo();self.assertEqual(self.e.sections(),{0:'Original'})
    def test_rich_runs_true_font_faces_and_both_vector_decorations(self):
        text='Alpha math 中文 Beta'
        base={'font_family':'Arial','size':18}
        runs=[{'start':0,'end':5,'style':{'font_family':'Arial','size':18,'color':[1,0,0],
                'bold':True,'italic':True,'underline':True,'strikeout':True}},
              {'start':len(text)-4,'end':len(text),'style':{'font_family':'Calibri','size':18,'color':[0,0,1]}}]
        h=self.e.add_text(0,(30,40,430,65),text,style=base,runs=runs)
        spans=[s for b in self.e.doc[0].get_text('dict')['blocks'] for l in b.get('lines',[]) for s in l['spans']]
        red=next(s for s in spans if 'Alpha' in s['text'])
        self.assertEqual(red['flags']&18,18);self.assertEqual(red['color'],0xff0000)
        self.assertTrue(any('Calibri' in s['font'] and s['color']==255 for s in spans))
        ys={round(item[1].y,1) for d in self.e.doc[0].get_drawings() for item in d['items'] if item[0]=='l'}
        self.assertGreaterEqual(len(ys),2)
        before=pixels(self.e.doc[0]);self.reopen();h=self.e.owned_objects(0)[0]
        self.assertEqual(h['source']['text'],text);self.assertTrue(h['source']['runs'][0]['style']['strikeout'])
        self.assertEqual(before,pixels(self.e.doc[0]))
        h=self.e.edit_owned_text(h,text,style={**h['source']['style'],'color':[0,.5,0]})
        self.e.undo();self.assertEqual(before,pixels(self.e.doc[0]))
    def test_codepoint_runs_and_size_color_edits_preserve_local_styles(self):
        text='A𝑥B plain text'
        runs=[{'start':2,'end':3,'style':{'font_family':'Arial','size':14,'bold':True,'underline':True}}]
        h=self.e.add_text(0,(30,40,300,70),text,style={'font_family':'Arial','size':14},runs=runs)
        h=self.e.edit_owned_text(h,text,size=18,color=(.2,.3,.4))
        selected=next(r for r in h['source']['runs'] if r['start']==2)
        self.assertTrue(selected['style']['bold']);self.assertTrue(selected['style']['underline'])
        self.assertEqual(selected['style']['size'],18)
        self.assertEqual(selected['style']['color'],[.2,.3,.4])
        self.assertIn('A𝑥B',self.e.doc[0].get_text())
        self.reopen();self.assertEqual(self.e.owned_objects(0)[0]['source']['runs'][1],selected)
    def test_fixed_size_wrap_spaces_long_word_and_page_default(self):
        p=self.e.doc[0];p.insert_text((20,30),'Title',fontsize=30)
        p.insert_text((20,70),'This is the majority body text and determines the default.',fontsize=13)
        self.assertEqual(self.e.page_text_defaults(0)['size'],13)
        text='Normal words wrap without changing spaces. '+'abcdefghijklmnop'*6
        h=self.e.add_text(0,(30,100,310,130),text)
        h=self.e.transform_object(h,(30,100,150,130))
        self.assertGreater(h['rect'][3],150);self.assertEqual(h['source']['size'],13)
        spans=[s for b in p.get_text('dict',clip=fitz.Rect(h['rect']))['blocks'] for l in b.get('lines',[]) for s in l['spans']]
        self.assertTrue(all(abs(s['size']-13)<.01 for s in spans))
        self.assertIn('Normal words',p.get_text());self.assertNotIn('\xa0',p.get_text())
        self.assertEqual(h['source']['text'],text)
    def test_rotated_text_stays_inside_grown_bounds_at_fixed_size(self):
        for rotation in (0,90,180,270):
            with self.subTest(rotation=rotation):
                self.e.new();p=self.e.doc[0];p.set_cropbox(fitz.Rect(20,30,570,800));p.set_rotation(rotation)
                h=self.e.add_text(0,(40,60,180,100),'Wrapped words stay fixed size. '*3,size=14,rotate=rotation,
                                  style={'font_family':'Arial'})
                bounds=fitz.Rect(h['rect'])+(-.5,-.5,.5,.5)
                for b in p.get_text('dict')['blocks']:
                    for line in b.get('lines',[]):
                        for span in line['spans']:
                            self.assertAlmostEqual(span['size'],14,places=3)
                            self.assertTrue(bounds.contains(fitz.Rect(span['bbox'])),(rotation,bounds,span['bbox']))
                self.assertEqual(p.rotation,rotation)
    def test_native_resize_becomes_owned_but_pure_move_preserves_fonts(self):
        p=self.e.doc[0];p.insert_text((50,90),'Original words need wrapping after narrowing.',fontsize=14)
        rect=fitz.Rect(p.get_text('blocks')[0][:4])+(-1,-1,1,1)
        fonts=p.get_fonts(full=True)
        moved=rect+(0,80,0,80)
        self.e.transform_text_block(0,0,rect,moved,self.e.revision)
        self.assertEqual(fonts,p.get_fonts(full=True))
        target=fitz.Rect(moved.x0,moved.y0,moved.x0+120,moved.y1)
        h=self.e.transform_text_block(0,0,moved,target,self.e.revision)
        self.assertEqual(h['kind'],'text');self.assertEqual(h['source']['size'],14)
        self.assertGreater(h['rect'][3],target.y1)
    def test_math_guard_and_overflow_rollback(self):
        p=self.e.doc[0];p.insert_text((50,90),'x+y',fontname='symb',fontsize=18)
        rect=fitz.Rect(p.get_text('blocks')[0][:4])+(-1,-1,1,1)
        before=pixels(p);count=len(self.e._undo)
        with self.assertRaisesRegex(ValueError,'数学|公式'):
            self.e.replace_text_at(0,rect,rect,'changed',style={'font_family':'Arial'})
        self.assertEqual(before,pixels(p));self.assertEqual(count,len(self.e._undo))
        with self.assertRaises(ValueError):self.e.add_text(0,(30,800,80,820),'Overflow '*40,size=20)
        self.assertEqual(before,pixels(p));self.assertEqual(count,len(self.e._undo))
        with patch.object(self.e,'_place_text',side_effect=RuntimeError('forced transaction failure')):
            with self.assertRaises(RuntimeError):self.e.add_text(0,(30,200,300,240),'Rollback')
        self.assertEqual(before,pixels(self.e.doc[0]));self.assertEqual(count,len(self.e._undo))
    def test_legacy_plain_text_metadata_and_unsupported_face(self):
        h=self.e.add_text(0,(30,50,330,90),'Legacy text',size=14)
        source={k:v for k,v in h['source'].items() if k not in ('style','runs')}
        objects.tag(self.e.doc,h['xref'],'text',h['rect'],source,h['id'])
        self.e._objects_cache={}
        h=self.e.edit_owned_text(self.e.owned_objects(0)[0],'Legacy updated')
        self.assertEqual(h['source']['size'],14);self.assertIn('style',h['source'])
        self.assertFalse(self.e.font_style_capabilities('Microsoft YaHei')['italic'])
        with self.assertRaises(ValueError):self.e.add_text(0,(30,200,300,260),'中文',style={'italic':True})


class ImageRotationTests(unittest.TestCase):
    def setUp(self):
        self.e=PDFEngine();self.e.new()
        self.temp=tempfile.TemporaryDirectory(dir=QA)
        self.e.doc[0].set_mediabox(fitz.Rect(0,0,650,430))
        self.e.doc[0].set_cropbox(fitz.Rect(21,25,623,399))
    def tearDown(self):
        self.e.doc.close();self.temp.cleanup()
    def display_bounds(self,handle):
        return fitz.Rect(handle['rect'])*self.e.doc[0].rotation_matrix
    def check_colors(self,handle,reverse=False,alpha=140):
        bounds=self.display_bounds(handle)
        self.assertAlmostEqual(bounds.width/bounds.height,2,places=4)
        pix=self.e.doc[0].get_pixmap(alpha=False)
        samples={}
        for name,x,y in (('left',.25,.5),('right',.75,.5),('left_top',.25,.25),('right_bottom',.75,.75)):
            samples[name]=pix.pixel(round(bounds.x0+bounds.width*x),round(bounds.y0+bounds.height*y))
        left,right=samples['left'],samples['right']
        if reverse:left,right=right,left
        self.assertGreater(left[0]-left[2],70,samples)
        self.assertGreater(right[2]-right[0],70,samples)
        self.assertEqual(samples['left'],samples['left_top'])
        self.assertEqual(samples['right'],samples['right_bottom'])
        info=self.e.doc[0].get_image_info()[0]
        self.assertEqual((info['width'],info['height']),(120,60))
        if alpha<255:self.assertTrue(info['has-mask'])
        else:self.assertFalse(info['has-mask'])
        return samples
    def resource_snapshot(self):
        """Exact decoded image/mask/font bytes and placement geometry, independent of xref renumbering."""
        doc=self.e.doc;page=doc[0]
        images=[]
        for item in page.get_images(full=True):
            xref,mask=item[:2]
            images.append((item[2:7],doc.xref_stream(xref),doc.xref_stream(mask) if mask else None))
        forms=sorted((doc.xref_get_key(item[0],'Matrix'),doc.xref_get_key(item[0],'BBox'))
                     for item in page.get_xobjects())
        fonts=sorted(doc.extract_font(item[0]) for item in page.get_fonts(full=True))
        geometry=[(item['bbox'],item['transform'],item['width'],item['height']) for item in page.get_image_info()]
        return images,forms,fonts,geometry,tuple(page.cropbox),page.rotation
    def test_four_rotations_bytes_and_file_preserve_display_direction(self):
        for alpha in (140,255):
            self._check_four_rotations(alpha)
    def _check_four_rotations(self,alpha):
        directory=QA/'rotation';directory.mkdir(exist_ok=True)
        reports=[]
        for rotation in (0,90,180,270):
            for from_file in (False,True):
                with self.subTest(rotation=rotation,from_file=from_file,alpha=alpha):
                    self.e.new();page=self.e.doc[0]
                    page.set_mediabox(fitz.Rect(0,0,650,430));page.set_cropbox(fitz.Rect(21,25,623,399));page.set_rotation(rotation)
                    page.insert_text((25,35),'Original font resource',fontsize=13)
                    visible=page.rect;cx,cy=visible.width/2,visible.height/2
                    display=fitz.Rect(cx-60,cy-30,cx+60,cy+30)
                    rect=display*page.derotation_matrix
                    source=two_color_png(alpha=alpha)
                    if from_file:
                        path=Path(self.temp.name)/'input.png';path.write_bytes(source)
                        handle=self.e.insert_image(0,rect,path,image_rotation=rotation)
                    else:
                        handle=self.e.insert_image(0,rect,image_bytes=source,image_rotation=rotation)
                    actual=self.display_bounds(handle)
                    for value,expected in zip(actual,display):self.assertAlmostEqual(value,expected,places=3)
                    self.check_colors(handle,alpha=alpha)
                    moved=fitz.Rect(display.x0+17,display.y0+20,display.x0+197,display.y0+110)
                    handle=self.e.transform_image(handle,moved*page.derotation_matrix)
                    samples=self.check_colors(handle,alpha=alpha)
                    before=pixels(page)
                    resources=self.resource_snapshot();object_id=handle['id'];source_metadata=handle['source']
                    saved=Path(self.temp.name)/f'rotation-{rotation}.pdf'
                    self.e.save(saved);self.e.open(saved)
                    handle=self.e.owned_objects(0)[0]
                    self.assertEqual(handle['source']['image_rotation'],rotation)
                    self.assertEqual(handle['id'],object_id);self.assertEqual(handle['source'],source_metadata)
                    self.check_colors(handle,alpha=alpha)
                    self.assertEqual(resources,self.resource_snapshot())
                    reopened=pixels(self.e.doc[0]);self.assertEqual(len(before),len(reopened))
                    max_delta=max(abs(a-b) for a,b in zip(before,reopened))
                    # MuPDF's first serialized transparency render may round channels by one.
                    # Geometry, original image/mask/font streams above remain exact; opaque stays exact.
                    self.assertLessEqual(max_delta,1 if alpha<255 else 0)
                    handle=self.e.replace_owned_image(handle,image_bytes=two_color_png(True,alpha=alpha))
                    self.check_colors(handle,True,alpha=alpha)
                    self.e.undo();self.assertEqual(reopened,pixels(self.e.doc[0]))
                    self.e.redo();self.check_colors(self.e.owned_objects(0)[0],True,alpha=alpha)
                    if not from_file and alpha<255:
                        self.e.doc[0].get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).save(directory/f'rotation-{rotation}.png')
                    reports.append({'page_rotation':rotation,'from_file':from_file,'alpha':alpha,'displayed_rect':list(moved),
                                    'samples_before_replace':samples,'max_save_channel_delta':max_delta,
                                    'resources_exact':True,'undo_exact':True,'source_pixels':[120,60],
                                    'image_rotation_after_reopen':rotation})
        (directory/f'results-alpha-{alpha}.json').write_text(json.dumps(reports,indent=2),encoding='utf8')
    def test_legacy_missing_rotation_and_page_rotation_change_are_not_reapplied(self):
        page=self.e.doc[0];page.set_rotation(90)
        handle=self.e.insert_image(0,(40,50,160,110),image_bytes=two_color_png())
        source=dict(handle['source']);source.pop('image_rotation')
        objects.tag(self.e.doc,handle['xref'],'image',handle['rect'],source,handle['id'])
        self.e._objects_cache={};handle=self.e.owned_objects(0)[0]
        before=pixels(page)
        handle=self.e.replace_owned_image(handle,image_bytes=two_color_png())
        self.assertEqual(before,pixels(page));self.assertEqual(handle['source']['image_rotation'],0)
        self.e.rotate([0],90)
        handle=self.e.owned_objects(0)[0];before=pixels(self.e.doc[0])
        self.e.replace_owned_image(handle,image_bytes=two_color_png())
        self.assertEqual(before,pixels(self.e.doc[0]))
    def test_native_shared_image_keeps_its_existing_direction(self):
        page=self.e.doc[0];page.insert_image((40,50,160,110),stream=two_color_png());page.set_rotation(270)
        self.e.doc.fullcopy_page(0)
        page=self.e.doc[0]
        before=pixels(self.e.doc[1])
        handle=self.e.image_at(0,(80,80))
        old=fitz.Rect(handle['rect'])*page.rotation_matrix
        patch_before=page.get_pixmap(clip=old,alpha=False)
        handle=self.e.transform_image(handle,(70,140,190,200))
        moved=fitz.Rect(handle['rect'])*self.e.doc[0].rotation_matrix
        patch_after=self.e.doc[0].get_pixmap(clip=moved,alpha=False)
        self.assertEqual((patch_before.width,patch_before.height),(patch_after.width,patch_after.height))
        self.assertEqual(patch_before.samples,patch_after.samples)
        self.assertEqual(before,pixels(self.e.doc[1]))
    def test_invalid_image_rotations_do_not_mutate(self):
        before=pixels(self.e.doc[0]);history=len(self.e._undo)
        for angle in (True,False,45,-90,360,90.,'90'):
            with self.subTest(angle=angle),self.assertRaises(ValueError):
                self.e.insert_image(0,(20,20,140,80),image_bytes=two_color_png(),image_rotation=angle)
        self.assertEqual(before,pixels(self.e.doc[0]));self.assertEqual(len(self.e._undo),history)
    def test_failed_rotated_insert_and_replace_restore_page_and_history(self):
        self.e.doc[0].set_rotation(90)
        handle=self.e.insert_image(0,(50,60,110,180),image_bytes=two_color_png(),image_rotation=90)
        # Start from a serialized baseline so rollback tests exact pixels independently
        # of the first in-memory transparency render (covered by the save test above).
        baseline=Path(self.temp.name)/'rollback-baseline.pdf'
        self.e.save(baseline);self.e.open(baseline)
        handle=self.e.owned_objects(0)[0]
        before=pixels(self.e.doc[0]);resources=self.resource_snapshot()
        history=len(self.e._undo)
        original=fitz.Page.show_pdf_page
        def fail_after_placement(page,*args,**kwargs):
            original(page,*args,**kwargs)
            raise RuntimeError('forced image placement failure')
        for replacement in (False,True):
            with self.subTest(replacement=replacement):
                revision=self.e.revision
                with patch.object(fitz.Page,'show_pdf_page',fail_after_placement):
                    with self.assertRaisesRegex(RuntimeError,'forced image placement'):
                        if replacement:self.e.replace_owned_image(self.e.owned_objects(0)[0],image_bytes=two_color_png(True))
                        else:self.e.insert_image(0,(120,60,180,180),image_bytes=two_color_png(),image_rotation=90)
                self.assertEqual(self.e.doc[0].rotation,90)
                self.assertEqual(before,pixels(self.e.doc[0]))
                self.assertEqual(resources,self.resource_snapshot())
                self.assertEqual(len(self.e._undo),history)
                self.assertEqual(self.e.revision,revision+1)  # Restoring the document invalidates old handles.
                self.assertEqual(self.e.owned_objects(0)[0]['id'],handle['id'])

if __name__=='__main__':unittest.main()
