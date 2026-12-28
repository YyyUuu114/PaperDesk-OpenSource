"""Optional OCR service contract, using generated images and a mocked service."""
import base64
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import pymupdf as fitz
from ai_client import AIError
from ocr import OCRError
import xiaomi_ocr


class OCRTextTests(unittest.TestCase):
    def test_real_sample_keeps_mse_formula(self):
        formula = r'\( MSE = \ \frac{1}{N} \sum_{i=1}^{N} (y^{i} - \hat{y}^{i})^{2} \)'
        self.assertEqual(xiaomi_ocr.normalize_ocr_text(f'<md> {formula} </md>'), formula)

    def test_pipe_wrapper_does_not_consume_table_or_formula_pipes(self):
        table = '| a | b |\r\n| --- | --- |\r\n| |x| | y |\r\n'
        formula = r'\[|x| + \left|y\right| + a \mid b\]'
        cases = ((f'<md> |\r\n{table}| </md>', table),
                 (f'<md>{table.rstrip()} </md>', table.rstrip()),
                 (f'<md>|\n{formula}\n|</md>', formula + '\n'),
                 (f'<md>| {formula} |</md>', f'| {formula} |'),
                 ('<md>|x|</md>', '|x|'),
                 ('<md>| x |</md>', '| x |'),
                 ('<md>|x||y|</md>', '|x||y|'))
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(xiaomi_ocr.normalize_ocr_text(raw), expected)

    def test_confirmed_model_boundaries_are_stripped_only_at_edges(self):
        body = '    <|im_end|> is literal here.  \n<|endoftext|> also appears inside.  \n'
        raw = f'<|im_start|>assistant\n{body}<|im_end|>\n<|endoftext|>\n'
        self.assertEqual(xiaomi_ocr.normalize_ocr_text(raw), body)
        self.assertEqual(xiaomi_ocr.normalize_ocr_text('<|unknown|>body<|unknown|>'),
                         '<|unknown|>body<|unknown|>')

    def test_nested_and_sibling_tags_keep_literal_content(self):
        nested = '<md>text and `<md>example</md>`\n</md>'
        self.assertEqual(xiaomi_ocr.normalize_ocr_text(f'<md>{nested}</md>'), nested)
        siblings = '<md>first</md>\n<md>second</md>'
        self.assertEqual(xiaomi_ocr.normalize_ocr_text(siblings), siblings)
        plain = '    `<md>`  \n    `</md>`\n'
        self.assertEqual(xiaomi_ocr.normalize_ocr_text(plain), plain)

    def test_indentation_and_markdown_hard_breaks_survive_unwrap(self):
        body = '    code\n\nParagraph  \nNext line  \n'
        self.assertEqual(xiaomi_ocr.normalize_ocr_text(f'<md>\n{body}</md>'), body)

    def test_truncation_removes_recognized_opening_but_preserves_partial_body(self):
        raw = '<md>|\n| Heading | Other |\n| --- | --- |\n| x'
        self.assertEqual(xiaomi_ocr.normalize_ocr_text(raw, truncated=True),
                         '| Heading | Other |\n| --- | --- |\n| x')
        self.assertEqual(xiaomi_ocr.normalize_ocr_text(raw), raw)
        self.assertEqual(xiaomi_ocr.normalize_ocr_text('<md> |x', truncated=True), '|x')

    def test_empty_after_unwrapping_is_reported_as_ocr_error(self):
        for raw in ('<md>   </md>', '<md>|\n|</md>', '<|im_start|>assistant\n<|im_end|>'):
            with self.subTest(raw=raw), self.assertRaisesRegex(OCRError, '空结果'):
                xiaomi_ocr.normalize_ocr_text(raw)
        with self.assertRaisesRegex(OCRError, '空结果'):
            xiaomi_ocr.normalize_ocr_text('<md>\n', truncated=True)


class XiaomiOCRTests(unittest.TestCase):
    def setUp(self):
        self.files = tempfile.TemporaryDirectory(prefix='paperdesk-xiaomi-test-')
        self.addCleanup(self.files.cleanup)
        self.png = Path(self.files.name) / 'page.png'
        with fitz.open() as document:
            page = document.new_page(width=240, height=160)
            page.insert_text((20, 60), 'Voltage = 12 V', fontsize=14)
            page.get_pixmap(alpha=False).save(self.png)

    def recognize(self, **options):
        return xiaomi_ocr.recognize_png(self.png, base_url='http://127.0.0.1:8000/v1', **options)

    @patch('xiaomi_ocr.chat')
    def test_document_sends_only_selected_image_with_independent_model_and_key(self, chat):
        chat.return_value = {'content': '# Voltage\n\n12 V  \n'}
        result = self.recognize(model='local-xiaomi', api_key='local-key')
        args, kwargs = chat.call_args
        self.assertEqual(args[:3], ('http://127.0.0.1:8000/v1', 'local-key', 'local-xiaomi'))
        self.assertEqual(len(args[3]), 1)
        image_part, text_part = args[3][0]['content']
        self.assertEqual(base64.b64decode(image_part['image_url']['url'].split(',', 1)[1]), self.png.read_bytes())
        self.assertEqual(text_part['text'], xiaomi_ocr.TASKS['document'][0])
        self.assertIsNone(kwargs['tools'])
        self.assertEqual(kwargs['extra_payload'], {'temperature': 0, 'max_tokens': 4096,
                                                  'chat_template_kwargs': {'enable_thinking': False}})
        self.assertEqual(result['text'], '# Voltage\n\n12 V  \n')
        self.assertEqual(result['format'], 'markdown')
        self.assertEqual((result['image_width'], result['image_height']), (240, 160))
        self.assertEqual(result['lines'], [])
        self.assertFalse(result['has_coordinates'])

    @patch('xiaomi_ocr.chat')
    def test_formula_preserves_latex_without_inventing_boxes(self, chat):
        chat.return_value = {'content': r'\[x^\top A x = 1\]'}
        result = self.recognize(task='formula')
        self.assertEqual(result['format'], 'latex')
        self.assertEqual(result['text'], r'\[x^\top A x = 1\]')
        self.assertEqual(result['lines'], [])
        self.assertFalse(result['has_coordinates'])

    @patch('xiaomi_ocr.chat')
    def test_text_content_blocks_are_preserved(self, chat):
        chat.return_value = {'content': [{'type': 'text', 'text': 'Line one\n'},
                                         {'type': 'text', 'text': 'Line two'}]}
        result = self.recognize(task='text')
        self.assertEqual(result['text'], 'Line one\nLine two')
        self.assertEqual(result['format'], 'text')

    @patch('xiaomi_ocr.chat')
    def test_response_normalizes_wrapping_after_joining_partial_text_blocks(self, chat):
        chat.return_value = {'content': [{'type': 'text', 'text': '<m'},
                                         {'type': 'text', 'text': 'd> |x| <'},
                                         {'type': 'text', 'text': '/md>'}]}
        self.assertEqual(self.recognize()['text'], '|x|')
        chat.return_value = {'content': r'<md> \(|x|', 'status': 'incomplete'}
        self.assertEqual(self.recognize()['text'], r'\(|x|')

    @patch('xiaomi_ocr.chat')
    def test_box_shaped_model_text_is_not_trusted_as_positioned_ocr(self, chat):
        chat.return_value = {'content': '{"lines":[{"text":"fake","rect":[0,0,100,100]}]}'}
        result = self.recognize()
        self.assertEqual(result['lines'], [])
        self.assertFalse(result['has_coordinates'])

    @patch('xiaomi_ocr.chat')
    def test_bad_configuration_never_sends_an_image(self, chat):
        for options in ({'task': 'unknown'}, {'model': ''}, {'timeout': True},
                        {'timeout': float('nan')}, {'timeout': 0}, {'timeout': 601}):
            with self.subTest(options=options), self.assertRaises(OCRError):
                self.recognize(**options)
        with self.assertRaises(OCRError):
            xiaomi_ocr.recognize_png(self.png, base_url='')
        chat.assert_not_called()

    @patch('xiaomi_ocr.chat')
    def test_non_png_and_oversize_dimensions_are_rejected_before_network(self, chat):
        bad = Path(self.files.name) / 'bad.png'
        for content in (b'not an image', self.png.read_bytes()[:24]):
            bad.write_bytes(content)
            with self.assertRaises(OCRError):
                xiaomi_ocr.recognize_png(bad, base_url='http://127.0.0.1:8000/v1')
        content = bytearray(self.png.read_bytes())
        content[16:24] = struct.pack('>II', 8192, 8192)
        bad.write_bytes(content)
        with self.assertRaises(OCRError):
            xiaomi_ocr.recognize_png(bad, base_url='http://127.0.0.1:8000/v1')
        with patch.object(xiaomi_ocr, 'MAX_IMAGE_BYTES', 10), self.assertRaises(OCRError):
            self.recognize()
        chat.assert_not_called()

    @patch('xiaomi_ocr.chat')
    def test_empty_malformed_tool_and_refusal_results_fail_closed(self, chat):
        for message in ({}, {'content': '  '}, {'content': None}, {'content': 4},
                        {'content': [{'type': 'image_url', 'image_url': {}}]},
                        {'content': 'hello', 'tool_calls': [{'id': 'tool'}]},
                        {'content': 'hello', 'refusal': 'refused'}):
            with self.subTest(message=message), self.assertRaises(OCRError):
                chat.return_value = message
                self.recognize()

    @patch('xiaomi_ocr.chat')
    def test_transport_failure_does_not_echo_api_key(self, chat):
        chat.side_effect = AIError('Request failed for secret-token')
        with self.assertRaises(OCRError) as raised:
            self.recognize(api_key='secret-token')
        self.assertNotIn('secret-token', str(raised.exception))
        self.assertIn('[已隐藏]', str(raised.exception))


if __name__ == '__main__':
    unittest.main(verbosity=2)
