"""Exercise explicit group selection, one OCR crop and atomic PDF replacement."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import shutil
import unittest
from unittest.mock import patch

import pymupdf as fitz
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from engine import PDFEngine
from pdf_objects import outside_equal
import tests_formula_integration as fixture


EQUATION = r'G=\frac{x+1}{y+2}'
BOX = (63, 58, 269, 178)
NEIGHBOR_SOURCE = 'Neighbor outside formula'
QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'formula_group' / 'formula'


class FormulaGroupTests(fixture.FormulaIntegrationTests):
    def setUp(self):
        self.enterContext(patch.object(fixture, 'QA', QA))
        self.enterContext(patch.object(fixture.app, 'load_ocr_config', side_effect=fixture.app.AIOCRConfig))
        super().setUp()

    def launch_fake_ocr(self, recognize, done, *, progress=None):
        super().launch_fake_ocr(recognize, done, progress=progress)
        self.ocr_jobs[-1].progress = SimpleNamespace(emit=lambda *_: None)

    def make_group(self, *, authored_upper, authored_lower, old_formula=False, native_label=True, blocking=False):
        path = self.directory / 'group-input.pdf'
        with fitz.open() as doc:
            page = doc.new_page(width=410, height=315)
            if native_label:
                page.insert_text((71, 127), 'G =', fontname='helv', fontsize=16)
            if not authored_upper:
                page.insert_text((151, 106), 'x+1', fontname='helv', fontsize=18)
            if not authored_lower:
                page.insert_text((151, 152), 'y+2', fontname='helv', fontsize=18)
            page.draw_line((145, 123), (187, 123), color=(0, 0, 0), width=.75)
            page.insert_text((281, 122), NEIGHBOR_SOURCE, fontsize=9)
            if blocking:
                page.draw_line((133, 91), (268, 91), color=(1, 0, 0), width=3)
            doc.save(path)
        self.open_file(path)
        window = self.window
        engine = window.engine
        if authored_upper:
            engine.add_text(0, (150, 84, 190, 114), 'x+1', size=18, fontname='helv')
        if authored_lower:
            engine.add_text(0, (150, 135, 190, 167), 'y+2', size=18, fontname='helv')
        if not native_label:
            engine.add_text(0, (71, 108, 121, 139), 'G =', size=16, fontname='helv')
        if old_formula:
            with fitz.open() as one:
                page = one.new_page(width=30, height=20)
                page.insert_text((3, 15), 'F', fontsize=13)
                engine.insert_formula(0, (203, 108, 233, 128), one.tobytes(),
                                      {'format': 'latex', 'text': 'F', 'size': 13, 'color': '#000000'})
        if authored_upper or authored_lower or old_formula:
            path = self.directory / 'group-populated.pdf'
            engine.save(path)
            self.open_file(path)
        return path

    def recognize_once(self, dialog, name):
        controller = self.window.formulas
        self.assertIsNotNone(dialog)
        self.wait_until(lambda: controller._ocr_active is not None, 'one formula OCR request')
        self.assertEqual(len(self.ocr_jobs), 1)
        self.assertEqual(dialog.draft()['text'], '')
        request = controller._ocr_active
        crop = QA / f'{name}-ocr.png'
        calls = []

        def recognize(png, *, task, max_tokens, cancelled):
            calls.append((task, max_tokens))
            shutil.copyfile(png, crop)
            return {'text': EQUATION}

        ocr = SimpleNamespace(temporary_root=self.directory, status=lambda: {'state': 'ready'},
                              recognize=recognize)
        result = controller._run_ocr(request, ocr, self.ocr_jobs[0])
        self.assertEqual(calls, [('formula', 512)])
        self.assertEqual(result['text'], EQUATION)
        region = fitz.Rect(request.target['ocr_rect'])
        self.assertTrue(region.contains(fitz.Rect(71, 85, 233, 165)), region)
        page = self.window.engine.doc[0]
        expected_crop = page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5), clip=region * page.rotation_matrix)
        self.assertEqual(fitz.Pixmap(str(crop)).samples, expected_crop.samples)
        self.finish_fake_ocr(result['text'])
        self.wait_until(dialog.commit_button.isEnabled, 'real vector preview')
        self.assertEqual(dialog.draft()['text'], EQUATION)
        self.assertFalse(dialog.source_edit.isReadOnly())
        self.assertTrue(dialog.grab().save(str(QA / f'{name}-preview.png')))
        return region

    def assert_roundtrip(self, path, name):
        window = self.window
        engine = window.engine
        page = engine.doc[0]
        before = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        initial = self.state()
        input_hash = sha256(path.read_bytes()).digest()
        originals = [o['id'] for o in engine.owned_objects(0)]
        dialog = self.draw_formula_box(BOX, replace=True)
        self.assertEqual(window.formulas.target['operation'], 'replace', window.formulas.target['replace_reason'])
        region = self.recognize_once(dialog, name)
        self.assertEqual(self.state(), initial)
        self.apply(dialog)
        self.assertIsNone(window.formulas.dialog, dialog.description_label.text() + ' | ' + dialog.status_label.text())
        self.assertEqual(engine.revision, initial[1] + 1)
        self.assertEqual(len(engine._undo), initial[3] + 1)
        objects = engine.owned_objects(0)
        self.assertEqual([(o['kind'], o['source']['text']) for o in objects], [('formula', EQUATION)])
        self.assertTrue(region.contains(fitz.Rect(objects[0]['rect'])))
        page = engine.doc[0]
        self.assertFalse(any(d['type'] == 's' and d['rect'] == fitz.Rect(145, 123, 187, 123)
                             for d in page.get_drawings()), 'Existing line was not removed')
        self.assertTrue(page.search_for(NEIGHBOR_SOURCE))
        after = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        self.assertTrue(outside_equal(before, after, region))
        after.save(str(QA / f'{name}-result.png'))
        saved = self.directory / f'{name}-saved.pdf'
        self.assertTrue(window._save_document(str(saved)))
        shutil.copyfile(saved, QA / saved.name)
        reopened = PDFEngine()
        try:
            reopened.open(saved)
            self.assertEqual([(o['kind'], o['source']['text']) for o in reopened.owned_objects(0)],
                             [('formula', EQUATION)])
            self.assertEqual(reopened.doc[0].get_pixmap(matrix=fitz.Matrix(2, 2)).samples, after.samples)
        finally:
            if reopened.doc is not None:
                reopened.doc.close()
        self.assertTrue(engine.undo())
        self.assertEqual([o['id'] for o in engine.owned_objects(0)], originals)
        self.assertEqual(engine.doc[0].get_pixmap(matrix=fitz.Matrix(2, 2)).samples, before.samples)
        self.assertEqual(sha256(path.read_bytes()).digest(), input_hash)
        print(f'{name}: one {region.width:.1f}×{region.height:.1f} pt OCR crop, '
              'one saved formula, outside pixels and undo verified', flush=True)

    def test_native_separate_plain_font_rows_label_and_vector_rule(self):
        path = self.make_group(authored_upper=False, authored_lower=False)
        page = self.window.engine.doc[0]
        self.assertGreaterEqual(len(page.get_text('blocks')), 3)
        self.assert_roundtrip(path, 'native')

    def test_multiple_owned_textboxes_and_existing_formula_with_rule(self):
        path = self.make_group(authored_upper=True, authored_lower=True, old_formula=True, native_label=False)
        self.assertEqual(len(self.window.engine.owned_objects(0)), 4)
        self.assert_roundtrip(path, 'owned')

    def test_mixed_native_and_owned_rows_with_rule(self):
        path = self.make_group(authored_upper=True, authored_lower=False)
        self.assert_roundtrip(path, 'mixed')

    def test_unclassified_graphics_inside_box_keeps_document_and_draft(self):
        self.make_group(authored_upper=True, authored_lower=False, blocking=True)
        engine = self.window.engine
        pixel_before = self.pixels()
        id_before = engine.owned_objects(0)[0]['id']
        dialog = self.draw_formula_box(BOX, replace=True)
        self.recognize_once(dialog, 'blocked')
        self.apply(dialog)
        self.assertIs(self.window.formulas.dialog, dialog)
        self.assertEqual(self.window.formulas.target['operation'], 'append')
        self.assertEqual(dialog.draft()['text'], EQUATION)
        self.assertEqual(self.pixels(), pixel_before)
        self.assertEqual(engine.owned_objects(0)[0]['id'], id_before)


def load_tests(loader, standard_tests, pattern):
    names = sorted(name for name in vars(FormulaGroupTests) if name.startswith('test_'))
    return unittest.TestSuite(FormulaGroupTests(name) for name in names)
