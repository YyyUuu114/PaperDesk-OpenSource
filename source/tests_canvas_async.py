"""Canvas regression tests: delayed rendering must not block or reset edits."""
import os
import ctypes
import faulthandler
if os.name == 'nt':
    ctypes.windll.kernel32.SetErrorMode(0x8003)
faulthandler.enable()
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
import sys
import subprocess
import time
import traceback
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canvas import PageView
from PySide6.QtCore import Qt, QTimer, QCoreApplication, QEvent, QPointF
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import pymupdf as fitz

APP = QApplication.instance() or QApplication([])


def pixels(red=255, green=255, blue=255):
    return dict(samples=bytes((red, green, blue)) * 4, width=2, height=2,
                stride=6, x=0, y=0, alpha=False)


def run_fit_resize_probe():
    """Run in a child process so a native Qt event storm has a hard timeout."""
    class MeasuredView(PageView):
        def __init__(self):
            self.resize_events = 0
            super().__init__()

        def resizeEvent(self, event):
            self.resize_events += 1
            super().resizeEvent(event)

    check = unittest.TestCase()
    view = MeasuredView()
    view.resize(1000, 600)
    view.show()
    view.set_page_source((0, 0, 960, 540),
        lambda scale, clip, done: QTimer.singleShot(1, lambda: done(pixels())),
        async_renderer=True)
    deadline = time.monotonic() + 2
    while view.page_transition_pending and time.monotonic() < deadline:
        QTest.qWait(5)
    check.assertFalse(view.page_transition_pending)
    editor = view.begin_inline((40, 100, 500, 180), 'voltage draft survives layout')
    cursor = editor.textCursor()
    cursor.setPosition(0)
    cursor.setPosition(7, QTextCursor.MoveMode.KeepAnchor)
    editor.setTextCursor(cursor)
    frame = view._inline
    commits, ticks, errors = [], [], []
    view.inlineCommit.connect(commits.append)
    heartbeat = QTimer()
    heartbeat.setInterval(5)
    heartbeat.timeout.connect(lambda: ticks.append(time.monotonic()))
    heartbeat.start()
    sequence = QTimer()
    sequence.setInterval(12)
    step = 0

    def advance():
        nonlocal step
        try:
            phase = step % 6
            if phase == 0:
                width = 993 + (step // 6) % 5
                # Alternate by one logical pixel around the scene's aspect
                # ratio, where AsNeeded scrollbar layout used to oscillate.
                height = round(width * 608 / 1020) + (step // 6) % 3 - 1
                if step == 0:
                    # Reproduced the old native event storm at this size.
                    width, height = 1200, 714
                view.resize(width, height)
                view.fit_page()
                QCoreApplication.sendEvent(view, QEvent(QEvent.Type.DevicePixelRatioChange))
                QCoreApplication.sendEvent(view.viewport(), QEvent(QEvent.Type.DevicePixelRatioChange))
            elif phase == 1:
                check.assertFalse(view.horizontalScrollBar().isVisible())
                check.assertFalse(view.verticalScrollBar().isVisible())
                visible = view.mapToScene(view.viewport().rect()).boundingRect()
                check.assertTrue(visible.contains(view.sceneRect()))
                view.zoom(2.5)
            elif phase == 2:
                # Zoom must retain scrolling; disabling bars globally is not a
                # valid cure for fit-mode layout recursion.
                check.assertGreater(view.horizontalScrollBar().maximum(), 0)
                check.assertGreater(view.verticalScrollBar().maximum(), 0)
                view.horizontalScrollBar().setValue(view.horizontalScrollBar().maximum())
                view.verticalScrollBar().setValue(view.verticalScrollBar().maximum())
                view.fit_page()
            elif phase == 3:
                check.assertTrue(view.fit_mode)
                check.assertFalse(view.horizontalScrollBar().isVisible())
                check.assertFalse(view.verticalScrollBar().isVisible())
                view.showMinimized()
            elif phase == 4:
                view.showNormal()
                view.fit_page()
            else:
                check.assertIs(view._inline, frame)
                check.assertIs(view.inline_editor, editor)
                check.assertEqual(editor.toPlainText(), 'voltage draft survives layout')
                check.assertEqual(editor.textCursor().selectedText(), 'voltage')
                check.assertFalse(commits)
            step += 1
            if step == 48:
                sequence.stop()
                QTimer.singleShot(150, APP.quit)
        except Exception:
            errors.append(traceback.format_exc())
            sequence.stop()
            APP.exit(1)

    sequence.timeout.connect(advance)
    sequence.start()
    watchdog = QTimer()
    watchdog.setSingleShot(True)
    watchdog.timeout.connect(lambda: APP.exit(2))
    watchdog.start(5000)
    status = APP.exec()
    heartbeat.stop()
    sequence.stop()
    watchdog.stop()
    check.assertEqual(status, 0, '\n'.join(errors))
    check.assertEqual(step, 48)
    check.assertGreater(len(ticks), 25)
    check.assertLess(max(b - a for a, b in zip(ticks, ticks[1:])), .3)
    check.assertLess(view.resize_events, 400)
    check.assertFalse(commits)
    view.clear_page()
    view.close()
    print(f'PASS fit/zoom/resize/minimize/DPR: {len(ticks)} heartbeats, {view.resize_events} resizes')


class AsyncCanvasTests(unittest.TestCase):
    def setUp(self):
        self.view = PageView()
        self.view.resize(900, 800)
        self.view.show()
        APP.processEvents()
        self.view.fit_mode = False
        self.requests = []
        self.busy = []
        self.finished = []
        self.errors = []
        self.view.renderBusy.connect(self.busy.append)
        self.view.renderFinished.connect(lambda: self.finished.append(True))
        self.view.renderFailed.connect(self.errors.append)

    def tearDown(self):
        if self.view is not None:
            self.view.clear_page()
            self.view.close()
            self.view.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def renderer(self, scale, clip, done):
        self.requests.append((scale, clip, done))
        return len(self.requests)  # Worker request IDs need not be cancellable.

    def open_page(self):
        self.view.set_page_source((0, 0, 300, 400), self.renderer, async_renderer=True)

    def test_delayed_render_keeps_event_loop_responsive(self):
        ticks = []
        heartbeat = QTimer()
        heartbeat.setInterval(5)
        heartbeat.timeout.connect(lambda: ticks.append(time.perf_counter()))
        heartbeat.start()
        def delayed(scale, clip, done):
            QTimer.singleShot(150, lambda: done(pixels()))
        start = time.perf_counter()
        self.view.set_page_source((0, 0, 300, 400), delayed, async_renderer=True)
        self.assertLess(time.perf_counter() - start, .1)
        self.assertEqual(self.view.render_count, 0)
        self.assertTrue(self.view.render_busy)
        QTest.qWait(220)
        heartbeat.stop()
        self.assertGreater(len(ticks), 10)
        self.assertEqual(self.view.render_count, 1)
        self.assertEqual(self.busy, [True, False])
        self.assertEqual(len(self.finished), 1)

    def test_duplicate_pending_request_is_coalesced(self):
        self.open_page()
        for _ in range(5):
            self.view.flush_render()
        self.assertEqual(len(self.requests), 1)
        self.requests[0][2](pixels())
        self.view.flush_render()
        self.assertEqual(len(self.requests), 1)

    def test_old_page_result_cannot_fill_new_page(self):
        self.open_page()
        old_done = self.requests[-1][2]
        self.view.set_page_source((0, 0, 400, 300), self.renderer, async_renderer=True)
        old_done(pixels(255, 0, 0))
        self.assertTrue(self.view._raster_item.pixmap().isNull())
        self.assertTrue(self.view.render_busy)
        self.requests[-1][2](pixels(0, 255, 0))
        self.assertEqual(self.view.render_count, 1)
        self.assertEqual(self.view._raster_item.pixmap().toImage().pixelColor(0, 0).green(), 255)

    def test_new_source_is_gray_and_blocks_editing_until_its_own_first_frame(self):
        self.open_page()
        self.requests[-1][2](pixels())
        self.view.begin_inline((20, 40, 260, 120), 'previous page draft')
        stale = self.requests[-1][2]
        self.view.set_page_source((0, 0, 300, 400), self.renderer, async_renderer=True)
        self.assertTrue(self.view.page_transition_pending)
        self.assertFalse(self.view.has_inline)
        self.assertEqual(self.view._page_item.brush(), self.view.backgroundBrush())
        self.assertTrue(self.view._raster_item.pixmap().isNull())
        self.assertIsNone(self.view.begin_inline((20, 40, 260, 120), 'too early'))
        self.assertIsNone(self.view.begin_original_selection(None))
        self.assertFalse(self.view.show_original_text_box((20, 40, 260, 120)))
        self.assertFalse(self.view.show_image_object((20, 40, 260, 120)))
        edits = []
        self.view.picked.connect(lambda *args: edits.append(args))
        self.view.region.connect(lambda *args: edits.append(args))
        self.view.strokeFinished.connect(lambda *args: edits.append(args))
        for mode in ('select', 'region', 'highlight', 'text'):
            self.view.set_interaction_mode(mode)
            start = self.view.mapFromScene(QPointF(40, 60))
            end = self.view.mapFromScene(QPointF(180, 100))
            QTest.mousePress(self.view.viewport(), Qt.MouseButton.LeftButton, pos=start)
            QTest.mouseMove(self.view.viewport(), end, 5)
            QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, pos=end)
        self.assertEqual(edits, [])
        stale(pixels(255, 0, 0))
        self.assertTrue(self.view.page_transition_pending)
        self.assertTrue(self.view._raster_item.pixmap().isNull())
        self.requests[-1][2](pixels(0, 255, 0))
        self.assertFalse(self.view.page_transition_pending)
        self.assertEqual(self.view._page_item.brush().color().name(), '#ffffff')
        self.view.set_interaction_mode('select')
        self.assertIsNotNone(self.view.begin_inline((20, 40, 260, 120), 'current page'))

    def test_failed_first_frame_remains_gray_then_retry_unlocks(self):
        self.open_page()
        self.requests[-1][2]({'error': 'fixture rendering error'})
        self.assertTrue(self.view.page_transition_pending)
        self.assertFalse(self.view.render_busy)
        self.assertEqual(self.view._page_item.brush(), self.view.backgroundBrush())
        self.view.flush_render(force=True)
        self.requests[-1][2](pixels())
        self.assertFalse(self.view.page_transition_pending)
        self.view.replace_page_renderer(self.renderer, async_renderer=True)
        self.assertFalse(self.view.page_transition_pending)
        self.assertIsNotNone(self.view.begin_inline((20, 40, 260, 120), 'same page draft'))

    def release_stroke(self, y=100):
        self.view.set_interaction_mode('highlight')
        start = self.view.mapFromScene(QPointF(40, y))
        end = self.view.mapFromScene(QPointF(180, y))
        QTest.mousePress(self.view.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(self.view.viewport(), end, 5)
        QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton, pos=end)

    def test_committed_strokes_bridge_delayed_frames_without_reusing_active_item(self):
        self.open_page()
        self.requests[-1][2](pixels())
        tokens = []
        def committed(points):
            token = self.view.claim_stroke_preview()
            tokens.append(token)
            context = ('fixture-document', len(tokens), 0)
            self.assertIsNone(self.view._stroke_item)
            self.assertTrue(self.view.commit_stroke_preview(token, context))
            self.view.replace_page_renderer(self.renderer, async_renderer=True, preview_context=context)
        self.view.strokeFinished.connect(committed)
        self.release_stroke()
        first_done = self.requests[-1][2]
        self.assertEqual(len(self.view._stroke_previews), 1)
        first_item = self.view._stroke_previews[tokens[0]]['item']
        self.release_stroke(130)
        self.assertEqual(len(self.view._stroke_previews), 2)
        self.assertIsNot(first_item, self.view._stroke_previews[tokens[1]]['item'])
        first_done(pixels(200, 200, 200))
        self.assertEqual(len(self.view._stroke_previews), 2)
        self.requests[-1][2](pixels(0, 255, 0))
        self.assertFalse(self.view._stroke_previews)
        self.assertEqual(self.view._raster_item.pixmap().toImage().pixelColor(0, 0).green(), 255)

    def test_synchronous_frame_cannot_race_stroke_confirmation(self):
        self.open_page()
        self.requests[-1][2](pixels())
        def committed(points):
            token = self.view.claim_stroke_preview()
            context = ('fixture-document', 1, 0)
            self.view.commit_stroke_preview(token, context)
            self.view.replace_page_renderer(lambda scale, clip: pixels(), preview_context=context)
            self.assertNotIn(token, self.view._stroke_previews)
        self.view.strokeFinished.connect(committed)
        self.release_stroke()
        self.assertFalse(self.view._stroke_previews)

    def test_stroke_preview_cannot_survive_unrelated_snapshot_context(self):
        self.open_page()
        self.requests[-1][2](pixels())
        def committed(points):
            token = self.view.claim_stroke_preview()
            self.view.commit_stroke_preview(token, ('fixture-document', 2, 0))
        self.view.strokeFinished.connect(committed)
        for context in (None, ('another-document', 2, 0),
                        ('fixture-document', 2, 1), ('fixture-document', 1, 0)):
            with self.subTest(context=context):
                self.release_stroke()
                self.assertTrue(self.view._stroke_previews)
                self.view.replace_page_renderer(self.renderer, async_renderer=True, preview_context=context)
                self.assertFalse(self.view._stroke_previews)
        self.release_stroke()
        self.view.discard_stroke_preview(next(iter(self.view._stroke_previews)))
        self.assertFalse(self.view._stroke_previews)

    def test_failed_or_unclaimed_stroke_and_undo_page_close_clear_preview(self):
        self.open_page()
        self.requests[-1][2](pixels())
        self.release_stroke()  # Legacy/no host must not leave display-only ink.
        self.assertFalse(self.view._stroke_previews)
        def committed(points):
            token = self.view.claim_stroke_preview()
            self.view.commit_stroke_preview(token, ('fixture-document', 1, 0))
            self.view.replace_page_renderer(self.renderer, async_renderer=True,
                                            preview_context=('fixture-document', 1, 0))
        self.view.strokeFinished.connect(committed)
        for action in ('failure', 'undo', 'page', 'close'):
            with self.subTest(action=action):
                if self.view.page_rect.isEmpty() or self.view.page_transition_pending:
                    self.open_page()
                    self.requests[-1][2](pixels())
                self.release_stroke()
                self.assertTrue(self.view._stroke_previews)
                if action == 'failure': self.requests[-1][2]({'error': 'fixture failure'})
                elif action == 'undo': self.view.clear_stroke_previews()
                elif action == 'page': self.open_page()
                else: self.view.clear_page()
                self.assertFalse(self.view._stroke_previews)

    def test_late_zoom_result_cannot_replace_newer_tile(self):
        self.open_page()
        old_done = self.requests[-1][2]
        self.view.zoom(1.2)
        self.view.flush_render()
        scale, _, done = self.requests[-1]
        done(pixels(0, 255, 0))
        old_done(pixels(255, 0, 0))
        self.assertEqual(self.view.render_count, 1)
        self.assertEqual(self.view.render_scale, scale)
        self.assertEqual(self.view._raster_item.pixmap().toImage().pixelColor(0, 0).green(), 255)

    def test_return_to_displayed_zoom_invalidates_pending_tile(self):
        self.open_page()
        self.requests[-1][2](pixels())
        scale = self.view.render_scale
        self.view.zoom(1.2)
        self.view.flush_render()
        obsolete = self.requests[-1][2]
        self.view.zoom(1 / 1.2)
        self.view.flush_render()
        obsolete(pixels(255, 0, 0))
        self.assertEqual(self.view.render_count, 1)
        self.assertEqual(self.view.render_scale, scale)
        self.assertFalse(self.view.render_busy)

    def test_resolution_refresh_preserves_draft_caret_and_overlays(self):
        self.open_page()
        self.requests[-1][2](pixels())
        editor = self.view.begin_inline((20, 40, 260, 120), 'voltage draft text')
        cursor = editor.textCursor()
        cursor.setPosition(3)
        cursor.setPosition(11, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        self.view.select_rect((30, 200, 100, 230))
        frame, raster, mark = self.view._inline, self.view._raster_item, self.view.mark
        commits = []
        self.view.inlineCommit.connect(commits.append)
        self.view.resize(1000, 850)
        self.view.zoom(1.3)
        self.view.flush_render()
        self.requests[-1][2](pixels())
        self.assertIs(self.view._inline, frame)
        self.assertIs(self.view.inline_editor, editor)
        self.assertIs(self.view._raster_item, raster)
        self.assertIs(self.view.mark, mark)
        self.assertEqual(self.view.inline_text(), 'voltage draft text')
        self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), (3, 11))
        self.assertFalse(commits)

    def test_clear_cancels_and_ignores_late_errors(self):
        cancelled = []
        def cancellable(scale, clip, done):
            self.renderer(scale, clip, done)
            return lambda: cancelled.append(True)
        self.view.set_page_source((0, 0, 300, 400), cancellable, async_renderer=True)
        done = self.requests[-1][2]
        self.view.clear_page()
        done({'error': 'obsolete worker failure'})
        self.assertEqual(cancelled, [True])
        self.assertFalse(self.errors)
        self.assertFalse(self.view.render_busy)
        self.assertEqual(self.view.render_count, 0)

    def test_current_failure_can_be_retried(self):
        self.open_page()
        self.requests[-1][2]({'error': 'worker failed'})
        self.assertEqual(self.errors, ['worker failed'])
        self.assertFalse(self.view.render_busy)
        self.view.flush_render()
        self.assertEqual(len(self.requests), 2)
        self.requests[-1][2](pixels())
        self.assertEqual(self.view.render_count, 1)

    def test_callback_after_widget_deletion_is_safe(self):
        self.open_page()
        done = self.requests[-1][2]
        self.view.close()
        self.view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.view = None
        done(pixels())

    def test_synchronous_pixmap_compatibility(self):
        doc = fitz.open()
        doc.new_page(width=300, height=400)
        self.view.set_page_source((0, 0, 300, 400),
            lambda scale, clip: doc[0].get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip))
        self.assertEqual(self.view.render_count, 1)
        self.assertFalse(self.view.render_busy)
        self.assertFalse(self.errors)
        doc.close()

    def test_same_page_renderer_replacement_preserves_bitmap_view_and_draft(self):
        self.open_page()
        self.requests[-1][2](pixels(255, 0, 0))
        self.view.zoom(4)
        self.view.horizontalScrollBar().setValue(100)
        self.view.verticalScrollBar().setValue(150)
        self.view.flush_render()
        self.requests[-1][2](pixels(255, 0, 0))
        editor = self.view.begin_inline((60, 80, 240, 140), 'voltage draft')
        cursor = editor.textCursor()
        cursor.setPosition(2)
        cursor.setPosition(6, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        transform = self.view.transform()
        scroll = (self.view.horizontalScrollBar().value(), self.view.verticalScrollBar().value())
        raster, frame = self.view._raster_item, self.view._inline
        bitmap_key = raster.pixmap().cacheKey()
        self.view.flush_render(force=True)
        obsolete = self.requests[-1][2]
        self.view.replace_page_renderer(self.renderer, async_renderer=True)
        self.assertIs(self.view._raster_item, raster)
        self.assertIs(self.view._inline, frame)
        self.assertEqual(raster.pixmap().cacheKey(), bitmap_key)
        self.assertEqual(self.view.transform(), transform)
        self.assertEqual((self.view.horizontalScrollBar().value(), self.view.verticalScrollBar().value()), scroll)
        obsolete(pixels(0, 0, 255))
        self.assertEqual(raster.pixmap().cacheKey(), bitmap_key)
        self.requests[-1][2](pixels(0, 255, 0))
        self.assertEqual(raster.pixmap().toImage().pixelColor(0, 0).green(), 255)
        self.assertEqual(editor.toPlainText(), 'voltage draft')
        self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), (2, 6))

    def test_waiting_editor_accepts_first_mouse_press_and_immediate_typing(self):
        self.open_page()
        self.requests[-1][2](pixels())
        def start(_position):
            self.view.replace_page_renderer(self.renderer, async_renderer=True)
            self.view.begin_inline((40, 60, 280, 150), 'voltage current', size=18,
                                   wait_for_render=True)
        self.view.picked.connect(start)
        point = self.view.mapFromScene(QPointF(95, 72))
        QTest.mouseClick(self.view.viewport(), Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, point)
        editor = self.view.inline_editor
        self.assertTrue(editor.preview_pending)
        self.assertGreater(editor.textCursor().position(), 0)
        self.assertFalse(editor.textCursor().hasSelection())
        QTest.keyClicks(editor, 'XYZ')
        draft = editor.toPlainText()
        self.assertIn('XYZ', draft)
        position = editor.textCursor().position()
        self.requests[-1][2](pixels())
        self.assertFalse(editor.preview_pending)
        self.assertEqual(editor.toPlainText(), draft)
        self.assertEqual(editor.textCursor().position(), position)
        self.assertTrue(editor.document().isUndoAvailable())

    def test_failed_hidden_render_restores_editor_text_and_reports_error(self):
        self.open_page()
        self.requests[-1][2](pixels())
        self.view.replace_page_renderer(self.renderer, async_renderer=True)
        editor = self.view.begin_inline((40, 60, 280, 150), 'voltage current', wait_for_render=True)
        QTest.keyClicks(editor, 'typed ')
        draft = editor.toPlainText()
        self.requests[-1][2]({'error': 'hidden raster failed'})
        self.assertFalse(editor.preview_pending)
        self.assertTrue(editor.preview_failed)
        self.assertEqual(editor.toPlainText(), draft)
        self.assertEqual(self.errors, ['hidden raster failed'])
        # Inspect an empty part of the editor: the opaque fallback surface
        # covers the old PDF while keeping the normal draft text editable.
        point = self.view.mapFromScene(QPointF(250, 130))
        def preview_color():
            image = self.view.viewport().grab().toImage()
            ratio = image.devicePixelRatio()
            return image.pixelColor(round(point.x() * ratio), round(point.y() * ratio)).name()
        self.assertEqual(preview_color(), '#fffaf0')
        self.view.flush_render()
        self.requests[-1][2](pixels())
        self.assertFalse(editor.preview_failed)
        self.assertFalse(editor.preview_pending)
        self.assertEqual(editor.toPlainText(), draft)
        self.assertEqual(preview_color(), '#ffffff')

    def test_waiting_preview_does_not_paint_duplicate_editor_glyphs(self):
        self.open_page()
        self.requests[-1][2](pixels())
        self.view.replace_page_renderer(self.renderer, async_renderer=True)
        self.view.begin_inline((40, 60, 280, 150), 'voltage current', size=18,
                               color=(0, 0, 0), wait_for_render=True)
        top_left = self.view.mapFromScene(QPointF(44, 63))
        bottom_right = self.view.mapFromScene(QPointF(275, 102))
        def dark_pixels():
            image = self.view.viewport().grab().toImage()
            ratio = image.devicePixelRatio()
            return sum(image.pixelColor(x, y).lightness() < 70
                       for y in range(round(top_left.y() * ratio), round(bottom_right.y() * ratio))
                       for x in range(round(top_left.x() * ratio), round(bottom_right.x() * ratio)))
        waiting = dark_pixels()
        self.requests[-1][2](pixels())
        ready = dark_pixels()
        self.assertGreater(ready, waiting + 80)

    def test_finish_inline_restores_original_raster_without_waiting_or_moving_view(self):
        self.open_page()
        self.requests[-1][2](pixels(255, 0, 0))
        original = self.view._raster_item.pixmap().cacheKey()
        self.view.replace_page_renderer(self.renderer, async_renderer=True)
        self.view.begin_inline((40, 60, 280, 150), 'voltage', wait_for_render=True)
        self.requests[-1][2](pixels(0, 255, 0))
        self.view.zoom(1.3)
        self.view.flush_render()
        obsolete = self.requests[-1][2]
        transform = self.view.transform()
        scroll = (self.view.horizontalScrollBar().value(), self.view.verticalScrollBar().value())
        self.view.finish_inline(restore_base=True)
        self.assertFalse(self.view.has_inline)
        self.assertEqual(self.view._raster_item.pixmap().cacheKey(), original)
        self.assertEqual(self.view.transform(), transform)
        self.assertEqual((self.view.horizontalScrollBar().value(), self.view.verticalScrollBar().value()), scroll)
        obsolete(pixels(0, 0, 255))
        self.assertEqual(self.view._raster_item.pixmap().cacheKey(), original)
        self.assertIsNone(self.view._inline_base)

    def test_real_page_change_discards_retained_bitmap_and_pending_editor(self):
        self.open_page()
        self.requests[-1][2](pixels(255, 0, 0))
        self.view.replace_page_renderer(self.renderer, async_renderer=True)
        self.view.begin_inline((40, 60, 280, 150), 'voltage', wait_for_render=True)
        obsolete = self.requests[-1][2]
        # Equal page sizes do not imply the same page/document.
        self.view.set_page_source((0, 0, 300, 400), self.renderer, async_renderer=True)
        self.assertFalse(self.view.has_inline)
        self.assertTrue(self.view._raster_item.pixmap().isNull())
        self.assertIsNone(self.view._inline_base)
        self.assertIsNone(self.view._previous_renderer_raster)
        obsolete(pixels(0, 255, 0))
        self.assertTrue(self.view._raster_item.pixmap().isNull())

    def test_close_releases_scene_wrappers_and_preview_caches(self):
        self.open_page()
        self.requests[-1][2](pixels())
        self.view.replace_page_renderer(self.renderer, async_renderer=True)
        self.view.begin_inline((40, 60, 280, 150), 'voltage', wait_for_render=True)
        obsolete = self.requests[-1][2]
        self.view.close()
        self.assertIsNone(self.view._page_item)
        self.assertIsNone(self.view._raster_item)
        self.assertIsNone(self.view._previous_renderer_raster)
        self.assertIsNone(self.view._inline_base)
        self.assertIsNone(self.view._renderer)
        self.assertFalse(self.view.has_inline)
        self.assertFalse(self.view.scene().items())
        obsolete(pixels())
        self.assertFalse(self.view.scene().items())

    def test_cancel_gesture_removes_overlays_without_committing(self):
        self.open_page()
        self.requests[-1][2](pixels())
        emitted = []
        self.view.strokeFinished.connect(lambda _value: emitted.append('stroke'))
        self.view.region.connect(lambda _value: emitted.append('region'))
        self.view.inlineCommit.connect(lambda _value: emitted.append('draft'))
        start = self.view.mapFromScene(QPointF(100, 200))
        end = self.view.mapFromScene(QPointF(160, 250))
        for mode in ('text', 'highlight'):
            self.view.mode = mode
            QTest.mousePress(self.view.viewport(), Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier, start)
            QTest.mouseMove(self.view.viewport(), end)
            self.view.cancel_gesture()
            QTest.mouseRelease(self.view.viewport(), Qt.MouseButton.LeftButton,
                               Qt.KeyboardModifier.NoModifier, end)
            self.assertIsNone(self.view.start)
            self.assertIsNone(self.view.box)
            self.assertIsNone(self.view._stroke_item)
            self.assertEqual(self.view._stroke, [])
        editor = self.view.begin_inline((40, 60, 280, 150), 'keep this draft')
        self.view.cancel_gesture()
        self.assertIs(self.view.inline_editor, editor)
        self.assertEqual(editor.toPlainText(), 'keep this draft')
        self.assertFalse(emitted)

    def test_original_selection_keyboard_uses_indivisible_pdf_glyph_offsets(self):
        from text_geometry import TextParagraph
        self.open_page()
        self.requests[-1][2](pixels())
        chars = [dict(c='fi', origin=(40, 80), bbox=(40, 65, 52, 83)),
                 dict(c='𝑥', origin=(52, 80), bbox=(52, 65, 65, 83))]
        span = dict(font='Helvetica', size=18, ascender=.8, descender=-.2,
                    flags=0, color=0, chars=chars)
        model = TextParagraph.from_block(dict(type=0, bbox=(40, 65, 65, 83),
            lines=[dict(dir=(1, 0), spans=[span])]))
        item = self.view.begin_original_selection(model)
        edits = []
        self.view.originalEditRequested.connect(edits.append)
        QTest.keyClick(self.view.viewport(), Qt.Key.Key_Right)
        self.assertEqual(item.position, 2)  # One PDF glyph contains both f/i.
        QTest.keyClick(self.view.viewport(), Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual((item.anchor, item.position), (2, 4))
        self.assertEqual(item.selection_payload()['text'], '𝑥')
        QTest.keyClicks(self.view.viewport(), 'Z')
        self.assertEqual((edits[-1]['anchor'], edits[-1]['position']), (2, 4))
        self.assertEqual(edits[-1]['text'], '𝑥')
        self.assertEqual(edits[-1]['insert_text'], 'Z')

    def test_fit_resize_stays_responsive_at_fractional_dpi(self):
        for scale in ('1.25', '1.5'):
            with self.subTest(device_scale=scale):
                result = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()), '--fit-resize-probe'],
                    env=dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_SCALE_FACTOR=scale),
                    capture_output=True, text=True, timeout=12,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    if '--fit-resize-probe' in sys.argv:
        run_fit_resize_probe()
    else:
        unittest.main(verbosity=2)
