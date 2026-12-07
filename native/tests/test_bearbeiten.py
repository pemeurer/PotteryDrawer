"""Bearbeiten: Einrasten beim Ziehen (Linienenden, Punkte, Schnittpunkte, Linien; Alt = frei), Segment biegen ohne
Nachbarn, neuer Fund außerhalb des gewählten, erzeugte Linien mit gen = Profil-ID, Gegenseite automatisch spiegeln,
Boden über der Achse ausblenden (clipX), Herauslösen, Radieren/Schneiden.
python native/tests/test_bearbeiten.py
Echte QApplication, kein app.exec(), keine modalen Dialoge, Fenster außerhalb des Bildschirms.
Bildschirmfotos im Scratch-Ordner native_test\\bearbeiten."""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)

from PySide6.QtCore import QEvent, QPointF, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
app = QApplication.instance() or QApplication(sys.argv)
app.setOrganizationName('PotteryDrawerTest')
app.setApplicationName('PotteryDrawerTest')

import jsharness as JH  # noqa: E402
from scherben import geom as G, i18n as I18N, model as M, render as R  # noqa: E402
from scherben import mainwindow as W  # noqa: E402

OUT = os.environ.get('PD_BEARBEITEN_OUT', r'C:\Users\meure\AppData\Local\Temp\claude\3d248684002284a3\738d1da2-c391-44aa-ba96-72952b0d556a'
                     r'\scratchpad\native_test\bearbeiten')
os.makedirs(OUT, exist_ok=True)
L, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
NOMOD, ALT, SHIFT = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.AltModifier, Qt.KeyboardModifier.ShiftModifier
SHOTS = []
RED_STROKE = '#c0392b'


# ---------------------------------------------------------------- Hilfen
def pump(n=4):
    for _ in range(n):
        app.processEvents()


def _mouse(cv, typ, p, button, buttons, mods):
    q = cv.to_screen({'x': p[0], 'y': p[1]})
    QApplication.sendEvent(cv, QMouseEvent(typ, q, QPointF(cv.mapToGlobal(q.toPoint())), button, buttons, mods))


def hover(cv, p, mods=NOMOD):
    _mouse(cv, QEvent.Type.MouseMove, p, NO, NO, mods)
    pump(1)


def click(cv, p, mods=NOMOD):
    _mouse(cv, QEvent.Type.MouseMove, p, NO, NO, mods)
    _mouse(cv, QEvent.Type.MouseButtonPress, p, L, L, mods)
    _mouse(cv, QEvent.Type.MouseButtonRelease, p, L, NO, mods)
    pump(2)


def press_move(cv, a, b, press_mods=NOMOD, move_mods=None, steps=6):
    move_mods = press_mods if move_mods is None else move_mods
    _mouse(cv, QEvent.Type.MouseMove, a, NO, NO, press_mods)
    _mouse(cv, QEvent.Type.MouseButtonPress, a, L, L, press_mods)
    for i in range(1, steps + 1):
        _mouse(cv, QEvent.Type.MouseMove, (a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps), NO, L, move_mods)
    pump(1)


def release(cv, b, mods=NOMOD):
    _mouse(cv, QEvent.Type.MouseButtonRelease, b, L, NO, mods)
    pump(2)


def drag(cv, a, b, press_mods=NOMOD, move_mods=None, steps=6):
    press_move(cv, a, b, press_mods, move_mods, steps)
    release(cv, b, press_mods if move_mods is None else move_mods)


def key(cv, k, text=''):
    QApplication.sendEvent(cv, QKeyEvent(QEvent.Type.KeyPress, k, NOMOD, text))
    pump(2)


def make_window(st=None, w_=1500, h_=950):
    w = W.MainWindow(st or M.AppState(), autosave_path=None)
    w.resize(w_, h_)
    w.show()
    w.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    pump(10)
    w.canvas.fit()
    pump(4)
    return w


def close_window(w):
    w._mark_saved()
    w.close()
    w.deleteLater()
    pump()


def shot(widget, name):
    pump(6)
    path = os.path.join(OUT, name)
    widget.grab().save(path)
    SHOTS.append(path)
    return path


def reset_lang():
    I18N.set_ui_lang('de')
    QSettings().remove('lang')


def P(x, y, ix=0, iy=0, ox=0, oy=0):
    return {'x': x, 'y': y, 'ix': ix, 'iy': iy, 'ox': ox, 'oy': oy}


def path(cid, pts, closed=False, **kw):
    c = {'id': cid, 't': 'path', 'pts': pts, 'closed': closed, 'stroke': M.INK, 'width': 0.5, 'fill': 'none', 'dash': 'solid'}
    c.update(kw)
    return c


def item(oid, x, y, scale, ch, **kw):
    it = {'id': oid, 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': '', 'showScale': 'auto', 'ch': ch}
    it.update(kw)
    return it


def pg_of(it, q):
    return M.to_page(it, q)


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol


def same(a, b, where='$', tol=1e-9):
    if isinstance(a, dict):
        assert isinstance(b, dict) and set(a) == set(b), (where, sorted(a), sorted(b) if isinstance(b, dict) else b)
        for k in a:
            same(a[k], b[k], where + '.' + k, tol)
    elif isinstance(a, list):
        assert isinstance(b, list) and len(a) == len(b), (where, len(a), b if not isinstance(b, list) else len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, '%s[%d]' % (where, i), tol)
    elif isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(b, (int, float)) and not isinstance(b, bool):
        assert abs(a - b) <= tol * max(1, abs(a)), (where, a, b)
    else:
        assert a == b, (where, a, b)


def norm_ids(v, keep):
    """Neu vergebene IDs (JS-Stub 'nid', Python zufällig) gleichsetzen."""
    if isinstance(v, dict):
        return {k: ('ID' if k == 'id' and x not in keep else norm_ids(x, keep)) for k, x in v.items()}
    if isinstance(v, list):
        return [norm_ids(x, keep) for x in v]
    return v


def ids_of(objs):
    out = set()
    for o in objs:
        out.add(o['id'])
        for c in o.get('ch', []):
            out.add(c['id'])
    return out


# ---------------------------------------------------------------- 1. Parität mit js/app.js
SVG_FUNCS = ['esc', 'num', 'de', 'r3', 'clone', 'parseScale', 'fmtScale', 'isc', 'toPage', 'toLocal', 'imgCorners', 'childBBox',
             'isVorlage', 'itemBBoxLocal', 'itemBBox', 'labelText', 'labelPos', 'captionText', 'layout', 'anchorY', 'scalePhrase', 'si',
             'refScale', 'anchorX', 'op', 'cols', 'fontAttr', 'textEl', 'wrapText', 'scaleBarMarkup', 'pageMarkup', 'pathMarkup',
             'imgMarkup', 'geoMarkup', 'geoTransform', 'labelMarkup', 'showsRadius', 'vesselRefs', 'radiusPos', 'textMarkup', 'buildSVG',
             'childById', 'newPath', 'segX', 'measureSnap', 'vesselParts', 'vesselSig', 'vesselProfile', 'vesselCore', 'syncVessels', 'splitByRemoved',
             'eraseRect']


def snap_page():
    a = item('A', 40, 60, '1:2', [path('a0', [P(0, 0), P(40, 0), P(40, 40)]),
                                  path('a1', [P(0, 10, ox=10, oy=-8), P(40, 30, ix=-12, iy=4)])])
    b = item('B', 50, 55, '1:1', [path('b0', [P(0, 0), P(0, 40)])])
    return [a, b]


SNAP_PROBES = [(60.5, 60.4), (50.4, 60.5), (50.8, 70.2), (60.7, 70), (100, 100), (15.2, 25.3), (49.2, 85), (40.3, 59.6),
               (59.8, 79.5), (50.2, 55.3)]
SNAP_EXCL = [None, [0, 0, 1], [0, 0, -1], [1, 0, 0], [0, 1, 0]]


def vessel_items():
    """V1: geschlossenes Profil links, Boden ragt über die Achse; Altlast gen=true, fremde gen-Linie, lose Linie.
    V2: Profil rechts, Ø unsicher, ragt nicht über die Achse (altes clipX entfällt). V3: rechts, über die Achse."""
    p1 = path('p1', [P(0, 0), P(2, 0), P(-3, 18, ix=1, iy=-6, ox=-1, oy=6), P(-4, 40), P(40, 40), P(40, 44), P(-7, 44),
                     P(-5, 20, ix=0, iy=8, ox=0, oy=-8)], True, stroke=RED_STROKE, width=0.35)
    v1 = item('V1', 50, 40, '1:2', [path('g0', [P(0, 0), P(5, 5)], gen=True), path('q', [P(-20, 0), P(-20, 30)]), p1,
                                     path('z1', [P(-30, 0), P(-30, 10)], gen='other')], dia=6.25)
    p2 = path('p2', [P(0, 0), P(4, 15, ix=-1, iy=-5, ox=1, oy=5), P(3, 32.5, ix=-5e-7, iy=9.99e-7), P(-6.25, 33)], False,
              clipX={'x': 1, 'side': 'left'})
    v2 = item('V2', 130, 60, '1:3', [p2], dia=14.5, diaUnsure=True, profRight=True)
    p3 = path('p3', [P(0, 0), P(5, 20), P(-50, 22), P(-50, 26), P(7, 26)], True)
    v3 = item('V3', 120, 190, '2:3', [p3], dia=8, profRight=True)
    return [v1, v2, v3]


def erase_items():
    e0 = path('e0', [P(0, 0), P(60, 0), P(60, 30)])
    e1 = path('e1', [P(0, 40, ox=20, oy=12), P(60, 40, ix=-20, iy=10)])
    e2 = path('e2', [P(80, 0), P(120, 0), P(120, 30), P(80, 30)], True, fill='#d0d0d0', clipX={'x': 200, 'side': 'left'})
    e3 = path('e3', G.ellipse_pts(100, 70, 15, 10), True)
    e5 = path('e5', [P(0, 90), P(30, 95)], hidden=True)
    E1 = item('E1', 30, 30, '1:1', [e0, e1, e2, e3, e5])
    return [E1]


ERASE_RECTS = [{'x0': 50, 'y0': 25, 'x1': 60, 'y1': 35}, {'x0': 85, 'y0': 25, 'x1': 95, 'y1': 40},
               {'x0': 50, 'y0': 60, 'x1': 65, 'y1': 95}, {'x0': 120, 'y0': 20, 'x1': 130, 'y1': 40},
               {'x0': 125, 'y0': 85, 'x1': 135, 'y1': 95}, {'x0': 20, 'y0': 20, 'x1': 100, 'y1': 65},
               {'x0': 150, 'y0': 150, 'x1': 160, 'y1': 160}, {'x0': 25, 'y0': 115, 'x1': 70, 'y1': 130},
               {'x0': 105, 'y0': 25, 'x1': 160, 'y1': 70}, {'x0': 140, 'y0': 20, 'x1': 160, 'y1': 40}]


SPLITS = [
    [[P(0, 0), P(1, 0, 0, 0, 0.5, 0.5), P(2, 0, -0.5, 0.2, 0.5, 0.1), P(3, 0), P(4, 1)], False,
     [[False, True, False, False], [True, False, False, True], [False, False, False, False], [True, True, True, True],
      [False, True, True, False], [True, False, True, False]]],
    [[P(0, 0, -1, 0, 1, 0), P(5, 0, 0, -1, 0, 1), P(5, 5, 1, 0, -1, 0), P(0, 5, 0, 1, 0, -1)], True,
     [[True, False, False, False], [False, False, True, False], [False, True, False, True], [False, False, False, True],
      [True, True, True, True], [False, False, False, False]]],
]


def _js_script(src):
    return ("const fs = require('fs'); const G = require(" + json.dumps(JH.GEOM_JS) + ").G;\n"
            "var S = { doc: null, pi: 0, refPt: 4, snap: true, sel: { ids: [], child: null, anchors: [] }, "
            "style: { stroke: '#1a1a1a', width: 0.5, fill: 'none', dash: 'solid' } };\n"
            "var SI = null, els = {}, assets = {}, PX = 0.3, TOASTS = []; const MINW = 10;\n"
            "function page() { return S.doc.pages[S.pi]; } function toast(m) { TOASTS.push(m); } function commit() {}\n"
            "function px() { return PX; } function uid() { return 'nid'; } function selChild() { return null; }\n"
            "function measure(str, sizePt, font) { return str.length * sizePt * PT * 0.5; }\n" + JH.prelude(src) +
            '\n'.join(JH.extract_js(src, n) for n in SVG_FUNCS) + """
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = { snap: [], vessels: [], sync: null, erase: [], split: [], svg: null };
function docOf(objs) { var d = clone(inp.doc); d.pages[0].objs = clone(objs); return d; }
// measureSnap mit Ausnahme
S.doc = docOf(inp.snapObjs); S.doc.pages[0].showFrame = true; PX = 0.3;
inp.snapExcl.forEach(function (ex) {
  var excl = ex ? { c: page().objs[ex[0]].ch[ex[1]], i: ex[2] } : null;
  out.snap.push(inp.snapProbes.map(function (q) { var r = measureSnap({ x: q[0], y: q[1] }, { altKey: false }, excl); return [r.p.x, r.p.y, r.kind]; }));
});
out.snapAlt = measureSnap({ x: 60.5, y: 60.4 }, { altKey: true }, null);
// vesselCore
S.doc = docOf(inp.vessels);
page().objs.forEach(function (it) { var prof = vesselProfile(it); var ok = vesselCore(it, prof); out.vessels.push([ok, prof.id]); });
out.vesselObjs = clone(page().objs);
// syncVessels nach Profiländerung
S.doc = docOf(inp.syncObjs); syncVessels(); out.sync = clone(page().objs);
// eraseRect
inp.eraseRects.forEach(function (m) { S.doc = docOf(inp.eraseObjs); TOASTS = []; var n = eraseRect(m); out.erase.push([n, clone(page().objs), TOASTS.slice()]); });
// splitByRemoved
inp.splits.forEach(function (sp) { var c = { id: 's', t: 'path', pts: sp[0], closed: sp[1], stroke: '#1a1a1a', clipX: { x: 1, side: 'left' } };
  out.split.push(sp[2].map(function (rm) { return splitByRemoved(clone(c), rm); })); });
// SVG mit ausgeblendetem Teil
S.doc = docOf(inp.svgObjs); S.pi = 0; SI = null; out.svg = buildSVG(S.doc.pages[0], { vorlagen: true, bg: true });
process.stdout.write(JSON.stringify(out));
""")


def test_js_parity():
    if not JH.node():
        print('WARN: node fehlt – Parität übersprungen')
        return
    doc = M.new_doc()
    doc['style'] = {'preset': 'standard', 'lang': 'de'}
    # Python-Seite zuerst (liefert auch die Eingaben für syncVessels und SVG)
    st = M.AppState(copy.deepcopy(doc))
    st.page()['objs'] = snap_page()
    st.page()['showFrame'] = True
    py_snap = []
    for ex in SNAP_EXCL:
        excl = {'c': st.page()['objs'][ex[0]]['ch'][ex[1]], 'i': ex[2]} if ex else None
        row = []
        for q in SNAP_PROBES:
            r = M.measure_snap(st, {'x': q[0], 'y': q[1]}, 0.3, False, excl)
            row.append([r['p']['x'], r['p']['y'], r['kind']])
        py_snap.append(row)
    ra = M.measure_snap(st, {'x': 60.5, 'y': 60.4}, 0.3, True)
    st = M.AppState(copy.deepcopy(doc))
    st.page()['objs'] = vessel_items()
    py_vessels = []
    for it in st.page()['objs']:
        prof = M.vessel_profile(st, it)
        py_vessels.append([M.vessel_core(st, it, prof), prof['id']])
    vobjs = copy.deepcopy(st.page()['objs'])
    # syncVessels: V1 Profil geändert, V2 Profil geändert aber mirrorLive aus, V3 Profil gelöscht, V4 unverändert
    sync_in = copy.deepcopy(vobjs)
    v1, v2, v3 = sync_in
    M.child_by_id(v1, 'p1')['pts'][2]['x'] -= 2.5
    v1['dia'] = 7
    v2['mirrorLive'] = False
    M.child_by_id(v2, 'p2')['pts'][1]['y'] += 3
    v3['ch'] = [c for c in v3['ch'] if c['id'] != 'p3'] + [path('r3', [P(0, 0), P(1, 1)])]
    v4 = copy.deepcopy(vobjs[0])
    v4['id'] = 'V4'
    sync_in.append(v4)
    st = M.AppState(copy.deepcopy(doc))
    st.page()['objs'] = copy.deepcopy(sync_in)
    M.sync_vessels(st)
    py_sync = st.page()['objs']
    # eraseRect: Linien + live gespiegeltes Gefäß
    eobjs = erase_items()
    ev = copy.deepcopy(vobjs[0])
    ev['id'], ev['x'], ev['y'] = 'EV', 40, 100
    eobjs.append(ev)
    py_erase = []
    for m in ERASE_RECTS:
        st = M.AppState(copy.deepcopy(doc))
        st.page()['objs'] = copy.deepcopy(eobjs)
        n, msg = M.erase_rect(st, m)
        py_erase.append([n, st.page()['objs'], [msg] if msg else []])
    py_split = []
    for pts, closed, rms in SPLITS:
        c = {'id': 's', 't': 'path', 'pts': pts, 'closed': closed, 'stroke': '#1a1a1a', 'clipX': {'x': 1, 'side': 'left'}}
        py_split.append([M.split_by_removed(copy.deepcopy(c), rm) for rm in rms])
    svg_objs = copy.deepcopy(vobjs)
    inp = {'doc': doc, 'snapObjs': snap_page(), 'snapProbes': SNAP_PROBES, 'snapExcl': SNAP_EXCL, 'vessels': vessel_items(),
           'syncObjs': sync_in, 'eraseObjs': eobjs, 'eraseRects': ERASE_RECTS, 'splits': SPLITS, 'svgObjs': svg_objs}
    js = JH.run(_js_script(JH.app_src()), inp)
    # measureSnap
    same(py_snap, js['snap'], 'snap')
    kinds = sorted({r[2] for row in py_snap for r in row if r[2]})
    assert kinds == ['cross', 'line', 'point'], kinds
    assert py_snap[0][0][2] == 'point' and py_snap[1][0][2] != 'point', (py_snap[0][0], py_snap[1][0])   # bewegter Punkt zählt nicht
    assert ra['kind'] is None and js['snapAlt']['kind'] is None and ra['p'] == {'x': 60.5, 'y': 60.4}
    # vesselCore
    same(py_vessels, js['vessels'], 'vessels')
    keep = ids_of(vessel_items()) | {'other'}
    same(norm_ids(vobjs, keep), norm_ids(js['vesselObjs'], keep), 'vesselObjs')
    for a, b in zip(vobjs, js['vesselObjs']):
        assert a['vsig'] == b['vsig'], (a['vsig'][:200], b['vsig'][:200])          # Signatur zeichengleich (austauschbar)
    V1, V2, V3 = vobjs
    assert [c['id'] for c in V1['ch'][:2]] == ['q', 'p1'] and [c.get('gen') for c in V1['ch'][2:5]] == ['p1'] * 3
    assert V1['ch'][5]['id'] == 'z1' and not any(c.get('gen') is True for c in V1['ch'])
    assert all(c['stroke'] == RED_STROKE and c['width'] == 0.35 for c in V1['ch'][2:5])
    assert V1['ch'][1]['clipX']['side'] == 'left' and close(V1['ch'][1]['clipX']['x'], 6.25 * 5)
    assert 'clipX' not in V2['ch'][0] and V3['ch'][0]['clipX']['side'] == 'right'
    assert V1['vprof'] == 'p1' and V2['vprof'] == 'p2' and V3['vprof'] == 'p3'
    # syncVessels
    keep2 = ids_of(sync_in) | {'other'}
    same(norm_ids(py_sync, keep2), norm_ids(js['sync'], keep2), 'sync')
    s1, s2, s3, s4 = py_sync
    assert s1['vsig'] == M.vessel_sig(s1, M.child_by_id(s1, 'p1')) and s1['vsig'] != vobjs[0]['vsig']
    assert s2 == sync_in[1]                                     # mirrorLive aus: nichts nachgeführt
    assert 'vprof' not in s3 and 'vsig' not in s3 and [c['id'] for c in s3['ch']] == ['r3']
    assert s4 == sync_in[3]                                     # Signatur gleich: unverändert
    # eraseRect
    keep3 = ids_of(eobjs) | {'other'}
    for k, (a, b) in enumerate(zip(py_erase, js['erase'])):
        assert a[0] == b[0], (k, a[0], b[0])
        same(norm_ids(a[1], keep3), norm_ids(b[1], keep3), 'erase[%d]' % k)
        assert a[2] == b[2], (k, a[2], b[2])
    touched = [a[0] for a in py_erase]
    # auch ein Rahmen mitten in EINEM Segment radiert (verworfene Schnitte brechen die Suche nicht mehr ab,
    # die Abtastung richtet sich nach Segmentlänge und Rahmengröße) – wie eraseRect in js/app.js
    assert touched == [1, 1, 1, 1, 1, 1, 0, 2, 1, 1], touched
    e_open = py_erase[0][1][0]['ch']
    assert [c['id'] for c in e_open[:2]] == ['e0', e_open[1]['id']] and e_open[1]['id'] not in keep3
    assert close(pg_of(py_erase[0][1][0], e_open[0]['pts'][-1])['x'], 50, 1e-3)
    assert close(pg_of(py_erase[0][1][0], e_open[1]['pts'][0])['x'], 60, 1e-3)
    assert not any(c['id'] == 'e0' for c in py_erase[5][1][0]['ch'])           # ganz im Rahmen: weg
    e2p = [c for c in py_erase[9][1][0]['ch'] if c['id'] == 'e2'][0]                # Ecke weg: offen, clipX entfällt
    assert not e2p['closed'] and 'clipX' not in e2p and close(pg_of(py_erase[9][1][0], e2p['pts'][0])['y'], 40, 1e-3), e2p
    assert not any(c['id'] == 'e2' for c in py_erase[8][1][0]['ch'])
    ev_after = py_erase[7][1][1]
    assert ev_after['mirrorLive'] is False and py_erase[7][2] == [I18N.t(M.ERASE_MIRROR_OFF)]
    e5 = [c for c in py_erase[5][1][0]['ch'] if c['id'] == 'e5'][0]                   # ausgeblendete Linien bleiben
    assert e5['hidden'] and len(e5['pts']) == 2
    # splitByRemoved
    keep4 = {'s'}
    same(norm_ids(py_split, keep4), norm_ids(js['split'], keep4), 'split')
    assert py_split[0][2][0]['clipX'] == {'x': 1, 'side': 'left'}              # nichts entfernt: unverändert zurück
    assert py_split[0][3] == [] and len(py_split[0][1]) == 1 and len(py_split[0][5]) == 2
    assert all('clipX' not in c for c in py_split[1][2])
    # SVG mit ausgeblendetem Teil identisch zu buildSVG
    keep_m = R.measure
    R.measure = lambda _s, s, size, font=None: len(s) * size * M.PT * 0.5
    try:
        d = copy.deepcopy(doc)
        d['pages'][0]['objs'] = svg_objs
        svg = R.build_svg(M.AppState(d), None, vorlagen=True, bg=True)
    finally:
        R.measure = keep_m
    if svg != js['svg']:
        import difflib
        raise AssertionError('SVG differs:\n' + '\n'.join(list(difflib.unified_diff(js['svg'].split('><'), svg.split('><'), 'js', 'py',
                                                                                     lineterm='', n=1))[:60]))
    assert '<clipPath id="cxp1"><rect x="-100000" y="-100000" width="' in svg and 'clip-path="url(#cxp1)"' in svg
    assert '<clipPath id="cxp3"><rect x="' in svg and '<clipPath id="cxp2"' not in svg
    print('ok js parity: measureSnap with exclusion (%d×%d), vesselCore (gen ids, clipX, vsig), syncVessels, eraseRect (%d frames), '
          'splitByRemoved, buildSVG with clipPath identical' % (len(SNAP_EXCL), len(SNAP_PROBES), len(ERASE_RECTS)))


# ---------------------------------------------------------------- 2. Einrasten beim Ziehen eines Linienendes
def test_snap_drag():
    reset_lang()
    st = M.AppState()
    l1 = item('L1', 40, 100, '1:1', [path('l1', [P(0, 0), P(30, 0)])])
    l2 = item('L2', 75, 110, '1:2', [path('l2', [P(0, 0), P(50, 40)])])
    st.page()['objs'] += [l1, l2]
    st.commit()
    w = make_window(st)
    cv = w.canvas
    w.set_tool('direct')
    c1 = l1['ch'][0]
    st.sel = {'ids': ['L1'], 'child': {'item': 'L1', 'id': 'l1'}, 'anchors': [], 'seg': None}
    cv.zoom_to({'x0': 35, 'y0': 75, 'x1': 105, 'y1': 135})
    cv.refresh()
    pump()
    h0 = st.hidx
    tol = M.SNAP_PX * cv.px()
    assert 0.35 < tol < 0.7, tol
    # Linienende (70,100) auf das Linienende (75,110) einer anderen Linie ziehen: rastet genau ein
    press_move(cv, (70, 100), (75.3, 110.2))
    assert st.msnap and st.msnap['kind'] == 'point', st.msnap
    shot(cv, 'snap_drag_marker.png')
    release(cv, (75.3, 110.2))
    e = pg_of(l1, c1['pts'][1])
    assert e == {'x': 75, 'y': 110}, e
    assert c1['pts'][0] == P(0, 0) and st.msnap is None and st.hidx == h0 + 1
    # mit Alt (während des Ziehens) frei: genau unter dem Zeiger, obwohl das Linienende daneben liegt
    drag(cv, (75, 110), (75.3, 110.25), NOMOD, ALT)
    e = pg_of(l1, c1['pts'][1])
    assert close(e['x'], 75.3, 1e-6) and close(e['y'], 110.25, 1e-6), e
    # Einrasten aus (S): ebenfalls frei
    st.snap = False
    drag(cv, (75.3, 110.25), (75.2, 109.8))
    e = pg_of(l1, c1['pts'][1])
    assert close(e['x'], 75.2, 1e-6) and close(e['y'], 109.8, 1e-6), e
    st.snap = True
    # auf eine Linie (Punkt der Linie, nächster Punkt) und auf den eigenen anderen Punkt? -> nur andere Punkte, keine eigenen Segmente
    drag(cv, (75.2, 109.8), (88, 120.8))                         # nahe der Linie l2 (75,110)-(100,130)
    e = pg_of(l1, c1['pts'][1])
    t_ = ((e['x'] - 75) * 25 + (e['y'] - 110) * 20) / (25 * 25 + 20 * 20)
    assert close(e['x'], 75 + 25 * t_, 1e-6) and close(e['y'], 110 + 20 * t_, 1e-6), e    # liegt genau auf l2
    # zwei gewählte Punkte zusammen: absolute Verschiebung, angeklickter Punkt rastet ein
    st.sel['anchors'] = [0, 1]
    a0 = pg_of(l1, c1['pts'][0])
    e0 = pg_of(l1, c1['pts'][1])
    drag(cv, (a0['x'], a0['y']), (100.2, 129.8))                 # Anfang auf das Ende von l2 (100,130)
    s0, s1 = pg_of(l1, c1['pts'][0]), pg_of(l1, c1['pts'][1])
    assert s0 == {'x': 100, 'y': 130}, s0
    assert close(s1['x'] - s0['x'], e0['x'] - a0['x'], 1e-9) and close(s1['y'] - s0['y'], e0['y'] - a0['y'], 1e-9)
    # rückgängig: Schritt für Schritt bis zum Anfang
    for _ in range(5):
        cv.undo()
    pump()
    l1b = st.obj_by_id('L1')
    assert l1b['ch'][0]['pts'][1] == P(30, 0), l1b['ch'][0]['pts']
    # Linienwerkzeug: Anfang und Ende rasten ein; Schwebemarke ohne Klick
    w.set_tool('line')
    st.select([])
    hover(cv, (55, 100.2))                                    # auf der Linie (über einem Linienende zeigt penHover „fortsetzen“)
    assert st.msnap and st.msnap['kind'] == 'line' and close(st.msnap['p']['y'], 100) and close(st.msnap['p']['x'], 55), st.msnap
    shot(cv, 'snap_hover_line_tool.png')
    drag(cv, (70.2, 100.2), (99.8, 130.2))
    objs = st.page()['objs']
    ln = objs[-1]['ch'][-1]
    assert pg_of(objs[-1], ln['pts'][0]) == {'x': 70, 'y': 100} and pg_of(objs[-1], ln['pts'][1]) == {'x': 100, 'y': 130}
    # Zeichenstift: neuer Punkt rastet ein, ⇧ nicht
    cv.undo()
    w.set_tool('pen')
    st.select([])
    click(cv, (55, 100.2))                                    # rastet auf der Linie l1 ein
    import time
    time.sleep(0.4)
    click(cv, (60, 80))
    cv.finish_pen()
    pump()
    pit = st.page()['objs'][-1]
    pp = pit['ch'][-1]
    a_ = pg_of(pit, pp['pts'][0])
    assert close(a_['x'], 55) and close(a_['y'], 100) and close(pg_of(pit, pp['pts'][1])['x'], 60, 1e-6), pp['pts']
    close_window(w)
    print('ok snap while editing: line end onto line end exact, Alt free, snap off free, onto a line, two anchors, '
          'line tool start/end, pen point, undo')


# ---------------------------------------------------------------- 3. Segment biegen: Nachbarn bleiben
def test_bend_only_segment():
    reset_lang()
    st = M.AppState()
    it = item('B', 40, 160, '1:1', [path('b', [P(0, 0, ox=4, oy=-3), P(30, 0, -5, 0, 5, 0), P(60, 0, -6, 0, 6, 0), P(90, 0, -4, 3)])])
    st.page()['objs'].append(it)
    st.commit()
    w = make_window(st)
    cv = w.canvas
    w.set_tool('direct')
    c = it['ch'][0]
    st.sel = {'ids': ['B'], 'child': {'item': 'B', 'id': 'b'}, 'anchors': [], 'seg': None}
    cv.refresh()
    pump()
    seg0, seg2 = copy.deepcopy(G.segments(c)[0]), copy.deepcopy(G.segments(c)[2])
    before = copy.deepcopy(c['pts'])
    hs = M.hit_segment(it, c, {'x': 85, 'y': 160}, cv.px())
    assert hs and hs['seg'] == 1
    drag(cv, (85, 160), (85, 172))
    q = G.bez(G.segments(c)[1], max(0.15, min(0.85, hs['t'])))
    assert close(q['y'], 12, 1e-3) and close(q['x'], 45, 1e-3), q
    assert G.segments(c)[0] == seg0 and G.segments(c)[2] == seg2
    assert c['pts'][1]['ix'] == -5 and c['pts'][1]['iy'] == 0 and c['pts'][2]['ox'] == 6 and c['pts'][2]['oy'] == 0
    assert c['pts'][1]['oy'] != 0 and c['pts'][2]['iy'] != 0
    shot(cv, 'bend_only_segment.png')
    cv.undo()
    pump()
    assert st.obj_by_id('B')['ch'][0]['pts'] == before
    close_window(w)
    print('ok segment bend changes only the dragged segment (neighbours unchanged), undo')


# ---------------------------------------------------------------- 4. Neuer Fund außerhalb des gewählten
def test_new_item_outside():
    reset_lang()
    st = M.AppState()
    it = item('S', 50, 50, '1:1', [path('s', [P(0, 0), P(20, 0), P(20, 20)])])
    st.page()['objs'].append(it)
    st.commit()
    w = make_window(st)
    cv = w.canvas
    w.set_tool('line')
    st.select(['S'])
    drag(cv, (74, 66), (80, 90))                         # 4 mm neben dem Fund: zeichnet in den gewählten Fund
    assert len(st.page()['objs']) == 1 and len(it['ch']) == 2
    st.select(['S'])
    drag(cv, (90, 60), (110, 60))                        # 10 mm daneben: neuer Fund
    assert len(st.page()['objs']) == 2 and st.sel['ids'] == [st.page()['objs'][1]['id']]
    n2 = st.page()['objs'][1]
    assert n2['x'] == 90 and n2['y'] == 60 and len(n2['ch']) == 1
    w.set_tool('free')
    st.select(['S'])
    pts = [(50 + i, 150 + (i % 3)) for i in range(20)]
    drag(cv, pts[0], pts[-1], steps=20)
    assert len(st.page()['objs']) == 3
    w.set_tool('pen')
    st.select(['S'])
    click(cv, (60, 46))                                  # 4 mm über dem Fund: gleicher Fund
    import time
    time.sleep(0.4)
    click(cv, (62, 38))
    cv.finish_pen()
    pump()
    assert len(st.page()['objs']) == 3 and len(it['ch']) == 3
    for _ in range(4):
        cv.undo()
    pump()
    assert len(st.page()['objs']) == 1 and len(st.page()['objs'][0]['ch']) == 1
    close_window(w)
    print('ok drawing that starts > 5 mm outside the selected find starts a new find (line, free, pen), inside margin keeps it, undo')


# ---------------------------------------------------------------- 5. Gefäß: Gegenseite live, Profil wählen, herauslösen
def vessel_state():
    st = M.AppState()
    prof = path('pf', [P(0, 0), P(-8, 30, 2, -10, -2, 10), P(-5, 60), P(20, 62)])
    stray = path('qq', [P(-40, 0), P(-40, 50)])
    v = item('V', 60, 50, '1:2', [stray, prof], dia=12)
    st.page()['objs'].append(v)
    st.commit()
    return st, v


def test_live_mirror():
    reset_lang()
    st, v = vessel_state()
    w = make_window(st)
    cv = w.canvas
    st.select(['V'])
    w.panel.refresh(True)
    pump()
    w.panel.fields['vessel'].click()
    pump()
    gens = [c for c in v['ch'] if c.get('gen')]
    assert len(gens) == 3 and all(c['gen'] == 'pf' for c in gens) and v['vprof'] == 'pf'
    assert [c['id'] for c in v['ch'][:2]] == ['qq', 'pf']
    assert 'mirror_live' in w.panel.fields and w.panel.fields['mirror_live'].isChecked()
    assert w.panel.fields['mirror_live'].toolTip().startswith('Änderungen am Profil')
    env0 = copy.deepcopy(v['ch'][4]['pts'])
    # Profilpunkt verschieben: die Gegenseite folgt
    w.set_tool('direct')
    prof = M.child_by_id(v, 'pf')
    st.sel = {'ids': ['V'], 'child': {'item': 'V', 'id': 'pf'}, 'anchors': [], 'seg': None}
    cv.refresh()
    pump()
    a1 = pg_of(v, prof['pts'][1])
    drag(cv, (a1['x'], a1['y']), (a1['x'] - 4, a1['y']), NOMOD, ALT)
    prof = M.child_by_id(v, 'pf')
    assert close(pg_of(v, prof['pts'][1])['x'], a1['x'] - 4, 1e-6)
    env1 = v['ch'][4]['pts']
    assert env1 != env0 and v['vsig'] == M.vessel_sig(v, prof)
    ref = copy.deepcopy(v)
    ref['vsig'] = 'x'
    M.vessel_core(M.AppState(), ref, M.child_by_id(ref, 'pf'))
    same([c['pts'] for c in ref['ch'] if c.get('gen')], [c['pts'] for c in v['ch'] if c.get('gen')])
    shot(cv, 'live_mirror_follows.png')
    # Klick auf die gespiegelte Linie wählt das Profil (mit Hinweis)
    st.sel = {'ids': [], 'child': None, 'anchors': [], 'seg': None}
    cv.refresh()
    q = pg_of(v, v['ch'][4]['pts'][len(v['ch'][4]['pts']) // 2])
    click(cv, (q['x'], q['y']))
    assert st.sel['child'] and st.sel['child']['id'] == 'pf', st.sel
    assert w.last_toast.startswith('Die Gegenseite folgt dem Profil automatisch'), w.last_toast
    # abschalten: Gegenseite bleibt stehen
    st.select(['V'])
    w.panel.refresh(True)
    pump()
    w.panel.fields['mirror_live'].setChecked(False)
    pump()
    assert v['mirrorLive'] is False
    hm = st.hidx
    st.sel = {'ids': ['V'], 'child': {'item': 'V', 'id': 'pf'}, 'anchors': [], 'seg': None}
    cv.refresh()
    pump()
    env_off = copy.deepcopy(v['ch'][4]['pts'])
    a2 = pg_of(v, prof['pts'][2])
    drag(cv, (a2['x'], a2['y']), (a2['x'] - 3, a2['y'] + 1), NOMOD, ALT)
    assert v['ch'][4]['pts'] == env_off and v['vsig'] != M.vessel_sig(v, M.child_by_id(v, 'pf'))
    # gespiegelte Linie ist jetzt direkt wählbar
    st.sel = {'ids': [], 'child': None, 'anchors': [], 'seg': None}
    q = pg_of(v, v['ch'][4]['pts'][len(v['ch'][4]['pts']) // 2])
    click(cv, (q['x'], q['y']))
    assert st.sel['child']['id'] == v['ch'][4]['id']
    # rückgängig: Profilpunkt zurück, dann Spiegelung wieder an
    cv.undo()
    pump()
    assert st.hidx == hm
    cv.undo()
    pump()
    v = st.obj_by_id('V')
    assert v.get('mirrorLive') is not False
    # Projektdatei: Schlüssel gen, vprof, vsig, mirrorLive bleiben erhalten
    snap = json.loads(st.snapshot())
    vv = snap['doc']['pages'][0]['objs'][0]
    assert vv['vprof'] == 'pf' and isinstance(vv['vsig'], str) and [c.get('gen') for c in vv['ch']].count('pf') == 3
    close_window(w)
    print('ok live mirror: generated lines carry gen = profile id, follow profile edits, click on mirror selects profile '
          '(toast), checkbox switches it off, undo')


def test_detach():
    reset_lang()
    st, v = vessel_state()
    M.build_vessel(st, v)
    w = make_window(st)
    cv = w.canvas
    w.set_tool('direct')
    st.sel = {'ids': ['V'], 'child': {'item': 'V', 'id': 'pf'}, 'anchors': [], 'seg': None}
    cv.refresh()
    w.panel.refresh(True)
    pump()
    b2 = w.panel.fields['path_buttons2']
    assert 'Als eigenen Fund herauslösen' in b2, list(b2)
    btn = b2['Als eigenen Fund herauslösen']
    assert btn.toolTip() == 'Diese Linie (samt ihrer Achse und Spiegelung) wird ein eigener Fund an gleicher Stelle'
    shot(w, 'detach_button.png')
    h0 = st.hidx
    btn.click()
    pump(4)
    objs = st.page()['objs']
    assert len(objs) == 2 and st.hidx == h0 + 1
    old, new = objs
    assert [c['id'] for c in old['ch']] == ['qq'] and 'vprof' not in old and 'vsig' not in old
    assert new['ch'][0]['id'] == 'pf' and [c.get('gen') for c in new['ch'][1:]] == ['pf'] * 3
    assert new['vprof'] == 'pf' and new['dia'] == 12 and new['x'] == old['x'] and new['scale'] == old['scale']
    assert st.sel['ids'] == [new['id']] and w.last_toast.startswith('Als eigener Fund herausgelöst')
    # der herausgelöste Fund lässt sich einzeln greifen und spiegeln
    w.set_tool('select')
    st.select([new['id']])
    b_before = M.item_bbox(old, False)
    M.flip_sel(st, False)
    assert M.item_bbox(old, False) == b_before
    # einzelne Linie ohne andere Teile: kein Knopf
    w.set_tool('direct')
    st.sel = {'ids': [old['id']], 'child': {'item': old['id'], 'id': 'qq'}, 'anchors': [], 'seg': None}
    w.panel.refresh(True)
    pump()
    assert 'Als eigenen Fund herauslösen' not in w.panel.fields['path_buttons2']
    cv.undo()
    cv.undo()
    pump()
    assert len(st.page()['objs']) == 1 and len(st.page()['objs'][0]['ch']) == 5
    close_window(w)
    print('ok detach: profile + its generated lines become a separate find (vprof/dia moved), button only with other parts, undo')


# ---------------------------------------------------------------- 6. Radieren / Schneiden
def test_erase_tool():
    reset_lang()
    st = M.AppState()
    e = item('E', 40, 80, '1:1', [path('ln', [P(0, 0), P(80, 0)]), path('pl', [P(0, 20), P(40, 20), P(80, 30)]),
                                  path('cv', [P(0, 40, ox=20, oy=15), P(80, 40, ix=-20, iy=15)])])
    st.page()['objs'].append(e)
    st.commit()
    w = make_window(st)
    cv = w.canvas
    key(cv, Qt.Key.Key_X, 'x')
    assert st.tool == 'erase' and w.tool_buttons['erase'].isChecked()
    assert w._hint.full_text().startswith('Radieren: Rahmen über Linien ziehen'), w._hint.full_text()
    assert w.tool_buttons['erase'].toolTip() == 'Radieren/Schneiden – Linienstücke entfernen, Linien teilen (X)'
    h0 = st.hidx
    cv.zoom_to({'x0': 30, 'y0': 70, 'x1': 130, 'y1': 135})
    pump()
    # Rahmen über die Linie und die Kurve
    press_move(cv, (70, 74), (90, 130))
    assert cv.marquee and cv.marquee.get('erase')
    shot(cv, 'erase_frame.png')
    ref = M.AppState(json.loads(json.dumps(st.doc)))
    M.erase_rect(ref, {'x0': 70, 'y0': 74, 'x1': 90, 'y1': 130})
    release(cv, (90, 130))
    ids = [c['id'] for c in e['ch']]
    assert st.hidx == h0 + 1 and ids[0] == 'ln' and ids.count('pl') == 1 and len(e['ch']) >= 5, ids
    same(norm_ids(e['ch'], {'ln', 'pl', 'cv'}), norm_ids(ref.page()['objs'][0]['ch'], {'ln', 'pl', 'cv'}))
    ln, ln2 = e['ch'][0], e['ch'][1]
    assert ln['id'] == 'ln' and close(pg_of(e, ln['pts'][-1])['x'], 70, 1e-3) and close(pg_of(e, ln2['pts'][0])['x'], 90, 1e-3)
    shot(cv, 'erase_after.png')
    cv.undo()
    pump()
    e = st.obj_by_id('E')
    assert [c['id'] for c in e['ch']] == ['ln', 'pl', 'cv']
    # leerer Rahmen: Hinweis, kein Verlaufsschritt
    drag(cv, (35, 125), (38, 132))
    assert w.last_toast == 'Im Rahmen liegt keine Linie.' and st.hidx == h0
    # Schere: Klick auf die Linie teilt sie dort
    click(cv, (60, 80))
    assert len(e['ch']) == 4 and w.last_toast == 'Linie geteilt.'
    # nearest() liefert für Geraden inzwischen den Kurvenparameter, daher sitzt der Schnitt exakt an der Klickstelle
    cut = pg_of(e, e['ch'][0]['pts'][-1])
    assert close(cut['x'], 60, 1e-6), cut
    assert close(cut['y'], 80) and pg_of(e, e['ch'][1]['pts'][0]) == cut
    cv.undo()
    pump()
    e = st.obj_by_id('E')
    # Klick nahe einem Ankerpunkt: dort teilen
    click(cv, (80.4, 100))
    pl = [c for c in e['ch'] if c['id'] == 'pl'][0]
    assert len(e['ch']) == 4 and len(pl['pts']) == 2 and pl['pts'][1] == P(40, 20)
    cv.undo()
    pump()
    e = st.obj_by_id('E')
    # Alt+Klick: Segment entfernen
    click(cv, (100, 105), ALT)
    pl = [c for c in e['ch'] if c['id'] == 'pl'][0]
    assert len(pl['pts']) == 2 and pl['pts'][1] == P(40, 20) and len(e['ch']) == 3, e['ch']
    cv.undo()
    pump()
    e = st.obj_by_id('E')
    assert len([c for c in e['ch'] if c['id'] == 'pl'][0]['pts']) == 3 and st.hidx == h0
    close_window(w)
    print('ok erase tool (X): frame splits at the edges, empty frame toast, scissors click, click near anchor, Alt+click, undo')


def test_erase_mirror_off():
    reset_lang()
    st, v = vessel_state()
    M.build_vessel(st, v)
    w = make_window(st)
    cv = w.canvas
    w.set_tool('erase')
    env = v['ch'][4]
    b = M.child_bbox(env)
    mid = pg_of(v, {'x': (b['x0'] + b['x1']) / 2, 'y': (b['y0'] + b['y1']) / 2})
    drag(cv, (mid['x'] - 6, mid['y'] - 3), (mid['x'] + 6, mid['y'] + 3))
    assert v['mirrorLive'] is False and w.last_toast.startswith('Automatische Spiegelung für diesen Fund ausgeschaltet')
    n = len([c for c in v['ch'] if c.get('gen')])
    assert n >= 4, n                                             # Spiegelung geteilt, bleibt erhalten
    cv.undo()
    pump()
    v = st.obj_by_id('V')
    assert v.get('mirrorLive') is not False and len([c for c in v['ch'] if c.get('gen')]) == 3
    close_window(w)
    print('ok erasing the mirrored side switches live mirroring off (toast), undo')


# ---------------------------------------------------------------- 7. Boden über der Achse: ausgeblendet
def clipped_state():
    st = M.AppState()
    prof = path('bp', [P(0, 0), P(2, 0), P(-2, 20, 1, -6, -1, 6), P(-3, 40), P(40, 40), P(40, 45), P(-7, 45),
                       P(-5, 20, 0, 8, 0, -8)], True, fill='#8c8c8c')
    v = item('C', 70, 80, '1:1', [prof], dia=6, no='12')
    st.page()['objs'].append(v)
    st.commit()
    M.build_vessel(st, v)
    return st, v


def test_clipped_base():
    reset_lang()
    st, v = clipped_state()
    prof = M.child_by_id(v, 'bp')
    assert prof['clipX'] == {'x': 30, 'side': 'left'}, prof.get('clipX')
    # Rasterexport: rechts der Achse ist der Boden ausgeblendet, links sichtbar
    img = R.render_image(st, dpi=150)
    k = 150 / 25.4

    def dark(xmm, ymm):
        c = QColor(img.pixel(int(xmm * k), int(ymm * k)))
        return c.lightness() < 200
    yb = 80 + 42.5
    assert dark(70 + 20, yb), 'Boden links der Achse fehlt'
    assert not dark(70 + 36, yb), 'Boden rechts der Achse nicht ausgeblendet'
    # ohne clipX wäre er sichtbar
    st2 = M.AppState(json.loads(json.dumps(st.doc)))
    M.child_by_id(st2.page()['objs'][0], 'bp').pop('clipX')
    img2 = R.render_image(st2, dpi=150)
    assert QColor(img2.pixel(int((70 + 36) * k), int(yb * k))).lightness() < 200
    img.save(os.path.join(OUT, 'clipped_base_export_150dpi.png'))
    SHOTS.append(os.path.join(OUT, 'clipped_base_export_150dpi.png'))
    svg = R.build_svg(st)
    assert 'clip-path="url(#cxbp)"' in svg and '<clipPath id="cxbp"><rect x="-100000" y="-100000" width="100030"' in svg
    w = make_window(st)
    cv = w.canvas
    cv.zoom_to(M.item_bbox(v, False))
    pump()
    shot(cv, 'clipped_base_canvas.png')
    # Profil ändern: clipX folgt (Boden schmaler -> kein clipX mehr)
    w.set_tool('direct')
    st.sel = {'ids': ['C'], 'child': {'item': 'C', 'id': 'bp'}, 'anchors': [4, 5], 'seg': None}
    cv.refresh()
    pump()
    a4 = pg_of(v, prof['pts'][4])
    drag(cv, (a4['x'], a4['y']), (a4['x'] - 15, a4['y']), NOMOD, ALT)
    prof = M.child_by_id(v, 'bp')
    assert 'clipX' not in prof, prof.get('clipX')
    shot(cv, 'clipped_base_after_edit.png')
    cv.undo()
    pump()
    assert M.child_by_id(st.obj_by_id('C'), 'bp')['clipX']['x'] == 30
    close_window(w)
    print('ok base beyond the axis is hidden (clipX) on screen, in raster export and SVG; follows profile edits; undo')


# ---------------------------------------------------------------- 8. Korrekturen aus der Durchsicht
def test_js_number_format():
    """js_str/js_json wie ECMAScript: Dezimalschreibweise erst ab 1e-6 – vsig bleibt zeichengleich mit JSON.stringify."""
    cases = [(5e-7, '5e-7'), (1e-7, '1e-7'), (9.99e-7, '9.99e-7'), (1e-6, '0.000001'), (1.5e-6, '0.0000015'),
             (1.999e-6, '0.000001999'), (5e-8, '5e-8'), (1e21, '1e+21'), (123.25, '123.25'), (-5e-7, '-5e-7')]
    for v, s in cases:
        assert G.js_str(v) == s, (v, G.js_str(v))
    assert M.js_json({'ox': 5e-7, 'a': [1e-7, 2]}) == '{"ox":5e-7,"a":[1e-7,2]}'
    if JH.node():
        import subprocess
        vals = [v for v, _ in cases]
        res = subprocess.run([JH.node(), '-e', 'console.log(JSON.stringify(' + json.dumps(vals) + '.map(String)))'],
                             capture_output=True, text=True)
        assert json.loads(res.stdout) == [s for _, s in cases], res.stdout
    # Gefäß-Signatur mit winziger Koordinate: wie JSON.stringify geschrieben und nach dem Laden stabil (kein Neuaufbau)
    st, v = vessel_state()
    M.child_by_id(v, 'pf')['pts'][1]['ox'] = 5e-7
    M.build_vessel(st, v)
    assert '"ox":5e-7' in v['vsig'] and '0.0000005' not in v['vsig'], v['vsig'][:160]
    st2 = M.AppState(json.loads(st.snapshot())['doc'])
    ids0 = [c['id'] for c in st2.page()['objs'][0]['ch']]
    st2.commit()                                                 # wie beim Öffnen: sync_vessels läuft, baut aber nichts um
    assert [c['id'] for c in st2.page()['objs'][0]['ch']] == ids0 and not st2.commit()
    print('ok number format like JSON.stringify (5e-7 … 1e-6, node-checked), vsig stable across save/load')


def test_flip_rotate_live_mirror():
    """Spiegeln/Drehen eines live gespiegelten Gefäßes: horizontal kippt profRight (Neuaufbau an gleicher Stelle),
    senkrecht/drehen schaltet die automatische Spiegelung ab, statt die Zeichnung zu zerstören."""
    reset_lang()
    # horizontal spiegeln: Hülle bleibt, profRight kippt
    st, v = vessel_state()
    M.build_vessel(st, v)
    bb0 = M.obj_bbox(st, v)
    st.select(['V'])
    M.flip_sel(st, False)
    v = st.obj_by_id('V')
    assert v['profRight'] is True and v.get('mirrorLive') is not False
    bb1 = M.obj_bbox(st, v)
    assert all(abs(bb0[k] - bb1[k]) < 0.05 for k in bb0), (bb0, bb1)
    M.flip_sel(st, False)                                        # zweimal = zurück
    v = st.obj_by_id('V')
    assert not v['profRight'] and all(abs(bb0[k] - M.obj_bbox(st, v)[k]) < 0.05 for k in bb0)
    st.undo()
    st.commit()
    st.undo()
    st.commit()
    bu = M.obj_bbox(st, st.obj_by_id('V'))
    assert all(abs(bb0[k] - bu[k]) < 1e-9 for k in bb0)
    # drehen: Spiegelung aus, gedrehte Linien bleiben stehen (Randlinie jetzt senkrecht), kein Neuaufbau
    st, v = vessel_state()
    M.build_vessel(st, v)
    st.select(['V'])
    M.rotate_sel(st, 90)
    v = st.obj_by_id('V')
    rim = [c for c in v['ch'] if c.get('gen')][0]['pts']
    assert v['mirrorLive'] is False and close(rim[0]['x'], rim[1]['x'], 1e-6) and not st.commit()
    st.undo()
    st.commit()
    assert st.obj_by_id('V').get('mirrorLive') is not False
    # senkrecht spiegeln: ebenfalls Spiegelung aus, kein Neuaufbau
    st, v = vessel_state()
    M.build_vessel(st, v)
    st.select(['V'])
    M.flip_sel(st, True)
    v = st.obj_by_id('V')
    assert v['mirrorLive'] is False and not st.commit()
    # Fund-Knöpfe (transform_item): spiegeln kippt profRight, drehen schaltet die Spiegelung ab
    st, v = vessel_state()
    M.build_vessel(st, v)
    bb0 = M.obj_bbox(st, v)
    M.transform_item(st, v, 'flip')
    v = st.obj_by_id('V')
    assert v['profRight'] is True and all(abs(bb0[k] - M.obj_bbox(st, v)[k]) < 0.05 for k in bb0)
    M.transform_item(st, v, 'rot', 15)
    v = st.obj_by_id('V')
    assert v['mirrorLive'] is False and not st.commit()
    # nur das Profil gewählt und gespiegelt: profRight kippt ebenfalls, die Gegenseite wird nachgeführt
    st, v = vessel_state()
    M.build_vessel(st, v)
    st.sel = {'ids': ['V'], 'child': {'item': 'V', 'id': 'pf'}, 'anchors': [], 'seg': None}
    st.tool = 'direct'
    M.transform_item(st, v, 'flip')
    v = st.obj_by_id('V')
    assert v['profRight'] is True and v.get('mirrorLive') is not False
    assert v['vsig'] == M.vessel_sig(v, M.child_by_id(v, 'pf'))
    print('ok flip/rotate of a live-mirrored vessel: horizontal flip keeps the drawing in place (profRight), '
          'vertical flip/rotate switch live mirroring off, undo')


def test_erase_small_frames():
    """Radierrahmen schmaler als der Abtastabstand und Rahmen mitten in einem Segment radieren jetzt zuverlässig."""
    reset_lang()
    for pts, name in ([P(0, 0), P(50, 0)], 'line'), ([P(0, 0, 0, 0, 20, 30), P(50, 0, -20, 30, 0, 0)], 'curve'):
        for w_ in (0.05, 0.5, 2.0):
            hits = 0
            for k in range(20):
                st = M.AppState()
                it = item('I', 10, 10, '1:1', [path('l', copy.deepcopy(pts))])
                st.page()['objs'].append(it)
                x0 = 25 + k * 1.1
                n, _ = M.erase_rect(st, {'x0': x0, 'y0': 9, 'x1': x0 + w_, 'y1': 40 if name == 'curve' else 11})
                hits += bool(n)
            assert hits == 20, (name, w_, hits)
    # Rahmen mitten in einem Segment: zwei Stücke, Schnitte an den Rahmenkanten
    st = M.AppState()
    it = item('I', 10, 10, '1:1', [path('l', [P(0, 0), P(50, 0)])])
    st.page()['objs'].append(it)
    st.commit()
    n, msg = M.erase_rect(st, {'x0': 30, 'y0': 9, 'x1': 32, 'y1': 11})
    assert n == 1 and msg is None and len(it['ch']) == 2
    assert it['ch'][0]['id'] == 'l' and close(pg_of(it, it['ch'][0]['pts'][-1])['x'], 30, 1e-3)
    assert close(pg_of(it, it['ch'][1]['pts'][0])['x'], 32, 1e-3)
    assert st.commit()
    st.undo()
    assert len(st.obj_by_id('I')['ch']) == 1
    print('ok erase frames smaller than the old sample spacing and frames inside one segment cut reliably (20/20)')


def test_scissors_open_end():
    """Schere am offenen Linienende: kein Schnitt, kein Verlaufsschritt und keine Meldung „Linie geteilt.“ mehr."""
    reset_lang()
    st = M.AppState()
    it = item('I', 10, 10, '1:1', [path('l', [P(0, 0), P(50, 0)])])
    st.page()['objs'].append(it)
    st.commit()
    before = json.dumps(it)
    assert M.erase_click(st, {'x': 10.3, 'y': 10}, 0.1) is None          # am Anfang
    assert M.erase_click(st, {'x': 59.9, 'y': 10}, 0.1) is None          # am Ende
    assert json.dumps(it) == before and not st.commit()
    # geschlossene Linie nahe einem Ankerpunkt wird weiterhin geöffnet
    ring = item('R', 100, 10, '1:1', [path('r', [P(0, 0), P(20, 0), P(20, 20), P(0, 20)], True)])
    st.page()['objs'].append(ring)
    st.commit()
    assert M.erase_click(st, {'x': 100.2, 'y': 10.2}, 0.1) == I18N.t(M.SPLIT_MSG) and not ring['ch'][0]['closed']
    st.undo()
    # im Fenster: Klick am Linienende ändert nichts, mitten auf der Linie teilt mit Meldung
    w = make_window(st)
    cv = w.canvas
    w.set_tool('erase')
    h0 = st.hidx
    w.last_toast = ''
    click(cv, (10.2, 10))
    it = st.obj_by_id('I')
    assert st.hidx == h0 and w.last_toast == '' and len(it['ch']) == 1, (st.hidx, h0, w.last_toast)
    click(cv, (35, 10))
    assert len(it['ch']) == 2 and w.last_toast == 'Linie geteilt.' and st.hidx == h0 + 1
    cv.undo()
    pump()
    assert len(st.obj_by_id('I')['ch']) == 1
    close_window(w)
    print('ok scissors at an open line end change nothing and show no toast; mid-line split still works, undo')


if __name__ == '__main__':
    test_js_parity()
    test_snap_drag()
    test_bend_only_segment()
    test_new_item_outside()
    test_live_mirror()
    test_detach()
    test_erase_tool()
    test_erase_mirror_off()
    test_clipped_base()
    test_js_number_format()
    test_flip_rotate_live_mirror()
    test_erase_small_frames()
    test_scissors_open_end()
    reset_lang()
    print('Bildschirmfotos:')
    for s in SHOTS:
        print('  ' + s)
    print('test_bearbeiten: ALLE TESTS BESTANDEN')
