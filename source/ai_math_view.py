"""Offline, bounded math for AI replies. Model output is always plain text."""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import xml.etree.ElementTree as ET

from PySide6.QtCore import QByteArray, QPointF, QProcess, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QKeySequence, QPainter, QPen, QPixmap, QTextCharFormat,
    QTextCursor, QTextDocument, QTextFormat, QTextImageFormat, QTextLength, QTextOption, QTextTableFormat)
from PySide6.QtWidgets import (QApplication, QDialog, QLabel, QMenu, QPlainTextEdit, QPushButton,
    QScrollArea, QTextBrowser, QVBoxLayout)
from shiboken6 import isValid

from formula_render import normalize_input
from formula_service import FormulaService

TOKEN_PROPERTY = int(QTextFormat.Property.UserProperty) + 145
RAW_PROPERTY = TOKEN_PROPERTY + 1
MAX_MESSAGE = 100_000
MAX_TRANSCRIPT = 240_000
MAX_MESSAGES = 40
MAX_FORMULAS = 64
MAX_PER_MESSAGE = 24
MAX_SOURCE = 4000
MAX_SVG = 256_000
MAX_CACHE = 48
MAX_CACHE_BYTES = 4_000_000
QUEUE_SECONDS = 30.0
_CODE_BOUNDARY = re.compile(r'`|(?m:^[ \t]{0,3}~{3,})')
_AMOUNT_PREFIX = re.compile(r'\$\d+(?:[.,]\d+)*')
_PRICE_PROSE = re.compile(r'(?:[，。；：！？]|[,;:!?](?=\s)|\s+(?:[A-Za-z]{2,}\b|[\u3400-\u9fff]))')
_BUBBLES = {
    'user': (80, Qt.AlignmentFlag.AlignRight, '#e1e4e0', '#cfd4ce'),
    'assistant': (90, Qt.AlignmentFlag.AlignLeft, '#f2f0ec', '#e8e6e0'),
    'notes': (90, Qt.AlignmentFlag.AlignLeft, '#f7f1e6', '#e8e0cf'),
}


@dataclass(frozen=True)
class Part:
    kind: str
    raw: str
    source: str = ''
    display: bool = False


def _escaped(text, position):
    back = position-1
    while back >= 0 and text[back] == '\\':
        back -= 1
    return (position-back-1) % 2 == 1


def split_math(text):
    """Recognize delimiters without interpreting HTML, code, or escaped dollars."""
    parts = []
    plain = 0
    i = 0
    attempts = 0
    while i < len(text):
        if text.startswith('\\\\', i):
            i += 2
            continue
        end = None
        code = False
        if i == 0 or text[i-1] == '\n':
            fence = re.match(r'[ \t]{0,3}(`{3,}|~{3,})[^\n]*(?:\n|$)', text[i:])
            if fence:
                marker = fence[1]
                closing = re.search(r'(?m)^[ \t]{0,3}' + re.escape(marker[0]) +
                                    '{' + str(len(marker)) + r',}[ \t]*(?:\n|$)', text[i+fence.end():])
                end = i+fence.end()+closing.end() if closing else len(text)
                code = True
        if end is None and text[i] == '`' and not _escaped(text, i):
            run = re.match(r'`+', text[i:])[0]
            closing = re.search(r'(?<!`)' + re.escape(run) + r'(?!`)', text[i+len(run):])
            if closing:
                end = i+len(run)+closing.end()
                code = True
            else:
                # A single unmatched run is literal. Skip it as a unit so
                # every suffix is not searched again on the GUI thread.
                i += len(run)
                continue
        left = right = None
        display = False
        if end is None and not _escaped(text, i):
            if text.startswith('\\[', i): left, right, display = '\\[', '\\]', True
            elif text.startswith('\\(', i): left, right = '\\(', '\\)'
            elif text.startswith('$$', i): left, right, display = '$$', '$$', True
            elif text[i] == '$' and i+1 < len(text) and not text[i+1].isspace(): left = right = '$'
        if left == '$':
            amount = _AMOUNT_PREFIX.match(text, i, min(len(text), i+MAX_SOURCE+8))
            if amount and _PRICE_PROSE.match(text, amount.end()):
                left = right = None
        if left:
            attempts += 1
            if attempts > MAX_FORMULAS*4:
                break
            search = i+len(left)
            limit = min(len(text), i+MAX_SOURCE+8)
            # A formula opener must never consume a subsequent code opener,
            # even when its apparent closing delimiter occurs inside code.
            for boundary in _CODE_BOUNDARY.finditer(text, search, limit):
                if not _escaped(text, boundary.start()):
                    limit = boundary.start()
                    break
            while True:
                closing = text.find(right, search, limit)
                if closing < 0 or (not display and '\n' in text[i:closing]):
                    break
                valid = not _escaped(text, closing)
                if right == '$':
                    valid = valid and not text[closing-1].isspace() and not text.startswith('$$',closing)
                    valid = valid and not (closing+1 < len(text) and text[closing+1].isdigit())
                if valid:
                    source = text[i+len(left):closing].strip()
                    if source:
                        end = closing+len(right)
                    break
                search = closing+len(right)
        if end is not None:
            if i > plain:
                parts.append(Part('text', text[plain:i]))
            parts.append(Part('code', text[i:end]) if code else Part('math', text[i:end], source, display))
            i = plain = end
        else:
            i += 1
    if plain < len(text):
        parts.append(Part('text', text[plain:]))
    return parts


class _SidebarFormulaService(FormulaService):
    """Reuse the established worker/parser with direct ownership of its PID."""
    def render(self, draft):
        self.cancel()
        serial = self.serial
        try:
            draft = normalize_input(draft)
        except Exception:
            QTimer.singleShot(0, lambda: self.failed.emit(serial, '公式无法渲染。'))
            return serial
        process = QProcess(self)
        process.buffer = bytearray()
        process.serial = serial
        process.timer = QTimer(process)
        process.timer.setSingleShot(True)
        process.timer.timeout.connect(lambda: self._fail(process, '公式渲染超时。'))
        self.process = process
        process.readyReadStandardOutput.connect(lambda: self._read(process))
        process.readyReadStandardError.connect(lambda: process.readAllStandardError())
        process.finished.connect(lambda code, status: self._finished(process, code))
        process.errorOccurred.connect(lambda error: self._fail(process, '公式组件无法启动。')
            if error == QProcess.ProcessError.FailedToStart else None)
        encoded = (json.dumps(draft, ensure_ascii=True)+'\n').encode('ascii')
        def started():
            if process is not self.process:
                process.kill()
                return
            process.write(encoded)
            process.closeWriteChannel()
        process.started.connect(started)
        if getattr(sys, 'frozen', False):
            program, arguments = sys.executable, ['--formula-worker']
        else:
            worker = str(Path(__file__).with_name('formula_worker.py'))
            program, arguments = sys.executable, [worker]
            base = getattr(sys, '_base_executable', sys.executable)
            if os.name == 'nt' and Path(base).resolve() != Path(sys.executable).resolve():
                bootstrap = 'import runpy,sys;sys.path[:]=%r;runpy.run_path(%r,run_name="__main__")' % (list(sys.path), worker)
                program, arguments = base, ['-c', bootstrap]
        process.start(program, arguments)
        process.timer.start(8000)
        return serial

    def shutdown(self):
        self.cancel()
        deadline = time.monotonic()+1.2
        for process in list(self.retired):
            process.kill()
            process.waitForFinished(max(0, int((deadline-time.monotonic())*1000)))


class AiMathBrowser(QTextBrowser):
    """Display escaped messages and offline math, using roles only for bubble styling."""
    tagActivated = Signal(int, int)

    def __init__(self, parent=None, *, service=None):
        super().__init__(parent)
        self.setObjectName('agentChatHistory')
        self.setAccessibleName('聊天消息')
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setStyleSheet('''
            QTextBrowser#agentChatHistory { background:#faf9f6; color:#333b3c;
                border:1px solid #e8e6e0; font-weight:400;
                selection-background-color:#e1e4e0; selection-color:#333b3c; }
            QTextBrowser#agentChatHistory:focus { border-color:#53625c; }
            QTextBrowser#agentChatHistory QScrollBar, QTextBrowser#agentChatHistory QScrollBar::sub-line,
            QTextBrowser#agentChatHistory QScrollBar::add-line { background:#faf9f6; }
            QMenu { background:#faf9f6; color:#333b3c; border:1px solid #e8e6e0; }
            QMenu::item:selected { background:#e1e4e0; color:#333b3c; }
            QMenu::item:disabled { color:#777d79; }
            QDialog#aiMathPreview, QScrollArea#aiMathPreviewImage { background:#faf9f6; color:#333b3c; }
            QPlainTextEdit#aiMathSource { background:#faf9f6; color:#333b3c;
                border:1px solid #e8e6e0; selection-background-color:#e1e4e0; selection-color:#333b3c; }
            QPlainTextEdit#aiMathSource:focus { border-color:#53625c; }
        ''')
        self.setReadOnly(True)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.setLineWrapMode(QTextBrowser.LineWrapMode.WidgetWidth)
        self.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._service = service if service is not None else _SidebarFormulaService(self)
        self._service.ready.connect(self._ready)
        self._service.failed.connect(self._failed)
        self._messages = []
        self._bubbles = []
        self._tag_images = {}
        self._tokens = {}
        self._resources = {}
        self._cache = OrderedDict()
        self._waiting = OrderedDict()
        self._active = None
        self._epoch = 0
        self._serial = 0
        self._closed = False
        self._batch_started = None
        self._batch_wall = None
        self._dialogs = []
        self._queue_timer = QTimer(self)
        self._queue_timer.setInterval(100)
        self._queue_timer.timeout.connect(self._check_budget)
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.timeout.connect(self._resize_images)
        self.anchorClicked.connect(self._activate_anchor)
        self.document().setDocumentMargin(6)

    def loadResource(self, resource_type, name):
        # Returning an empty value of the requested kind prevents QTextBrowser
        # from resolving file/http URLs supplied through any rich-text API.
        image = self._resources.get(name.toString())
        if image is not None:
            return image
        return QImage() if int(resource_type) == int(QTextDocument.ResourceType.ImageResource) else QByteArray()

    def append_message(self, title, text, *, role=None, tags=(), tag_targets=()):
        if self._closed:
            return
        title, text = str(title), str(text)
        if len(text) > MAX_MESSAGE:
            text = text[:MAX_MESSAGE]+'\n[此条内容过长，已截断显示。]'
        entry = (title[:300], text, role if role in _BUBBLES else None, tuple(tags), tuple(tag_targets))
        self._messages.append(entry)
        trimmed = False
        while (len(self._messages) > MAX_MESSAGES
               or sum(len(t) + len(s) + sum(map(len, labels))
                      for t, s, _, labels, _ in self._messages) > MAX_TRANSCRIPT):
            self._messages.pop(0)
            trimmed = True
        stick = self.verticalScrollBar().value() >= self.verticalScrollBar().maximum()-6
        if trimmed:
            retained = list(self._messages)
            self._reset_document()
            self._messages = retained
            for message in retained:
                self._insert_message(*message)
        else:
            self._insert_message(*entry)
        if stick:
            self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())
        QTimer.singleShot(0, self._dispatch)

    def _insert_message(self, title, text, role, tags, tag_targets):
        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        heading = QTextCharFormat()
        if role:
            width, alignment, fill, border = _BUBBLES[role]
            frame = QTextTableFormat()
            frame.setWidth(QTextLength(QTextLength.Type.PercentageLength, width))
            frame.setAlignment(alignment)
            frame.setBorder(0)
            frame.setCellPadding(9)
            frame.setCellSpacing(0)
            frame.setTopMargin(5)
            frame.setBottomMargin(5)
            table = cursor.insertTable(1, 1, frame)
            self._bubbles.append((table, QColor(fill), QColor(border)))
            cursor = table.cellAt(0, 0).firstCursorPosition()
        elif cursor.position():
            cursor.insertText('\n\n', QTextCharFormat())
        if title or role is None:
            heading.setFontWeight(QFont.Weight.Medium)
            cursor.insertText(title+'\n', heading)
        if tags:
            self._insert_tags(cursor, tags, tag_targets)
        count = 0
        for part in split_math(text):
            fmt = QTextCharFormat()
            if part.kind == 'code':
                fmt.setFontFamilies(['Cascadia Mono','Consolas'])
                fmt.setBackground(QColor('#eeece7'))
            if part.kind != 'math' or len(part.source) > MAX_SOURCE or count >= MAX_PER_MESSAGE or len(self._tokens) >= MAX_FORMULAS:
                cursor.insertText(part.raw, fmt)
                continue
            count += 1
            self._serial += 1
            token = self._serial
            key = (part.source, 18 if part.display else 15, '#333b3c')
            self._tokens[token] = {'part': part, 'key': key, 'result': None}
            fmt.setProperty(TOKEN_PROPERTY, token)
            fmt.setToolTip('正在准备公式…')
            cursor.insertText(part.raw, fmt)
            if key in self._cache:
                self._cache.move_to_end(key)
                result = self._cache[key]
                if result is not None:
                    # Defer replacement until the append cursor has finished.
                    QTimer.singleShot(0, lambda t=token,r=result,e=self._epoch: self._install_if_current(e,t,r))
                else:
                    self._fallback(token)
            else:
                self._waiting.setdefault(key, []).append(token)

    def _insert_tags(self, cursor, tags, tag_targets):
        for index, tag in enumerate(tags):
            if index:
                cursor.insertText(' ', QTextCharFormat())
            target = tag_targets[index] if index < len(tag_targets) else None
            link = (isinstance(target, tuple) and len(target) == 2
                    and all(type(value) is int and value >= 0 for value in target))
            fmt = QTextImageFormat()
            name, width, height = self._tag_image(tag, link, self._available_image_width(cursor))
            fmt.setName(name)
            fmt.setWidth(width)
            fmt.setHeight(height)
            fmt.setProperty(RAW_PROPERTY, tag)
            fmt.setProperty(QTextFormat.Property.ImageAltText, tag)
            fmt.setVerticalAlignment(QTextCharFormat.VerticalAlignment.AlignMiddle)
            if link:
                fmt.setAnchor(True)
                fmt.setAnchorHref(f'agentref:{self._epoch}:{target[0]}:{target[1]}')
                fmt.setToolTip(f'在 PDF 中定位 · {tag}')
            cursor.insertImage(fmt)
        cursor.insertText('\n', QTextCharFormat())

    def _tag_image(self, tag, link, available):
        font = self.document().defaultFont()
        font.setWeight(QFont.Weight.Normal)
        if font.pixelSize() > 0:
            font.setPixelSize(max(1, font.pixelSize() - 1))
        elif font.pointSizeF() > 8:
            font.setPointSizeF(font.pointSizeF() - 1)
        padding = 24 if link else 13
        metrics = QFontMetricsF(font)
        limit = max(0, int(available) - padding)
        caption = metrics.elidedText(tag, Qt.TextElideMode.ElideRight, limit)
        width = min(int(available), math.ceil(metrics.horizontalAdvance(caption)) + padding)
        key = (caption, font.key(), link, width)
        if key in self._tag_images:
            return self._tag_images[key]
        height = math.ceil(metrics.height()) + 5
        # Keep the small labels sharp when moving the browser between displays.
        scale = 3
        image = QImage(width * scale, height * scale, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        image.setDevicePixelRatio(scale)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setPen(QPen(QColor('#a8b3aa' if link else '#cfcdc6'), 1))
        painter.setBrush(QColor('#f2f4f0' if link else '#f5f2eb'))
        rect = QRectF(.5, .5, width - 1, height - 1)
        painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        painter.setFont(font)
        painter.setPen(QColor('#333b3c'))
        label_rect = rect.adjusted(0, 0, -11, 0) if link else rect
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, caption)
        if link:
            x, y = width - 9, height / 2
            painter.drawLine(QPointF(x - 3, y + 3), QPointF(x + 3, y - 3))
            painter.drawLine(QPointF(x - 1, y - 3), QPointF(x + 3, y - 3))
            painter.drawLine(QPointF(x + 3, y - 3), QPointF(x + 3, y + 1))
        painter.end()
        name = f'agenttag:{self._epoch}:{len(self._tag_images)}'
        self.document().addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), image)
        result = (name, width, height)
        self._tag_images[key] = result
        return result

    def _find_token(self, token):
        start = end = None
        block = self.document().begin()
        while block.isValid():
            iterator = block.begin()
            while not iterator.atEnd():
                fragment = iterator.fragment()
                if fragment.isValid() and fragment.charFormat().property(TOKEN_PROPERTY) == token:
                    start = fragment.position() if start is None else start
                    end = fragment.position()+fragment.length()
                iterator += 1
            block = block.next()
        if start is None:
            return None
        cursor = QTextCursor(self.document())
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        return cursor

    def _dispatch(self):
        if self._closed or self._active is not None:
            return
        if not self._waiting:
            self._queue_timer.stop()
            self._batch_started = self._batch_wall = None
            return
        if self._batch_started is None:
            self._batch_started, self._batch_wall = time.monotonic(), time.time()
            self._queue_timer.start()
        if not self._check_budget():
            return
        key = next(iter(self._waiting))
        pending = (self._epoch, self._service.serial+1, key)
        self._active = pending
        serial = self._service.render({'format':'latex', 'text':key[0], 'size':key[1], 'color':key[2]})
        if self._active == pending:
            self._active = (self._epoch, serial, key)

    def _check_budget(self):
        if self._batch_started is not None and max(time.monotonic()-self._batch_started, time.time()-self._batch_wall) >= QUEUE_SECONDS:
            self._service.cancel()
            self._active = None
            for tokens in self._waiting.values():
                for token in tokens:
                    self._fallback(token)
            self._waiting.clear()
            self._queue_timer.stop()
            self._batch_started = self._batch_wall = None
            return False
        return True

    @staticmethod
    def _validated_vector(result):
        svg = bytes(result.svg_bytes)
        width, height = float(result.width), float(result.height)
        if len(svg) > MAX_SVG or not all(math.isfinite(n) and 0 < n <= 7200 for n in (width,height)):
            raise ValueError('Formula too large')
        if b'<!DOCTYPE' in svg.upper() or b'<!ENTITY' in svg.upper():
            raise ValueError('External SVG declaration')
        root = ET.fromstring(svg)
        allowed = {'svg','g','path','defs','use','rect','line','polyline','polygon','circle','ellipse'}
        for node in root.iter():
            if node.tag.rsplit('}',1)[-1] not in allowed:
                raise ValueError('Unsupported SVG element')
            for name,value in node.attrib.items():
                if name.rsplit('}',1)[-1] in {'href','src'} and not value.startswith('#'):
                    raise ValueError('External SVG resource')
                if 'url(' in value.lower() and not re.fullmatch(r'url\(#[\w.-]+\)',value):
                    raise ValueError('External SVG style')
        return (svg,width,height)

    def _ready(self, serial, result):
        if self._active is None or self._active[:2] != (self._epoch, serial):
            return
        key = self._active[2]
        try:
            vector = self._validated_vector(result)
        except Exception:
            self._failed(serial, '')
            return
        self._cache[key] = vector
        self._trim_cache()
        for token in self._waiting.pop(key, []):
            self._install_if_current(self._epoch, token, vector)
        self._active = None
        QTimer.singleShot(0, self._dispatch)

    def _failed(self, serial, message):
        if self._active is None or self._active[:2] != (self._epoch, serial):
            return
        key = self._active[2]
        self._cache[key] = None
        self._trim_cache()
        for token in self._waiting.pop(key, []):
            self._fallback(token)
        self._active = None
        QTimer.singleShot(0, self._dispatch)

    def _trim_cache(self):
        while len(self._cache) > MAX_CACHE or sum(len(v[0]) for v in self._cache.values() if v) > MAX_CACHE_BYTES:
            self._cache.popitem(last=False)

    def _fallback(self, token):
        cursor = self._find_token(token)
        if cursor is not None:
            fmt = cursor.charFormat()
            fmt.setToolTip('公式无法显示，可复制 LaTeX。')
            cursor.setCharFormat(fmt)

    def _image(self, vector, *, fitted=True, available=None):
        # Formula rendering is optional; a missing QtSvg must not prevent
        # importing the PDF application or constructing a plain-text sidebar.
        from PySide6.QtSvg import QSvgRenderer
        svg, width, height = vector
        if available is None:
            available = max(60, self.viewport().width()-18)
        factor = min(1.0, available/width, 420/height) if fitted else min(1.0, 4000/width, 1400/height)
        w, h = max(1, width*factor), max(1, height*factor)
        dpr = min(3.0, max(1.0, self.devicePixelRatioF()))
        if w*h*dpr*dpr > 8_000_000:
            factor = math.sqrt(8_000_000/(w*h*dpr*dpr))
            w, h = w*factor, h*factor
        image = QImage(math.ceil(w*dpr), math.ceil(h*dpr), QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        renderer = QSvgRenderer(QByteArray(svg))
        if not renderer.isValid():
            raise ValueError('Invalid SVG')
        painter = QPainter(image)
        try:
            renderer.render(painter, QRectF(0,0,image.width(),image.height()))
        finally:
            painter.end()
        image.setDevicePixelRatio(dpr)
        return image, w, h

    def _available_image_width(self, cursor):
        table = cursor.currentTable()
        if table is None:
            return max(60, self.viewport().width() - 18)
        frame = table.format()
        inner = self.viewport().width() - 2 * self.document().documentMargin()
        return max(20, inner * frame.width().rawValue() / 100 - 2 * frame.cellPadding() - 5)

    def _install_if_current(self, epoch, token, vector):
        if self._closed or epoch != self._epoch or token not in self._tokens:
            return
        cursor = self._find_token(token)
        if cursor is None:
            return
        stick = self.verticalScrollBar().value() >= self.verticalScrollBar().maximum()-6
        try:
            image, width, height = self._image(vector, available=self._available_image_width(cursor))
        except Exception:
            self._fallback(token)
            return
        name = f'mathview:{self._epoch}:{token}'
        self._resources[name] = image
        self.document().addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), image)
        fmt = QTextImageFormat()
        fmt.setName(name)
        fmt.setWidth(width)
        fmt.setHeight(height)
        fmt.setProperty(TOKEN_PROPERTY, token)
        fmt.setProperty(RAW_PROPERTY, self._tokens[token]['part'].raw)
        fmt.setAnchor(True)
        fmt.setAnchorHref(name)
        fmt.setToolTip('查看完整公式 · 复制为 LaTeX')
        fmt.setVerticalAlignment(QTextCharFormat.VerticalAlignment.AlignMiddle)
        cursor.insertImage(fmt)
        self._tokens[token]['result'] = vector
        if stick:
            self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())

    def paintEvent(self, event):
        if getattr(self, '_bubbles', None):
            layout = self.document().documentLayout()
            painter = QPainter(self.viewport())
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            scroll_x = self.horizontalScrollBar().value()
            painter.translate(-scroll_x, -self.verticalScrollBar().value())
            for table, fill, border in self._bubbles:
                cell = table.cellAt(0, 0)
                first = layout.blockBoundingRect(cell.firstCursorPosition().block())
                last = layout.blockBoundingRect(cell.lastCursorPosition().block())
                rect = first.united(last).adjusted(-8, -6, 8, 6)
                rect.setRight(min(rect.right(), scroll_x + self.viewport().width() - 5))
                painter.setPen(QPen(border, 1))
                painter.setBrush(fill)
                painter.drawRoundedRect(rect, 10, 10)
            painter.end()
        super().paintEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, '_resize_timer'):
            self._resize_timer.start(80)

    def _resize_images(self):
        for token, state in list(self._tokens.items()):
            if state['result'] is not None:
                self._install_if_current(self._epoch, token, state['result'])
        if self._tag_images:
            self._fit_tags()

    def _fit_tags(self):
        document = self.document()
        updates = []
        block = document.begin()
        while block.isValid():
            iterator = block.begin()
            while not iterator.atEnd():
                fragment = iterator.fragment()
                fmt = fragment.charFormat()
                if fmt.isImageFormat():
                    image = fmt.toImageFormat()
                    if image.name().startswith('agenttag:'):
                        updates.append((fragment.position(), image))
                iterator += 1
            block = block.next()
        for position, fmt in updates:
            cursor = QTextCursor(document)
            cursor.setPosition(position)
            name, width, height = self._tag_image(fmt.property(RAW_PROPERTY), fmt.isAnchor(),
                                                   self._available_image_width(cursor))
            if name != fmt.name():
                fmt.setName(name)
                fmt.setWidth(width)
                fmt.setHeight(height)
                cursor.setPosition(position + 1, QTextCursor.MoveMode.KeepAnchor)
                cursor.setCharFormat(fmt)

    def _selected_source_text(self):
        selection = self.textCursor()
        start, end = selection.selectionStart(), selection.selectionEnd()
        data = selection.selectedText().replace('\u2029','\n').replace('\u2028','\n').encode('utf-16le')
        replacements = []
        block = self.document().findBlock(start)
        while block.isValid() and block.position() < end:
            iterator = block.begin()
            while not iterator.atEnd():
                fragment = iterator.fragment()
                if fragment.isValid() and start <= fragment.position() < end:
                    fmt = fragment.charFormat()
                    raw = fmt.property(RAW_PROPERTY)
                    if raw and fmt.isImageFormat():
                        replacements.append((fragment.position()-start, str(raw)))
                iterator += 1
            block = block.next()
        for offset, raw in reversed(replacements):
            data = data[:offset*2]+raw.encode('utf-16le')+data[(offset+1)*2:]
        text = data.decode('utf-16le', errors='replace')
        if self._bubbles:
            # Qt exposes the structural table boundaries in selections.
            text = text.replace('\ufdd0', '').replace('\ufdd1', '\n')
        return text

    def copy(self):
        if self.textCursor().hasSelection():
            # Do not hand Python-created QMimeData through a C++ virtual
            # return: QClipboard.setText creates/owns its own MIME object.
            QApplication.clipboard().setText(self._selected_source_text())

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Copy):
            self.copy()
            event.accept()
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        copy = menu.addAction('复制', self.copy)
        copy.setEnabled(self.textCursor().hasSelection())
        menu.addAction('全选', self.selectAll)
        menu.exec(event.globalPos())
        menu.deleteLater()

    def _activate_anchor(self, url):
        reference = re.fullmatch(r'agentref:(\d+):(\d+):(\d+)', url.toString())
        if reference:
            epoch, message, tag = map(int, reference.groups())
            if epoch == self._epoch and not self._closed:
                self.tagActivated.emit(message, tag)
            return
        self._show_formula(url)

    def _show_formula(self, url):
        match = re.fullmatch(r'mathview:(\d+):(\d+)', url.toString())
        if not match or int(match[1]) != self._epoch:
            return
        state = self._tokens.get(int(match[2]))
        if not state or state['result'] is None:
            return
        dialog = QDialog(self)
        dialog.setObjectName('aiMathPreview')
        dialog.setWindowTitle('公式')
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        layout = QVBoxLayout(dialog)
        scroll = QScrollArea()
        scroll.setObjectName('aiMathPreviewImage')
        image, _, _ = self._image(state['result'], fitted=False)
        label = QLabel()
        label.setPixmap(QPixmap.fromImage(image))
        scroll.setWidget(label)
        layout.addWidget(scroll, 1)
        source = QPlainTextEdit(state['part'].raw)
        source.setObjectName('aiMathSource')
        source.setReadOnly(True)
        source.setMaximumHeight(100)
        layout.addWidget(source)
        close = QPushButton('关闭')
        close.clicked.connect(dialog.close)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        dialog.resize(640,330)
        self._dialogs.append(dialog)
        dialog.finished.connect(lambda: self._dialogs.remove(dialog) if dialog in self._dialogs else None)
        dialog.show()

    def _reset_document(self):
        self._epoch += 1
        self._service.cancel()
        self._active = None
        self._waiting.clear()
        self._queue_timer.stop()
        self._batch_started = self._batch_wall = None
        self._tokens.clear()
        self._resources.clear()
        self._bubbles.clear()
        self._tag_images.clear()
        for dialog in list(self._dialogs):
            dialog.close()
        old = self.document()
        document = QTextDocument(self)
        document.setDefaultFont(old.defaultFont())
        document.setDefaultStyleSheet(old.defaultStyleSheet())
        document.setDocumentMargin(6)
        self.setDocument(document)
        # Qt disposes its original control-owned document, but documents we
        # parented to the browser remain alive after replacement.
        if isValid(old) and old is not self.document():
            old.deleteLater()

    def clear(self):
        self._messages.clear()
        self._reset_document()

    def shutdown(self):
        if self._closed:
            return
        self._closed = True
        self._resize_timer.stop()
        self.clear()
        self._cache.clear()
        self._service.shutdown()

    def closeEvent(self, event):
        self.shutdown()
        super().closeEvent(event)
