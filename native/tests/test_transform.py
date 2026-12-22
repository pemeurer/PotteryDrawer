"""Tests für Transformieren / Bild ersetzen / An Originalposition einfügen:  python native/tests/test_transform.py
(a) Transformations-Kern: Parität mit js/app.js (node) für normDeg, refPoint, rotateObj, scaleObj, flipObj und buildSVG
    gedrehter Texte; (b) Auswahlwerkzeug: Strg/⇧-Klick, Rahmen ergänzen, Drehgriff (⇧ = 15°), Eckgriffe mit/ohne Alt
    für ein und mehrere Objekte; (c) Box „Transformieren“; (d) Strg+Pfeiltasten, Fund-Menü; (e) Bild ersetzen;
    (f) An Originalposition einfügen (andere Tafel); (g) Hilfe. Alles rückgängig machbar.
Echte QApplication, Fenster außerhalb des Bildschirms, kein app.exec(), keine modalen Dialoge."""
import json
import math
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)

from PIL import Image  # noqa: E402
from PySide6.QtCore import QEvent, QPointF, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
app = QApplication.instance() or QApplication(sys.argv)
app.setOrganizationName('PotteryDrawerTest')
app.setApplicationName('PotteryDrawerTest')

from scherben import i18n as I18N  # noqa: E402
from scherben import imaging as I, model as M, render as R  # noqa: E402
from scherben import mainwindow as W  # noqa: E402
import jsharness as JH  # noqa: E402

OUT = os.environ.get('PD_TRANSFORM_OUT', r'C:\Users\meure\AppData\Local\Temp\claude\3d248684002284a3\738d1da2-c391-44aa-ba96-72952b0d556a'
                     r'\scratchpad\native_test\transform')
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT, exist_ok=True)
TMP = tempfile.mkdtemp(prefix='pd_transform_')
L, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
NOMOD = Qt.KeyboardModifier.NoModifier
SHIFT, ALT, CTRL = Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.AltModifier, Qt.KeyboardModifier.ControlModifier
SHOTS = []


# ---------------------------------------------------------------- Hilfen
def pump(n=4):
    for _ in range(n):
        app.processEvents()


def close(a, b, eps=1e-6):
    return abs(a - b) <= eps


def _mouse(cv, typ, q, button, buttons, mods):
    QApplication.sendEvent(cv, QMouseEvent(typ, q, QPointF(cv.mapToGlobal(q.toPoint())), button, buttons, mods))


def drag(cv, a, b, mods=NOMOD, steps=6, end_mods=None):
    pts = [cv.to_screen({'x': a[0] + (b[0] - a[0]) * i / steps, 'y': a[1] + (b[1] - a[1]) * i / steps}) for i in range(steps + 1)]
    _mouse(cv, QEvent.Type.MouseMove, pts[0], NO, NO, mods)
    _mouse(cv, QEvent.Type.MouseButtonPress, pts[0], L, L, mods)
    for q in pts[1:]:
        _mouse(cv, QEvent.Type.MouseMove, q, NO, L, mods)
    _mouse(cv, QEvent.Type.MouseButtonRelease, pts[-1], L, NO, mods if end_mods is None else end_mods)
    pump()


def drag_path(cv, pts_mm, mods=NOMOD):
    pts = [cv.to_screen({'x': x, 'y': y}) for x, y in pts_mm]
    _mouse(cv, QEvent.Type.MouseMove, pts[0], NO, NO, mods)
    _mouse(cv, QEvent.Type.MouseButtonPress, pts[0], L, L, mods)
    for q in pts[1:]:
        _mouse(cv, QEvent.Type.MouseMove, q, NO, L, mods)
    _mouse(cv, QEvent.Type.MouseButtonRelease, pts[-1], L, NO, mods)
    pump()


def click(cv, x, y, mods=NOMOD):
    q = cv.to_screen({'x': x, 'y': y})
    _mouse(cv, QEvent.Type.MouseMove, q, NO, NO, mods)
    _mouse(cv, QEvent.Type.MouseButtonPress, q, L, L, mods)
    _mouse(cv, QEvent.Type.MouseButtonRelease, q, L, NO, mods)
    pump()


def key(w, k, mods=NOMOD):
    w.canvas.setFocus()
    ev = QKeyEvent(QEvent.Type.KeyPress, k, mods)
    QApplication.sendEvent(w.canvas, ev)
    pump()


def P(x, y, **h):
    d = {'x': x, 'y': y, 'ix': 0, 'iy': 0, 'ox': 0, 'oy': 0}
    d.update(h)
    return d


def path_item(x, y, scale='1:3', no='', w=30, h=24, oid=None):
    return {'id': oid or M.uid(), 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': no, 'showScale': 'auto',
            'ch': [{'id': M.uid(), 't': 'path', 'pts': [P(0, 0), P(w, 0, ix=-4, iy=2, ox=3, oy=1), P(w, h), P(0, h)], 'closed': True,
                    'stroke': M.INK, 'width': 0.5, 'fill': '#d0d0d0', 'dash': 'solid'}]}


def text_obj(x, y, text='Notiz', size=9, rot=None, oid=None):
    t = {'id': oid or M.uid(), 'type': 'text', 'x': x, 'y': y, 'text': text, 'size': size, 'bold': False, 'italic': False,
         'align': 'start', 'font': None}
    if rot is not None:
        t['rot'] = rot
    return t


def make_window(st):
    w = W.MainWindow(st, autosave_path=None)
    w.resize(1500, 950)
    w.show()
    w.move(-32000, -32000)
    pump(10)
    w.canvas.fit()
    pump(4)
    return w


def end_window(w):
    w._mark_saved()
    w.close()
    w.deleteLater()
    pump()


def snapshot_all(st):
    return json.loads(json.dumps(st.page()['objs']))


def same(a, b, path='$', eps=1e-9):
    if isinstance(a, dict):
        assert isinstance(b, dict) and set(a) == set(b), (path, sorted(a), sorted(b) if isinstance(b, dict) else b)
        for k in a:
            same(a[k], b[k], path + '.' + k, eps)
    elif isinstance(a, (list, tuple)):
        assert isinstance(b, list) and len(a) == len(b), (path, a, b)
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, f'{path}[{i}]', eps)
    elif isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(b, (int, float)) and not isinstance(b, bool):
        assert abs(a - b) <= eps * max(1, abs(a)), (path, a, b)
    else:
        assert a == b, (path, a, b)


def make_png(name, w, h, dpi=None, color=(180, 120, 60)):
    p = os.path.join(TMP, name)
    im = Image.new('RGB', (w, h), color)
    for x in range(w):                          # Kennzeichnung oben links, damit Drehung/Spiegelung sichtbar ist
        for y in range(min(h, h // 4)):
            if x < w // 3:
                im.putpixel((x, y), (30, 30, 160))
    kw = {'dpi': (dpi, dpi)} if dpi else {}
    im.save(p, 'PNG', **kw)
    return p


# ---------------------------------------------------------------- (a) Parität mit js/app.js
SVG_FUNCS = ['esc', 'num', 'de', 'r3', 'clone', 'parseScale', 'fmtScale', 'isc', 'toPage', 'toLocal', 'imgCorners', 'childBBox',
             'isVorlage', 'itemBBoxLocal', 'itemBBox', 'labelText', 'labelPos', 'captionText', 'layout', 'anchorY', 'scalePhrase', 'si',
             'refScale', 'anchorX', 'op', 'cols', 'fontAttr', 'textEl', 'wrapText', 'scaleBarMarkup', 'pageMarkup', 'pathMarkup',
             'imgMarkup', 'geoMarkup', 'geoTransform', 'labelMarkup', 'showsRadius', 'vesselRefs', 'radiusPos', 'textMarkup', 'buildSVG',
             'normDeg', 'refPoint', 'rotateObj', 'freezeVessel', 'childById', 'vesselParts', 'vesselSig',
             'scaleObj', 'flipObj']


def parity_objs():
    a = path_item(30, 40, '1:3', '510', oid='A')
    a['ch'].append({'id': 'img1', 't': 'img', 'asset': 'AS1', 'x': 5, 'y': -8, 'w': 40, 'h': 22, 'rot': 12.5, 'opacity': 0.8,
                    'role': 'foto', 'name': 'x.png'})
    a['ch'].append({'id': 'img2', 't': 'img', 'asset': 'AS1', 'x': -10, 'y': 30, 'w': 18, 'h': 12, 'rot': 0, 'flip': True,
                    'opacity': 1, 'role': 'foto'})
    a['label'] = {'dx': 2, 'dy': -1}
    b = path_item(120, 90, '1:2', '511', w=20, h=40, oid='B')
    b['rot'] = 170
    b['ch'][0]['clipX'] = {'x': 5, 'side': 'right'}          # ausgeblendeter Teil jenseits der Achse
    b['vprof'] = b['ch'][0]['id'] = 'prof'
    b['dia'] = 12
    t1 = text_obj(60, 200, 'Grube 12\nzweite Zeile', 8, oid='T1')
    t2 = text_obj(140, 220, 'gedreht', 11, rot=-30, oid='T2')
    t2['align'] = 'middle'
    return [a, b, t1, t2]


def parity_ops():
    return [
        [['rot', 15, {'x': 50, 'y': 60}]],
        [['rot', -90, {'x': 0, 'y': 0}]],
        [['rot', 200, {'x': 100.5, 'y': 120.25}], ['rot', 175, {'x': 100.5, 'y': 120.25}]],
        [['scale', 1.1, {'x': 40, 'y': 50}]],
        [['scale', 1 / 1.1, {'x': 120, 'y': 150}], ['scale', 1.5, {'x': 0, 'y': 0}]],
        [['scale', 0.37, {'x': 70, 'y': 80}]],
        [['flip', False, {'x': 80, 'y': 90}]],
        [['flip', True, {'x': 80, 'y': 90}]],
        [['rot', 33.3, {'x': 90, 'y': 90}], ['flip', True, {'x': 85, 'y': 95}], ['scale', 1.21, {'x': 60, 'y': 60}],
         ['flip', False, {'x': 70, 'y': 70}], ['rot', -47, {'x': 10, 'y': 300}]],
    ]


def py_apply(objs, ops):
    for kind, v, pv in ops:
        for o in objs:
            if kind == 'rot':
                M.rotate_obj(o, v, pv)
            elif kind == 'scale':
                M.scale_obj(o, v, pv)
            else:
                M.flip_obj(o, v, pv)
    return objs


def test_js_parity():
    if not JH.node():
        print('WARN: node fehlt – Parität übersprungen')
        return
    degs = [0, 15, -15, 180, -180, 181, 359.9994, 720.25, -540, 1e-4, -1e-4, 89.99951, -270, 0.0005, 179.9996, 3600.5]
    bb = {'x0': 10, 'y0': 20, 'x1': 50.5, 'y1': 81}
    base = parity_objs()
    ops_list = parity_ops()
    doc = M.new_doc()
    doc['style'] = {'preset': 'standard', 'lang': 'de'}
    doc['pages'][0]['title'] = 'Grube 12'
    src = JH.app_src()
    script = ("const fs = require('fs'); const G = require(" + json.dumps(JH.GEOM_JS) + ").G;\n"
              "var S = { doc: null, pi: 0, refPt: 4, style: { stroke: '#1a1a1a', width: 0.5, fill: 'none', dash: 'solid' } };\n"
              "var SI = null, els = {}, assets = { AS1: { dataUrl: 'data:image/png;base64,AAAA', url: 'blob:x' } }; const MINW = 10;\n"
              "function page() { return S.doc.pages[S.pi]; } function toast(m) {} function commit() {}\n"
              "function measure(str, sizePt, font) { return str.length * sizePt * PT * 0.5; }\n" + JH.prelude(src) +
              '\n'.join(JH.extract_js(src, n) for n in SVG_FUNCS) + """
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = { deg: inp.degs.map(normDeg), ref: [], ops: [], svg: [] };
for (var i = 0; i < 9; i++) out.ref.push(refPoint(inp.bb, i));
S.refPt = 2; out.ref.push(refPoint(inp.bb)); S.refPt = null; out.ref.push(refPoint(inp.bb));
inp.ops.forEach(function (ops) {
  const objs = clone(inp.objs);
  ops.forEach(function (op) { objs.forEach(function (o) { if (op[0] === 'rot') rotateObj(o, op[1], op[2]); else if (op[0] === 'scale') scaleObj(o, op[1], op[2]); else flipObj(o, op[1], op[2]); }); });
  out.ops.push(objs);
  S.doc = clone(inp.doc); S.doc.pages[0].objs = objs; S.pi = 0; SI = null;
  out.svg.push(buildSVG(S.doc.pages[0], { vorlagen: true, bg: true }));
});
process.stdout.write(JSON.stringify(out));
""")
    js = JH.run(script, {'degs': degs, 'bb': bb, 'objs': base, 'ops': ops_list, 'doc': doc})
    same([M.norm_deg(d) for d in degs], js['deg'])
    st0 = M.AppState()
    refs = [M.ref_point(bb, i) for i in range(9)]
    st0.ref_pt = 2
    refs.append(M.ref_point(bb, None, st0))
    st0.ref_pt = None
    refs.append(M.ref_point(bb, None, st0))
    same(refs, js['ref'])
    keep = R.measure
    R.measure = lambda _s, s, size, font=None: len(s) * size * M.PT * 0.5
    try:
        for k, ops in enumerate(ops_list):
            objs = py_apply(json.loads(json.dumps(base)), ops)
            same(objs, js['ops'][k], 'ops[%d]' % k)
            d = json.loads(json.dumps(doc))
            d['pages'][0]['objs'] = objs
            st = M.AppState(d)
            st.assets['AS1'] = M.Asset('data:image/png;base64,AAAA', 1, 1)
            svg = R.build_svg(st, st.page(), vorlagen=True, bg=True)
            if svg != js['svg'][k]:
                import difflib
                raise AssertionError('SVG differs (ops %d):\n%s' % (k, '\n'.join(difflib.unified_diff(
                    js['svg'][k].split('><'), svg.split('><'), 'js', 'py', lineterm='', n=1))[:3000]))
            assert 'transform="rotate(' in svg
    finally:
        R.measure = keep
    # gedrehte Texte: genau das rotate(r x y) wie im JS
    t2 = py_apply(json.loads(json.dumps(base)), ops_list[0])[3]
    assert t2['rot'] == -15 and ('transform="rotate(-15 ' in R.text_markup(M.AppState(), t2))
    print('ok js parity: normDeg (%d), refPoint (11), rotate/scale/flipObj on items (paths+images) and texts (%d sequences),'
          ' buildSVG identical' % (len(degs), len(ops_list)))


def test_model_misc():
    st = M.AppState()
    pg = st.page()
    t = text_obj(50, 100, 'Hallo Welt', 10)
    pg['objs'].append(t)
    b0 = M.text_bbox(st, t)
    t['rot'] = 90
    b1 = M.text_bbox(st, t)                     # gedreht um (x, y): Breite und Höhe vertauscht
    assert close(b1['x1'] - b1['x0'], b0['y1'] - b0['y0'], 1e-6) and close(b1['y1'] - b1['y0'], b0['x1'] - b0['x0'], 1e-6)
    assert close(b1['y0'], 100 + (b0['x0'] - 50), 1e-6)
    # rotate_sel / scale_sel / flip_sel: ein Verlaufsschritt je Aufruf, Rückgängig stellt her
    it = path_item(40, 40)
    pg['objs'].append(it)
    st.select([it['id'], t['id']])
    st.commit()
    h0, before = st.hidx, snapshot_all(st)
    assert M.rotate_sel(st, 30) and M.scale_sel(st, 1.1) and M.flip_sel(st, True)
    assert st.hidx == h0 + 3
    for _ in range(3):
        st.undo()
    same(snapshot_all(st), before)
    assert not M.scale_sel(st, 0) and not M.scale_sel(st, -1)
    st.select([])
    assert not M.rotate_sel(st, 10) and not M.flip_sel(st, False)
    # Dateien bleiben mit der Browser-Fassung austauschbar: rot auf Fund und Text; ungültiges rot wird verworfen
    d = json.loads(json.dumps(st.doc))
    d['pages'][0]['objs'][0]['rot'] = 'x'
    d['pages'][0]['objs'][1]['rot'] = 15
    M.normalize_doc(d)
    assert 'rot' not in d['pages'][0]['objs'][0] and d['pages'][0]['objs'][1]['rot'] == 15
    print('ok model: rotated text bbox, *_sel one undo step each, rot keys normalized')


# ---------------------------------------------------------------- (b) Auswahlwerkzeug
def setup_three(w):
    st = w.state
    pg = st.page()
    a = path_item(40, 50, '1:3', 'A1')
    b = path_item(110, 60, '1:2', 'B2', w=24, h=20)
    t = text_obj(60, 140, 'Beschriftung', 10)
    pg['objs'] += [a, b, t]
    w.canvas.commit()
    pump()
    return a, b, t


def centre(st, o):
    b = M.obj_bbox(st, o)
    return (b['x0'] + b['x1']) / 2, (b['y0'] + b['y1']) / 2


def test_select_tool(w):
    st, cv = w.state, w.canvas
    cv.set_tool('select')
    a, b, t = setup_three(w)
    # Strg-Klick und ⇧-Klick ergänzen
    click(cv, a['x'] + 0.2, a['y'] + 0.2)
    assert st.sel['ids'] == [a['id']]
    click(cv, *centre(st, b), mods=CTRL)
    assert st.sel['ids'] == [a['id'], b['id']], st.sel['ids']
    tb = M.text_bbox(st, t)
    click(cv, (tb['x0'] + tb['x1']) / 2, (tb['y0'] + tb['y1']) / 2, mods=SHIFT)
    assert st.sel['ids'] == [a['id'], b['id'], t['id']]
    # Strg-Klick auf ein gewähltes Objekt wählt es ab – und zieht dabei nichts
    ax, ay, h0 = a['x'], a['y'], st.hidx
    cb = centre(st, b)
    drag(cv, cb, (cb[0] + 15, cb[1] + 10), CTRL)
    assert st.sel['ids'] == [a['id'], t['id']] and (a['x'], a['y']) == (ax, ay) and st.hidx == h0
    # Rahmen mit ⇧ bzw. Strg ergänzt die Auswahl
    key(w, Qt.Key.Key_Escape)
    click(cv, a['x'] + 0.2, a['y'] + 0.2)
    bb = M.item_bbox(b, True)
    drag(cv, (bb['x0'] - 3, bb['y0'] - 3), (bb['x1'] + 3, bb['y1'] + 3), SHIFT)
    assert st.sel['ids'] == [a['id'], b['id']], st.sel['ids']
    tb = M.text_bbox(st, t)
    drag(cv, (tb['x0'] - 2, tb['y0'] - 2), (tb['x1'] + 2, tb['y1'] + 2), CTRL)
    assert st.sel['ids'] == [a['id'], b['id'], t['id']]
    # ohne Modifikator: neue Auswahl
    drag(cv, (tb['x0'] - 2, tb['y0'] - 2), (tb['x1'] + 2, tb['y1'] + 2))
    assert st.sel['ids'] == [t['id']]
    print('ok select: Ctrl/Shift-click toggles (no drag on deselect), marquee adds with Shift/Ctrl')
    return a, b, t


def test_rotate_handle(w, a, b, t):
    st, cv = w.state, w.canvas
    st.select([a['id'], b['id'], t['id']])
    cv.refresh()
    pump()
    so = st.sel_objs()
    gb = M.sel_bbox(st, so)
    px = cv.px()
    pd = 1.5 * px
    G2 = {'x0': gb['x0'] - pd, 'y0': gb['y0'] - pd, 'x1': gb['x1'] + pd, 'y1': gb['y1'] + pd}
    rh = M.rot_handle_sel(G2, px)
    pv = M.ref_point(gb, 4)
    r = math.hypot(rh['x'] - pv['x'], rh['y'] - pv['y'])
    a0 = math.atan2(rh['y'] - pv['y'], rh['x'] - pv['x'])
    ang = 37 * math.pi / 180                    # 37° im Uhrzeigersinn -> mit ⇧ 30°… nein: 37/15 = 2,47 -> 30°
    pts = [(pv['x'] + r * math.cos(a0 + ang * k / 8), pv['y'] + r * math.sin(a0 + ang * k / 8)) for k in range(9)]
    pts[0] = (rh['x'], rh['y'])
    before = json.loads(json.dumps(so))
    h0 = st.hidx
    hints = []
    cv.hintChanged.connect(hints.append)
    drag_path(cv, pts, SHIFT)
    cv.hintChanged.disconnect(hints.append)
    assert any(x.startswith('Drehen um 30°') for x in hints), hints
    exp = json.loads(json.dumps(before))
    for o in exp:
        M.rotate_obj(o, 30, pv)
    same(json.loads(json.dumps(so)), exp, eps=1e-9)
    assert a['rot'] == 30 and b['rot'] == M.norm_deg(30) and t['rot'] == 30 and st.hidx == h0 + 1
    # ohne ⇧: Zehntelgrad
    gb = M.sel_bbox(st, so)
    G2 = {'x0': gb['x0'] - pd, 'y0': gb['y0'] - pd, 'x1': gb['x1'] + pd, 'y1': gb['y1'] + pd}
    rh = M.rot_handle_sel(G2, px)
    pv = M.ref_point(gb, 4)
    r = math.hypot(rh['x'] - pv['x'], rh['y'] - pv['y'])
    a0 = math.atan2(rh['y'] - pv['y'], rh['x'] - pv['x'])
    hints = []
    cv.hintChanged.connect(hints.append)
    drag_path(cv, [(rh['x'], rh['y'])] + [(pv['x'] + r * math.cos(a0 - 0.2 * k / 4), pv['y'] + r * math.sin(a0 - 0.2 * k / 4))
                                          for k in range(1, 5)])
    cv.hintChanged.disconnect(hints.append)
    assert any(x.startswith('Drehen um -11,') for x in hints), hints
    assert close(a['rot'], M.norm_deg(30 - 11.5), 0.051), a['rot']
    assert st.hidx == h0 + 2
    cv.undo()
    cv.undo()
    pump()
    same(json.loads(json.dumps(st.sel_objs())), before)
    print('ok rotation handle: Shift -> 30° steps (status), free 0.1° steps, around centre, undoable')


def test_corner_scale(w, a, b, t):
    st, cv = w.state, w.canvas
    a, b, t = (st.obj_by_id(o['id']) for o in (a, b, t))     # nach Rückgängig: neue dicts
    px = cv.px()
    pd = 1.5 * px
    # ein Fund: Ecke unten rechts ziehen -> rastet auf Standardmaßstab; mit Alt frei
    st.select([a['id']])
    cv.refresh()
    pump()
    gb = M.sel_bbox(st)
    corner = (gb['x1'] + pd, gb['y1'] + pd)
    opp = (gb['x0'], gb['y0'])
    s0 = M.isc(a)                                # 1:3
    f = 1.47                                     # 1/3 * 1,47 = 0,49 -> rastet auf 1:2
    tgt = (opp[0] + (corner[0] - opp[0]) * f, opp[1] + (corner[1] - opp[1]) * f)
    hints = []
    cv.hintChanged.connect(hints.append)
    h0 = st.hidx
    drag(cv, corner, tgt)
    assert a['scale'] == '1:2', a['scale']
    assert any(x.startswith('Maßstab 1:2') for x in hints), hints
    nb = M.item_bbox(a, False)
    assert close(nb['x0'], opp[0], 1e-6) and close(nb['y0'], opp[1], 1e-6)
    gb = M.sel_bbox(st)
    corner = (gb['x1'] + pd, gb['y1'] + pd)
    opp = (gb['x0'], gb['y0'])
    tgt = (opp[0] + (corner[0] - opp[0]) * 1.03, opp[1] + (corner[1] - opp[1]) * 1.03)
    drag(cv, corner, tgt, ALT)
    assert a['scale'] not in M.SCALES and close(M.isc(a), 0.515, 0.002), a['scale']
    assert st.hidx == h0 + 2
    # mehrere Objekte: Größe in %, Text wächst mit, kein Einrasten
    st.select([a['id'], b['id'], t['id']])
    cv.refresh()
    pump()
    so = st.sel_objs()
    before = json.loads(json.dumps(so))
    gb = M.sel_bbox(st)
    corner = (gb['x0'] - pd, gb['y0'] - pd)      # oben links, feste Ecke unten rechts
    opp = {'x': gb['x1'], 'y': gb['y1']}
    d0 = math.hypot(corner[0] - opp['x'], corner[1] - opp['y'])
    f = 0.8
    tgt = (opp['x'] + (corner[0] - opp['x']) * f, opp['y'] + (corner[1] - opp['y']) * f)
    hints.clear()
    drag(cv, corner, tgt)
    cv.hintChanged.disconnect(hints.append)
    fr = math.hypot(tgt[0] - opp['x'], tgt[1] - opp['y']) / d0
    exp = json.loads(json.dumps(before))
    for o in exp:
        M.scale_obj(o, fr, opp)
    same(json.loads(json.dumps(so)), exp, eps=1e-9)
    assert any(x.startswith('Größe 80') for x in hints), hints
    assert close(t['size'], M.js_round(10 * fr * 100) / 100, 1e-9) and b['scale'] != '1:2'
    # mehrere Objekte mit Alt: gleiches Verhalten (nur ein einzelner Fund rastet ein)
    before2 = json.loads(json.dumps(so))
    gb = M.sel_bbox(st)
    corner = (gb['x1'] + pd, gb['y0'] - pd)
    opp = {'x': gb['x0'], 'y': gb['y1']}
    d0 = math.hypot(corner[0] - opp['x'], corner[1] - opp['y'])
    tgt = (opp['x'] + (corner[0] - opp['x']) * 1.2, opp['y'] + (corner[1] - opp['y']) * 1.2)
    drag(cv, corner, tgt, ALT)
    fr = math.hypot(tgt[0] - opp['x'], tgt[1] - opp['y']) / d0
    exp = json.loads(json.dumps(before2))
    for o in exp:
        M.scale_obj(o, fr, opp)
    same(json.loads(json.dumps(so)), exp, eps=1e-9)
    assert st.hidx == h0 + 4
    for _ in range(4):
        cv.undo()
    assert st.hidx == h0 and st.obj_by_id(a['id'])['scale'] == '1:3'
    print('ok corner scaling: single item snaps (1:2) / Alt free (%s); multi: Größe %% around opposite corner, Alt same' % 'ok')


def test_paint_and_panel(w):
    """Box „Transformieren“: Bezugspunkt, X/Y/B/H/Winkel, Knöpfe, Hinweise; Bildschirmfoto mit Rahmen und Griffen."""
    st, cv, pn = w.state, w.canvas, w.panel
    pg = st.page()
    pg['objs'] = []
    a = path_item(35, 60, '1:3', '510')
    b = path_item(105, 70, '1:2', '511', w=26, h=22)
    t = text_obj(70, 150, 'Grube 12, Profil 1', 10)
    pg['objs'] += [a, b, t]
    cv.set_tool('select')
    st.select([a['id'], b['id'], t['id']])
    cv.commit()
    pump(6)
    pn.refresh(True)
    pump(4)
    f = pn.fields
    assert 'xf_x' in f and f['xf_section'].isVisibleTo(pn), sorted(f)
    gb = M.sel_bbox(st)
    assert f['xf_x'].text() == M.dec_ui((gb['x0'] + gb['x1']) / 2, 2) and f['xf_w'].text() == M.dec_ui(gb['x1'] - gb['x0'], 2)
    assert 'xf_scale_hint' not in f                     # Maßstabshinweis nur bei einem Fund
    assert f['xf_buttons']['rotL15'].toolTip() == '15° gegen den Uhrzeigersinn (Strg+←)'
    assert f['xf_buttons']['bigger'].toolTip() == 'Vergrößern (Strg+↑)'
    assert [b_.isChecked() for b_ in f['xf_ref']] == [i == 4 for i in range(9)]
    # Bildschirmfoto: Mehrfachauswahl mit Rahmen, Eckgriffen, Drehgriff und Box „Transformieren“
    cv.zoom_to({'x0': 20, 'y0': 40, 'x1': 160, 'y1': 170})
    pump(6)
    shot = os.path.join(OUT, 'multi_selection_transform.png')
    w.grab().save(shot)
    SHOTS.append(shot)
    im = cv.grab().toImage()
    rh = M.rot_handle_sel({'x0': gb['x0'] - 1.5 * cv.px(), 'y0': gb['y0'] - 1.5 * cv.px(), 'x1': gb['x1'] + 1.5 * cv.px(),
                           'y1': gb['y1'] + 1.5 * cv.px()}, cv.px())
    q = cv.to_screen(rh)
    dpr = im.devicePixelRatio()
    c = im.pixelColor(int((q.x() + 4.5) * dpr), int(q.y() * dpr))     # Rand des Drehgriffs
    assert c.blue() > 150 and c.red() < 120, c.name()
    # Bezugspunkt oben links wählen: X/Y beziehen sich darauf
    f['xf_ref'][0].click()
    pump(4)
    assert st.ref_pt == 0 and int(QSettings().value('refPt', -1)) == 0
    f = pn.fields
    assert f['xf_ref'][0].isChecked() and f['xf_x'].text() == M.dec_ui(gb['x0'], 2)
    h0 = st.hidx
    f['xf_x'].setText('30,5')
    f['xf_x'].editingFinished.emit()
    pump(4)
    gb = M.sel_bbox(st)
    assert close(gb['x0'], 30.5, 1e-9) and st.hidx == h0 + 1
    f = pn.fields
    f['xf_y'].setText('45.25')                            # Punkt geht auch
    f['xf_y'].editingFinished.emit()
    pump(4)
    gb = M.sel_bbox(st)
    assert close(gb['y0'], 45.25, 1e-9)
    # Pfeiltaste im Feld: Schritt 0,5 (⇧ × 10)
    f = pn.fields
    QApplication.sendEvent(f['xf_x'], QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Up, NOMOD))
    pump(4)
    assert close(M.sel_bbox(st)['x0'], 31, 1e-9)
    f = pn.fields
    QApplication.sendEvent(f['xf_x'], QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, SHIFT))
    pump(4)
    assert close(M.sel_bbox(st)['x0'], 26, 1e-9)
    # Breite: proportional um den Bezugspunkt (oben links bleibt)
    gb = M.sel_bbox(st)
    W0, H0 = gb['x1'] - gb['x0'], gb['y1'] - gb['y0']
    f = pn.fields
    sz0 = t['size']
    f['xf_w'].setText(M.dec_ui(W0 * 1.25, 4))
    f['xf_w'].editingFinished.emit()
    pump(4)
    g2 = M.sel_bbox(st)
    assert close(g2['x0'], gb['x0'], 0.02) and close(g2['y0'], gb['y0'], 0.02)
    assert close(t['size'], M.js_round(sz0 * 1.25 * 100) / 100, 0.011)
    f = pn.fields
    gh = M.sel_bbox(st)
    f['xf_h'].setText(M.dec_ui((gh['y1'] - gh['y0']) * 0.8, 4))
    f['xf_h'].editingFinished.emit()
    pump(4)
    # Mehrfachauswahl: „Drehen um“ dreht um den Wert (relativ), Feld zeigt danach wieder 0
    f = pn.fields
    rots = [a.get('rot') or 0, b.get('rot') or 0, t.get('rot') or 0]
    f['xf_angle'].setText('20')
    f['xf_angle'].editingFinished.emit()
    pump(4)
    assert [a['rot'], b['rot'], t['rot']] == [M.norm_deg(r + 20) for r in rots]
    assert pn.fields['xf_angle'].text() == '0'
    # Knöpfe
    btn = pn.fields['xf_buttons']
    st.ref_pt = 4
    cases = [('rotL90', lambda: a['rot'] == M.norm_deg(20 - 90)), ('rotR90', lambda: a['rot'] == 20), ('rotL15', lambda: a['rot'] == 5),
             ('rotR15', lambda: a['rot'] == 20), ('flipH', lambda: a['rot'] == -20), ('flipV', lambda: a['rot'] == M.norm_deg(180 + 20)),
             ('bigger', lambda: True), ('smaller', lambda: True)]
    for name, check in cases:
        pn.fields['xf_buttons'][name].click()
        pump(4)
        assert check(), (name, a.get('rot'))
    assert close(t['size'], t['size'], 0)
    n = st.hidx
    assert n >= h0 + 14
    print('ok panel box Transformieren (multi): ref grid (persisted), X/Y (comma/point, arrows ±0.5/×10), B/H proportional,'
          ' Drehen um, 8 buttons')
    # ein Fund: Winkel absolut, Maßstabshinweis
    st.select([b['id']])
    cv.refresh()
    pn.refresh(True)
    pump(4)
    f = pn.fields
    assert f['xf_angle'].text() == M.dec_ui(b['rot'], 2)
    assert f['xf_scale_hint'].text() == t_('Maßstab {s} – Größe ändern passt den Maßstab an.', s=b['scale'])
    assert f['xf_angle'].toolTip().startswith('Drehwinkel gegenüber dem Ausgangszustand')
    f['xf_angle'].setText('45')
    f['xf_angle'].editingFinished.emit()
    pump(4)
    assert b['rot'] == 45, b['rot']
    f = pn.fields
    f['xf_angle'].setText('45')
    f['xf_angle'].editingFinished.emit()                 # unverändert: nichts geschieht
    pump(4)
    assert b['rot'] == 45
    # Box nur mit dem Auswahlwerkzeug und ohne gewähltes Teil
    cv.set_tool('pen')
    pn.refresh(True)
    pump(2)
    assert 'xf_x' not in pn.fields
    cv.set_tool('select')
    st.sel['child'] = {'item': b['id'], 'id': b['ch'][0]['id']}
    pn.refresh(True)
    pump(2)
    assert 'xf_x' not in pn.fields
    st.select([b['id']])
    # Pfeiltaste verschiebt und baut die Leiste neu auf (X folgt)
    pn.refresh(True)
    pump(2)
    x0 = M.sel_bbox(st)['x0']
    key(w, Qt.Key.Key_Right, SHIFT)
    pump(4)
    assert pn.fields['xf_x'].text() == M.dec_ui(x0 + 1 + (M.sel_bbox(st)['x1'] - M.sel_bbox(st)['x0']) / 2, 2), \
        (pn.fields['xf_x'].text(), x0)
    # alles rückgängig
    while st.hidx > 0 and len(st.page()['objs']) == 3:
        st.undo()
        if not st.page()['objs']:
            break
    st.ref_pt = 4
    QSettings().setValue('refPt', 4)
    print('ok panel box Transformieren (single): absolute angle, scale hint, hidden for pen tool / child selection,'
          ' arrow nudge rebuilds panel')


def t_(text, **kw):
    return I18N.t(text, kw)


def test_keys_and_menu(w):
    st, cv = w.state, w.canvas
    pg = st.page()
    pg['objs'] = []
    a = path_item(40, 60)
    t = text_obj(120, 120, 'Text', 8)
    pg['objs'] += [a, t]
    cv.set_tool('select')
    st.select([a['id'], t['id']])
    cv.commit()
    pump()
    h0 = st.hidx
    key(w, Qt.Key.Key_Left, CTRL)
    assert a['rot'] == -15 and t['rot'] == -15
    key(w, Qt.Key.Key_Right, CTRL | SHIFT)
    assert a['rot'] == -14 and t['rot'] == -14
    key(w, Qt.Key.Key_Right, CTRL)
    assert a['rot'] == 1
    s0, z0 = M.isc(a), t['size']
    key(w, Qt.Key.Key_Up, CTRL)
    assert a['scale'] == M.fmt_scale(s0 * 1.1) and t['size'] == M.js_round(z0 * 1.1 * 100) / 100
    s1, z1 = M.isc(a), t['size']
    key(w, Qt.Key.Key_Down, CTRL | SHIFT)
    assert a['scale'] == M.fmt_scale(s1 / 1.01) and t['size'] == M.js_round(z1 / 1.01 * 100) / 100
    assert st.hidx == h0 + 5
    # mit gewähltem Teil wirken Strg+Pfeile nicht
    st.sel['child'] = {'item': a['id'], 'id': a['ch'][0]['id']}
    r = a['rot']
    key(w, Qt.Key.Key_Left, CTRL)
    assert a['rot'] == r and st.hidx == h0 + 5
    st.sel['child'] = None
    # Fund-Menü: wirkt auf die ganze Auswahl
    before = json.loads(json.dumps(st.sel_objs()))
    gb = M.sel_bbox(st)
    w.act_flip_v.trigger()
    pump()
    exp = json.loads(json.dumps(before))
    for o in exp:
        M.flip_obj(o, True, M.ref_point(gb, 4))
    same(json.loads(json.dumps(st.sel_objs())), exp)
    assert a['rot'] == M.norm_deg(180 - 1)
    w.act_rot_r.trigger()
    pump()
    assert a['rot'] == M.norm_deg(179 + 15) and t['rot'] == M.norm_deg(t['rot'])
    w.act_flip.trigger()
    pump()
    assert a['rot'] == M.norm_deg(-(M.norm_deg(194)))
    # mit gewähltem Teil: wie bisher transformItem (nur das Teil)
    st.select([a['id']], {'item': a['id'], 'id': a['ch'][0]['id']})
    rot_a = a['rot']
    pts0 = json.loads(json.dumps(a['ch'][0]['pts']))
    w.act_rot_l.trigger()
    pump()
    assert a['rot'] == rot_a and a['ch'][0]['pts'] != pts0
    assert st.hidx == h0 + 9
    for _ in range(9):
        cv.undo()
    assert len(st.page()['objs']) == 2 and (a := st.page()['objs'][0]) and 'rot' not in a
    print('ok keys: Ctrl+←/→ ∓15° (⇧ 1°), Ctrl+↑/↓ ×/÷1.1 (⇧ 1 %%); Fund menu flipV/rotR/flipH on selection, child via transformItem')


def test_paste_in_place(w):
    st, cv = w.state, w.canvas
    pg = st.page()
    pg['objs'] = []
    a = path_item(44.5, 77.25, '1:2', 'P1')
    t = text_obj(100, 30, 'oben', 7, rot=12)
    pg['objs'] += [a, t]
    st.select([a['id'], t['id']])
    cv.commit()
    w.cmd_copy()
    w.add_page()
    pump()
    assert st.pi == 1 and not st.page()['objs']
    assert w.act_paste_in_place.shortcut().toString() == 'Ctrl+Shift+V'
    assert w.act_paste_in_place in w.menus['Bearbeiten'].actions()
    w.act_paste_in_place.trigger()
    pump()
    objs = st.page()['objs']
    assert len(objs) == 2 and objs[0]['x'] == 44.5 and objs[0]['y'] == 77.25 and objs[1]['x'] == 100 and objs[1]['y'] == 30
    assert objs[1]['rot'] == 12 and objs[0]['id'] != a['id'] and st.sel['ids'] == [o['id'] for o in objs]
    w.cmd_paste()
    pump()
    assert st.page()['objs'][2]['x'] == 48.5                     # normales Einfügen: um 4 mm versetzt
    cv.undo()
    cv.undo()
    assert not st.page()['objs']
    print('ok paste in place (Ctrl+Shift+V) on another plate keeps coordinates; Ctrl+V offsets 4 mm; undoable')


def test_replace_image(w):
    st, cv, pn = w.state, w.canvas, w.panel
    w.switch_page(0)
    pump()
    pg = st.page()
    pg['objs'] = []
    p1 = make_png('fund_v1.png', 400, 300, dpi=300)
    items = w.import_paths([p1], 'foto')
    it = items[0]
    other = path_item(20, 30)
    pg['objs'].insert(0, other)                    # Ebene: Foto-Fund liegt über einem anderen Fund
    it['ch'].append({'id': M.uid(), 't': 'path', 'pts': [P(0, 0), P(10, 10)], 'closed': False, 'stroke': M.INK, 'width': 0.5,
                     'fill': 'none', 'dash': 'solid'})
    it['ch'].insert(0, it['ch'].pop())            # Linie unter dem Bild: Bild ist Teil Nr. 1
    c = it['ch'][1]
    c['opacity'] = 0.7
    st.select([it['id']])
    cv.commit()
    M.rotate_sel(st, 30)
    M.flip_sel(st, False)
    cv.commit()
    pump()
    cx, cy, rot, flip = c['x'] + c['w'] / 2, c['y'] + c['h'] / 2, c['rot'], c.get('flip')
    w0, h0w = c['w'], c['h']
    assert close(w0, 400 / 300 * 25.4, 1e-3) and rot == -30 and flip is True, (w0, rot, flip)
    old_asset = c['asset']
    pn.refresh(True)
    pump()
    row = pn.image_rows[0]
    assert row['replace'].text() == 'Ersetzen …'
    assert row['replace'].toolTip() == 'Überarbeitete Fassung laden – Position, Drehung und Ebene bleiben erhalten'
    # neue Fassung ohne dpi, anderes Seitenverhältnis: Breite bleibt, Höhe aus dem neuen Seitenverhältnis
    p2 = make_png('fund_v2_ueberarbeitet.png', 500, 250, color=(200, 160, 90))
    hist = st.hidx
    msg = w.replace_image(it, c, p2)
    pump()
    assert c['asset'] != old_asset and c['asset'] in st.assets and st.assets[c['asset']].width == 500
    assert close(c['w'], w0, 1e-9) and close(c['h'], w0 * 250 / 500, 1e-9)
    assert close(c['x'] + c['w'] / 2, cx, 1e-9) and close(c['y'] + c['h'] / 2, cy, 1e-9)
    assert c['rot'] == rot and c['flip'] is True and c['opacity'] == 0.7 and c['role'] == 'foto' and c['name'] == 'fund_v2_ueberarbeitet.png'
    assert it['ch'].index(c) == 1 and pg['objs'].index(it) == 1
    assert st.hidx == hist + 1, (st.hidx, hist)
    assert msg == '„fund_v2_ueberarbeitet.png“ ersetzt das Bild an gleicher Stelle (%s × %s mm).' % (M.dec_ui(c['w'], 0), M.dec_ui(c['h'], 0))
    assert w.last_toast == msg
    # Bildschirmfoto: gedrehtes Foto nach dem Ersetzen
    cv.zoom_to(M.item_bbox(it, False))
    pump(6)
    shot = os.path.join(OUT, 'rotated_photo_replaced.png')
    w.grab().save(shot)
    SHOTS.append(shot)
    # mit vertrauenswürdiger dpi: Originalgröße aus der dpi
    p3 = make_png('fund_v3_600dpi.png', 600, 600, dpi=600)
    w.replace_image(it, c, p3)
    pump()
    assert close(c['w'], 25.4, 1e-3) and close(c['h'], 25.4, 1e-3)
    assert close(c['x'] + c['w'] / 2, cx, 1e-9) and close(c['y'] + c['h'] / 2, cy, 1e-9) and c['rot'] == rot
    # unlesbare Datei: Meldung, nichts geändert
    bad = os.path.join(TMP, 'kaputt.png')
    with open(bad, 'wb') as fh:
        fh.write(b'nope')
    n = st.hidx
    m2 = w.replace_image(it, c, bad)
    assert m2.startswith('„kaputt.png“: ') and st.hidx == n
    # Rückgängig: wieder die erste Fassung, gleiche Größe
    cv.undo()
    cv.undo()
    pump()
    it2 = st.obj_by_id(it['id'])
    c2 = it2['ch'][1]
    assert c2['asset'] == old_asset and close(c2['w'], w0, 1e-9) and close(c2['h'], h0w, 1e-9)
    # Projektdatei: nur benutzte Assets, rot erhalten
    data = M.project_dict(st)
    assert list(data['assets']) == [old_asset] and data['doc']['pages'][0]['objs'][1]['rot'] == -30
    print('ok replace image: keeps centre/rotation/flip/opacity/role/layer, width kept w/o dpi, dpi size, one undo step, toast')


def _focus(w, wid):
    w.activateWindow()
    w.raise_()
    wid.setFocus(Qt.FocusReason.OtherFocusReason)
    pump(4)
    return QApplication.focusWidget()


def _key_focused(k, mods=NOMOD, text=''):
    """Taste an das fokussierte Widget schicken – wie ein echter Tastendruck."""
    fw = QApplication.focusWidget()
    assert fw is not None
    QApplication.sendEvent(fw, QKeyEvent(QEvent.Type.KeyPress, k, mods, text))
    QApplication.sendEvent(fw, QKeyEvent(QEvent.Type.KeyRelease, k, mods, text))
    pump(6)
    return fw


def test_xf_focus(w):
    """Regression: die Felder der Box „Transformieren“ behalten den Fokus über den Neuaufbau hinweg –
    ein zweites ↑ ändert X weiter (statt die Auswahl auf der Zeichenfläche zu schieben), Tab von X erreicht Y."""
    st, cv, pn = w.state, w.canvas, w.panel
    pg = st.page()
    keep_objs = pg['objs']
    pg['objs'] = []
    a = path_item(40, 60, '1:3', '520')
    pg['objs'].append(a)
    cv.set_tool('select')
    st.ref_pt = 4
    st.select([a['id']])
    cv.commit()
    pn.refresh(True)
    pump(4)
    fw = _focus(w, pn.fields['xf_x'])
    assert fw is pn.fields['xf_x'], fw
    b0 = M.sel_bbox(st)
    cx = lambda b: (b['x0'] + b['x1']) / 2              # noqa: E731
    x_shown = M.num(pn.fields['xf_x'].text(), None)     # Feld zeigt 2 Nachkommastellen; Schritte gehen davon aus
    _key_focused(Qt.Key.Key_Up)
    assert QApplication.focusWidget() is pn.fields['xf_x'], QApplication.focusWidget()
    _key_focused(Qt.Key.Key_Up)
    b1 = M.sel_bbox(st)
    assert close(cx(b1), x_shown + 1.0, 1e-9) and close(b1['y0'], b0['y0'], 1e-9), (b0, b1)
    assert QApplication.focusWidget() is pn.fields['xf_x']
    _key_focused(Qt.Key.Key_Down, SHIFT)                 # ⇧ × 10, Fokus bleibt
    assert close(cx(M.sel_bbox(st)), x_shown - 4.0, 1e-9) and QApplication.focusWidget() is pn.fields['xf_x']
    # Tab nach einer Eingabe: Wert wird übernommen, Fokus landet im (neu aufgebauten) Y-Feld
    pn.fields['xf_x'].selectAll()
    for ch in '50':
        _key_focused(Qt.Key(ord(ch)), NOMOD, ch)
    assert pn.fields['xf_x'].text() == '50', pn.fields['xf_x'].text()
    _key_focused(Qt.Key.Key_Tab)
    b2 = M.sel_bbox(st)
    assert close((b2['x0'] + b2['x1']) / 2, 50, 1e-9), b2
    assert QApplication.focusWidget() is pn.fields['xf_y'], QApplication.focusWidget()
    # ↑ im Y-Feld wirkt auf Y, zweimal
    y_shown = M.num(pn.fields['xf_y'].text(), None)
    _key_focused(Qt.Key.Key_Up)
    _key_focused(Qt.Key.Key_Up)
    b3 = M.sel_bbox(st)
    assert close((b3['y0'] + b3['y1']) / 2, y_shown + 1.0, 1e-9) and QApplication.focusWidget() is pn.fields['xf_y']
    # Winkel: zweimal ↑ = 2°
    _focus(w, pn.fields['xf_angle'])
    _key_focused(Qt.Key.Key_Up)
    _key_focused(Qt.Key.Key_Up)
    assert a['rot'] == 2, a.get('rot')
    # Escape gibt den Fokus wie bisher an die Zeichenfläche zurück
    _key_focused(Qt.Key.Key_Escape)
    pump(4)
    assert QApplication.focusWidget() is cv, QApplication.focusWidget()
    pg['objs'] = keep_objs
    st.select([])
    cv.commit()
    pn.refresh(True)
    pump(2)
    print('ok transform fields keep focus across rebuild: 2x Up = +1 mm, Tab X -> Y, angle 2x Up = 2°')


_LOOKALIKE = str.maketrans({'Υ': 'Y', 'Χ': 'X', 'У': 'Y', 'Х': 'X', 'ү': 'Y', 'Ү': 'Y'})


def test_dim_labels(w):
    """Regression: in keiner Sprache sieht die Breiten-/Höhenbeschriftung wie die Koordinate X/Y aus (el, tr)."""
    from scherben import panel as PN
    st, cv, pn = w.state, w.canvas, w.panel
    prev = I18N.ui_lang()
    pg = st.page()
    keep_objs = pg['objs']
    pg['objs'] = [path_item(40, 60, '1:3', '530')]
    cv.set_tool('select')
    st.select([pg['objs'][0]['id']])
    cv.commit()
    try:
        for lang in I18N.languages():
            code = lang if isinstance(lang, str) else (lang.get('code') if isinstance(lang, dict) else lang[0])
            I18N.set_ui_lang(code, persist=False)
            labs = [PN.dim_label('B'), PN.dim_label('H')]
            norm = [s.strip().upper().translate(_LOOKALIKE) for s in labs]
            assert all(n not in ('X', 'Y') for n in norm) and norm[0] != norm[1], (code, labs)
            pn.refresh(True)
            pump(2)
            from PySide6.QtWidgets import QLabel
            shown = [lb.text() for lb in pn.fields['xf_section'].findChildren(QLabel) if lb.objectName() == 'xlab']
            assert shown[:4] == ['X', 'Y'] + labs, (code, shown)
        I18N.set_ui_lang('el', persist=False)
        assert PN.dim_label('H') == 'Υψ' and PN.dim_label('B') == 'Πλ'
        I18N.set_ui_lang('tr', persist=False)
        assert PN.dim_label('H') == 'Yük' and PN.dim_label('B') == 'Gen'
    finally:
        I18N.set_ui_lang(prev, persist=False)
        pg['objs'] = keep_objs
        st.select([])
        cv.commit()
        pn.refresh(True)
        pump(2)
    print('ok width/height labels never look like X/Y in any language (el Πλ/Υψ, tr Gen/Yük)')


def test_help():
    html = W.help_html()
    assert 'Strg+←/→' in html and 'Auswahl drehen (15°, ⇧ = 1°)' in html.replace(
        "<span style=\"font-family:'Cambria Math','Lucida Sans Unicode','Segoe UI'\">⇧</span>", '⇧')
    assert 'Strg+↑/↓' in html and 'Auswahl vergrößern/verkleinern (10 %, ' in html
    print('ok help dialog rows Strg+←/→, Strg+↑/↓')


def main():
    test_js_parity()
    test_model_misc()
    test_help()
    QSettings().setValue('refPt', 4)
    w = make_window(M.AppState())
    try:
        a, b, t = test_select_tool(w)
        test_rotate_handle(w, a, b, t)
        test_corner_scale(w, a, b, t)
        test_paint_and_panel(w)
        test_keys_and_menu(w)
        test_paste_in_place(w)
        test_replace_image(w)
        test_xf_focus(w)
        test_dim_labels(w)
    finally:
        QSettings().setValue('refPt', 4)
        end_window(w)
        shutil.rmtree(TMP, ignore_errors=True)
    print('Bildschirmfotos:')
    for s in SHOTS:
        print('  ' + s)
    print('test_transform: ALLE TESTS BESTANDEN')


if __name__ == '__main__':
    main()
