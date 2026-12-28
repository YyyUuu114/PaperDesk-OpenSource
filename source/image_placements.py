"""Hit-test and isolate individual page image calls without repainting their neighbours."""
import hashlib

import pymupdf as fitz
import pdf_objects as objects


_UNIT = fitz.Rect(0, 0, 1, 1)
_IDENTITY = fitz.Matrix(1, 0, 0, 1, 0, 0)
_END_PATH = {b'n', b'S', b's', b'f', b'F', b'f*', b'B', b'B*', b'b', b'b*'}
_LOCAL = {b'q', b'Q', b'cm', b're', b'W', b'W*', b'n', b'Do', b'm', b'l', b'h',
          b'gs', b'w', b'M', b'J', b'j', b'RG', b'rg', b'G', b'g', b'K', b'k'}


def placements(doc, index, revision):
    page = doc[index]
    resources = page.get_images(full=True)
    if not resources:
        return [], {}
    images = {('/'+i[7]).encode(): i[0] for i in resources if not i[-1]}
    large = {i[0] for i in resources if i[2]*i[3] > 16_000_000}
    data = page.read_contents()
    ops = objects.operations(data)
    calls = {op.args[0]: op.start for op in ops if op.op == b'Do' and len(op.args) == 1}
    if not images:
        return [], calls
    if any(op.op in (b'W', b'W*') for op in ops):
        raster = objects.clipped_raster(page, ops, images, data, revision)
        if raster:
            return raster, calls
    page_matrix = objects.unrotated_transform(page)
    bounds = page.rect * page.derotation_matrix
    ctm, clip = _IDENTITY, bounds
    path, clipping = None, False
    clip_paths = ()
    stack, found = [], []
    digest = hashlib.sha256(data).hexdigest()
    # A localized rectangular clip travels with its picture. Lift the whole
    # q/Q group only when it contains nothing except that image and geometry.
    for op in ops:
        kind = op.op
        if stack and kind not in _LOCAL:
            stack[-1]['local'] = False
        if kind == b'q':
            stack.append(dict(start=op.start, ctm=ctm, clip=clip, paths=clip_paths,
                              first=len(found), local=path is None, styles=False))
        elif kind == b'Q':
            if not stack:
                return [], calls
            scope = stack.pop()
            ctm, clip, clip_paths = scope['ctm'], scope['clip'], scope['paths']
            if stack and not scope['local']:
                stack[-1]['local'] = False
            if stack and scope['styles']:
                stack[-1]['styles'] = True
            if scope['local'] and len(found) == scope['first']+1:
                found[-1].update(start=scope['start'], end=op.end, parent=ctm, outer_clip=clip,
                                 keep_group=scope['styles'] or bool(found[-1]['paths']))
        elif kind == b'cm':
            ctm = fitz.Matrix(tuple(map(float, op.args))) * ctm
        elif kind == b're':
            x,y,w,h = map(float, op.args)
            path = (fitz.Rect(x,y,x+w,y+h).normalize() * ctm * page_matrix
                    if path is None and ctm.is_rectilinear else False)
        elif kind in (b'm', b'l'):
            if path is None and kind == b'm':
                path = []
            if isinstance(path, list):
                if kind == b'm':
                    path.append([])
                path[-1].append(tuple(fitz.Point(*map(float, op.args))*ctm*page_matrix))
            else:
                path = False
        elif kind in (b'c', b'v', b'y'):
            path = False
        elif kind == b'gs' and stack:
            stack[-1]['styles'] = True
        elif kind in (b'W', b'W*'):
            clipping = kind
        elif kind in _END_PATH:
            if clipping:
                if isinstance(path,list) and clip is not None:
                    points = [p for part in path for p in part]
                    extent = fitz.Rect(min(p[0] for p in points),min(p[1] for p in points),
                                       max(p[0] for p in points),max(p[1] for p in points))
                    clip = clip & extent
                    clip_paths += ((clipping == b'W*',path),)
                else:
                    clip = clip & path if clip is not None and isinstance(path, fitz.Rect) else None
            path, clipping = None, False
        elif kind == b'Do':
            if len(op.args) != 1 or op.args[0] not in images or clip is None or path is not None:
                if stack:
                    stack[-1]['local'] = False
                continue
            screen = ctm * page_matrix
            rect = (_UNIT * screen) & clip
            if rect.is_empty or abs(ctm.a*ctm.d-ctm.b*ctm.c) < 1e-8:
                if stack:
                    stack[-1]['local'] = False
                continue
            found.append(dict(kind='native-image', id=f'image:{op.start}', page=index, revision=revision,
                              supported=True, reason='', xref=images[op.args[0]], rect=list(rect),
                              screen=list(screen), matrix=list(ctm), start=op.start, end=op.end,
                              parent=ctm, outer_clip=clip, paths=clip_paths, keep_group=False,
                              draw_start=op.start, content_digest=digest))
    if stack:
        return [], calls
    result = []
    for handle in found:
        outer = handle.pop('outer_clip')
        parent = handle.pop('parent')
        if outer is None or not (outer + (-.01,-.01,.01,.01)).contains(bounds):
            continue
        inverse = ~parent
        if any(abs(a-b) > 1e-6 for a,b in zip(inverse*parent, _IDENTITY)):
            continue
        if parent != _IDENTITY:
            handle['inverse'] = list(inverse)
        handle['direct'] = bool(handle.get('inverse') or handle['keep_group'] or handle['xref'] in large)
        result.append(handle)
    return result, calls


def contains(handle, point):
    if point not in fitz.Rect(handle['rect']):
        return False
    if 'screen' in handle and point * ~fitz.Matrix(handle['screen']) not in _UNIT:
        return False
    for even_odd, parts in handle.get('paths', ()):
        winding = 0
        for part in parts:
            for (x,y),(xx,yy) in zip(part,part[1:]+part[:1]):
                if min(y,yy) <= point.y < max(y,yy) and point.x < x+(point.y-y)*(xx-x)/(yy-y):
                    winding += 1 if yy > y else -1
        if not (winding % 2 if even_odd else winding):
            return False
    return True


def move_group(doc, handle, affine, target, revision):
    """Transform only the original invocation and its own clip at the same depth."""
    page = doc[handle['page']]
    inverse = fitz.Matrix(handle.get('inverse',_IDENTITY))
    t = objects.unrotated_transform(page)
    delta = ~inverse*t*affine*~t*inverse
    data = page.read_contents()
    first,last = handle['start'],handle['end']
    marker = b'q %PaperDeskImagePlacement\n'
    group = data[first:last]
    old_prefix = 0
    suffix = b'\nQ '
    clip = b''
    if group.startswith(marker):
        end = group.index(b' cm\n',len(marker))
        previous = fitz.Matrix(tuple(map(float, group[len(marker):end].split())))
        delta = previous * delta
        old_prefix = end + 4
        suffix = b''
    elif not (page.rect*page.derotation_matrix).contains(_UNIT*fitz.Matrix(handle['screen'])):
        # Preserve an image cropped by the page edge when moving it inward.
        points = [p * ~t * inverse for p in fitz.Rect(handle['rect']).quad]
        a,b,c,d = points
        clip = (f'{a.x:.12g} {a.y:.12g} m {b.x:.12g} {b.y:.12g} l '
                f'{d.x:.12g} {d.y:.12g} l {c.x:.12g} {c.y:.12g} l h W n\n').encode()
    prefix = marker+(' '.join(format(v,'.12g') for v in delta)).encode()+b' cm\n'+clip
    stream = doc.get_new_xref()
    doc.update_object(stream,'<<>>')
    doc.update_stream(stream,data[:first]+prefix+group[old_prefix:]+suffix+data[last:])
    page.set_contents(stream)
    for moved in placements(doc,page.number,revision)[0]:
        if (moved.get('draw_start') == handle['draw_start']+len(prefix)-old_prefix and moved['xref'] == handle['xref']
                and all(abs(a-b)<.02 for a,b in zip(target,moved['rect']))):
            return moved
    raise ValueError('无法核对移动后的图片位置，已保留原图。')


def replace_group(doc, handle, rect, vector):
    """Bind the new raster at the old Do, retaining surrounding clip and graphics state."""
    page = doc[handle['page']]
    data = page.read_contents()
    previous = set(page.get_contents())
    image, mask = vector[0].get_images()[0][:2]
    pix = fitz.Pixmap(vector,image)
    if mask:
        pix = fitz.Pixmap(pix,fitz.Pixmap(vector,mask))
    page.insert_image(rect, pixmap=pix, keep_proportion=False)
    added = [x for x in page.get_contents() if x not in previous]
    ops = objects.operations(b'\n'.join(doc.xref_stream(x) for x in added))
    if [op.op for op in ops] != [b'q', b'cm', b'Do', b'Q']:
        raise ValueError('无法确定新图片的位置。')
    delta = fitz.Matrix(tuple(map(float,ops[1].args))) * ~fitz.Matrix(handle['matrix'])
    matrix = ' '.join(format(v,'.12g') for v in delta).encode()
    call = b'q '+matrix+b' cm '+ops[2].args[0]+b' Do Q'
    pos = handle['draw_start']
    old_draw = next(op for op in objects.operations(data) if op.start == pos and op.op == b'Do')
    stream = doc.get_new_xref()
    doc.update_object(stream,'<<>>')
    doc.update_stream(stream,data[:pos]+call+data[old_draw.end:])
    page.set_contents(stream)
