"""Use actual image placements and searchable text layers without a raster pass."""
import unittest
import pymupdf as fitz
from scan_content import image_dominant


class ScanContentTests(unittest.TestCase):
    def setUp(self):
        doc = fitz.open()
        self.addCleanup(doc.close)
        self.page = doc.new_page(width=400, height=600)
        self.image = fitz.Pixmap(fitz.csGRAY, fitz.IRect(0, 0, 15, 15), False)
        self.image.clear_with(240)

    def put(self, rect):
        self.page.insert_image(rect, pixmap=self.image, keep_proportion=False)

    def test_tiles_header_footer_and_rotation(self):
        for i in range(4):
            self.put((40, 100 + i*100, 360, 200 + i*100))
        self.page.insert_text((80, 65), 'Formula sheet')
        self.page.insert_text((180, 560), 'Page 1 of 4')
        self.page.set_rotation(90)
        self.assertTrue(image_dominant(self.page))

    def test_readable_invisible_ocr(self):
        self.put(self.page.rect)
        self.assertTrue(image_dominant(self.page))
        self.page.insert_text((50, 250), 'A short readable OCR sentence', render_mode=3)
        self.assertFalse(image_dominant(self.page))

    def test_small_repeated_logo_and_text_only(self):
        self.assertFalse(image_dominant(self.page))
        for _ in range(9):
            self.put((40, 100, 190, 250))
        self.assertFalse(image_dominant(self.page))

    def test_crop_excludes_other_content(self):
        self.put((80, 140, 380, 500))
        self.page.insert_text((30, 40), 'Readable text outside crop')
        self.page.set_cropbox(fitz.Rect(80, 140, 380, 500))
        self.page.set_rotation(270)
        self.assertTrue(image_dominant(self.page))
