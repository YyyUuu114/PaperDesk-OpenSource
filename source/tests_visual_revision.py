from pathlib import Path
import tempfile
import unittest

from engine import PDFEngine


class VisualRevisionTests(unittest.TestCase):
    def test_history_restores_render_identity_and_invalidates_stale_work(self):
        e = PDFEngine()
        self.assertIsNone(e.visual_revision)
        e.new()
        self.addCleanup(lambda: e.doc.close())
        first = e.visual_revision
        e.mutate(lambda: e.doc[0].insert_text((50,80),'Before'))
        before = e.visual_revision
        original = e.render(0).samples
        e.mutate(lambda: e.doc[0].insert_text((50,110),'After'))
        after = e.visual_revision
        changed = e.render(0).samples
        self.assertNotEqual(changed,original)
        revision, document = e.revision, e.doc
        self.assertTrue(e.undo())
        self.assertIsNot(e.doc,document)
        self.assertGreater(e.revision,revision)
        self.assertEqual((e.visual_revision,e.render(0).samples),(before,original))
        self.assertTrue(e.redo())
        self.assertEqual((e.visual_revision,e.render(0).samples),(after,changed))
        e.undo()
        def fail():
            e.doc.delete_page(0)
            raise ValueError('rollback')
        with self.assertRaisesRegex(ValueError,'rollback'):
            e.mutate(fail)
        self.assertEqual((e.visual_revision,e.render(0).samples),(before,original))
        self.assertTrue(e.can_redo)
        e.mutate(lambda: e.doc[0].insert_text((50,110),'Branch'))
        self.assertEqual(len({first,before,after,e.visual_revision}),4)
        self.assertFalse(e.can_redo)

    def test_identical_files_and_separate_engines_never_share_visual_history(self):
        e,other = PDFEngine(),PDFEngine()
        e.new()
        other.new()
        self.addCleanup(lambda: e.doc.close())
        self.addCleanup(lambda: other.doc.close())
        ids = [e.visual_revision,other.visual_revision]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'same.pdf'
            e.save(path)
            self.assertEqual(e.visual_revision,ids[0])
            e.open(path)
            ids.append(e.visual_revision)
            with self.assertRaises(FileNotFoundError):
                e.open(Path(d)/'missing.pdf')
            self.assertEqual(e.visual_revision,ids[-1])
            e.open(path)
            ids.append(e.visual_revision)
            e.restore_recovery(path.read_bytes())
            ids.append(e.visual_revision)
        self.assertEqual(len(ids),len(set(ids)))
        self.assertFalse(e.undo())


if __name__ == '__main__':
    unittest.main()
