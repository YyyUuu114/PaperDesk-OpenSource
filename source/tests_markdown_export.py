"""Reading order and fallback checks for page bodies used by Markdown export."""
import unittest

import pymupdf as fitz

from markdown_export import markdown_page_text


class MarkdownExportTests(unittest.TestCase):
    def setUp(self):
        self.doc = fitz.open()
        self.addCleanup(self.doc.close)
        self.page = self.doc.new_page(width=730, height=840)

    def text(self, x, y, value, size=12):
        self.page.insert_text((x, y), value, fontsize=size)

    def assert_in_order(self, output, *values):
        self.assertEqual([output.count(value) for value in values], [1] * len(values))
        index = [output.index(value) for value in values]
        self.assertEqual(index, sorted(index))

    def test_two_columns_follow_an_offset_gutter_instead_of_page_middle(self):
        left = [f'Left {name} holds text.' for name in ('alpha', 'bravo', 'charlie', 'delta', 'echo')]
        right = [f'Right {name} starts at the gutter and continues beyond the page center.'
                 for name in ('alpha', 'bravo', 'charlie', 'delta', 'echo')]
        for index, (a, b) in enumerate(zip(left, right)):
            self.text(251, 76 + 20 * index, b)
            self.text(56, 76 + 20 * index, a)
        baseline = self.page.get_text(sort=True)
        self.assertLess(baseline.index(right[0]), baseline.index(left[-1]))
        for angle in (0, 90, 180, 270):
            self.page.set_rotation(angle)
            output = markdown_page_text(self.page)
            self.assert_in_order(output, *left, *right)
            self.assertTrue(all(not ('Left' in line and 'Right' in line) for line in output.splitlines()))

    def test_wide_paragraph_and_centered_heading_separate_two_column_bands(self):
        title = 'A wide main title across the ordinary reading lanes'
        intro = 'The opening is a single column sentence and continues across both future lanes.'
        bridge = 'Overview'
        wide_body = 'This full-width paragraph belongs between the upper and lower text columns.'
        foot = 'A full-width closing statement outside the ordinary two-column body bands.'
        self.text(73, 56, title, 17)
        self.text(56, 95, intro)
        self.text(305, 228, bridge)
        self.text(56, 252, wide_body)
        self.text(56, 417, foot)
        upper_left = [f'Upper left {i} stays in one column.' for i in range(5)]
        upper_right = [f'Upper right {i} stays in another column.' for i in range(5)]
        lower_left = [f'Lower left {i} is read from top to bottom.' for i in range(5)]
        lower_right = [f'Lower right {i} is read after the left column.' for i in range(5)]
        for index in range(5):
            self.text(374, 127 + 17 * index, upper_right[index])
            self.text(56, 127 + 17 * index, upper_left[index])
            self.text(56, 291 + 18 * index, lower_left[index])
            self.text(374, 291 + 18 * index, lower_right[index])
        output = markdown_page_text(self.page)
        self.assert_in_order(output, title, intro, *upper_left, *upper_right, bridge, wide_body,
                             *lower_left, *lower_right, foot)

    def test_full_width_figure_labels_do_not_create_a_separate_prose_column(self):
        labels = ('Encoder', 'Classifier', 'Layer left', 'Layer right')
        for y, left, right in ((55, labels[0], labels[1]), (70, labels[2], labels[3])):
            self.text(56, y, left)
            self.text(374, y, right)
        caption = 'Figure 1. The full-width example with a descriptive caption across the gutter.'
        self.text(56, 101, caption)
        left = [f'An independent paragraph under the caption on the left row {i}.' for i in range(5)]
        right = [f'Another independent paragraph in the right text lane row {i}.' for i in range(5)]
        for index, (a, b) in enumerate(zip(left, right)):
            self.text(56, 144 + 18 * index, a, size=10)
            self.text(374, 144 + 18 * index, b, size=10)
        self.assert_in_order(markdown_page_text(self.page), *labels, caption, *left, *right)

    def test_single_column_and_short_author_grid_keep_original_text_extraction(self):
        self.text(85, 55, 'Short Name One')
        self.text(373, 55, 'Short Name Two')
        self.text(85, 74, 'Research group A')
        self.text(372, 74, 'Research group B')
        for index in range(7):
            self.text(56, 150 + index * 18,
                      f'This is one regular paragraph line {index} that crosses the middle of the sheet.')
        self.assertEqual(markdown_page_text(self.page), self.page.get_text(sort=True))

    def test_pending_ocr_is_preserved_including_corrected_unicode(self):
        self.text(56, 130, 'Native text if OCR is absent.')
        self.assertEqual(markdown_page_text(self.page, ocr_lines=[]), self.page.get_text(sort=True))
        self.assertEqual(markdown_page_text(self.page, ocr_lines=[{'text': '已校对 α²', 'rect': [5, 5, 20, 20]},
                                                                {'text': '另一个完整行'}]),
                         '已校对 α²\n另一个完整行')

    def test_blank_page_leaves_the_empty_message_to_the_exporter(self):
        self.assertEqual(markdown_page_text(self.page), '')


if __name__ == '__main__':
    unittest.main()
