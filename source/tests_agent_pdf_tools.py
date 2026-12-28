"""Exercise authorized PDF actions on real pages and one-step history."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pymupdf as fitz

from agent_pdf_tools import execute_pdf_tool, prepare_pdf_formula
from engine import PDFEngine


class PdfToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.formula = prepare_pdf_formula({'op': 'formula', 'page': 1, 'text': 'x^2'})

    def setUp(self):
        qa = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'agent_pdf_tools' / 'core'
        qa.mkdir(parents=True, exist_ok=True)
        self.tmp = TemporaryDirectory(dir=qa)
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'paper.pdf'
        with fitz.open() as doc:
            p = doc.new_page(width=420, height=320)
            p.set_cropbox(fitz.Rect(15, 20, 370, 245))
            p.insert_text((44, 56), 'target')
            p.insert_text((170, 60), 'neighbor')
            p.set_rotation(90)
            doc.save(self.path)
        self.engine = PDFEngine()
        self.engine.open(self.path)
        self.addCleanup(lambda: self.engine.doc.close())
        rect = self.engine.doc[0].search_for('target')[0]
        self.sel = {'page': 0, 'rects': [tuple(rect)], 'text': 'target'}
        self.paper = self.pixels()
        self.box = (120, 90, 280, 160)

    def pixels(self):
        return self.engine.doc[0].get_pixmap().samples

    def run_action(self, op, fields, **kw):
        return execute_pdf_tool(self.engine, {'op': op, 'page': 1, **fields}, expected_document=self.engine.doc,
                                expected_revision=self.engine.revision, **kw)

    def verify_edit(self, op, fields, **kw):
        self.run_action(op, fields, **kw)
        painted = self.pixels()
        self.assertNotEqual(painted, self.paper)
        self.assertEqual(self.engine.doc[0].rotation, 90)
        self.assertIn('neighbor', self.engine.doc[0].get_text())
        self.assertTrue(self.engine.can_undo)
        copy = Path(self.tmp.name) / 'copy.pdf'
        self.engine.save_copy(copy)
        with fitz.open(copy) as saved:
            self.assertEqual(saved[0].get_pixmap().samples, painted)
        self.engine.undo()
        self.assertFalse(self.engine.can_undo)
        self.assertEqual(self.pixels(), self.paper)
        self.engine.redo()
        self.assertEqual(self.pixels(), painted)
        self.engine.undo()

    def test_annotation_actions(self):
        self.verify_edit('highlight_text', {}, selection=self.sel)
        self.verify_edit('highlight_region', {'rect': self.box})
        self.verify_edit('highlight_line', {'points': [(32, 42), (50, 43), (72, 42)], 'width': 7})
        self.verify_edit('note', {'point': (54, 77), 'text': 'Reviewed'})

    def test_objects(self):
        self.verify_edit('text_box', {'rect': self.box, 'text': 'Local text'})
        image = self.engine.doc[0].get_pixmap().tobytes('png')
        self.verify_edit('image', {'rect': self.box, 'asset_id': 'img-1'}, assets={'img-1': image})
        self.verify_edit('formula', {'rect': self.box, 'text': 'x^2'}, prepared_formula=self.formula)

    def test_formula_selected_text_and_region(self):
        fields = {'text': 'x^2'}
        for selection in (self.sel, {'page': 0, 'rects': self.sel['rects']}):
            self.verify_edit('convert_formula', fields, prepared_formula=self.formula, selection=selection)
            self.engine.redo()
            self.assertNotIn('target', self.engine.doc[0].get_text())
            self.assertEqual(self.engine.owned_objects(0)[0]['source']['text'], 'x^2')
            self.engine.undo()

    def test_untrusted_fields_and_invalid_geometry(self):
        invalid = [
            ('image', {'asset_id': '../other.png', 'rect': self.box}, {}),
            ('image', {'asset_id': 'img', 'rect': self.box}, {'assets': {'img': 'local.png'}}),
            ('note', {'point': [50, 226], 'text': 'outside crop'}, {}),
            ('note', {'point': [float('nan'), 0], 'text': 'bad'}, {}),
            ('highlight_region', {'rect': [0, 10, 370, 40]}, {}),
            ('highlight_text', {}, {'selection': {**self.sel, 'page': 1}}),
            ('highlight_text', {'quads': self.sel['rects']}, {'selection': self.sel}),
            ('save', {'path': 'anything'}, {}),
            ('note', {'point': [1, 1], 'text': 'x', 'page': True}, {}),
            ('formula', {'text': 'y', 'rect': self.box}, {'prepared_formula': self.formula}),
            ('convert_formula', {'text': 'x^2'}, {'selection': {**self.sel, 'text': 'unrelated'},
                                                  'prepared_formula': self.formula}),
        ]
        revision = self.engine.revision
        for op, fields, kwargs in invalid:
            with self.subTest(op=op, fields=fields), self.assertRaises(ValueError):
                self.run_action(op, fields, **kwargs)
        self.assertEqual(self.engine.revision, revision)
        self.assertFalse(self.engine.can_undo)
        self.assertFalse(self.engine.dirty)
        self.assertEqual(self.pixels(), self.paper)

    def test_scope_and_read_only(self):
        document, revision = self.engine.doc, self.engine.revision
        self.run_action('note', {'point': (40, 30), 'text': 'new'})
        action = {'op': 'highlight_region', 'page': 1, 'rect': self.box}
        with self.assertRaises(ValueError):
            execute_pdf_tool(self.engine, action, expected_document=document, expected_revision=revision)
        self.engine.open(self.path, read_only=True)
        with self.assertRaises(ValueError):
            execute_pdf_tool(self.engine, action, expected_document=document, expected_revision=self.engine.revision)
        with self.assertRaises(ValueError):
            self.run_action('highlight_region', {'rect': self.box})
        self.assertFalse(self.engine.can_undo)
        self.assertEqual(self.pixels(), self.paper)

    def test_failed_appearance_preserves_redo_and_content(self):
        self.run_action('note', {'point': (40, 30), 'text': 'prior edit'})
        self.engine.undo()
        visual = self.engine.visual_revision
        dirty = self.engine.dirty
        with patch.object(self.engine, '_square_highlight_appearance', side_effect=RuntimeError('appearance')):
            with self.assertRaisesRegex(RuntimeError, 'appearance'):
                self.run_action('highlight_region', {'rect': self.box})
        self.assertEqual(self.pixels(), self.paper)
        self.assertEqual(self.engine.visual_revision, visual)
        self.assertEqual(self.engine.dirty, dirty)
        self.assertFalse(self.engine.can_undo)
        self.assertTrue(self.engine.can_redo)
        self.engine.redo()
        self.assertEqual(next(self.engine.doc[0].annots()).info['content'], 'prior edit')
