"""Tag locations use displayed page points and follow the active viewport."""
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from canvas import PageView
from continuous_navigation import ContinuousNavigation


os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)


class CanvasTagLocationTests(unittest.TestCase):
    def setUp(self):
        self.document = fitz.open()
        self.page = self.document.new_page(width=1400, height=1100)
        self.page.insert_text((1040, 920), 'Tagged statement', fontsize=24)
        self.page.insert_text((395, 258), 'Beginning of a tagged passage', fontsize=22)
        self.view = PageView()
        self.view.resize(740, 560)
        self.view.show()
        self.actions = []
        self.view.tagLocationAction.connect(self.actions.append)
        self.load_page()

    def tearDown(self):
        self.view.close()
        self.view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        APP.processEvents()
        self.document.close()

    def render(self, scale, clip):
        return self.page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=fitz.Rect(clip))

    def load_page(self):
        self.view.set_page_source(self.page.rect, self.render)
        APP.processEvents()

    def visible_rect(self):
        return self.view.mapToScene(self.view.viewport().rect()).boundingRect()

    def buttons(self):
        bar = self.view._tag_location_bar
        self.assertTrue(bar.isVisible())
        self.assertTrue(self.view.viewport().rect().contains(bar.geometry()))
        return {button.property('selectionAction'): button for button in bar.findChildren(QPushButton)}

    def capture(self, name):
        if os.environ.get('PAPERDESK_CAPTURE_PD212'):
            directory = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'tag_locator_canvas' / 'canvas'
            directory.mkdir(parents=True, exist_ok=True)
            self.view.flush_render()
            shot = self.view.grab()
            self.assertTrue(shot.save(str(directory / f'{name}-dpr{shot.devicePixelRatio():g}.png')))

    def test_rotated_single_tag_centers_and_emits_mouse_and_keyboard_actions(self):
        original = self.page.search_for('Tagged statement')[0]
        content = self.page.read_contents()
        for rotation in (0, 90, 180, 270):
            with self.subTest(rotation=rotation):
                self.page.set_rotation(rotation)
                self.load_page()
                self.view.fit_page()
                self.view.zoom(3.5)
                displayed = original * self.page.rotation_matrix
                rect = QRectF(displayed.x0, displayed.y0, displayed.width, displayed.height)
                x = 0 if rect.center().x() > self.view.page_rect.center().x() else self.view.page_rect.width()
                y = 0 if rect.center().y() > self.view.page_rect.center().y() else self.view.page_rect.height()
                self.view.centerOn(x, y)
                self.assertFalse(self.visible_rect().contains(rect.center()))
                self.assertTrue(self.view.show_tag_location([rect]))
                located, = self.view._tag_location_items
                self.assertEqual(located.rect(), rect)
                self.assertTrue(self.visible_rect().contains(rect))
                buttons = self.buttons()
                self.assertEqual({key: button.accessibleName() for key, button in buttons.items()},
                                 {'note': '批注', 'delete': '删除标签'})
                if rotation == 90:
                    self.capture('rotated-tag')
                QTest.mouseClick(buttons['note'], Qt.MouseButton.LeftButton)
                self.assertIs(APP.focusWidget(), buttons['note'])
                QTest.keyClick(buttons['note'], Qt.Key.Key_Tab)
                self.assertIs(APP.focusWidget(), buttons['delete'])
                QTest.keyClick(buttons['delete'], Qt.Key.Key_Space)
                self.assertEqual(self.actions[-2:], ['note', 'delete'])
                QTest.keyClick(buttons['delete'], Qt.Key.Key_Escape)
                self.assertFalse(self.view._tag_location_bar.isVisible())
                self.assertFalse(self.view._tag_location_items)
        self.assertEqual(self.page.read_contents(), content)
        self.assertEqual(list(self.page.annots()), [])

    def test_large_or_disjoint_tags_keep_a_real_highlight_and_bar_in_view(self):
        self.view.zoom(4)
        self.view.centerOn(0, 0)
        large = QRectF(360, 190, 965, 888)
        scale = self.view.transform().m11()
        self.assertTrue(self.view.show_tag_location([large]))
        self.assertTrue(self.visible_rect().contains(large.topLeft()))
        self.assertFalse(self.visible_rect().contains(large.bottomRight()))
        self.assertEqual(self.view.transform().m11(), scale)
        self.buttons()
        self.view.centerOn(0, 0)
        self.assertFalse(self.view._tag_location_bar.isVisible())
        self.view.centerOn(large.center())
        self.buttons()
        self.view.resize(660, 480)
        APP.processEvents()
        self.assertTrue(self.view.show_tag_location([large]))
        self.buttons()
        self.capture('oversized-tag')

        disjoint = [QRectF(22, 42, 110, 30), QRectF(1190, 990, 110, 30)]
        self.assertTrue(self.view.show_tag_location(disjoint))
        self.assertEqual([item.rect() for item in self.view._tag_location_items], disjoint)
        self.assertTrue(any(self.visible_rect().contains(rect.center()) for rect in disjoint))
        self.buttons()

    def test_continuous_view_keeps_current_page_during_scroll_to_location(self):
        self.view.set_page_source((0, 0, 1400, 110), self.render)
        host = QWidget()
        host.view = self.view
        transitions = []
        host.pages = SimpleNamespace(setCurrentRow=transitions.append)
        host.busy = False
        host._document_locked = lambda: False
        host.wheel_navigation = SimpleNamespace(_has_sidebar_draft=lambda: False)
        host.formulas = SimpleNamespace(dialog=None)
        host.index = 0
        nav = self.view.continuous = ContinuousNavigation(host)
        nav.pages[1] = QRectF(0, 126, 1400, 900)
        self.view.fit_page()
        nav.update_bounds()
        # Exercise a constrained top edge even though book navigation now
        # reserves enough space to center a short first sheet by default.
        bounds = self.view.sceneRect()
        bounds.setTop(-34)
        self.view.setSceneRect(bounds)
        tag = QRectF(35, 3, 90, 24)
        self.assertTrue(self.view.show_tag_location([tag]))
        # In this short wide page, the next page may still occupy the viewport center.
        self.assertGreater(self.visible_rect().center().y(), self.view.page_rect.bottom())
        QTest.qWait(35)
        self.assertEqual(transitions, [])
        self.assertTrue(self.visible_rect().contains(tag))
        self.buttons()
        self.view.zoom(2)
        APP.processEvents()
        self.assertTrue(self.view.show_tag_location([tag]))
        self.buttons()
        nav.shutdown()

    def test_page_source_changes_clear_pressed_action_and_ignore_old_raster(self):
        callbacks = []
        pending = lambda _scale, _clip, done: callbacks.append(done)
        self.view.set_page_source((0, 0, 1400, 1100), pending, async_renderer=True)
        old_raster = callbacks[-1]
        source_tag = QRectF(75, 80, 260, 35)
        self.assertTrue(self.view.show_tag_location([source_tag]))
        toolbar = self.view._tag_location_bar
        original_note = self.buttons()['note']
        QTest.mousePress(original_note, Qt.MouseButton.LeftButton)
        self.view.set_page_source((0, 0, 900, 950), pending, async_renderer=True)
        self.assertFalse(toolbar.isVisible())
        self.assertEqual(self.view._tag_location_items, [])
        tag = QRectF(45, 48, 120, 23)
        self.assertTrue(self.view.show_tag_location([tag]))
        QTest.mouseRelease(self.buttons()['note'], Qt.MouseButton.LeftButton)
        self.assertFalse(self.actions)
        white_pixel = dict(samples=b'\xff\xff\xff', width=1, height=1, stride=3, x=0, y=0, alpha=False)
        old_raster(white_pixel)
        self.assertTrue(self.view.page_transition_pending)
        self.assertEqual(self.view._tag_location_items[0].rect(), tag)
        callbacks[-1](white_pixel)
        self.assertFalse(self.view.page_transition_pending)
        self.assertEqual(self.view._tag_location_items[0].rect(), tag)
        self.view.replace_page_renderer(pending, async_renderer=True)
        self.assertFalse(toolbar.isVisible())
        self.assertEqual(self.view._tag_location_items, [])
        self.assertTrue(self.view.show_tag_location([tag]))
        self.view.hide()
        self.view.clear_tag_location()
        self.view.show()
        APP.processEvents()
        self.assertFalse(toolbar.isVisible())
        self.assertFalse(self.actions)

    def test_invalid_or_off_page_rects_clear_old_tag_and_partial_bounds_are_clipped(self):
        self.assertTrue(self.view.show_tag_location([QRectF(-30, -10, 120, 60)]))
        item, = self.view._tag_location_items
        self.assertEqual(item.rect(), QRectF(0, 0, 90, 50))
        self.assertFalse(self.view.show_tag_location([QRectF(1410, 10, 15, 15), (float('nan'), 0, 8, 30)]))
        self.assertEqual(self.view._tag_location_items, [])
        self.assertFalse(self.view._tag_location_bar.isVisible())

    def test_click_inline_tag_supplies_same_geometry_as_formula_and_preserves_draft(self):
        text = 'start 𝑥²\nsecond'
        editor = self.view.begin_inline((140, 120, 420, 270), text, page=3)
        cursor = editor.textCursor()
        cursor.setPosition(6)
        cursor.setPosition(11, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        payloads = {}
        commits = []
        self.view.selectionAction.connect(lambda action, payload: payloads.update({action: payload}))
        self.view.inlineCommit.connect(commits.append)
        toolbar = self.view._inline.selection_toolbar
        for action in ('formula', 'agent_tag'):
            button = next(control for control in toolbar.widget().findChildren(QPushButton)
                          if control.property('selectionAction') == action)
            point = toolbar.mapToScene(QPointF(button.geometry().center()))
            QTest.mouseClick(self.view.viewport(), Qt.MouseButton.LeftButton, pos=self.view.mapFromScene(point))
        self.assertEqual(payloads['agent_tag'], payloads['formula'])
        tag = payloads['agent_tag']
        self.assertEqual((tag['source'], tag['page'], tag['text']), ('inline', 3, '𝑥²\ns'))
        rects = tag['display_rects']
        self.assertGreaterEqual(len(rects), 2)
        self.assertGreater(rects[-1][1], rects[0][1])
        self.assertTrue(editor.hasFocus())
        self.assertEqual(editor.toPlainText(), text)
        self.assertEqual((editor.textCursor().selectionStart(), editor.textCursor().selectionEnd()), (6, 11))
        self.assertFalse(commits)


if __name__ == '__main__':
    unittest.main()
