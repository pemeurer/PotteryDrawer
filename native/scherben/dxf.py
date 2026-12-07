"""DXF-Austausch für PotteryDrawer: Schreiben (build) und tolerantes Lesen (parse) von ASCII-DXF.

© 2026 Peter Meurer – GNU GPL v3

Koordinaten in mm, Y nach unten wie in der App; gegen DXFs Y-nach-oben wird beim
Lesen und Schreiben gespiegelt. Pfadpunkt: {'x','y','ix','iy','ox','oy'} –
ix/iy = eingehender Griff (relativ), ox/oy = ausgehender Griff (relativ).

build(data) -> DXF-Text (AC1015 / AutoCAD 2000, ASCII, Nicht-ASCII als \\U+XXXX).
parse(text) -> {'paths': [...], 'texts': [...], 'skipped': [...]}.

Reines Python, keine Qt- und keine ezdxf-Abhängigkeit. Die JS-Fassung js/dxf.js
erzeugt byteidentische build()-Ausgabe.
"""
import math
import re

KAPPA = 0.5522847498
_LWEIGHTS = [0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90,
             100, 106, 120, 140, 158, 200, 211]


def _fmt(x):
    """Zahl mit bis zu 6 Nachkommastellen, Nullen am Ende entfernt.

    Ganzzahlbasiert (floor(x*1e6+0.5)), damit Python und JS bei Rundungs-
    Grenzfällen byteidentisch bleiben; Betrag auf 1e9 begrenzt.
    """
    x = float(x)
    if not math.isfinite(x):
        x = 0.0
    if x > 1e9:
        x = 1e9
    if x < -1e9:
        x = -1e9
    neg = x < 0
    n = int(math.floor(abs(x) * 1e6 + 0.5))
    s = '%07d' % n
    ip = s[:-6]
    fp = s[-6:].rstrip('0')
    s = ip + '.' + fp if fp else ip
    if neg and s != '0':
        s = '-' + s
    return s


def _esc(s):
    """Nicht-ASCII-Zeichen als \\U+XXXX maskieren (ASCII-DXF).

    Zeichen außerhalb der BMP werden wie in JS als UTF-16-Ersatzpaar
    (zwei \\U+XXXX-Gruppen) geschrieben.
    """
    out = []
    for ch in str(s):
        o = ord(ch)
        if 32 <= o <= 126 or ch in ('\t',):
            out.append(ch)
        elif ch == '\n':
            out.append('\\P')
        elif o > 0xFFFF:
            o -= 0x10000
            out.append('\\U+%04X' % (0xD800 + (o >> 10)))
            out.append('\\U+%04X' % (0xDC00 + (o & 0x3FF)))
        else:
            out.append('\\U+%04X' % o)
    return ''.join(out)


def _new_pt(x, y):
    return {'x': x, 'y': y, 'ix': 0.0, 'iy': 0.0, 'ox': 0.0, 'oy': 0.0}


# Zahl am Anfang eines Strings, wie JS parseFloat (ASCII-Ziffern).
_FLOAT_RE = re.compile(r'[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')


def _num(v, dflt=0.0):
    """Tolerante Zahl wie JS parseFloat; NaN/Infinity/Müll -> dflt."""
    if isinstance(v, (int, float)):
        f = float(v)
        return f if math.isfinite(f) else dflt
    if v is None:
        return dflt
    m = _FLOAT_RE.match(str(v).strip())
    if not m:
        return dflt
    try:
        f = float(m.group(0))
    except ValueError:
        return dflt
    return f if math.isfinite(f) else dflt


def _fin(v):
    """Endliche Zahl erzwingen (NaN/Infinity/Müll -> 0)."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.0
    return f if math.isfinite(f) else 0.0


# ---------------------------------------------------------------- build ----

def _flip_path(path):
    pts = []
    for p in path.get('pts', []):
        q = _new_pt(_fin(p.get('x')), -_fin(p.get('y')))
        q['ix'] = _fin(p.get('ix'))
        q['iy'] = -_fin(p.get('iy'))
        q['ox'] = _fin(p.get('ox'))
        q['oy'] = -_fin(p.get('oy'))
        pts.append(q)
    return pts


def _is_poly(pts, closed):
    for i, p in enumerate(pts):
        if p['ox'] or p['oy']:
            if closed or i < len(pts) - 1:
                return False
        if p['ix'] or p['iy']:
            if closed or i > 0:
                return False
    return True


def _lw_code(width_pt):
    mm100 = float(width_pt) * 0.3527777778 * 100.0
    best = _LWEIGHTS[0]
    bd = abs(mm100 - best)
    for w in _LWEIGHTS:
        d = abs(mm100 - w)
        if d < bd:
            bd = d
            best = w
    return best


def build(data):
    """Erzeugt einen DXF-AC1015-Text aus {'units','paths','texts'} (App-Koordinaten, Y nach unten)."""
    paths_in = data.get('paths') or []
    texts_in = data.get('texts') or []
    paths = []
    for p in paths_in:
        paths.append({
            'pts': _flip_path(p),
            'closed': bool(p.get('closed')),
            'layer': str(p.get('layer') or '0'),
            'dashed': bool(p.get('dashed')),
            'width_pt': _fin(p.get('width_pt')),
        })
    texts = []
    for t in texts_in:
        tsize = _fin(t.get('size_mm'))
        if not tsize > 0:
            tsize = 2.5
        texts.append({
            'x': _fin(t.get('x')),
            'y': -_fin(t.get('y')),
            'text': str(t.get('text') or ''),
            'size_mm': tsize,
            'rot_deg': -_fin(t.get('rot_deg')),
            'layer': str(t.get('layer') or '0'),
        })

    # Layer in Reihenfolge des ersten Auftretens, '0' immer zuerst
    layers = ['0']
    dashed_layers = {}
    for p in paths:
        if p['layer'] not in layers:
            layers.append(p['layer'])
        if p['dashed']:
            dashed_layers[p['layer']] = True
    for t in texts:
        if t['layer'] not in layers:
            layers.append(t['layer'])

    # Ausdehnung
    has = False
    x0 = y0 = x1 = y1 = 0.0

    def _ext(x, y):
        nonlocal has, x0, y0, x1, y1
        if not has:
            has = True
            x0 = x1 = x
            y0 = y1 = y
        else:
            if x < x0:
                x0 = x
            if x > x1:
                x1 = x
            if y < y0:
                y0 = y
            if y > y1:
                y1 = y

    for p in paths:
        for q in p['pts']:
            _ext(q['x'], q['y'])
            _ext(q['x'] + q['ix'], q['y'] + q['iy'])
            _ext(q['x'] + q['ox'], q['y'] + q['oy'])
    for t in texts:
        _ext(t['x'], t['y'])

    body = []
    hc = [0x2F]  # Handle-Zähler; feste Handles 1..0x2F für Tabellen reserviert

    def g(code, val):
        body.append(str(code))
        body.append(val if isinstance(val, str) else str(val))

    def gh():
        hc[0] += 1
        return '%X' % hc[0]

    # TABLES
    g(0, 'SECTION')
    g(2, 'TABLES')
    g(0, 'TABLE'); g(2, 'VPORT'); g(5, '8'); g(100, 'AcDbSymbolTable'); g(70, 1)
    g(0, 'VPORT'); g(5, '29'); g(100, 'AcDbSymbolTableRecord')
    g(100, 'AcDbViewportTableRecord'); g(2, '*Active'); g(70, 0)
    g(0, 'ENDTAB')
    g(0, 'TABLE'); g(2, 'LTYPE'); g(5, '5'); g(100, 'AcDbSymbolTable'); g(70, 4)
    g(0, 'LTYPE'); g(5, '14'); g(100, 'AcDbSymbolTableRecord')
    g(100, 'AcDbLinetypeTableRecord'); g(2, 'ByBlock'); g(70, 0); g(3, '')
    g(72, 65); g(73, 0); g(40, '0')
    g(0, 'LTYPE'); g(5, '15'); g(100, 'AcDbSymbolTableRecord')
    g(100, 'AcDbLinetypeTableRecord'); g(2, 'ByLayer'); g(70, 0); g(3, '')
    g(72, 65); g(73, 0); g(40, '0')
    g(0, 'LTYPE'); g(5, '16'); g(100, 'AcDbSymbolTableRecord')
    g(100, 'AcDbLinetypeTableRecord'); g(2, 'CONTINUOUS'); g(70, 0)
    g(3, 'Solid line'); g(72, 65); g(73, 0); g(40, '0')
    g(0, 'LTYPE'); g(5, '17'); g(100, 'AcDbSymbolTableRecord')
    g(100, 'AcDbLinetypeTableRecord'); g(2, 'DASHED'); g(70, 0)
    g(3, 'Gestrichelt __ __ __'); g(72, 65); g(73, 2); g(40, '3')
    g(49, '2'); g(74, 0); g(49, '-1'); g(74, 0)
    g(0, 'ENDTAB')
    g(0, 'TABLE'); g(2, 'LAYER'); g(5, '2'); g(100, 'AcDbSymbolTable')
    g(70, len(layers))
    for name in layers:
        g(0, 'LAYER'); g(5, gh()); g(100, 'AcDbSymbolTableRecord')
        g(100, 'AcDbLayerTableRecord'); g(2, _esc(name)); g(70, 0); g(62, 7)
        g(6, 'DASHED' if dashed_layers.get(name) else 'CONTINUOUS')
        g(370, -3); g(390, 'F')
    g(0, 'ENDTAB')
    g(0, 'TABLE'); g(2, 'STYLE'); g(5, '3'); g(100, 'AcDbSymbolTable'); g(70, 1)
    g(0, 'STYLE'); g(5, '11'); g(100, 'AcDbSymbolTableRecord')
    g(100, 'AcDbTextStyleTableRecord'); g(2, 'Standard'); g(70, 0); g(40, '0')
    g(41, '1'); g(50, '0'); g(71, 0); g(42, '2.5'); g(3, 'txt'); g(4, '')
    g(0, 'ENDTAB')
    g(0, 'TABLE'); g(2, 'VIEW'); g(5, '6'); g(100, 'AcDbSymbolTable'); g(70, 0)
    g(0, 'ENDTAB')
    g(0, 'TABLE'); g(2, 'UCS'); g(5, '7'); g(100, 'AcDbSymbolTable'); g(70, 0)
    g(0, 'ENDTAB')
    g(0, 'TABLE'); g(2, 'APPID'); g(5, '9'); g(100, 'AcDbSymbolTable'); g(70, 1)
    g(0, 'APPID'); g(5, '12'); g(100, 'AcDbSymbolTableRecord')
    g(100, 'AcDbRegAppTableRecord'); g(2, 'ACAD'); g(70, 0)
    g(0, 'ENDTAB')
    g(0, 'TABLE'); g(2, 'DIMSTYLE'); g(5, 'A'); g(100, 'AcDbSymbolTable')
    g(70, 1); g(100, 'AcDbDimStyleTable'); g(71, 1)
    g(0, 'DIMSTYLE'); g(105, '13'); g(100, 'AcDbSymbolTableRecord')
    g(100, 'AcDbDimStyleTableRecord'); g(2, 'Standard'); g(70, 0)
    g(0, 'ENDTAB')
    g(0, 'TABLE'); g(2, 'BLOCK_RECORD'); g(5, '1'); g(100, 'AcDbSymbolTable')
    g(70, 2)
    g(0, 'BLOCK_RECORD'); g(5, '1F'); g(100, 'AcDbSymbolTableRecord')
    g(100, 'AcDbBlockTableRecord'); g(2, '*Model_Space')
    g(0, 'BLOCK_RECORD'); g(5, '1B'); g(100, 'AcDbSymbolTableRecord')
    g(100, 'AcDbBlockTableRecord'); g(2, '*Paper_Space')
    g(0, 'ENDTAB')
    g(0, 'ENDSEC')

    # BLOCKS (nur die Pflicht-Blöcke)
    g(0, 'SECTION')
    g(2, 'BLOCKS')
    g(0, 'BLOCK'); g(5, gh()); g(100, 'AcDbEntity'); g(8, '0')
    g(100, 'AcDbBlockBegin'); g(2, '*Model_Space'); g(70, 0)
    g(10, '0'); g(20, '0'); g(30, '0'); g(3, '*Model_Space'); g(1, '')
    g(0, 'ENDBLK'); g(5, gh()); g(100, 'AcDbEntity'); g(8, '0')
    g(100, 'AcDbBlockEnd')
    g(0, 'BLOCK'); g(5, gh()); g(100, 'AcDbEntity'); g(67, 1); g(8, '0')
    g(100, 'AcDbBlockBegin'); g(2, '*Paper_Space'); g(70, 0)
    g(10, '0'); g(20, '0'); g(30, '0'); g(3, '*Paper_Space'); g(1, '')
    g(0, 'ENDBLK'); g(5, gh()); g(100, 'AcDbEntity'); g(67, 1); g(8, '0')
    g(100, 'AcDbBlockEnd')
    g(0, 'ENDSEC')

    # ENTITIES
    g(0, 'SECTION')
    g(2, 'ENTITIES')
    for p in paths:
        pts = p['pts']
        if not pts:
            continue
        if _is_poly(pts, p['closed']):
            g(0, 'LWPOLYLINE'); g(5, gh()); g(100, 'AcDbEntity')
            g(8, _esc(p['layer']))
            g(6, 'DASHED' if p['dashed'] else 'CONTINUOUS')
            if p['width_pt'] > 0:
                g(370, _lw_code(p['width_pt']))
            g(100, 'AcDbPolyline'); g(90, len(pts))
            g(70, 1 if p['closed'] else 0); g(43, '0')
            for q in pts:
                g(10, _fmt(q['x'])); g(20, _fmt(q['y']))
        else:
            # Kubische Bézierkette als SPLINE (Knoten mit innerer Vielfachheit 3)
            segs = len(pts) - 1 + (1 if p['closed'] else 0)
            ctrl = []
            for i in range(segs):
                a = pts[i]
                b = pts[(i + 1) % len(pts)]
                if i == 0:
                    ctrl.append((a['x'], a['y']))
                ctrl.append((a['x'] + a['ox'], a['y'] + a['oy']))
                ctrl.append((b['x'] + b['ix'], b['y'] + b['iy']))
                ctrl.append((b['x'], b['y']))
            knots = []
            for i in range(segs + 1):
                m = 4 if (i == 0 or i == segs) else 3
                for _ in range(m):
                    knots.append(i)
            g(0, 'SPLINE'); g(5, gh()); g(100, 'AcDbEntity')
            g(8, _esc(p['layer']))
            g(6, 'DASHED' if p['dashed'] else 'CONTINUOUS')
            if p['width_pt'] > 0:
                g(370, _lw_code(p['width_pt']))
            g(100, 'AcDbSpline'); g(70, 8); g(71, 3)
            g(72, len(knots)); g(73, len(ctrl)); g(74, 0)
            for k in knots:
                g(40, _fmt(k))
            for (cx, cy) in ctrl:
                g(10, _fmt(cx)); g(20, _fmt(cy)); g(30, '0')
    for t in texts:
        g(0, 'TEXT'); g(5, gh()); g(100, 'AcDbEntity'); g(8, _esc(t['layer']))
        g(100, 'AcDbText'); g(10, _fmt(t['x'])); g(20, _fmt(t['y']))
        g(30, '0'); g(40, _fmt(t['size_mm'])); g(1, _esc(t['text']))
        g(50, _fmt(t['rot_deg'])); g(7, 'Standard'); g(100, 'AcDbText')
    g(0, 'ENDSEC')

    # OBJECTS
    g(0, 'SECTION')
    g(2, 'OBJECTS')
    g(0, 'DICTIONARY'); g(5, 'C'); g(100, 'AcDbDictionary'); g(281, 1)
    g(3, 'ACAD_GROUP'); g(350, 'D')
    g(0, 'DICTIONARY'); g(5, 'D'); g(102, '{ACAD_REACTORS'); g(330, 'C')
    g(102, '}'); g(100, 'AcDbDictionary'); g(281, 1)
    g(0, 'ENDSEC')
    g(0, 'EOF')

    head = []

    def h(code, val):
        head.append(str(code))
        head.append(val if isinstance(val, str) else str(val))

    h(0, 'SECTION'); h(2, 'HEADER')
    h(9, '$ACADVER'); h(1, 'AC1015')
    h(9, '$DWGCODEPAGE'); h(3, 'ANSI_1252')
    h(9, '$INSUNITS'); h(70, 4)
    h(9, '$EXTMIN'); h(10, _fmt(x0)); h(20, _fmt(y0)); h(30, '0')
    h(9, '$EXTMAX'); h(10, _fmt(x1)); h(20, _fmt(y1)); h(30, '0')
    h(9, '$HANDSEED'); h(5, '%X' % (hc[0] + 1))
    h(0, 'ENDSEC')

    return '\n'.join(head + body) + '\n'


# ---------------------------------------------------------------- parse ----

def _decode_text(s):
    """\\U+XXXX und %%-Codes dekodieren."""
    out = []
    i = 0
    n = len(s)
    while i < n:
        if s[i] == '\\' and i + 6 < n and (s[i + 1] == 'U' or s[i + 1] == 'u') and s[i + 2] == '+':
            hx = s[i + 3:i + 7]
            ok = len(hx) == 4 and all(c in '0123456789abcdefABCDEF' for c in hx)
            if ok:
                o = int(hx, 16)
                # UTF-16-Ersatzpaare (wie JS sie schreibt) wieder zusammensetzen
                if 0xDC00 <= o <= 0xDFFF and out and len(out[-1]) == 1 \
                        and 0xD800 <= ord(out[-1]) <= 0xDBFF:
                    hi = ord(out[-1])
                    out[-1] = chr(0x10000 + ((hi - 0xD800) << 10) + (o - 0xDC00))
                else:
                    out.append(chr(o))
                i += 7
                continue
        if s[i] == '\\' and i + 1 < n and s[i + 1] == 'P':
            out.append('\n')
            i += 2
            continue
        if s[i] == '%' and i + 2 < n and s[i + 1] == '%':
            c = s[i + 2].lower()
            if c == 'd':
                out.append('°'); i += 3; continue
            if c == 'p':
                out.append('±'); i += 3; continue
            if c == 'c':
                out.append('Ø'); i += 3; continue
            if c == 'u' or c == 'o':
                i += 3; continue
            if c == '%':
                out.append('%'); i += 3; continue
        out.append(s[i])
        i += 1
    return ''.join(out)


def _strip_mtext(s):
    """MTEXT-Formatierungscodes entfernen: \\P -> Zeilenumbruch, {...}, \\f...; usw."""
    out = []
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c == '{' or c == '}':
            i += 1
            continue
        if c != '\\':
            out.append(c)
            i += 1
            continue
        if i + 1 >= n:
            i += 1
            continue
        d = s[i + 1]
        if d == '\\' or d == '{' or d == '}':
            out.append(d); i += 2; continue
        if d == 'P' or d == 'N':
            out.append('\n'); i += 2; continue
        if d == '~':
            out.append(' '); i += 2; continue
        if d in 'LlOoKkX':
            i += 2
            continue
        if d == 'S':
            j = i + 2
            while j < n and s[j] != ';':
                j += 1
            frac = s[i + 2:j]
            for sep in ('^', '#'):
                frac = frac.replace(sep, '/')
            out.append(frac.replace(' ', ''))
            i = j + 1
            continue
        if d in 'fFHhWwCcTtQqAp':
            j = i + 2
            while j < n and s[j] != ';':
                j += 1
            i = j + 1
            continue
        if d == 'U' and i + 2 < n and s[i + 2] == '+':
            out.append(s[i]); out.append(d); i += 2; continue
        i += 2
    return ''.join(out)


def _tags_of(text):
    lines = text.split('\n')
    tags = []
    i = 0
    code_re = re.compile(r'^-?[0-9]+$')
    while i + 1 < len(lines):
        c = lines[i].strip()
        if not code_re.match(c):
            i += 1
            continue
        code = int(c)
        if code == 999:  # Kommentar überspringen
            i += 2
            continue
        v = lines[i + 1]
        if v.endswith('\r'):
            v = v[:-1]
        tags.append((code, v.strip()))
        i += 2
    return tags


def _split_entities(tags):
    """Zerlegt eine Tag-Liste in Entities; POLYLINE schluckt VERTEX/SEQEND."""
    ents = []
    i = 0
    n = len(tags)
    while i < n:
        if tags[i][0] != 0:
            i += 1
            continue
        etype = tags[i][1].upper()
        j = i + 1
        while j < n and tags[j][0] != 0:
            j += 1
        ent = [etype, tags[i + 1:j]]
        i = j
        if etype == 'POLYLINE':
            verts = []
            while i < n and tags[i][0] == 0 and tags[i][1].upper() == 'VERTEX':
                j = i + 1
                while j < n and tags[j][0] != 0:
                    j += 1
                verts.append(tags[i + 1:j])
                i = j
            if i < n and tags[i][0] == 0 and tags[i][1].upper() == 'SEQEND':
                j = i + 1
                while j < n and tags[j][0] != 0:
                    j += 1
                i = j
            ent.append(verts)
        ents.append(ent)
    return ents


def _tagval(tags, code, dflt=None):
    for c, v in tags:
        if c == code:
            return v
    return dflt


def _tagnum(tags, code, dflt=0.0):
    v = _tagval(tags, code, None)
    return _num(v, dflt) if v is not None else dflt


def _ell_chain(cx, cy, mx, my, nx, ny, t1, t2):
    """Bogen der Parametrisierung c + cos(t)*M + sin(t)*N als Bézierkette (Punkte mit Griffen)."""
    total = t2 - t1
    nseg = int(math.ceil(abs(total) / (math.pi / 2.0) - 1e-9))
    if nseg < 1:
        nseg = 1
    dt = total / nseg
    alpha = 4.0 / 3.0 * math.tan(dt / 4.0)
    pts = []
    for i in range(nseg + 1):
        t = t1 + dt * i
        ct = math.cos(t)
        st = math.sin(t)
        px = cx + ct * mx + st * nx
        py = cy + ct * my + st * ny
        dxp = -st * mx + ct * nx
        dyp = -st * my + ct * ny
        q = _new_pt(px, py)
        if i > 0:
            q['ix'] = -alpha * dxp
            q['iy'] = -alpha * dyp
        if i < nseg:
            q['ox'] = alpha * dxp
            q['oy'] = alpha * dyp
        pts.append(q)
    return pts


def _bulge_chain(x1, y1, x2, y2, b):
    """Bulge-Segment (Kreisbogen) als Bézierkette von (x1,y1) nach (x2,y2)."""
    theta = 4.0 * math.atan(b)
    dx = x2 - x1
    dy = y2 - y1
    d = math.hypot(dx, dy)
    if d < 1e-12 or abs(theta) < 1e-12:
        a = _new_pt(x1, y1)
        c = _new_pt(x2, y2)
        return [a, c]
    r = d / (2.0 * math.sin(theta / 2.0))
    h = d / (2.0 * math.tan(theta / 2.0))
    mxp = (x1 + x2) / 2.0
    myp = (y1 + y2) / 2.0
    # Senkrechte zur Sehne (links von der Richtung)
    ux = -dy / d
    uy = dx / d
    cx = mxp + ux * h
    cy = myp + uy * h
    a1 = math.atan2(y1 - cy, x1 - cx)
    rr = abs(r)
    pts = _ell_chain(cx, cy, rr, 0.0, 0.0, rr, a1, a1 + theta)
    pts[0]['x'] = x1
    pts[0]['y'] = y1
    pts[-1]['x'] = x2
    pts[-1]['y'] = y2
    return pts


def _poly_path(verts, closed):
    """verts: Liste (x, y, bulge). Ergebnis: Pfad-Punktliste mit Bögen als Béziers."""
    n = len(verts)
    if n == 0:
        return []
    pts = [_new_pt(verts[0][0], verts[0][1])]
    segs = n - 1 + (1 if closed else 0)
    for i in range(segs):
        x1, y1, b = verts[i]
        x2, y2 = verts[(i + 1) % n][0], verts[(i + 1) % n][1]
        last = pts[-1]
        if b:
            chain = _bulge_chain(x1, y1, x2, y2, b)
            last['ox'] = chain[0]['ox']
            last['oy'] = chain[0]['oy']
            for q in chain[1:-1]:
                pts.append(q)
            endq = chain[-1]
        else:
            endq = _new_pt(x2, y2)
        if closed and i == segs - 1:
            pts[0]['ix'] = endq['ix']
            pts[0]['iy'] = endq['iy']
        else:
            pts.append(endq)
    return pts


# ----- B-Spline -> Bézier ------------------------------------------------

def _find_span(U, u):
    """Größter Index k mit U[k] <= u (letztes Auftreten)."""
    k = len(U) - 1
    while k > 0 and U[k] > u:
        k -= 1
    while k + 1 < len(U) and U[k + 1] <= u:
        k += 1
    return k


def _insert_knot(U, P, p, u):
    k = _find_span(U, u)
    if k > len(P) - 1:
        k = len(P) - 1
    Q = []
    for i in range(len(P) + 1):
        if i <= k - p:
            Q.append(P[i])
        elif i > k:
            Q.append(P[i - 1])
        else:
            den = U[i + p] - U[i]
            a = (u - U[i]) / den if abs(den) > 1e-15 else 0.0
            Q.append((a * P[i][0] + (1.0 - a) * P[i - 1][0],
                      a * P[i][1] + (1.0 - a) * P[i - 1][1]))
    U2 = U[:k + 1] + [u] + U[k + 1:]
    return U2, Q


def _bspline_beziers(U, P, p):
    """Nicht-rationale B-Spline (Grad 2 oder 3) in kubische Bézier-Segmente wandeln (Knoteneinfügung)."""
    U = list(U)
    P = [(float(a), float(b)) for a, b in P]
    a = U[p]
    b = U[len(P)]
    eps = 1e-9 * max(1.0, abs(b - a))
    # eindeutige Knoten im Definitionsbereich auf Vielfachheit p bringen
    changed = True
    while changed:
        changed = False
        dist = []
        for u in U:
            if u < a - eps or u > b + eps:
                continue
            if not dist or abs(u - dist[-1]) > eps:
                dist.append(u)
        for u in dist:
            m = 0
            for v in U:
                if abs(v - u) <= eps:
                    m += 1
            if m < p:
                U, P = _insert_knot(U, P, p, u)
                changed = True
                break
    # Segmente ablesen
    dist = []
    for u in U:
        if u < a - eps or u > b + eps:
            continue
        if not dist or abs(u - dist[-1]) > eps:
            dist.append(u)
    segs = []
    for j in range(len(dist) - 1):
        t0 = dist[j]
        i = _find_span(U, t0)
        ctrl = P[i - p:i + 1]
        if len(ctrl) < p + 1:
            continue
        if p == 2:
            q0, q1, q2 = ctrl
            c1 = (q0[0] + 2.0 / 3.0 * (q1[0] - q0[0]), q0[1] + 2.0 / 3.0 * (q1[1] - q0[1]))
            c2 = (q2[0] + 2.0 / 3.0 * (q1[0] - q2[0]), q2[1] + 2.0 / 3.0 * (q1[1] - q2[1]))
            segs.append([q0, c1, c2, q2])
        else:
            segs.append(list(ctrl))
    return segs


def _beziers_to_path(segs):
    """Kubische Bézier-Segmente zu Pfad-Punktliste; erkennt geschlossene Ketten."""
    if not segs:
        return [], False
    pts = [_new_pt(segs[0][0][0], segs[0][0][1])]
    for s in segs:
        p0, c1, c2, p3 = s
        last = pts[-1]
        last['ox'] = c1[0] - p0[0]
        last['oy'] = c1[1] - p0[1]
        q = _new_pt(p3[0], p3[1])
        q['ix'] = c2[0] - p3[0]
        q['iy'] = c2[1] - p3[1]
        pts.append(q)
    closed = False
    if len(pts) > 2:
        f = pts[0]
        l = pts[-1]
        if math.hypot(f['x'] - l['x'], f['y'] - l['y']) < 1e-7:
            f['ix'] = l['ix']
            f['iy'] = l['iy']
            pts.pop()
            closed = True
    return pts, closed


def _deboor(U, P, W, p, u):
    """Rationale/allgemeine B-Spline-Auswertung (de Boor, homogen)."""
    k = _find_span(U, u)
    if k > len(P) - 1 + p:
        k = len(P) - 1 + p
    if k < p:
        k = p
    if k > len(P) - 1:
        k = len(P) - 1
    d = []
    for j in range(p + 1):
        idx = k - p + j
        if idx < 0:
            idx = 0
        if idx > len(P) - 1:
            idx = len(P) - 1
        w = W[idx] if W else 1.0
        d.append([P[idx][0] * w, P[idx][1] * w, w])
    for r in range(1, p + 1):
        for j in range(p, r - 1, -1):
            i = k - p + j
            den = U[i + p - r + 1] - U[i]
            a = (u - U[i]) / den if abs(den) > 1e-15 else 0.0
            for c in range(3):
                d[j][c] = (1.0 - a) * d[j - 1][c] + a * d[j][c]
    w = d[p][2]
    if abs(w) < 1e-15:
        w = 1.0
    return d[p][0] / w, d[p][1] / w


def _sample_spline(U, P, W, p):
    a = U[p]
    b = U[len(P)]
    eps = 1e-9 * max(1.0, abs(b - a))
    dist = []
    for u in U:
        if u < a - eps or u > b + eps:
            continue
        if not dist or abs(u - dist[-1]) > eps:
            dist.append(u)
    pts = []
    for j in range(len(dist) - 1):
        t0 = dist[j]
        t1 = dist[j + 1]
        for k in range(32):
            if j > 0 and k == 0:
                continue
            u = t0 + (t1 - t0) * k / 31.0
            x, y = _deboor(U, P, W, p, u)
            pts.append(_new_pt(x, y))
    return pts


def _interp_fit(fit):
    """Natürliche kubische Interpolation durch Fit-Punkte -> Bézierkette (bestmögliche Näherung)."""
    n = len(fit) - 1
    if n <= 0:
        return [_new_pt(x, y) for x, y in fit]
    if n == 1:
        return [_new_pt(fit[0][0], fit[0][1]), _new_pt(fit[1][0], fit[1][1])]
    # Erste Kontrollpunkte über Tridiagonalsystem (natürliche Randbedingung)
    def solve(K):
        a = [0.0] * n
        b = [0.0] * n
        c = [0.0] * n
        r = [0.0] * n
        a[0] = 0.0; b[0] = 2.0; c[0] = 1.0; r[0] = K[0] + 2.0 * K[1]
        for i in range(1, n - 1):
            a[i] = 1.0; b[i] = 4.0; c[i] = 1.0
            r[i] = 4.0 * K[i] + 2.0 * K[i + 1]
        a[n - 1] = 2.0; b[n - 1] = 7.0; c[n - 1] = 0.0
        r[n - 1] = 8.0 * K[n - 1] + K[n]
        for i in range(1, n):
            m = a[i] / b[i - 1]
            b[i] = b[i] - m * c[i - 1]
            r[i] = r[i] - m * r[i - 1]
        x = [0.0] * n
        x[n - 1] = r[n - 1] / b[n - 1]
        for i in range(n - 2, -1, -1):
            x[i] = (r[i] - c[i] * x[i + 1]) / b[i]
        return x
    kx = [q[0] for q in fit]
    ky = [q[1] for q in fit]
    p1x = solve(kx)
    p1y = solve(ky)
    pts = [_new_pt(fit[0][0], fit[0][1])]
    for i in range(n):
        if i < n - 1:
            p2x = 2.0 * fit[i + 1][0] - p1x[i + 1]
            p2y = 2.0 * fit[i + 1][1] - p1y[i + 1]
        else:
            p2x = (fit[n][0] + p1x[n - 1]) / 2.0
            p2y = (fit[n][1] + p1y[n - 1]) / 2.0
        last = pts[-1]
        last['ox'] = p1x[i] - fit[i][0]
        last['oy'] = p1y[i] - fit[i][1]
        q = _new_pt(fit[i + 1][0], fit[i + 1][1])
        q['ix'] = p2x - fit[i + 1][0]
        q['iy'] = p2y - fit[i + 1][1]
        pts.append(q)
    return pts


# ----- Entity-Konverter ---------------------------------------------------

def _coord_pairs(tags, xc, yc):
    """Koordinatenpaare in Reihenfolge einsammeln (xc beginnt ein Paar)."""
    pts = []
    cur = None
    for c, v in tags:
        if c == xc:
            cur = [_num(v), 0.0]
            pts.append(cur)
        elif c == yc and cur is not None:
            cur[1] = _num(v)
    return [(a, b) for a, b in pts]


def _lw_vertices(tags):
    verts = []
    cur = None
    for c, v in tags:
        if c == 10:
            cur = [_num(v), 0.0, 0.0]
            verts.append(cur)
        elif c == 20 and cur is not None:
            cur[1] = _num(v)
        elif c == 42 and cur is not None:
            cur[2] = _num(v)
    return [(a, b, c2) for a, b, c2 in verts]


def _apply_xf(pts, M, T):
    for q in pts:
        x = q['x']; y = q['y']
        q['x'] = M[0] * x + M[1] * y + T[0]
        q['y'] = M[2] * x + M[3] * y + T[1]
        ix = q['ix']; iy = q['iy']
        q['ix'] = M[0] * ix + M[1] * iy
        q['iy'] = M[2] * ix + M[3] * iy
        ox = q['ox']; oy = q['oy']
        q['ox'] = M[0] * ox + M[1] * oy
        q['oy'] = M[2] * ox + M[3] * oy
    return pts


def _add_path(ctx, pts, closed, layer, M, T):
    if not pts:
        return
    _apply_xf(pts, M, T)
    ctx['paths'].append({'pts': pts, 'closed': bool(closed), 'layer': layer})


def _add_text(ctx, x, y, text, size, rot, layer, M, T):
    nx = M[0] * x + M[1] * y + T[0]
    ny = M[2] * x + M[3] * y + T[1]
    rad = rot * math.pi / 180.0
    dx = math.cos(rad)
    dy = math.sin(rad)
    ndx = M[0] * dx + M[1] * dy
    ndy = M[2] * dx + M[3] * dy
    sc = math.hypot(ndx, ndy)
    nrot = math.atan2(ndy, ndx) * 180.0 / math.pi
    ctx['texts'].append({'x': nx, 'y': ny, 'text': text, 'size_mm': size * sc,
                         'rot_deg': nrot, 'layer': layer})


def _convert(ent, ctx, blocks, M, T, depth):
    etype = ent[0]
    tags = ent[1]
    layer = _tagval(tags, 8, '0') or '0'
    layer = _decode_text(layer)
    if etype == 'LINE':
        a = _new_pt(_tagnum(tags, 10), _tagnum(tags, 20))
        b = _new_pt(_tagnum(tags, 11), _tagnum(tags, 21))
        _add_path(ctx, [a, b], False, layer, M, T)
    elif etype == 'LWPOLYLINE':
        flags = int(_tagnum(tags, 70, 0))
        verts = _lw_vertices(tags)
        pts = _poly_path(verts, bool(flags & 1))
        _add_path(ctx, pts, bool(flags & 1), layer, M, T)
    elif etype == 'POLYLINE':
        flags = int(_tagnum(tags, 70, 0))
        if flags & (8 | 16 | 32 | 64):
            ctx['skipped'].append('POLYLINE(3D)')
            return
        verts = []
        for vt in (ent[2] if len(ent) > 2 else []):
            verts.append((_tagnum(vt, 10), _tagnum(vt, 20), _tagnum(vt, 42, 0.0)))
        pts = _poly_path(verts, bool(flags & 1))
        _add_path(ctx, pts, bool(flags & 1), layer, M, T)
    elif etype == 'ARC':
        cx = _tagnum(tags, 10)
        cy = _tagnum(tags, 20)
        r = _tagnum(tags, 40)
        # Winkel modulo 360° – riesige Werte würden sonst riesige Ketten/Endlosschleifen erzeugen
        a1 = math.fmod(_tagnum(tags, 50), 360.0) * math.pi / 180.0
        a2 = math.fmod(_tagnum(tags, 51), 360.0) * math.pi / 180.0
        while a2 <= a1 + 1e-12:
            a2 += 2.0 * math.pi
        pts = _ell_chain(cx, cy, r, 0.0, 0.0, r, a1, a2)
        _add_path(ctx, pts, False, layer, M, T)
    elif etype == 'CIRCLE':
        cx = _tagnum(tags, 10)
        cy = _tagnum(tags, 20)
        r = _tagnum(tags, 40)
        k = r * KAPPA
        p0 = _new_pt(cx + r, cy); p0['ix'] = 0.0; p0['iy'] = -k; p0['ox'] = 0.0; p0['oy'] = k
        p1 = _new_pt(cx, cy + r); p1['ix'] = k; p1['iy'] = 0.0; p1['ox'] = -k; p1['oy'] = 0.0
        p2 = _new_pt(cx - r, cy); p2['ix'] = 0.0; p2['iy'] = k; p2['ox'] = 0.0; p2['oy'] = -k
        p3 = _new_pt(cx, cy - r); p3['ix'] = -k; p3['iy'] = 0.0; p3['ox'] = k; p3['oy'] = 0.0
        _add_path(ctx, [p0, p1, p2, p3], True, layer, M, T)
    elif etype == 'ELLIPSE':
        cx = _tagnum(tags, 10)
        cy = _tagnum(tags, 20)
        mx = _tagnum(tags, 11)
        my = _tagnum(tags, 21)
        ratio = _tagnum(tags, 40, 1.0)
        # Parameter modulo 2π – riesige Werte würden sonst riesige Ketten/Endlosschleifen erzeugen
        t1 = math.fmod(_tagnum(tags, 41, 0.0), 2.0 * math.pi)
        t2 = math.fmod(_tagnum(tags, 42, 2.0 * math.pi), 2.0 * math.pi)
        nx = -my * ratio
        ny = mx * ratio
        while t2 <= t1 + 1e-12:
            t2 += 2.0 * math.pi
        full = abs((t2 - t1) - 2.0 * math.pi) < 1e-9
        pts = _ell_chain(cx, cy, mx, my, nx, ny, t1, t2)
        if full and len(pts) > 2:
            pts[0]['ix'] = pts[-1]['ix']
            pts[0]['iy'] = pts[-1]['iy']
            pts.pop()
            _add_path(ctx, pts, True, layer, M, T)
        else:
            _add_path(ctx, pts, False, layer, M, T)
    elif etype == 'SPLINE':
        degree = int(_tagnum(tags, 71, 3))
        knots = [_num(v) for c, v in tags if c == 40]
        ctrl = _coord_pairs(tags, 10, 20)
        fit = _coord_pairs(tags, 11, 21)
        weights = [_num(v) for c, v in tags if c == 41]
        if not ctrl and fit:
            pts = _interp_fit(fit)
            _add_path(ctx, pts, False, layer, M, T)
            return
        if degree < 1 or degree > 15 or not ctrl \
                or len(knots) < len(ctrl) + degree + 1:
            ctx['skipped'].append('SPLINE(invalid)')
            return
        rational = False
        if weights and len(weights) == len(ctrl):
            wmin = min(weights)
            wmax = max(weights)
            if wmax - wmin > 1e-9:
                rational = True
        if rational:
            pts = _sample_spline(knots, ctrl, weights, degree)
            closed = False
            if len(pts) > 2 and math.hypot(pts[0]['x'] - pts[-1]['x'], pts[0]['y'] - pts[-1]['y']) < 1e-7:
                pts.pop()
                closed = True
            _add_path(ctx, pts, closed, layer, M, T)
            ctx['skipped'].append('SPLINE(rational)')
            return
        if degree == 2 or degree == 3:
            segs = _bspline_beziers(knots, ctrl, degree)
            pts, closed = _beziers_to_path(segs)
            _add_path(ctx, pts, closed, layer, M, T)
        elif degree == 1:
            pts = [_new_pt(x, y) for x, y in ctrl]
            _add_path(ctx, pts, False, layer, M, T)
        else:
            pts = _sample_spline(knots, ctrl, None, degree)
            closed = False
            if len(pts) > 2 and math.hypot(pts[0]['x'] - pts[-1]['x'], pts[0]['y'] - pts[-1]['y']) < 1e-7:
                pts.pop()
                closed = True
            _add_path(ctx, pts, closed, layer, M, T)
            ctx['skipped'].append('SPLINE(degree%d)' % degree)
    elif etype == 'TEXT':
        x = _tagnum(tags, 10)
        y = _tagnum(tags, 20)
        halign = int(_tagnum(tags, 72, 0))
        valign = int(_tagnum(tags, 73, 0))
        if (halign or valign) and _tagval(tags, 11) is not None:
            x = _tagnum(tags, 11)
            y = _tagnum(tags, 21)
        txt = _decode_text(_tagval(tags, 1, '') or '')
        _add_text(ctx, x, y, txt, _tagnum(tags, 40, 2.5), _tagnum(tags, 50, 0.0), layer, M, T)
    elif etype == 'MTEXT':
        x = _tagnum(tags, 10)
        y = _tagnum(tags, 20)
        rot_v = _tagval(tags, 50)
        if rot_v is None:
            if _tagval(tags, 11) is not None:
                rot = math.atan2(_tagnum(tags, 21), _tagnum(tags, 11)) * 180.0 / math.pi
            else:
                rot = 0.0
        else:
            rot = _num(rot_v, 0.0)
        parts = [v for c, v in tags if c == 3]
        parts.append(_tagval(tags, 1, '') or '')
        txt = _decode_text(_strip_mtext(''.join(parts)))
        _add_text(ctx, x, y, txt, _tagnum(tags, 40, 2.5), rot, layer, M, T)
    elif etype == 'INSERT':
        name = _tagval(tags, 2, '') or ''
        blk = blocks.get(name)
        if blk is None or depth >= 8:
            ctx['skipped'].append('INSERT(%s)' % name)
            return
        ix = _tagnum(tags, 10)
        iy = _tagnum(tags, 20)
        sx = _tagnum(tags, 41, 1.0)
        sy = _tagnum(tags, 42, 1.0)
        rot = _tagnum(tags, 50, 0.0) * math.pi / 180.0
        cr = math.cos(rot)
        sr = math.sin(rot)
        # lokal -> Elter: q = ins + R*S*(p - basis)
        L = (cr * sx, -sr * sy, sr * sx, cr * sy)
        M2 = (M[0] * L[0] + M[1] * L[2], M[0] * L[1] + M[1] * L[3],
              M[2] * L[0] + M[3] * L[2], M[2] * L[1] + M[3] * L[3])
        bx = blk['base'][0]
        by = blk['base'][1]
        tx = M[0] * ix + M[1] * iy + T[0] - (M2[0] * bx + M2[1] * by)
        ty = M[2] * ix + M[3] * iy + T[1] - (M2[2] * bx + M2[3] * by)
        for sub in blk['ents']:
            _convert(sub, ctx, blocks, M2, (tx, ty), depth + 1)
    elif etype in ('SEQEND', 'VERTEX'):
        pass
    else:
        ctx['skipped'].append(etype)


def _parse_blocks(tags):
    blocks = {}
    i = 0
    n = len(tags)
    while i < n:
        if tags[i][0] == 0 and tags[i][1].upper() == 'BLOCK':
            j = i + 1
            while j < n and not (tags[j][0] == 0 and tags[j][1].upper() == 'ENDBLK'):
                j += 1
            body = tags[i + 1:j]
            # Kopf (bis zum ersten 0-Tag) von den Entities trennen
            k = 0
            while k < len(body) and body[k][0] != 0:
                k += 1
            head = body[:k]
            name = _tagval(head, 2, '') or ''
            base = (_tagnum(head, 10), _tagnum(head, 20))
            ents = _split_entities(body[k:])
            blocks[name] = {'base': base, 'ents': ents}
            i = j + 1
        else:
            i += 1
    return blocks


def parse(text):
    """Liest ASCII-DXF tolerant und liefert {'paths','texts','skipped'} in App-Koordinaten (Y nach unten)."""
    tags = _tags_of(text)
    blocks = {}
    ent_tags = []
    i = 0
    n = len(tags)
    while i < n:
        c, v = tags[i]
        if c == 0 and v.upper() == 'SECTION' and i + 1 < n and tags[i + 1][0] == 2:
            name = tags[i + 1][1].upper()
            j = i + 2
            while j < n and not (tags[j][0] == 0 and tags[j][1].upper() == 'ENDSEC'):
                j += 1
            body = tags[i + 2:j]
            if name == 'ENTITIES':
                ent_tags = body
            elif name == 'BLOCKS':
                blocks = _parse_blocks(body)
            i = j + 1
        else:
            i += 1
    ctx = {'paths': [], 'texts': [], 'skipped': []}
    ident = (1.0, 0.0, 0.0, 1.0)
    for ent in _split_entities(ent_tags):
        _convert(ent, ctx, blocks, ident, (0.0, 0.0), 0)
    # Y-Spiegelung DXF -> App
    for p in ctx['paths']:
        for q in p['pts']:
            q['y'] = -q['y']
            q['iy'] = -q['iy']
            q['oy'] = -q['oy']
    for t in ctx['texts']:
        t['y'] = -t['y']
        t['rot_deg'] = -t['rot_deg']
    return ctx
