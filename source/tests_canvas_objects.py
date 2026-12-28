"""Real Qt image gestures and fixed-size rich text drafts; no service access."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import unittest
import pymupdf as fitz
from PySide6.QtCore import Qt, QPointF, QCoreApplication, QEvent
from PySide6.QtGui import QImage, QColor, QTextCursor, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLineEdit
from canvas import PageView
from text_format_bar import TextFormatBar

QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)
for font in ('arial.ttf', 'arialbd.ttf', 'msyh.ttc'):
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/' + font)


class CanvasObjectTests(unittest.TestCase):
    def setUp(self):
        self.doc = fitz.open()
        page = self.doc.new_page(width=600, height=600)
        page.insert_text((45, 50), 'Existing PDF glyphs stay unchanged', fontsize=16)
        self.before = self.doc.tobytes(no_new_id=True)
        self.window = QWidget()
        layout = QVBoxLayout(self.window)
        self.bar = TextFormatBar(font_families=['Arial', 'Microsoft YaHei'])
        layout.addWidget(self.bar)
        self.view = PageView()
        layout.addWidget(self.view)
        self.bar.styleChanged.connect(self.view.apply_inline_style)
        self.view.inlineStyleChanged.connect(self.bar.set_style)
        self.window.resize(1080, 700)
        self.window.show()
        QT.processEvents()
        self.view.set_page_source(page.rect, lambda scale, clip: self.doc[0].get_pixmap(
            matrix=fitz.Matrix(scale, scale), clip=fitz.Rect(clip)))
        self.commits, self.transforms, self.pastes = [], [], []
        self.view.inlineCommit.connect(self.commits.append)
        self.view.imageObjectTransformed.connect(self.transforms.append)
        self.view.imagePasteRequested.connect(self.pastes.append)
        QT.processEvents()

    def tearDown(self):
        self.assertEqual(self.doc.tobytes(no_new_id=True), self.before)
        QT.clipboard().clear()
        self.view.clear_page()
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.doc.close()

    def point(self, point):
        return self.view.mapFromScene(QPointF(*point))

    def drag(self, a, b, *, release=True):
        viewport = self.view.viewport()
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=self.point(a))
        QTest.mouseMove(viewport, self.point(b), 20)
        if release:
            QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=self.point(b))
        QT.processEvents()

    def begin(self, text='Alpha beta gamma', rect=(80, 100, 400, 155), **kwargs):
        editor = self.view.begin_inline(rect, text, size=18, font_family='Arial', **kwargs)
        QT.processEvents()
        return editor

    def select(self, editor, start, end):
        text = editor.toPlainText()
        cursor = editor.textCursor()
        cursor.setPosition(len(text[:start].encode('utf-16-le')) // 2)
        cursor.setPosition(len(text[:end].encode('utf-16-le')) // 2, QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)

    def style_at(self, offset):
        return next(r['style'] for r in self.view.inline_runs() if r['start'] <= offset < r['end'])

    def test_object_handles_show_press_without_moving_content(self):
        view = self.view
        viewport = view.viewport()
        for select in (view.show_original_text_box, view.show_image_object):
            self.assertTrue(select((45, 25, 285, 65)))
            controls = view._image_controls or view._text_box_controls
            box = controls.rect.getRect()
            point = view.mapFromScene(controls.handle_centers()[1, 1])
            QTest.mouseMove(viewport, point)
            hover = viewport.grab().toImage()
            QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=point)
            self.assertNotEqual(hover, viewport.grab().toImage())
            self.assertEqual(controls.rect.getRect(), box)
            QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=point)
            self.assertEqual(controls.rect.getRect(), box)
        self.assertFalse(self.transforms)

    def test_partial_formats_use_unicode_codepoints_and_survive_zoom(self):
        editor = self.begin('A😀 beta\n中文 tail')
        self.select(editor, 1, 7)
        original_selection = (editor.textCursor().anchor(), editor.textCursor().position())
        self.view.apply_inline_style({'bold': True, 'underline': True, 'color': (1,0,0), 'size':22})
        self.assertFalse(self.style_at(0)['bold'])
        for index in range(1, 7):
            self.assertTrue(self.style_at(index)['bold'])
            self.assertTrue(self.style_at(index)['underline'])
            self.assertEqual(self.style_at(index)['size'], 22)
        self.assertFalse(self.style_at(8)['bold'])
        runs = self.view.inline_runs()
        self.assertEqual((runs[1]['start'], runs[1]['end']), (1,7))
        self.view.zoom(1.3)
        QCoreApplication.sendEvent(self.view, QEvent(QEvent.Type.DevicePixelRatioChange))
        QT.processEvents()
        self.assertEqual(self.view.inline_runs(), runs)
        self.assertEqual((editor.textCursor().anchor(), editor.textCursor().position()), original_selection)
        self.assertFalse(self.commits)
        self.view.request_inline_commit()
        self.assertEqual(self.commits[0]['runs'], runs)

    def test_current_insertion_style_and_native_undo(self):
        editor = self.begin('plain ')
        cursor = editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        editor.setTextCursor(cursor)
        self.view.apply_inline_style({'italic':True,'strikeout':True})
        QTest.keyClicks(editor, 'new')
        self.assertFalse(self.style_at(0)['italic'])
        self.assertTrue(self.style_at(6)['italic'])
        self.assertTrue(self.style_at(6)['strikeout'])
        QTest.keyClick(editor, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(editor.toPlainText(), 'plain ')
        self.assertFalse(self.commits)

    def test_toolbar_keeps_selection_emits_delta_and_reports_mixed(self):
        editor = self.begin()
        self.select(editor, 0, 5)
        QTest.mouseClick(self.bar.buttons['bold'], Qt.MouseButton.LeftButton)
        self.assertEqual(editor.textCursor().selectedText(), 'Alpha')
        self.assertTrue(editor.hasFocus())
        self.assertTrue(self.style_at(0)['bold'])
        self.assertFalse(self.style_at(7)['bold'])
        self.select(editor, 0, 10)
        self.assertIn('bold', self.view.inline_style()['mixed'])
        self.assertTrue(self.bar.buttons['bold'].property('mixed'))
        calls = []
        self.bar.styleChanged.connect(calls.append)
        self.bar.set_style({'font_family':'Unembedded Source Font','size':18}, mixed={'size'})
        self.assertEqual(calls, [])
        self.assertEqual(self.bar.size_box.value(), 0)
        self.assertEqual([self.bar.family_box.itemText(i) for i in range(self.bar.family_box.count())],
                         ['Arial','Microsoft YaHei'])
        self.assertEqual(self.bar.height(), 28)

    def test_mouse_drag_selects_text_inside_object_frame_then_formats_only_selection(self):
        editor = self.begin('Alpha beta gamma')
        cursor = editor.textCursor()
        points = []
        for position in (0,5):
            cursor.setPosition(position)
            point = editor.cursorRect(cursor).center() + editor.viewport().pos()
            scene = self.view._inline.proxy.mapToScene(QPointF(point))
            points.append((scene.x(),scene.y()))
        self.drag(*points)
        self.assertEqual(editor.textCursor().selectedText(), 'Alpha')
        QTest.mouseClick(self.bar.buttons['underline'],Qt.MouseButton.LeftButton)
        self.assertTrue(self.style_at(0)['underline'])
        self.assertFalse(self.style_at(7)['underline'])
        self.assertEqual(editor.toPlainText(), 'Alpha beta gamma')
        self.assertFalse(self.commits or self.transforms)

    def test_horizontal_resize_reflows_and_grows_without_changing_any_font_size(self):
        editor = self.begin('Fixed size wraps words instead of shrinking the font. ' * 3,
                            rect=(80,100,480,140))
        before_height = self.view._inline.height
        handle = self.view._text_box_controls.handle_centers()[(1,0)]
        self.drag((handle.x(),handle.y()), (handle.x()-240,handle.y()))
        self.assertLess(self.view._inline.width, 180)
        self.assertGreater(self.view._inline.height, before_height)
        self.assertEqual({run['style']['size'] for run in self.view.inline_runs()}, {18.})
        self.assertEqual(self.view._text_box_controls.rect, self.view._inline.content_rect())
        self.assertFalse(self.commits)
        text, rect, runs = editor.toPlainText(), self.view.inline_rect(), self.view.inline_runs()
        self.view.zoom(1.4)
        self.assertEqual((editor.toPlainText(),self.view.inline_rect(),self.view.inline_runs()), (text,rect,runs))

    def test_page_bottom_overflow_keeps_fixed_size_and_exposes_draft(self):
        self.begin('Long draft text ' * 40, rect=(80,530,200,570))
        self.assertTrue(self.view.inline_overflow)
        self.assertLessEqual(self.view.inline_rect()[3], 600)
        self.assertEqual({r['style']['size'] for r in self.view.inline_runs()}, {18.})
        self.view.request_inline_commit()
        self.assertTrue(self.commits[0]['overflow'])
        self.assertTrue(self.view.has_inline)

    def test_image_click_select_body_move_and_eight_proportional_handles(self):
        rect = (100,150,300,250)
        self.view.picked.connect(lambda _: self.view.show_image_object(rect,object_id='owned-image'))
        QTest.mouseClick(self.view.viewport(),Qt.MouseButton.LeftButton,pos=self.point((180,190)))
        self.assertIsNotNone(self.view._image_controls)
        self.assertEqual(len(self.view._image_controls.handle_centers()), 8)
        self.drag((180,190),(205,210))
        self.assertEqual(self.transforms[-1]['id'],'owned-image')
        self.assertAlmostEqual(self.transforms[-1]['rect'][0],125,delta=2)
        for direction in self.view._image_controls.HANDLES:
            handle = self.view._image_controls.handle_centers()[direction]
            count = len(self.transforms)
            self.drag((handle.x(),handle.y()),(handle.x()+direction[0]*20,handle.y()+direction[1]*15))
            self.assertEqual(len(self.transforms),count+1)
            r = self.transforms[-1]['rect']
            self.assertAlmostEqual((r[2]-r[0])/(r[3]-r[1]),2,places=5)
        self.assertFalse(self.commits)

    def test_image_escape_rolls_back_drag_and_page_or_mode_clear_selection(self):
        rect=(100,150,300,250)
        self.view.show_image_object(rect,object_id='image')
        self.drag((180,190),(215,230),release=False)
        QTest.keyClick(self.view,Qt.Key.Key_Escape)
        QTest.mouseRelease(self.view.viewport(),Qt.MouseButton.LeftButton,pos=self.point((215,230)))
        self.assertFalse(self.transforms)
        self.assertEqual(self.view._image_controls.rect, self.view._as_rect(rect))
        before=self.view._image_controls.boundingRect().width()*self.view.transform().m11()
        self.view.zoom(1.5)
        self.assertIsNotNone(self.view._image_controls)
        self.assertFalse(self.transforms)
        QTest.keyClick(self.view,Qt.Key.Key_Escape)
        self.assertIsNone(self.view._image_controls)
        self.view.show_image_object(rect,object_id='image')
        self.view.set_interaction_mode('pan')
        self.assertIsNone(self.view._image_controls)
        self.view.set_interaction_mode('select')
        self.view.show_image_object(rect,object_id='image')
        self.view.clear_page()
        self.assertIsNone(self.view._image_controls)

    def test_paste_image_is_only_captured_by_canvas_not_inline_or_other_input(self):
        image=QImage(80,40,QImage.Format.Format_RGB32)
        image.fill(QColor('#2764b8'))
        QT.clipboard().setImage(image)
        self.view.setFocus()
        QTest.keyClick(self.view,Qt.Key.Key_V,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(len(self.pastes),1)
        self.assertEqual(self.pastes[0].size(),image.size())
        editor=self.begin('draft ')
        QTest.keyClick(editor,Qt.Key.Key_V,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(len(self.pastes),1)
        self.assertEqual(editor.toPlainText(),'draft ')
        QT.clipboard().setText('plain clipboard')
        QTest.keyClick(editor,Qt.Key.Key_V,Qt.KeyboardModifier.ControlModifier)
        self.assertIn('plain clipboard',editor.toPlainText())
        other=QLineEdit(self.window)
        other.show()
        QTest.keyClick(other,Qt.Key.Key_V,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(other.text(),'plain clipboard')
        self.assertEqual(len(self.pastes),1)


if __name__ == '__main__':
    unittest.main()
