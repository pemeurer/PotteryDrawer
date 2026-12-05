"""Tests für scherben.geom – Gleichheit mit js/geom.js (über node) und Geschwindigkeit.
Aufruf: python native/tests/test_geom.py"""
import base64
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
ROOT = os.path.dirname(os.path.dirname(HERE))
GEOM_JS = os.path.join(ROOT, 'js', 'geom.js').replace('\\', '/')

import numpy as np  # noqa: E402

from scherben import geom as G  # noqa: E402

NODE_SCRIPT = r"""
const fs = require('fs');
const G = require(process.argv[2]).G;
const inp = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const out = {};
out.flatten = inp.paths.map(p => G.flatten(p));
out.flatten24 = inp.paths.map(p => G.flatten(p, 24));
out.pathD = inp.paths.map(p => G.pathD(p));
out.nearest = inp.paths.map(p => inp.points.map(q => G.nearest(p, q)));
out.rdp = inp.polys.map(pl => [0.05, 0.5, 2].map(e => G.rdp(pl, e)));
out.smooth = inp.polys.map(pl => [[false, null], [true, 65], [false, 40], [true, 75]].map(a => G.smooth(pl, a[0], a[1])));
out.ins = inp.paths.map(p => { const c = JSON.parse(JSON.stringify(p)); const i = G.insertPoint(c, 0, 0.37); return {i: i, pts: c.pts}; });
out.pip = inp.points.map(q => G.pointInPoly(q, inp.polys[0]));
out.floods = inp.walls.map(wl => {
  const wall = new Uint8Array(Buffer.from(wl.b64, 'base64'));
  const m = G.flood(wall, wl.w, wl.h, wl.sx, wl.sy);
  if (!m) return null;
  const d = G.dilate(G.dilate(m, wl.w, wl.h), wl.w, wl.h);
  const tr = G.trace(d, wl.w, wl.h);
  return {mask: Buffer.from(m).toString('base64'), dil: Buffer.from(d).toString('base64'), trace: tr, rdp: G.rdp(tr, 0.7)};
});
process.stdout.write(JSON.stringify(out));
"""


def close(a, b, tol=1e-9):
    if isinstance(a, dict):
        assert set(a) == set(b), (a, b)
        return all(close(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple)):
        assert len(a) == len(b), (len(a), len(b))
        return all(close(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, bool) or a is None or isinstance(a, str):
        assert a == b, (a, b)
        return True
    assert abs(a - b) <= tol * max(1, abs(a), abs(b)), (a, b)
    return True


def rnd_path(rng, n, closed, curvy):
    pts = []
    for _ in range(n):
        p = G.pt(rng.uniform(-50, 50), rng.uniform(-50, 50))
        if curvy and rng.random() < 0.7:
            p['ix'], p['iy'] = rng.uniform(-10, 10), rng.uniform(-10, 10)
            p['ox'], p['oy'] = rng.uniform(-10, 10), rng.uniform(-10, 10)
        pts.append(p)
    return {'id': 'x', 't': 'path', 'pts': pts, 'closed': closed}


def make_wall(w, h, seed):
    """Wandmaske mit Ring, Strichen und Lücken."""
    rng = random.Random(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w / 2, h / 2
    r = np.hypot((xx - cx) / (w * 0.4), (yy - cy) / (h * 0.4))
    wall = ((r > 0.95) & (r < 1.05)).astype(np.uint8)
    for _ in range(6):
        x0, x1 = sorted(rng.sample(range(w), 2))
        y = rng.randrange(h)
        wall[y:y + 2, x0:x1] = 1
        x = rng.randrange(w)
        y0, y1 = sorted(rng.sample(range(h), 2))
        wall[y0:y1, x:x + 2] = 1
    return wall


def main():
    rng = random.Random(42)
    paths = [rnd_path(rng, n, c, cv) for n, c, cv in [(2, False, False), (5, False, True), (6, True, True), (4, True, False), (3, False, True)]]
    paths.append({'id': 'e', 't': 'path', 'pts': G.ellipse_pts(3, 4, 20, 10), 'closed': True})
    points = [{'x': rng.uniform(-60, 60), 'y': rng.uniform(-60, 60)} for _ in range(12)]
    polys = []
    for k in range(4):
        a = [{'x': math.cos(t / 30) * 40 + rng.uniform(-1, 1), 'y': math.sin(t / 17) * 30 + rng.uniform(-1, 1)} for t in range(80 + 30 * k)]
        polys.append(a)
    walls_np = []
    walls = []
    for k, (w, h) in enumerate([(120, 80), (200, 150), (90, 90)]):
        wl = make_wall(w, h, k)
        for sx, sy in [(w // 2, h // 2), (w // 2 + 3, h // 2 - 5), (1, 1), (w // 3, h // 2)]:
            walls_np.append((wl, sx, sy))
            walls.append({'w': w, 'h': h, 'sx': sx, 'sy': sy, 'b64': base64.b64encode(wl.tobytes()).decode()})

    node = shutil.which('node')
    ok_parity = False
    if node:
        tmp = tempfile.mkdtemp()
        inp = os.path.join(tmp, 'in.json')
        scr = os.path.join(tmp, 'run.js')
        with open(inp, 'w', encoding='utf8') as f:
            json.dump({'paths': paths, 'points': points, 'polys': polys, 'walls': walls}, f)
        with open(scr, 'w', encoding='utf8') as f:
            f.write(NODE_SCRIPT)
        res = subprocess.run([node, scr, GEOM_JS, inp], capture_output=True, text=True, check=True)
        js = json.loads(res.stdout)
        shutil.rmtree(tmp, ignore_errors=True)

        close([G.flatten(p) for p in paths], js['flatten'])
        close([G.flatten(p, 24) for p in paths], js['flatten24'])
        assert [G.path_d(p) for p in paths] == js['pathD'], ([G.path_d(p) for p in paths], js['pathD'])
        close([[G.nearest(p, q) for q in points] for p in paths], js['nearest'])
        close([[G.rdp(pl, e) for e in (0.05, 0.5, 2)] for pl in polys], js['rdp'])
        close([[G.smooth(pl, c, d) for c, d in ((False, None), (True, 65), (False, 40), (True, 75))] for pl in polys], js['smooth'])
        ins = []
        for p in paths:
            c = json.loads(json.dumps(p))
            i = G.insert_point(c, 0, 0.37)
            ins.append({'i': i, 'pts': c['pts']})
        close(ins, js['ins'])
        assert [G.point_in_poly(q, polys[0]) for q in points] == js['pip']
        nfl = 0
        for (wl, sx, sy), jr in zip(walls_np, js['floods']):
            m = G.flood(wl, sx, sy)
            if jr is None:
                assert m is None, (sx, sy)
                continue
            nfl += 1
            assert m is not None
            assert m.tobytes() == base64.b64decode(jr['mask']), 'flood mask differs'
            d = G.dilate(G.dilate(m))
            assert d.tobytes() == base64.b64decode(jr['dil']), 'dilate differs'
            tr = G.trace(d)
            assert tr == jr['trace'], 'trace differs'
            close(G.rdp(tr, 0.7), jr['rdp'])
        assert nfl >= 3, nfl
        ok_parity = True
        print(f'parity vs node: flatten/pathD/nearest/rdp/smooth/insertPoint/pointInPoly ok, {nfl} flood+dilate+trace cases ok')
    else:
        print('WARN: node nicht gefunden – Paritätstest übersprungen')

    # Kleine Eigenschaften
    assert G.js_str(0.1 + 0.2) == '0.30000000000000004'
    assert G.js_str(12.0) == '12' and G.js_str(-0.0) == '0' and G.js_str(1.5e-6) == '0.0000015'
    assert G.js_round(2.5) == 3 and G.js_round(-2.5) == -2 and G.round3(1.23456) == 1.235
    p = {'pts': [G.pt(0, 0), G.pt(10, 0)], 'closed': False}
    assert G.path_d(p) == 'M0 0L10 0'
    G.reverse(p)
    assert p['pts'][0]['x'] == 10
    m = G.trace(np.array([[0, 0, 0], [0, 1, 0], [0, 0, 0]], dtype=np.uint8))
    assert m == [{'x': 1, 'y': 1}, {'x': 2, 'y': 1}, {'x': 2, 'y': 2}, {'x': 1, 'y': 2}], m

    # Geschwindigkeit: 2600x900 und 2600x2600
    for (w, h) in [(2600, 900), (2600, 2600)]:
        yy, xx = np.mgrid[0:h, 0:w]
        r = np.hypot((xx - w / 2) / (w * 0.45), (yy - h / 2) / (h * 0.45))
        wall = ((r > 0.97) & (r < 1.0)).astype(np.uint8)
        # einige Innenstriche
        wall[h // 2, w // 4: 3 * w // 4] = 1
        t0 = time.perf_counter()
        mk = G.flood(wall, w // 2, h // 2 + 5)
        t1 = time.perf_counter()
        assert mk is not None
        d = G.dilate(G.dilate(mk))
        t2 = time.perf_counter()
        tr = G.trace(d)
        t3 = time.perf_counter()
        poly = G.rdp(tr, 0.7)
        t4 = time.perf_counter()
        print(f'{w}x{h}: flood {t1 - t0:.3f}s, dilate {t2 - t1:.3f}s, trace {t3 - t2:.3f}s ({len(tr)} pts), rdp {t4 - t3:.3f}s ({len(poly)} pts)')
        if (w, h) == (2600, 900):
            assert t1 - t0 < 2.0, 'flood zu langsam'
    # Kamm (viele Läufe je Zeile)
    w, h = 2600, 900
    wall = np.zeros((h, w), np.uint8)
    wall[0, :] = wall[-1, :] = 1
    wall[:, 0] = wall[:, -1] = 1
    wall[20:h - 1, ::10] = 1
    t0 = time.perf_counter()
    mk = G.flood(wall, 5, 5)
    dt = time.perf_counter() - t0
    assert mk is not None and int(mk.sum()) == int((wall == 0).sum())
    print(f'comb 2600x900 ({int(mk.sum())} px): flood {dt:.3f}s')
    assert dt < 2.0
    # offene Fläche
    wall = np.zeros((900, 2600), np.uint8)
    t0 = time.perf_counter()
    assert G.flood(wall, 100, 100) is None
    print(f'open region detected in {time.perf_counter() - t0:.3f}s')
    print('test_geom: OK' + ('' if ok_parity else ' (ohne node-Parität)'))


if __name__ == '__main__':
    main()
