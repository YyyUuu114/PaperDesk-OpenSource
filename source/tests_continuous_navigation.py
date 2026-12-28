"""Exercise the default reading mode with Qt events and real PDF rasters."""
from time import monotonic
from unittest.mock import patch
import pymupdf as fitz
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QStyle, QStyleOptionSlider

from tests_page_navigation import NavigationFixture, QTest


class ContinuousNavigationTests(NavigationFixture):
    def test_book_thumb_keeps_position_across_distant_mixed_rows(self):
        h = self.window
        path = self.source.with_name('mixed.pdf')
        heights = [900] * 12 + [1800] * 12
        with fitz.open() as doc:
            for height in heights:
                doc.new_page(width=540, height=height)
            doc.save(path)
        h.open_file(str(path))
        v = h.view
        bar = v.continuous.document_bar
        self.wait_for(lambda: bar.isVisible() and bar.maximum() > 0)
        self.assertIs(h.childAt(bar.mapTo(h, bar.rect().center())), bar)
        v.zoom(1.4)
        QTest.qWait(60)
        scale = v.transform().m11()
        total = sum(heights) + 16 * (len(heights) - 1) + 64
        self.assertAlmostEqual(bar.maximum() + bar.pageStep(), total * scale, delta=3)
        bar.setValue(0)
        option = QStyleOptionSlider()
        bar.initStyleOption(option)
        handle = bar.style().subControlRect(QStyle.ComplexControl.CC_ScrollBar, option,
                                            QStyle.SubControl.SC_ScrollBarSlider, bar)
        start = bar.mapTo(h, handle.center())
        QTest.mousePress(h.windowHandle(), Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(h.windowHandle(), bar.mapTo(h, bar.rect().center()))
        self.wait_for(lambda: 14 <= h.index <= 15)
        self.assertTrue(bar.isSliderDown())
        end = bar.mapTo(h, QPoint(handle.center().x(), bar.height() - 2))
        QTest.mouseMove(h.windowHandle(), end)
        QTest.mouseRelease(h.windowHandle(), Qt.MouseButton.LeftButton, pos=end)
        QTest.qWait(100)
        self.assertEqual(h.index, 23)
        self.assertEqual(bar.value(), bar.maximum())
        self.assertAlmostEqual(v.transform().m11(), scale)
        h.pages.setCurrentRow(12)
        QTest.qWait(60)
        self.assertTrue(.30 < bar.value() / bar.maximum() < .39)
        bar.setValue(0)
        QTest.qWait(60)
        self.assertEqual(h.index, 0)
        self.assertEqual(bar.value(), 0)
        self.assertFalse(h.engine.dirty)
        h.continuous_button.click()
        QTest.qWait(40)
        self.assertFalse(bar.isVisible())

    def wait_for(self, predicate):
        deadline = monotonic() + 15
        while not predicate():
            self.assertLess(monotonic(), deadline)
            QTest.qWait(20)

    def test_seam_wheel_forward_and_backward(self):
        h = self.window
        v = h.view
        nav = v.continuous
        self.assertTrue(h.continuous_button.isChecked())
        self.wait_for(lambda: 1 in nav.cache and not v.page_transition_pending)
        v.centerOn(v.page_rect.center().x(), v.page_rect.bottom() + 8)
        QTest.qWait(30)
        visible = v.mapToScene(v.viewport().rect()).boundingRect()
        self.assertTrue(visible.intersects(v.page_rect) and visible.intersects(nav.pages[1]))
        self.assertEqual(h.index, 0)
        self.wheel(-120)
        self.wait_for(lambda: h.index == 1)
        self.assertEqual(h.pages.currentRow(), 1)
        self.wheel(120)
        self.wheel(120)
        self.wait_for(lambda: h.index == 0)
        self.assertFalse(h.engine.dirty)

    def test_neighbor_click_then_drag_uses_new_page_coordinates(self):
        h = self.window
        v = h.view
        self.wait_for(lambda: 1 in v.continuous.cache and not v.page_transition_pending)
        v.centerOn(v.page_rect.center().x(), v.page_rect.bottom() + 8)
        QTest.qWait(30)
        rect = v.continuous.pages[1]
        scene_point = rect.topLeft()
        scene_point.setX(scene_point.x() + 80)
        scene_point.setY(scene_point.y() + 80)
        point = v.mapFromScene(scene_point)
        self.enterContext(patch.object(h, '_request_local_ocr_warmup'))
        self.enterContext(patch.object(h, 'start_region_ocr'))
        h.open_region_ocr()
        QTest.mouseClick(v.viewport(), Qt.MouseButton.LeftButton, pos=point)
        self.wait_for(lambda: h.index == 1 and not v.page_transition_pending)
        self.assertIsNone(v.selected_region())
        end = point + QPoint(24, 28)
        QTest.mousePress(v.viewport(), Qt.MouseButton.LeftButton, pos=point)
        QTest.mouseMove(v.viewport(), end)
        QTest.mouseRelease(v.viewport(), Qt.MouseButton.LeftButton, pos=end)
        region = v.selected_region()
        self.assertIsNotNone(region)
        self.assertAlmostEqual(region[0], 80, delta=4)
        self.assertAlmostEqual(region[1], 80, delta=4)
        QTest.keyClick(v, Qt.Key.Key_Escape)
        self.assertIsNone(v.selected_region())
        self.assertFalse(h.engine.dirty)

    def test_draft_and_mode_switch(self):
        h = self.window
        v = h.view
        self.wait_for(lambda: not v.page_transition_pending)
        h.mode('text')
        h.draw_region((40, 150, 300, 240))
        v.inline_editor.setPlainText('Pending')
        revision = h.engine.revision
        self.wheel(-120)
        v.continuous.document_bar.setValue(v.continuous.document_bar.maximum())
        QTest.qWait(40)
        h.continuous_button.click()
        self.assertTrue(v.continuous.enabled)
        self.assertEqual((h.index, v.inline_text(), h.engine.revision), (0, 'Pending', revision))
        v.finish_inline()
        h.inline_context = None
        h.selection = None
        h.continuous_button.click()
        self.assertFalse(v.continuous.enabled)
        self.assertFalse(v.continuous.pages)
        self.assertIsNone(v.continuous.worker)
        h.continuous_button.click()
        self.assertTrue(v.continuous.enabled)

    def test_native_edit_keeps_warm_neighbors_during_refresh_and_save(self):
        h, v = self.window, self.window.view
        nav = v.continuous
        h.pages.setCurrentRow(1)
        self.wait_for(lambda: all(nav.current_preview(row) is not None for row in (0, 1, 2))
                      and not v.page_transition_pending and not v.render_busy)
        keys = {row: nav.current_preview(row).cacheKey() for row in (0, 2)}
        original_page = nav.current_preview(1).cacheKey()
        revision = h.engine.revision

        h.pick((46, 57))
        QTest.keyClick(v, Qt.Key.Key_X)
        self.wait_for(lambda: v.has_inline and not v.render_busy)
        self.assertEqual(nav.current_preview(1).cacheKey(), original_page)
        self.assertFalse(v._page_preview_item.isVisible())

        with patch.object(nav, 'request_preview') as request:
            QTest.keyClick(v.inline_editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
            self.assertFalse(v.has_inline)
            self.assertGreater(h.engine.revision, revision)
            for row, key in keys.items():
                self.assertEqual(nav.current_preview(row).cacheKey(), key)
                self.assertEqual(nav._page_images[row].pixmap().cacheKey(), key)
            request.assert_not_called()

            self.assertTrue(h._save_document(str(self.source.with_name('edited.pdf'))))
            for row, key in keys.items():
                self.assertEqual(nav.current_preview(row).cacheKey(), key)
                self.assertEqual(nav._page_images[row].pixmap().cacheKey(), key)
            request.assert_not_called()

    def test_warm_page_is_already_visible_before_render_and_stays_under_partial_tile(self):
        h, v = self.window, self.window.view
        nav = v.continuous
        self.wait_for(lambda: nav.current_preview(1) is not None and not v.page_transition_pending)
        wanted = nav.current_preview(1).toImage()
        outgoing = nav.current_preview(0).cacheKey()
        main_requests = []
        actual = h.renderer.request_render

        def hold(page, scale, clip, done, priority='page', **kwargs):
            if priority == 'page':
                main_requests.append((page, scale, clip, done))
                return None
            return actual(page, scale, clip, done, priority=priority, **kwargs)

        with patch.object(h.renderer, 'request_render', side_effect=hold):
            h.pages.setCurrentRow(1)
            self.assertTrue(v.page_transition_pending)
            self.assertEqual(v._page_preview_item.pixmap().toImage(), wanted)
            self.assertEqual(nav._page_images[0].pixmap().cacheKey(), outgoing)
            v.zoom(3.0)
            v.flush_render()
            page, scale, clip, done = main_requests[-1]
            self.assertEqual(page, 1)
            self.assertLess(fitz.Rect(clip).height, h.engine.doc[page].rect.height)
            done(h.engine.doc[page].get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip))
            self.assertFalse(v.page_transition_pending)
            self.assertEqual(v._page_preview_item.pixmap().toImage(), wanted)
            self.assertEqual(v._page_preview_item.sceneBoundingRect(), v.page_rect)
            self.assertEqual(nav.current_preview(1).toImage(), wanted)

    def test_new_document_has_no_previous_document_pixels_or_late_neighbor_result(self):
        h, v = self.window, self.window.view
        nav = v.continuous
        self.wait_for(lambda: nav.current_preview(0) is not None and nav.current_preview(1) is not None)
        previous = h.engine.doc
        worker = nav.worker
        deferred = []

        def hold(page, scale, clip, done, **kwargs):
            deferred.append(done)
            return None

        with patch.object(worker, 'request_render', side_effect=hold):
            nav.request_preview(1, nav.pages[1])
        self.assertTrue(deferred)
        result = {'width': 2, 'height': 2, 'stride': 6, 'samples': b'\xff\x00\x00' * 4,
                  'alpha': False, 'x': 0, 'y': 0}
        target = self.source.with_name('another.pdf')
        with fitz.open() as doc:
            for row in range(3):
                doc.new_page(width=550, height=1000+row*100).insert_text((40, 60), f'Other {row + 1}')
            doc.save(target)
        with patch.object(worker, 'request_render', side_effect=hold):
            h.open_file(str(target))
            self.assertIsNot(h.engine.doc, previous)
            deferred[0](result)
            self.assertNotIn(1, nav.cache)
            self.assertNotIn(1, nav._page_images)
        nav.request_preview(1, nav.pages[1])
        self.wait_for(lambda: nav.current_preview(1) is not None)
        self.assertEqual(h.engine.doc[1].get_text().strip(), 'Other 2')

    def test_single_page_mode_reuses_visited_bitmap_without_neighbor_worker(self):
        h, v = self.window, self.window.view
        nav = v.continuous
        self.wait_for(lambda: nav.current_preview(0) is not None and nav.current_preview(1) is not None)
        original = nav.current_preview(0).toImage()
        h.continuous_button.click()
        self.assertFalse(nav.enabled)
        h.pages.setCurrentRow(1)
        self.wait_for(lambda: not v.page_transition_pending)
        self.assertIsNone(nav.worker)
        self.assertFalse(nav.pages)
        with patch.object(h.renderer, 'request_render', return_value=None):
            h.pages.setCurrentRow(0)
            self.assertTrue(v.page_transition_pending)
            self.assertEqual(v._page_preview_item.pixmap().toImage(), original)
            self.assertIsNone(nav.worker)

    def test_current_thumbnail_fills_uncached_neighbor_while_full_preview_waits(self):
        h, v = self.window, self.window.view
        nav = v.continuous
        self.wait_for(lambda: not v.page_transition_pending)
        h.continuous_button.click()
        h.pages.setCurrentRow(1)
        self.wait_for(lambda: h.current_page_preview(2) is not None and not v.page_transition_pending)
        self.assertIsNone(nav.current_preview(2))
        thumbnail = h.current_page_preview(2).toImage()
        with patch.object(nav, 'request_preview') as request:
            h.continuous_button.click()
            self.assertEqual(nav._page_images[2].pixmap().toImage(), thumbnail)
            self.assertIn(2, [call.args[0] for call in request.call_args_list])

    def test_exact_undo_and_redo_restore_current_and_neighbor_bitmaps_before_io(self):
        h, v = self.window, self.window.view
        nav = v.continuous
        h.pages.setCurrentRow(1)
        self.wait_for(lambda: all(nav.current_preview(row) is not None for row in (0, 1, 2))
                      and not v.render_busy)
        original = h.engine.visual_revision
        before = nav.current_preview(1).toImage()
        neighbors = {row: nav.current_preview(row).cacheKey() for row in (0, 2)}
        self.assertTrue(h.edit(lambda: h.engine.add_note(1, (130, 300), 'undo marker'),
                               preserve_view=True, annotation_only=True))
        self.wait_for(lambda: nav.current_preview(1) is not None and not v.render_busy)
        changed = h.engine.visual_revision
        after = nav.current_preview(1).toImage()
        self.assertNotEqual(before, after)
        self.assertNotEqual(original, changed)

        with patch.object(nav, 'request_preview') as neighbor_work, \
                patch.object(h.renderer, 'request_render', return_value=None):
            for command, token, image in ((h.undo_action, original, before), (h.redo_action, changed, after)):
                generation = h.engine.revision
                command()
                self.assertGreater(h.engine.revision, generation)
                self.assertEqual(h.engine.visual_revision, token)
                self.assertTrue(v.page_transition_pending)
                self.assertEqual(v._page_preview_item.pixmap().toImage(), image)
                self.assertEqual({row: nav._page_images[row].pixmap().cacheKey()
                                  for row in (0, 2)}, neighbors)
            neighbor_work.assert_not_called()
