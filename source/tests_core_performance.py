"""core_performance: cached defaults never perform page/font work on the display path."""
import unittest
from unittest.mock import patch

import pymupdf as fitz
from engine import PDFEngine
import text_style


class TextProfileTests(unittest.TestCase):
    def setUp(self):
        self.engine=PDFEngine();self.engine.new()
    def tearDown(self):self.engine.doc.close()
    def profile(self,size=14):
        return {'body_size':size,'body_language':'en','body_font':'Arial','truncated':False}
    def accept(self,value):
        return self.engine.accept_text_profile(0,value,expected_document=self.engine.doc,
                                               expected_revision=self.engine.revision)
    def test_cached_defaults_never_extract_text_or_probe_fonts(self):
        with patch.object(fitz.Page,'get_text',side_effect=AssertionError('foreground extraction')), \
             patch.object(text_style,'available_font_families',side_effect=AssertionError('font scan')):
            self.assertEqual(self.engine.page_text_defaults(0,cached_only=True)['size'],12)
            self.assertTrue(self.accept(self.profile()))
            result=self.engine.page_text_defaults(0,cached_only=True)
            self.assertEqual(result['size'],14)
            result['color'][0]=1
            self.assertEqual(self.engine.page_text_defaults(0,cached_only=True)['color'],[0,0,0])
    def test_stale_document_same_revision_and_stale_revision_are_rejected(self):
        original=self.engine.doc;revision=self.engine.revision
        with fitz.open() as another:
            another.new_page()
            self.assertFalse(self.engine.accept_text_profile(0,self.profile(),expected_document=another,
                                                           expected_revision=revision))
        self.engine.rotate([0],90)
        self.assertFalse(self.engine.accept_text_profile(0,self.profile(),expected_document=original,
                                                       expected_revision=revision))
        self.assertIsNone(self.engine.cached_text_profile(0))
    def test_mutation_undo_and_failed_edit_invalidate_suggestions(self):
        self.accept(self.profile())
        self.engine.rotate([0],90)
        self.assertIsNone(self.engine.cached_text_profile(0))
        self.accept(self.profile());self.engine.undo()
        self.assertIsNone(self.engine.cached_text_profile(0))
        self.accept(self.profile())
        def fail():raise RuntimeError('forced')
        with self.assertRaises(RuntimeError):self.engine.mutate(fail)
        self.assertIsNone(self.engine.cached_text_profile(0))
    def test_explicit_size_does_not_analyze_page(self):
        class ReachedLayout(Exception):pass
        with patch.object(self.engine,'page_text_defaults',side_effect=AssertionError('unneeded scan')), \
             patch.object(text_style,'text_html',side_effect=ReachedLayout):
            for options in ({'size':16},{'style':{'size':17}}):
                with self.assertRaises(ReachedLayout):
                    self.engine.layout_text(0,(20,20,220,100),'Explicit size',**options)
    def test_profile_is_bounded_and_filters_formula_fonts(self):
        class Page:
            def get_text(self,*args,**kwargs):
                self.flags=kwargs['flags']
                return {'blocks':[{'lines':[{'spans':[
                    {'size':40,'font':'Cambria Math','text':'x'*10000},
                    {'size':13,'font':'Arial','text':'English body '*3000},
                    {'size':80,'font':'Arial','text':'unscanned'}]}]}]}
        page=Page();profile=text_style.page_text_profile(page)
        self.assertFalse(page.flags & fitz.TEXT_PRESERVE_IMAGES)
        self.assertEqual(profile['body_size'],13)
        self.assertEqual(profile['body_language'],'en');self.assertTrue(profile['truncated'])
        self.assertNotIn('text',profile)
    def test_invalid_profile_cannot_override_cached_size(self):
        self.accept(self.profile())
        for size in (True,float('nan'),float('inf'),0,301,'14'):
            with self.subTest(size=size),self.assertRaises(ValueError):self.accept(self.profile(size))
        self.assertEqual(self.engine.page_text_defaults(0,cached_only=True)['size'],14)
    def test_profile_storage_is_bounded(self):
        for _ in range(35):self.engine.doc.new_page()
        for index in range(36):
            self.engine.accept_text_profile(index,self.profile(),expected_document=self.engine.doc,
                                            expected_revision=self.engine.revision)
        self.assertLessEqual(len(self.engine._text_profiles),32)
        self.assertIsNone(self.engine.cached_text_profile(0))
        self.assertEqual(self.engine.cached_text_profile(35)['body_size'],14)

    def test_suggestions_use_known_body_and_actual_target_font_without_io(self):
        cases=[('TimesNewRomanPSMT','en',15.9,'训练模型',13.5),
               ('ABCDEF+ArialMT','en',24.,'训练模型',21.),
               ('SimSun','zh',18.,'Training model',19.6)]
        before=self.engine.doc.tobytes(no_new_id=True);revision=self.engine.revision
        with patch.object(fitz.Page,'get_text',side_effect=AssertionError('suggestion scanned page')), \
             patch.object(text_style,'available_font_families',side_effect=AssertionError('suggestion font IO')):
            for font,language,size,text,expected in cases:
                with self.subTest(font=font):
                    profile={**self.profile(size),'body_font':font,'body_language':language}
                    self.accept(profile)
                    style={**self.engine.page_text_defaults(0,cached_only=True),'color':[.2,.3,.4],'underline':True}
                    result=self.engine.suggest_text_style(0,text,style=style)
                    self.assertEqual(result['size'],expected)
                    self.assertEqual({k:v for k,v in result.items() if k!='size'},
                                     {k:v for k,v in style.items() if k!='size'})
                    self.assertIsNone(self.engine.suggest_text_style(0,text,style=result))
        self.assertEqual(before,self.engine.doc.tobytes(no_new_id=True));self.assertEqual(revision,self.engine.revision)

    def test_suggestion_does_not_override_manual_runs_or_ambiguous_text(self):
        self.accept(self.profile(18))
        for text in ('Training','中文 English','x+y','x²','α','训练1','\U0001f600','', '中文𝑥'):
            with self.subTest(text=text):self.assertIsNone(self.engine.suggest_text_style(0,text))
        for options in ({'explicit_size':True},{'runs':[{'start':0,'end':2,'style':{'size':18}}]},
                        {'style':{'size':19}},{'style':{'bold':True}},{'style':{'italic':True}}):
            with self.subTest(options=options):self.assertIsNone(self.engine.suggest_text_style(0,'中文',**options))
        for changes in ({'body_font':'UnknownFace'},{'body_font':'Arial-BoldMT'},
                        {'body_font':'Calibri-Light'},{'truncated':True},{'body_language':'mixed'},
                        {'body_math_risk':True}):
            self.accept({**self.profile(18),**changes})
            self.assertIsNone(self.engine.suggest_text_style(0,'中文'))

    def test_suggestion_is_bounded_and_absent_without_profile(self):
        self.assertIsNone(self.engine.suggest_text_style(0,'中文'))
        self.accept({**self.profile(18),'body_font':'TimesNewRomanPSMT'})
        result=self.engine.suggest_text_style(0,'中文')
        self.assertGreaterEqual(result['size'],18*.85)
        self.assertLessEqual(result['size'],18*1.15)
        self.engine.rotate([0],90)
        self.assertIsNone(self.engine.suggest_text_style(0,'中文'))

    def test_cjk_suggestion_does_not_guess_latin_target_fallback(self):
        self.accept(self.profile(18))
        for family in ('Arial','Times New Roman','Cambria'):
            with self.subTest(family=family):
                self.assertIsNone(self.engine.suggest_text_style(0,'中文',style={'font_family':family}))
        self.assertIsNotNone(self.engine.suggest_text_style(0,'中文',style={'font_family':'Microsoft YaHei'}))


if __name__=='__main__':unittest.main()
