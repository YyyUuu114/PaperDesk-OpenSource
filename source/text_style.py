"""Validated PDF text styles and local embeddable fonts; no Qt dependency."""
from functools import lru_cache
import html
import math
import os
from pathlib import Path
import re

import pymupdf as fitz

FONT_FILES = {
    'Microsoft YaHei': ('msyh.ttc', 'msyhbd.ttc', 'msyh.ttc', 'msyhbd.ttc'),
    'SimSun': ('simsun.ttc',)*4,
    'SimHei': ('simhei.ttf',)*4,
    'Arial': ('arial.ttf','arialbd.ttf','ariali.ttf','arialbi.ttf'),
    'Times New Roman': ('times.ttf','timesbd.ttf','timesi.ttf','timesbi.ttf'),
    'Cambria': ('cambria.ttc','cambriab.ttf','cambriai.ttf','cambriaz.ttf'),
    'Consolas': ('consola.ttf','consolab.ttf','consolai.ttf','consolaz.ttf'),
    'Calibri': ('calibri.ttf','calibrib.ttf','calibrii.ttf','calibriz.ttf'),
}
ALIASES = {'china-s':'Microsoft YaHei','微软雅黑':'Microsoft YaHei','宋体':'SimSun',
           '黑体':'SimHei','math':'Cambria','cambria math':'Cambria','helv':'Arial',
           'helvetica':'Arial','tiro':'Times New Roman','times-roman':'Times New Roman',
           'cour':'Consolas','courier':'Consolas'}
FLAGS = ('bold','italic','underline','strikeout')
DEFAULT = {'font_family':'Microsoft YaHei','size':12.,'color':[0.,0.,0.],
           'bold':False,'italic':False,'underline':False,'strikeout':False}

# Median per-character ink heights from actual 18 pt / 2x saved PDF samples.
# Not line bounding boxes: ascenders/descenders distort cross-script comparison.
# The ratio is damped and bounded; this is a default suggestion, never a reflow
# rule for existing text.
GLYPH_INK_HEIGHTS = {
    'Microsoft YaHei': {'en':27., 'zh':34.},
    'SimSun': {'en':21., 'zh':32.},
    'SimHei': {'en':22., 'zh':32.5},
    'Arial': {'en':26., 'zh':34.},
    'Times New Roman': {'en':24., 'zh':34.},
    'Cambria': {'en':24., 'zh':34.},
}
_REGULAR_FONT_NAMES = {
    'microsoftyahei':'Microsoft YaHei', 'microsoft yahei':'Microsoft YaHei',
    'simsun':'SimSun', 'simhei':'SimHei', 'arial':'Arial', 'arialmt':'Arial',
    'times new roman':'Times New Roman', 'timesnewromanpsmt':'Times New Roman',
    'timesnewroman':'Times New Roman', 'cambria':'Cambria',
}


def simple_text_language(text):
    """Only unambiguous prose can trigger a once-per-draft recommendation."""
    if not isinstance(text,str) or not text.strip() or len(text)>1000:return None
    language=None
    for char in text:
        code=ord(char)
        if 'a'<=char<='z' or 'A'<=char<='Z':current='en'
        elif 0x3400<=code<=0x9fff:current='zh'
        elif char.isspace() or char in ',.;:!?\'"，。；：！？、‘’“”':continue
        else:return None  # Numbers/operators/Greek/combining marks are deliberately conservative.
        if language is not None and language!=current:return None
        language=current
    return language


def suggest_text_style(profile,text,style,*,explicit_size=False,runs=None):
    if explicit_size or runs or not profile or profile.get('truncated') or profile.get('body_math_risk'):return None
    if style.get('bold') or style.get('italic'):return None
    language=simple_text_language(text)
    body_language=profile.get('body_language')
    if language is None or body_language not in ('en','zh') or language==body_language:return None
    source_name=profile.get('body_font','')
    # Only the PDF subset prefix is stripped. Do not guess away Bold/Italic/Light.
    source_name=re.sub(r'^[A-Z]{6}\+','',source_name).lower()
    source_family=_REGULAR_FONT_NAMES.get(source_name)
    target_family=_REGULAR_FONT_NAMES.get(str(style.get('font_family','')).lower())
    if source_family not in GLYPH_INK_HEIGHTS or target_family not in GLYPH_INK_HEIGHTS:return None
    # User-selected Latin faces can fall back differently in Qt and saved PDF.
    # Only genuine measured CJK faces are eligible for a CJK recommendation.
    if language=='zh' and target_family in ('Arial','Times New Roman','Cambria'):return None
    # Profiles cannot claim a CJK font that the measured face did not contain:
    # the CJK rows for Latin-only faces describe our fallback, not that PDF font.
    if body_language=='zh' and source_family in ('Arial','Times New Roman','Cambria'):return None
    size=profile.get('body_size');current_size=style.get('size')
    if type(size) not in (int,float) or type(current_size) not in (int,float):return None
    if not math.isfinite(size) or not math.isfinite(current_size) or not 4<=size<=300 or abs(current_size-size)>.01:return None
    ratio=math.sqrt(GLYPH_INK_HEIGHTS[source_family][body_language]/GLYPH_INK_HEIGHTS[target_family][language])
    ratio=max(.85,min(1.15,ratio))
    suggested=max(4.,min(300.,round(size*ratio,1)))
    if abs(suggested-size)<.05:return None
    return {**style,'color':list(style.get('color',DEFAULT['color'])),'size':suggested}


def validate_text_profile(profile):
    """Sanitize a small advisory payload without loading or inspecting font files."""
    if not isinstance(profile,dict):raise ValueError('文字建议无效。')
    size=profile.get('body_size')
    if type(size) not in (int,float) or not math.isfinite(size) or not 4<=size<=300:
        raise ValueError('文字建议字号无效。')
    language=profile.get('body_language','unknown')
    if language not in ('en','zh','mixed','unknown'):raise ValueError('文字建议语言无效。')
    font=profile.get('body_font','')
    if not isinstance(font,str) or len(font)>128:raise ValueError('文字建议字体无效。')
    return {'style':{**DEFAULT,'color':list(DEFAULT['color']),'size':float(size)},
            'body_size':float(size),'body_language':language,'body_font':font,
            'body_math_risk':bool(profile.get('body_math_risk',False)),
            'truncated':bool(profile.get('truncated',False))}


def page_text_profile(page):
    """Advisory body statistics, called off the first-frame path by the worker.

    Native extraction is isolated/preemptible by RenderService; Python analysis
    and the reply are bounded. Never extracts embedded images or font binaries.
    """
    weights={};groups={};spans_seen=chars_seen=0;truncated=False
    flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES
    blocks=page.get_text('dict',flags=flags)['blocks']
    for block in blocks:
        for line in block.get('lines',[]):
            for span in line['spans']:
                spans_seen+=1
                if spans_seen>2048 or chars_seen>=20000:
                    truncated=True;break
                font=span.get('font','')
                if re.search(r'math|symbol|cmsy|cmex',font,re.I):continue
                text=span.get('text','').strip()
                remaining=20000-chars_seen
                if len(text)>remaining:truncated=True
                text=text[:remaining];chars_seen+=len(text)
                size=round(float(span['size']),1)
                if not 4<=size<=300 or not text:continue
                weights[size]=weights.get(size,0)+len(text)
                group=groups.setdefault(size,{'en':0,'zh':0,'fonts':{},'math':False})
                group['en']+=len(re.findall(r'[A-Za-z]',text))
                group['zh']+=len(re.findall(r'[\u3400-\u9fff\U00020000-\U0002fa1f]',text))
                group['math'] |= bool(re.search(r'[=+*/^<>≤≥∑∫√\u0370-\u03ff\U0001d400-\U0001d7ff]',text))
                font=font[:128];group['fonts'][font]=group['fonts'].get(font,0)+len(text)
            if spans_seen>2048 or chars_seen>=20000:break
        if spans_seen>2048 or chars_seen>=20000:break
    size=max(weights,key=weights.get) if weights else 12.
    truncated |= chars_seen>=20000
    group=groups.get(size,{'en':0,'zh':0,'fonts':{},'math':False})
    en,zh=group['en'],group['zh'];total=en+zh
    language='unknown' if not total else 'zh' if zh/total>=.8 else 'en' if en/total>=.8 else 'mixed'
    font=max(group['fonts'],key=group['fonts'].get) if group['fonts'] else ''
    return validate_text_profile({'body_size':size,'body_language':language,'body_font':font,
                                  'body_math_risk':group['math'],'truncated':truncated})


def fonts_directory():
    return Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'


def available_font_families():
    return [name for name, files in FONT_FILES.items() if (fonts_directory()/files[0]).is_file()]


def font_style_capabilities(family):
    family=ALIASES.get(str(family).lower(),family)
    if family not in FONT_FILES:return {'bold':False,'italic':False,'bold_italic':False,'reason':'字体不可嵌入。'}
    files=FONT_FILES[family]
    def has(index):
        path=fonts_directory()/files[index]
        return path.is_file() and (index==0 or files[index]!=files[0])
    result={'bold':has(1),'italic':has(2),'bold_italic':has(3) and has(1) and has(2)}
    result['reason']='该字体缺少实体字重或斜体字形；请选用支持的字体。' if not all(result.values()) else ''
    return result


def style_for_text_span(span):
    name=span.get('font','').split('+')[-1]
    family=ALIASES.get(name.lower())
    if family is None:
        family=next((family for prefix,family in (('helvetica','Arial'),('times-','Times New Roman'),('courier','Consolas'))
                     if name.lower().startswith(prefix)),None)
    if family is None:
        compact=re.sub(r'[^a-z]','',name.lower())
        family=next((f for f in available_font_families() if re.sub(r'[^a-z]','',f.lower()) in compact),None)
    if family is None:raise ValueError('原文字体无法安全映射，请明确选择可嵌入字体。')
    color=span.get('color',0)
    rgb=[((color>>shift)&255)/255 for shift in (16,8,0)] if isinstance(color,int) else color
    return normalize_style({'font_family':family,'size':span['size'],'color':rgb,
        'bold':bool(span.get('flags',0)&16),'italic':bool(span.get('flags',0)&2),
        'underline':bool(span.get('char_flags',0)&2),'strikeout':bool(span.get('char_flags',0)&1)})


def normalize_style(style=None, base=None):
    result = {**DEFAULT, **(base or {}), **(style or {})}
    family = str(result['font_family'])
    family = ALIASES.get(family.lower(), family)
    family = next((f for f in FONT_FILES if f.lower()==family.lower()), family)
    if family not in available_font_families():
        raise ValueError('所选字体不可嵌入，请选择已安装的字体。')
    capability=font_style_capabilities(family)
    requested='bold_italic' if result['bold'] and result['italic'] else 'bold' if result['bold'] else 'italic' if result['italic'] else None
    if requested and not capability[requested]:raise ValueError(capability['reason'])
    size = float(result['size'])
    if not math.isfinite(size) or not 4 <= size <= 300:
        raise ValueError('字号需在 4 到 300 之间。')
    color = tuple(float(v) for v in result['color'])
    if len(color)!=3 or not all(math.isfinite(v) and 0<=v<=1 for v in color):
        raise ValueError('文字颜色必须为有效 RGB 值。')
    return {'font_family':family,'size':size,'color':list(color),
            **{name:bool(result[name]) for name in FLAGS}}


def normalize_runs(text, style, runs=None):
    if len(text)>100_000 or len(runs or [])>2000:
        raise ValueError('文本或样式段过多，请拆分文本框。')
    if not isinstance(text,str) or '\x00' in text:
        raise ValueError('文字内容无效。')
    result=[]; position=0
    for run in sorted(runs or [],key=lambda r:r['start']):
        start,end=run['start'],run['end']
        if (type(start) is not int or type(end) is not int or
                not position<=start<end<=len(text)):
            raise ValueError('文字样式范围无效或相互重叠。')
        if position<start: result.append({'start':position,'end':start,'style':dict(style)})
        result.append({'start':start,'end':end,'style':normalize_style(run.get('style'),style)})
        position=end
    if position<len(text):result.append({'start':position,'end':len(text),'style':dict(style)})
    return result


@lru_cache(maxsize=40)
def font_at(path):
    return fitz.Font(fontfile=path)


def text_html(text, style, runs, wrap_width=None):
    directory=fonts_directory(); faces={}; pieces=[]
    largest=max((r['style']['size'] for r in runs),default=style['size'])
    side_padding=largest*.15
    widths=[0.]*len(text)
    prepared=[]
    for run in runs:
        value=run['style']; variant=int(value['bold'])+2*int(value['italic'])
        preferred=directory/FONT_FILES[value['font_family']][variant]
        if not preferred.is_file():
            raise ValueError('所选字体样式文件缺失。')
        candidates=[preferred, directory/FONT_FILES['Microsoft YaHei'][variant],directory/FONT_FILES['Cambria'][variant]]
        if variant==0:candidates.append(directory/'seguisym.ttf')
        candidates=list(dict.fromkeys(p for p in candidates if p.is_file()))
        if variant:
            candidates=[p for p in candidates if (not value['bold'] or font_at(str(p)).flags['bold']) and
                        (not value['italic'] or font_at(str(p)).flags['italic'])]
        segments=[]; selected=None; chars=''
        def flush():
            if chars:
                segments.append((selected,chars))
        for char in text[run['start']:run['end']]:
            path=selected if char in '\r\n\t' and selected else next(
                (p for p in candidates if char in '\r\n\t' or font_at(str(p)).has_glyph(ord(char))),None)
            if path is None:
                raise ValueError(f'字体不支持字符 U+{ord(char):04X}，请保留原文字或使用公式对象。')
            if path!=selected:
                flush(); chars=''; selected=path
            chars+=char
        flush()
        offset=run['start']
        for path,chars in segments:
            prepared.append((path,chars,value,offset))
            for position,char in enumerate(chars,offset):
                widths[position]=font_at(str(path)).text_length(char,fontsize=value['size']) if not char.isspace() else 0.
            offset+=len(chars)
    breaks=set()
    if wrap_width is not None:
        limit=wrap_width-2*side_padding-.5
        for word in re.finditer(r'\S+',text):
            if sum(widths[word.start():word.end()])<=limit:continue
            line=0.
            for position in range(word.start(),word.end()):
                width=widths[position]
                if width>limit:
                    raise ValueError('文本框太窄，无法保持当前字号，请扩大宽度。')
                if line+width>limit:
                    breaks.add(position); line=0.
                line+=width
    for path,chars,value,offset in prepared:
        key=(path, value['bold'],value['italic'])
        face=faces.setdefault(key,f'pd{len(faces)}')
        rgb=','.join(str(round(c*255)) for c in value['color'])
        css=(f'font-family:{face};font-size:{value["size"]}pt;color:rgb({rgb});'
             f'font-weight:{"bold" if value["bold"] else "normal"};'
             f'font-style:{"italic" if value["italic"] else "normal"};'
             'text-decoration:none;')
        content=''.join(('<br>' if index in breaks else '')+
                        ('<br>' if char=='\n' else html.escape(char))
                        for index,char in enumerate(chars,offset))
        pieces.append(f'<span style="{css}">{content}</span>')
    css=''.join(f'@font-face{{font-family:{name};src:url({path.name});font-weight:{"bold" if bold else "normal"};font-style:{"italic" if italic else "normal"};}}'
                for (path,bold,italic),name in faces.items())
    css+=f'body{{margin:0;padding:{largest*.25}pt {side_padding}pt {largest*.1}pt;font-size:{style["size"]}pt;line-height:1.2;}}'
    return '<div>'+''.join(pieces)+'</div>',css,fitz.Archive(str(directory))


def draw_decorations(page,text,runs):
    """MuPDF HTML supports only one decoration; draw both as real PDF paths."""
    if not any(r['style']['underline'] or r['style']['strikeout'] for r in runs):return
    character_styles=[None]*len(text)
    for run in runs:
        character_styles[run['start']:run['end']]=[run['style']]*(run['end']-run['start'])
    position=0
    shape=page.new_shape(); pen=None
    for block in page.get_text('rawdict')['blocks']:
        for line in block.get('lines',[]):
            ux,uy=line['dir']; down=fitz.Point(-uy,ux)
            for span in line['spans']:
                for char in span['chars']:
                    value=char['c']
                    if value.isspace():continue
                    while position<len(text) and text[position].isspace():position+=1
                    if position>=len(text) or text[position]!=value:
                        raise ValueError('文字装饰无法与原字符精确匹配，已取消提交。')
                    style=character_styles[position]; position+=1
                    quad=fitz.recover_char_quad(line['dir'],span,char)
                    advance=quad.ul.distance_to(quad.ur)
                    origin=fitz.Point(char['origin'])
                    for flag,offset in (('underline',.08),('strikeout',-.28)):
                        if style[flag]:
                            first=origin+down*(span['size']*offset)
                            next_pen=(tuple(style['color']),max(.4,span['size']*.045))
                            if pen is not None and next_pen!=pen:
                                shape.finish(color=pen[0],width=pen[1])
                            pen=next_pen
                            shape.draw_line(first,first+fitz.Point(ux,uy)*advance)
    if pen is not None:
        shape.finish(color=pen[0],width=pen[1]);shape.commit(overlay=True)
