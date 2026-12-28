"""Small, resolution-independent ribbon symbols drawn on a 24-unit grid."""
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QIconEngine, QPainter, QPainterPath, QPen, QPixmap


def _symbol(p, name, disabled):
    def line(*points):
        path = QPainterPath(QPointF(*points[0]))
        for point in points[1:]:
            path.lineTo(*point)
        p.drawPath(path)

    def box(x, y, w, h, radius=1):
        p.drawRoundedRect(QRectF(x, y, w, h), radius, radius)

    def document():
        line((5, 21), (5, 3), (14, 3), (19, 8), (19, 21), (5, 21))
        line((14, 3), (14, 8), (19, 8))

    def arrow(x, y, direction):
        if direction == 'up':
            line((x, y + 5), (x, y - 5))
            line((x - 4, y - 1), (x, y - 5), (x + 4, y - 1))
        else:
            line((x, y - 5), (x, y + 5))
            line((x - 4, y + 1), (x, y + 5), (x + 4, y + 1))

    def text():
        line((7, 7), (17, 7)); line((12, 7), (12, 18)); line((9, 18), (15, 18))

    def corners():
        for points in (((3, 8), (3, 3), (8, 3)), ((16, 3), (21, 3), (21, 8)),
                       ((3, 16), (3, 21), (8, 21)), ((16, 21), (21, 21), (21, 16))):
            line(*points)

    if name == 'agent_add':
        line((4, 12), (20, 12))
        line((12, 4), (12, 20))
    elif name == 'agent_usage':
        p.drawArc(QRectF(2.5, 4.5, 19, 19), -25 * 16, 230 * 16)
        line((12, 6), (12, 8))
        line((5.4, 9), (7, 10.2))
        line((12, 15), (17, 9.5))
        p.drawEllipse(QPointF(12, 15), 1.3, 1.3)
    elif name == 'agent_send':
        if not disabled:
            pen = p.pen()
            pen.setColor(QColor('#ffffff'))
            p.setPen(pen)
        line((12, 20), (12, 4))
        line((5.5, 10.5), (12, 4), (18.5, 10.5))
    elif name == 'agent_attachment_page':
        document()
        line((8, 12), (16, 12))
        line((8, 16), (14, 16))
    elif name == 'agent_attachment_pdf':
        line((9, 3), (9, 1.5), (17, 1.5), (21, 5.5), (21, 18), (19, 18))
        document()
        line((8, 13), (16, 13))
        line((8, 17), (13, 17))
    elif name == 'agent_attachment_markdown':
        document()
        line((8.5, 17), (8.5, 11.5), (12, 15), (15.5, 11.5), (15.5, 17))
    elif name == 'agent_attachment_remove':
        p.drawEllipse(QRectF(4.5, 4.5, 15, 15))
        line((9, 9), (15, 15))
        line((15, 9), (9, 15))
    elif name == 'parallel_read':
        box(2, 4, 20, 16, 2)
        line((12, 4), (12, 20))
        for x in (5, 15):
            line((x, 9), (x + 4, 9))
            line((x, 13), (x + 3, 13))
    elif name in ('slides', 'slides_play'):
        box(3, 4, 18, 13)
        line((12, 17), (12, 20)); line((8, 21), (16, 21))
        if name == 'slides_play':
            line((10, 8), (15, 10.5), (10, 13), (10, 8))
        else:
            line((7, 8), (16, 8)); line((7, 12), (12, 12))
    elif name == 'collapse_ribbon':
        line((5, 15), (12, 8), (19, 15))
    elif name == 'expand_ribbon':
        line((5, 9), (12, 16), (19, 9))
    elif name == 'chevron_left':
        line((15, 5), (8, 12), (15, 19))
    elif name == 'chevron_right':
        line((9, 5), (16, 12), (9, 19))
    elif name == 'mode_pan':
        line((8, 12), (8, 5), (10, 4), (11, 5), (11, 11))
        line((11, 10), (11, 3), (13, 2), (14, 3), (14, 11))
        line((14, 10), (14, 5), (16, 4), (17, 5), (17, 12))
        line((17, 10), (19, 9), (21, 10), (21, 15), (18, 21),
             (10, 21), (4, 14), (4, 12), (6, 11), (8, 14))
    elif name == 'mode_select':
        line((7, 3), (12, 5), (17, 3)); line((12, 5), (12, 19))
        line((7, 21), (12, 19), (17, 21))
    elif name == 'expand_output':
        line((14, 10), (21, 3), (15, 3)); line((21, 3), (21, 9))
        line((10, 14), (3, 21), (9, 21)); line((3, 21), (3, 15))
    elif name == 'open':
        line((3, 19), (3, 5), (9, 5), (11, 7.5), (19.5, 7.5), (19.5, 11))
        p.setBrush(QColor('#dfe1db' if disabled else '#c3ccc8'))
        line((3, 20), (6.5, 11), (22, 11), (18.5, 20), (3, 20))
    elif name in ('new', 'blank'):
        document()
        if name == 'new':
            line((9, 14), (15, 14)); line((12, 11), (12, 17))
    elif name in ('save', 'save_as'):
        line((3, 21), (3, 3), (18, 3), (21, 6), (21, 21), (3, 21))
        p.setBrush(QColor('#dfe1db' if disabled else '#c3ccc8'))
        box(7, 3, 9, 6, 0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        line((13, 4), (13, 7))
        box(7, 14, 10, 7, 0)
        if name == 'save_as':
            line((17, 11), (21, 7)); line((17, 11), (16, 14), (19, 13), (23, 9))
    elif name == 'copy':
        box(8, 8, 12, 13); line((15, 4), (4, 4), (4, 16))
    elif name in ('undo', 'redo'):
        if name == 'redo':
            p.translate(24, 0); p.scale(-1, 1)
        path = QPainterPath(QPointF(4, 9))
        path.cubicTo(20, 3, 23, 19, 13, 20)
        p.drawPath(path); line((8, 4), (3, 9), (8, 13))
    elif name == 'fit':
        corners(); box(8, 7, 8, 10)
    elif name in ('zoom_in', 'zoom_out'):
        p.drawEllipse(QRectF(3, 3, 13, 13)); line((15, 15), (21, 21))
        line((6, 9.5), (13, 9.5))
        if name == 'zoom_in':
            line((9.5, 6), (9.5, 13))
    elif name == 'panel':
        box(3, 4, 18, 16); line((14, 4), (14, 20)); line((17, 9), (19, 9)); line((17, 13), (19, 13))
    elif name == 'ai':
        line((10, 3), (12.5, 9.5), (19, 12), (12.5, 14.5), (10, 21),
             (7.5, 14.5), (1, 12), (7.5, 9.5), (10, 3))
        line((19, 2), (19, 7)); line((16.5, 4.5), (21.5, 4.5))
    elif name in ('text', 'edit_text'):
        text()
        if name == 'edit_text':
            corners()
        else:
            box(3, 3, 18, 18)
    elif name == 'image':
        box(3, 4, 18, 16); p.drawEllipse(QRectF(6, 7, 3, 3))
        line((4, 18), (10, 12), (14, 16), (17, 13), (21, 17))
    elif name in ('formula', 'edit_formula'):
        line((18, 5), (6, 5), (12, 12), (6, 19), (18, 19))
        if name == 'edit_formula':
            line((16, 13), (21, 8), (23, 10), (18, 15), (15, 16), (16, 13))
    elif name == 'marker':
        line((6, 13), (15, 3), (21, 8), (12, 18), (6, 13))
        p.setBrush(QColor('#dce1e4' if disabled else '#c7cf9f'))
        line((6, 13), (12, 18), (9, 20), (3, 21), (4, 16), (6, 13))
    elif name in ('marker_free', 'marker_line', 'marker_rect'):
        ink = QColor('#dce1e4' if disabled else '#e1d27e')
        if name == 'marker_rect':
            p.setBrush(ink)
            box(3, 6, 18, 12, 2)
        else:
            track = QPainterPath(QPointF(3, 14))
            if name == 'marker_free':
                track.cubicTo(7, 3, 9, 20, 13, 14)
                track.cubicTo(16, 9, 18, 10, 21, 12)
            else:
                track.lineTo(21, 10)
            outline = p.pen()
            wide = QPen(outline)
            wide.setWidthF(5)
            p.strokePath(track, wide)
            wide.setColor(ink)
            wide.setWidthF(2.8)
            p.strokePath(track, wide)
    elif name == 'highlight_text':
        line((6, 16), (12, 3), (18, 16)); line((8, 12), (16, 12)); line((3, 21), (21, 21))
    elif name == 'note':
        line((3, 4), (21, 4), (21, 15), (15, 21), (3, 21), (3, 4))
        line((15, 21), (15, 15), (21, 15)); line((7, 9), (17, 9)); line((7, 13), (11, 13))
    elif name in ('up', 'down'):
        arrow(12, 12, name)
    elif name == 'delete':
        line((3, 6), (21, 6)); line((9, 6), (9, 3), (15, 3), (15, 6))
        line((5, 6), (6, 21), (18, 21), (19, 6)); line((10, 10), (10, 17)); line((14, 10), (14, 17))
    elif name == 'merge':
        box(2, 3, 8, 11); box(14, 3, 8, 11)
        line((6, 17), (6, 20), (18, 20), (18, 17)); line((12, 17), (12, 22))
    elif name == 'section':
        box(3, 3, 18, 18); line((3, 10), (21, 10)); line((7, 6.5), (13, 6.5))
        line((7, 14), (17, 14)); line((7, 17.5), (14, 17.5))
    elif name in ('rotate', 'update'):
        p.drawArc(QRectF(4, 4, 16, 16), 45 * 16, 290 * 16)
        line((15, 3), (21, 4), (20, 10))
        if name == 'update':
            arrow(12, 12, 'up')
    elif name == 'extract':
        line((12, 4), (4, 4), (4, 20), (18, 20), (18, 14))
        line((11, 13), (21, 3)); line((14, 3), (21, 3), (21, 10))
    elif name == 'region_select':
        corners()
        line((9, 9), (15, 9), (15, 15), (9, 15), (9, 9))
    elif name == 'highlight_region':
        p.setBrush(QColor('#e3e6e9' if disabled else '#ffe99b'))
        box(3, 5, 18, 14)
    elif name in ('ocr', 'region_ocr'):
        corners()
        if name == 'ocr':
            text()
        else:
            line((8, 8), (16, 8), (16, 16), (8, 16), (8, 8)); line((5, 12), (19, 12))
    elif name == 'export':
        document(); line((9, 12), (14, 12)); line((9, 16), (13, 16))
        line((17, 14), (22, 14)); line((20, 11), (23, 14), (20, 17))
    elif name == 'verify':
        path = QPainterPath(QPointF(12, 2))
        path.lineTo(21, 6); path.cubicTo(21, 16, 17, 20, 12, 22)
        path.cubicTo(7, 20, 3, 16, 3, 6); path.closeSubpath(); p.drawPath(path)
        line((7, 12), (10.5, 15.5), (17, 9))
    elif name == 'recovery':
        p.drawArc(QRectF(4, 4, 16, 16), -55 * 16, 300 * 16)
        line((2, 11), (4, 17), (9, 15)); line((12, 7), (12, 12), (16, 14))
    else:
        raise ValueError(f'Unknown ribbon icon: {name}')


class RibbonIconEngine(QIconEngine):
    def __init__(self, name):
        super().__init__()
        self.name = name

    def clone(self):
        return RibbonIconEngine(self.name)

    def isNull(self):
        return False

    def paint(self, painter, rect, mode, state):
        color = '#8a8e89' if mode == QIcon.Mode.Disabled else (
            '#303a38' if state == QIcon.State.On else '#414b49')
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(rect.width(), rect.height())
        painter.translate(rect.x() + (rect.width() - side) / 2,
                          rect.y() + (rect.height() - side) / 2)
        painter.scale(side / 24, side / 24)
        painter.setPen(QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        _symbol(painter, self.name, mode == QIcon.Mode.Disabled)
        painter.restore()

    def pixmap(self, size, mode, state):
        return self.scaledPixmap(size, mode, state, 1.0)

    def scaledPixmap(self, size, mode, state, scale):
        # Qt 6.8+ passes a device-independent size to this virtual method.
        result = QPixmap(QSize(round(size.width() * scale), round(size.height() * scale)))
        result.setDevicePixelRatio(scale)
        result.fill(Qt.GlobalColor.transparent)
        painter = QPainter(result)
        self.paint(painter, QRect(0, 0, size.width(), size.height()), mode, state)
        painter.end()
        return result


def ribbon_icon(name):
    return QIcon(RibbonIconEngine(name))


def configure_mode_button(button, mode):
    """Present an existing host-owned mode button without changing its wiring."""
    icon, label = {
        'pan': ('mode_pan', '抓手'),
        'select': ('mode_select', '键入'),
        'region_select': ('region_select', '框选'),
        'region': ('region_ocr', 'OCR 框选'),
    }[mode]
    button.setText('')
    button.setIcon(ribbon_icon(icon))
    button.setIconSize(QSize(20, 20))
    button.setFixedSize(32, 30)
    button.setCheckable(True)
    button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    button.setAccessibleName(label)
    button.setToolTip(label)
    button.setProperty('flatCommand', True)
    button.setStyleSheet('QAbstractButton {padding:3px;}')
    return button
