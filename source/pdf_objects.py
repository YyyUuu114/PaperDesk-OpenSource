"""Owned vector objects and deliberately constrained native PDF text transforms.

PDF syntax is tokenized, never searched with regex across strings or comments.
Unsupported content stays intact and is reported to the caller.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from collections import Counter
from dataclasses import dataclass

import pymupdf as fitz

KEY = 'PaperDeskObject'
MAX_CONTENT = 16 * 1024 * 1024
NUMBER = re.compile(rb'[+-]?(?:\d+\.?\d*|\.\d+)\Z')
SPACE = b'\x00\t\n\x0c\r '
DELIM = SPACE + b'()<>[]{}/%'


def tokens(data):
    """Yield (start,end,bytes); arrays/dictionaries are retained as one operand."""
    if len(data) > MAX_CONTENT:
        raise ValueError('页面内容过大，暂不支持精确对象编辑。')
    def one(i, depth=0):
        if depth > 64:
            raise ValueError('PDF 对象嵌套过深。')
        begin = i
        if data[i:i+1] == b'(':
            i += 1; nest = 1
            while i < len(data) and nest:
                c = data[i]; i += 1
                if c == 92: i += 1
                elif c == 40: nest += 1
                elif c == 41: nest -= 1
            if nest: raise ValueError('PDF 字符串不完整。')
        elif data[i:i+2] == b'<<' or data[i:i+1] == b'[':
            closing = b'>>' if data[i:i+2] == b'<<' else b']'
            i += 2 if closing == b'>>' else 1
            while i < len(data):
                i = skip(i)
                if data[i:i+len(closing)] == closing:
                    return i+len(closing)
                i = one(i, depth+1)
            raise ValueError('PDF 数组或字典不完整。')
        elif data[i:i+1] == b'<':
            i = data.find(b'>', i+1)
            if i < 0: raise ValueError('PDF 十六进制字符串不完整。')
            i += 1
        else:
            i += 1
            while i < len(data) and data[i] not in DELIM: i += 1
        if i <= begin: raise ValueError('无效 PDF 标记。')
        return i
    def skip(i):
        while i < len(data):
            if data[i] in SPACE: i += 1
            elif data[i] == 37:
                while i < len(data) and data[i] not in b'\r\n': i += 1
            else: break
        return i
    i = 0
    while (i := skip(i)) < len(data):
        end = one(i)
        yield i, end, data[i:end]
        i = end


@dataclass(frozen=True)
class Operation:
    start: int
    end: int
    op: bytes
    args: tuple


def operations(data):
    pending=[]; start=0; out=[]
    for a,b,v in tokens(data):
        operand = v[:1] in (b'/',b'(',b'<',b'[') or NUMBER.fullmatch(v) or v in (b'true',b'false',b'null')
        if operand:
            if not pending: start=a
            pending.append(v)
        else:
            if v in (b'BI',b'ID',b'EI'):
                raise ValueError('页面含内联图像，暂不支持精确对象编辑。')
            out.append(Operation(start if pending else a,b,v,tuple(pending)))
            pending=[]
    if pending: raise ValueError('PDF 指令缺少操作符。')
    return out


def matrix_value(doc,xref):
    typ,val=doc.xref_get_key(xref,'Matrix')
    if typ=='null': return fitz.Matrix(1,0,0,1,0,0)
    values=[float(x[2]) for x in tokens(val.encode()[1:-1])]
    if len(values)!=6 or not all(math.isfinite(v) for v in values):
        raise ValueError('对象变换矩阵无效。')
    return fitz.Matrix(values)


def pdf_array(values):
    return '['+' '.join(format(float(v),'.10g') for v in values)+']'


def content_digest(doc,xref):
    """Normalize in an isolated page before hashing (never clean live fonts).

    MuPDF may reformat/reorder equivalent instructions during ordinary redaction.
    Normalizing both versions avoids treating that serialization as corruption.
    """
    for page in doc:
        placement = next((x for x in page.get_xobjects() if x[0]==xref and not x[2]),None)
        if placement is not None:
            with fitz.open() as scratch:
                scratch.insert_pdf(doc,from_page=page.number,to_page=page.number,
                                   links=False,annots=False,widgets=False)
                scratch[0].clean_contents()
                match=next((x for x in scratch[0].get_xobjects() if x[1]==placement[1] and not x[2]),None)
                if match is None: raise ValueError('对象没有有效绘制调用。')
                return _resource_digest(scratch,match[0])
    raise ValueError('对象不属于独立页面绘制。')


def _resource_digest(doc,xref):
    """Canonical reachable object graph; xref renumbering/deflation independent."""
    seen={}; budget=[0]
    def obj(x,depth=0):
        if depth>40 or len(seen)>4096: raise ValueError('对象资源过于复杂。')
        if x in seen: return ['ref',seen[x]]
        seen[x]=len(seen)
        value=doc.xref_object(x,compressed=False).encode('utf8')
        stream=doc.xref_stream(x) if doc.xref_is_stream(x) else None
        aliases={}
        if doc.xref_get_key(x,'Subtype')==('name','/Form'):
            # Redaction can rename /fullpage to /Fm1 without changing the
            # referenced vector. Normalize local resource names and their calls.
            for category in ('XObject','Font','ExtGState','ColorSpace','Shading','Pattern'):
                kind,res=doc.xref_get_key(x,'Resources/'+category)
                if kind=='xref': res=doc.xref_object(int(res.split()[0])); kind='dict'
                if kind!='dict': continue
                values=[t[2] for t in tokens(res.encode()[2:-2])]; pos=0; names=[]
                while pos<len(values):
                    name=values[pos]; pos+=1
                    if not name.startswith(b'/') or pos>=len(values): raise ValueError('对象资源字典无效。')
                    names.append(name)
                    pos+=3 if pos+2<len(values) and values[pos].isdigit() and values[pos+1].isdigit() and values[pos+2]==b'R' else 1
                for n,name in enumerate(sorted(names)): aliases[name]=f'/{category}{n}'.encode()
            if stream is not None:
                stream=b' '.join(aliases.get(t[2],t[2]) for t in tokens(stream))
        budget[0]+=len(value)+(len(stream) if stream else 0)
        if budget[0]>64*1024*1024: raise ValueError('对象资源过大。')
        return [parse(value,depth,aliases), hashlib.sha256(stream).hexdigest() if stream is not None else None]
    def parse(data,depth,aliases):
        ts=[t[2] for t in tokens(data)]; result=[]; i=0
        while i<len(ts):
            t=ts[i]
            if i+2<len(ts) and t.isdigit() and ts[i+1].isdigit() and ts[i+2]==b'R':
                result.append(obj(int(t),depth+1)); i+=3; continue
            if t.startswith(b'<<'):
                inner=[q[2] for q in tokens(t[2:-2])]; pairs=[]; j=0
                while j<len(inner):
                    key=inner[j]; j+=1
                    if not key.startswith(b'/') or j>=len(inner): raise ValueError('PDF 字典无效。')
                    n=3 if j+2<len(inner) and inner[j].isdigit() and inner[j+1].isdigit() and inner[j+2]==b'R' else 1
                    val=b' '.join(inner[j:j+n]); j+=n
                    if key not in (b'/'+KEY.encode(),b'/Length',b'/Filter',b'/DecodeParms'):
                        pairs.append((aliases.get(key,key).decode('latin1'),val))
                result.append([(k,parse(v,depth+1,aliases)) for k,v in sorted(pairs)])
            elif t.startswith(b'['): result.append(parse(t[1:-1],depth+1,aliases))
            elif NUMBER.fullmatch(t): result.append(['number',float(t)])
            else: result.append(aliases.get(t,t).decode('latin1'))
            i+=1
        return result
    return hashlib.sha256(json.dumps(obj(xref),ensure_ascii=True,separators=(',',':')).encode()).hexdigest()


def metadata(doc,xref):
    typ,val=doc.xref_get_key(xref,KEY)
    if typ!='string': return None
    if len(val)>200000: raise ValueError('对象源码过大。')
    record=json.loads(val)
    if not isinstance(record,dict): raise ValueError('对象元数据无效。')
    if record.get('schema')!=1 or record.get('kind') not in ('text','formula','image'):
        raise ValueError('此对象版本暂不支持编辑。')
    if (not isinstance(record.get('id'),str) or not isinstance(record.get('source'),dict)
            or not isinstance(record.get('digest'),str)):
        raise ValueError('对象元数据不完整。')
    r=fitz.Rect(record['rect'])
    if not all(math.isfinite(v) for v in r) or r.is_empty: raise ValueError('对象边界无效。')
    return record


def tag(doc,xref,kind,rect,source,object_id=None):
    record={'schema':1,'id':object_id or uuid.uuid4().hex,'kind':kind,
            'rect':list(rect),'source':source,'digest':content_digest(doc,xref)}
    value=json.dumps(record,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    if len(value)>200000: raise ValueError('对象源码过大。')
    doc.xref_set_key(xref,KEY,fitz.get_pdf_str(value))
    return record


def validate_owned(doc,obj):
    if obj['kind']=='unknown': return obj
    ok=obj['digest']==content_digest(doc,obj['xref'])
    reason='' if ok else '对象内容已被其他操作修改，不能用旧源码覆盖。'
    if ok:
        try: exclusive_placement(doc,obj['page'],obj['xref'],obj['name'])
        except ValueError as exc: ok=False; reason=str(exc)
    return {**obj,'supported':ok,'reason':reason}


def list_owned(doc,index,revision,verify=True):
    page=doc[index]; out=[]
    for x,name,parent,bbox in page.get_xobjects():
        if parent: continue
        typ,_=doc.xref_get_key(x,KEY)
        if typ=='null': continue
        try:
            record=metadata(doc,x)
            if record is None: continue
            obj={**record,'page':index,'revision':revision,'xref':x,'name':name,
                 'supported':True,'reason':''}
            out.append(validate_owned(doc,obj) if verify else obj)
        except (ValueError,KeyError,TypeError,json.JSONDecodeError):
            out.append({'id':str(x),'kind':'unknown','page':index,'revision':revision,
                        'rect':list(page.rect*page.derotation_matrix),'xref':x,'name':name,
                        'supported':False,'reason':'对象元数据损坏或版本暂不支持。','source':{}})
    return out


def exclusive_placement(doc,index,xref,name,allow_shared_pages=False):
    """Only a once-called, top-level placement under identity CTM is editable."""
    uses=[]
    for p in doc:
        for x,n,parent,_ in p.get_xobjects():
            if x==xref: uses.append((p.number,n,parent))
    selected=[use for use in uses if use[0]==index] if allow_shared_pages else uses
    if selected!=[(index,name,0)]: raise ValueError('对象由多个位置共享，暂不能单独修改。')
    ctm=fitz.Matrix(1,0,0,1,0,0); stack=[]; hits=0
    for op in operations(doc[index].read_contents()):
        if op.op==b'q': stack.append(fitz.Matrix(ctm))
        elif op.op==b'Q':
            if not stack: raise ValueError('页面图形状态不平衡。')
            ctm=stack.pop()
        elif op.op==b'cm': ctm=fitz.Matrix([float(v) for v in op.args])*ctm
        elif op.op==b'Do' and op.args==(('/'+name).encode(),):
            hits+=1
            if any(abs(a-b)>1e-6 for a,b in zip(ctm,(1,0,0,1,0,0))):
                raise ValueError('对象处于额外页面变换中，暂不能安全修改。')
    if hits!=1: raise ValueError('对象调用不唯一或已被移除。')


def placement_after(page,previous):
    added=[x for x in page.get_xobjects() if not x[2] and x[0] not in previous]
    if len(added)!=1: raise ValueError('无法唯一确定新对象。')
    return added[0][0]


def strict_rect(page,rect):
    r=fitz.Rect(rect); bounds=page.rect*page.derotation_matrix
    if not all(math.isfinite(v) for v in r) or r.width<1 or r.height<1 or not bounds.contains(r):
        raise ValueError('对象边框须完整位于页面内，且宽高至少为 1 点。')
    return r


def affinity(old,new,proportional=True):
    sx=new.width/old.width; sy=new.height/old.height
    if proportional and abs(sx-sy)>1e-3*max(sx,sy):
        raise ValueError('此对象须等比缩放，不能拉伸原字形。')
    return fitz.Matrix(sx,0,0,sy,new.x0-sx*old.x0,new.y0-sy*old.y0)


def clipped_raster(page, ops, resources, data, revision):
    """Isolate the final bitmap on a raster page, retaining its graphics state."""
    draws = [op for op in ops if op.op == b'Do']
    allowed = {b'q', b'Q', b'cm', b're', b'W', b'W*', b'n', b'f', b'f*',
               b'g', b'G', b'rg', b'RG', b'k', b'K', b'gs', b'Do'}
    if (len(draws) != 1 or any(op.op not in allowed for op in ops)
            or len(draws[0].args) != 1 or draws[0].args[0] not in resources):
        return []
    draw = draws[0]
    matrix = fitz.Matrix(1, 0, 0, 1, 0, 0)
    page_matrix = unrotated_transform(page)
    clip = page.rect * page.derotation_matrix
    stack = []
    path = None
    fills = []
    for op in ops:
        if op.start > draw.end and op.op != b'Q':
            return []
        if op.op == b'q':
            stack.append((matrix, clip))
        elif op.op == b'Q':
            if not stack:
                return []
            matrix, clip = stack.pop()
        elif op.op == b'cm':
            matrix = fitz.Matrix([float(v) for v in op.args]) * matrix
        elif op.op == b're':
            if path is not None or not matrix.is_rectilinear:
                return []
            x, y, w, h = map(float, op.args)
            path = fitz.Rect(x,y,x+w,y+h).normalize() * matrix * page_matrix
        elif op.op in (b'W', b'W*'):
            if path is None:
                return []
            clip = clip & path
        elif op.op in (b'f', b'f*', b'n'):
            if op.op != b'n':
                fills.append((op.start, op.end))
            path = None
        elif op.op == b'Do':
            screen = matrix * page_matrix
            rect = (fitz.Rect(0,0,1,1) * screen) & clip
    if stack or rect.is_empty or abs(screen.a*screen.d-screen.b*screen.c) < 1e-8:
        return []
    return [{'kind':'native-image', 'id':f'raster:{draw.start}', 'page':page.number,
             'revision':revision, 'rect':list(rect), 'xref':resources[draw.args[0]],
             'supported':True, 'reason':'', 'start':draw.start, 'end':draw.end,
             'screen':list(screen), 'background_fills':fills,
             'content_digest':hashlib.sha256(data).hexdigest()}]


def native_images(doc,index,revision):
    """Recognize the simple insertion sequence used before owned images.

    The original Image resource is never modified; adoption replaces only one
    drawing group or the isolated bitmap on a clipped raster page.
    """
    page=doc[index]; data=page.read_contents(); ops=operations(data)
    resources={('/'+item[7]).encode():item[0] for item in page.get_images(full=True) if not item[-1]}
    if not resources:return []
    if any(op.op in (b'W',b'W*') for op in ops):
        return clipped_raster(page, ops, resources, data, revision)
    result=[]; depth=0; ctm=fitz.Matrix(1,0,0,1,0,0); stack=[]
    for pos,op in enumerate(ops):
        if (depth==0 and op.op==b'q' and pos+3<len(ops) and
                [v.op for v in ops[pos:pos+4]]==[b'q',b'cm',b'Do',b'Q'] and
                len(ops[pos+1].args)==6 and len(ops[pos+2].args)==1 and
                ops[pos+2].args[0] in resources and
                all(abs(a-b)<1e-6 for a,b in zip(ctm,(1,0,0,1,0,0)))):
            matrix=fitz.Matrix([float(v) for v in ops[pos+1].args])
            if abs(matrix.a*matrix.d-matrix.b*matrix.c)>1e-8:
                rect=fitz.Rect(0,0,1,1)*(matrix*unrotated_transform(page))
                result.append({'kind':'native-image','id':f'native:{pos}','page':index,'revision':revision,
                    'rect':list(rect),'xref':resources[ops[pos+2].args[0]],'supported':True,'reason':'',
                    'start':op.start,'end':ops[pos+3].end,'matrix':list(matrix), 'screen':list(matrix*unrotated_transform(page)),
                    'content_digest':hashlib.sha256(data).hexdigest()})
        if op.op==b'q':stack.append(fitz.Matrix(ctm)); depth+=1
        elif op.op==b'Q':
            if not stack:return []
            ctm=stack.pop(); depth-=1
        elif op.op==b'cm':ctm=fitz.Matrix([float(v) for v in op.args])*ctm
    if stack:return []
    return result or clipped_raster(page, ops, resources, data, revision)


def unrotated_transform(page):
    # PyMuPDF's matrix on a rotated cropped page omits the crop translation.
    # Coordinates here are always in the original, unrotated crop frame.
    return fitz.Matrix(1,0,0,-1,-page.cropbox.x0,page.mediabox.y1-page.cropbox.y0)


def clone_placement_for_page(doc,obj):
    """Isolate a once-used page binding without changing another page."""
    exclusive_placement(doc,obj['page'],obj['xref'],obj['name'],allow_shared_pages=True)
    xref=doc.get_new_xref();doc.update_object(xref,doc.xref_object(obj['xref']))
    doc.update_stream(xref,doc.xref_stream(obj['xref']))
    set_page_xobject(doc,doc[obj['page']],obj['name'],f'{xref} 0 R')
    return {**obj,'xref':xref}


def set_page_xobject(doc,page,name,value):
    """Change one name without modifying a shared page resource dictionary."""
    typ,resource=doc.xref_get_key(page.xref,'Resources')
    resource=doc.xref_object(int(resource.split()[0])) if typ=='xref' else resource
    resource_xref=doc.get_new_xref();doc.update_object(resource_xref,resource)
    typ,xobjects=doc.xref_get_key(resource_xref,'XObject')
    xobjects=doc.xref_object(int(xobjects.split()[0])) if typ=='xref' else xobjects
    xobjects_xref=doc.get_new_xref();doc.update_object(xobjects_xref,xobjects)
    doc.xref_set_key(xobjects_xref,name,value)
    doc.xref_set_key(resource_xref,'XObject',f'{xobjects_xref} 0 R')
    doc.xref_set_key(page.xref,'Resources',f'{resource_xref} 0 R')


def omit_operations(page,data,operations_to_remove):
    chunks = []
    cursor = 0
    for op in operations_to_remove:
        chunks.extend((data[cursor:op.start], b' '))
        cursor = op.end
    chunks.append(data[cursor:])
    doc = page.parent
    stream = doc.get_new_xref()
    doc.update_object(stream,'<<>>')
    doc.update_stream(stream,b''.join(chunks))
    page.set_contents(stream)


def adopt_image(doc,handle):
    page=doc[handle['page']]; data=page.read_contents()
    if hashlib.sha256(data).hexdigest()!=handle['content_digest']:
        raise ValueError('图片页面已变化，请重新选择。')
    xref=doc.get_new_xref(); name=f'PDImage{xref}'
    bbox=fitz.Rect(handle['rect'])*~unrotated_transform(page)
    doc.update_object(xref,f'<< /Type /XObject /Subtype /Form /FormType 1 /BBox {pdf_array(bbox)} '
                      f'/Resources << /XObject << /Image {handle["xref"]} 0 R >> >> >>')
    if 'background_fills' in handle:
        # Retain clipping, transforms and ExtGState, but leave background paints
        # on the original page. Copy resources before changing the page binding.
        kind, resource = doc.xref_get_key(page.xref, 'Resources')
        if kind not in ('dict', 'xref'):
            raise ValueError('无法读取图片资源。')
        doc.xref_set_key(xref, 'Resources', resource)
        isolated = data
        for start, end in reversed(handle['background_fills']):
            isolated = isolated[:start] + b'n' + isolated[end:]
        doc.update_stream(xref, isolated)
        background = data[:handle['start']] + b' ' + data[handle['end']:]
        updated = b'q\n' + background + b'\nQ\n' + f'/{name} Do'.encode()
    else:
        matrix=' '.join(format(v,'.10g') for v in handle['matrix'])
        doc.update_stream(xref,f'q {matrix} cm /Image Do Q'.encode())
        updated = data[:handle['start']] + f'/{name} Do'.encode() + data[handle['end']:]
    # Copy page resource dictionaries before adding a name; never edit shared
    # imported resources in place.
    typ,value=doc.xref_get_key(page.xref,'Resources')
    resource=doc.xref_object(int(value.split()[0])) if typ=='xref' else value
    resource_xref=doc.get_new_xref();doc.update_object(resource_xref,resource)
    typ,value=doc.xref_get_key(resource_xref,'XObject')
    xobjects=doc.xref_object(int(value.split()[0])) if typ=='xref' else value
    xobjects_xref=doc.get_new_xref();doc.update_object(xobjects_xref,xobjects)
    doc.xref_set_key(xobjects_xref,name,f'{xref} 0 R')
    doc.xref_set_key(resource_xref,'XObject',f'{xobjects_xref} 0 R')
    doc.xref_set_key(page.xref,'Resources',f'{resource_xref} 0 R')
    stream=doc.get_new_xref();doc.update_object(stream,'<<>>')
    doc.update_stream(stream,updated)
    page.set_contents(stream)
    image=doc.extract_image(handle['xref'])
    source={'format':'image','pixel_width':image['width'],'pixel_height':image['height'],
            'sha256':hashlib.sha256(image['image']).hexdigest(),'adopted':True}
    record=tag(doc,xref,'image',handle['rect'],source)
    return {**record,'xref':xref,'name':name,'page':handle['page']}


def check_no_redactions(page):
    if any(a.type[0]==fitz.PDF_ANNOT_REDACT for a in page.annots() or []):
        raise ValueError('页面有尚未应用的擦除标记；请先单独处理，不能由本操作代为提交。')


def intersects(a,b):
    return not (fitz.Rect(a)&fitz.Rect(b)).is_empty


def math_trace(spans):
    for s in spans:
        if re.search(r'math|symbol|cmsy|cmex|cmmi|msam|msbm|cambria',s.get('font',''),re.I): return True
        for c in s.get('chars',()):
            code=c[0]
            if (code in (0xb2, 0xb3, 0xb9, 0x2070, 0x2071, 0x207f)
                    or 0x2074 <= code <= 0x207e or 0x2080 <= code <= 0x209c
                    or 0x2200 <= code <= 0x22ff or 0x27c0 <= code <= 0x27ef
                    or 0x2980 <= code <= 0x2aff or 0x1d400 <= code <= 0x1d7ff):
                return True
    return False


def overlapping_text_runs(runs):
    """Detect superimposed glyphs from distinct text paints, allowing ordinary kerning."""
    glyphs = sorted((tuple(c[3]), i) for i, chars in enumerate(runs)
                    for c in chars if not fitz.Rect(c[3]).is_empty)
    active = []
    for (left, top, right, bottom), run in glyphs:
        active = [entry for entry in active if entry[2] > left]
        for x0, y0, x1, y1, other in active:
            if other == run:
                continue
            if (min(right, x1) - left >= .65 * min(right-left, x1-x0)
                    and min(bottom, y1) - max(top, y0) >= .65 * min(bottom-top, y1-y0)):
                return True
        active.append((left, top, right, bottom, run))
    return False


def _line_hits_rect(start, end, rect):
    first, last = 0., 1.
    for a, b, lower, upper in ((start.x, end.x, rect.x0, rect.x1),
                               (start.y, end.y, rect.y0, rect.y1)):
        if a == b:
            if not lower <= a <= upper:
                return False
            continue
        entry, exit = sorted(((lower - a) / (b - a), (upper - a) / (b - a)))
        first, last = max(first, entry), min(last, exit)
        if first > last:
            return False
    return True


def _curve_hits_rect(points, rect, depth=0):
    if (max(p.x for p in points) < rect.x0 or min(p.x for p in points) > rect.x1
            or max(p.y for p in points) < rect.y0 or min(p.y for p in points) > rect.y1):
        return False
    if depth == 5:
        return True
    a, b, c, d = points
    ab, bc, cd = (a + b) / 2, (b + c) / 2, (c + d) / 2
    left, right = (ab + bc) / 2, (bc + cd) / 2
    midpoint = (left + right) / 2
    return (_curve_hits_rect((a, ab, left, midpoint), rect, depth + 1)
            or _curve_hits_rect((midpoint, right, cd, d), rect, depth + 1))


def _stroke_hits_rect(drawing, rect):
    first = previous = None
    for kind, value, *points in drawing['items']:
        if kind in ('re', 'qu'):
            q = value.quad if kind == 're' else value
            corners = (q.ul, q.ur, q.lr, q.ll)
            if any(_line_hits_rect(a, b, rect) for a, b in zip(corners, corners[1:] + corners[:1])):
                return True
            first = previous = None
        elif kind in ('l', 'c'):
            if previous != value:
                first = value
            previous = points[-1]
            if kind == 'l' and _line_hits_rect(value, previous, rect):
                return True
            if kind == 'c' and _curve_hits_rect((value, *points), rect):
                return True
        else:
            return True
    return bool(drawing.get('closePath') and first is not None and _line_hits_rect(previous, first, rect))


def _fill_hits_rect(drawing, rect):
    edges = []
    first = previous = None
    for kind, value, *points in drawing['items']:
        if kind not in ('l', 're', 'qu'):
            # Curved fills may wrap around the rectangle. Require a proof for
            # their interior before permitting a move across the foreground.
            return True
        if first is not None and (kind != 'l' or previous != value):
            edges.append((previous, first))
            first = previous = None
        if kind == 'l':
            if first is None:
                first = value
            previous = points[0]
            edges.append((value, previous))
        else:
            q = value.quad if kind == 're' else value
            corners = (q.ul, q.ur, q.lr, q.ll)
            if kind == 're' and points[0] == -1:
                corners = corners[::-1]
            edges.extend(zip(corners, corners[1:] + corners[:1]))
    if first is not None:
        edges.append((previous, first))
    center = (rect.tl + rect.br) / 2
    winding = 0
    for start, end in edges:
        if _line_hits_rect(start, end, rect):
            return True
        if min(start.y, end.y) <= center.y < max(start.y, end.y):
            crossing = start.x + (center.y - start.y) * (end.x - start.x) / (end.y - start.y)
            if crossing > center.x:
                winding += 1 if end.y > start.y else -1
    return bool(winding % 2 if drawing['even_odd'] else winding)


def check_native_text_paths(page, rect, spans):
    """Keep the guard for strokes through lettering without treating a frame as filled."""
    if not spans:
        return
    bboxlog = page.get_bboxlog()
    first_paint = min(span['seqno'] for span in spans)
    ink = []
    rect = fitz.Rect(rect)
    for span in spans:
        paint_bounds = fitz.Rect(bboxlog[span['seqno']][1])
        ink.extend(r for char in span['chars'] if char[0] not in (9, 10, 13, 32, 160)
                   if not (r := fitz.Rect(char[3]) & rect & paint_bounds).is_empty)
    for drawing in page.get_drawings():
        bounds = fitz.Rect(drawing['rect'])
        # Background fill stays in place. For foreground fills, test the actual
        # polygon, including holes, before accepting a selection inside its box.
        if 'f' in drawing['type'] and drawing['seqno'] > first_paint and any(
                intersects(bounds, r) and _fill_hits_rect(drawing, r) for r in ink):
            raise ValueError('文字与矢量笔画交叉，不能安全独立编辑。')
        if 's' in drawing['type']:
            half_width = max(.25, (drawing.get('width') or 0.) / 2)
            padding = (-half_width, -half_width, half_width, half_width)
            expanded = bounds + padding
            if intersects(expanded, rect) and any(
                    intersects(expanded, r) and _stroke_hits_rect(drawing, r + padding) for r in ink):
                raise ValueError('文字与矢量笔画交叉，不能安全独立编辑。')


_PATH_BUILD = {b'm', b'l', b'c', b'v', b'y', b'h', b're'}
_PATH_END = {b'n', b'S', b's', b'f', b'F', b'f*', b'B', b'B*', b'b', b'b*'}


def _clip_rectangle(op, matrix):
    if len(op.args) != 4:
        raise ValueError('文字剪裁矩形无效。')
    if not ((abs(matrix.b) < 1e-7 and abs(matrix.c) < 1e-7)
            or (abs(matrix.a) < 1e-7 and abs(matrix.d) < 1e-7)):
        return False
    x, y, width, height = map(float, op.args)
    return fitz.Rect(x, y, x + width, y + height).normalize() * matrix


def native_plan(doc,index,rect,allow_math=False,*,expected_origins=None):
    """Map complete, self-contained q BT...ET Q groups to selected glyphs.

    Isolation changes no operators/fonts. We retain every graphics/path/image
    byte outside the selected text groups. No clip-and-copy of page backgrounds.
    """
    page=doc[index]; rect=strict_rect(page,rect); check_no_redactions(page)
    data=page.read_contents(); ops=operations(data)
    if len(ops)>150000: raise ValueError('页面指令过多，暂不支持文字对象隔离。')
    groups=[]; begin=None; stack=[]; ctm=fitz.Matrix(1,0,0,1,0,0)
    clip_by_group = {}
    clips = ()
    clip_path = None
    pending_clip = False
    page_transform = unrotated_transform(page)
    for i,op in enumerate(ops):
        if op.op==b'q': stack.append((fitz.Matrix(ctm), clips))
        elif op.op==b'Q':
            if not stack: raise ValueError('页面图形状态不平衡。')
            ctm, clips = stack.pop()
        elif op.op==b'cm': ctm=fitz.Matrix([float(v) for v in op.args])*ctm
        elif op.op in _PATH_BUILD:
            clip_path = _clip_rectangle(op, ctm * page_transform) if op.op == b're' and clip_path is None else False
        elif op.op in (b'W', b'W*'):
            pending_clip = True
        elif op.op in _PATH_END:
            if pending_clip:
                clips += (clip_path if clip_path is not None else False,)
            clip_path, pending_clip = None, False
        elif op.op==b'BT':
            if begin is not None: raise ValueError('嵌套文字对象暂不支持。')
            begin=(i,fitz.Matrix(ctm),clips)
        elif op.op==b'ET':
            if begin is None: raise ValueError('文字对象不完整。')
            j,c,text_clips=begin; begin=None
            left=j-1; right=i+1
            # Tagged PDFs wrap BT/ET in marked-content spans. These have no
            # graphics-state effect; retain the complete q BDC BT ET EMC Q.
            prefix_state = {b'BDC',b'BMC',b'cm',b'gs',b'rg',b'RG',b'g',b'G',b'k',b'K',
                            b'w',b'J',b'j',b'M',b'd',b'ri',b'i',b'W',b'W*',b'n'} | _PATH_BUILD
            while left>=0 and ops[left].op in prefix_state: left-=1
            while right<len(ops) and ops[right].op==b'EMC': right+=1
            if left<0 or right>=len(ops) or ops[left].op!=b'q' or ops[right].op!=b'Q':
                raise ValueError('原生文字没有独立图形状态边界，暂不能保真变换。')
            inside=ops[j+1:i]
            show=next((n for n,o in enumerate(inside) if o.op in (b'Tj',b'TJ',b"'",b'"')),None)
            if show is None: continue
            if not any(o.op==b'Tf' for o in inside[:show]) or not any(o.op in (b'Tm',b'Td',b'TD') for o in inside[:show]):
                raise ValueError('文字依赖前一对象的字体或位置，暂不能独立变换。')
            if any(o.op==b'Tr' and o.args!=(b'0',) for o in inside):
                raise ValueError('描边、隐藏或剪裁文字暂不支持。')
            if any(o.op in (b'cm',b'q',b'Q',b'Do') for o in inside):
                raise ValueError('复杂文字对象暂不支持。')
            groups.append((ops[left].start,ops[right].end,ops[j].start,c))
            clip_by_group[ops[j].start] = text_clips
    if begin is not None or stack: raise ValueError('页面图形状态不完整。')
    if not groups or len(groups)>600: raise ValueError('此页面暂不能安全隔离文字。')
    # Unrelated Forms are allowed. Suppress their Do only in the analysis copy;
    # any selected glyph inside a Form fails the exact coverage check below.
    calls=[(o.start,o.end) for o in ops if o.op==b'Do']
    selected=[]; covered=[]; selected_keys=[]; selected_clips = set()
    origins = Counter()
    def glyph_key(c):
        return (c[0],*(round(v,3) for v in c[2]),*(round(v,3) for v in c[3]))
    with fitz.open() as scratch:
        scratch.insert_pdf(doc,from_page=index,to_page=index,links=False,annots=False,widgets=False)
        p=scratch[0]; x=scratch.get_new_xref(); scratch.update_object(x,'<<>>'); scratch.update_stream(x,b'')
        p.set_contents(x)
        for g in groups:
            chunks=[]; cursor=0
            removals=[(other[0],other[1]) for other in groups if other is not g]+calls
            for a,b in sorted(removals):
                chunks.append(data[cursor:a]); cursor=b
            chunks.append(data[cursor:])
            scratch.update_stream(x,b''.join(chunks))
            traces=p.get_texttrace()
            chars=[fitz.Rect(c[3]) for t in traces for c in t['chars'] if c[0] not in (9,10,13,32,160)]
            if not any(intersects(r,rect) for r in chars): continue
            tolerance=rect+(-.5,-.5,.5,.5)
            if any(not tolerance.contains(r) for r in chars):
                raise ValueError('选区只覆盖原生文字对象的一部分；请选完整文本块。')
            if not allow_math and math_trace(traces): raise ValueError('此块含数学字体或公式，请使用公式编辑。')
            if any(t.get('type',0)!=0 for t in traces):
                raise ValueError('隐藏或描边文字暂不支持几何编辑。')
            for clip in clip_by_group[g[2]]:
                if clip is False or any(not clip.contains(r) for r in chars):
                    raise ValueError('文字处于复杂剪裁路径中，暂不能安全搬移。')
                selected_clips.add(tuple(clip))
            selected.append(g); covered.extend(chars)
            if expected_origins is not None:
                origins.update((t['font'], tuple(c[2])) for t in traces for c in t['chars']
                               if not chr(c[0]).isspace())
            selected_keys.extend(glyph_key(c) for t in traces for c in t['chars'] if c[0] not in (9,10,13,32,160))
    if not selected: raise ValueError('选区内没有可独立变换的原生文字。')
    if expected_origins is not None and origins != expected_origins:
        raise ValueError('无法单独定位所选原文，已保留文字。')
    spans = page.get_texttrace()
    runs = [[c for c in t['chars'] if c[0] not in (9,10,13,32,160) and intersects(c[3],rect)] for t in spans]
    actual = [glyph_key(c) for run in runs for c in run]
    if Counter(actual)!=Counter(selected_keys):
        raise ValueError('选区包含嵌套或重叠文字，不能精确隔离全部字形。')
    if overlapping_text_runs(runs):
        raise ValueError('选区包含重叠文字，不能单独搬移。')
    selected_spans = [span for span, run in zip(spans, runs) if run]
    check_native_text_paths(page, rect, selected_spans)
    horizontal = all(abs(span['dir'][0] - 1) <= .01 and abs(span['dir'][1]) <= .01 for span in selected_spans)
    return {'data':data,'groups':selected,'rect':list(rect),'glyph_count':len(covered),
            'clips':sorted(selected_clips),'horizontal':horizontal}


def transformed_native_stream(page,plan,target):
    old=fitz.Rect(plan['rect']); target=strict_rect(page,target)
    if any(not fitz.Rect(r).contains(target) for r in plan.get('clips',[])):
        raise ValueError('目标超出原文字的剪裁范围，请调整边框。')
    affine=affinity(old,target)
    # Obtain unrotated crop coordinate transform without changing the live page.
    rot=page.rotation
    try:
        page.set_rotation(0); t=page.transformation_matrix
    finally: page.set_rotation(rot)
    world=t*affine*~t
    data=plan['data']; chunks=[]; cursor=0
    for start,end,bt,ctm in plan['groups']:
        if abs(ctm.a*ctm.d-ctm.b*ctm.c)<1e-10: raise ValueError('文字变换矩阵不可逆。')
        local=ctm*world*~ctm
        cmd=(' '.join(format(v,'.10g') for v in local)+' cm\n').encode()
        chunks.extend((data[cursor:bt],cmd)); cursor=bt
    chunks.append(data[cursor:])
    return b''.join(chunks)


def outside_equal(before,after,rect,scale=2):
    """Compare every device pixel outside the change area (+1px antialias edge)."""
    if (before.width,before.height,before.n)!=(after.width,after.height,after.n): return False
    r=fitz.Rect(rect)*fitz.Matrix(scale,scale)
    x0=max(0,int(math.floor(r.x0))-1); x1=min(before.width,int(math.ceil(r.x1))+1)
    y0=max(0,int(math.floor(r.y0))-1); y1=min(before.height,int(math.ceil(r.y1))+1)
    a=before.samples; b=after.samples; stride=before.stride; n=before.n
    for y in range(before.height):
        start=y*stride; end=start+stride
        if y<y0 or y>=y1:
            if a[start:end]!=b[start:end]: return False
        elif a[start:start+x0*n]!=b[start:start+x0*n] or a[start+x1*n:end]!=b[start+x1*n:end]:
            return False
    return True


def set_page_stream(page, data):
    """Replace this page's content without modifying any shared stream."""
    doc = page.parent
    xref = doc.get_new_xref()
    doc.update_object(xref, '<<>>')
    doc.update_stream(xref, data)
    page.set_contents(xref)


def check_independent_page(page):
    """A page-tree node may reference the same leaf more than once."""
    doc = page.parent
    kind, parent = doc.xref_get_key(page.xref,'Parent')
    if kind == 'xref':
        kind, kids = doc.xref_get_key(int(parent.split()[0]),'Kids')
        if kind == 'xref':
            kids = doc.xref_object(int(kids.split()[0]))
        children = re.findall(r'(\d+)\s+\d+\s+R\b',kids)
        if children.count(str(page.xref)) > 1:
            raise ValueError('多个页码共用此页内容，请先将本页导出到独立 PDF 再编辑。')


def check_text_growth(page, old, target):
    """Check newly occupied space when resizing or reflowing a box in place."""
    if abs(target.x0-old.x0) > .5 or abs(target.y0-old.y0) > .5:
        return
    original = old + (-.1,-.1,.1,.1)
    if original.contains(target):
        return
    def collides(rect):
        overlap = target & rect
        return not overlap.is_empty and not original.contains(overlap)
    def blocked():
        raise ValueError('文字将覆盖相邻内容，请减小字号、缩短文字或移到空白处。')
    for span in page.get_texttrace():
        if not collides(fitz.Rect(span['bbox'])):
            continue
        if any(collides(fitz.Rect(ch[3])) for ch in span['chars'] if not chr(ch[0]).isspace()):
            blocked()
    # An existing solid panel or the blank margin of a scan can continue
    # underneath the enlarged box. Check the visible extension, including
    # clipped graphics and image pixels, before exempting an existing backdrop.
    extensions = [fitz.Rect(old.x1,target.y0,target.x1,target.y1),
                  fitz.Rect(target.x0,old.y1,min(target.x1,old.x1),target.y1)]
    inspected_backdrop = False
    for kind, bounds in page.get_bboxlog():
        box = fitz.Rect(bounds)
        if 'text' in kind or not collides(box):
            continue
        if not box.contains(old):
            blocked()
        if not inspected_backdrop:
            for strip in extensions:
                if strip.is_empty:
                    continue
                if strip.get_area()*4 > 8_000_000:
                    blocked()
                pixels = page.get_pixmap(matrix=fitz.Matrix(2,2),clip=strip*page.rotation_matrix)
                if not pixels.is_unicolor:
                    blocked()
            inspected_backdrop = True
    if any(collides(a.rect) for a in page.annots() or ()):
        blocked()


def _word_change(original, edited):
    if original == edited:
        return None
    start = 0
    while start < min(len(original), len(edited)) and original[start] == edited[start]:
        start += 1
    end, new_end = len(original), len(edited)
    while end > start and new_end > start and original[end-1] == edited[new_end-1]:
        end -= 1
        new_end -= 1
    while start and original[start-1].isalpha():
        start -= 1
    while end < len(original) and original[end].isalpha():
        end += 1
        new_end += 1
    old, new = original[start:end], edited[start:new_end]
    if not all(re.fullmatch('[a-zA-Z]{1,80}', word) for word in (old, new)):
        return None
    return start, old.encode(), new.encode()


def _word_candidates(page, data, old, new):
    fonts = {font[4].encode():font for font in page.get_fonts()}
    font, size, spacing = None, 0., 0.
    stack = []
    for op in operations(data):
        args = op.args
        if op.op == b'q':
            stack.append((font,size,spacing))
        elif op.op == b'Q' and stack:
            font,size,spacing = stack.pop()
        elif op.op == b'Tf' and len(args) == 2:
            font, size = fonts.get(args[0][1:]), float(args[1])
        elif op.op == b'Tc' and len(args) == 1:
            spacing = float(args[0])
        elif op.op in (b'Tj', b'TJ') and len(args) == 1 and font and size:
            if old not in args[0] and old.hex().encode() not in args[0].lower():
                continue
            if font[2] not in ('Type1','TrueType','MMType1'):
                continue
            doc = page.parent
            kind, widths = doc.xref_get_key(font[0],'Widths')
            if kind == 'xref':
                widths = doc.xref_object(int(widths.split()[0]))
            if kind in ('array','xref'):
                first = int(doc.xref_get_key(font[0],'FirstChar')[1])
                values = [float(tok) for _,_,tok in tokens(widths.encode().strip()[1:-1])]
            elif kind == 'null' and font[3] in fitz.Base14_fontdict.values():
                base = fitz.Font(fontname=font[3])
                first = 0
                values = [round(base.glyph_advance(c)*1000) for c in range(128)]
            else:
                continue
            if any(c < first or c-first >= len(values) or not values[c-first] for c in old+new):
                continue
            delta = sum(values[c-first] for c in new)-sum(values[c-first] for c in old)
            delta += (len(new)-len(old))*spacing*1000/size
            array = args[0][1:-1] if op.op == b'TJ' else args[0]
            for a,b,string in tokens(array):
                if string.startswith(b'<') and re.fullmatch(rb'<(?:[a-fA-F0-9]{2})*>',string):
                    decoded = bytes.fromhex(string[1:-1].decode())
                    def encode(s):
                        return b'<'+s.hex().encode()+b'>'
                elif string.startswith(b'(') and b'\\' not in string and b'(' not in string[1:-1]:
                    decoded = string[1:-1]
                    def encode(s):
                        return b'('+s+b')'
                else:
                    continue
                for hit in re.finditer(re.escape(old),decoded):
                    left = encode(decoded[:hit.start()]+new)
                    right = encode(decoded[hit.end():])
                    body = array[:a]+left+b' '+format(delta,'.9f').encode()+b' '+right+array[b:]
                    yield data[:op.start]+b'['+body+b'] TJ'+data[op.end:]


def native_word_stream(page, source_rect, original, edited):
    """Prove the edit against exact original character origins and visible page pixels."""
    change = _word_change(original, edited)
    if not change:
        return None
    offset, old, new = change
    raw = page.get_text('rawdict',flags=fitz.TEXTFLAGS_RAWDICT & ~fitz.TEXT_PRESERVE_IMAGES)
    for block in raw['blocks']:
        if block.get('type') or not (source_rect+(-1,-1,1,1)).contains(fitz.Rect(block['bbox'])):
            continue
        lines = [[ch for span in line['spans'] for ch in span['chars']] for line in block['lines']]
        block_text = '\n'.join(''.join(ch['c'] for ch in line) for line in lines)
        if block_text.replace('\xa0',' ') != original.replace('\xa0',' '):
            continue
        chars = [ch for line in lines for ch in [*line,None]]
        selected = chars[offset:offset+len(old)]
        if len(selected) != len(old) or any(ch is None for ch in selected):
            return None
        area = fitz.Rect(selected[0]['bbox'])
        for ch in selected[1:]:
            area |= fitz.Rect(ch['bbox'])
        break
    else:
        return None
    data = page.read_contents()
    with fitz.open() as scratch:
        scratch.insert_pdf(page.parent, from_page=page.number, to_page=page.number,
                           links=False, annots=False, widgets=False)
        probe = scratch[0]
        # Compare two renders of the same annotation-free copy.
        before = checked_pixmap(probe)
        def glyphs():
            return [(span['font'],char[0],char[1],char[2]) for span in probe.get_texttrace()
                    for char in span['chars']]
        initial = glyphs()
        def same(a,b):
            return a[:3] == b[:3] and math.dist(a[3],b[3]) < .01
        anchors = [i for i,glyph in enumerate(initial) if glyph[1] == old[0]
                   and math.dist(glyph[3],selected[0]['origin']) < .01]
        if len(anchors) != 1:
            return None
        pos = anchors[0]
        if [glyph[1] for glyph in initial[pos:pos+len(old)]] != list(old):
            return None
        for count, candidate in enumerate(_word_candidates(page,data,old,new)):
            if count >= 24:
                break
            set_page_stream(probe,candidate)
            text = probe.get_textbox(area+(-.2,-.2,.2,.2)).strip()
            if text != new.decode():
                continue
            current = glyphs()
            replaced = current[pos:pos+len(new)]
            if (len(current) != len(initial)-len(old)+len(new)
                    or [g[1] for g in replaced] != list(new) or any(not g[2] for g in replaced)
                    or not all(same(a,b) for a,b in zip(initial[:pos],current[:pos]))
                    or not all(same(a,b) for a,b in zip(initial[pos+len(old):],current[pos+len(new):]))):
                continue
            if outside_equal(before,checked_pixmap(probe),area*probe.rotation_matrix):
                return candidate
    return None


def checked_pixmap(page,scale=2):
    if page.rect.width*page.rect.height*scale*scale > 8_000_000:
        raise ValueError('页面过大，无法在当前像素预算内验证保真编辑。')
    return page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False)
