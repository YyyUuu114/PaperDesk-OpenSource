"""Check rendered ink before a replacement vector can hide the old formula."""
import unittest
from unittest.mock import patch

import pymupdf as fitz

from engine import PDFEngine
from formula_controller import FormulaController
from tests_pdf_objects import vector


class FormulaEraseTests(unittest.TestCase):
    def test_incorrectly_space_mapped_glyphs_erase_without_touching_neighbor(self):
        e = PDFEngine()
        e.new()
        p = e.doc[0]
        font = fitz.Font('helv')
        fontref = p.insert_font(fontname='Embedded', fontbuffer=font.buffer)
        p.insert_text((60,100), 'x(e)  e', fontname='Embedded', fontsize=18)
        cmap = int(e.doc.xref_get_key(fontref, 'ToUnicode')[1].split()[0])
        data = e.doc.xref_stream(cmap)
        table = [f'<{font.has_glyph(ord(c)):04x}> <{ord(c) if c == "x" else 32:04x}>'
                 for c in 'x(e) ']
        data = (data[:data.index(b'endcodespacerange')] + b'endcodespacerange\n'
                + ('5 beginbfchar\n' + '\n'.join(table) + '\nendbfchar\n').encode()
                + data[data.index(b'endcmap'):])
        e.doc.update_stream(cmap, data)
        fresh = fitz.open(stream=e.doc.tobytes(), filetype='pdf')
        e.doc.close()
        e.doc = fresh
        self.addCleanup(lambda: e.doc.close())
        p = e.doc[0]
        traces = p.get_texttrace()
        span = traces[0]
        self.assertEqual(''.join(chr(c[0]) for c in span['chars']), 'x      ')
        self.assertEqual(e.formula_painted_spaces(0, traces),
                         {(span['font'], font.has_glyph(ord(c))) for c in '(e)'})
        box = fitz.Rect()
        for c in span['chars'][:4]:
            box |= fitz.Rect(c[3])
        roi = box + (-1,-2,1,2)
        neighbor = fitz.Rect(span['chars'][-1][3]) + (-1,-2,1,2)
        scale = fitz.Matrix(3,3)
        source = p.get_pixmap(matrix=scale).samples
        edge = p.get_pixmap(matrix=scale, clip=neighbor).samples
        original = e._place_vector

        def assert_erased(page, rect, pdf):
            cleared = page.get_pixmap(matrix=scale, clip=roi)
            self.assertEqual(min(cleared.samples), 255)
            self.assertEqual(edge, page.get_pixmap(matrix=scale, clip=neighbor).samples)
            return original(page, rect, pdf)

        with patch.object(e, '_place_vector', side_effect=assert_erased) as place:
            e.replace_formula_region(0, roi, vector(), {'format':'latex','text':'z'}, e.revision, True)
            place.assert_called_once()
        self.assertEqual(edge, e.doc[0].get_pixmap(matrix=scale, clip=neighbor).samples)
        self.assertTrue(e.undo())
        self.assertEqual(source, e.doc[0].get_pixmap(matrix=scale).samples)

    def test_plain_font_marker_includes_its_operands_and_preserves_prose(self):
        with fitz.open() as d:
            p = d.new_page()
            p.insert_text((40,80), 'Given x² + 2x, then compare y².', fontsize=16)
            span = p.get_texttrace()[0]
            groups = FormulaController._ordinary_math_runs(span)
            self.assertEqual([''.join(chr(c[0]) for c in chars) for _, chars in groups],
                             ['x² + 2x', 'y²'])


if __name__ == '__main__':
    unittest.main()
