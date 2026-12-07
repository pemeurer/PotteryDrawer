"""Tests für das DXF-Austauschmodul (dxf.py und js/dxf.js).

© 2026 Peter Meurer – GNU GPL v3

Einfach mit `python test_dxf.py` ausführen. Benötigt node im PATH und ezdxf
(nur für die Tests, nicht zur Laufzeit).
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

# dxf.py finden (neben der Testdatei oder in ../scherben)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'scherben'))
import dxf  # noqa: E402

import ezdxf  # noqa: E402
from ezdxf import path as ezpath  # noqa: E402


def _find_js():
    cand = [os.environ.get('PD_DXF_JS') or '',
            os.path.join(HERE, '..', '..', 'js', 'dxf.js'),
            os.path.join(HERE, 'dxf.js'),
            r'D:\PotteryDrawer\js\dxf.js']
    for c in cand:
        if c and os.path.isfile(c):
            return os.path.abspath(c)
    raise SystemExit('js/dxf.js nicht gefunden')


JS_PATH = _find_js()
TMP = tempfile.mkdtemp(prefix='dxfmod_')
RUN_NODE = os.path.join(TMP, 'run_node.js')
with open(RUN_NODE, 'w', encoding='utf-8') as f:
    f.write("""'use strict';
var fs = require('fs');
var PD = require(process.argv[2]);
var mode = process.argv[3];
var raw = fs.readFileSync(process.argv[4], 'utf8');
if (mode === 'build') {
  fs.writeFileSync(process.argv[5], PD.DXF.build(JSON.parse(raw)), 'utf8');
} else {
  fs.writeFileSync(process.argv[5], JSON.stringify(PD.DXF.parse(JSON.parse(raw).text)), 'utf8');
}
""")


def js_build(data):
    fin = os.path.join(TMP, 'in.json')
    fout = os.path.join(TMP, 'out.dxf')
    with open(fin, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    subprocess.run(['node', RUN_NODE, JS_PATH, 'build', fin, fout], check=True)
    with open(fout, 'r', encoding='utf-8', newline='') as f:
        return f.read()


def js_parse(text):
    fin = os.path.join(TMP, 'in.json')
    fout = os.path.join(TMP, 'out.json')
    with open(fin, 'w', encoding='utf-8') as f:
        json.dump({'text': text}, f)
    subprocess.run(['node', RUN_NODE, JS_PATH, 'parse', fin, fout], check=True)
    with open(fout, 'r', encoding='utf-8') as f:
        return json.load(f)


def deep_eq(a, b, tol=1e-6, where='$'):
    if isinstance(a, bool) or isinstance(b, bool):
        assert bool(a) == bool(b), '%s: %r != %r' % (where, a, b)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        assert abs(a - b) <= tol, '%s: %r != %r' % (where, a, b)
    elif isinstance(a, dict) and isinstance(b, dict):
        assert set(a) == set(b), '%s: Schlüssel %r != %r' % (where, set(a), set(b))
        for k in a:
            deep_eq(a[k], b[k], tol, '%s.%s' % (where, k))
    elif isinstance(a, list) and isinstance(b, list):
        assert len(a) == len(b), '%s: Länge %d != %d' % (where, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            deep_eq(x, y, tol, '%s[%d]' % (where, i))
    else:
        assert a == b, '%s: %r != %r' % (where, a, b)


def pt(x, y, ix=0.0, iy=0.0, ox=0.0, oy=0.0):
    return {'x': x, 'y': y, 'ix': ix, 'iy': iy, 'ox': ox, 'oy': oy}


def sample_path(path, n=64):
    """Pfad mit der Bézier-Abflachung der App abtasten (n+1 Punkte)."""
    pts = path['pts']
    closed = bool(path['closed'])
    if len(pts) < 2:
        return [(p['x'], p['y']) for p in pts]
    segs = len(pts) - 1 + (1 if closed else 0)
    out = []
    for i in range(n + 1):
        t = i / n * segs
        si = min(int(t), segs - 1)
        lt = t - si
        a = pts[si]
        b = pts[(si + 1) % len(pts)]
        p0 = (a['x'], a['y'])
        p1 = (a['x'] + a['ox'], a['y'] + a['oy'])
        p2 = (b['x'] + b['ix'], b['y'] + b['iy'])
        p3 = (b['x'], b['y'])
        mt = 1.0 - lt
        x = mt ** 3 * p0[0] + 3 * mt * mt * lt * p1[0] + 3 * mt * lt * lt * p2[0] + lt ** 3 * p3[0]
        y = mt ** 3 * p0[1] + 3 * mt * mt * lt * p1[1] + 3 * mt * lt * lt * p2[1] + lt ** 3 * p3[1]
        out.append((x, y))
    return out


def _seg_dist(p, a, b):
    vx = b[0] - a[0]
    vy = b[1] - a[1]
    wx = p[0] - a[0]
    wy = p[1] - a[1]
    d2 = vx * vx + vy * vy
    t = 0.0 if d2 == 0 else max(0.0, min(1.0, (wx * vx + wy * vy) / d2))
    dx = p[0] - (a[0] + t * vx)
    dy = p[1] - (a[1] + t * vy)
    return math.hypot(dx, dy)


def _directed(A, B, closedB):
    """max über a in A der Distanz zum Polygonzug B."""
    worst = 0.0
    segs = list(zip(B, B[1:]))
    if closedB and len(B) > 2:
        segs.append((B[-1], B[0]))
    if not segs:
        segs = [(B[0], B[0])]
    for p in A:
        best = min(_seg_dist(p, a, b) for a, b in segs)
        if best > worst:
            worst = best
    return worst


def hausdorff(A, B, closedA=False, closedB=False):
    return max(_directed(A, B, closedB), _directed(B, A, closedA))


def flat_ez(e, dist=0.01):
    """ezdxf-Abflachung in App-Koordinaten (Y gespiegelt)."""
    p = ezpath.make_path(e)
    return [(v.x, -v.y) for v in p.flattening(dist)]


def decode_dxf_unicode(s):
    return re.sub(r'\\[Uu]\+([0-9A-Fa-f]{4})',
                  lambda m: chr(int(m.group(1), 16)), s)


# --------------------------------------------------------------- (a) build ----

VESSEL = [pt(0.0, 0.0, 0.0, 0.0, 10.0, 0.0),
          pt(25.0, 5.0, -8.0, -3.0, 8.0, 3.0),
          pt(30.0, 30.0, 0.0, -10.0, 0.0, 10.0),
          pt(15.0, 45.0, 10.0, 0.0, -10.0, 0.0),
          pt(0.0, 45.0)]

DATA = {
    'units': 'mm',
    'paths': [
        {'pts': [pt(0.0, 0.0), pt(50.0, 0.0), pt(60.0, 20.0)], 'closed': False,
         'layer': 'Umriss', 'dashed': False, 'width_pt': 0.7},
        {'pts': [pt(0.0, 40.0), pt(30.0, 40.0), pt(30.0, 70.0), pt(0.0, 70.0)],
         'closed': True, 'layer': 'Umriss', 'dashed': False, 'width_pt': 0.5},
        {'pts': VESSEL, 'closed': True, 'layer': 'Profil', 'dashed': False, 'width_pt': 0.5},
        {'pts': [pt(-20.0, 0.0), pt(-20.0, 80.0)], 'closed': False,
         'layer': 'Bruchkante', 'dashed': True, 'width_pt': 0.35},
    ],
    'texts': [
        {'x': 10.0, 'y': 20.0, 'text': 'Gefäß Nr. 7, Öse ü/ä', 'size_mm': 3.0,
         'rot_deg': 0.0, 'layer': 'Beschriftung'},
        {'x': 5.0, 'y': 60.0, 'text': 'Τάφος αβγ', 'size_mm': 2.5,
         'rot_deg': 30.0, 'layer': 'Beschriftung'},
    ],
}


def test_build():
    out_py = dxf.build(DATA)
    out_js = js_build(DATA)
    assert out_py == out_js, 'build(): Python- und JS-Ausgabe nicht byteidentisch'
    assert all(ord(c) < 128 for c in out_py), 'build(): Ausgabe nicht reines ASCII'

    fn = os.path.join(TMP, 'built.dxf')
    with open(fn, 'w', encoding='ascii', newline='') as f:
        f.write(out_py)
    doc = ezdxf.readfile(fn)
    aud = doc.audit()
    assert not aud.errors, 'audit: %r' % [e.message for e in aud.errors]
    msp = doc.modelspace()
    types = [e.dxftype() for e in msp]
    assert types.count('LWPOLYLINE') == 3, types
    assert types.count('SPLINE') == 1, types
    assert types.count('TEXT') == 2, types

    names = [l.dxf.name for l in doc.layers]
    for want in ('0', 'Umriss', 'Profil', 'Bruchkante', 'Beschriftung'):
        assert want in names, names
    assert doc.layers.get('Bruchkante').dxf.linetype == 'DASHED'
    assert doc.layers.get('Umriss').dxf.linetype == 'CONTINUOUS'
    assert 'DASHED' in [l.dxf.name for l in doc.linetypes]
    lws = [e for e in msp if e.dxftype() == 'LWPOLYLINE']
    assert lws[0].closed is False
    assert lws[1].closed is True
    dashed = [e for e in msp if e.dxf.layer == 'Bruchkante'][0]
    assert dashed.dxf.linetype == 'DASHED'

    texts = [e for e in msp if e.dxftype() == 'TEXT']
    got = [decode_dxf_unicode(t.dxf.text) for t in texts]
    assert got[0] == 'Gefäß Nr. 7, Öse ü/ä', got
    assert got[1] == 'Τάφος αβγ', got
    assert abs(texts[1].dxf.rotation - (-30.0)) < 1e-9
    assert abs(texts[0].dxf.insert.y - (-20.0)) < 1e-9

    # Spline-Kontrollpunkte: erwartete Bézierkette (Y gespiegelt) wiederfinden
    sp = [e for e in msp if e.dxftype() == 'SPLINE'][0]
    exp = []
    n = len(VESSEL)
    for i in range(n):
        a = VESSEL[i]
        b = VESSEL[(i + 1) % n]
        if i == 0:
            exp.append((a['x'], -a['y']))
        exp.append((a['x'] + a['ox'], -(a['y'] + a['oy'])))
        exp.append((b['x'] + b['ix'], -(b['y'] + b['iy'])))
        exp.append((b['x'], -b['y']))
    cps = [(float(v[0]), float(v[1])) for v in sp.control_points]
    assert len(cps) == len(exp), (len(cps), len(exp))
    for (gx, gy), (ex, ey) in zip(cps, exp):
        assert abs(gx - ex) < 1e-4 and abs(gy - ey) < 1e-4, ((gx, gy), (ex, ey))
    assert sp.dxf.degree == 3
    print('test_build ok (DXF %d Zeichen, byteidentisch)' % len(out_py))


# --------------------------------------------------------------- (b) parse ----

MTEXT_RAW = 'Erste\\PZweite {\\fArial|b1;Fett} \\S1^2;'
MTEXT_PLAIN = 'Erste\nZweite Fett 1/2'


def make_reference(version):
    import ezdxf.math as em
    doc = ezdxf.new(version)
    msp = doc.modelspace()
    blk = doc.blocks.new('B1')
    blk.add_line((0, 0), (10, 0))
    blk.add_circle((5, 5), 2)
    blk2 = doc.blocks.new('B2')
    blk2.add_line((0, 0), (0, 8))
    blk2.add_blockref('B1', (5, 0), dxfattribs={'rotation': 45.0})

    msp.add_line((0, 0), (50, 10))
    msp.add_lwpolyline([(0, 20, 0.5), (20, 20, 0.0), (30, 30, -0.8), (10, 38, 0.0)],
                       format='xyb', close=True)
    pl = msp.add_polyline2d([(60, 0), (70, 5), (85, 0)])
    pl.vertices[0].dxf.bulge = 0.6
    msp.add_arc((100, 10), 8, 30, 250)
    msp.add_circle((120, 10), 6)
    msp.add_ellipse((0, 60), major_axis=(15, 3), ratio=0.4)
    msp.add_ellipse((40, 60), major_axis=(10, 0), ratio=0.5,
                    start_param=0.5, end_param=4.2)
    msp.add_open_spline([(60, 50), (70, 65), (85, 60), (95, 45), (105, 55)], degree=3)
    msp.add_open_spline([(110, 50), (120, 62), (132, 48), (140, 55)], degree=2)
    sp = msp.add_spline()
    sp.apply_construction_tool(em.closed_uniform_bspline(
        [(130, 80), (150, 80), (150, 100), (130, 100)], order=4))
    msp.add_spline(fit_points=[(160, 0), (170, 8), (180, -2), (190, 6)])
    msp.add_spline_control_frame(fit_points=[(160, 20), (170, 28), (180, 18), (190, 26)])
    msp.add_rational_spline([(0, 100), (10, 115), (25, 110), (35, 100)],
                            weights=[1, 2, 1, 1], degree=3)
    msp.add_text('Gefäß ä', dxfattribs={'insert': (0, -20), 'height': 3,
                                        'rotation': 20})
    m = msp.add_mtext(MTEXT_RAW)
    m.set_location((5, -40), rotation=10)
    msp.add_blockref('B1', (200, 20), dxfattribs={'xscale': 2.0, 'yscale': 1.5,
                                                  'rotation': 30.0})
    msp.add_blockref('B2', (200, 60), dxfattribs={'rotation': -15.0})
    msp.add_point((5, 5))
    msp.add_polyline3d([(0, 0, 0), (1, 1, 1), (2, 0, 3)])
    fn = os.path.join(TMP, 'ref_%s.dxf' % version)
    doc.saveas(fn)
    return doc, fn


def expected_flat(msp):
    """(abgeflachte Punktliste, Toleranz-oder-None) je erwartetem Pfad, in Entity-Reihenfolge."""
    out = []

    def handle(e, fit_skip=True):
        t = e.dxftype()
        if t in ('LINE', 'LWPOLYLINE', 'ARC', 'CIRCLE', 'ELLIPSE'):
            out.append((flat_ez(e), 0.05))
        elif t == 'POLYLINE':
            if e.get_mode() == 'AcDb2dPolyline':
                out.append((flat_ez(e), 0.05))
        elif t == 'SPLINE':
            if len(e.control_points) == 0:
                out.append((None, None))  # Nur-Fit-Spline: eigene Interpolation, kein Vergleich
            else:
                # ezdxf-Abflachung wertet unbeschnittene Knotenvektoren außerhalb
                # des gültigen Bereichs aus; darum selbst über [U[p], U[n+1]] abtasten.
                ct = e.construction_tool()
                knots = list(ct.knots())
                p = ct.order - 1
                a, b = knots[p], knots[ct.count]
                pts = [ct.point(a + (b - a) * i / 400.0) for i in range(401)]
                out.append(([(v.x, -v.y) for v in pts], 0.05))
        elif t == 'INSERT':
            for ve in e.virtual_entities():
                handle(ve)

    for e in msp:
        handle(e)
    return out


def test_parse(version):
    doc, fn = make_reference(version)
    enc = 'utf-8' if version == 'R2018' else 'cp1252'
    with open(fn, 'r', encoding=enc, newline='') as f:
        text = f.read()

    res_py = dxf.parse(text)
    res_js = js_parse(text)
    deep_eq(res_js, res_py, 1e-6)

    msp = doc.modelspace()
    exp = expected_flat(msp)
    assert len(res_py['paths']) == len(exp), (len(res_py['paths']), len(exp))
    checked = 0
    for i, (p, (fl, tol)) in enumerate(zip(res_py['paths'], exp)):
        if tol is None:
            continue
        mine = sample_path(p, 64)
        dense = sample_path(p, 64 * max(1, len(p['pts'])))
        # Hin: 64 Abtastpunkte gegen ezdxf-Abflachung; zurück: ezdxf-Punkte
        # gegen dichte Abtastung (sonst misst man nur die eigene Sehnenhöhe).
        d = max(_directed(mine, fl, False),
                _directed(fl, dense, bool(p['closed'])))
        assert d <= tol, 'Pfad %d (%s): Abstand %.4f mm > %.2f' % (i, version, d, tol)
        checked += 1

    texts = res_py['texts']
    assert len(texts) == 2, texts
    assert texts[0]['text'] == 'Gefäß ä', texts[0]
    assert abs(texts[0]['y'] - 20.0) < 1e-9  # DXF y=-20 -> App y=20
    assert abs(texts[0]['rot_deg'] - (-20.0)) < 1e-9
    assert abs(texts[0]['size_mm'] - 3.0) < 1e-9
    assert texts[1]['text'] == MTEXT_PLAIN, repr(texts[1]['text'])
    assert abs(texts[1]['rot_deg'] - (-10.0)) < 1e-9

    sk = res_py['skipped']
    assert 'SPLINE(rational)' in sk, sk
    assert 'POINT' in sk, sk
    assert 'POLYLINE(3D)' in sk, sk
    print('test_parse %s ok (%d Pfade, %d geometrisch geprüft, skipped=%r)'
          % (version, len(res_py['paths']), checked, sk))


# ---------------------------------------------------------- (c) Rundreise ----

def test_roundtrip():
    out = dxf.build(DATA)
    res = dxf.parse(out)
    res_js = js_parse(out)
    deep_eq(res_js, res, 1e-6)
    assert len(res['paths']) == len(DATA['paths'])
    for i, (a, b) in enumerate(zip(DATA['paths'], res['paths'])):
        assert bool(a['closed']) == bool(b['closed']), i
        assert a['layer'] == b['layer'], i
        sa = sample_path(a, 64)
        sb = sample_path(b, 64)
        for (xa, ya), (xb, yb) in zip(sa, sb):
            assert abs(xa - xb) <= 1e-4 and abs(ya - yb) <= 1e-4, \
                'Pfad %d: (%g,%g) != (%g,%g)' % (i, xa, ya, xb, yb)
    assert len(res['texts']) == len(DATA['texts'])
    for a, b in zip(DATA['texts'], res['texts']):
        assert a['text'] == b['text']
        assert abs(a['x'] - b['x']) <= 1e-6
        assert abs(a['y'] - b['y']) <= 1e-6
        assert abs(a['size_mm'] - b['size_mm']) <= 1e-6
        assert abs(a['rot_deg'] - b['rot_deg']) <= 1e-6
        assert a['layer'] == b['layer']
    print('test_roundtrip ok')


# ------------------------------------------------------------- (d) Y-Spiegel ----

def test_yflip():
    data = {'units': 'mm', 'paths': [],
            'texts': [{'x': 3.0, 'y': 10.0, 'text': 'T', 'size_mm': 2.5,
                       'rot_deg': 0.0, 'layer': '0'}]}
    out = dxf.build(data)
    lines = out.split('\n')
    i = lines.index('TEXT')
    ent = lines[i:i + 30]
    y = ent[ent.index('20') + 1]
    assert y == '-10', y  # App y=10 -> DXF y=-10
    back = dxf.parse(out)
    assert abs(back['texts'][0]['y'] - 10.0) < 1e-9
    out_js = js_build(data)
    assert out_js == out
    print('test_yflip ok')


if __name__ == '__main__':
    test_build()
    test_parse('R2000')
    test_parse('R2018')
    test_roundtrip()
    test_yflip()
    print('ALLE TESTS GRUEN')
