"""AI math browser: source preservation, async isolation, offline real rendering."""
import json
import builtins
import os
from pathlib import Path
import runpy
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QObject, QPoint, QTimer, Signal, QUrl, Qt, QEvent, QProcess
from PySide6.QtGui import QFontDatabase, QTextCursor, QTextDocument, QTextFormat
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPlainTextEdit

import ai_math_view as module
from ai_math_view import AiMathBrowser, split_math, RAW_PROPERTY

APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)
# Windows' offscreen platform does not enumerate system fonts by itself.
if not QFontDatabase.families():
    for font in ('C:/Windows/Fonts/msyh.ttc','C:/Windows/Fonts/consola.ttf','C:/Windows/Fonts/seguiemj.ttf'):
        if Path(font).is_file():QFontDatabase.addApplicationFont(font)
QA = Path(__file__).resolve().parents[1]/'.build/qa/ai_math_view'
QA.mkdir(parents=True, exist_ok=True)
SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="24"><path d="M2 3L20 21M20 3L2 21M30 8H90M30 15H90" stroke="#263247" fill="none"/></svg>'
PRICE_AND_CODE = r'价格 $12.50，转义美元 \$30，行内代码 `const x = "$foo$"`。'


def wait_for(predicate, timeout=20):
    end = time.monotonic()+timeout
    while not predicate():
        if time.monotonic() >= end:
            raise AssertionError('Formula queue did not finish')
        QTest.qWait(10)


class FakeService(QObject):
    ready = Signal(int, object)
    failed = Signal(int, str)
    def __init__(self):
        super().__init__()
        self.serial = 0
        self.calls = []
        self.stopped = False
    def cancel(self):self.serial += 1
    def render(self, draft):
        self.cancel();self.calls.append((self.serial,draft));return self.serial
    def shutdown(self):self.cancel();self.stopped=True
    def resolve(self, serial=None, width=100, svg=SVG):
        self.ready.emit(self.serial if serial is None else serial,
            SimpleNamespace(svg_bytes=svg,width=width,height=24))


class MathParserTests(unittest.TestCase):
    def test_all_delimiters_and_code_escapes(self):
        text = r'plain $x+1$ and \(\alpha\) then $$\sum_i x_i$$ and \[\frac{a}{b}\]'+'\n'
        text += r'cost \$5 and `$not_math$`'+'\n```python\n$no$\n```\n~~~\n\\[no\\]\n~~~'
        parts = split_math(text)
        self.assertEqual(''.join(p.raw for p in parts),text)
        self.assertEqual([p.source for p in parts if p.kind=='math'],['x+1',r'\alpha',r'\sum_i x_i',r'\frac{a}{b}'])
        self.assertEqual([p.display for p in parts if p.kind=='math'],[False,False,True,True])
    def test_currency_unbalanced_and_escaped_backslashes_stay_literal(self):
        for text in ('Costs $5 and $10 today.', r'escaped \\(x\\) and \$cash', '$unclosed', '```\n$x$'):
            with self.subTest(text=text):
                self.assertFalse([p for p in split_math(text) if p.kind=='math'])
    def test_hostile_delimiter_runs_are_bounded(self):
        started=time.monotonic()
        for text in ('\\'*100_000, '$1 '*30000, '`'*50000, 'prefix '+'`'*90000,
                     (PRICE_AND_CODE*2500)[:100000]):
            self.assertEqual(''.join(p.raw for p in split_math(text)),text)
        self.assertLess(time.monotonic()-started,1.5)
    def test_qa_price_and_inline_code_keep_separate_parts(self):
        parts=split_math(PRICE_AND_CODE)
        self.assertEqual(''.join(p.raw for p in parts),PRICE_AND_CODE)
        self.assertFalse([p for p in parts if p.kind=='math'])
        self.assertEqual([p.raw for p in parts if p.kind=='code'],['`const x = "$foo$"`'])
        for text in ('Price $12.50, then $x$.', 'Cost $5 and math $x$.', '价格 $12.50，公式 $x$。'):
            self.assertEqual([p.source for p in split_math(text) if p.kind=='math'],['x'])
        text='$5$ $12.50$ $5x^2+3x+1$ $5 x^2 + 1$ '+r'$5\sin x$ \(5\) $$5+1$$ \[5x+1\]'
        self.assertEqual([p.source for p in split_math(text) if p.kind=='math'],
                         ['5','12.50','5x^2+3x+1','5 x^2 + 1',r'5\sin x','5','5+1','5x+1'])
    def test_formula_openers_cannot_cross_code_boundaries(self):
        for left,right in (('$','$'),('$$','$$'),(r'\(',r'\)'),(r'\[',r'\]')):
            for code in (f'`inside {right}`',f'``inside {right}``',f'\n~~~\ninside {right}\n~~~\n'):
                text=left+'x '+code+' afterward $z$'
                with self.subTest(text=text):
                    parts=split_math(text)
                    self.assertEqual(''.join(p.raw for p in parts),text)
                    self.assertEqual([p.source for p in parts if p.kind=='math'],['z'])
                    self.assertEqual(len([p for p in parts if p.kind=='code']),1)


class MathBrowserTests(unittest.TestCase):
    def setUp(self):
        self.service=FakeService()
        self.view=AiMathBrowser(service=self.service)
        self.view.resize(290,520);self.view.show();APP.processEvents()
    def tearDown(self):
        self.view.shutdown();self.view.close();self.view.deleteLater()
        APP.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    def copy_all(self):
        self.view.selectAll();self.view.copy();return APP.clipboard().text()

    def test_flat_chat_bubbles_have_uniform_fill_and_no_lower_shadow(self):
        view = self.view
        view.append_message('', 'Question', role='user')
        view.append_message('', 'Reply', role='assistant')
        APP.processEvents()
        image = view.viewport().grab().toImage()
        scale = image.devicePixelRatio()
        layout = view.document().documentLayout()
        for table, fill, _ in view._bubbles:
            block = table.cellAt(0, 0).firstCursorPosition().block()
            rect = layout.blockBoundingRect(block)
            x = round(rect.center().x() * scale)
            y = rect.top() - view.verticalScrollBar().value()
            bottom = y + rect.height() + 6
            self.assertEqual(image.pixelColor(x, round((y - 4) * scale)), fill)
            self.assertEqual(image.pixelColor(x, round((bottom + 1) * scale)),
                             image.pixelColor(1, round((bottom + 1) * scale)))

    def test_chat_bubbles_wrap_on_opposite_sides_and_keep_plain_latex(self):
        question = '问题🙂：请解释这个式子。'
        answer = r'结果是 \(x^2\)。'
        self.view.append_message('', question, role='user')
        self.view.append_message('', answer, role='assistant')
        self.view.append_message('导入的笔记 · 示例', '来自原文', role='notes')
        self.view.append_message('', '再验算一次。', role='user', tags=('本页', '1 个选区'))
        APP.processEvents()
        self.service.resolve()
        APP.processEvents()
        self.assertEqual(len(self.view._resources), 1)
        for width in (250, 500):
            self.view.resize(width, 520)
            APP.processEvents()
            layout = self.view.document().documentLayout()
            tables = [table for table, _, _ in self.view._bubbles]
            blocks = [table.cellAt(0, 0).firstCursorPosition().block() for table in tables]
            user, assistant, notes, _ = [layout.blockBoundingRect(block) for block in blocks]
            self.assertGreater(user.left(), assistant.left() + 20)
            self.assertEqual(assistant.left(), notes.left())
            self.assertLess(user.bottom(), assistant.top())
            self.assertEqual(blocks[0].text(), question)
            self.assertTrue(blocks[1].text().startswith('结果是 '))
            self.assertEqual(blocks[2].text(), '导入的笔记 · 示例')
            self.assertEqual(blocks[3].text(), '\ufffc \ufffc')
            self.assertEqual(blocks[3].next().text(), '再验算一次。')
        tags = []
        fragment = blocks[3].begin()
        while not fragment.atEnd():
            fmt = fragment.fragment().charFormat()
            if fmt.isImageFormat():
                tags.append(fmt.property(QTextFormat.Property.ImageAltText))
            fragment += 1
        self.assertEqual(tags, ['本页', '1 个选区'])
        self.assertEqual(blocks[3].layout().lineCount(), 1)
        self.view.resize(115, 520)
        APP.processEvents()
        self.view.document().documentLayout().documentSize()
        self.assertEqual(blocks[3].layout().lineCount(), 2)
        self.assertEqual(len(self.view._resources), 1)
        clipboard = self.copy_all()
        self.assertIn(question + '\n' + answer, clipboard)
        self.assertIn('本页 1 个选区\n再验算一次。', clipboard)
        self.assertIn('导入的笔记 · 示例\n来自原文', clipboard)
        self.assertNotIn('\ufdd0', clipboard)
        self.assertNotIn('\ufdd1', clipboard)

    def test_locatable_pills_emit_distinct_history_targets(self):
        self.view.append_message('', '阅读选区。', role='user',
                                 tags=('本页', '第 3 页 · 定义', '第 5 页 · 结论'),
                                 tag_targets=(None, (41, 0), (41, 1)))
        APP.processEvents()
        self.view.document().documentLayout().documentSize()
        selected = []
        self.view.tagActivated.connect(lambda message, tag: selected.append((message, tag)))
        block = self.view._bubbles[0][0].cellAt(0, 0).firstCursorPosition().block()
        points = []
        fragments = block.begin()
        while not fragments.atEnd():
            fragment = fragments.fragment()
            if fragment.charFormat().isImageFormat():
                cursor = QTextCursor(self.view.document())
                cursor.setPosition(fragment.position())
                left = self.view.cursorRect(cursor)
                cursor.setPosition(fragment.position() + 1)
                right = self.view.cursorRect(cursor)
                points.append(QPoint((left.x() + right.x()) // 2, left.center().y()))
            fragments += 1
        self.assertEqual(len(points), 3)
        for point in points:
            QTest.mouseClick(self.view.viewport(), Qt.MouseButton.LeftButton, pos=point)
        self.assertEqual(selected, [(41, 0), (41, 1)])
        self.view.resize(155, 520)
        APP.processEvents()
        self.view._resize_images()
        fragments = block.begin()
        while not fragments.atEnd():
            fragment = fragments.fragment()
            fmt = fragment.charFormat()
            if fmt.isImageFormat():
                cursor = QTextCursor(self.view.document())
                cursor.setPosition(fragment.position())
                self.assertLessEqual(fmt.toImageFormat().width(), self.view._available_image_width(cursor))
            fragments += 1
        self.assertIn('本页 第 3 页 · 定义 第 5 页 · 结论', self.copy_all())

    def test_keyboard_activates_linked_references_in_order(self):
        self.view.append_message('', '阅读选区。', role='user',
                                 tags=('本页', '第 3 页 · 定义', '第 5 页 · 结论'),
                                 tag_targets=(None, (41, 0), (41, 1)))
        self.view.activateWindow()
        self.view.setFocus()
        APP.processEvents()
        selected = []
        self.view.tagActivated.connect(lambda message, tag: selected.append((message, tag)))
        for _ in range(2):
            QTest.keyClick(self.view, Qt.Key.Key_Tab)
            QTest.keyClick(self.view, Qt.Key.Key_Return)
        self.assertEqual(selected, [(41, 0), (41, 1)])

    def test_qa_price_code_keeps_monospace_and_starts_no_formula_job(self):
        self.view.append_message('answer',PRICE_AND_CODE);APP.processEvents()
        self.assertFalse(self.service.calls)
        self.assertFalse(self.view._tokens)
        self.assertIn(PRICE_AND_CODE,self.copy_all())
        code=self.view.document().find('const x = "$foo$"')
        self.assertFalse(code.isNull())
        self.assertIn('Consolas',code.charFormat().fontFamilies())
    def test_missing_qtsvg_allows_module_import_and_plaintext_fallback(self):
        original_import=builtins.__import__
        def without_svg(name,*args,**kwargs):
            if name=='PySide6.QtSvg' or name.startswith('PySide6.QtSvg.'):
                raise ModuleNotFoundError('QtSvg unavailable in test')
            return original_import(name,*args,**kwargs)
        with patch('builtins.__import__',side_effect=without_svg):
            namespace=runpy.run_path(module.__file__,run_name='_paperdesk_svg_absent_test')
            service=FakeService()
            view=namespace['AiMathBrowser'](service=service)
            try:
                view.append_message('answer','plain AI text');APP.processEvents()
                self.assertFalse(service.calls)
                view.append_message('formula','$x+1$');APP.processEvents()
                service.resolve();APP.processEvents()
                self.assertFalse(view._resources)
                self.assertIn('$x+1$',view.toPlainText())
                view.selectAll();view.copy()
                self.assertIn('plain AI text',APP.clipboard().text())
                self.assertIn('$x+1$',APP.clipboard().text())
            finally:
                view.shutdown();view.close();view.deleteLater()
                APP.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    def test_plain_html_and_external_urls_are_never_loaded(self):
        text='<img src="file:///private/file"> <script>alert(1)</script> https://example.invalid $x$'
        self.view.append_message('<b>model</b>',text);APP.processEvents()
        self.assertIn('<img src=',self.view.toPlainText())
        self.assertIn('<b>model</b>',self.view.toPlainText())
        self.assertTrue(self.view.loadResource(QTextDocument.ResourceType.ImageResource,QUrl('file:///secret')).isNull())
    def test_async_append_keeps_original_tokens_and_copy_latex_with_emoji(self):
        self.view.append_message('answer','😀 first $x+1$ and ending')
        APP.processEvents();serial=self.service.serial
        self.view.append_message('next','second $y$');APP.processEvents()
        self.service.resolve(serial)
        APP.processEvents()
        self.assertIn('😀 first $x+1$ and ending',self.copy_all())
        self.assertIn('second $y$',self.copy_all())
        self.assertEqual(len(self.service.calls),2)
        self.service.resolve();APP.processEvents()
        self.assertEqual(len(self.view._resources),2)
        QTest.keyClick(self.view,Qt.Key.Key_C,Qt.KeyboardModifier.ControlModifier)
        self.assertIn('$x+1$',APP.clipboard().text())
    def test_clear_cancels_and_late_result_cannot_fill_new_message(self):
        self.view.append_message('old','$old$');APP.processEvents();old=self.service.serial
        self.view.clear()
        self.view.append_message('new','$new$');APP.processEvents()
        self.service.resolve(old);APP.processEvents()
        self.assertEqual(self.view.toPlainText(),'new\n$new$')
        self.service.resolve();APP.processEvents()
        self.assertNotIn('$old$',self.copy_all())
        self.assertEqual(len(self.view._resources),1)
    def test_duplicate_cache_and_failure_preserve_original_source(self):
        self.view.append_message('answer','$same$ then $same$');APP.processEvents()
        self.assertEqual(len(self.service.calls),1)
        self.service.resolve();APP.processEvents()
        self.view.append_message('more','$same$');APP.processEvents()
        self.assertEqual(len(self.service.calls),1)
        self.assertEqual(self.copy_all().count('$same$'),3)
        self.view.append_message('bad',r'$\notacommand{x}$');APP.processEvents()
        self.service.failed.emit(self.service.serial,'fail');APP.processEvents()
        self.assertIn(r'$\notacommand{x}$',self.view.toPlainText())
    def test_total_deadline_and_formula_count_fallback(self):
        self.view.append_message('many',' '.join(f'$x_{i}$' for i in range(40)));APP.processEvents()
        self.assertEqual(len(self.view._tokens),module.MAX_PER_MESSAGE)
        self.view._batch_started-=module.QUEUE_SECONDS+1
        self.assertFalse(self.view._check_budget())
        self.assertIsNone(self.view._active);self.assertFalse(self.view._waiting)
        self.assertIn('$x_39$',self.copy_all())
    def test_external_svg_and_oversized_vector_fall_back(self):
        self.view.append_message('bad','$x$');APP.processEvents()
        self.service.resolve(svg=b'<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.invalid/x"/></svg>')
        self.assertEqual(len(self.view._resources),0)
        self.assertIn('$x$',self.view.toPlainText())
    def test_long_formula_fits_and_opens_scrollable_source(self):
        self.view.append_message('long','$$x+x+x+x+x+x+x$$');APP.processEvents()
        self.service.resolve(width=1400);APP.processEvents()
        token=next(iter(self.view._tokens))
        cursor=self.view._find_token(token)
        self.assertLessEqual(cursor.charFormat().toImageFormat().width(),self.view.viewport().width())
        self.assertEqual(self.view.horizontalScrollBar().maximum(),0)
        cursor.setPosition(cursor.selectionStart())
        point=self.view.cursorRect(cursor).center()
        point.setX(point.x()+8)
        QTest.mouseClick(self.view.viewport(),Qt.MouseButton.LeftButton,pos=point)
        APP.processEvents()
        self.assertEqual(len(self.view._dialogs),1)
        self.assertEqual(self.view._dialogs[0].findChild(QPlainTextEdit).toPlainText(),'$$x+x+x+x+x+x+x$$')
        self.view.resize(210,480)
        wait_for(lambda:not self.view._resize_timer.isActive() and self.view.horizontalScrollBar().maximum()==0,2)
        self.assertEqual(self.view.horizontalScrollBar().maximum(),0)
        self.assertIn('$$x+x+x+x+x+x+x$$',self.copy_all())
    def test_shutdown_is_idempotent_and_plain_text_starts_no_worker(self):
        self.view.append_message('answer','simple words')
        APP.processEvents();self.assertEqual(self.service.calls,[])
        self.view.shutdown();self.view.shutdown()
        self.view.append_message('ignored','$x$');APP.processEvents()
        self.assertTrue(self.service.stopped);self.assertEqual(self.view.toPlainText(),'')
    def test_repeated_clear_and_trim_release_old_documents(self):
        initial=len(self.view.findChildren(QTextDocument))
        for index in range(20):
            self.view.append_message('clear',f'plain {index}')
            self.assertIn(f'plain {index}',self.copy_all())
            self.view.clear()
            APP.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        self.assertLessEqual(len(self.view.findChildren(QTextDocument)),max(initial,1))
        for index in range(module.MAX_MESSAGES+5):
            self.view.append_message('trim',f'plain {index}')
            APP.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        self.assertLessEqual(len(self.view.findChildren(QTextDocument)),max(initial,1))
        self.assertIn(f'plain {module.MAX_MESSAGES+4}',self.copy_all())


class RealMathTests(unittest.TestCase):
    def test_immediate_and_started_processes_are_reaped_on_shutdown(self):
        for wait_started in (False,True):
            with self.subTest(wait_started=wait_started):
                service=module._SidebarFormulaService()
                try:
                    service.render({'format':'latex','text':r'\frac{a}{b}','size':18,'color':'#263247'})
                    process=service.process
                    if wait_started:
                        self.assertTrue(process.waitForStarted(3000))
                        self.assertGreater(process.processId(),0)
                    else:
                        self.assertIn(process.state(),(QProcess.ProcessState.Starting,QProcess.ProcessState.Running))
                    started=time.monotonic()
                    service.shutdown()
                    wait_for(lambda:not service.retired,3)
                    self.assertIsNone(service.process)
                    self.assertLess(time.monotonic()-started,2.5)
                finally:
                    service.shutdown();service.deleteLater();APP.processEvents()

    def test_offline_formula_queue_and_failure_are_selectable(self):
        view=AiMathBrowser();view.resize(290,600);view.show()
        try:
            view.append_message('本页解释',r'行内公式 $E=mc^2$，特殊符号：\(\alpha+\beta\leq\infty\)。'+'\n'+
                r'$$\int_0^1 x^2\,dx=\frac{1}{3}$$'+'\n'+r'失败时保留 $\unknowncommand{x}$')
            beats=[];timer=QTimer();timer.timeout.connect(lambda:beats.append(1));timer.start(20)
            APP.processEvents()
            wait_for(lambda:view._active is None and not view._waiting)
            timer.stop()
            self.assertGreater(len(beats),3)
            self.assertEqual(len(view._resources),3)
            view.selectAll();view.copy();copied=APP.clipboard().text()
            self.assertIn(r'$E=mc^2$',copied)
            self.assertIn(r'$\unknowncommand{x}$',copied)
            self.assertEqual(view.horizontalScrollBar().maximum(),0)
        finally:
            view.shutdown();view.close();view.deleteLater();APP.processEvents()


def screenshot():
    from app import STYLE
    APP.setStyleSheet(STYLE)
    view=AiMathBrowser();view.resize(290,720);view.setWindowTitle('AI 公式侧栏验证')
    view.show()
    try:
        view.append_message('本页解释',r'能量与质量满足 $E=mc^2$。希腊字母和关系符号：\(\alpha+\beta\leq\infty\)。'+'\n\n'+
            r'定积分：$$\int_0^1 x^2\,dx=\frac{1}{3}$$'+'\n\n'+
            r'矩阵：\[\begin{pmatrix}a&b\\c&d\end{pmatrix}\]'+'\n\n'+
            '代码保持原文：`$not_math$`；转义美元：\\$5。\n\n'+
            r'长式（点击查看）：$$\sum_{i=1}^{n}\frac{a_i^2+b_i^2+c_i^2}{1+\sqrt{x_i^2+y_i^2+z_i^2}}=\frac{\alpha+\beta+\gamma+\delta}{1+\epsilon+\zeta}$$'+'\n\n'+
            r'失败仍可复制：$\unknowncommand{x}$')
        scale=view.devicePixelRatioF()
        view.grab().save(str(QA/f'math-before-render-dpr-{scale:g}.png'))
        APP.processEvents();wait_for(lambda:view._active is None and not view._waiting,35)
        QTest.qWait(150)
        view.verticalScrollBar().setValue(0)
        scale=view.devicePixelRatioF()
        path=QA/f'math-sidebar-dpr-{scale:g}.png'
        view.grab().save(str(path))
        report=dict(actual_dpr=scale,logical_size=[view.width(),view.height()],
            viewport_width=view.viewport().width(),rendered=len(view._resources),
            horizontal_scroll_max=view.horizontalScrollBar().maximum(),screenshot=str(path))
        (QA/f'math-sidebar-dpr-{scale:g}.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        print(json.dumps(report))
    finally:
        view.shutdown();view.close();APP.processEvents()


if __name__=='__main__':
    if '--screenshot' in sys.argv:screenshot()
    else:unittest.main()
