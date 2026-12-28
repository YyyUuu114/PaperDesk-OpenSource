"""Parallel reading view tests use a real PDF and the original Qt canvas."""
from __future__ import annotations

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QAbstractAnimation, QEvent, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QAccessible, QIcon, QImage, QTransform, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QListWidget, QWidget

from canvas import PageView
from parallel_reader import ParallelReader
from parallel_segments import extract_page_segments
from parallel_workspace import ParallelWorkspace
from text_geometry import PageTextGeometry


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)


class ParallelReaderTests(unittest.TestCase):
    def setUp(self):
        self.pdf = fitz.open()
        for index in range(2):
            page = self.pdf.new_page(width=400, height=1200)
            page.draw_rect((5, 190, 300, 220), fill=(0.2, 0.6, 0.8))
            page.insert_text((20, 60), f'Page {index + 1} first paragraph.', fontsize=16)
            page.insert_text((20, 130), 'Second paragraph.', fontsize=16)
            page.insert_text((20, 850), 'Third paragraph farther down.', fontsize=16)
        self.maps = [extract_page_segments(page) for page in self.pdf]
        self.source = PageView()
        self.source.page_rect = QRectF(0, 0, 400, 1200)
        self.source.scene().setSceneRect(self.source.page_rect.adjusted(-20, -20, 20, 20))
        self.reader = ParallelReader(self.source, page_count=lambda: len(self.pdf))
        self.reader.resize(940, 545)
        self.reader.show()
        self.reader.show_panel()
        self.reader.set_page(0, self.maps[0])
        self.render(0)
        APP.processEvents()

    def tearDown(self):
        self.reader.hide_panel()
        self.reader.close()
        self.reader.deleteLater()
        APP.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.pdf.close()

    def render(self, index, **options):
        image = QImage.fromData(self.pdf[index].get_pixmap(alpha=False).tobytes('png'))
        self.assertTrue(self.reader.set_render(index, image, (400, 1200), **options))
        self.reader.set_state(index, 'done')
        return image

    def test_cold_paged_flip_preserves_old_pixels_without_page_actions(self):
        reader, view = self.reader, self.reader.right_view
        rendered = view.image.pixmap().cacheKey()
        target = self.maps[1].segments[0]['id']
        requests, edits = [], []
        reader.neighborPreviewRequested.connect(requests.append)
        reader.highlightRequested.connect(lambda *_: edits.append('highlight'))
        reader.strokeRequested.connect(lambda *_: edits.append('stroke'))
        reader.set_page(1, self.maps[1])
        APP.processEvents()
        self.assertEqual(requests, [1])
        self.assertEqual((view.page_index, view.displayed_page), (1, 0))
        self.assertFalse(view.has_current_image)
        self.assertEqual(reader.counter.text(), '前往第2页')
        self.assertFalse(reader.highlight_button.isEnabled())
        self.assertFalse(reader.region_button.isEnabled())
        self.assertFalse(reader.pen_button.isEnabled())
        self.assertEqual(view.image.pixmap().cacheKey(), rendered)
        bars = (self.source.verticalScrollBar(), view.verticalScrollBar())
        before_scroll = tuple(bar.value() for bar in bars)
        point = view.viewport().rect().center()
        event = QWheelEvent(QPointF(point), QPointF(view.viewport().mapToGlobal(point)), QPoint(), QPoint(0, -120),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                            Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(view.viewport(), event)
        self.assertEqual(tuple(bar.value() for bar in bars), before_scroll)
        p = view.mapFromScene(QPointF(30, 58))
        reader.region_button.setChecked(True)
        QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=p)
        QTest.mouseMove(view.viewport(), p + QPoint(20, 15))
        QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=p + QPoint(20, 15))
        self.assertIsNone(reader._region)
        reader.region_button.setChecked(False)
        reader._select_right(QPointF(30, 58), QPointF(30, 58))
        reader._request_highlight()
        reader._request_stroke([(20, 40), (30, 50)])
        self.assertFalse(reader._selected)
        self.assertEqual(edits, [])
        self.assertFalse(reader.set_current_preview(1, (400, 1200)))
        thumb = QImage(40, 120, QImage.Format.Format_RGB32)
        thumb.fill(Qt.GlobalColor.green)
        self.assertFalse(reader.set_current_preview(0, (400, 1200), thumb))
        self.assertTrue(reader.set_current_preview(1, (400, 1200), thumb))
        self.assertTrue(view.has_current_image)
        self.assertEqual(reader.counter.text(), '2 / 2')
        self.assertTrue(reader.region_button.isEnabled() and reader.pen_button.isEnabled())
        reader.set_translations(1, {target: '译文'})
        self.assertEqual(view.image.pixmap().toImage().pixelColor(0, 0), Qt.GlobalColor.green)
        self.render(1)
        self.assertFalse(reader.set_current_preview(1, (400, 1200), thumb))
        self.assertNotEqual(view.image.pixmap().toImage().pixelColor(0, 0), Qt.GlobalColor.green)

    def test_continuous_cold_promotion_and_reset_use_gray_instead_of_white(self):
        reader, view = self.reader, self.reader.right_view
        reader.neighborPreviewRequested.connect(lambda index: reader.set_current_preview(index, (400, 1200))
            if index == reader.right_page else reader.set_neighbor_preview(index, (400, 1200)))
        reader.set_continuous(True)
        self.assertEqual(view.neighbor_items[0].brush().color().name(), '#e0e5ed')
        reader.set_page(1, self.maps[1])
        self.assertEqual(view.displayed_page, 0)
        reader.set_page(0, self.maps[0])
        self.assertTrue(view.has_current_image)
        reader.hide_panel()
        self.assertTrue(view.image.pixmap().isNull())
        reader.show_panel()
        reader.set_page(0, self.maps[0])
        self.assertIsNone(view.displayed_page)
        self.assertEqual(reader.counter.text(), '前往第1页')
        self.assertEqual(view.paper.brush().color().name(), '#e0e5ed')

    def test_layout_decode_supersession_and_document_switch_keep_pixels_isolated(self):
        reader, view = self.reader, self.reader.right_view
        root = Path(__file__).resolve().parents[1] / '.build/qa/parallel_reader/parallel'
        root.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=root) as temp, fitz.open() as replacement:
            replacement.new_page(width=400, height=1200)
            host = QWidget()
            host.engine = SimpleNamespace(doc=self.pdf, revision=3, source_path=None, HISTORY_LIMIT=16, page_count=2)
            nav = SimpleNamespace(enabled=False, source=None, cache={})
            host.view = SimpleNamespace(continuous=nav)
            host.current_page_preview = lambda _: None
            host._render_files = SimpleNamespace(name=temp)
            host._render_source = ('test.pdf', '', id(self.pdf), 3)
            host.pages = QListWidget(host)
            sidebar = SimpleNamespace(expanded=False, set_expanded=lambda _: None)
            host.left_sidebar = host.right_sidebar = sidebar
            host.parallel_button = SimpleNamespace(setChecked=lambda _: None)
            host.index = 0
            workspace = ParallelWorkspace(host, reader)
            workspace.document, workspace.revision = self.pdf, 3
            workspace.previous_continuous, workspace.sidebars = False, (False, False)
            visible = view.image.pixmap().cacheKey()
            translated = {}
            callbacks = []
            incoming = QImage(40, 120, QImage.Format.Format_RGB32)
            incoming.fill(Qt.GlobalColor.yellow)
            decoded = (incoming, (400, 1200), {}, [])

            def enqueue(index, key, callback):
                callbacks.append(callback)
                return True

            with (patch.object(workspace.cache, 'get_async', side_effect=enqueue),
                  patch.object(workspace.translation, 'translations', side_effect=lambda _: translated.copy()),
                  patch.object(workspace.translation, 'start'), patch.object(workspace.translation, 'cancel'),
                  patch.object(workspace.translation, 'prioritize')):
                workspace.compose()
                translated['id'] = '本页新排版'
                workspace.changed(0)
                callbacks[0](decoded)
                self.assertEqual(view.image.pixmap().cacheKey(), visible)
                workspace.compose()
                callbacks[1](decoded)
                self.assertEqual(view.image.pixmap().toImage().pixelColor(0, 0), Qt.GlobalColor.yellow)
                translated['id'] = '另一次排版'
                workspace.changed(0)
                workspace.compose()
                host.engine.revision = workspace.revision = 4
                stale = QImage(incoming)
                stale.fill(Qt.GlobalColor.red)
                callbacks[2]((stale, (400, 1200), {}, []))
                self.assertEqual(view.image.pixmap().toImage().pixelColor(0, 0), Qt.GlobalColor.yellow)
                workspace.cancel_layout()
                workspace.layout_key = None
                host._render_source = ('test.pdf', '', id(self.pdf), 4)
                workspace.compose()
                workspace.close()
                host.engine.doc, host.engine.revision, host.engine.page_count = replacement, 5, 1
                host._render_source = ('replacement.pdf', '', id(replacement), 5)
                workspace.start('page')
                callbacks[3](decoded)
                self.assertTrue(view.image.pixmap().isNull())
                self.assertFalse(view.has_current_image)
                workspace.close()
            host.deleteLater()

    def test_splitter_moves_preserving_original_canvas_and_pixels(self):
        self.assertIs(self.reader.splitter.widget(0), self.source)
        handle = self.reader.splitter.handle(1)
        before = self.reader.splitter.sizes()
        point = QPoint(handle.rect().center().x(), 8)
        self.assertIsNone(handle.childAt(point))
        QTest.mousePress(handle, Qt.MouseButton.LeftButton, pos=point)
        QTest.mouseMove(handle, point + QPoint(-55, 0), 20)
        QTest.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=point + QPoint(-55, 0))
        self.assertLess(self.reader.splitter.sizes()[0], before[0])
        self.assertTrue(self.reader.sync_button.isChecked())
        image = self.reader.right_view.image.pixmap().toImage()
        self.assertEqual(image.pixelColor(200, 202).getRgb()[:3], (51, 153, 204))
        self.reader.hide_panel()
        self.assertFalse(self.reader.panel_open)
        self.assertIs(self.reader.splitter.widget(0), self.source)
        self.assertIsNone(self.reader.right_page)

    def test_scroll_sync_is_bidirectional_and_can_be_disabled(self):
        source, right = self.source, self.reader.right_view
        source.fit_mode = False
        source.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        source.setTransform(QTransform.fromScale(1., 1.))
        source.renderFinished.emit()
        def y(view):
            return view.mapToScene(view.viewport().rect().center()).y()
        source.centerOn(200, 630)
        self.assertAlmostEqual(y(source), y(right), delta=4)
        right.centerOn(200, 800)
        self.assertAlmostEqual(y(source), y(right), delta=4)
        QTest.mouseClick(self.reader.sync_button, Qt.MouseButton.LeftButton)
        before = y(source)
        right.centerOn(200, 400)
        self.assertEqual(y(source), before)
        QTest.mouseClick(self.reader.sync_button, Qt.MouseButton.LeftButton)
        self.assertAlmostEqual(y(source), y(right), delta=4)

    def test_unlocked_navigation_is_independent_and_linked_requests_source_page(self):
        requests, source_requests = [], []
        self.reader.rightPageRequested.connect(requests.append)
        self.reader.sourcePageRequested.connect(source_requests.append)
        self.reader.rightPageRequested.connect(lambda index: self.reader.set_right_page(index, self.maps[index]))
        QTest.mouseClick(self.reader.sync_button, Qt.MouseButton.LeftButton)
        QTest.mouseClick(self.reader.next, Qt.MouseButton.LeftButton)
        self.assertEqual((requests, source_requests), ([1], []))
        self.assertEqual(self.reader.right_page, 1)
        self.reader.set_page(0, self.maps[0])
        self.assertEqual(self.reader.right_page, 1)
        QTest.mouseClick(self.reader.sync_button, Qt.MouseButton.LeftButton)
        self.assertEqual(self.reader.right_page, 0)
        QTest.mouseClick(self.reader.next, Qt.MouseButton.LeftButton)
        self.assertEqual((requests, source_requests), ([1, 0, 1], [1]))
        self.assertFalse(self.reader.next.isEnabled())
        self.assertFalse(self.reader.set_render(0, QImage(), (400, 1200)))

    def test_splitter_lock_exposes_both_states_at_device_scale(self):
        button = self.reader.sync_button
        handle = self.reader.splitter.handle(1)
        accessible = QAccessible.queryAccessibleInterface(button)
        scale = button.devicePixelRatioF()
        initial_size = button.size()
        self.assertIs(button.parentWidget(), handle)
        self.assertIs(handle.childAt(button.geometry().center()), button)
        self.assertEqual(button.text(), '')
        self.assertEqual(accessible.text(QAccessible.Text.Name), '同步滚动')

        def check_state(locked, tooltip):
            self.assertEqual(button.isChecked(), locked)
            self.assertTrue(accessible.state().checkable)
            self.assertEqual(accessible.state().checked, locked)
            self.assertEqual(button.toolTip(), tooltip)
            self.assertEqual(button.size(), initial_size)
            state = QIcon.State.On if locked else QIcon.State.Off
            pixmap = button.icon().pixmap(button.iconSize(), scale, QIcon.Mode.Normal, state)
            self.assertAlmostEqual(pixmap.devicePixelRatio(), scale)
            icon = pixmap.toImage()
            self.assertEqual(icon.width(), round(button.iconSize().width() * scale))
            body = icon.pixelColor(round(icon.width() * 8 / 24), round(icon.height() * 15 / 24))
            shackle = icon.pixelColor(round(icon.width() * 7 / 24), round(icon.height() * 9 / 24))
            self.assertEqual(body.alpha() > 0, locked)
            self.assertEqual(shackle.alpha() > 127, locked)

        check_state(True, '同步滚动（已开启）')
        self.reader.close_button.setFocus()
        for _ in range(16):
            focus = APP.focusWidget()
            if focus is button:
                break
            QTest.keyClick(focus, Qt.Key.Key_Tab)
        self.assertTrue(button.hasFocus())
        QTest.keyClick(button, Qt.Key.Key_Space)
        check_state(False, '同步滚动（已关闭）')
        QTest.keyClick(button, Qt.Key.Key_Space)
        check_state(True, '同步滚动（已开启）')

    def test_lock_animates_in_place_and_reverses_without_delaying_scroll_state(self):
        button = self.reader.sync_button
        button.setFocus(Qt.FocusReason.TabFocusReason)
        geometry = button.geometry()
        locked = button.grab().toImage()
        with patch('parallel_reader.motion_enabled', return_value=True):
            QTest.keyClick(button, Qt.Key.Key_Space)
            self.assertFalse(button.isChecked())
            self.assertEqual(button.toolTip(), '同步滚动（已关闭）')
            self.assertEqual(button.transition.state(), QAbstractAnimation.State.Running)
            button.transition.setCurrentTime(38)
            position = button._closed_fraction
            self.assertGreater(position, 0)
            self.assertLess(position, 1)
            self.assertNotEqual(button.grab().toImage(), locked)
            self.assertEqual(button.geometry(), geometry)
            QTest.keyClick(button, Qt.Key.Key_Space)
            self.assertTrue(button.isChecked())
            self.assertAlmostEqual(button.transition.startValue(), position)
            self.reader.hide_panel()
            self.assertEqual(button.transition.state(), QAbstractAnimation.State.Stopped)
            self.assertEqual(button._closed_fraction, 1.0)
        self.reader.show_panel()
        with patch('parallel_reader.motion_enabled', return_value=False):
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.assertFalse(button.isChecked())
        self.assertEqual(button.transition.state(), QAbstractAnimation.State.Stopped)
        self.assertEqual(button._closed_fraction, 0.0)

    def test_splitter_lock_fits_narrow_pane_and_hides_with_translation(self):
        reader = self.reader
        button = reader.sync_button
        reader.resize(450, 310)
        APP.processEvents()
        self.assertEqual(reader.width(), 450)
        handle = reader.splitter.handle(1)
        self.assertTrue(handle.rect().contains(button.geometry()))
        self.assertLessEqual(abs(handle.rect().center().y() - button.geometry().center().y()), 1)
        before = reader.splitter.sizes()
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.assertEqual(reader.splitter.sizes(), before)
        reader.closeRequested.connect(reader.hide_panel)
        QTest.mouseClick(reader.close_button, Qt.MouseButton.LeftButton)
        self.assertFalse(button.isVisible())
        APP.processEvents()
        self.assertFalse(handle.isVisible())
        reader.show_panel()
        APP.processEvents()
        self.assertTrue(button.isVisible())
        self.assertFalse(button.isChecked())
        self.assertEqual(button.toolTip(), '同步滚动（已关闭）')

    def test_continuous_reader_displays_two_pages_and_promotes_neighbor(self):
        requests, page_changes, source_changes = [], [], []
        reader, view = self.reader, self.reader.right_view
        preview = QImage.fromData(self.pdf[1].get_pixmap(alpha=False).tobytes('png'))
        def neighbor(index):
            requests.append(index)
            reader.set_neighbor_preview(index, (400, 1200), preview)
        def promote(index):
            page_changes.append(index)
            reader.set_right_page(index, self.maps[index])
        reader.neighborPreviewRequested.connect(neighbor)
        reader.rightPageRequested.connect(promote)
        reader.sourcePageRequested.connect(source_changes.append)

        self.assertEqual(requests, [])
        self.assertFalse(view.continuous)
        reader.set_continuous(True)
        self.assertEqual(requests, [1])
        self.assertEqual(page_changes, [])
        reader.sync_button.setChecked(False)
        view.centerOn(200, 1110)
        APP.processEvents()
        visible = view.mapToScene(view.viewport().rect()).boundingRect()
        self.assertTrue(visible.intersects(view.page_rect))
        self.assertTrue(visible.intersects(view.neighbor_rects[1]))
        p = view.viewport().rect().center()
        scroll = QWheelEvent(QPointF(p), QPointF(view.viewport().mapToGlobal(p)), QPoint(), QPoint(0, -480),
                             Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase,
                             False)
        QApplication.sendEvent(view.viewport(), scroll)
        APP.processEvents()
        self.assertEqual(page_changes, [1])
        self.assertEqual(source_changes, [])
        self.assertEqual(reader.right_page, 1)
        self.assertEqual(view.image.pixmap().toImage().pixelColor(200, 202), preview.pixelColor(200, 202))
        self.assertFalse(view.page_rect.isEmpty())
        self.assertEqual(set(view.neighbor_rects), {0})
        reader.set_continuous(False)
        self.assertEqual(view.neighbor_rects, {})
        self.assertFalse(reader.set_neighbor_preview(0, (400, 1200), preview))

    def test_cold_neighbor_waits_for_own_pixels_and_retains_layout(self):
        reader, view = self.reader, self.reader.right_view
        promoted = []
        reader.neighborPreviewRequested.connect(lambda index: reader.set_neighbor_preview(index, (400, 1200)))
        reader.rightPageRequested.connect(promoted.append)
        reader.rightPageRequested.connect(lambda index: reader.set_right_page(index, self.maps[index]))
        reader.set_continuous(True)
        view.centerOn(view.neighbor_rects[1].center())
        APP.processEvents()
        self.assertEqual(promoted, [])
        self.assertFalse(view.image.pixmap().isNull())
        preview = QImage.fromData(self.pdf[1].get_pixmap(alpha=False).tobytes('png'))
        reader.set_neighbor_preview(1, (400, 1200), preview)
        APP.processEvents()
        self.assertEqual(promoted, [1])
        self.assertEqual(reader.right_page, 1)
        self.assertFalse(view.image.pixmap().isNull())
        self.assertFalse(reader.set_current_preview(0, (400, 1200), preview))

    def test_source_driven_cold_page_requests_current_local_preview(self):
        reader, view = self.reader, self.reader.right_view
        requests = []
        def respond(index):
            requests.append(index)
            if index != reader.right_page:
                reader.set_neighbor_preview(index, (400, 1200))
            else:
                page = self.pdf[index]
                image = QImage.fromData(page.get_pixmap(alpha=False).tobytes('png'))
                self.assertTrue(reader.set_current_preview(index, (400, 1200), image))
        reader.neighborPreviewRequested.connect(respond)
        reader.set_continuous(True)
        reader.set_page(1, self.maps[1])
        self.assertEqual(requests, [1, 1])
        self.assertEqual(reader.right_page, 1)
        self.assertEqual(set(view.neighbor_rects), {0})
        self.assertFalse(view.image.pixmap().isNull())
        self.assertTrue(reader._render_pending)
        self.render(1)
        self.assertFalse(reader.set_current_preview(1, (400, 1200)))

    def test_short_adjacent_page_is_reachable_in_linked_continuous_mode(self):
        reader, view = self.reader, self.reader.right_view
        requested, source_changes = [], []
        image = QImage(300, 92, QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.white)
        reader.neighborPreviewRequested.connect(
            lambda index: reader.set_neighbor_preview(index, (300, 92), image))
        reader.sourcePageRequested.connect(source_changes.append)
        reader.rightPageRequested.connect(requested.append)
        reader.rightPageRequested.connect(lambda index: reader.set_right_page(index, self.maps[index]))
        reader.set_continuous(True)
        view.centerOn(view.neighbor_rects[1].center())
        APP.processEvents()
        self.assertEqual(requested, [1])
        self.assertEqual(source_changes, [1])
        self.assertEqual(reader.right_page, 1)
        self.assertEqual((view.page_rect.width(), view.page_rect.height()), (300, 92))

    def test_source_and_translated_selection_use_segment_ids_and_geometry(self):
        right = self.reader.right_view
        first, second, _ = self.maps[0].segments
        target = (230, 62, 370, 80)
        self.render(0, boxes={first['id']: target}, rendered_ids=(first['id'],))
        self.reader.set_translations(0, {first['id']: '第一段', second['id']: '未落版的译文'})
        actions = []
        self.reader.highlightRequested.connect(lambda page, ids: actions.append((page, ids)))
        click = lambda x, y: QTest.mouseClick(right.viewport(), Qt.MouseButton.LeftButton,
                                               pos=right.mapFromScene(QPointF(x, y)))
        click(250, 72)
        self.assertFalse(right.mark.path().isEmpty())
        self.assertFalse(self.reader._source_mark.path().isEmpty())
        QTest.keyClick(right, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(APP.clipboard().text(), '第一段')
        QTest.mouseClick(self.reader.highlight_button, Qt.MouseButton.LeftButton)
        self.assertEqual(actions, [(0, (first['id'],))])
        click(32, 122)
        QTest.keyClick(right, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(APP.clipboard().text(), second['text'])
        geometry = PageTextGeometry.from_page(self.pdf[0])
        paragraph = geometry.paragraphs[0]
        item = self.source.begin_original_selection(paragraph, geometry)
        item.set_selection(0, 4)
        self.assertEqual(self.reader._selected, (first['id'],))
        self.assertAlmostEqual(right.mark.path().boundingRect().left(), target[0])
        QTest.keyClick(right, Qt.Key.Key_Escape)
        self.assertTrue(right.mark.path().isEmpty())

    def test_region_drag_matches_on_both_sides_of_a_scan_and_clears(self):
        scanned = self.pdf.new_page(width=400, height=1200)
        photo = fitz.Pixmap(fitz.csRGB, (0, 0, 16, 16), False)
        photo.clear_with(165)
        scanned.insert_image(scanned.rect, pixmap=photo)
        self.reader.set_page(2, extract_page_segments(scanned))
        self.render(2, rendered_ids=())
        revision = self.pdf.tobytes(no_new_id=True)
        edits = []
        self.reader.highlightRequested.connect(lambda *_: edits.append('highlight'))
        self.reader.strokeRequested.connect(lambda *_: edits.append('stroke'))
        self.source.picked.connect(lambda *_: edits.append('picked'))
        self.reader.region_button.setChecked(True)
        views = (self.source, self.reader.right_view)
        for side, view in enumerate(views):
            y = 170 + 65 * side
            a = view.mapFromScene(QPointF(32, y))
            b = view.mapFromScene(QPointF(250, y + 115))
            QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=a)
            QTest.mouseMove(view.viewport(), b, 15)
            QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=b)
            source, translated = (self.reader._region_marks[pane] for pane in views)
            self.assertTrue(source.isVisible() and translated.isVisible())
            self.assertEqual(source.rect(), translated.rect())
            self.assertAlmostEqual(source.rect().top(), y, delta=3)
        QTest.keyClick(self.source, Qt.Key.Key_Escape)
        self.assertFalse(self.reader.region_button.isChecked())
        self.assertFalse(source.isVisible() or translated.isVisible())
        self.assertEqual(edits, [])
        self.assertEqual(self.pdf.tobytes(no_new_id=True), revision)

    def test_unplaced_segment_exposes_complete_translation_after_selection(self):
        right = self.reader.right_view
        first = self.maps[0].segments[0]
        translation = '这一段译文空间不足。' * 40
        self.reader.set_translations(0, {first['id']: translation})
        self.reader.set_state(0, 'done')
        self.assertEqual(self.reader.status.text(), '正在排版…')
        self.render(0, rendered_ids=())
        self.assertFalse(self.reader.fallback.isVisible())
        bbox = first['display_rect']
        center = QPointF((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
        QTest.mouseClick(right.viewport(), Qt.MouseButton.LeftButton, pos=right.mapFromScene(center))
        self.assertTrue(self.reader.fallback.isVisible())
        self.assertEqual(self.reader.fallback_text.toPlainText(), translation)
        self.reader._hide_fallback()
        self.assertFalse(self.reader.fallback.isVisible())
        self.render(0, rendered_ids=(first['id'],))
        self.assertFalse(self.reader.fallback.isVisible())
        self.assertFalse(self.reader.status.isVisible())

    def test_scan_gets_ocr_hint_while_formula_page_preserves_layout(self):
        scanned = self.pdf.new_page(width=400, height=1200)
        picture = fitz.Pixmap(fitz.csRGB, (0, 0, 16, 16), False)
        picture.clear_with(122)
        scanned.insert_image(scanned.rect, pixmap=picture)
        page_map = extract_page_segments(scanned)
        self.reader.set_right_page(2, page_map)
        self.render(2, rendered_ids=())
        self.assertIn('OCR', self.reader.status.text())
        formula = self.pdf.new_page(width=400, height=1200)
        formula.insert_text((24, 70), 'm', fontname='symb', fontsize=16)
        self.reader.set_right_page(3, extract_page_segments(formula))
        self.render(3, rendered_ids=())
        self.assertEqual(self.reader.status.text(), '本页保留原版式。')

    def test_stroke_retry_and_close_dispatch_from_right_pane(self):
        right = self.reader.right_view
        strokes, retries, closes = [], [], []
        self.reader.strokeRequested.connect(lambda page, points: strokes.append((page, points)))
        self.reader.retryRequested.connect(retries.append)
        self.reader.closeRequested.connect(lambda: closes.append(True))
        self.reader.set_state(0, 'error', '请求失败')
        self.assertEqual(self.reader.status.text(), '请求失败')
        QTest.mouseClick(self.reader.retry_button, Qt.MouseButton.LeftButton)
        QTest.mouseClick(self.reader.pen_button, Qt.MouseButton.LeftButton)
        start = right.mapFromScene(QPointF(45, 140))
        end = right.mapFromScene(QPointF(122, 147))
        QTest.mousePress(right.viewport(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(right.viewport(), end, 15)
        QTest.mouseRelease(right.viewport(), Qt.MouseButton.LeftButton, pos=end)
        self.assertEqual(retries, [0])
        self.assertEqual(len(strokes), 1)
        self.assertEqual(strokes[0][0], 0)
        self.assertAlmostEqual(strokes[0][1][0][0], 45, delta=2)
        self.assertAlmostEqual(strokes[0][1][-1][0], 122, delta=2)
        self.assertTrue(right.stroke.path().isEmpty())
        QTest.mouseClick(self.reader.close_button, Qt.MouseButton.LeftButton)
        self.assertEqual(closes, [True])


if __name__ == '__main__':
    unittest.main()
