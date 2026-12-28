"""Offline equation conversion. Called in an isolated, time-bounded worker."""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

MAX_SOURCE = 32_000
MAX_VECTOR = 6_000_000
FORMATS = {'latex', 'mathml', 'unicodemath'}


@dataclass(frozen=True)
class RenderedFormula:
    source: dict
    svg_bytes: bytes
    pdf_bytes: bytes
    width: float
    height: float


def formula_asset(name):
    root = Path(sys._MEIPASS) if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1]
    return root / 'assets' / 'formula' / name


def normalize_input(draft):
    fmt = str(draft.get('format', 'latex')).lower()
    text = str(draft.get('text', '')).strip()
    size = float(draft.get('size', 24))
    color = str(draft.get('color', '#000000')).lower()
    if fmt not in FORMATS:
        raise ValueError('请选择 LaTeX、MathML 或 UnicodeMath。')
    if not text or len(text) > MAX_SOURCE or '\x00' in text:
        raise ValueError('公式不能为空，且不能超过 32,000 个字符。')
    if not math.isfinite(size) or not 6 <= size <= 144:
        raise ValueError('公式字号应在 6–144 pt 之间。')
    if not re.fullmatch(r'#[0-9a-f]{6}', color):
        raise ValueError('公式颜色无效。')
    return {'format': fmt, 'text': text, 'size': size, 'color': color}


def _javascript_convert(text, fmt):
    from PySide6.QtQml import QJSEngine
    from PySide6.QtCore import QCoreApplication
    # The worker owns its QCoreApplication; no widgets or file/network bridge.
    app = QCoreApplication.instance() or QCoreApplication([])
    engine = QJSEngine()
    setup = '''var globalThis=this; var performance={now:function(){return Date.now()}};
var console={log:function(){},warn:function(){},error:function(){}};
if(!Array.prototype.flat)Array.prototype.flat=function(){return [].concat.apply([],this)};'''
    engine.evaluate(setup)
    file = 'unicodemath.js' if fmt == 'unicodemath' else 'mathml-to-latex.js'
    loaded = engine.evaluate(formula_asset(file).read_text(encoding='utf8'), file)
    if loaded.isError():
        raise ValueError('公式转换组件无法加载。')
    if fmt == 'unicodemath':
        fn = engine.globalObject().property('UnicodeMathML').property('convertUnicodeMathToMathML')
    else:
        fn = engine.globalObject().property('MathMLToLaTeX').property('MathMLToLaTeX').property('convert')
    result = fn.call([engine.toScriptValue(text)])
    if result.isError():
        raise ValueError('公式语法无法转换，请检查输入。')
    converted = result.toString()
    if fmt == 'unicodemath' and ('unicodemathml-error' in converted or 'mathcolor="#F00"' in converted):
        raise ValueError('UnicodeMath 语法无法识别，请检查括号和结构。')
    return converted


def _latex_body(text):
    for left, right in [('$$', '$$'), ('\\[', '\\]'), ('\\(', '\\)'), ('$', '$')]:
        if text.startswith(left) and text.endswith(right) and len(text) > len(left) + len(right):
            return text[len(left):-len(right)].strip()
    return text


def validated_mathml(text):
    if len(text) > 160_000 or re.search(r'<!\s*(?:DOCTYPE|ENTITY)', text, re.I):
        raise ValueError('MathML 不支持文档声明或外部实体。')
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise ValueError('MathML 结构不完整。') from error
    allowed = {'math','mrow','mi','mn','mo','mtext','mspace','ms','mfrac','msqrt','mroot',
               'msub','msup','msubsup','munder','mover','munderover','mmultiscripts',
               'mprescripts','none','mtable','mtr','mtd','mfenced','menclose','mstyle',
               'mpadded','mphantom','semantics','annotation','annotation-xml'}
    nodes = list(root.iter())
    if len(nodes) > 3000:
        raise ValueError('公式结构过于复杂。')
    # Office can embed OMML provenance under annotation-xml; only the MathML
    # presentation branch is rendered, while the complete input stays in source.
    for node in nodes:
        for child in list(node):
            if child.tag.rsplit('}', 1)[-1] in {'annotation', 'annotation-xml'}:
                node.remove(child)
    nodes = list(root.iter())
    for node in nodes:
        node.tag = node.tag.rsplit('}', 1)[-1]
        if node.tag not in allowed:
            raise ValueError(f'暂不支持 MathML 结构：{node.tag}。')
        for key, value in node.attrib.items():
            if key.rsplit('}',1)[-1].lower() in {'href','src'} or 'url(' in value.lower():
                raise ValueError('公式不能引用外部资源。')
        if node.attrib.get('dir') == 'rtl':
            raise ValueError('暂不支持从右向左的公式。')
    if root.tag != 'math':
        raise ValueError('请粘贴以 <math> 开始的 MathML 公式。')
    def check_depth(node, depth=0):
        if depth > 48:
            raise ValueError('公式嵌套过深。')
        for child in list(node):
            if child.tag in {'annotation', 'annotation-xml'}:
                node.remove(child)
            else:
                check_depth(child, depth+1)
    check_depth(root)
    # Ziamath accepts presentation MathML. Semantics has a single visual child.
    for node in list(root.iter()):
        if node.tag == 'semantics':
            node.tag = 'mrow'
    if any('\\' in (node.text or '') for node in root.iter() if node.tag in {'mi','mo'}):
        raise ValueError('存在无法识别的 LaTeX 命令。')
    return root


def _normalize_accent_superscripts(tree):
    """Avoid Ziamath 0.13 raising a one-glyph script above an accent's bbox.

    Only transparent one-child rows around that script are removed. Styled
    rows, compound scripts and non-accent bases keep their original structure.
    """
    def unwrapped(node):
        while (node.tag == 'mrow' and not node.attrib and len(node) == 1
               and not (node.text or '').strip() and not (node[0].tail or '').strip()):
            node = node[0]
        return node

    for node in tree.iter():
        if (node.tag, len(node)) not in {('msup', 2), ('msubsup', 3)}:
            continue
        base = unwrapped(node[0])
        if base.tag != 'mover' or base.get('accent', '').lower() != 'true':
            continue
        script = unwrapped(node[-1])
        if script.tag in {'mi', 'mn'} and len(script) == 0 and len(script.text or '') == 1:
            node[-1] = script


def render_formula(draft):
    import pymupdf as fitz
    import ziamath
    from latex2mathml.converter import convert
    source = normalize_input(draft)
    fmt, text = source['format'], source['text']
    if fmt == 'latex':
        mathml = convert(_latex_body(text), display='block')
    elif fmt == 'unicodemath':
        mathml = _javascript_convert(text, fmt)
    else:
        mathml = text
    tree = validated_mathml(mathml)
    _normalize_accent_superscripts(tree)
    tree.set('display', 'block')
    tree.set('mathcolor', source['color'])
    ziamath.config.svg2 = False
    rendered = ziamath.Math(tree, size=source['size'])
    # Fail instead of displaying missing-glyph boxes, especially in math text.
    for node in tree.iter():
        if node.tag in {'mi','mn','mo','mtext','ms'}:
            for char in node.text or '':
                if not char.isspace() and char not in '\u2061\u2062\u2063\u2064' and rendered.font.glyphindex(char) == 0:
                    raise ValueError(f'当前数学字体不支持字符 U+{ord(char):04X}。')
    svg = rendered.svg().encode('utf8')
    if len(svg) > MAX_VECTOR:
        raise ValueError('公式图形过于复杂。')
    with fitz.open(stream=svg, filetype='svg') as vector:
        width, height = vector[0].rect.width, vector[0].rect.height
        if not 0 < width <= 7200 or not 0 < height <= 7200:
            raise ValueError('公式尺寸过大，请拆分公式或缩小字号。')
        pdf = vector.convert_to_pdf()
    if len(pdf) > MAX_VECTOR:
        raise ValueError('公式图形过于复杂。')
    source.update(renderer='ziamath', renderer_version='0.13', natural_width=width, natural_height=height,
                  mathml=ET.tostring(tree, encoding='unicode'))
    return RenderedFormula(source, svg, pdf, width, height)


def read_formula_clipboard(mime):
    """Read only on explicit paste. Office registered formats use UTF-16LE."""
    for name in mime.formats():
        lower = name.lower()
        if ('value="mathml"' in lower or 'value="mathml presentation"' in lower
                or lower in {'application/mathml+xml','application/mathml-presentation+xml'}):
            raw = bytes(mime.data(name))
            if len(raw) > MAX_SOURCE * 4:
                raise ValueError('剪贴板公式过长。')
            if raw.startswith((b'\xff\xfe', b'<\x00', b' \x00', b'\t\x00', b'\r\x00', b'\n\x00')):
                text = raw.decode('utf-16').rstrip('\x00') if raw.startswith(b'\xff\xfe') else raw.decode('utf-16-le').rstrip('\x00')
            else:
                text = raw.decode('utf8').rstrip('\x00')
            validated_mathml(text)
            return 'mathml', text
    text = mime.text().strip() if mime.hasText() else ''
    if not text:
        return None
    if len(text) > MAX_SOURCE:
        raise ValueError('剪贴板公式过长。')
    if re.match(r'(?:<\?xml[^>]*>\s*)?<(?:\w+:)?math\b', text):
        validated_mathml(text)
        return 'mathml', text
    if re.match(r'<(?:\w+:)?oMath', text):
        raise ValueError('请在 Word 中复制公式的 MathML 或线性格式。')
    return ('latex' if '\\' in text or text.startswith('$') else 'unicodemath'), text
