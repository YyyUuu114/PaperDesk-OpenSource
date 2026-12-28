"""Actual Qt wheel events and MainWindow navigation; synthetic PDFs only."""
import hashlib
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QApplication, QDialog, QLabel

import app
from page_navigation import PageWheelNavigator

QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)
QA = Path(__file__).resolve().parents[1]/'.build/qa/page_navigation'
QA.mkdir(parents=True, exist_ok=True)


class NavigationFixture(unittest.TestCase):
    single_page = False
    fixture_directory = QA

    def setUp(self):
        self.fixture_directory.mkdir(parents=True, exist_ok=True)
        self.files = tempfile.TemporaryDirectory(dir=self.fixture_directory)
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.window = app.MainWindow()
        if self.single_page:
            self.window.continuous_button.click()
        self.window.show()
        self.window.error = lambda error: self.fail(str(error))
        if not hasattr(self.window, 'wheel_navigation'):
            self.window.wheel_navigation = PageWheelNavigator(self.window)
        self.source = Path(self.files.name)/'pages.pdf'
        with fitz.open() as doc:
            for page in range(3):
                doc.new_page(width=550, height=1000+page*100).insert_text((40, 60), f'Page {page+1}')
            doc.save(self.source)
        self.window.open_file(str(self.source))
        self.original = hashlib.sha256(self.source.read_bytes()).hexdigest()
        QTest.qWait(30)

    def tearDown(self):
        h = self.window
        h.view.finish_inline()
        h.inline_context = None
        h.formulas.dialog = None
        h.busy = False
        h._update_close_approved = True
        h.close()
        h.engine.doc.close()
        h.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), self.original)
        self.files.cleanup()

    def wheel(self, delta):
        viewport = self.window.view.viewport()
        point = viewport.rect().center()
        event = QWheelEvent(QPointF(point), QPointF(viewport.mapToGlobal(point)), QPoint(), QPoint(0, delta),
            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(viewport, event)
        QApplication.processEvents()

class PaperLinkTests(NavigationFixture):
    fixture_directory = QA.parent / 'page_navigation' / 'navigation'

    def test_external_link_requires_current_confirmation(self):
        h = self.window
        target = 'https://example.org/article?ref=25#notes'
        linked = Path(self.files.name) / 'links.pdf'
        with fitz.open(self.source) as doc:
            doc[0].insert_link(dict(kind=fitz.LINK_URI, uri=target, **{'from': fitz.Rect(40, 40, 120, 70)}))
            doc.save(linked)
        h.open_file(str(linked))
        deadline = monotonic() + 10
        while h.view.page_transition_pending:
            self.assertLess(monotonic(), deadline)
            QTest.qWait(10)
        point = QPointF(65, 55)
        with patch.object(app, 'choose_modal', return_value='cancel') as confirm, \
             patch.object(app.QDesktopServices, 'openUrl', return_value=True) as launch:
            h.view.linkActivated.emit(point)
            self.assertEqual(confirm.call_args.args[2], target)
            self.assertEqual(confirm.call_args.kwargs['default'], 'cancel')
            launch.assert_not_called()
            confirm.return_value = 'open'
            h.view.linkActivated.emit(point)
            self.assertEqual([call.args[0].toString() for call in launch.call_args_list], [target])
            def change_page(*args, **kwargs):
                h.pages.setCurrentRow(1)
                return 'open'
            confirm.side_effect = change_page
            h.view.linkActivated.emit(point)
            self.assertEqual(launch.call_count, 1)


class PageCommandTests(NavigationFixture):
    fixture_directory = QA.parent / 'page_navigation' / 'edit'

    def command(self, name):
        ribbon = self.window.ribbon
        for index in range(ribbon.count()):
            button = ribbon.widget(index).findChild(app.RibbonButton, 'ribbon_' + name)
            if button is not None:
                ribbon.setCurrentIndex(index)
                QT.processEvents()
                self.assertTrue(button.isVisible())
                return button
        self.fail(f'Missing page command {name}')

    def page_order(self):
        return [page.get_text().strip() for page in self.window.engine.doc]

    def choose_delete_option(self, label=None):
        command = self.command('page_delete')
        QTest.mouseClick(command, Qt.MouseButton.LeftButton)
        dialog = QT.activePopupWidget()
        self.assertIsInstance(dialog, QDialog)
        self.assertIsNone(QT.activeModalWidget())
        detail = ' '.join(w.text() for w in dialog.findChildren(QLabel))
        if label is None:
            QTest.keyClick(dialog, Qt.Key.Key_Escape)
        else:
            button = next(b for b in dialog.findChildren(QAbstractButton) if b.text() == label)
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        return detail

    def test_delete_confirmation_rechecks_page_selection_and_revision(self):
        h = self.window
        for change in ('selection', 'document_edit', 'document'):
            with self.subTest(change=change):
                h.pages.setCurrentRow(0)
                QTest.mouseClick(self.command('page_delete'), Qt.MouseButton.LeftButton)
                dialog = QT.activePopupWidget()
                self.assertIsInstance(dialog, QDialog)
                if change == 'selection':
                    h.pages.setCurrentRow(1)
                    h.pages.setCurrentRow(0)
                elif change == 'document_edit':
                    h.engine.add_note(0, (42, 42), 'Keep edit')
                else:
                    h.engine.new()
                count, rev = h.engine.page_count, h.engine.revision
                dialog.accept()
                self.assertEqual((h.engine.page_count,h.engine.revision), (count,rev))

    def test_move_keeps_group_and_current_page_for_repeat(self):
        h = self.window
        h.pages.setCurrentRow(2)
        h.pages.item(1).setSelected(True)
        QTest.mouseClick(self.command('page_up'), Qt.MouseButton.LeftButton)
        self.assertEqual(self.page_order(), ['Page 2', 'Page 3', 'Page 1'])
        self.assertEqual(h.selected_pages(), [0, 1])
        self.assertEqual((h.index, h.pages.currentRow()), (1, 1))
        QTest.mouseClick(self.command('page_down'), Qt.MouseButton.LeftButton)
        self.assertEqual(self.page_order(), ['Page 1', 'Page 2', 'Page 3'])
        self.assertEqual(h.selected_pages(), [1, 2])
        self.assertEqual((h.index, h.pages.currentRow()), (2, 2))

    def test_move_at_boundary_skips_refresh_and_keeps_selection(self):
        h = self.window
        h.pages.setCurrentRow(0)
        h.pages.item(1).setSelected(True)
        rev = h.engine.revision
        with patch.object(h, 'commit_inline', wraps=h.commit_inline) as commit, \
             patch.object(h, 'refresh', wraps=h.refresh) as refresh:
            QTest.mouseClick(self.command('page_up'), Qt.MouseButton.LeftButton)
        commit.assert_not_called()
        refresh.assert_not_called()
        self.assertEqual(h.engine.revision, rev)
        self.assertEqual(h.selected_pages(), [0, 1])
        self.assertIn('可以下移', h.status.text())

    def test_delete_all_can_escape_or_keep_current_page_in_one_undo_step(self):
        h = self.window
        h.pages.setCurrentRow(1)
        h.pages.selectAll()
        rev = h.engine.revision
        with patch.object(h, 'commit_inline', wraps=h.commit_inline) as commit:
            self.assertIn('保留当前第 2 页', self.choose_delete_option())
        commit.assert_not_called()
        self.assertEqual(h.engine.revision, rev)
        self.assertEqual(h.selected_pages(), [0, 1, 2])
        self.choose_delete_option('保留当前页并删除其余页')
        self.assertEqual(h.engine.revision, rev + 1)
        self.assertEqual(self.page_order(), ['Page 2'])
        self.assertEqual(h.index, 0)
        h.undo_action()
        self.assertEqual(self.page_order(), ['Page 1', 'Page 2', 'Page 3'])

    def test_last_page_offers_to_add_blank_without_removing_original(self):
        h = self.window
        h.edit(lambda: h.engine.delete_pages([1, 2]))
        image = h.engine.doc[0].get_pixmap().samples
        rev = h.engine.revision
        self.assertIn('至少保留一页', self.choose_delete_option('新建空白页'))
        self.assertEqual(h.engine.revision, rev + 1)
        self.assertEqual(self.page_order(), ['Page 1', ''])
        self.assertEqual(h.engine.doc[0].get_pixmap().samples, image)
        h.undo_action()
        self.assertEqual(self.page_order(), ['Page 1'])


class PageNavigationTests(NavigationFixture):
    single_page = True

    def test_fit_wheel_selects_one_page_and_keeps_document_unchanged(self):
        h = self.window
        revision = h.engine.revision
        self.wheel(-120)
        self.assertEqual((h.index, h.pages.currentRow()), (1, 1))
        self.assertEqual(h.engine.revision, revision)
        self.assertFalse(h.engine.dirty)
        self.wheel(120)
        self.assertEqual(h.index, 0)

    def test_first_and_last_page_do_not_clear_current_scene(self):
        h = self.window
        generation = h.view._source_generation
        self.wheel(120)
        self.assertEqual((h.index, h.view._source_generation), (0, generation))
        h.pages.setCurrentRow(2)
        generation = h.view._source_generation
        self.wheel(-120)
        self.assertEqual((h.index, h.view._source_generation), (2, generation))
        self.assertFalse(h.view.page_rect.isEmpty())

    def test_zoomed_page_scrolls_before_navigation_and_opens_at_correct_edge(self):
        h = self.window
        h.view.zoom(3)
        bar = h.view.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        bar.setValue(bar.minimum())
        self.wheel(-120)
        self.assertEqual(h.index, 0)
        self.assertGreater(bar.value(), bar.minimum())
        bar.setValue(bar.maximum())
        self.wheel(-120)
        QTest.qWait(30)
        self.assertEqual(h.index, 1)
        self.assertEqual(bar.value(), bar.minimum())
        self.wheel(120)
        QTest.qWait(30)
        self.assertEqual(h.index, 0)
        self.assertEqual(bar.value(), bar.maximum())

    def test_sidebar_and_inline_drafts_block_wheel_navigation_without_committing(self):
        h = self.window
        deadline = monotonic() + 15
        while h.view.render_count == 0 or h.view.page_transition_pending:
            self.assertLess(monotonic(), deadline, 'Draft page did not render')
            QTest.qWait(10)
        h.mark_selection(dict(kind='text', rect=[40, 40, 300, 70], text='Page 1', label='Text'))
        h.text_edit.setPlainText('Sidebar draft')
        revision = h.engine.revision
        self.wheel(-120)
        self.assertEqual(h.index, 0)
        self.assertEqual(h.text_edit.toPlainText(), 'Sidebar draft')
        h.selection = None
        h.mode('text')
        h.draw_region((40, 150, 300, 240))
        self.assertTrue(h.view.has_inline)
        h.view.inline_editor.setPlainText('Inline draft')
        self.wheel(-120)
        self.assertEqual(h.index, 0)
        self.assertEqual(h.view.inline_text(), 'Inline draft')
        self.assertEqual(h.engine.revision, revision)

    def test_sidebar_format_only_draft_blocks_wheel(self):
        h = self.window
        h.mark_selection(dict(kind='newtext', rect=[40, 150, 300, 240], text='', label='Text'))
        h.update_inline_style({'size': 21.})
        revision = h.engine.revision
        self.wheel(-120)
        self.assertEqual(h.index, 0)
        self.assertEqual(h._sidebar_style_delta, {'size': 21.})
        self.assertEqual(h.engine.revision, revision)

    def test_busy_and_formula_modal_do_not_navigate(self):
        h = self.window
        h.busy = True
        self.assertFalse(h.wheel_navigation.step(1))
        h.busy = False
        h.formulas.dialog = object()
        self.assertFalse(h.wheel_navigation.step(1))
        h.formulas.dialog = None
        self.assertEqual(h.index, 0)

    def test_stale_edge_position_cannot_scroll_newer_page(self):
        h = self.window
        h.view.zoom(3)
        self.assertTrue(h.wheel_navigation.step(1))
        self.assertTrue(h.wheel_navigation.step(-1))
        QTest.qWait(30)
        self.assertEqual(h.index, 0)
        bar = h.view.verticalScrollBar()
        self.assertEqual(bar.value(), bar.maximum())


if __name__ == '__main__':
    unittest.main()
