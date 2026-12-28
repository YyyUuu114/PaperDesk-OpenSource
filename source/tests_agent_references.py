from pathlib import Path
import tempfile
import unittest

from agent_references import find_references


class PageReferenceTests(unittest.TestCase):
    def test_cross_page_definition_ranks_first_and_cache_is_reused(self):
        pages = [(1, 'The stator has mutual inductance.'),
                 (3, 'Mutual\ninductance is defined as flux linkage per unit current.'),
                 (7, 'Measurement of mutual inductance at the terminals.')]
        with tempfile.TemporaryDirectory() as tmp:
            index = Path(tmp) / 'pages.sqlite'
            hits = find_references(index, iter(pages), ['Mutual inductance'], origin_page=1)
            self.assertEqual([h['page'] for h in hits], [3, 7, 1])
            self.assertIn('flux linkage', hits[0]['text'])
            def no_second_scan():
                raise AssertionError('Reopened PDF')
                yield
            self.assertEqual(find_references(index, no_second_scan(), ['MUTUAL INDUCTANCE'],
                                             origin_page=1), hits)

    def test_no_query_cost_exact_short_terms_and_document_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = [Path(tmp) / (n + '.sqlite') for n in 'ab']
            self.assertEqual(find_references(a, None, []), [])
            self.assertFalse(a.exists())
            rows = [(4, 'AC voltage 电流'), (6, 'accurate voltage'), (9, '电流是指电荷的定向移动。')]
            self.assertEqual([h['page'] for h in find_references(a, rows, ['AC'])], [4])
            self.assertEqual(find_references(a, [], ['电流'])[0]['page'], 9)
            self.assertEqual(find_references(b, [(1, 'Other document.')], ['电流']), [])

    def test_interrupted_index_does_not_publish_partial_data(self):
        def interrupted():
            yield 1, 'page one'
            raise ValueError('source changed')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'pages.sqlite'
            with self.assertRaises(ValueError):
                find_references(path, interrupted(), ['voltage'])
            self.assertFalse(list(Path(tmp).iterdir()))

    def test_normalized_offsets_keep_original_text_and_math(self):
        text = 'ﬃ' * 350 + ' 电流 𝑥² = μ ReferenceMarker。'
        composed = 'e\u0301' * 360 + ' RareNeedle。'
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'pages.sqlite'
            rows = [(1, text), (2, composed)]
            for term, source, original, page in [
                ('ReferenceMarker', text, 'ReferenceMarker', 1),
                ('x2 = μ', text, '𝑥² = μ', 1),
                ('电流', text, '电流', 1),
                ('RareNeedle', composed, 'RareNeedle', 2)
            ]:
                with self.subTest(term=term):
                    result, = find_references(db, rows, [term])
                    self.assertEqual(result['page'], page)
                    self.assertIn(result['text'], source)
                    self.assertIn(original, result['text'])
                    self.assertLessEqual(len(result['text']), 490)

    def test_invalid_tags_do_no_io_and_valid_mixed_query_ranks_other_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'pages.sqlite'
            bad = [None, {'term': 'voltage'}, '\x00bad', 'x\udfffz', '\r\n']
            self.assertEqual(find_references(db, None, bad), [])
            self.assertFalse(db.exists())
            pages = [(1, '电流 RareTag'), (2, '电流 RareTag'), (3, '电流测量'), (4, 'None')]
            hits = find_references(db, pages, [*bad, '电流', 'RareTag'], origin_page=1)
            self.assertEqual([h['page'] for h in hits], [2, 3, 1])
            self.assertIn('RareTag', hits[0]['text'])
            self.assertEqual(find_references(db, [], ['None'], origin_page=4)[0]['page'], 4)
