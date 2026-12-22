"""Tests für die Werkzeuge Punkt hinzufügen (I) und Punkt löschen (U):  python native/tests/test_punkte.py
(a) Parität von removeAnchor/ptHit mit js/app.js (node); (b) Einfügen, Weiterziehen, Löschen auf gerader Linie, Kurve und
geschlossener Fläche; (c) Entf, Pfeiltasten, Rückgängig; (d) Gefäß mit automatischer Gegenseite."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_transform as T  # noqa: E402
import jsharness as JH  # noqa: E402
from scherben import geom as G, model as M  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402

K = Qt.Key


def pt(x, y, ix=0, iy=0, ox=0, oy=0):
    return {'x': x, 'y': y, 'ix': ix, 'iy': iy, 'ox': ox, 'oy': oy}


def path(pts, closed=False, pid='p', **kw):
    return dict({'id': pid, 't': 'path', 'pts': pts, 'closed': closed, 'stroke': '#1a1a1a', 'width': 0.5, 'fill': 'none',
                 'dash': 'solid'}, **kw)


def item(iid, x, y, ch, scale='1:1', **kw):
    return dict({'id': iid, 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': '', 'showScale': 'auto', 'ch': ch}, **kw)


CURVE = [pt(0, 0, ox=10, oy=-15), pt(60, 0, ix=-10, iy=-15)]


def sample(c):
    return [G.bez(s, k / 20) for s in G.segments(c) for k in range(21)]


def test_model():
    # Einfügen und wieder Löschen stellt die Kurve genau wieder her
    for t in (0.2, 0.5, 0.8):
        c = path(M.clone(CURVE))
        i = G.insert_point(c, 0, t)
        assert i == 1 and len(c['pts']) == 3
        M.remove_anchor(c, 1)
        T.same(c['pts'], CURVE)
    # Ecke zwischen geraden Strecken: Nachbarn sind danach gerade verbunden
    c = path([pt(0, 0), pt(10, 20), pt(30, 0)])
    M.remove_anchor(c, 1)
    assert c['pts'] == [pt(0, 0), pt(30, 0)]
    # geschlossen: über den Anfang hinweg; Dreieck wird zur offenen Strecke
    c = path([pt(0, 0), pt(10, 0), pt(10, 10), pt(0, 10)], True)
    M.remove_anchor(c, 0)
    assert c['closed'] and len(c['pts']) == 3
    M.remove_anchor(c, 0)
    assert not c['closed'] and len(c['pts']) == 2
    print('ok model')


def test_parity():
    if not JH.node():
        print('WARN: node fehlt – Parität übersprungen')
        return
    src = JH.app_src()
    funcs = ['num', 'parseScale', 'isc', 'toPage', 'toLocal', 'childById', 'editablePath', 'isSmooth', 'removeAnchor', 'ptHit']
    objs = [item('a', 20, 30, [path(M.clone(CURVE), pid='a1'), path([pt(0, 20), pt(40, 20), pt(40, 50)], True, 'a2', width=3)], '1:2'),
            item('b', 30, 25, [path([pt(0, 0), pt(30, 30)], pid='b1')]),
            item('v', 80, 80, [path([pt(0, 0), pt(5, 30), pt(10, 60)], pid='vp'), path([pt(50, 0), pt(45, 60)], pid='vg', gen='vp')], vprof='vp')]
    ell = {'pts': G.ellipse_pts(0, 0, 20, 10), 'closed': True}
    rem = [[ell, i] for i in range(4)] + [[path(M.clone(CURVE)), 0], [path([pt(0, 0), pt(5, 5, -3, -1, 6, 2), pt(20, 0, -4, 3)]), 1]]
    grid = [{'x': 15 + 0.9 * i, 'y': 20 + 1.3 * j} for i in range(0, 75, 2) for j in range(0, 65, 2)]
    grid += [{'x': 20, 'y': 30}, {'x': 45, 'y': 40}, {'x': 130, 'y': 80}, {'x': 127.5, 'y': 110}, {'x': 85, 'y': 110}, {'x': 82.5, 'y': 95}]
    script = ("const fs = require('fs'); const G = require(" + json.dumps(JH.GEOM_JS) + ").G; var S = { doc: null }, SEL = null, OBJS;\n" + JH.prelude(src) +
              '\n'.join(JH.extract_js(src, n) for n in funcs) + """
function px() { return 0.3; } function page() { return { objs: OBJS }; } function selChild() { return SEL; }
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')); OBJS = inp.objs;
function info(h) { return h && [h.kind, h.item.id, h.ch.id, h.i == null ? -1 : h.i, h.seg == null ? -1 : h.seg, h.t || 0]; }
var out = { rem: inp.rem.map(function (r) { var c = JSON.parse(JSON.stringify(r[0])); removeAnchor(c, r[1]); return c; }), hit: [] };
[null, { item: OBJS[0], ch: OBJS[0].ch[0] }].forEach(function (s) { SEL = s; [false, true].forEach(function (d) { inp.grid.forEach(function (p) { out.hit.push(info(ptHit(p, d))); }); }); });
process.stdout.write(JSON.stringify(out));
""")
    res = JH.run(script, {'objs': objs, 'rem': rem, 'grid': grid})
    for (c, i), j in zip(rem, res['rem']):
        c = M.clone(c)
        M.remove_anchor(c, i)
        T.same(j, c)
    st = M.AppState()
    st.page()['objs'] = objs
    k, kinds = 0, set()
    for child in (None, {'item': 'a', 'id': 'a1'}):
        st.sel = {'ids': ['a'] if child else [], 'child': child, 'anchors': [], 'seg': None}
        for d in (False, True):
            for p in grid:
                h = M.pt_hit(st, p, 0.3, d)
                mine = h and [h['kind'], h['item']['id'], h['ch']['id'], h.get('i', -1), h.get('seg', -1), h.get('t', 0)]
                j = res['hit'][k]
                k += 1
                assert (mine is None) == (j is None), (p, d, mine, j)
                if mine:
                    kinds.add(mine[0])
                    assert mine[:5] == j[:5] and abs(mine[5] - j[5]) < 1e-9, (p, d, mine, j)
    assert kinds == {'add', 'anchor', 'remove', 'line', 'gen'}, kinds
    print('ok parity removeAnchor/ptHit', k)


def test_tools(w):
    st, cv = w.state, w.canvas
    a = item('A', 40, 60, [path([pt(0, 0), pt(60, 0)], pid='l')])
    b = item('B', 40, 120, [path(M.clone(CURVE), pid='c')])
    st.page()['objs'] = [a, b]
    st.sel = M.empty_sel()
    cv.commit()
    T.pump()
    for k, name in ((K.Key_I, 'addpt'), (K.Key_U, 'delpt')):
        T.key(w, k)
        assert st.tool == name and w.tool_buttons[name].isChecked()
    # Einfügen ohne vorherige Auswahl, genau dort, wo geklickt wurde
    w.set_tool('addpt')
    T.click(cv, 55, 60)
    l = a['ch'][0]
    assert len(l['pts']) == 3 and T.close(l['pts'][1]['x'], 15, 0.2) and T.close(l['pts'][1]['y'], 0, 1e-6), l['pts']
    assert st.sel['child'] == {'item': 'A', 'id': 'l'} and st.sel['anchors'] == [1]
    # zweiter Klick auf denselben Punkt fügt nichts hinzu; Ziehen verschiebt ihn; Einfügen mit Weiterziehen
    T.click(cv, 55, 60)
    assert len(l['pts']) == 3
    T.drag(cv, (55, 60), (55, 70), T.ALT)
    assert len(l['pts']) == 3 and T.close(l['pts'][1]['y'], 10, 0.3), l['pts']
    T.drag(cv, (85, 63.33), (90, 80), T.ALT)
    assert len(l['pts']) == 4 and T.close(l['pts'][2]['y'], 20, 0.3) and T.close(l['pts'][2]['x'], 50, 0.3), l['pts']
    cv.undo()
    T.pump()
    l = st.page()['objs'][0]['ch'][0]
    assert len(l['pts']) == 3, 'Einfügen und Ziehen sind ein Schritt'
    # Entf löscht nur den Punkt, nicht die Linie; Pfeiltasten schieben nur den Punkt
    T.click(cv, 55, 70)
    x0 = [q['x'] for q in l['pts']]
    T.key(w, K.Key_Right, T.SHIFT)
    assert [round(q['x'] - x, 6) for q, x in zip(l['pts'], x0)] == [0, 1, 0]
    T.key(w, K.Key_Delete)
    assert [(q['x'], q['y']) for q in l['pts']] == [(0, 0), (60, 0)] and len(st.page()['objs']) == 2
    # Kurve: Form bleibt beim Einfügen, Löschen stellt sie wieder her
    c = st.page()['objs'][1]['ch'][0]
    m = G.bez(G.segments(c)[0], 0.4)
    before = sample(c)
    T.click(cv, 40 + m['x'], 120 + m['y'])
    assert len(c['pts']) == 3
    assert all(G.nearest(c, q)['dist'] < 0.02 for q in before)
    q = c['pts'][1]
    w.set_tool('delpt')
    assert st.sel['child'] == {'item': 'B', 'id': 'c'}, 'Linie bleibt beim Werkzeugwechsel gewählt'
    cv.grab().save(os.path.join(T.OUT, 'delpt.png'))
    T.click(cv, 40 + q['x'], 120 + q['y'])
    assert len(c['pts']) == 2
    T.same(c['pts'], CURVE)
    # daneben auf die Linie: nichts gelöscht; ins Leere: Auswahl aufgehoben
    T.click(cv, 70, 60)
    assert len(st.page()['objs'][0]['ch'][0]['pts']) == 2 and st.sel['ids'] == ['A']
    T.click(cv, 180, 250)
    assert not st.sel['ids'] and not st.sel['child']
    # letzter Zwischenschritt: Linie mit zwei Punkten verschwindet und kommt mit Rückgängig wieder
    T.click(cv, 40, 60)
    assert [o['id'] for o in st.page()['objs']] == ['B']
    cv.undo()
    T.pump()
    assert [o['id'] for o in st.page()['objs']] == ['A', 'B']
    print('ok tools')


def test_vessel(w):
    st, cv = w.state, w.canvas
    prof = path([pt(0, 0), pt(6, 0), pt(9, 30), pt(20, 60), pt(14, 60), pt(3, 30)], True, 'pr', fill='#8c8c8c')
    it = item('V', 30, 60, [prof], '1:1', dia=12)
    st.page()['objs'] = [it]
    st.sel = {'ids': ['V'], 'child': None, 'anchors': [], 'seg': None}
    M.build_vessel(st, it)
    cv.commit()
    T.pump()
    prof = M.child_by_id(it, it['vprof'])
    gen = [c for c in it['ch'] if c.get('gen') and len(c['pts']) > 2]
    assert gen
    n, g0 = len(prof['pts']), json.dumps([c['pts'] for c in it['ch'] if c.get('gen')])
    # Klick auf die Gegenseite: nichts eingefügt, Profil gewählt
    w.set_tool('addpt')
    s = G.segments(gen[0])
    q = M.to_page(it, G.bez(s[len(s) // 2], 0.5))
    hv = M.pt_hit(st, q, cv.px(), False)
    assert hv['kind'] == 'gen' and hv['ch'] is prof, hv['kind']
    T.click(cv, q['x'], q['y'])
    assert len(prof['pts']) == n and st.sel['child']['id'] == prof['id']
    # Punkt im Profil löschen: Gegenseite folgt
    w.set_tool('delpt')
    P = M.to_page(it, prof['pts'][0])
    T.click(cv, P['x'], P['y'])
    assert len(prof['pts']) == n - 1
    assert json.dumps([c['pts'] for c in it['ch'] if c.get('gen')]) != g0
    print('ok vessel')


def main():
    test_model()
    test_parity()
    w = T.make_window(M.AppState())
    try:
        assert w.minimumSizeHint().height() < 700, w.minimumSizeHint()
        test_tools(w)
        test_vessel(w)
    finally:
        T.end_window(w)
    print('test_punkte: ALLE TESTS BESTANDEN')


if __name__ == '__main__':
    main()
