"""Regenerate PaperDesk icons using the existing PySide6 dependency only.

Run from any directory. Optionally supply --contact-sheet PATH for a visual QA
sheet of actual QIcon raster requests at common desktop scale factors.
"""
from argparse import ArgumentParser
from pathlib import Path
import struct
import sys

from PySide6.QtCore import QSize, Qt, QBuffer, QIODevice
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication


SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256, 512, 1024)
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
ASSETS = Path(__file__).resolve().parent


def generate():
    renderer = QSvgRenderer(str(ASSETS / 'paperdesk.svg'))
    if not renderer.isValid():
        raise RuntimeError('Invalid SVG master')
    for size in SIZES:
        # Supersampling keeps diagonals/round corners stable at small sizes.
        image = QImage(size * 4, size * 4, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        renderer.render(painter)
        painter.end()
        image = image.scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
        if not image.save(str(ASSETS / f'paperdesk-{size}.png')):
            raise RuntimeError(f'Cannot write {size}px PNG')
    # ICO PNG entries are natively supported by Windows Vista and later.
    payloads = [(size, (ASSETS / f'paperdesk-{size}.png').read_bytes()) for size in ICO_SIZES]
    write_ico('paperdesk.ico', payloads)
    generate_pdf_icon()


def generate_pdf_icon():
    renderer = QSvgRenderer(str(ASSETS / 'paperdesk-pdf.svg'))
    if not renderer.isValid():
        raise RuntimeError('Invalid PDF icon SVG')
    frames = []
    for size in ICO_SIZES:
        image = QImage(size * 4, size * 4, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        renderer.render(painter)
        painter.end()
        frame = image.scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not frame.save(buffer, 'PNG'):
            raise RuntimeError('Cannot encode PDF icon')
        frames.append((size, bytes(buffer.data())))
    write_ico('paperdesk-pdf.ico', frames)


def write_ico(name, payloads):
    offset = 6 + 16 * len(payloads)
    directory = bytearray(struct.pack('<HHH', 0, 1, len(payloads)))
    for size, payload in payloads:
        directory.extend(struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0,
                                     1, 32, len(payload), offset))
        offset += len(payload)
    (ASSETS / name).write_bytes(directory + b''.join(data for _, data in payloads))


def contact_sheet(path):
    sys.path.insert(0, str(ASSETS.parent / 'source'))
    from branding import application_icon
    icon = application_icon()
    image = QImage(1200, 1000, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(QColor('#edf1f7'))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    def text(x, y, value, size=14, color='#263247'):
        painter.setFont(QFont('Segoe UI', size))
        painter.setPen(QColor(color))
        painter.drawText(x, y, value)

    text(40, 45, 'PaperDesk / PD monogram', 23)
    text(40, 75, 'One vector master. Shared shoulder, open lower return. No font dependency.')
    painter.fillRect(40, 100, 550, 300, QColor('#ffffff'))
    painter.fillRect(610, 100, 550, 300, QColor('#131c2c'))
    painter.drawPixmap(187, 110, icon.pixmap(256, 256))
    painter.drawPixmap(757, 110, icon.pixmap(256, 256))
    text(60, 385, 'LIGHT SURFACE', 11)
    text(630, 385, 'DARK SURFACE', 11, '#c3cedf')

    text(40, 438, 'Native pixel sizes / 100% scale', 17)
    for top, background, foreground in ((455, '#ffffff', '#263247'), (555, '#131c2c', '#c3cedf')):
        painter.fillRect(40, top, 1120, 90, QColor(background))
        for index, size in enumerate((16, 20, 24, 32, 40, 48, 64)):
            x = 95 + index * 155
            painter.drawPixmap(x, top + 8, icon.pixmap(size, size))
            text(x + 78, top + 41, str(size), 11, foreground)

    text(40, 688, 'Qt icon requests / 16 and 24 logical pixels', 17)
    painter.fillRect(40, 705, 720, 245, QColor('#ffffff'))
    for index, dpr in enumerate((1., 1.25, 1.5, 2.)):
        x = 70 + index * 175
        text(x, 740, f'{int(dpr * 100)}% / {int(96*dpr)} dpi', 11)
        for row, logical in enumerate((16, 24)):
            pm = icon.pixmap(QSize(logical, logical), dpr)
            physical = pm.width()
            pm.setDevicePixelRatio(1.)
            painter.drawPixmap(x, 765 + row * 80, pm)
            text(x + 48, 787 + row * 80, f'{logical} -> {physical}px', 10)
    painter.fillRect(780, 705, 380, 245, QColor('#e2e9f4'))
    text(805, 740, 'Pixel inspection / 6x', 12)
    for x, size in ((805, 16), (950, 24)):
        pm = icon.pixmap(size, size)
        painter.drawPixmap(x, 765, pm.scaled(size*6, size*6,
                           Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation))
        text(x, 935, f'{size}px / 6x', 10)
    painter.end()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path)):
        raise RuntimeError('Cannot save contact sheet')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--contact-sheet')
    args = parser.parse_args()
    app = QApplication.instance() or QApplication(sys.argv[:1])
    generate()
    if args.contact_sheet:
        contact_sheet(args.contact_sheet)
    print(f'Generated {len(SIZES)} PNGs and {len(ICO_SIZES)} ICO frames from paperdesk.svg')
