"""Offline controller integration with the PDF engine and the local formula worker."""
import os
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QObject
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel
import pymupdf as fitz

from engine import PDFEngine
from formula_controller import FormulaController


APP = QApplication.instance() or QApplication([])


class Host(QObject):
    def __init__(self):
        super().__init__()
        self.engine = PDFEngine()
        self.engine.new()
        self.index = 0
        self.status = QLabel()
        self.view = SimpleNamespace(mode='select', has_inline=False, setFocus=lambda *_:None,
            clear_region_selection=lambda:None, finish_original_selection=lambda:None)

    def _require_writable_doc(self, commit=False):
        return not self.engine.read_only

    def _page_ready_for_edit(self): return True
    def _sidebar_text_draft(self): return False
    def check_component(self, name): return True
    def cancel_region_ocr(self): pass
    def refresh(self, **kwargs): pass
    def _set_tool_mode(self, mode):
        self.view.mode = mode
        self.formulas.quick_mode_changed(mode)


class FormulaSidebarSessionTests(unittest.TestCase):
    def setUp(self):
        self.host = Host()
        self.engine = self.host.engine
        self.c = self.host.formulas = FormulaController(self.host)
        self.addCleanup(lambda: self.engine.doc.close())
        self.addCleanup(self.c.shutdown)
        self.ready, self.started, self.ended = [], [], []
        self.c.quickSessionStarted.connect(lambda op,draft:self.started.append((op,draft)))
        self.c.quickPreviewReady.connect(self.ready.append)
        self.c.quickSessionEnded.connect(self.ended.append)
        self.draft = dict(format='latex',text=r'\frac{a}{b}',size=18,color='#123456')

    def start_insert(self):
        self.c.insert_quick_formula(self.draft)
        self.assertTrue(self.c.drawn((50,80,280,170)))
        self.assertIsNone(self.c.dialog)
        self.assertEqual(self.started[-1],('insert',self.draft))

    def preview(self, draft):
        before = len(self.ready)
        self.c.quick_draft_changed(draft)
        self.c.preview_quick_formula(draft)
        deadline = time.monotonic()+12
        while len(self.ready)==before and time.monotonic()<deadline:
            QTest.qWait(10)
        self.assertGreater(len(self.ready),before)
        self.assertTrue(self.ready[-1].svg_bytes.startswith(b'<svg'))
        return self.ready[-1]

    def test_insert_click_edit_original_and_apply_preserves_anchor_id_and_undo(self):
        self.start_insert()
        result = self.preview(self.draft)
        self.assertFalse(self.engine.owned_objects(0))
        self.assertTrue(self.c.commit_quick_formula(result))
        self.assertFalse(self.c.commit_quick_formula(result))
        first, = self.engine.owned_objects(0)
        pixels = self.engine.render(0).samples
        self.assertTrue(self.c.pick(fitz.Rect(first['rect']).tl+(1,1)))
        self.assertEqual(self.started[-1],('edit',self.draft))
        self.assertIsNone(self.c.dialog)
        new = dict(format='mathml',text='<math><mi>z</mi></math>',size=36,color='#994411')
        result = self.preview(new)
        self.assertTrue(self.c.commit_quick_formula(result))
        second, = self.engine.owned_objects(0)
        self.assertEqual(second['id'],first['id'])
        self.assertEqual(second['rect'][:2],first['rect'][:2])
        self.assertEqual({k:second['source'][k] for k in new},new)
        self.assertNotEqual(self.engine.render(0).samples,pixels)
        self.assertTrue(self.engine.undo())
        self.assertEqual(self.engine.render(0).samples,pixels)

    def test_cancel_stale_preview_and_changed_page_never_write(self):
        self.engine.add_blank(1)
        self.start_insert()
        self.assertIsNone(self.c.quick_recovery_draft())
        result = self.preview(self.draft)
        old_job = self.c._quick_job
        self.c.quick_draft_changed({**self.draft,'size':30})
        recovery = self.c.quick_recovery_draft()
        self.assertEqual(recovery,dict(self.draft, kind='formula',page=0,rect=[50,80,280,170],size=30))
        recovery['rect'][0] = 0
        self.assertEqual(self.c.quick_recovery_draft()['rect'][0],50)
        self.c._quick_ready(old_job,result)
        self.assertEqual(self.ready,[result])
        self.assertFalse(self.c.commit_quick_formula(result))
        self.c.cancel_quick_formula()
        self.assertEqual(self.ended,[False])
        self.start_insert()
        result = self.preview(self.draft)
        self.host.index = 1
        self.assertIsNone(self.c.quick_recovery_draft())
        self.c.quick_context_changed()
        self.host.index = 0
        self.assertFalse(self.c.commit_quick_formula(result))
        self.assertEqual(self.ended,[False,False])
        self.assertFalse(self.engine.owned_objects(0))

    def test_read_only_change_and_transaction_invalidate_preview(self):
        self.start_insert()
        result = self.preview(self.draft)
        self.engine.set_section(0,'Revised')
        self.assertFalse(self.c.commit_quick_formula(result))
        self.assertFalse(self.engine.owned_objects(0))
        self.start_insert()
        result = self.preview(self.draft)
        self.engine._read_only = True
        self.assertFalse(self.c.commit_quick_formula(result))
        self.assertFalse(self.engine.owned_objects(0))
        self.c.insert_quick_formula(self.draft)
        self.assertIsNone(self.c._quick_placement)

    def test_rolled_back_insert_ends_binding_and_never_commits_a_late_result(self):
        self.start_insert()
        revised = {**self.draft,'text':'x+3'}
        result = self.preview(revised)
        state = self.engine.visual_revision
        doc = self.engine.doc
        with patch.object(self.engine,'_place_vector',side_effect=ValueError('rollback')):
            self.assertFalse(self.c.commit_quick_formula(result))
        self.assertEqual([False],self.ended)
        self.assertIsNot(self.engine.doc,doc)
        self.assertEqual(self.engine.visual_revision,state)
        self.assertFalse(self.engine.can_undo)
        self.assertFalse(self.c.commit_quick_formula(result))
