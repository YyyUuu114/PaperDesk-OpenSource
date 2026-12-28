"""Geometry, selection and raster identity checks for mixed page orientations."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QListWidgetItem

from page_thumbnails import PAGE_SIZE_ROLE, PageList


APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)


class PageThumbnailTests(unittest.TestCase):
    def setUp(self):
        self.pages = PageList()
        self.pages.resize(230,800)
        self.pages.show()
        for row, (width,height) in enumerate(((1600,900),(595,842),(842,595),(900,1600))):
            item = QListWidgetItem(('Section title\n' if row==2 else '')+f'{row+1:02d}')
            item.setData(Qt.ItemDataRole.UserRole,row)
            self.pages.addItem(item)
            self.pages.set_page_size(item,width,height)
        self.pump()

    def tearDown(self):
        self.pages.close()
        self.pages.deleteLater()
        self.pump()

    @staticmethod
    def pump():
        APP.processEvents()
        QTest.qWait(25)
        APP.processEvents()

    def test_mixed_rows_use_same_image_width_and_true_rotated_aspect(self):
        sizes = [self.pages.thumbnail_size(row) for row in range(4)]
        self.assertEqual(len({size.width() for size in sizes}),1)
        for row,size in enumerate(sizes):
            width,height = self.pages.item(row).data(PAGE_SIZE_ROLE)
            self.assertAlmostEqual(size.height()/size.width(),height/width,delta=1/size.width())
            rect = self.pages.visualItemRect(self.pages.item(row))
            self.assertGreater(rect.height(),size.height())
        self.assertLess(self.pages.visualItemRect(self.pages.item(0)).height(),
                        self.pages.visualItemRect(self.pages.item(1)).height())
        before = self.pages.visualItemRect(self.pages.item(1)).height()
        self.pages.set_page_size(1,842,595)
        self.pump()
        self.assertLess(self.pages.visualItemRect(self.pages.item(1)).height(),before)

    def test_resize_reflows_without_replacing_icons_or_page_identity(self):
        pm = QPixmap(240,320)
        pm.fill(QColor('#4d72b8'))
        pm.setDevicePixelRatio(2.)
        item = self.pages.item(1)
        item.setIcon(QIcon(pm))
        key = item.icon().cacheKey()
        old_size = self.pages.thumbnail_size(1)
        self.pages.resize(180,800)
        self.pump()
        self.assertLess(self.pages.thumbnail_size(1).width(),old_size.width())
        self.assertEqual(item.icon().cacheKey(),key)
        self.assertEqual(item.data(Qt.ItemDataRole.UserRole),1)
        for dpr in (1.,1.25,1.5,2.):
            expected_width = self.pages.thumbnail_size(1).width()*dpr
            self.assertAlmostEqual(self.pages.thumbnail_scale(1,dpr)*595,expected_width)
            self.assertEqual(self.pages.thumbnail_key(1,dpr)[-1],dpr)

    def test_ctrl_selection_and_reorder_preserve_aspect_metadata(self):
        first = self.pages.visualItemRect(self.pages.item(0)).center()
        second = self.pages.visualItemRect(self.pages.item(1)).center()
        QTest.mouseClick(self.pages.viewport(),Qt.MouseButton.LeftButton,pos=first)
        QTest.mouseClick(self.pages.viewport(),Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.ControlModifier,pos=second)
        self.assertEqual({item.data(Qt.ItemDataRole.UserRole) for item in self.pages.selectedItems()},{0,1})
        moved = self.pages.takeItem(0)
        dimensions = moved.data(PAGE_SIZE_ROLE)
        self.pages.insertItem(2,moved)
        self.pump()
        self.assertIs(self.pages.item(2),moved)
        self.assertEqual(self.pages.item(2).data(PAGE_SIZE_ROLE),dimensions)
        self.assertEqual([self.pages.item(i).data(Qt.ItemDataRole.UserRole) for i in range(4)],[1,2,0,3])

    def test_selection_fill_and_keyboard_focus_are_distinct(self):
        self.pages.setCurrentRow(0)
        self.pages.clearFocus()
        self.pump()
        first = self.pages.visualItemRect(self.pages.item(0))
        second = self.pages.visualItemRect(self.pages.item(1))

        def color(image, row, offset=10):
            dpr = image.devicePixelRatio()
            return image.pixelColor(round((row.left() + offset) * dpr), round((row.top() + 25) * dpr))

        image = self.pages.viewport().grab().toImage()
        self.assertEqual(color(image, first), QColor('#e1e4e0'))
        self.assertEqual(color(image, second), QColor('#faf9f6'))
        self.pages.setFocus(Qt.FocusReason.TabFocusReason)
        QTest.keyClick(self.pages, Qt.Key.Key_Down)
        self.assertEqual(self.pages.currentRow(), 1)
        image = self.pages.viewport().grab().toImage()
        self.assertEqual(color(image, second), QColor('#e1e4e0'))
        dpr = image.devicePixelRatio()
        focus = [image.pixelColor(round((second.left() + dx) * dpr), round((second.top() + dy) * dpr))
                 for dx in (6, 7, 8) for dy in range(22, 40)]
        self.assertTrue(any(pixel.red() < 170 for pixel in focus))

    def test_pointer_drag_moves_disjoint_selection_once_and_preserves_order(self):
        pages = self.pages
        window = pages.windowHandle()
        left = Qt.MouseButton.LeftButton
        for row in range(4):
            pages.set_page_size(row, 1000, 350)
        self.pump()
        def center(row):
            return pages.viewport().mapTo(pages, pages.visualItemRect(pages.item(row)).center())

        orders = []
        def apply(order):
            orders.append(order)
            items = [pages.takeItem(0) for _ in order]
            for row in order:
                pages.addItem(items[row])
            return True
        pages.apply_order = apply
        start, end = center(0), center(3) + QPoint(0, 14)
        QTest.mouseClick(window, left, pos=start)
        QTest.mouseClick(window, left, Qt.KeyboardModifier.ControlModifier, pos=center(2))
        with patch('page_thumbnails.motion_enabled', return_value=True):
            QTest.mousePress(window, left, pos=start)
            QTest.mouseMove(window, start + QPoint(0, 24))
            QTest.mouseMove(window, end)
            self.assertEqual(pages._drop_slot, 4)
            marker = pages._marker().center()
            image = pages.viewport().grab().toImage()
            self.assertEqual(image.pixelColor(marker * image.devicePixelRatio()), QColor('#52685b'))
            QTest.mouseRelease(window, left, pos=end)
        self.assertEqual(orders, [[1, 3, 0, 2]])
        self.assertEqual({index.row() for index in pages.selectedIndexes()}, {2, 3})
        self.assertIsNone(pages._drop_slot)
        self.assertEqual(pages._landed_rows, (2, 3))
        pages._landing.setCurrentTime(pages._landing.duration())
        self.assertFalse(pages._landed_rows)
        with patch('page_thumbnails.motion_enabled', return_value=False):
            QTest.mousePress(window, left, pos=center(2))
            QTest.mouseMove(window, center(2) - QPoint(0, 30))
            QTest.mouseRelease(window, left, pos=center(0) - QPoint(0, 15))
        self.assertEqual(orders[-1], [2, 3, 0, 1])
        self.assertFalse(pages._landed_rows)

    def test_edge_scroll_escape_and_rejected_transaction_leave_rows_intact(self):
        pages = self.pages
        window = pages.windowHandle()
        left = Qt.MouseButton.LeftButton
        orders = []
        pages.apply_order = lambda order: orders.append(order)
        viewport = pages.viewport()
        center = pages.visualItemRect(pages.item(0)).center()
        start = viewport.mapTo(pages, center)
        QTest.mousePress(window, left, pos=start)
        QTest.mouseMove(window, start + QPoint(0, 22))
        edge = viewport.mapTo(pages, QPoint(center.x(), viewport.height() - 4))
        QTest.mouseMove(window, edge)
        for _ in range(20):
            if pages.verticalScrollBar().value():
                break
            QTest.qWait(10)
        self.assertGreater(pages.verticalScrollBar().value(), 0)
        QTest.keyClick(window, Qt.Key.Key_Escape)
        self.assertFalse(pages._edge_timer.isActive())
        self.assertIsNone(pages._drop_slot)
        QTest.mouseMove(window, edge - QPoint(0, 60))
        self.assertIsNone(pages._drop_slot)
        QTest.mouseRelease(window, left, pos=edge)
        self.assertEqual(orders, [])
        pages.scrollToTop()
        QTest.mousePress(window, left, pos=start)
        QTest.mouseMove(window, start + QPoint(0, 25))
        QTest.mouseRelease(window, left, pos=edge)
        self.assertEqual(len(orders), 1)
        self.assertFalse(pages._landed_rows)
        self.assertEqual([pages.item(i).data(Qt.ItemDataRole.UserRole) for i in range(4)], list(range(4)))

    def test_scroll_does_not_read_document_or_replace_items(self):
        # The list receives metadata only; there is deliberately no document
        # object in this fixture or this module to inspect on scroll.
        for row in range(4,200):
            item=QListWidgetItem(f'{row+1:02d}')
            item.setData(Qt.ItemDataRole.UserRole,row)
            self.pages.addItem(item)
            self.pages.set_page_size(item,1600 if row%2 else 595,900 if row%2 else 842)
        self.pump()
        identities=[self.pages.item(i) for i in range(200)]
        self.pages.scrollToItem(self.pages.item(170))
        self.pump()
        self.assertTrue(all(self.pages.item(i) is item for i,item in enumerate(identities)))
        self.assertEqual(self.pages.horizontalScrollBar().maximum(),0)

    def test_scrollbar_threshold_settles_and_releases_gutter_after_resize(self):
        pages = self.pages
        for row in range(4):
            pages.set_page_size(row, 480, 170)
        pages.resize(230, 900)
        self.pump()
        full = pages.visualItemRect(pages.item(3)).bottom() + pages.spacing() + 1
        pages.resize(230, full - 4)
        self.pump()
        changes = []
        pages.viewportChanged.connect(lambda: changes.append(pages.viewport().width()))
        QTest.qWait(150)
        self.assertLessEqual(len(changes), 1)
        self.assertTrue(pages.verticalScrollBar().isVisible())
        pages.resize(230, full + 50)
        self.pump()
        self.assertFalse(pages.verticalScrollBar().isVisible())


if __name__ == '__main__':
    unittest.main(verbosity=2)
