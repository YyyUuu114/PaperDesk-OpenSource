"""Qt interaction checks for edit actions, selection actions and their labels."""
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QFont, QFontDatabase, QTextCursor, QTransform
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from canvas import PageView
from text_geometry import PageTextGeometry


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)
CAPTURE = os.environ.get('PAPERDESK_CAPTURE_PD213')
for filename in ('arial.ttf', 'msyh.ttc'):
    path = Path('C:/Windows/Fonts') / filename
    if path.is_file():
        QFontDatabase.addApplicationFont(str(path))


class TextToolbarPlacementTests(unittest.TestCase):
    def setUp(self):
        original_font = APP.font()
        APP.setFont(QFont('Microsoft YaHei', 10))
        self.addCleanup(APP.setFont, original_font)
        self.pdf = fitz.open()
        self.page = self.pdf.new_page(width=1840, height=1530)
        self.page.insert_text((647, 793), 'Select this example line.', fontsize=20)
        self.view = PageView()
        self.view.resize(710, 490)
        self.view.show()
        self.view.fit_mode = False
        self.view.set_page_source(self.page.rect, self.render)
        self.view.setTransform(QTransform())
        self.view.centerOn(920, 765)
        self.view.activateWindow()
        self.view.setFocus()
        APP.processEvents()

    def render(self, scale, clip):
        return self.page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=fitz.Rect(clip))

    def tearDown(self):
        self.view.close()
        self.view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        APP.processEvents()
        self.pdf.close()

    def capture(self, name):
        if CAPTURE:
            evidence = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'text_toolbar_placement'
            evidence.mkdir(parents=True, exist_ok=True)
            shot = self.view.grab()
            self.assertTrue(shot.save(str(evidence / f'{name}-dpr{shot.devicePixelRatio():g}.png')))

    def inline(self, rect, *, text='Beginning of editable text\nKeep this last line readable'):
        bounds = self.view.mapToScene(rect).boundingRect()
        editor = self.view.begin_inline(bounds, text, size=19, font_family='Arial', auto_grow=False)
        self.assertIsNotNone(editor)
        cursor = editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfLine, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        APP.processEvents()
        frame = self.view._inline
        self.assertTrue(frame.selection_toolbar.isVisible())
        return frame

    def projected(self, item):
        return self.view.viewportTransform().mapRect(item.sceneBoundingRect())

    def active_line(self, frame):
        edit = frame.editor
        caret = edit.cursorRect().translated(edit.viewport().pos())
        region = QRectF(edit.viewport().x(), caret.y(), edit.viewport().width(), caret.height())
        return self.view.viewportTransform().mapRect(frame.proxy.mapRectToScene(region))

    def assert_bars_reachable(self, frame):
        viewport = QRectF(self.view.viewport().rect())
        edit, select = (self.projected(proxy) for proxy in (frame.toolbar, frame.selection_toolbar))
        self.assertTrue(viewport.contains(edit), edit)
        self.assertTrue(viewport.contains(select), select)
        self.assertFalse(edit.intersects(select), (edit, select))
        for rect in (edit, select):
            self.assertFalse(rect.intersects(self.active_line(frame)))
            handles = self.view._text_box_controls
            for key in handles.HANDLES:
                area = handles._handle_rect(handles.handle_centers()[key], 5)
                self.assertFalse(rect.intersects(self.view.viewportTransform().mapRect(area)), key)
        return edit, select

    def move_pointer(self, position):
        window_point = self.view.viewport().mapTo(self.view, position)
        QTest.mouseMove(self.view.windowHandle(), window_point)

    def hover(self, proxy, action='copy'):
        self.move_pointer(QPoint(3, 3))
        button = next(widget for widget in proxy.widget().findChildren(QPushButton)
                      if widget.property('selectionAction') == action)
        region = proxy.mapToScene(QPointF(button.geometry().center()))
        target = self.view.mapFromScene(region)
        self.move_pointer(target - QPoint(2, 0))
        self.move_pointer(target)
        QTest.qWait(250)
        self.assertFalse(self.visible_labels())
        for _ in range(90):
            labels = self.visible_labels()
            if labels:
                break
            QTest.qWait(10)
        self.assertEqual(len(labels), 1)
        self.assertEqual(labels[0].text(), button.accessibleName())
        return labels[0]

    def visible_labels(self):
        return [label for label in self.view.viewport().findChildren(QLabel, 'selectionHoverLabel')
                if label.isVisible()]

    def test_inline_actions_leave_a_gap_and_hover_outward(self):
        frame = self.inline(QRect(160, 145, 300, 135))
        editor = frame.editor
        selected = editor.textCursor().selectedText()
        edit, select = self.assert_bars_reachable(frame)
        handles = self.projected(self.view._text_box_controls)
        self.assertGreaterEqual(handles.top() - edit.bottom(), 8.5)
        self.assertGreaterEqual(select.top() - handles.bottom(), 8.5)
        self.capture('inline-two-action-bars')
        hint = self.hover(frame.selection_toolbar)
        self.assertGreaterEqual(hint.geometry().top() - select.bottom(), 4.5)
        self.assertTrue(self.view.viewport().rect().contains(hint.geometry()))
        self.capture('inline-outward-hover')
        self.assertTrue(editor.hasFocus())
        self.assertEqual(editor.textCursor().selectedText(), selected)

        actions, commits = [], []
        self.view.selectionAction.connect(lambda action, data: actions.append((action, data['text'])))
        self.view.inlineCommit.connect(commits.append)
        copy = next(button for button in frame.selection_toolbar.widget().findChildren(QPushButton)
                    if button.property('selectionAction') == 'copy')
        point = frame.selection_toolbar.mapToScene(QPointF(copy.geometry().center()))
        QTest.mouseClick(self.view.viewport(), Qt.MouseButton.LeftButton, pos=self.view.mapFromScene(point))
        self.assertEqual(actions, [('copy', selected)])
        self.assertEqual(editor.textCursor().selectedText(), selected)
        self.assertFalse(commits or self.visible_labels())

        before = frame.content_rect()
        handle = self.view._text_box_controls.handle_centers()[(1, 1)]
        start = self.view.mapFromScene(handle)
        end = start + QPoint(17, 12)
        viewport = self.view.viewport()
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(viewport, end)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=end)
        self.assertGreater(frame.width, before.width())
        self.assertGreater(frame.height, before.height())
        self.assertEqual(editor.textCursor().selectedText(), selected)

        cancellations = []
        self.view.inlineCancel.connect(lambda: cancellations.append(True))
        for button in frame.toolbar.widget().findChildren(QPushButton):
            point = frame.toolbar.mapToScene(QPointF(button.geometry().center()))
            QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=self.view.mapFromScene(point))
        self.assertEqual(len(commits), 1)
        self.assertEqual(cancellations, [True])

    def test_inline_bars_flip_at_top_and_bottom_and_avoid_a_crowded_line(self):
        viewport = self.view.viewport().rect()
        frame = self.inline(QRect(160, 4, 270, 139))
        top_edit, _ = self.assert_bars_reachable(frame)
        self.assertGreater(top_edit.top(), self.projected(self.view._text_box_controls).bottom())
        self.view.finish_inline()
        frame = self.inline(QRect(265, viewport.height() - 155, 360, 148))
        _, bottom_selection = self.assert_bars_reachable(frame)
        self.assertLess(bottom_selection.bottom(), self.projected(self.view._text_box_controls).top())
        self.capture('inline-bottom-edge')
        self.view.finish_inline()

        frame = self.inline(QRect(-35, -25, viewport.width() + 135, viewport.height() + 110),
                            text='A line with room\n\n\nKeep the current line reachable')
        self.assert_bars_reachable(frame)
        before = frame.editor.textCursor().selectedText()
        self.view.zoom(1.25)
        self.view.resize(650, 455)
        APP.processEvents()
        self.assert_bars_reachable(frame)
        self.assertEqual(frame.editor.textCursor().selectedText(), before)
        self.view.centerOn(1700, 180)
        self.assertFalse(QRectF(self.view.viewport().rect()).intersects(self.projected(frame.toolbar)))
        self.assertIs(self.view.inline_editor, frame.editor)

    def test_native_hint_changes_side_when_the_outward_edge_is_full(self):
        geometry = PageTextGeometry.from_rawdict(self.page.get_text('rawdict'))
        item = self.view.begin_original_selection(geometry.paragraphs[0], geometry)
        item.set_selection(0, item.model.utf16_length)
        selection = item.toolbar
        previous = self.projected(selection)
        bar = self.view.verticalScrollBar()
        bar.setValue(bar.value() + round(previous.bottom() - self.view.viewport().height() + 9))
        APP.processEvents()
        bounds = self.projected(selection)
        self.assertLessEqual(self.view.viewport().height() - bounds.bottom(), 12)
        self.assertEqual(selection.widget()._hover_labels.placement[1], 'below')
        hint = self.hover(selection)
        label = QRectF(hint.geometry())
        self.assertFalse(label.intersects(bounds))
        self.assertTrue(label.bottom() < bounds.top() or label.left() > bounds.right()
                        or label.right() < bounds.left(), (label, bounds))
        self.assertTrue(self.view.viewport().rect().contains(hint.geometry()))
        highlighted = item.selection_payload()['text']
        self.assertEqual(highlighted, 'Select this example line.')
        self.capture('pdf-hover-flipped-at-viewport-edge')
        bar.setValue(bar.value() + 70)
        APP.processEvents()
        self.assertFalse(self.visible_labels())
        self.assertEqual(item.selection_payload()['text'], highlighted)

    def test_continuous_navigation_gives_off_page_buttons_their_click(self):
        self.page = self.pdf.new_page(width=440, height=240)
        self.page.insert_text((30, 37), 'Rotated source', fontsize=17)
        self.page.set_rotation(90)
        self.view.continuous = SimpleNamespace(enabled=True, pages={}, activate=Mock(), clear=Mock())
        self.view.set_page_source(self.page.rect, self.render)
        geometry = PageTextGeometry.from_rawdict(self.page.get_text('rawdict'), self.page.rotation_matrix)
        item = self.view.begin_original_selection(geometry.paragraphs[0], geometry)
        item.set_selection(0, item.model.utf16_length)
        actions = []
        self.view.originalSelectionAction.connect(lambda name, data: actions.append((name, data['text'])))

        def click_off_page(toolbar, button):
            position = toolbar.mapToScene(QPointF(button.geometry().center()))
            self.assertFalse(self.view.page_rect.contains(position), position)
            point = self.view.mapFromScene(position)
            self.assertTrue(self.view.viewport().rect().contains(point))
            QTest.mouseClick(self.view.viewport(), Qt.MouseButton.LeftButton, pos=point)

        formula = next(button for button in item.toolbar.widget().findChildren(QPushButton)
                       if button.property('selectionAction') == 'formula')
        click_off_page(item.toolbar, formula)
        self.assertEqual(actions, [('formula', 'Rotated source')])

        self.view.set_page_source((0, 0, 240, 210), self.render)
        editor = self.view.begin_inline((35, 8, 185, 75), 'Draft', font_family='Arial')
        commits = []
        self.view.inlineCommit.connect(commits.append)
        toolbar = self.view._inline.toolbar
        done, = (button for button in toolbar.widget().findChildren(QPushButton) if button.text() == '完成')
        click_off_page(toolbar, done)
        self.assertEqual([commit['text'] for commit in commits], ['Draft'])
        self.assertEqual(editor.toPlainText(), 'Draft')
        navigation = self.view.continuous.activate
        navigation.assert_not_called()
        gutter = self.view.mapFromScene(QPointF(-48, 135))
        QTest.mouseClick(self.view.viewport(), Qt.MouseButton.LeftButton, pos=gutter)
        navigation.assert_called_once()


if __name__ == '__main__':
    unittest.main()
