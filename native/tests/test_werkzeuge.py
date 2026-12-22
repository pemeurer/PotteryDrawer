"""Tests für die Werkzeuge Verschieben (W), Drehen (D), Skalieren (K):  python native/tests/test_werkzeuge.py
(a) Parität von rotateChild/scaleChild mit js/app.js (node); (b) Ziehen und Klicken auf der Zeichenfläche: Objekte,
gewähltes Bild, Bezugspunkt, Ecken, leere Tafel; (c) gedrehtes Gefäß bleibt gedreht; (d) Rückgängig."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_transform as T  # noqa: E402
import jsharness as JH  # noqa: E402
from scherben import model as M, render as R  # noqa: E402
from PySide6.QtCore import QSettings, Qt  # noqa: E402

K = Qt.Key


def test_parity():
    it = {'x': 40, 'y': 50, 'scale': '1:3'}
    path = T.path_item(0, 0)['ch'][0]
    img = {'t': 'img', 'x': 4, 'y': 6, 'w': 30, 'h': 18, 'rot': 170}
    pv = {'x': 47, 'y': 61}
    if not JH.node():
        print('WARN: node fehlt – Parität übersprungen')
        return
    src = JH.app_src()
    funcs = ['num', 'r3', 'parseScale', 'isc', 'toPage', 'toLocal', 'normDeg', 'rotateChild', 'scaleChild']
    script = ("const fs = require('fs'); const G = require(" + json.dumps(JH.GEOM_JS) + ").G; var S = { doc: null };\n" + JH.prelude(src) +
              '\n'.join(JH.extract_js(src, n) for n in funcs) + """
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), copy = function (c) { return JSON.parse(JSON.stringify(c)); };
process.stdout.write(JSON.stringify(inp.ch.map(function (c) {
  var a = copy(c), b = copy(c); rotateChild(inp.it, a, 25, inp.pv); scaleChild(inp.it, b, 1.4, inp.pv); return [a, b];
})));
""")
    res = JH.run(script, {'ch': [path, img], 'it': it, 'pv': pv})
    for c, (ja, jb) in zip((path, img), res):
        a, b = M.clone(c), M.clone(c)
        M.rotate_child(it, a, 25, pv)
        M.scale_child(it, b, 1.4, pv)
        T.same(ja, a)
        T.same(jb, b)
    print('ok parity rotateChild/scaleChild')


def test_tools(w):
    st, cv = w.state, w.canvas
    a, b = T.path_item(40, 60, no='1'), T.path_item(120, 160, no='2')
    st.page()['objs'] = [a, b]
    st.sel = M.empty_sel()
    cv.commit()
    T.pump()

    # Tasten und Knöpfe
    for k, name in ((K.Key_W, 'move'), (K.Key_D, 'rotate'), (K.Key_K, 'scale')):
        T.key(w, k)
        assert st.tool == name and w.tool_buttons[name].isChecked(), (st.tool, name)
    # leere Tafelfläche ohne Auswahl: nichts passiert
    T.drag(cv, (180, 250), (150, 230))
    assert not st.sel['ids'] and a['x'] == 40 and b['x'] == 120

    # Verschieben: Objekt greifen wählt und verschiebt; danach im Leeren ziehen verschiebt die Auswahl
    w.set_tool('move')
    T.drag(cv, (42, 62), (52, 72), T.ALT)
    assert st.sel['ids'] == [a['id']] and T.close(a['x'], 50, 1e-6) and T.close(a['y'], 70, 1e-6), (a['x'], a['y'])
    T.drag(cv, (180, 240), (185, 238), T.ALT)
    assert T.close(a['x'], 55, 1e-6) and T.close(a['y'], 68, 1e-6) and b['x'] == 120
    T.click(cv, 122, 162, T.SHIFT)
    assert st.sel['ids'] == [a['id'], b['id']]
    T.drag(cv, (180, 240), (190, 240), T.ALT)
    assert T.close(a['x'], 65, 1e-6) and T.close(b['x'], 130, 1e-6)
    cv.undo()
    T.pump()
    a, b = st.page()['objs']
    assert T.close(a['x'], 55, 1e-6) and T.close(b['x'], 120, 1e-6)

    # Drehen: irgendwo ziehen, um den Bezugspunkt; Klick wählt ein anderes Objekt
    w.set_tool('rotate')
    st.sel = {'ids': [a['id']], 'child': None, 'anchors': [], 'seg': None}
    pv = M.ref_point(M.sel_bbox(st), None, st)
    r = 30
    T.drag(cv, (pv['x'] + r, pv['y']), (pv['x'] + r * math.cos(math.radians(88)), pv['y'] + r * math.sin(math.radians(88))), T.SHIFT)
    assert a['rot'] == 90, a.get('rot')
    q = M.ref_point(M.sel_bbox(st), None, st)
    assert T.close(q['x'], pv['x'], 0.3) and T.close(q['y'], pv['y'], 0.3), (q, pv)
    T.click(cv, 122, 162)
    assert st.sel['ids'] == [b['id']] and not b.get('rot') and st.tool == 'rotate'

    # Skalieren: weg vom Bezugspunkt = größer, darauf zu = kleiner; Ecke: Gegenecke fest
    w.set_tool('scale')
    pv = M.ref_point(M.sel_bbox(st), None, st)
    s0 = M.isc(b)
    T.drag(cv, (pv['x'] + 30, pv['y']), (pv['x'] + 45, pv['y']), T.ALT)
    assert T.close(M.isc(b) / s0, 1.5, 0.01), M.isc(b) / s0
    T.drag(cv, (pv['x'] + 30, pv['y']), (pv['x'] + 20, pv['y']), T.ALT)
    assert T.close(M.isc(b) / s0, 1.0, 0.01), M.isc(b) / s0
    bb, pd = M.sel_bbox(st), 1.5 * cv.px()
    T.drag(cv, (bb['x1'] + pd, bb['y1'] + pd), (bb['x1'] + (bb['x1'] - bb['x0']), bb['y1'] + (bb['y1'] - bb['y0'])), T.ALT)
    b2 = M.sel_bbox(st)
    assert T.close(b2['x0'], bb['x0'], 0.2) and T.close(b2['y0'], bb['y0'], 0.2) and M.isc(b) > 1.8 * s0, (bb, b2)
    assert 'xf_section' in w.panel.fields          # Zahlenfelder auch bei diesen Werkzeugen
    print('ok tools on objects')


def test_child(w):
    st, cv = w.state, w.canvas
    it = T.path_item(60, 80, no='3')
    im = {'id': 'im', 't': 'img', 'asset': 'none', 'x': 0, 'y': 40, 'w': 60, 'h': 30, 'rot': 0, 'opacity': 1, 'role': 'foto'}
    it['ch'].append(im)
    st.page()['objs'] = [it]
    st.sel = {'ids': [it['id']], 'child': {'item': it['id'], 'id': 'im'}, 'anchors': [], 'seg': None}
    M.set_tool(st, 'direct')
    cv.commit()
    pts = M.clone(it['ch'][0]['pts'])
    w.set_tool('rotate')
    assert st.sel_child() and st.sel_child()['ch'] is im          # Bild bleibt gewählt
    pv = M.xf_target(st)['pv']
    T.drag(cv, (pv['x'] + 25, pv['y']), (pv['x'], pv['y'] + 25), T.SHIFT)
    assert im['rot'] == 90 and it['ch'][0]['pts'] == pts and not it.get('rot')
    w.set_tool('scale')
    T.drag(cv, (pv['x'] + 25, pv['y']), (pv['x'] + 50, pv['y']))
    assert T.close(im['w'], 120, 0.5) and T.close(im['x'] + im['w'] / 2, 30, 1e-6), im
    w.set_tool('move')
    T.drag(cv, (pv['x'], pv['y']), (pv['x'] + 6, pv['y']), T.ALT)
    assert T.close(im['x'] + im['w'] / 2, 48, 1e-6) and it['x'] == 60, im
    T.key(w, K.Key_Right, T.SHIFT)
    assert T.close(im['x'] + im['w'] / 2, 51, 1e-6) and it['x'] == 60
    w.set_tool('pen')
    assert not st.sel_child()
    print('ok tools on a selected image')


def test_vessel(w):
    st, cv = w.state, w.canvas
    it = {'id': 'V', 'type': 'item', 'x': 60, 'y': 80, 'scale': '1:3', 'no': '9', 'showScale': 'auto', 'dia': 12, 'ch': [
        {'id': 'p', 't': 'path', 'closed': True, 'stroke': M.INK, 'width': 0.5, 'fill': '#000000', 'dash': 'solid',
         'pts': [T.P(0, 0), T.P(6, 0), T.P(20, 50), T.P(80, 60), T.P(80, 66), T.P(12, 60)]}]}
    st.page()['objs'] = [it]
    st.sel = {'ids': ['V'], 'child': None, 'anchors': [], 'seg': None}
    M.set_tool(st, 'select')
    M.vessel_core(st, it, it['ch'][0])
    cv.commit()
    prof = M.child_by_id(it, 'p')
    assert prof.get('clipX'), 'Boden ragt über die Achse'
    before = R.path_markup(prof, 1)
    M.rotate_sel(st, 40)
    cv.commit()
    assert it['rot'] == 40 and it['mirrorLive'] is False and prof['clipX']['rot'] == 40
    pts = M.clone(it['ch'])
    cv.commit()
    assert it['ch'] == pts                         # kein Rückbau in die Senkrechte
    assert 'rotate(40 ' in R.path_markup(prof, 1)
    M.rotate_sel(st, -40, M.ref_point(M.sel_bbox(st), None, st))
    assert 'rotate' not in R.path_markup(prof, 1) and before.count('<rect') == 1
    print('ok rotated vessel keeps its shape')
    M.rotate_sel(st, 90)
    assert M.dia_handle(it) is None                # kein Ø-Griff am gedrehten Gefäß
    gen = next(x for x in it['ch'] if x.get('gen'))
    w.set_tool('move')
    w.panel.select_layer(gen, it)
    assert st.tool == 'direct'                     # erzeugte Linie: nicht mit den Werkzeugen
    st.tool = 'move'
    g0, x0 = M.clone(gen), it['x']
    T.key(w, K.Key_Right, T.SHIFT)
    assert gen == g0 and T.close(it['x'], x0 + 1)


def test_picking(w):
    st, cv = w.state, w.canvas
    scan = {'id': 'S', 'type': 'item', 'x': 20, 'y': 30, 'scale': '1:3', 'no': '', 'showScale': 'auto', 'ch': [
        {'id': 'si', 't': 'img', 'asset': 'none', 'x': 0, 'y': 0, 'w': 300, 'h': 300, 'rot': 0, 'opacity': 1, 'role': 'vorlage'}]}
    a = T.path_item(40, 60, no='1')
    st.page()['objs'] = [scan, a]
    st.sel = {'ids': ['S'], 'child': None, 'anchors': [], 'seg': None}
    cv.commit()
    w.set_tool('move')
    T.drag(cv, (43, 63), (53, 63), T.ALT)
    assert T.close(a['x'], 50) and scan['x'] == 20 and st.sel['ids'] == [a['id']]
    for tool in ('move', 'rotate', 'scale'):
        for mod in (T.SHIFT, T.CTRL):
            st.sel = M.empty_sel()
            w.set_tool(tool)
            T.click(cv, 53, 63, mod)
            assert st.sel['ids'] == [a['id']], (tool, mod)
            T.click(cv, 53, 63, mod)
            assert st.sel['ids'] == [], (tool, mod)
    print('ok picking')


def main():
    test_parity()
    QSettings().setValue('refPt', 4)
    w = T.make_window(M.AppState())
    try:
        assert w.minimumSizeHint().height() < 700, w.minimumSizeHint()
        test_tools(w)
        test_child(w)
        test_vessel(w)
        test_picking(w)
    finally:
        T.end_window(w)
    print('test_werkzeuge: ALLE TESTS BESTANDEN')


if __name__ == '__main__':
    main()
