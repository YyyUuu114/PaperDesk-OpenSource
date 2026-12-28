import unittest

import pymupdf as fitz

from engine import PDFEngine
from pdf_objects import checked_pixmap, outside_equal


class NativeTextReflowTests(unittest.TestCase):
    def setUp(self):
        self.engine = PDFEngine()
        self.engine.new()
        self.addCleanup(lambda: self.engine.doc.close())

    def test_repeated_word_hex_string_preserves_other_occurrences_and_shared_stream(self):
        page = self.engine.doc[0]
        original = 'Original words Original words'
        page.insert_text((50,90), original)
        self.engine.doc.fullcopy_page(0)
        page = self.engine.doc[0]
        self.engine.doc[1].set_contents(page.get_contents()[0])
        raw = checked_pixmap(page)
        word = page.search_for('Original')[1]
        rect = fitz.Rect(page.get_text('blocks')[0][:4])
        handle = self.engine.replace_text_at(0,rect,rect,'Original words Old words',
                                             original_text=original)
        self.assertIsNone(handle)
        with fitz.open(stream=self.engine.doc.tobytes(),filetype='pdf') as saved:
            self.assertTrue(outside_equal(raw,checked_pixmap(saved[0]),word))
            self.assertEqual('Old', saved[0].get_textbox(word).strip())
            self.assertEqual(saved[1].get_text().strip(),original)
        self.assertTrue(self.engine.undo())
        self.assertEqual(checked_pixmap(self.engine.doc[0]).samples,raw.samples)

    def test_wrap_to_free_space_and_reject_collision_without_editing_page(self):
        page = self.engine.doc[0]
        page.insert_text((40,60),'Source line to edit')
        page.insert_text((40,140),'Protected neighbor')
        rect = fitz.Rect(page.get_text('blocks')[0][:4])
        style = {'size':11,'font_family':'Arial'}
        before = checked_pixmap(page)
        history = len(self.engine._undo)
        revision = self.engine.revision
        long = 'wrapped words '*12
        with self.assertRaisesRegex(ValueError,'相邻'):
            self.engine.layout_text(0,rect,long,style=style,source_rect=rect)
        with self.assertRaisesRegex(ValueError,'相邻'):
            self.engine.replace_text_at(0,rect,rect,long,style=style)
        self.assertEqual(history,len(self.engine._undo))
        self.assertEqual(revision,self.engine.revision)
        self.assertEqual(before.samples,checked_pixmap(self.engine.doc[0]).samples)
        draft = '新增几字，words wrap and stay clear'
        layout = self.engine.layout_text(0,rect,draft,style=style,source_rect=rect)
        handle = self.engine.replace_text_at(0,rect,rect,draft,style=style)
        self.assertEqual(handle['rect'],layout['rect'])
        self.assertGreater(handle['rect'][3],rect.y1)
        self.assertTrue(outside_equal(before,checked_pixmap(self.engine.doc[0]),fitz.Rect(handle['rect'])))

    def test_alias_page_is_preserved(self):
        page = self.engine.doc[0]
        page.insert_text((50,90),'Original words')
        rect = page.get_text('blocks')[0][:4]
        self.engine.doc.copy_page(0)
        with self.assertRaisesRegex(ValueError,'共用'):
            self.engine.replace_text_at(0,rect,rect,'Old words',original_text='Original words')
        self.assertEqual(self.engine.doc[1].get_text().strip(),'Original words')

    def test_owned_box_can_grow_on_existing_vector_and_scanned_background(self):
        for image in (False, True):
            with self.subTest(image=image):
                self.engine.new()
                page = self.engine.doc[0]
                if image:
                    raster = fitz.Pixmap(fitz.csRGB,fitz.IRect(0,0,100,100),False)
                    raster.clear_with(230)
                    page.insert_image(page.rect, pixmap=raster,keep_proportion=False)
                else:
                    page.draw_rect(page.rect,fill=(.87,.93,.98),color=None)
                h = self.engine.add_text(0,(48,80,130,105),'First',size=11,fontname='Arial')
                updated = self.engine.edit_owned_text(h,'Words wrap onto the colored background. '*2)
                self.assertGreater(updated['rect'][3],105)


if __name__ == '__main__':
    unittest.main()
