"""Real Qt sidebar interactions; no credentials, network or user documents."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import unittest
from unittest.mock import patch
from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication, QDockWidget
import app
import credential_store
from sidebars import RAIL_WIDTH

QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)


class SidebarTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.enterContext(patch.object(credential_store, '_get_api', side_effect=AssertionError('vault forbidden')))
        self.enterContext(patch('sidebars.motion_enabled', return_value=True))
        self.window = app.MainWindow()
        self.window.resize(1280, 800)
        self.window.show()
        QT.processEvents()
        self.commits = self.enterContext(patch.object(self.window, 'commit_inline', return_value=True))
        self.mutations = self.enterContext(patch.object(self.window.engine, 'mutate', side_effect=AssertionError('layout mutation')))

    def tearDown(self):
        if self.window.view.has_inline:
            self.window.cancel_inline()
        self.window.engine.dirty = False
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    @staticmethod
    def settle():
        QTest.qWait(250)
        QT.processEvents()

    def test_both_sides_have_intermediate_width_and_restore(self):
        w = self.window
        w.resizeDocks([w.dock], [350], Qt.Orientation.Horizontal)
        QT.processEvents()
        before = (w.left_sidebar_pane.width(), w.dock.width(), w.center.width())
        QTest.mouseClick(w.left_sidebar_button, Qt.MouseButton.LeftButton)
        QTest.mouseClick(w.right_sidebar_button, Qt.MouseButton.LeftButton)
        for sidebar in (w.left_sidebar, w.right_sidebar):
            sidebar.animation.setCurrentTime(sidebar.animation.duration() // 2)
        QT.processEvents()
        self.assertGreater(w.left_sidebar_pane.width(), RAIL_WIDTH)
        self.assertLess(w.left_sidebar_pane.width(), before[0])
        self.assertGreater(w.dock.width(), RAIL_WIDTH)
        self.assertLess(w.dock.width(), before[1])
        self.settle()
        self.assertEqual(w.left_sidebar_pane.width(), RAIL_WIDTH)
        self.assertEqual(w.dock.width(), RAIL_WIDTH)
        self.assertGreater(w.center.width(), before[2] + 350)
        for button in (w.left_sidebar_button, w.right_sidebar_button):
            self.assertTrue(button.isVisible())
            self.assertIn('展开', button.toolTip())
            self.assertEqual(button.toolTip(), button.accessibleName())
        QTest.mouseClick(w.left_sidebar_button, Qt.MouseButton.LeftButton)
        QTest.mouseClick(w.right_sidebar_button, Qt.MouseButton.LeftButton)
        self.settle()
        self.assertAlmostEqual(w.left_sidebar_pane.width(), before[0], delta=2)
        self.assertAlmostEqual(w.dock.width(), before[1], delta=2)
        self.assertEqual(w.top_chrome.width(), w.width())
        self.commits.assert_not_called()
        self.mutations.assert_not_called()

    def test_snap_preserves_wide_preferences_and_compact_opening_is_exclusive(self):
        w = self.window
        w.resizeDocks([w.dock], [375], Qt.Orientation.Horizontal)
        QT.processEvents()
        original = (w.left_sidebar_pane.width(), w.dock.width())
        w.ai_prompt.setPlainText('未发送的问题')
        w.text_edit.setPlainText('未应用的正文')
        with patch('sidebars.motion_enabled', return_value=False):
            for width, height in ((420, 300), (640, 450), (854, 500), (930, 520)):
                w.resize(width, height)
                QT.processEvents()
                self.assertEqual(w.size().toTuple(), (width, height))
                self.assertEqual((w.left_sidebar_pane.width(), w.dock.width()), (RAIL_WIDTH, RAIL_WIDTH))
            w.resize(420, 300)
            QT.processEvents()
            QTest.mouseClick(w.left_sidebar_button, Qt.MouseButton.LeftButton)
            QT.processEvents()
            self.assertTrue(w.pages.isVisible())
            self.assertGreater(w.center.width(), 125)
            w.show_panel(1)
            QT.processEvents()
            self.assertFalse(w.pages.isVisible())
            self.assertTrue(w.ai_prompt.isVisible())
            self.assertGreater(w.center.width(), 70)
            self.assertTrue(w.left_sidebar_button.isVisible())
            w.resize(1280, 800)
            QT.processEvents()
            self.assertEqual((w.left_sidebar_pane.width(), w.dock.width()), original)
            self.assertEqual(w.ai_prompt.toPlainText(), '未发送的问题')
            self.assertEqual(w.text_edit.toPlainText(), '未应用的正文')
            w.left_sidebar.toggle()
            w.resize(420, 300)
            QT.processEvents()
            w.left_sidebar.toggle()
            w.resize(1280, 800)
            QT.processEvents()
            self.assertFalse(w.left_sidebar.expanded)
            self.assertEqual(w.dock.width(), original[1])
        self.commits.assert_not_called()
        self.mutations.assert_not_called()

    def test_snap_interrupts_both_running_animations_without_holding_render_gate(self):
        w = self.window
        for sidebar in (w.left_sidebar, w.right_sidebar):
            sidebar.toggle()
            sidebar.animation.setCurrentTime(35)
        w.resize(640, 450)
        QT.processEvents()
        self.assertFalse(w.view._layout_animation_active)
        self.assertFalse(w.left_sidebar.animating or w.right_sidebar.animating)
        w.resize(1280, 800)
        QT.processEvents()
        self.assertFalse(w.left_sidebar.expanded or w.right_sidebar.expanded)

    def test_reversal_resumes_current_width_without_false_idle(self):
        w = self.window
        active = QSignalSpy(w.right_sidebar.animationActiveChanged)
        before = w.dock.width()
        w.right_sidebar.toggle()
        w.right_sidebar.animation.setCurrentTime(w.right_sidebar.animation.duration() // 2)
        QT.processEvents()
        middle = w.dock.width()
        w.right_sidebar.toggle()
        self.assertAlmostEqual(w.dock.width(), middle, delta=2)
        self.assertTrue(w.right_sidebar.animating)
        self.assertLess(w.right_sidebar.animation.duration(), 150)
        self.settle()
        self.assertAlmostEqual(w.dock.width(), before, delta=2)
        self.assertEqual([active.at(i)[0] for i in range(active.count())], [True, False])
        self.commits.assert_not_called()

    def test_both_panes_slow_down_towards_endpoint_without_overshoot(self):
        for sidebar in (self.window.left_sidebar, self.window.right_sidebar):
            sidebar.toggle()
            curve = sidebar.animation.easingCurve()
            samples = [curve.valueForProgress(i / 5) for i in range(6)]
            intervals = [b - a for a, b in zip(samples, samples[1:])]
            self.assertEqual(intervals, sorted(intervals, reverse=True))
            self.assertGreater(intervals[-1], 0)
            self.assertLess(intervals[0], .4)
            sidebar.animation.setCurrentTime(sidebar.animation.duration())
            self.assertEqual(sidebar._width(), RAIL_WIDTH)

    def test_show_panel_expands_without_discarding_tabs_or_drafts(self):
        w = self.window
        w.show_panel(1)
        w.ai_prompt.setPlainText('AI draft remains')
        w.text_edit.setPlainText('PDF draft remains')
        w.translation_history.setPlainText('Existing answer')
        session = w.reading_session
        w.right_sidebar.toggle()
        self.settle()
        self.assertEqual(w.panel.currentIndex(), 1)
        w.show_panel(0)
        self.settle()
        self.assertEqual(w.panel.currentIndex(), 0)
        self.assertTrue(w.right_sidebar.expanded)
        self.assertEqual(w.ai_prompt.toPlainText(), 'AI draft remains')
        self.assertEqual(w.text_edit.toPlainText(), 'PDF draft remains')
        self.assertEqual(w.translation_history.toPlainText(), 'Existing answer')
        self.assertIs(w.reading_session, session)
        self.commits.assert_not_called()

    def test_busy_content_stays_disabled_but_edge_controls_work(self):
        w = self.window
        w._set_workspace_enabled(False)
        self.assertFalse(w.pages.isEnabled())
        self.assertFalse(w.center.isEnabled())
        self.assertFalse(w.panel.isEnabled())
        left, right = w.left_sidebar_button, w.right_sidebar_button
        self.assertTrue(left.isEnabled())
        self.assertTrue(right.isEnabled())
        QTest.mouseClick(left, Qt.MouseButton.LeftButton)
        right.setFocus(Qt.FocusReason.TabFocusReason)
        self.assertTrue(right.hasFocus())
        focus = right.grab().toImage()
        self.assertTrue(any(focus.pixelColor(x, focus.height() // 2).red() < 150 for x in range(3)))
        QTest.keyClick(right, Qt.Key.Key_Space)
        self.settle()
        self.assertFalse(w.left_sidebar.expanded)
        self.assertFalse(w.right_sidebar.expanded)
        w._set_workspace_enabled(True)
        self.assertTrue(w.pages.isEnabled())
        self.assertTrue(w.center.isEnabled())
        self.assertTrue(w.panel.isEnabled())
        self.commits.assert_not_called()

    def test_dock_keeps_compatibility_without_floating_or_hidden_entry(self):
        w = self.window
        self.assertIsInstance(w.dock, QDockWidget)
        self.assertFalse(w.dock.features() & QDockWidget.DockWidgetFeature.DockWidgetFloatable)
        self.assertFalse(w.dock.features() & QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.assertFalse(w.dock.toggleViewAction().isEnabled())
        w.resizeDocks([w.dock], [400], Qt.Orientation.Horizontal)
        QT.processEvents()
        self.assertAlmostEqual(w.dock.width(), 400, delta=2)
        w.right_sidebar.set_expanded(False)
        self.settle()
        w.resize(1080, 700)
        w.right_sidebar.set_expanded(True)
        self.settle()
        self.assertAlmostEqual(w.dock.width(), 400, delta=2)
        self.assertFalse(w.dock.isFloating())

    def test_nonfit_inline_editor_selection_and_page_are_unchanged(self):
        w = self.window
        w.engine.new()
        page = w.engine.doc[0]
        w.center.setCurrentWidget(w.parallel_reader)
        w.view.set_page_source(page.rect, lambda scale, clip: page.get_pixmap(
            matrix=app.fitz.Matrix(scale, scale), clip=app.fitz.Rect(clip)))
        w.view.zoom(1.4)
        w.start_inline({'kind': 'newtext', 'rect': [70, 90, 250, 150], 'text': 'Draft text stays'})
        editor = w.view.inline_editor
        cursor = editor.textCursor()
        cursor.setPosition(2)
        cursor.setPosition(8, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        before = (editor.toPlainText(), tuple(w.view.inline_rect()),
                  cursor.anchor(), cursor.position(), w.view.transform().m11(), w.engine.revision, w.index)
        for _ in range(2):
            QTest.mouseClick(w.left_sidebar_button, Qt.MouseButton.LeftButton)
            QTest.mouseClick(w.right_sidebar_button, Qt.MouseButton.LeftButton)
            self.settle()
            self.assertIs(w.view.inline_editor, editor)
            current = editor.textCursor()
            self.assertEqual((editor.toPlainText(), tuple(w.view.inline_rect()),
                              current.anchor(), current.position(), w.view.transform().m11(),
                              w.engine.revision, w.index), before)
        self.commits.assert_not_called()
        self.mutations.assert_not_called()

    def test_two_animation_states_keep_render_gate_active_until_both_finish(self):
        w = self.window
        setter = getattr(w.view, 'set_layout_animation_active', None)
        self.assertIsNotNone(setter, 'The canvas animation gate must be integrated')
        with patch.object(w.view, 'set_layout_animation_active', wraps=setter) as gate:
            w.left_sidebar.toggle()
            w.right_sidebar.toggle()
            w.left_sidebar.animation.setCurrentTime(w.left_sidebar.animation.duration())
            self.assertFalse(w.left_sidebar.animating)
            self.assertTrue(w.right_sidebar.animating)
            self.assertTrue(gate.call_args.args[0])
            self.settle()
            self.assertFalse(gate.call_args.args[0])

    def test_reduced_motion_is_immediate_and_settles_an_interrupted_gate(self):
        w = self.window
        sidebar = w.right_sidebar
        w.resizeDocks([w.dock], [390], Qt.Orientation.Horizontal)
        QT.processEvents()
        expanded_width = w.dock.width()
        transitions = QSignalSpy(sidebar.animationActiveChanged)
        sidebar.set_expanded(False)
        sidebar.animation.setCurrentTime(45)
        self.assertTrue(w.view._layout_animation_active)
        with patch('sidebars.motion_enabled', return_value=False):
            sidebar.set_expanded(False)
            self.assertFalse(sidebar.animating)
            self.assertEqual(w.dock.width(), RAIL_WIDTH)
            self.assertFalse(w.view._layout_animation_active)
            sidebar.set_expanded(True)
            self.assertFalse(sidebar.animating)
            self.assertEqual(w.dock.width(), expanded_width)
            w.left_sidebar.set_expanded(False)
            self.assertFalse(w.left_sidebar.animating)
            self.assertEqual(w.left_sidebar_pane.width(), RAIL_WIDTH)
        self.assertEqual([transitions.at(i)[0] for i in range(transitions.count())], [True, False])

    def test_animation_clips_contents_with_no_per_frame_resize_or_constraints(self):
        w = self.window

        class ResizeCounter(QObject):
            count = 0

            def eventFilter(self, _target, event):
                if event.type() == QEvent.Type.Resize:
                    self.count += 1
                return False

        for sidebar in (w.left_sidebar, w.right_sidebar):
            with self.subTest(side=sidebar.pane.side):
                observer = ResizeCounter(sidebar.pane.content)
                sidebar.pane.content.installEventFilter(observer)
                with patch.object(sidebar, '_constraints', wraps=sidebar._constraints) as constraints:
                    sidebar.set_expanded(False)
                    # Step intermediate frames without racing Qt's real-time clock.
                    sidebar.animation.pause()
                    for frame in (16, 32, 64, 90, 124):
                        sidebar.animation.setCurrentTime(frame)
                        QT.processEvents()
                    self.assertEqual(constraints.call_count, 1)
                    self.assertEqual(observer.count, 0)
                    sidebar.animation.resume()
                    sidebar.animation.setCurrentTime(sidebar.animation.duration())
                    self.assertEqual(constraints.call_count, 2)
                    self.assertEqual(sidebar._width(), RAIL_WIDTH)
                sidebar.pane.content.removeEventFilter(observer)


if __name__ == '__main__':
    unittest.main()
