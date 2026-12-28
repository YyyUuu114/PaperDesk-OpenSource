"""Validate real icon resources, high-DPI selection and frozen asset lookup."""
from pathlib import Path
import os
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon, QImage
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from branding import ICON_SIZES, application_icon, asset_path


ROOT = Path(__file__).resolve().parents[1]


class BrandingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_master_and_pngs_are_valid_with_transparency(self):
        self.assertTrue(QSvgRenderer(str(asset_path('paperdesk.svg'))).isValid())
        for size in ICON_SIZES:
            with self.subTest(size=size):
                image = QImage(str(asset_path(f'paperdesk-{size}.png')))
                self.assertEqual(image.size(), QSize(size, size))
                self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
                self.assertEqual(image.pixelColor(size//2, size//2).alpha(), 255)
                # Both monogram colors must survive the smallest raster.
                colors = [image.pixelColor(x, y) for y in range(size) for x in range(size)] if size == 16 else []
                if colors:
                    self.assertTrue(any(c.red() > 220 and c.green() > 220 and c.alpha() > 240 for c in colors))
                    self.assertTrue(any(c.blue() > 220 and 120 < c.red() < 180 and c.alpha() > 240 for c in colors))

    def test_ico_frames_decode_and_match_png_assets(self):
        data = asset_path('paperdesk.ico').read_bytes()
        sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
        self.assertEqual(struct.unpack_from('<HHH', data), (0, 1, len(sizes)))
        for index, size in enumerate(sizes):
            width, height, colors, reserved, planes, bits, length, offset = struct.unpack_from('<BBBBHHII', data, 6+index*16)
            self.assertEqual((width or 256, height or 256, planes, bits), (size, size, 1, 32))
            payload = data[offset:offset+length]
            self.assertEqual(payload, asset_path(f'paperdesk-{size}.png').read_bytes())
            self.assertEqual(QImage.fromData(payload).size(), QSize(size, size))
        ico = QIcon(str(asset_path('paperdesk.ico')))
        self.assertEqual({s.width() for s in ico.availableSizes()}, set(sizes))
        for size in sizes:
            self.assertFalse(ico.pixmap(size, size).isNull())

    def test_qt_icon_supplies_real_high_dpi_rasters(self):
        icon = application_icon()
        self.assertFalse(icon.isNull())
        self.assertEqual({s.width() for s in icon.availableSizes()}, set(ICON_SIZES))
        for logical in (16, 24, 32, 48):
            for dpr in (1., 1.25, 1.5, 2., 1.5, 1.25, 1.):
                with self.subTest(logical=logical, dpr=dpr):
                    pixmap = icon.pixmap(QSize(logical, logical), dpr)
                    self.assertEqual(pixmap.width(), round(logical*dpr))
                    self.assertAlmostEqual(pixmap.devicePixelRatio(), dpr)

    def test_frozen_lookup_and_ico_fallback_do_not_depend_on_cwd(self):
        qa = ROOT / '.build' / 'qa' / 'branding'
        qa.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=qa) as directory:
            bundle = Path(directory)
            (bundle / 'assets').mkdir()
            shutil.copy2(asset_path('paperdesk.ico'), bundle / 'assets' / 'paperdesk.ico')
            previous = Path.cwd()
            try:
                os.chdir(bundle)
                self.assertEqual(asset_path('paperdesk.svg'), ROOT / 'assets' / 'paperdesk.svg')
                with patch.object(sys, 'frozen', True, create=True), patch.object(sys, '_MEIPASS', str(bundle), create=True):
                    self.assertEqual(asset_path('paperdesk.ico'), bundle / 'assets' / 'paperdesk.ico')
                    self.assertFalse(application_icon().pixmap(24, 24).isNull())
                    shutil.copy2(ROOT / 'assets' / 'paperdesk-32.png', bundle / 'assets' / 'paperdesk-32.png')
                    self.assertEqual(application_icon().availableSizes(), [QSize(32, 32)])
            finally:
                os.chdir(previous)


if __name__ == '__main__':
    unittest.main()
