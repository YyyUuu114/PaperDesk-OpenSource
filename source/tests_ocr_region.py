"""Pixel-based checks for OCR crops from the rotated preview."""
import unittest

import pymupdf as fitz

from ocr_region import MAX_REGION_IMAGE_EDGE, render_region_png, validate_ocr_region


class OCRRegionTests(unittest.TestCase):
    def test_crop_keeps_only_selected_pixels_in_display_orientation(self):
        with fitz.open() as doc:
            page = doc.new_page(width=300, height=220)
            page.set_cropbox(fitz.Rect(40, 30, 280, 190))
            # The green background makes a whole-page render or a shifted crop
            # visible. An asymmetric red/blue region also detects a wrong rotation.
            page.draw_rect(page.rect, color=None, fill=(0, 1, 0))
            page.draw_rect(fitz.Rect(30, 40, 60, 60), color=None, fill=(1, 0, 0))
            page.draw_rect(fitz.Rect(60, 40, 90, 60), color=None, fill=(0, 0, 1))
            cases = (
                (0, (30, 40, 90, 60), (150, 50), ((0.25, 0.5), (0.75, 0.5))),
                (90, (100, 30, 120, 90), (50, 150), ((0.5, 0.25), (0.5, 0.75))),
                (180, (150, 100, 210, 120), (150, 50), ((0.75, 0.5), (0.25, 0.5))),
                (270, (40, 150, 60, 210), (50, 150), ((0.5, 0.75), (0.5, 0.25))),
            )
            for angle, display_rect, size, points in cases:
                with self.subTest(angle=angle):
                    page.set_rotation(angle)
                    pixmap = fitz.Pixmap(render_region_png(page, display_rect))
                    self.assertEqual((pixmap.width, pixmap.height), size)
                    self.assertFalse(pixmap.alpha)
                    colors = [pixmap.pixel(int(x * pixmap.width), int(y * pixmap.height))
                              for x, y in points]
                    self.assertEqual(colors, [(255, 0, 0), (0, 0, 255)])
                    self.assertNotIn(255, pixmap.samples[1::3])

    def test_rect_normalizes_and_clips_partially_outside_page(self):
        with fitz.open() as doc:
            page = doc.new_page(width=200, height=100)
            page.set_rotation(90)
            expected = fitz.Rect(0, 190, 20, 200)
            self.assertEqual(validate_ocr_region(page, (20, 215, -30, 190)), expected)
            pixmap = fitz.Pixmap(render_region_png(page, (20, 215, -30, 190)))
            self.assertEqual((pixmap.width, pixmap.height), (50, 25))

    def test_rejects_invalid_outside_and_small_regions(self):
        with fitz.open() as doc:
            page = doc.new_page(width=200, height=100)
            cases = [((201, 0, 220, 10), '页面内'), ((-10, 5, 1, 15), '太小'),
                     ((1, 1, 10, 2), '太小'), ((1, 1, 10, float('inf')), '无效'),
                     ((float('nan'), 1, 10, 20), '无效'), ((1, 2, 3), '无效')]
            for rect, message in cases:
                with self.subTest(rect=rect), self.assertRaisesRegex(ValueError, message):
                    render_region_png(page, rect)

    def test_fractional_clip_fits_requested_image_edge(self):
        with fitz.open() as doc:
            page = doc.new_page(width=2200, height=2500)
            rect = fitz.Rect(23.7, 187.3, 2121.4, 2401.2)
            pixmap = fitz.Pixmap(render_region_png(page, rect, image_edge=512))
            self.assertEqual(max(pixmap.width, pixmap.height), 512)
            self.assertLessEqual(pixmap.width * pixmap.height, 512**2)
            with self.assertRaisesRegex(ValueError, '图像长边'):
                render_region_png(page, rect, image_edge=MAX_REGION_IMAGE_EDGE + 1)


if __name__ == '__main__':
    unittest.main()
