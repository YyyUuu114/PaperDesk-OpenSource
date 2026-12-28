import unittest

import pymupdf as fitz

from pdf_links import page_links


class PDFLinkTests(unittest.TestCase):
    def setUp(self):
        self.doc = fitz.open()
        self.addCleanup(self.doc.close)
        for rotation in (90,270):
            p = self.doc.new_page(width=500,height=700)
            self.doc.xref_set_key(p.xref,'CropBox','[40 100 380 600]')
            p.set_rotation(rotation)
        self.refs = []

    def link(self, action):
        xref = self.doc.get_new_xref()
        self.doc.update_object(xref,'<< /Type/Annot /Subtype/Link /Rect[80 300 120 320] '+action+' >>')
        self.refs.append(f'{xref} 0 R')
        self.doc.xref_set_key(self.doc.page_xref(0),'Annots','['+' '.join(self.refs)+']')

    def test_rotated_cropped_source_and_destination_and_named_reference(self):
        dest = f'[{self.doc.page_xref(1)} 0 R /XYZ 110 430 null]'
        self.link('/Dest '+dest)
        self.doc.xref_set_key(self.doc.pdf_catalog(),'Names',f'<</Dests<</Names[(cite.paper)<</D{dest}>>]>>>>')
        self.link('/A<</S/GoTo/D(cite.paper)>>')
        self.link('/A<</S/GoTo/D(missing)>>')
        self.link(f'/Dest[{self.doc.page_xref(1)} 0 R/Fit]')
        links = page_links(self.doc,0)
        self.assertEqual(len(links),3)
        self.assertEqual(links[0],links[1])
        self.assertEqual(links[0],dict(kind='goto',page=1,point=(170,270),rect=(200,40,220,80)))
        self.assertIsNone(links[2]['point'])

    def test_allowed_schemes_and_action_types(self):
        url = 'https://example.org/cite?q=%E8%AE%BA#part'
        for value in (url, 'HTTP://Example.org/A','file:///C:/paper.pdf','mailto:a@b.c',
                      'javascript:alert','https:///missing-host','https://example.org:99999/'):
            self.link('/A<</S/URI/URI('+value+')>>')
        for action in ('/Launch/F(test.exe)','/GoToR/F(book.pdf)/D[0/Fit]',
                       '/JavaScript/JS(null)','/Named/N/NextPage'):
            self.link('/A<< /S'+action+' >>')
        self.assertEqual([v['uri'] for v in page_links(self.doc,0)],[url,'HTTP://Example.org/A'])

    def test_synthetic_named_citation_matches_native_resolver(self):
        dest = f'[{self.doc.page_xref(1)} 0 R /XYZ 110 430 null]'
        self.doc.xref_set_key(self.doc.pdf_catalog(), 'Names',
                              f'<</Dests<</Names[(cite.synthetic)<</D{dest}>>]>>>>')
        self.link('/A<</S/GoTo/D(cite.synthetic)>>')

        with fitz.open(stream=self.doc.tobytes(), filetype='pdf') as document:
            source = document[0]
            citation = source.first_link
            self.assertIsNotNone(citation)
            page,x,y = document.resolve_link(citation.uri)
            link = page_links(document,0)[0]
            self.assertEqual(link['page'],page)
            self.assertEqual(page,1)
            self.assertEqual(link['rect'],tuple(citation.rect))
            self.assertAlmostEqual(link['point'][0],x,places=3)
            self.assertAlmostEqual(link['point'][1],y,places=3)


if __name__ == '__main__':
    unittest.main()
