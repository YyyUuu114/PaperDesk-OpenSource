"""Real viewport dispatch over PDF links, including drag and overlay precedence."""
from pathlib import Path
from time import monotonic

import pymupdf as fitz
from PySide6.QtCore import QPoint, QPointF, Qt

from tests_page_navigation import NavigationFixture, QTest


LEFT = Qt.MouseButton.LeftButton
NONE = Qt.KeyboardModifier.NoModifier


class PDFLinkInteractionTests(NavigationFixture):
    fixture_directory = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'pdf_link_interactions' / 'visual' / 'tests'

    def setUp(self):
        super().setUp()
        window = self.window
        self.view = window.view
        self.activations = []
        self.picks = []
        self.view.linkActivated.connect(self.activations.append)
        self.view.picked.connect(self.picks.append)
        path = self.source.with_name('links.pdf')
        with fitz.open() as document:
            for row in range(3):
                page = document.new_page(width=550, height=920)
                page.insert_text((55, 97), 'Read source and continue with a drag.', fontsize=20)
                page.insert_text((55, 200), f'Destination page {row + 1}.', fontsize=18)
            self.hit = document[0].search_for('Read source')[0]
            for row in (0, 1):
                document[row].insert_link({'kind': fitz.LINK_GOTO, 'from': self.hit,
                                           'page': 2, 'to': fitz.Point(55, 180)})
            document.save(path)
        window.open_file(str(path))
        self.wait_for(lambda: not self.view.page_transition_pending)
        self.near_start = QPointF(self.hit.x0 + 2, self.hit.y0 + self.hit.height / 2)
        self.destination = QPointF(self.hit.x1 + 115, self.near_start.y())

    def wait_for(self, predicate):
        deadline = monotonic() + 10
        while not predicate():
            self.assertLess(monotonic(), deadline, 'Timed out waiting for a readable page')
            QTest.qWait(15)

    def pointer(self, scene):
        p = self.view.mapFromScene(scene)
        self.assertTrue(self.view.viewport().rect().contains(p), p)
        return p

    def test_link_cursor_and_click_follow_only_on_matching_release(self):
        view, viewport = self.view, self.view.viewport()
        blank = self.pointer(QPointF(320, 160))
        QTest.mouseMove(viewport, blank)
        self.assertEqual(viewport.cursor().shape(), Qt.CursorShape.IBeamCursor)
        point = self.pointer(self.near_start)
        QTest.mouseMove(viewport, point)
        self.assertEqual(viewport.cursor().shape(), Qt.CursorShape.PointingHandCursor)
        QTest.mousePress(viewport, LEFT, NONE, point)
        self.assertEqual(self.window.index, 0)
        self.assertFalse(self.activations)
        self.assertFalse(self.picks)
        QTest.mouseRelease(viewport, LEFT, NONE, point)
        self.assertEqual(self.window.index, 2)
        self.assertEqual(len(self.activations), 1)
        self.assertIsInstance(self.activations[0], QPointF)
        self.assertIn(fitz.Point(self.activations[0].x(), self.activations[0].y()), self.hit)
        self.assertFalse(self.picks)

    def test_drag_starting_on_link_preserves_text_selection_and_pan(self):
        view, viewport = self.view, self.view.viewport()
        start, stop = self.pointer(self.near_start), self.pointer(self.destination)
        QTest.mousePress(viewport, LEFT, NONE, start)
        QTest.mouseMove(viewport, stop)
        QTest.mouseRelease(viewport, LEFT, NONE, stop)
        self.assertEqual(self.window.index, 0)
        self.assertFalse(self.activations)
        self.assertTrue(view.original_selection_payload()['text'].startswith('Read source and'))

        view.set_interaction_mode('pan')
        view.zoom(2.)
        view.centerOn(QPointF(140, 250))
        start = self.pointer(self.near_start)
        stop = start + QPoint(0, 48)
        initial = view.verticalScrollBar().value()
        QTest.mouseMove(viewport, start)
        self.assertEqual(viewport.cursor().shape(), Qt.CursorShape.PointingHandCursor)
        QTest.mousePress(viewport, LEFT, NONE, start)
        QTest.mouseMove(viewport, stop)
        QTest.mouseRelease(viewport, LEFT, NONE, stop)
        self.assertAlmostEqual(view.verticalScrollBar().value(), initial - 48, delta=2)
        self.assertFalse(self.activations)
        self.assertEqual(self.window.index, 0)
        QTest.mouseClick(viewport, LEFT, NONE, self.pointer(self.near_start))
        self.assertEqual(self.window.index, 2)
        self.assertEqual(len(self.activations), 1)

    def test_changed_hit_or_view_between_press_and_release_cancels_activation(self):
        view, viewport = self.view, self.view.viewport()
        point = self.pointer(self.near_start)
        current = self.window._pdf_link_at(self.near_start)
        view.link_at = lambda _point: dict(current)
        QTest.mousePress(viewport, LEFT, NONE, point)
        current = dict(current, page=1)
        QTest.mouseRelease(viewport, LEFT, NONE, point)
        self.assertFalse(self.activations)

        QTest.mousePress(viewport, LEFT, NONE, point)
        view.set_interaction_mode('note')
        QTest.mouseRelease(viewport, LEFT, NONE, point)
        self.assertFalse(self.activations)
        self.assertEqual(self.window.index, 0)

    def test_mark_and_editing_mode_keep_link_underneath_inactive(self):
        view, viewport = self.view, self.view.viewport()
        self.assertTrue(view.show_tag_location([tuple(self.hit)]))
        point = self.pointer(self.near_start)
        QTest.mouseMove(viewport, point)
        self.assertNotEqual(viewport.cursor().shape(), Qt.CursorShape.PointingHandCursor)
        QTest.mouseClick(viewport, LEFT, NONE, point)
        self.assertFalse(self.activations)
        view.clear_tag_location()

        view.set_interaction_mode('region_select')
        QTest.mouseClick(viewport, LEFT, NONE, point)
        self.assertFalse(self.activations)
        view.set_interaction_mode('select')
        view.begin_inline((42, 70, 220, 120), 'Current draft')
        self.assertTrue(view.has_inline)
        QTest.mouseClick(viewport, LEFT, NONE, point)
        self.assertFalse(self.activations)
        self.assertTrue(view.has_inline)
        self.assertEqual(view.inline_text(), 'Current draft')

    def test_continuous_neighbor_press_navigates_without_following_its_link(self):
        view, nav = self.view, self.view.continuous
        self.wait_for(lambda: 1 in nav.pages)
        rect = nav.pages[1]
        view.centerOn(view.page_rect.center().x(), view.page_rect.bottom() + 8)
        nav.timer.stop()
        # The link appears at the top of the next visible page. Clicking puts
        # focus on that page. The release must not follow its embedded link.
        neighbor_point = self.pointer(rect.topLeft() + self.near_start)
        QTest.mousePress(view.viewport(), LEFT, NONE, neighbor_point)
        self.assertEqual(self.window.index, 1)
        self.wait_for(lambda: not view.page_transition_pending)
        QTest.mouseRelease(view.viewport(), LEFT, NONE, neighbor_point)
        self.assertFalse(self.activations)
        self.assertEqual(self.window.index, 1)
