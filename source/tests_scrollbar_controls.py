"""Real Qt input and rendered scroll arrow checks with PaperDesk's style."""
import json
import os
from pathlib import Path
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QAbstractSlider, QStyle, QStyleOptionSlider

import app
from window_chrome import place_startup_window


QT = QApplication.instance() or QApplication([])
QT.setQuitOnLastWindowClosed(False)
if os.name == 'nt':
    fonts = Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    for name in ('msyh.ttc','msyhbd.ttc','segoeui.ttf'):
        QFontDatabase.addApplicationFont(str(fonts/name))
QA = Path(__file__).resolve().parents[1] / '.build' / 'qa' / 'scrollbar_controls' / 'QA'
LEFT = Qt.MouseButton.LeftButton
SC = QStyle.SubControl
COMPLEX = QStyle.ComplexControl.CC_ScrollBar
ACTION = QAbstractSlider.SliderAction


def wait_for(predicate, label):
    deadline = monotonic() + 10
    while not predicate() and monotonic() < deadline:
        QTest.qWait(15)
    if not predicate():
        raise AssertionError(f'Timed out waiting for {label}')


def subcontrols(bar):
    option = QStyleOptionSlider()
    bar.initStyleOption(option)
    return {name: bar.style().subControlRect(COMPLEX, option, part, bar) for name, part in (
        ('previous', SC.SC_ScrollBarSubLine), ('following', SC.SC_ScrollBarAddLine),
        ('handle', SC.SC_ScrollBarSlider), ('page_before', SC.SC_ScrollBarSubPage),
        ('page_after', SC.SC_ScrollBarAddPage), ('groove', SC.SC_ScrollBarGroove),
    )}


def painted_mark_pixels(pixmap, rect):
    """Measure the visible central glyph relative to the button's local background."""
    if not rect.isValid():
        return 0
    image = pixmap.toImage()
    dpr = pixmap.devicePixelRatio()
    x0, y0 = round(rect.left()*dpr), round(rect.top()*dpr)
    x1, y1 = round((rect.right()+1)*dpr), round((rect.bottom()+1)*dpr)
    if x0 < 0 or y0 < 0 or x1 > image.width() or y1 > image.height():
        return 0
    gap_x = max(1, (x1-x0)//5)
    gap_y = max(1, (y1-y0)//5)

    def light(x, y):
        c = image.pixelColor(x, y)
        return (2*c.red()+5*c.green()+c.blue())//8

    # The glyph is centered, so use four inset corners to estimate the fill.
    background = max(light(x, y) for x in (x0+1, x1-2) for y in (y0+1, y1-2))
    return sum(light(x,y) < background-24 for x in range(x0+gap_x,x1-gap_x)
               for y in range(y0+gap_y,y1-gap_y))


def vertical_arrow_tip_offset(pixmap, rect):
    """Compare the center of the glyph with its wings in device pixels."""
    image = pixmap.toImage()
    dpr = pixmap.devicePixelRatio()
    left, top = round(rect.x()*dpr), round(rect.y()*dpr)
    width, height = round(rect.width()*dpr), round(rect.height()*dpr)
    background = image.pixelColor(left+1, top+1).lightness()
    columns = []
    for x in range(left+2, left+width-2):
        ink = [y for y in range(top+2, top+height-2)
               if image.pixelColor(x,y).lightness() < background-45]
        if ink:
            columns.append(sum(ink)/len(ink))
    if len(columns) < 3:
        return 0
    mid = len(columns)//2
    return columns[mid] - (columns[0] + columns[-1])/2


class ScrollbarControlsTests(unittest.TestCase):
    def setUp(self):
        QA.mkdir(parents=True, exist_ok=True)
        self.files = tempfile.TemporaryDirectory(prefix='scrollbars-', dir=QA)
        self.addCleanup(self.files.cleanup)
        temp = Path(self.files.name)
        self.enterContext(patch('tempfile.tempdir', str(temp)))
        self.enterContext(patch.object(app, 'has_key', return_value=False))
        self.enterContext(patch('credential_store._get_api', side_effect=AssertionError('Unexpected vault access')))
        QT.setStyle('Fusion')
        QT.setStyleSheet(app.STYLE)
        self.source = temp/'scroll.pdf'
        with fitz.open() as document:
            for index in range(8):
                page = document.new_page(width=640,height=830)
                page.insert_text((50,85),f'Scrollbar fixture page {index+1}',fontsize=20)
                page.draw_rect(fitz.Rect(60,120,580,720),fill=(.88,.92,.97),color=(.3,.5,.75))
            document.save(self.source)
        self.bytes_before = self.source.read_bytes()
        self.window = app.MainWindow()
        self.addCleanup(self.close_window)
        self.errors = []
        self.window.error = lambda error: self.errors.append(str(error))
        place_startup_window(self.window,self.window.screen())
        self.window.resize(1280,800)
        self.window.show()
        self.window.open_file(str(self.source))
        wait_for(lambda: self.window.view.render_count > 0 and not self.window.view.page_transition_pending,
                 'the actual PDF preview')
        self.revision = self.window.engine.revision

    def close_window(self):
        h = self.window
        h._update_close_approved = True
        h.close()
        if h.engine.doc is not None:
            h.engine.doc.close()
            h.engine.doc = None
        h.deleteLater()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        self.assertFalse(self.errors,self.errors)
        self.assertEqual(self.source.read_bytes(),self.bytes_before)

    def crop_screenshot(self, label, bar):
        h=self.window
        bar_image=bar.grab()
        if os.environ.get('PAPERDESK_PD187_CAPTURE'):
            prefix=QA/f'dpr-{bar_image.devicePixelRatio():g}-{label}'
            self.assertTrue(bar_image.save(str(prefix)+'-bar.png'))
            self.assertTrue(h.grab().save(str(prefix)+'-window.png'))
        return bar_image

    def browse_bar(self, label, bar):
        wait_for(lambda: bar.isVisible() and bar.maximum() > bar.minimum(),f'{label} overflow')
        lo,hi=bar.minimum(),bar.maximum()
        middle=lo+(hi-lo)//2
        bar.setValue(middle)
        QTest.qWait(30)
        photo=self.crop_screenshot(label,bar)
        parts=subcontrols(bar)
        marks={key:painted_mark_pixels(photo,parts[key]) for key in ('previous','following')}
        if bar.orientation() == Qt.Orientation.Vertical:
            self.assertLess(vertical_arrow_tip_offset(photo,parts['previous']), -0.3)
            self.assertGreater(vertical_arrow_tip_offset(photo,parts['following']), 0.3)
        print(json.dumps(dict(surface=label,logical_window=[self.window.width(),self.window.height()],
                         logical_dpi=self.window.logicalDpiY(), dpr=photo.devicePixelRatio(),
                         logical_bar=[bar.width(),bar.height()], range=[lo,hi],
                         single_step=bar.singleStep(), page_step=bar.pageStep(),
                         rects={k:list(v.getRect()) for k,v in parts.items()}, glyph_pixels=marks)),flush=True)

        for end, field in (('previous',SC.SC_ScrollBarSubLine),('following',SC.SC_ScrollBarAddLine)):
            rect=parts[end]
            self.assertTrue(rect.isValid() and bar.rect().contains(rect),(label,end,rect))
            self.assertFalse(rect.intersects(parts['handle']),(label,end,rect,parts['handle']))
            option=QStyleOptionSlider()
            bar.initStyleOption(option)
            actual=bar.style().hitTestComplexControl(COMPLEX,option,rect.center(),bar)
            self.assertEqual(actual,field,(label,end))

        def click_part(part, expected, action):
            rect=subcontrols(bar)[part]
            self.assertTrue(rect.isValid(),(label,part,rect))
            self.assertTrue(bar.rect().contains(rect), (label,part,rect))
            acted=QSignalSpy(bar.actionTriggered)
            QTest.mouseClick(bar,LEFT,pos=rect.center())
            self.assertEqual(bar.value(),expected,(label,part))
            self.assertEqual(acted.count(),1,(label,part))
            self.assertEqual(acted.at(0)[0],action.value,(label,part))

        step=bar.singleStep()
        click_part('following',min(hi,middle+step),ACTION.SliderSingleStepAdd)
        bar.setValue(middle)
        click_part('previous',max(lo,middle-step),ACTION.SliderSingleStepSub)
        bar.setValue(middle)
        click_part('page_after',min(hi,middle+bar.pageStep()),ACTION.SliderPageStepAdd)
        bar.setValue(middle)
        click_part('page_before',max(lo,middle-bar.pageStep()),ACTION.SliderPageStepSub)

        bar.setValue(middle)
        parts=subcontrols(bar)
        origin=parts['handle'].center()
        horizontal=bar.orientation()==Qt.Orientation.Horizontal
        room=(parts['groove'].right()-parts['handle'].right() if horizontal
              else parts['groove'].bottom()-parts['handle'].bottom())
        delta=max(2,min(25,room-2))
        end=origin+(QPoint(delta,0) if horizontal else QPoint(0,delta))
        QTest.mousePress(bar,LEFT,pos=origin)
        self.assertTrue(bar.isSliderDown(),label)
        QTest.mouseMove(bar,end,30)
        QTest.mouseRelease(bar,LEFT,pos=end)
        self.assertGreater(bar.value(),middle,label)
        self.assertFalse(bar.isSliderDown(),label)

        for boundary, part, active, action, expected in (
                (lo,'previous','following',ACTION.SliderSingleStepAdd,min(hi,lo+step)),
                (hi,'following','previous',ACTION.SliderSingleStepSub,max(lo,hi-step))):
            bar.setValue(boundary)
            QTest.mouseClick(bar,LEFT,pos=subcontrols(bar)[part].center())
            self.assertEqual(bar.value(),boundary,(label,part))
            click_part(active,expected,action)

        if not horizontal:
            bar.setValue(lo)
            hold=subcontrols(bar)['following'].center()
            actions=QSignalSpy(bar.actionTriggered)
            QTest.mousePress(bar,LEFT,pos=hold)
            try:
                QTest.qWait(760)
                self.assertGreaterEqual(actions.count(),2,(label,'hold should repeat'))
                self.assertGreaterEqual(bar.value(),min(hi,lo+2*step),(label,'repeated step'))
                self.assertTrue(all(actions.at(i)[0]==ACTION.SliderSingleStepAdd.value
                                    for i in range(actions.count())),(label,'hold moved by a page'))
            finally:
                QTest.mouseRelease(bar,LEFT,pos=hold)
            stopped=bar.value()
            QTest.qWait(100)
            self.assertEqual(bar.value(),stopped,(label,'repeat did not stop'))
        self.assertEqual(self.window.engine.revision,self.revision)
        self.assertFalse(self.window.engine.dirty)
        for end,count in marks.items():
            self.assertGreater(count,1,(label,end,'no visible arrow glyph'))

    def zoom_preview(self):
        h=self.window
        h.continuous_button.click()
        self.assertFalse(h.view.continuous.enabled)
        h.view.zoom(3/h.view.transform().m11())
        QTest.qWait(35)

    def test_preview_vertical(self):
        self.zoom_preview()
        self.browse_bar('preview-vertical',self.window.view.verticalScrollBar())

    def test_preview_horizontal(self):
        self.zoom_preview()
        self.browse_bar('preview-horizontal',self.window.view.horizontalScrollBar())

    def test_thumbnail_sidebar_vertical(self):
        self.browse_bar('thumbnails-vertical',self.window.pages.verticalScrollBar())

    def test_editor_sidebar_long_text_vertical(self):
        self.window.show_panel(0)
        text=self.window.text_edit
        text.setPlainText('\n'.join(f'Long sidebar result, line {index+1:02d}.' for index in range(75)))
        self.browse_bar('sidebar-text-vertical',text.verticalScrollBar())

    def test_ribbon_horizontal_when_normal_controls_overflow(self):
        h=self.window
        # Model a small-screen startup. The ribbon itself supplies the overflow.
        h.resize(max(720,h.minimumWidth()),540)
        h.ribbon.setCurrentIndex(0)
        QTest.qWait(35)
        self.assertLess(h.width(),1080)
        bar=h.ribbon.currentWidget().horizontalScrollBar()
        self.browse_bar('narrow-ribbon-horizontal',bar)


if __name__ == '__main__':
    unittest.main()
