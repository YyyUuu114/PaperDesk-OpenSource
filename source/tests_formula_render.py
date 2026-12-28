"""Offline regression tests for equation conversion and its process boundary."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf as fitz
from PySide6.QtCore import QCoreApplication, QEvent, QMimeData, QProcess
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from formula_render import (MAX_SOURCE, read_formula_clipboard, render_formula,
                            validated_mathml, _normalize_accent_superscripts)
from formula_service import FormulaService


SOURCE = Path(__file__).resolve().parent
QT = QApplication.instance() or QApplication([])
MATHML = '<math xmlns="http://www.w3.org/1998/Math/MathML"><mfrac><mi>α</mi><mn>2</mn></mfrac></math>'
OFFICE_ANNOTATED_MATHML = (
    '<math xmlns="http://www.w3.org/1998/Math/MathML" '
    'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
    '<semantics><msup><mi>x</mi><mn>2</mn></msup><annotation-xml encoding="application/omml+xml">'
    '<m:oMath><m:r><m:t>x²</m:t></m:r></m:oMath></annotation-xml></semantics></math>'
)
SUM = r'\sum_{i=1}^n \frac{x_i^2}{\sqrt{1+x_i}}'
MATRIX = r'\begin{pmatrix}1 & 2 \\ 3 & 4\end{pmatrix}'
UNICODEMATH = '(a+b)/√(a^2+b^2)'
COLOR = '#273c54'
OFFICE_MATHML = 'application/x-qt-windows-mime;value="MathML Presentation"'
ENTITY_XML = ('<!DOCTYPE math [<!ENTITY marker SYSTEM "file:///paperdesk-qa-sentinel">]>'
              '<math><mi>&marker;</mi></math>')


class FormulaRenderTests(unittest.TestCase):
    def test_accent_single_glyph_superscripts_match_unbraced_layout(self):
        import ziamath
        math_class = ziamath.Math
        for text, reference in ((r'\hat{y}^{i}', r'\hat{y}^i'),
                                (r'{\hat{y}}^{i}', r'{\hat{y}}^i'),
                                (r'\hat{y}_{k}^{i}', r'\hat{y}_{k}^i'),
                                (r'\hat{y}^{2}', r'\hat{y}^2')):
            with self.subTest(text=text):
                actual = []
                def capture(*args, **kwargs):
                    result = math_class(*args, **kwargs)
                    actual.append(result)
                    return result
                with patch('ziamath.Math', side_effect=capture):
                    rendered = render_formula({'format':'latex','text':text,'size':36})
                    render_formula({'format':'latex','text':reference,'size':36})
                self.assertEqual(rendered.source['text'], text)
                self.assertIn('^', rendered.source['mathml'])
                tree = ET.fromstring(rendered.source['mathml'])
                script = next(n for n in tree.iter() if n.tag in {'msup','msubsup'})
                self.assertIn(script[-1].tag, {'mi','mn'})
                def find_script(node):
                    if getattr(node,'mtag',None) in {'msup','msubsup'}:
                        return node
                    for child in getattr(node,'nodes',[]):
                        result = find_script(child)
                        if result is not None:
                            return result
                observed, expected = (find_script(m.node) for m in actual)
                self.assertAlmostEqual(observed.nodexy[-1][0], expected.nodexy[-1][0])
                self.assertAlmostEqual(observed.nodexy[-1][1], expected.nodexy[-1][1])
                self.assertAlmostEqual(observed.nodexy[-1][1], -12.96, places=4)

    def test_nonaccent_compound_and_styled_scripts_are_unchanged(self):
        from latex2mathml.converter import convert
        expressions = (r'(x+y)^{2}', SUM, r'\hat{y}^{i+j}', r'\hat{y}^{12}',
                       r'\hat{y}_{k}^{i+j}', r'\overset{a}{y}^{i}')
        trees = [validated_mathml(convert(text, display='block')) for text in expressions]
        trees.extend(validated_mathml(text) for text in (
            '<math><msup><mover accent="true"><mi>y</mi><mo>^</mo></mover>'
            '<mrow mathcolor="#ff0000"><mi>i</mi></mrow></msup></math>',
            '<math><msup><mrow mathcolor="#ff0000"><mover accent="true"><mi>y</mi><mo>^</mo>'
            '</mover></mrow><mrow><mi>i</mi></mrow></msup></math>'))
        for tree in trees:
            with self.subTest(mathml=ET.tostring(tree,encoding='unicode')):
                before = ET.tostring(tree)
                _normalize_accent_superscripts(tree)
                self.assertEqual(ET.tostring(tree), before)

    def test_each_source_format_produces_a_nonempty_vector_pdf_and_preserves_source(self):
        cases = (('latex', SUM, 'munderover'), ('latex', MATRIX, 'mtable'),
                 ('mathml', MATHML, 'mfrac'), ('unicodemath', UNICODEMATH, 'mfrac'),
                 ('mathml', OFFICE_ANNOTATED_MATHML, 'msup'))
        expected_color = tuple(component / 255 for component in (39, 60, 84))
        for kind, text, structure in cases:
            with self.subTest(kind=kind, structure=structure):
                rendered = render_formula({'format': kind, 'text': text, 'size': 24, 'color': COLOR})
                self.assertEqual(rendered.source['format'], kind)
                self.assertEqual(rendered.source['text'], text)
                self.assertEqual(rendered.source['size'], 24)
                self.assertEqual(rendered.source['color'], COLOR)
                self.assertEqual(rendered.source['renderer'], 'ziamath')
                math = ET.fromstring(rendered.source['mathml'])
                self.assertTrue(any(node.tag == structure for node in math.iter()), rendered.source['mathml'])
                self.assertFalse(any(node.tag in {'annotation-xml', 'oMath'} for node in math.iter()))
                self.assertEqual(ET.fromstring(rendered.svg_bytes).tag.rsplit('}', 1)[-1], 'svg')
                self.assertGreater(rendered.width, 0)
                self.assertGreater(rendered.height, 0)
                with fitz.open(stream=rendered.pdf_bytes, filetype='pdf') as pdf:
                    self.assertEqual(len(pdf), 1)
                    page = pdf[0]
                    self.assertAlmostEqual(page.rect.width, rendered.width, delta=0.01)
                    self.assertAlmostEqual(page.rect.height, rendered.height, delta=0.01)
                    self.assertFalse(page.get_images(full=True))
                    fills = [path['fill'] for path in page.get_drawings() if path['fill']]
                    self.assertTrue(any(len(fill) == 3 and all(
                        abs(actual - expected) < 0.01 for actual, expected in zip(fill, expected_color)
                    ) for fill in fills), 'Expected colored vector paths in the PDF')

    def test_invalid_drafts_fail_before_emitting_a_render(self):
        for changes in ({'text': ''}, {'text': 'x' * (MAX_SOURCE + 1)}, {'text': 'x\x00y'},
                        {'format': 'omml'}, {'size': 5}, {'size': 145}, {'size': float('nan')},
                        {'color': '#111'}, {'color': 'red'}):
            with self.subTest(fields=tuple(changes)):
                with self.assertRaises(ValueError):
                    render_formula({'format': 'latex', 'text': 'x=1', 'size': 24, **changes})

    def test_mathml_rejects_external_resources_and_unsupported_structures(self):
        cases = (
            (ENTITY_XML, '外部实体'),
            ('<math><mi href="file:///paperdesk-qa-sentinel">x</mi></math>', '外部资源'),
            ('<math><mstyle style="fill: URL(urn:paperdesk-qa-sentinel)"><mi>x</mi></mstyle></math>', '外部资源'),
            ('<math><merror><mi>x</mi></merror></math>', '不支持 MathML'),
            ('<math dir="rtl"><mi>x</mi></math>', '从右向左'),
            ('<math><mi>x</math>', '结构不完整'),
            ('<math>' + '<mrow>' * 50 + '<mi>x</mi>' + '</mrow>' * 50 + '</math>', '嵌套过深'),
        )
        for index, (text, message) in enumerate(cases):
            with self.subTest(case=index):
                with self.assertRaisesRegex(ValueError, message):
                    render_formula({'format': 'mathml', 'text': text})

    def test_unsupported_latex_command_and_missing_glyph_are_errors(self):
        with self.assertRaisesRegex(ValueError, '无法识别的 LaTeX 命令'):
            render_formula({'format': 'latex', 'text': r'\paperdeskunsupported{x}'})
        with self.assertRaisesRegex(ValueError, r'不支持字符 U\+10FFFD'):
            render_formula({'format': 'mathml', 'text': '<math><mtext>\U0010fffd</mtext></math>'})


class FormulaClipboardTests(unittest.TestCase):
    def test_office_mathml_mime_preserves_utf16le_with_or_without_bom(self):
        for bom in (b'', b'\xff\xfe'):
            for prefix in ('', ' ', '\t', '\r\n'):
                with self.subTest(bom=bool(bom), prefix=prefix):
                    text = prefix + OFFICE_ANNOTATED_MATHML
                    mime = QMimeData()
                    mime.setText(r'\frac{fallback}{must-not-win}')
                    mime.setData(OFFICE_MATHML, bom + (text + '\0').encode('utf-16-le'))
                    self.assertEqual(read_formula_clipboard(mime), ('mathml', text))

    def test_utf8_mathml_mime_accepts_short_text_with_or_without_terminator(self):
        text = '<math><mi>α</mi></math>'
        for mime_name in ('application/mathml+xml', OFFICE_MATHML):
            for terminator in ('', '\0'):
                with self.subTest(mime=mime_name, terminated=bool(terminator)):
                    mime = QMimeData()
                    mime.setData(mime_name, (text + terminator).encode('utf-8'))
                    self.assertEqual(read_formula_clipboard(mime), ('mathml', text))

    def test_plain_text_clipboard_recognizes_formats_and_rejects_raw_omml(self):
        mime = QMimeData()
        self.assertIsNone(read_formula_clipboard(mime))
        for kind, text in (('latex', SUM), ('unicodemath', UNICODEMATH), ('mathml', MATHML)):
            with self.subTest(kind=kind):
                mime.setText('  ' + text + '\n')
                self.assertEqual(read_formula_clipboard(mime), (kind, text))
        mime.setText('<m:oMath xmlns:m="urn:paperdesk-qa-math"/>')
        with self.assertRaisesRegex(ValueError, 'MathML 或线性格式'):
            read_formula_clipboard(mime)

    def test_office_mathml_checks_external_entities_and_mime_size(self):
        mime = QMimeData()
        mime.setData(OFFICE_MATHML, ENTITY_XML.encode('utf-16-le'))
        with self.assertRaisesRegex(ValueError, '外部实体'):
            read_formula_clipboard(mime)
        mime.setData(OFFICE_MATHML, b'x' * (MAX_SOURCE * 4 + 1))
        with self.assertRaisesRegex(ValueError, '剪贴板公式过长'):
            read_formula_clipboard(mime)


class FormulaProcessTests(unittest.TestCase):
    def setUp(self):
        self.service = FormulaService()
        self.ready = []
        self.failed = []
        self.service.ready.connect(lambda serial, result: self.ready.append((serial, result)))
        self.service.failed.connect(lambda serial, message: self.failed.append((serial, message)))
        self.addCleanup(self.shutdown)

    def shutdown(self):
        self.service.shutdown()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def wait_until(self, predicate):
        deadline = monotonic() + 12
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate(), 'Timed out waiting for the formula process')

    def wait_for_start(self, process):
        if process.state() == QProcess.ProcessState.Starting:
            self.assertTrue(process.waitForStarted(3000))
        self.assertEqual(process.state(), QProcess.ProcessState.Running)

    def test_cancel_live_process_then_restart_delivers_only_current_serial(self):
        first = self.service.render({'format': 'latex', 'text': SUM})
        process = self.service.process
        finished = []
        process.finished.connect(lambda code, status: finished.append(status))
        self.wait_for_start(process)
        self.service.cancel()
        second = self.service.render({'format': 'unicodemath', 'text': UNICODEMATH})
        self.assertGreater(second, first)
        self.wait_until(lambda: self.ready and finished and not self.service.retired)
        self.assertEqual([serial for serial, _ in self.ready], [second])
        self.assertFalse(self.failed)
        self.assertEqual(self.ready[0][1].source['text'], UNICODEMATH)
        self.assertIsNone(self.service.process)

    def test_worker_parse_failure_and_follow_up_render_keep_distinct_serials(self):
        first = self.service.render({'format': 'mathml', 'text': ENTITY_XML})
        self.wait_until(lambda: self.failed)
        self.assertEqual(len(self.failed), 1)
        self.assertEqual(self.failed[0][0], first)
        self.assertIn('外部实体', self.failed[0][1])
        self.assertFalse(self.ready)
        second = self.service.render({'format': 'mathml', 'text': MATHML})
        self.wait_until(lambda: self.ready)
        self.assertEqual([serial for serial, _ in self.ready], [second])
        self.assertEqual(self.ready[0][1].source['text'], MATHML)

    def test_timeout_reaps_actual_process_and_delivers_one_failure(self):
        serial = self.service.render({'format': 'latex', 'text': SUM})
        process = self.service.process
        finished = []
        process.finished.connect(lambda code, status: finished.append(status))
        self.wait_for_start(process)
        self.assertEqual(process.timer.interval(), 10_000)
        process.timer.start(0)
        self.wait_until(lambda: self.failed and finished and not self.service.retired)
        self.assertEqual([failed_serial for failed_serial, _ in self.failed], [serial])
        self.assertIn('渲染超时', self.failed[0][1])
        self.assertFalse(self.ready)
        self.assertIsNone(self.service.process)

    def test_oversized_final_chunk_fails_once_and_keeps_reentrant_retry(self):
        process = SimpleNamespace(serial=self.service.serial, buffer=bytearray(18_000_000),
                                  readAllStandardOutput=Mock(return_value=b'x'), timer=Mock(),
                                  state=Mock(return_value=QProcess.ProcessState.NotRunning),
                                  kill=Mock(), waitForFinished=Mock(), deleteLater=Mock())
        self.service.process = process
        retries = []

        def retry(_serial, _message):
            retries.append(self.service.render({'format': 'latex', 'text': 'x^2+1'}))

        self.service.failed.connect(retry)
        self.service._finished(process, 0)
        self.wait_until(lambda: self.ready)
        self.assertEqual(len(retries), 1)
        self.assertEqual([serial for serial, _ in self.failed], [process.serial])
        self.assertIn('输出过大', self.failed[0][1])
        self.assertEqual([serial for serial, _ in self.ready], retries)
        process.deleteLater.assert_called_once_with()
        self.assertFalse(self.service.retired)

    def test_source_launcher_dispatches_formula_worker_without_opening_the_main_window(self):
        draft = json.dumps({'format': 'latex', 'text': 'x^2+1'}) + '\n'
        result = subprocess.run([sys.executable, str(SOURCE / 'launcher.py'), '--formula-worker'],
                                input=draft.encode('ascii'), capture_output=True, timeout=12, check=True)
        payload = json.loads(result.stdout)
        self.assertEqual(payload['source']['text'], 'x^2+1')
        self.assertTrue(base64.b64decode(payload['pdf'], validate=True).startswith(b'%PDF-'))
