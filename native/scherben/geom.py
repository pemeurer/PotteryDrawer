"""Geometrie-Helfer: Bézierpfade, Vereinfachung, Flächenerkennung (Port von js/geom.js, ohne Qt).

Pfadpunkt: {'x','y','ix','iy','ox','oy'} – ix/iy = eingehender Griff (relativ), ox/oy = ausgehender Griff (relativ).
Punkte und BBoxen sind dicts mit den JS-Schlüsseln ({'x','y'} bzw. {'x0','y0','x1','y1'}).
Masken für flood/dilate/trace sind numpy-uint8-Arrays der Form (h, w).
"""
from __future__ import annotations

import math
from decimal import Decimal

import numpy as np

INF = math.inf


# ---------- JS-Kompatibilität ----------
def js_round(n: float) -> float:
    """Math.round (halbe Werte Richtung +unendlich)."""
    return math.floor(n + 0.5)


def round3(n: float) -> float:
    """G.round: auf 3 Nachkommastellen."""
    return js_round(n * 1000) / 1000


def js_str(n) -> str:
    """Zahl -> Text wie JavaScripts String(number)."""
    if isinstance(n, bool):
        return 'true' if n else 'false'
    if isinstance(n, int):
        return str(n)
    f = float(n)
    if math.isnan(f):
        return 'NaN'
    if math.isinf(f):
        return 'Infinity' if f > 0 else '-Infinity'
    if f == 0:
        return '0'
    if f.is_integer() and abs(f) < 1e21:
        return str(int(f))
    s = repr(f)
    if 'e' in s or 'E' in s:
        if 1e-6 <= abs(f) < 1e21:        # Dezimalschreibweise wie ECMAScript: nur für Exponenten -6 < n <= 21
            s = format(Decimal(s), 'f')
        else:
            m, e = s.split('e')
            ex = int(e)
            s = m + 'e' + ('+' if ex >= 0 else '-') + str(abs(ex))
    return s


def _g(p: dict, k: str) -> float:
    v = p.get(k)
    return v if v else 0


# ---------- Pfade ----------
def pt(x: float, y: float) -> dict:
    return {'x': x, 'y': y, 'ix': 0, 'iy': 0, 'ox': 0, 'oy': 0}


def segments(path: dict) -> list:
    """Segmente eines Pfades als Liste von [p0, c1, c2, p1] (Punkte {'x','y'})."""
    pts = path['pts']
    n = len(pts)
    cnt = n if path.get('closed') else n - 1
    segs = []
    for i in range(max(cnt, 0)):
        a = pts[i]
        b = pts[(i + 1) % n]
        segs.append([
            {'x': a['x'], 'y': a['y']},
            {'x': a['x'] + _g(a, 'ox'), 'y': a['y'] + _g(a, 'oy')},
            {'x': b['x'] + _g(b, 'ix'), 'y': b['y'] + _g(b, 'iy')},
            {'x': b['x'], 'y': b['y']},
        ])
    return segs


def path_d(path: dict) -> str:
    """SVG-Pfaddaten (identisch zu G.pathD)."""
    pts = path['pts']
    n = len(pts)
    if not n:
        return ''
    r = lambda v: js_str(round3(v))  # noqa: E731
    d = 'M' + r(pts[0]['x']) + ' ' + r(pts[0]['y'])
    cnt = n if path.get('closed') else n - 1
    for i in range(max(cnt, 0)):
        a = pts[i]
        b = pts[(i + 1) % n]
        if not _g(a, 'ox') and not _g(a, 'oy') and not _g(b, 'ix') and not _g(b, 'iy'):
            d += 'L' + r(b['x']) + ' ' + r(b['y'])
        else:
            d += ('C' + r(a['x'] + _g(a, 'ox')) + ' ' + r(a['y'] + _g(a, 'oy')) + ' ' + r(b['x'] + _g(b, 'ix')) + ' ' +
                  r(b['y'] + _g(b, 'iy')) + ' ' + r(b['x']) + ' ' + r(b['y']))
    if path.get('closed'):
        d += 'Z'
    return d


def bez(s: list, t: float) -> dict:
    u = 1 - t
    a = u * u * u
    b = 3 * u * u * t
    c = 3 * u * t * t
    d = t * t * t
    return {'x': a * s[0]['x'] + b * s[1]['x'] + c * s[2]['x'] + d * s[3]['x'],
            'y': a * s[0]['y'] + b * s[1]['y'] + c * s[2]['y'] + d * s[3]['y']}


def _is_line(s: list) -> bool:
    return s[0]['x'] == s[1]['x'] and s[0]['y'] == s[1]['y'] and s[2]['x'] == s[3]['x'] and s[2]['y'] == s[3]['y']


def flatten(path: dict, steps: int = 16) -> list:
    """Pfad als Polylinie [{'x','y'}]."""
    steps = steps or 16
    pts = path['pts']
    out = []
    if not pts:
        return out
    out.append({'x': pts[0]['x'], 'y': pts[0]['y']})
    for s in segments(path):
        if _is_line(s):
            out.append({'x': s[3]['x'], 'y': s[3]['y']})
            continue
        for k in range(1, steps + 1):
            out.append(bez(s, k / steps))
    return out


def poly_bbox(poly: list) -> dict:
    x0 = y0 = INF
    x1 = y1 = -INF
    for p in poly:
        if p['x'] < x0:
            x0 = p['x']
        if p['x'] > x1:
            x1 = p['x']
        if p['y'] < y0:
            y0 = p['y']
        if p['y'] > y1:
            y1 = p['y']
    return {'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1}


def union_bbox(a: dict | None, b: dict | None) -> dict | None:
    if not a:
        return b
    if not b:
        return a
    return {'x0': min(a['x0'], b['x0']), 'y0': min(a['y0'], b['y0']), 'x1': max(a['x1'], b['x1']), 'y1': max(a['y1'], b['y1'])}


def dist_seg(p: dict, a: dict, b: dict) -> float:
    dx = b['x'] - a['x']
    dy = b['y'] - a['y']
    l2 = dx * dx + dy * dy
    t = ((p['x'] - a['x']) * dx + (p['y'] - a['y']) * dy) / l2 if l2 else 0
    t = max(0, min(1, t))
    qx = a['x'] + t * dx
    qy = a['y'] + t * dy
    return math.hypot(p['x'] - qx, p['y'] - qy)


def nearest(path: dict, p: dict) -> dict:
    """Nächster Punkt auf dem Pfad: {'seg','t','dist','x','y'} (t in [0,1] innerhalb des Segments)."""
    best = {'dist': INF, 'seg': -1, 't': 0, 'x': 0, 'y': 0}
    px, py = p['x'], p['y']
    segs = segments(path)
    for i, s in enumerate(segs):
        n = 1 if _is_line(s) else 24
        prev = s[0]
        for k in range(1, n + 1):
            q = bez(s, k / n)
            dx = q['x'] - prev['x']
            dy = q['y'] - prev['y']
            l2 = dx * dx + dy * dy
            u = ((px - prev['x']) * dx + (py - prev['y']) * dy) / l2 if l2 else 0
            u = max(0, min(1, u))
            x = prev['x'] + u * dx
            y = prev['y'] + u * dy
            d = math.hypot(px - x, py - y)
            if d < best['dist']:
                best = {'dist': d, 'seg': i, 't': (k - 1 + u) / n, 'x': x, 'y': y}
            prev = q
    # Gerade Segmente (entartete Griffe): Position(t) = lerp(a, b, t²(3−2t)). Der gefundene Anteil ist linear,
    # insert_point/bez erwarten aber den Kurvenparameter – Umkehrung der Glättungsfunktion (wie js/geom.js).
    if best['seg'] >= 0 and _is_line(segs[best['seg']]):
        best['t'] = 0.5 - math.sin(math.asin(1 - 2 * max(0.0, min(1.0, best['t']))) / 3)
    return best


def point_in_poly(p: dict, poly: list) -> bool:
    inside = False
    n = len(poly)
    j = n - 1
    px, py = p['x'], p['y']
    for i in range(n):
        a = poly[i]
        b = poly[j]
        if (a['y'] > py) != (b['y'] > py) and px < (b['x'] - a['x']) * (py - a['y']) / (b['y'] - a['y']) + a['x']:
            inside = not inside
        j = i
    return inside


def insert_point(path: dict, seg: int, t: float) -> int:
    """Ankerpunkt in Segment seg bei Parameter t einfügen (de Casteljau). Liefert den neuen Index."""
    pts = path['pts']
    n = len(pts)
    a = pts[seg]
    b = pts[(seg + 1) % n]
    p0 = {'x': a['x'], 'y': a['y']}
    p1 = {'x': a['x'] + _g(a, 'ox'), 'y': a['y'] + _g(a, 'oy')}
    p2 = {'x': b['x'] + _g(b, 'ix'), 'y': b['y'] + _g(b, 'iy')}
    p3 = {'x': b['x'], 'y': b['y']}

    def lerp(u, v):
        return {'x': u['x'] + (v['x'] - u['x']) * t, 'y': u['y'] + (v['y'] - u['y']) * t}

    q0, q1, q2 = lerp(p0, p1), lerp(p1, p2), lerp(p2, p3)
    r0, r1 = lerp(q0, q1), lerp(q1, q2)
    m = lerp(r0, r1)
    straight = not _g(a, 'ox') and not _g(a, 'oy') and not _g(b, 'ix') and not _g(b, 'iy')
    np_ = pt(m['x'], m['y'])
    if not straight:
        a['ox'] = q0['x'] - a['x']
        a['oy'] = q0['y'] - a['y']
        b['ix'] = q2['x'] - b['x']
        b['iy'] = q2['y'] - b['y']
        np_['ix'] = r0['x'] - m['x']
        np_['iy'] = r0['y'] - m['y']
        np_['ox'] = r1['x'] - m['x']
        np_['oy'] = r1['y'] - m['y']
    pts.insert(seg + 1, np_)
    return seg + 1


def rdp(pts: list, eps: float) -> list:
    """Ramer-Douglas-Peucker; liefert die behaltenen Original-Punktobjekte."""
    n = len(pts)
    if n < 3:
        return list(pts)
    xs = np.fromiter((p['x'] for p in pts), dtype=np.float64, count=n)
    ys = np.fromiter((p['y'] for p in pts), dtype=np.float64, count=n)
    keep = bytearray(n)
    keep[0] = keep[n - 1] = 1
    stack = [(0, n - 1)]
    while stack:
        s, e = stack.pop()
        if e - s < 2:
            continue
        ax, ay, bx, by = xs[s], ys[s], xs[e], ys[e]
        dx = bx - ax
        dy = by - ay
        l2 = dx * dx + dy * dy
        px = xs[s + 1:e]
        py = ys[s + 1:e]
        if l2:
            t = ((px - ax) * dx + (py - ay) * dy) / l2
            t = np.clip(t, 0, 1)
        else:
            t = np.zeros_like(px)
        d = np.hypot(px - (ax + t * dx), py - (ay + t * dy))
        k = int(np.argmax(d))
        md = float(d[k])
        if md > 0 and md > eps:
            mi = s + 1 + k
            keep[mi] = 1
            stack.append((s, mi))
            stack.append((mi, e))
    return [pts[k] for k in range(n) if keep[k]]


def smooth(poly: list, closed: bool, corner_deg: float | None = None) -> list:
    """Polylinie -> glatter Bézierpfad (Catmull-Rom). Knicke über corner_deg (Std. 60°) bleiben Ecken."""
    n = len(poly)
    out = []
    cos_lim = math.cos((60 if corner_deg is None else corner_deg) * math.pi / 180)
    for i in range(n):
        p = poly[i]
        np_ = pt(p['x'], p['y'])
        if closed:
            a = poly[(i - 1 + n) % n]
            b = poly[(i + 1) % n]
        else:
            a = poly[i - 1] if i - 1 >= 0 else None
            b = poly[i + 1] if i + 1 < n else None
        if a is not None and b is not None:
            ax = p['x'] - a['x']
            ay = p['y'] - a['y']
            bx = b['x'] - p['x']
            by = b['y'] - p['y']
            la = math.hypot(ax, ay)
            lb = math.hypot(bx, by)
            if la > 1e-9 and lb > 1e-9:
                cos = (ax * bx + ay * by) / (la * lb)
                if cos > cos_lim:
                    tx = b['x'] - a['x']
                    ty = b['y'] - a['y']
                    tl = math.hypot(tx, ty) or 1
                    tx /= tl
                    ty /= tl
                    np_['ix'] = -tx * la / 3
                    np_['iy'] = -ty * la / 3
                    np_['ox'] = tx * lb / 3
                    np_['oy'] = ty * lb / 3
        out.append(np_)
    return out


def ellipse_pts(cx: float, cy: float, rx: float, ry: float) -> list:
    k = 0.5522847498
    return [
        {'x': cx, 'y': cy - ry, 'ix': -rx * k, 'iy': 0, 'ox': rx * k, 'oy': 0},
        {'x': cx + rx, 'y': cy, 'ix': 0, 'iy': -ry * k, 'ox': 0, 'oy': ry * k},
        {'x': cx, 'y': cy + ry, 'ix': rx * k, 'iy': 0, 'ox': -rx * k, 'oy': 0},
        {'x': cx - rx, 'y': cy, 'ix': 0, 'iy': ry * k, 'ox': 0, 'oy': -ry * k},
    ]


def map_path(path: dict, f) -> None:
    """Punkte eines Pfades transformieren: f(x, y) -> {'x','y'}; Griffe werden mittransformiert (in place)."""
    for p in path['pts']:
        ix, iy, ox, oy = _g(p, 'ix'), _g(p, 'iy'), _g(p, 'ox'), _g(p, 'oy')
        a = f(p['x'], p['y'])
        i = f(p['x'] + ix, p['y'] + iy)
        o = f(p['x'] + ox, p['y'] + oy)
        had_i = bool(ix or iy)
        had_o = bool(ox or oy)
        p['x'] = a['x']
        p['y'] = a['y']
        p['ix'] = i['x'] - a['x'] if had_i else 0
        p['iy'] = i['y'] - a['y'] if had_i else 0
        p['ox'] = o['x'] - a['x'] if had_o else 0
        p['oy'] = o['y'] - a['y'] if had_o else 0


def reverse(path: dict) -> None:
    """Pfadrichtung umkehren (in place)."""
    path['pts'].reverse()
    for p in path['pts']:
        p['ix'], p['ox'] = _g(p, 'ox'), _g(p, 'ix')
        p['iy'], p['oy'] = _g(p, 'oy'), _g(p, 'iy')


# ---------- Raster: Flutfüllung, Ausdehnen, Kontur ----------
def flood(wall: np.ndarray, sx: int, sy: int) -> np.ndarray | None:
    """Flutfüllung (4er-Nachbarschaft) auf einer Wandmaske (h, w), != 0 = Linie.
    Liefert uint8-Maske (1 = gefüllt) oder None, wenn die Fläche den Rand berührt (offen) bzw. der Start ungültig ist."""
    # Umsetzung über Zeilenläufe (Runs) + Breitensuche im Run-Graphen; Ergebnis identisch zur JS-Scanline-Füllung.
    h, w = wall.shape
    sx = int(sx)
    sy = int(sy)
    if sx < 0 or sy < 0 or sx >= w or sy >= h or wall[sy, sx]:
        return None
    W = w + 2
    fp = np.zeros((h, W), dtype=np.int8)
    fp[:, 1:-1] = wall == 0
    d = np.diff(fp, axis=1)
    rr, rs = np.nonzero(d == 1)        # Laufanfang (ungepolsterte Spalte = rs)
    _, re_ = np.nonzero(d == -1)       # Laufende exklusiv (ungepolsterte Spalte = re_)
    rr = rr.astype(np.int64)
    rs = rs.astype(np.int64)
    re_ = re_.astype(np.int64)
    key_s = rr * W + rs
    key_e = rr * W + re_
    # Startlauf
    seed = int(np.searchsorted(key_s, sy * W + sx, side='right')) - 1
    # Nachbarläufe in der Zeile darunter (Überlappung = 4er-Nachbarschaft)
    lo = np.searchsorted(key_e, (rr + 1) * W + rs, side='right')
    hi = np.searchsorted(key_s, (rr + 1) * W + re_, side='left')
    cnt = np.maximum(hi - lo, 0)
    tot = int(cnt.sum())
    if tot:
        src = np.repeat(np.arange(rr.size, dtype=np.int64), cnt)
        off = np.arange(tot, dtype=np.int64) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        dst = np.repeat(lo, cnt) + off
        a = np.concatenate([src, dst])
        b = np.concatenate([dst, src])
        order = np.argsort(a, kind='stable')
        nbr = b[order].tolist()
        ptr = np.concatenate([[0], np.cumsum(np.bincount(a, minlength=rr.size))]).tolist()
    else:
        nbr = []
        ptr = [0] * (rr.size + 1)
    seen = bytearray(rr.size)
    seen[seed] = 1
    todo = [seed]
    comp = [seed]
    while todo:
        r = todo.pop()
        for q in nbr[ptr[r]:ptr[r + 1]]:
            if not seen[q]:
                seen[q] = 1
                todo.append(q)
                comp.append(q)
    ci = np.array(comp, dtype=np.int64)
    cr, cs, ce = rr[ci], rs[ci], re_[ci]
    if cr.min() == 0 or cr.max() == h - 1 or cs.min() == 0 or ce.max() == w:
        return None                     # Fläche offen (berührt den Rand)
    acc = np.zeros((h, w + 1), dtype=np.int32)
    np.add.at(acc, (cr, cs), 1)
    np.add.at(acc, (cr, ce), -1)
    return (np.cumsum(acc[:, :w], axis=1) > 0).astype(np.uint8)


def dilate(mask: np.ndarray) -> np.ndarray:
    """Maske um 1 Pixel ausdehnen (4er-Nachbarschaft, Randpixel bleiben unverändert)."""
    out = mask.copy()
    if mask.shape[0] < 3 or mask.shape[1] < 3:
        return out
    inner = mask[1:-1, 1:-1]
    nb = (mask[1:-1, :-2] != 0) | (mask[1:-1, 2:] != 0) | (mask[:-2, 1:-1] != 0) | (mask[2:, 1:-1] != 0)
    out[1:-1, 1:-1] = np.where(inner != 0, inner, nb.astype(mask.dtype))
    return out


def trace(mask: np.ndarray) -> list:
    """Außenkontur einer Maske als Polygon in Pixelecken-Koordinaten [{'x','y'}] (wie G.trace)."""
    h, w = mask.shape
    nz = np.flatnonzero(mask.ravel())
    if not nz.size:
        return []
    sy, sx = divmod(int(nz[0]), w)
    W = w + 2
    pad = np.zeros((h + 2, W), dtype=np.uint8)
    pad[1:-1, 1:-1] = mask == 1
    b = pad.tobytes()

    def f(x, y):
        return b[(y + 1) * W + x + 1] == 1

    DX = (1, 0, -1, 0)
    DY = (0, 1, 0, -1)
    cx, cy, d = sx, sy, 0
    poly = [{'x': cx, 'y': cy}]
    guard = 0
    mx = w * h * 4 + 16
    while True:
        if d == 0:
            L = f(cx, cy - 1); R = f(cx, cy)  # noqa: E702
        elif d == 1:
            L = f(cx, cy); R = f(cx - 1, cy)  # noqa: E702
        elif d == 2:
            L = f(cx - 1, cy); R = f(cx - 1, cy - 1)  # noqa: E702
        else:
            L = f(cx - 1, cy - 1); R = f(cx, cy - 1)  # noqa: E702
        nd = (d + 3) % 4 if L else (d if R else (d + 1) % 4)
        if guard > 0 and cx == sx and cy == sy and nd == 0:
            break
        if nd != d:
            poly.append({'x': cx, 'y': cy})
            d = nd
        cx += DX[d]
        cy += DY[d]
        guard += 1
        if guard > mx:
            break
    return poly
