"""Gefäß aus mehreren Teilen: Profilteile mit gestrichelten Lücken (vesselParts/vesselSig/vesselCore), Funde zu einem Gefäß
verbinden (joinVessels), Innenseite als Parallelkurve (offsetPath), Vorzeichnung in einen Fund (Bildmitte rastet an der
Achse ein), Hinweis beim Zeichnen in ein Gefäß, DXF-Export/-Import (Menü, Drag & Drop, DWG-Hinweis).
python native/tests/test_gefaess.py
Echte QApplication, kein app.exec(), keine modalen Dialoge (QInputDialog/QMessageBox/QFileDialog ersetzt), Fenster außerhalb
des Bildschirms. Bildschirmfotos im Scratch-Ordner native_test\\gefaess."""
import copy
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)

from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, QSettings, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QDropEvent, QKeyEvent, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QScrollArea  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
app = QApplication.instance() or QApplication(sys.argv)
app.setOrganizationName('PotteryDrawerTest')
app.setApplicationName('PotteryDrawerTest')

import jsharness as JH  # noqa: E402
from scherben import dxf as DXF, geom as G, i18n as I18N, model as M  # noqa: E402
from scherben import mainwindow as W  # noqa: E402

try:
    import ezdxf  # noqa: E402
except Exception:          # nur für die Tests
    ezdxf = None

OUT = os.environ.get('PD_GEFAESS_OUT', r'C:\Users\meure\AppData\Local\Temp\claude\3d248684002284a3\738d1da2-c391-44aa-ba96-72952b0d556a'
                     r'\scratchpad\native_test\gefaess')
os.makedirs(OUT, exist_ok=True)
TMP = tempfile.mkdtemp(prefix='pd_gefaess_')
L, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
NOMOD, ALT = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.AltModifier
SHOTS = []
DXF_JS = os.path.join(JH.ROOT, 'js', 'dxf.js').replace('\\', '/')


# ---------------------------------------------------------------- Hilfen
def pump(n=4):
    for _ in range(n):
        app.processEvents()


def _mouse(cv, typ, p, button, buttons, mods):
    q = cv.to_screen({'x': p[0], 'y': p[1]})
    QApplication.sendEvent(cv, QMouseEvent(typ, q, QPointF(cv.mapToGlobal(q.toPoint())), button, buttons, mods))


def click(cv, p, mods=NOMOD):
    _mouse(cv, QEvent.Type.MouseMove, p, NO, NO, mods)
    _mouse(cv, QEvent.Type.MouseButtonPress, p, L, L, mods)
    _mouse(cv, QEvent.Type.MouseButtonRelease, p, L, NO, mods)
    pump(2)


def press_move(cv, a, b, mods=NOMOD, steps=6):
    """Drücken ohne Umschalttasten, Ziehen mit mods (Alt beim Drücken eines Punktes zieht sonst neue Griffe)."""
    _mouse(cv, QEvent.Type.MouseMove, a, NO, NO, NOMOD)
    _mouse(cv, QEvent.Type.MouseButtonPress, a, L, L, NOMOD)
    for i in range(1, steps + 1):
        _mouse(cv, QEvent.Type.MouseMove, (a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps), NO, L, mods)
    pump(1)


def release(cv, b, mods=NOMOD):
    _mouse(cv, QEvent.Type.MouseButtonRelease, b, L, NO, mods)
    pump(2)


def drag(cv, a, b, mods=NOMOD, steps=6):
    press_move(cv, a, b, mods, steps)
    release(cv, b, mods)


def key(cv, k, text=''):
    QApplication.sendEvent(cv, QKeyEvent(QEvent.Type.KeyPress, k, NOMOD, text))
    pump(2)


def make_window(st=None, w_=1500, h_=950):
    w = W.MainWindow(st or M.AppState(), autosave_path=None)
    w.resize(w_, h_)
    w.show()
    w.move(-32000, -32000)          # außerhalb des Bildschirms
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


def mirror_x(c):
    c = copy.deepcopy(c)
    for q in c['pts']:
        q['x'], q['ix'], q['ox'] = -q['x'], -q['ix'], -q['ox']
    return c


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


class Uids:
    """Gleiche ID-Folge wie der JS-Stub (u1, u2, …), damit auch neue IDs und vsig vergleichbar sind."""

    def __init__(self):
        self.n = 0
        self.orig = M.uid

    def __enter__(self):
        def nxt():
            self.n += 1
            return 'u%d' % self.n
        M.uid = nxt
        return self

    def __exit__(self, *_a):
        M.uid = self.orig


def gens(it, dashed=None):
    return [c for c in it['ch'] if c.get('gen') and (dashed is None or (c.get('dash') == 'dashed') == dashed)]


# ---------------------------------------------------------------- Testdaten: Rand- und Bodenscherbe
def rim_part(cid='rim'):
    """Randscherbe als geschlossener Schnitt (außen links, Achse rechts)."""
    return path(cid, [P(0, 0), P(6, 0), P(5.5, 3), P(0, 16, 1.5, -5, -1.5, 5), P(-4, 30), P(-9.5, 30), P(-5.5, 16, -1.5, 5, 1.5, -5)],
                True)


def base_part(cid='base', dy=48):
    """Bodenscherbe als geschlossener Schnitt; der Boden reicht über die Achse (x = 30 bei Ø 6 cm)."""
    return path(cid, [P(-13, dy), P(-8, dy), P(-5, dy + 12, 0, -4, 0, 0), P(36, dy + 12), P(36, dy + 17), P(-10, dy + 17),
                      P(-11, dy + 6, 0.5, 4, -0.5, -4)], True)


def body_line(cid='body'):
    """Offene Linie (nur Außenkontur) zwischen Rand und Boden."""
    return path(cid, [P(-10.5, 34), P(-12, 40, 0, -2, 0, 2), P(-12.5, 43)])


def vessel_cases():
    v1 = item('V1', 40, 50, '1:2', [path('stray', [P(-30, 0), P(-30, 20)]), rim_part(), base_part()], dia=6, vparts=['base'])
    v2 = copy.deepcopy(v1)
    v2['id'] = 'V2'
    v2['ch'] = [mirror_x(c) for c in v2['ch']]
    v2['profRight'] = True
    v3 = item('V3', 60, 60, '1:3', [rim_part(), body_line(), base_part(), path('loose', [P(40, 0), P(40, 9)]),
                                    path('g', [P(0, 0), P(1, 1)], gen='other'), path('one', [P(5, 5)])],
              dia=6.5, diaUnsure=True, vparts=['body', 'base', 'missing', 'g', 'one', 'rim'])
    v4 = item('V4', 30, 40, '2:3', [rim_part()], dia=8)                                  # ein Teil: wie bisher
    v5 = item('V5', 30, 40, '1:1', [path('o1', [P(0, 0), P(-5, 20, 1, -6, -1, 6), P(-6, 28)]),
                                    path('o2', [P(-8, 36), P(-7, 50), P(25, 52)])], dia=5, vparts=['o2'])   # offene Linien
    v6 = copy.deepcopy(v1)
    v6['id'] = 'V6'
    v6['diaUnsure'] = True
    v6['vparts'] = ['base', 'stray']                                      # „stray“ ist ein Teil (lag neben dem Rand)
    return [v1, v2, v3, v4, v5, v6]


def join_case(kind):
    """A: Randscherbe mit Achse (1:2, oben); B: Bodenscherbe (1:3) mit/ohne Achse, mit Bild und Fläche ohne Strich."""
    a = item('A', 60, 40, '1:2', [rim_part()], dia=6, no='12')
    bch = [base_part('b1', 0), path('fill', [P(0, 0), P(5, 0), P(5, 5)], True, stroke='none', fill='#cccccc'),
           {'id': 'img', 't': 'img', 'asset': 'x', 'x': -20, 'y': -5, 'w': 30, 'h': 20, 'rot': 10, 'opacity': 1, 'role': 'vorlage',
            'name': 'b.png', 'clipX': {'x': 0, 'side': 'left'}}]
    b = item('B', 95, 100, '1:3', bch, no='13')
    build = ['A']
    if kind in ('axis', 'axis_off'):
        b['dia'] = 6
        build.append('B')
    if kind == 'axis_off':
        a['mirrorLive'] = False
    if kind == 'none':
        build = []
    return {'objs': [b, a], 'sel': ['B', 'A'], 'build': build, 'prof': {'A': 'rim', 'B': 'b1'}}


def offset_cases():
    with_axis = item('W', 50, 50, '1:2', [rim_part(), path('out', [P(0, 0), P(-5.5, 16, 1.5, -5, -1.5, 5), P(-9.5, 30)])], dia=6)
    no_axis = item('N', 50, 50, '1:1', [path('c', [P(0, 0), P(20, 0, 0, 0, 0, 8), P(20, 20), P(0, 20)], True),
                                        path('o', [P(0, 0), P(10, 5, -3, -3, 3, 3), P(20, 0)], dash='dotted', width=0.35,
                                             stroke='#c0392b')])
    return [(with_axis, 'out', 4, 'rim'), (with_axis, 'rim', 2.5, 'rim'), (no_axis, 'o', 3, None), (no_axis, 'c', 4, None)]


# ---------------------------------------------------------------- 1. Parität mit js/app.js
JS_FUNCS = ['num', 'de', 'clone', 'parseScale', 'fmtScale', 'isc', 'toPage', 'toLocal', 'imgCorners', 'childBBox', 'isVorlage',
            'itemBBoxLocal', 'itemBBox', 'childById', 'objById', 'selObjs', 'newPath', 'vesselRefs', 'vesselParts', 'vesselSig',
            'vesselProfile', 'vesselCore', 'syncVessels', 'joinVessels', 'offsetPath', 'labelText', 'labelPos', 'captionText',
            'layout', 'anchorY', 'scalePhrase', 'si', 'refScale', 'anchorX', 'cols', 'showsRadius', 'boundarySegs', 'pagePath',
            'exportDxf']


def js_run(inp):
    src = JH.app_src()
    script = ("const fs = require('fs'); const G = require(" + json.dumps(JH.GEOM_JS) + ").G;\n"
              "var PD = { DXF: require(" + json.dumps(DXF_JS) + ").DXF };\n"
              "var S = { doc: null, pi: 0, snap: true, sel: { ids: [], child: null, anchors: [] }, "
              "style: { stroke: '#1a1a1a', width: 0.5, fill: 'none', dash: 'solid' } };\n"
              "var SI = null, TOASTS = [], UIDN = 0, SC = null, BLOB = null, BLOBNAME = null; const MINW = 10;\n"
              "function page() { return S.doc.pages[S.pi]; } function toast(m) { TOASTS.push(m); } function commit() { syncVessels(); }\n"
              "function uid() { UIDN++; return 'u' + UIDN; } function selChild() { return SC; }\n"
              "function download(b, n) { BLOB = b; BLOBNAME = n; }\n" + JH.prelude(src) +
              '\n'.join(JH.extract_js(src, n) for n in JS_FUNCS) + """
(async function () {
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = { vessels: [], sigs: [], profs: [], joins: [], offsets: [], dxf: [] };
function setDoc(objs) { var d = clone(inp.doc); d.pages[0].objs = objs; S.doc = d; S.pi = 0; SI = null; }
// vesselCore mit Teilen und Lücken
inp.vessels.forEach(function (v) {
  UIDN = 0; setDoc([clone(v)]); var it = page().objs[0], prof = vesselProfile(it);
  var sig0 = vesselSig(it, prof), ok = vesselCore(it, prof);
  out.vessels.push([ok, prof.id, sig0, clone(it)]);
});
// vesselProfile: gewählte Linie ist ein Teil -> Hauptprofil; sonst wird sie das Profil
inp.profSel.forEach(function (q) {
  setDoc([clone(q.it)]); var it = page().objs[0]; SC = q.sel ? { item: it, ch: childById(it, q.sel) } : null;
  out.profs.push(vesselProfile(it).id); SC = null;
});
// joinVessels
inp.joins.forEach(function (j) {
  UIDN = 0; TOASTS = []; setDoc(clone(j.objs));
  j.build.forEach(function (id) { var it = objById(id); vesselCore(it, childById(it, j.prof[id])); });
  S.sel = { ids: j.sel.slice(), child: null, anchors: [] };
  joinVessels();
  out.joins.push([clone(page().objs), clone(S.sel), TOASTS.slice()]);
});
// offsetPath
inp.offsets.forEach(function (o) {
  UIDN = 0; setDoc([clone(o.it)]); var it = page().objs[0];
  if (o.build) vesselCore(it, childById(it, o.build));
  out.offsets.push(offsetPath(it, childById(it, o.c), o.d));
});
// exportDxf (Auswahl und ganze Tafel)
for (const e of inp.dxf) {
  TOASTS = []; BLOB = null; setDoc(clone(e.objs)); S.doc.pages[0].showFrame = true;
  S.sel = { ids: e.sel.slice(), child: null, anchors: [] };
  exportDxf();
  out.dxf.push([BLOB ? await BLOB.text() : null, BLOBNAME, TOASTS.slice()]);
}
process.stdout.write(JSON.stringify(out));
})();
""")
    return JH.run(script, inp)


def dxf_case_objs():
    """Tafel mit zwei Funden (einer mit Achse, gestricheltem und gepunktetem Strich, Bild) und einem Textobjekt."""
    a = item('A', 60, 60, '1:2', [rim_part(), path('d', [P(10, 0), P(20, 5)], dash='dotted', width=0.35)], dia=6, no='510')
    b = item('B', 140, 120, '1:3', [base_part('b1', 0), {'id': 'im', 't': 'img', 'asset': 'x', 'x': 0, 'y': 0, 'w': 10, 'h': 8,
                                                         'rot': 0, 'opacity': 1, 'role': 'foto'}], no='')
    tx = {'id': 'T', 'type': 'text', 'x': 30, 'y': 200, 'text': 'Grube 4 – Ä', 'size': 9, 'rot': 12}
    return [a, b, tx]


def test_js_parity():
    if not JH.node():
        print('WARN: node fehlt – JS-Parität übersprungen')
        return None
    reset_lang()
    st0 = M.AppState()
    doc = copy.deepcopy(st0.doc)
    doc['pages'][0]['objs'] = []
    doc['pages'][0]['title'] = 'Keramik aus Grube 4'
    vessels = vessel_cases()
    prof_sel = [{'it': vessels[0], 'sel': 'base'}, {'it': vessels[0], 'sel': 'stray'}, {'it': vessels[0], 'sel': None},
                {'it': vessels[2], 'sel': 'body'}, {'it': vessels[2], 'sel': 'loose'}]
    joins = [join_case(k) for k in ('axis', 'noaxis', 'axis_off', 'none')]
    offs = offset_cases()
    dxf_cases = [{'objs': dxf_case_objs(), 'sel': ['A', 'B']}, {'objs': dxf_case_objs(), 'sel': []},
                 {'objs': dxf_case_objs(), 'sel': ['T']}]
    js = js_run({'doc': doc, 'vessels': vessels, 'profSel': prof_sel, 'joins': joins,
                 'offsets': [{'it': o[0], 'c': o[1], 'd': o[2], 'build': o[3]} for o in offs], 'dxf': dxf_cases})

    def fresh(objs):
        st = M.AppState(copy.deepcopy(doc))
        st.page()['objs'] = objs
        st.commit()
        return st
    # vesselCore
    n_dashed = []
    for v, (jok, jpid, jsig, jit) in zip(vessels, js['vessels']):
        with Uids():
            st = M.AppState(copy.deepcopy(doc))
            it = copy.deepcopy(v)
            st.page()['objs'] = [it]
            prof = M.vessel_profile(st, it)
            sig0 = M.vessel_sig(it, prof)
            ok = M.vessel_core(st, it, prof)
        assert ok == jok and prof['id'] == jpid, (v['id'], ok, prof['id'], jok, jpid)
        assert sig0 == jsig, (v['id'], sig0, jsig)
        same(it, jit, v['id'])
        n_dashed.append(len(gens(it, True)))
    # Lücken: V1/V2 eine Lücke (außen, innen, Gegenseite), V3 zwei Lücken, V4 keine, V5 offene Linien (ohne Innenlinie)
    assert n_dashed == [3, 3, 6, 0, 2, 3], n_dashed
    v1 = js['vessels'][0][3]
    assert M.child_by_id(v1, 'base')['clipX'] == {'x': 30, 'side': 'left'} and 'clipX' not in M.child_by_id(v1, 'rim')
    assert M.child_by_id(js['vessels'][1][3], 'base')['clipX'] == {'x': -30, 'side': 'right'}
    # Signatur: ein Teil -> unverändert (5 Einträge), mit Teilen -> Liste [[id, pts, closed], …] angehängt
    s4 = json.loads(js['vessels'][3][2])
    assert len(s4) == 5 and s4[2] == 8
    s1 = json.loads(js['vessels'][0][2])
    assert len(s1) == 6 and [x[0] for x in s1[5]] == ['base'] and s1[5][0][2] is True
    assert [x[0] for x in json.loads(js['vessels'][2][2])[5]] == ['body', 'base']
    # vesselProfile
    pr = []
    for q in prof_sel:
        st = M.AppState(copy.deepcopy(doc))
        it = copy.deepcopy(q['it'])
        st.page()['objs'] = [it]
        if q['sel']:
            st.sel = {'ids': [it['id']], 'child': {'item': it['id'], 'id': q['sel']}, 'anchors': [], 'seg': None}
        pr.append(M.vessel_profile(st, it)['id'])
    assert pr == js['profs'], (pr, js['profs'])
    # joinVessels
    for j, (jobjs, jsel, jtoasts) in zip(joins, js['joins']):
        with Uids():
            st = M.AppState(copy.deepcopy(doc))
            st.page()['objs'] = copy.deepcopy(j['objs'])
            for oid in j['build']:
                it = st.obj_by_id(oid)
                M.vessel_core(st, it, M.child_by_id(it, j['prof'][oid]))
            st.sel = {'ids': list(j['sel']), 'child': None, 'anchors': [], 'seg': None}
            msg = M.join_vessels(st)
        same(st.page()['objs'], jobjs, 'join')
        assert st.sel['ids'] == jsel['ids'] and [msg] == jtoasts, (msg, jtoasts)
    ja = js['joins'][0][0]
    assert len(ja) == 1 and ja[0]['id'] == 'A' and len(ja[0]['vparts']) == 1 and len(gens(ja[0], True)) == 3
    assert js['joins'][3][2] == ['Bitte zuerst beim oberen Fund „Achse & Spiegelung erzeugen“.'] and len(js['joins'][3][0]) == 2
    # offsetPath
    for (it0, cid, d, build), jnp in zip(offs, js['offsets']):
        with Uids():
            st = M.AppState(copy.deepcopy(doc))
            it = copy.deepcopy(it0)
            st.page()['objs'] = [it]
            if build:
                M.vessel_core(st, it, M.child_by_id(it, build))
            np_ = M.offset_path(st, it, M.child_by_id(it, cid), d)
        same(np_, jnp, 'offset ' + cid)
    # exportDxf: byte-gleich, gleicher Name und gleiche Meldung
    texts = []
    for e, (jtxt, jname, jtoasts) in zip(dxf_cases, js['dxf']):
        st = fresh(copy.deepcopy(e['objs']))
        st.page()['showFrame'] = True
        st.sel = {'ids': list(e['sel']), 'child': None, 'anchors': [], 'seg': None}
        r = M.dxf_export_data(st)
        txt = DXF.build(r['data'])
        name = M.dxf_export_name(st, r['real'])
        assert txt == jtxt, 'DXF-Export weicht vom Browser ab'
        assert name == jname and [M.dxf_export_message(name, r['real'], r['skipped_img'])] == jtoasts, (name, jname, jtoasts)
        texts.append(txt)
    assert js['dxf'][0][1] == 'Funde_1.dxf' and js['dxf'][1][1] == 'Tafel_1.dxf' and js['dxf'][2][1] == 'Tafel_1.dxf'
    with open(os.path.join(TMP, 'web_export.dxf'), 'w', encoding='utf-8', newline='') as f:
        f.write(texts[1])
    print('ok js parity: vesselCore with parts and gaps (%d vessels: rim+base, profRight, diaUnsure, 3 parts, single, open lines), '
          'vesselSig, vesselProfile (%d), joinVessels (%d), offsetPath (%d), exportDxf byte-identical (%d)'
          % (len(vessels), len(prof_sel), len(joins), len(offs), len(dxf_cases)))
    return texts[1]


# ---------------------------------------------------------------- 2. „Gehört zum Gefäßprofil“, Lücken, live
def parts_state():
    st = M.AppState()
    v = item('V', 70, 60, '1:2', [rim_part(), base_part()], dia=6, no='7')
    st.page()['objs'].append(v)
    M.vessel_core(st, v, M.child_by_id(v, 'rim'))
    st.commit()
    return st, v


def sel_child(st, it, cid):
    st.sel = {'ids': [it['id']], 'child': {'item': it['id'], 'id': cid}, 'anchors': [], 'seg': None}


def test_parts_checkbox():
    reset_lang()
    st, v = parts_state()
    w = make_window(st)
    cv = w.canvas
    w.set_tool('direct')
    assert not gens(v, True)
    sel_child(st, v, 'rim')                              # beim Profil selbst kein Kästchen
    w.panel.refresh(True)
    pump()
    assert 'vpart' not in w.panel.fields
    sel_child(st, v, 'base')
    w.panel.refresh(True)
    pump()
    cb = w.panel.fields['vpart']
    assert cb.text() == 'Gehört zum Gefäßprofil' and not cb.isChecked()
    assert cb.toolTip().startswith('Diese Linie zählt zum Profil:')
    h0 = st.hidx
    cb.setChecked(True)
    pump()
    assert v['vparts'] == ['base'] and st.hidx == h0 + 1
    assert len(gens(v, True)) == 3 and M.child_by_id(v, 'base')['clipX']['x'] == 30
    ref = copy.deepcopy(v)
    M.vessel_core(M.AppState(), ref, M.child_by_id(ref, 'rim'))
    same([c['pts'] for c in gens(ref)], [c['pts'] for c in gens(v)])
    shot(cv, 'parts_checked.png')
    w.panel.refresh(True)
    pump()
    sa = w.panel.findChild(QScrollArea)
    if sa:
        sa.ensureWidgetVisible(w.panel.fields['vpart'])
    shot(w.panel, 'parts_checkbox_panel.png')
    # live: Bodenpunkt verschieben -> Lücke und Gegenseite folgen
    base = M.child_by_id(v, 'base')
    a = M.to_page(v, base['pts'][0])
    dashed0 = copy.deepcopy([c['pts'] for c in gens(v, True)])
    drag(cv, (a['x'], a['y']), (a['x'] - 3, a['y'] - 2), ALT)
    base = M.child_by_id(v, 'base')
    assert abs(M.to_page(v, base['pts'][0])['x'] - (a['x'] - 3)) < 1e-6
    dashed1 = [c['pts'] for c in gens(v, True)]
    assert dashed1 != dashed0 and v['vsig'] == M.vessel_sig(v, M.child_by_id(v, 'rim'))
    ref = copy.deepcopy(v)
    ref['vsig'] = ''
    M.vessel_core(M.AppState(), ref, M.child_by_id(ref, 'rim'))
    same([c['pts'] for c in gens(ref)], [c['pts'] for c in gens(v)])
    shot(cv, 'parts_live_after_drag.png')
    # abwählen: keine Lücken mehr
    sel_child(st, v, 'base')
    w.panel.refresh(True)
    pump()
    w.panel.fields['vpart'].setChecked(False)
    pump()
    # Regression: der frühere Teil wird nicht mehr an der alten Achse abgeschnitten (clipX entfällt, wie im Browser)
    assert v['vparts'] == [] and not gens(v, True) and 'clipX' not in M.child_by_id(v, 'base')
    # ohne Live-Spiegelung baut das Kästchen direkt neu auf
    v['mirrorLive'] = False
    st.commit()
    sel_child(st, v, 'base')
    w.panel.refresh(True)
    pump()
    w.panel.fields['vpart'].setChecked(True)
    pump()
    assert v['vparts'] == ['base'] and len(gens(v, True)) == 3
    # rückgängig
    cv.undo()
    pump()
    v = st.obj_by_id('V')
    assert v['vparts'] == [] and not gens(v, True)
    # Herauslösen entfernt die ID aus vparts; re_id bildet sie ab
    v['vparts'] = ['base']
    v['mirrorLive'] = True
    st.commit()
    c2 = M.re_id(copy.deepcopy(v))
    assert c2['vparts'][0] == next(c['id'] for c in c2['ch'] if c['pts'] == M.child_by_id(v, 'base')['pts'])
    assert 'clipX' in M.child_by_id(v, 'base')
    M.detach_child(st, v, M.child_by_id(v, 'base'))
    st.commit()
    assert v['vparts'] == [] and not gens(v, True)
    nb = st.obj_by_id(st.sel['ids'][0])
    assert not nb.get('vprof') and 'clipX' not in nb['ch'][0]          # herausgelöster Boden: nicht mehr abgeschnitten
    # Profil herauslösen: der verbleibende Teil hat keine Achse mehr und wird nicht mehr abgeschnitten
    st2, v2 = parts_state()
    M.toggle_vpart(st2, v2, M.child_by_id(v2, 'base'), True)
    st2.commit()
    assert 'clipX' in M.child_by_id(v2, 'base')
    M.detach_child(st2, v2, M.child_by_id(v2, 'rim'))
    st2.commit()
    assert not v2.get('vprof') and 'clipX' not in M.child_by_id(v2, 'base')
    # Profil gelöscht (syncVessels): übrige Teile ebenfalls frei
    st3, v3 = parts_state()
    M.toggle_vpart(st3, v3, M.child_by_id(v3, 'base'), True)
    st3.commit()
    v3['ch'] = [c for c in v3['ch'] if c.get('id') != 'rim']
    st3.commit()
    assert not v3.get('vprof') and 'clipX' not in M.child_by_id(v3, 'base')
    close_window(w)
    print('ok "Gehört zum Gefäßprofil": checkbox (not on the profile, tooltip), dashed gaps appear/disappear, clipX, live update '
          'after dragging a part, direct rebuild without live mirror, undo, detach/re_id keep vparts consistent')


# ---------------------------------------------------------------- 3. Zu einem Gefäß verbinden
def join_state(same_scale=True):
    st = M.AppState()
    a = item('A', 70, 50, '1:2', [rim_part()], dia=6, no='510')
    b = item('B', 105, 115, '1:2' if same_scale else '1:3', [base_part('b1', 0)], dia=6, no='511')
    st.page()['objs'] += [a, b]
    M.vessel_core(st, a, M.child_by_id(a, 'rim'))
    M.vessel_core(st, b, M.child_by_id(b, 'b1'))
    st.commit()
    return st, a, b


def test_join_button():
    reset_lang()
    st, a, b = join_state()
    w = make_window(st)
    cv = w.canvas
    st.select(['A'])
    w.panel.refresh(True)
    pump()
    assert 'join' not in w.panel.fields
    shot(cv, 'join_before.png')
    st.select(['B', 'A'])
    w.panel.refresh(True)
    pump()
    jb = w.panel.fields['join']
    assert jb.text() == 'Zu einem Gefäß verbinden' and jb.toolTip().startswith('Richtet die Funde an der gemeinsamen Achse aus')
    ax_a = M.vessel_refs(a)['axis']
    jb.click()
    pump(6)
    objs = st.page()['objs']
    assert len(objs) == 1 and objs[0]['id'] == 'A' and st.sel['ids'] == ['A']
    a = objs[0]
    assert len(a['vparts']) == 1 and M.child_by_id(a, a['vparts'][0])
    assert abs(M.vessel_refs(a)['axis'] - ax_a) < 1e-9
    assert len(gens(a, True)) == 3, [c['pts'] for c in gens(a, True)]
    assert w.last_toast.startswith('Zu einem Gefäß verbunden'), w.last_toast
    part = M.child_by_id(a, a['vparts'][0])
    assert part['clipX']['x'] == 30                        # Boden ist an der Achse abgeschnitten
    w.panel.refresh(True)
    pump()
    shot(cv, 'join_rim_base_dashed.png')
    cv.zoom_to(M.item_bbox(a, False))
    pump()
    shot(cv, 'join_rim_base_dashed_zoom.png')
    shot(w, 'join_rim_base_window.png')
    cv.undo()
    pump()
    assert len(st.page()['objs']) == 2
    # ohne Achse beim oberen Fund: Hinweis, nichts geändert
    st2 = M.AppState()
    st2.page()['objs'] += [item('X', 60, 50, '1:2', [rim_part()]), item('Y', 60, 120, '1:2', [base_part('y', 0)])]
    st2.commit()
    w2 = make_window(st2)
    st2.select(['X', 'Y'])
    w2.panel.refresh(True)
    pump()
    w2.panel.fields['join'].click()
    pump()
    assert len(st2.page()['objs']) == 2 and w2.last_toast == 'Bitte zuerst beim oberen Fund „Achse & Spiegelung erzeugen“.'
    close_window(w2)
    close_window(w)
    print('ok "Zu einem Gefäß verbinden": button only with >= 2 finds, aligns on the axis, one find with part + dashed gaps, '
          'undo, hint without axis')


# ---------------------------------------------------------------- 4. Innenseite erzeugen
def test_inner_side():
    reset_lang()
    st = M.AppState()
    v = item('V', 70, 60, '1:2', [rim_part(), path('out', [P(-14, 0), P(-19, 16, 1.5, -5, -1.5, 5), P(-23, 30)])], dia=6)
    st.page()['objs'].append(v)
    M.vessel_core(st, v, M.child_by_id(v, 'rim'))
    st.commit()
    w = make_window(st)
    w.set_tool('direct')
    sel_child(st, v, 'out')
    w.panel.refresh(True)
    pump()
    asked = []
    w.panel.prompt_text = lambda title, label, default='': asked.append((title, label, default)) or '3'
    btn = w.panel.fields['path_buttons2']['Innenseite erzeugen …']
    assert btn.toolTip().startswith('Erzeugt eine um die Wandstärke versetzte Parallelkurve')
    n = len(v['ch'])
    btn.click()
    pump()
    assert asked == [('Innenseite erzeugen', 'Wandstärke in mm (am Original):', '4')], asked
    idx = next(k for k, c in enumerate(v['ch']) if c['id'] == 'out')
    np_ = v['ch'][idx + 1]
    assert len(v['ch']) == n + 1 and st.sel['child']['id'] == np_['id'] and np_['fill'] == 'none' and not np_.get('gen')
    ax = M.to_local(v, {'x': M.vessel_refs(v)['axis'], 'y': 0})['x']
    src = M.child_by_id(v, 'out')
    assert abs(np_['pts'][0]['x'] - src['pts'][0]['x'] - 3) < 0.2 and np_['pts'][0]['x'] < ax       # zur Achse hin
    assert w.last_toast.startswith('Innenseite als Parallelkurve erzeugt')
    shot(w.canvas, 'inner_side.png')
    # Abbrechen / 0 mm: nichts
    w.panel.prompt_text = lambda *a, **k: None
    w.panel.refresh(True)
    pump()
    w.panel.fields['path_buttons2']['Innenseite erzeugen …'].click()
    w.panel.prompt_text = lambda *a, **k: '0'
    w.panel.fields['path_buttons2']['Innenseite erzeugen …'].click()
    pump()
    assert len(v['ch']) == n + 1
    close_window(w)
    print('ok "Innenseite erzeugen …": asks the wall thickness (default 4), inserts after the source towards the axis, selects it, toast')


# ---------------------------------------------------------------- 5. Vorzeichnung in den Fund, Bildmitte an der Achse
def make_png(name, w=600, h=400, dpi=300):
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (w, h), 'white')
    d = ImageDraw.Draw(im)
    d.ellipse([w * 0.2, h * 0.2, w * 0.8, h * 0.8], outline='black', width=6)
    d.line([0, h // 2, w, h // 2], fill='gray', width=3)
    p = os.path.join(TMP, name)
    im.save(p, dpi=(dpi, dpi)) if dpi else im.save(p)
    return p


def test_import_into_find():
    reset_lang()
    st, v = parts_state()
    w = make_window(st)
    cv = w.canvas
    png = make_png('boden.png')
    st.select(['V'])
    asked, dialogs = [], []
    w.ask = lambda title, text, buttons: asked.append((title, text, [b[1] for b in buttons])) or None
    orig = QFileDialog.getOpenFileNames
    QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: dialogs.append(1) or ([png], ''))
    try:
        w.cmd_import('vorlage')                           # Abbrechen: kein Dateidialog
        assert dialogs == [] and len(st.page()['objs']) == 1
        assert asked[0][0] == 'Vorzeichnung importieren' and asked[0][2] == ['Abbrechen', 'Neuer Fund', 'In den Fund']
        assert asked[0][1].startswith('In den ausgewählten Fund 7 einfügen')
        w.ask = lambda *a: 'fund'
        n = len(v['ch'])
        w.cmd_import('vorlage')
        pump()
        assert dialogs == [1] and len(st.page()['objs']) == 1 and len(v['ch']) == n + 1
        img = v['ch'][-1]
        assert img['t'] == 'img' and img['role'] == 'vorlage' and abs(img['w'] - 600 / 300 * 25.4) < 1e-3
        bl = M.item_bbox_local({'ch': v['ch'][:-1]}, True)
        assert abs(img['x'] + img['w'] / 2 - (bl['x0'] + bl['x1']) / 2) < 1e-9
        assert st.tool == 'direct' and st.show_vorlagen and st.sel['child']['id'] == img['id']
        assert w.last_toast.startswith('In Fund 7 eingefügt'), w.last_toast
        # „Neuer Fund“: wie bisher
        st.select(['V'])
        w.ask = lambda *a: 'neu'
        w.cmd_import('vorlage')
        pump()
        assert len(st.page()['objs']) == 2 and st.tool == 'pen'
        cv.undo()
        pump()
    finally:
        QFileDialog.getOpenFileNames = orig
    v = st.obj_by_id('V')
    # Schnittstelle ohne Dialog, Datei ohne dpi -> erfragte dpi
    nodpi = make_png('ohne_dpi.png', dpi=None)
    res = w.import_paths([nodpi], 'vorlage', dpi_override=150, target_item_id='V')
    assert len(res) == 1 and abs(res[0]['w'] - 600 / 150 * 25.4) < 1e-9 and res[0] is v['ch'][-1]
    cv.undo()
    pump()
    v = st.obj_by_id('V')
    img = next(c for c in v['ch'] if c.get('t') == 'img')
    # Bild mit der Direktauswahl ziehen: Mitte rastet an der Achse ein (rosa Hilfslinie), Alt = frei
    w.set_tool('direct')
    sel_child(st, v, img['id'])
    cv.refresh()
    pump()
    axis = M.vessel_refs(v)['axis']
    cx = M.to_page(v, {'x': img['x'] + img['w'] / 2, 'y': img['y'] + img['h'] / 2})
    grab = (cx['x'] + 3, cx['y'] + 4)                   # innerhalb des Bildes, abseits der Linien
    tgt = (grab[0] + (axis - cx['x']) + 1.0 * cv.px() * 4, grab[1] + 5)   # 4 px neben der Achse
    press_move(cv, grab, tgt)
    assert st.guides and st.guides[0]['x'] == axis, st.guides
    shot(cv, 'image_axis_snap_guide.png')
    release(cv, tgt)
    img = M.child_by_id(st.obj_by_id('V'), img['id'])
    assert abs(M.to_page(st.obj_by_id('V'), {'x': img['x'] + img['w'] / 2, 'y': 0})['x'] - axis) < 1e-9
    assert not st.guides
    cx = M.to_page(st.obj_by_id('V'), {'x': img['x'] + img['w'] / 2, 'y': img['y'] + img['h'] / 2})
    grab = (cx['x'] + 3, cx['y'] + 4)
    drag(cv, grab, (grab[0] + 4 * cv.px(), grab[1]), ALT)           # Alt: frei
    img = M.child_by_id(st.obj_by_id('V'), img['id'])
    off = M.to_page(st.obj_by_id('V'), {'x': img['x'] + img['w'] / 2, 'y': 0})['x'] - axis
    assert abs(off - 4 * cv.px()) < 1e-6, off
    close_window(w)
    print('ok pencil draft into a find: ask (Abbrechen / Neuer Fund / In den Fund), centred on the find, direct tool, toast, '
          'import_paths(target_item_id), image centre snaps to the vessel axis with a guide (Alt = free)')


# ---------------------------------------------------------------- 6. Hinweis beim Zeichnen ins Gefäß
def test_pen_hint():
    import time
    reset_lang()
    st, v = parts_state()
    w = make_window(st)
    cv = w.canvas
    st.select(['V'])
    w.set_tool('pen')
    st.select(['V'])
    b = M.item_bbox(v, True)
    w.toast_log.clear()
    click(cv, (b['x0'] + 2, b['y0'] + 6))
    time.sleep(0.4)
    click(cv, (b['x0'] + 6, b['y0'] + 12))
    key(cv, Qt.Key.Key_Return)
    pump()
    assert len([c for c in v['ch'] if not c.get('gen')]) == 3
    assert w.last_toast.startswith('Neue Linie im Gefäß: Soll sie mitgespiegelt werden'), w.toast_log
    # ohne Gefäß kein Hinweis
    st.page()['objs'].append(item('Z', 150, 200, '1:1', [path('z', [P(0, 0), P(10, 0)])]))
    st.commit()
    st.select(['Z'])
    w.toast_log.clear()
    click(cv, (152, 203))
    time.sleep(0.4)
    click(cv, (158, 206))
    key(cv, Qt.Key.Key_Return)
    pump()
    assert len(st.obj_by_id('Z')['ch']) == 2 and not any(m.startswith('Neue Linie im Gefäß') for m in w.toast_log), w.toast_log
    close_window(w)
    print('ok pen hint: a new line drawn into a vessel shows the "Gehört zum Gefäßprofil" hint, not in a plain find')


# ---------------------------------------------------------------- 7. DXF
def dxf_state():
    st = M.AppState()
    st.page()['objs'] = dxf_case_objs()
    st.page()['showFrame'] = True
    st.page()['title'] = 'Keramik aus Grube 4'
    M.vessel_core(st, st.obj_by_id('A'), M.child_by_id(st.obj_by_id('A'), 'rim'))
    st.commit()
    return st


def check_ezdxf(p):
    if ezdxf is None:
        return 'ezdxf fehlt'
    doc = ezdxf.readfile(p)
    aud = doc.audit()
    assert not aud.has_errors, [str(e) for e in aud.errors]
    return sorted({e.dxf.layer for e in doc.modelspace()})


def test_dxf_export():
    reset_lang()
    st = dxf_state()
    w = make_window(st)
    a = st.obj_by_id('A')
    st.select(['A', 'B'])
    p1 = os.path.join(TMP, 'auswahl.dxf')
    assert w.export_dxf(p1)
    with open(p1, 'rb') as f:
        raw = f.read()
    assert b'\r\n' not in raw
    res = DXF.parse(raw.decode('utf-8'))
    layers = sorted({q['layer'] for q in res['paths']})
    assert layers == ['Fund 510', 'Fund B'], layers
    assert len(res['paths']) == len([c for c in a['ch'] if c['t'] == 'path']) + 1 and not res['texts']
    rim = M.child_by_id(a, 'rim')
    s = M.isc(a)
    q0 = res['paths'][0]['pts'][0]
    assert abs(q0['x'] - (rim['pts'][0]['x'] + a['x'] / s)) < 1e-5 and abs(q0['y'] - (rim['pts'][0]['y'] + a['y'] / s)) < 1e-5
    assert w.last_toast == 'DXF exportiert (ausgewählte Funde in Originalgröße): auswahl.dxf Bilder sind im DXF nicht enthalten.', \
        w.last_toast
    ez1 = check_ezdxf(p1)
    # ganze Tafel
    st.select([])
    p2 = os.path.join(TMP, 'tafel.dxf')
    assert w.export_dxf(p2)
    with open(p2, encoding='utf-8') as f:
        res2 = DXF.parse(f.read())
    l2 = sorted({q['layer'] for q in res2['paths']} | {q['layer'] for q in res2['texts']})
    assert l2 == ['Beschriftung', 'Fund 510', 'Fund B', 'Rahmen', 'Text'], l2
    tx = [q for q in res2['texts'] if q['layer'] == 'Text'][0]
    assert tx['text'] == 'Grube 4 – Ä' and abs(tx['x'] - 30) < 1e-6 and abs(tx['y'] - 200) < 1e-6
    assert any(q['text'].startswith('510') for q in res2['texts'] if q['layer'] == 'Beschriftung'), res2['texts']
    assert w.last_toast.startswith('DXF exportiert (Tafel im Papiermaß): tafel.dxf')
    ez2 = check_ezdxf(p2)
    # Menü: Dateidialog mit Vorschlag Funde_1.dxf / Tafel_1.dxf (übersetzt)
    names = []
    orig = QFileDialog.getSaveFileName

    def fake_save(parent, title, start, filt):
        names.append((os.path.basename(start), filt))
        return (os.path.join(TMP, 'menu_export'), filt)
    QFileDialog.getSaveFileName = staticmethod(fake_save)
    try:
        st.select(['A'])
        w.act_export_dxf.trigger()
        I18N.set_ui_lang('en')
        st.select([])
        w.act_export_dxf.trigger()
    finally:
        QFileDialog.getSaveFileName = orig
        reset_lang()
    assert [n[0] for n in names] == ['Funde_1.dxf', 'Plate_1.dxf'], names
    assert os.path.isfile(os.path.join(TMP, 'menu_export.dxf'))
    # leere Tafel: nichts zu exportieren
    w2 = make_window(M.AppState())
    w2.state.page()['showFrame'] = False
    w2.state.page()['captionAuto'] = False
    w2.state.page()['caption'] = ''
    assert not w2.export_dxf(os.path.join(TMP, 'leer.dxf')) and w2.last_toast == 'Nichts zu exportieren.'
    close_window(w2)
    close_window(w)
    print('ok DXF export: selection in actual size (layers per find, offsets), whole plate (Rahmen/Beschriftung/Text), '
          'image note, LF only, menu with default names, ezdxf audit %s / %s' % (ez1, ez2))


def make_ezdxf_file():
    doc = ezdxf.new('R2010')
    doc.header['$INSUNITS'] = 4
    msp = doc.modelspace()
    doc.layers.add('Profil')
    doc.layers.add('Achse')
    msp.add_lwpolyline([(0, 0), (-6, -15, 0.3), (-10, -30), (-4, -30), (0, -15), (5, 0)], close=True,
                       format='xyb', dxfattribs={'layer': 'Profil'})
    msp.add_line((40, 0), (40, -45), dxfattribs={'layer': 'Achse'})
    msp.add_line((0, 0), (80, 0), dxfattribs={'layer': 'Achse'})
    msp.add_arc((40, -45), 10, 180, 360, dxfattribs={'layer': 'Profil'})
    msp.add_circle((20, -20), 3, dxfattribs={'layer': 'Profil'})
    msp.add_spline([(-10, -30), (0, -38), (15, -42), (30, -45)], dxfattribs={'layer': 'Profil'})
    msp.add_text('Grube 4', height=3.5, dxfattribs={'layer': 'Text', 'rotation': 0}).set_placement((50, -10))
    msp.add_point((1, 1))
    p = os.path.join(TMP, 'ezdxf_profil.dxf')
    doc.saveas(p)
    return p


def test_dxf_import(web_txt):
    reset_lang()
    st = M.AppState()
    st.page()['scale'] = '1:2'
    st.commit()
    w = make_window(st)
    cv = w.canvas
    shown = []
    w.ask = lambda title, text, buttons: shown.append((title, text, buttons)) or 'ok'
    if ezdxf is not None:
        p = make_ezdxf_file()
        it = w.import_dxf(p)
        assert it and st.sel['ids'] == [it['id']] and st.tool == 'select' and it['scale'] == '1:2'
        layers = [c.get('layer') for c in it['ch']]
        assert set(layers) == {'Profil', 'Achse'} and len(it['ch']) == 6, layers
        texts = [o for o in st.page()['objs'] if o.get('type') == 'text']
        assert len(texts) == 1 and texts[0]['text'] == 'Grube 4'
        assert abs(texts[0]['size'] - round(3.5 * 0.5 / M.PT * 10) / 10) < 1e-9
        # Mitte des Inhalts in der Ansichtsmitte
        b = M.item_bbox(it, True)
        cx, cy = cv.view_center()
        assert abs((b['x0'] + b['x1']) / 2 - cx) < 1.0 and abs((b['y0'] + b['y1']) / 2 - cy) < 1.0
        assert w.last_toast.startswith('„ezdxf_profil.dxf“: 6 Linien und 1 Texte importiert (Originalmaß, dargestellt M. 1:2).'), w.last_toast
        assert 'Übersprungen: POINT' in w.last_toast
        cv.zoom_to(M.item_bbox(it, False))
        pump()
        shot(cv, 'dxf_import_ezdxf.png')
        cv.fit()
    # im Browser exportierte Tafel wieder einlesen
    if web_txt:
        pw = os.path.join(TMP, 'web_tafel.dxf')
        with open(pw, 'w', encoding='utf-8', newline='') as f:
            f.write(web_txt)
        n0 = len(st.page()['objs'])
        it2 = w.import_dxf(pw)
        ref = DXF.parse(web_txt)
        assert it2 and len(it2['ch']) == len(ref['paths'])
        assert len(st.page()['objs']) == n0 + 1 + len(ref['texts'])
        assert sorted({c['layer'] for c in it2['ch']}) == ['Fund 510', 'Fund B', 'Rahmen']
        shot(cv, 'dxf_import_web_plate.png')
    # Windows-1252 mit $DWGCODEPAGE
    ansi = os.path.join(TMP, 'ansi.dxf')
    body = DXF.build({'units': 'mm', 'paths': [{'pts': [G.pt(0, 0), G.pt(10, 0)], 'closed': False, 'layer': 'L'}],
                      'texts': [{'x': 0, 'y': 5, 'text': 'TEXTMARKE', 'size_mm': 3, 'rot_deg': 0, 'layer': 'T'}]})
    body = body.replace('TEXTMARKE', 'Gefäß Ä')
    body = body.replace('$ACADVER', '$DWGCODEPAGE\n  3\nANSI_1252\n  9\n$ACADVER', 1)
    with open(ansi, 'wb') as f:
        f.write(body.encode('cp1252'))
    w.import_dxf(ansi)
    assert any(o.get('text') == 'Gefäß Ä' for o in st.page()['objs'] if o.get('type') == 'text')
    # DWG: Hinweis statt Import
    n = len(st.page()['objs'])
    dwg = os.path.join(TMP, 'plan.dxf')
    with open(dwg, 'wb') as f:
        f.write(b'AC1032\x00\x00\x00binary')
    assert w.import_dxf(dwg) is None
    dwg2 = os.path.join(TMP, 'plan2.DWG')
    with open(dwg2, 'wb') as f:
        f.write(b'0\nSECTION\n')
    assert w.import_dxf(dwg2) is None
    assert len(shown) == 2 and shown[0][0] == 'DWG-Datei' and shown[0][1].startswith('DWG ist ein geschlossenes Autodesk-Format')
    assert shown[0][2] == [('ok', 'Verstanden')] and len(st.page()['objs']) == n
    # leere Datei
    empty = os.path.join(TMP, 'leer.dxf')
    with open(empty, 'w') as f:
        f.write('0\nSECTION\n2\nENTITIES\n0\nENDSEC\n0\nEOF\n')
    assert w.import_dxf(empty) is None and w.last_toast == 'In „leer.dxf“ wurden keine lesbaren Linien gefunden.'
    # Menü: Dateidialog
    orig = QFileDialog.getOpenFileName
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (ansi, ''))
    try:
        n = len(st.page()['objs'])
        w.act_import_dxf.trigger()
        assert len(st.page()['objs']) == n + 2
    finally:
        QFileDialog.getOpenFileName = orig
    # Drag & Drop einer .dxf auf die Zeichenfläche (echtes QDropEvent)
    n = len(st.page()['objs'])
    md = QMimeData()
    md.setUrls([QUrl.fromLocalFile(ansi)])
    pos = QPointF(cv.width() / 2, cv.height() / 2)
    ev = QDropEvent(pos, Qt.DropAction.CopyAction, md, NO, NOMOD)
    cv.dropEvent(ev)
    pump(6)
    assert len(st.page()['objs']) == n + 2 and w.last_toast.startswith('„ansi.dxf“: 1 Linien und 1 Texte importiert')
    # Drop auf das Fenster und .dwg über handle_drop
    w._handle_drop([dwg2])
    cv.handle_drop([dwg2])
    pump()
    assert len(shown) == 4
    close_window(w)
    print('ok DXF import: ezdxf file (layers, text size, centred, skipped summary), web-exported plate, cp1252 via $DWGCODEPAGE, '
          'DWG hint (magic and extension), empty file, menu, drag & drop on the canvas and the window')


# ---------------------------------------------------------------- 7b. Korrekturen aus der Durchsicht (Parität und Oberfläche)
def straight_vessel(hide_axis=False):
    """Gerade Wand (außen x = 0) bei Rand und Boden: die gestrichelte Lücke außen ist senkrecht; Achse bei lokal x = 30."""
    v = item('S', 40, 30, '1:1', [path('r', [P(0, 0), P(6, 0), P(6, 20), P(0, 20)], True),
                                  path('b', [P(0, 30), P(6, 30), P(6, 40), P(0, 40)], True)], dia=6, vparts=['b'])
    return v


def decode_samples():
    """(Name, Bytes): R2018-Datei (UTF-8, trotzdem $DWGCODEPAGE ANSI_1252), R2000-Datei in Windows-1252, UTF-8 ohne Codepage."""
    def dxf_txt(ver, text):
        return ('  0\nSECTION\n  2\nHEADER\n  9\n$ACADVER\n  1\n' + ver + '\n  9\n$DWGCODEPAGE\n  3\nANSI_1252\n  0\nENDSEC\n'
                '  0\nSECTION\n  2\nENTITIES\n  0\nTEXT\n  8\nT\n 10\n0\n 20\n0\n 40\n3\n  1\n' + text + '\n  0\nENDSEC\n  0\nEOF\n')
    out = [('r2018_utf8', dxf_txt('AC1032', 'Grube Ä öß').encode('utf-8')),
           ('r2007_utf8_crlf', dxf_txt('AC1021', 'Gefäß').replace('\n', '\r\n').encode('utf-8')),
           ('r2000_ansi', dxf_txt('AC1015', 'Gefäß Ä').encode('cp1252')),
           ('r2018_broken', dxf_txt('AC1032', 'Gefäß').encode('cp1252')),          # kein gültiges UTF-8 -> Windows-1252
           ('noheader', '  0\nSECTION\n  2\nENTITIES\n  0\nTEXT\n  1\nÄ\n  0\nENDSEC\n  0\nEOF\n'.encode('utf-8'))]
    if ezdxf is not None:
        d = ezdxf.new('R2018')
        d.modelspace().add_text('Grube Ä öß', height=3).set_placement((0, 0))
        p = os.path.join(TMP, 'r2018_ezdxf.dxf')
        d.saveas(p)
        with open(p, 'rb') as f:
            out.append(('ezdxf_r2018', f.read()))
    return out


def js_fixes_run(inp):
    import base64
    src = JH.app_src()
    funcs = ['num', 'clone', 'parseScale', 'isc', 'toPage', 'toLocal', 'childById', 'newPath', 'vesselRefs', 'vesselParts',
             'vesselSig', 'vesselProfile', 'vesselCore', 'syncVessels', 'detachChild', 'importDxf']
    script = ("const fs = require('fs'); const G = require(" + json.dumps(JH.GEOM_JS) + ").G;\n"
              "var CAPT = null; var PD = { DXF: { parse: function (t) { CAPT = t; return { paths: [], texts: [] }; } } };\n"
              "var S = { doc: null, pi: 0, snap: true, sel: { ids: [], child: null, anchors: [] }, "
              "style: { stroke: '#1a1a1a', width: 0.5, fill: 'none', dash: 'solid' } };\n"
              "var SI = null, TOASTS = [], UIDN = 0, SC = null; const MINW = 10;\n"
              "function page() { return S.doc.pages[S.pi]; } function toast(m) { TOASTS.push(m); } function commit() { syncVessels(); }\n"
              "function ask() { return Promise.resolve('ok'); }\n"
              "function uid() { UIDN++; return 'u' + UIDN; } function selChild() { return SC; }\n" + JH.prelude(src) +
              '\n'.join(('async ' if n == 'importDxf' else '') + JH.extract_js(src, n) for n in funcs) + """
(async function () {
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = { clip: [], refs: [], dec: [] };
function setDoc(objs) { var d = clone(inp.doc); d.pages[0].objs = objs; S.doc = d; S.pi = 0; }
inp.clip.forEach(function (k) {
  UIDN = 0; setDoc([clone(inp.vessel)]); var v = page().objs[0]; vesselCore(v, childById(v, 'rim')); commit();
  if (k === 'untick') { v.vparts = []; commit(); }
  else if (k === 'detach_part') detachChild(v, childById(v, 'base'));
  else if (k === 'detach_prof') detachChild(v, childById(v, 'rim'));
  else if (k === 'delete_prof') { v.ch = v.ch.filter(function (c) { return c.id !== 'rim'; }); commit(); }
  out.clip.push(clone(page().objs));
});
inp.refs.forEach(function (v0) {
  UIDN = 0; setDoc([clone(v0)]); var v = page().objs[0];
  if (v.vprofId) { vesselCore(v, childById(v, v.vprofId)); delete v.vprofId; }
  if (v.hideAxis) { v.ch.forEach(function (c) { if (c.gen && c.pts.length === 2 && Math.abs(c.pts[0].x - c.pts[1].x) < 1e-6 && c.dash !== 'dashed' && !v.done) { c.hidden = true; v.done = true; } }); delete v.done; delete v.hideAxis; }
  out.refs.push([vesselRefs(v), clone(v)]);
});
for (const d of inp.dec) {
  const b = Buffer.from(d[1], 'base64'), ab = b.buffer.slice(b.byteOffset, b.byteOffset + b.length);
  CAPT = null; TOASTS = []; setDoc([]);
  await importDxf({ name: d[0] + '.dxf', arrayBuffer: async function () { return ab; } });
  out.dec.push(CAPT);
}
process.stdout.write(JSON.stringify(out));
})();
""")
    return JH.run(script, inp), base64


def py_hide_axis(v):
    for c in v['ch']:
        if c.get('gen') and len(c['pts']) == 2 and abs(c['pts'][0]['x'] - c['pts'][1]['x']) < 1e-6 and c.get('dash') != 'dashed':
            c['hidden'] = True
            return


def test_review_fixes_parity():
    """Regression: clipX früherer Teile, Achse nicht aus Konturen/gestrichelten Lücken, DXF R2007+ bleibt UTF-8 — Python wie Browser."""
    if not JH.node():
        print('WARN: node fehlt – Paritätsteil übersprungen')
    reset_lang()
    st0 = M.AppState()
    doc = copy.deepcopy(st0.doc)
    doc['pages'][0]['objs'] = []
    vessel = item('V', 70, 60, '1:2', [rim_part(), base_part()], dia=6, no='7', vparts=['base'])
    clip_kinds = ['none', 'untick', 'detach_part', 'detach_prof', 'delete_prof']
    sv = straight_vessel()
    sv['vprofId'] = 'r'
    sv_hidden = copy.deepcopy(sv)
    sv_hidden['hideAxis'] = True
    single = item('Q', 40, 30, '1:1', [path('r', [P(0, 0), P(6, 0), P(6, 20), P(0, 20)], True)], dia=6, vprofId='r')
    refs_in = [sv, sv_hidden, single]
    samples = decode_samples()
    import base64
    if JH.node():
        js, _b = js_fixes_run({'doc': doc, 'vessel': vessel, 'clip': clip_kinds, 'refs': refs_in,
                               'dec': [[n, base64.b64encode(b).decode('ascii')] for n, b in samples]})
    else:
        js = None
    # 1. clipX
    py_clip = []
    for k in clip_kinds:
        with Uids():
            st = M.AppState(copy.deepcopy(doc))
            v = copy.deepcopy(vessel)
            st.page()['objs'] = [v]
            M.vessel_core(st, v, M.child_by_id(v, 'rim'))
            st.commit()
            if k == 'untick':
                v['vparts'] = []
                st.commit()
            elif k == 'detach_part':
                M.detach_child(st, v, M.child_by_id(v, 'base'))
                st.commit()
            elif k == 'detach_prof':
                M.detach_child(st, v, M.child_by_id(v, 'rim'))
                st.commit()
            elif k == 'delete_prof':
                v['ch'] = [c for c in v['ch'] if c.get('id') != 'rim']
                st.commit()
        objs = st.page()['objs']
        py_clip.append(objs)
        bases = [c for o in objs for c in o['ch'] if c.get('id') == 'base']
        assert len(bases) == 1, k
        assert ('clipX' in bases[0]) == (k == 'none'), (k, bases[0].get('clipX'))
    if js:
        for k, a, b in zip(clip_kinds, py_clip, js['clip']):
            same(a, b, 'clip ' + k)
    # 2. Achse
    py_refs = []
    for v0 in refs_in:
        with Uids():
            st = M.AppState(copy.deepcopy(doc))
            v = copy.deepcopy(v0)
            st.page()['objs'] = [v]
            pid = v.pop('vprofId', None)
            if pid:
                M.vessel_core(st, v, M.child_by_id(v, pid))
            if v.pop('hideAxis', None):
                py_hide_axis(v)
        py_refs.append((M.vessel_refs(v), v))
    vr = py_refs[0][1]
    vert_dashed = [c for c in gens(vr, True) if abs(c['pts'][0]['x'] - c['pts'][1]['x']) < 1e-6]
    assert vert_dashed, 'Testfall braucht eine senkrechte gestrichelte Lücke'
    assert abs(py_refs[0][0]['axis'] - 70) < 1e-9, py_refs[0][0]          # vorher: 100 (gespiegelte Kontur / Lücke)
    assert py_refs[1][0]['axis'] is None, py_refs[1][0]                     # Achse ausgeblendet -> keine Achse
    assert abs(py_refs[2][0]['axis'] - 70) < 1e-9, py_refs[2][0]          # ein Teil mit gerader Wand: vorher 100
    assert abs(py_refs[0][0]['rim'] - 30) < 1e-9
    if js:
        for (pr, pv), (jr, jv) in zip(py_refs, js['refs']):
            same(pr, jr, 'refs')
            same(pv, jv, 'refs item')
    # 3. Zeichensatz
    dec = {n: M.dxf_decode(b) for n, b in samples}
    assert 'Grube Ä öß' in dec['r2018_utf8'] and 'Gefäß' in dec['r2007_utf8_crlf'] and 'Gefäß Ä' in dec['r2000_ansi']
    assert 'Gefäß' in dec['r2018_broken'] and '\nÄ\n' in dec['noheader']
    if 'ezdxf_r2018' in dec:
        res = DXF.parse(dec['ezdxf_r2018'])
        assert [q['text'] for q in res['texts']] == ['Grube Ä öß'], res['texts']
    if js:
        for (n, _b2), jt in zip(samples, js['dec']):
            assert dec[n] == jt, (n, dec[n][:200], (jt or '')[:200])
    print('ok review fixes parity%s: clipX cleared for former parts (untick, detach part, detach profile, profile deleted), '
          'axis = first solid vertical gen line (straight wall + vertical dashed gap -> 70 not 100, hidden axis -> none), '
          'DXF R2007+ stays UTF-8 despite ANSI_1252 (%d samples%s)'
          % ('' if js else ' (python only)', len(samples), ', ezdxf R2018' if 'ezdxf_r2018' in dec else ''))


class FakeBox:
    """Ersatz für QMessageBox in MainWindow._handle_drop: klickt „Foto“."""
    Icon = W.QMessageBox.Icon
    StandardButton = W.QMessageBox.StandardButton
    ButtonRole = W.QMessageBox.ButtonRole
    calls = []

    def __init__(self, icon, title, text, *_a):
        FakeBox.calls.append(text)
        self._btns = []

    def addButton(self, label, role):
        b = object()
        self._btns.append((label, b))
        return b

    def setDefaultButton(self, b):
        pass

    def exec(self):
        return 0

    def clickedButton(self):
        return next(b for lbl, b in self._btns if lbl == 'Foto')


def test_review_fixes_ui():
    reset_lang()
    # a) „Gehört zum Gefäßprofil“ in allen Sprachen vollständig sichtbar (eigene Zeile, nicht abgeschnitten)
    st, v = parts_state()
    w = make_window(st)
    w.set_tool('direct')
    for lg in ('de', 'en', 'el', 'fr', 'es', 'it', 'ro', 'tr'):
        I18N.set_ui_lang(lg)
        sel_child(st, v, 'base')
        w.panel.refresh(True)
        pump(8)
        cb = w.panel.fields['vpart']
        sa = w.panel.findChild(QScrollArea)
        if sa:
            sa.ensureWidgetVisible(cb)
            pump(4)
        need = cb.heightForWidth(cb.width())
        assert cb.isVisible() and cb.height() >= need, (lg, cb.width(), cb.height(), need)
        assert cb.text() == I18N.t('Gehört zum Gefäßprofil')
        if lg in ('en', 'el'):
            shot(cb.parentWidget(), 'review_vpart_checkbox_%s.png' % lg)
    reset_lang()
    close_window(w)
    # b) DXF-Import zeigt den Wartecursor
    st = M.AppState()
    w = make_window(st)
    p = os.path.join(TMP, 'cursor.dxf')
    with open(p, 'w', encoding='utf-8', newline='') as f:
        f.write(DXF.build({'units': 'mm', 'paths': [{'pts': [G.pt(0, 0), G.pt(10, 0)], 'closed': False, 'layer': 'L'}], 'texts': []}))
    seen = []
    orig_place = M.dxf_place

    def spy(*a, **k):
        c = QApplication.overrideCursor()
        seen.append(c.shape() if c else None)
        return orig_place(*a, **k)
    M.dxf_place = spy
    try:
        assert w.import_dxf(p)
    finally:
        M.dxf_place = orig_place
    assert seen == [Qt.CursorShape.WaitCursor] and QApplication.overrideCursor() is None, seen
    # c) gemischter Drop: jede DXF als Zeichnung, nur die Bilder in den Bildimport
    png = make_png('mix.png', dpi=300)
    cv = w.canvas
    roles, imported = [], []
    cv._ask_role = lambda n: roles.append(n) or 'foto'
    orig_if = cv.import_files
    cv.import_files = lambda files, role, at=None: imported.append((list(files), role))
    try:
        for order in ([png, p], [p, png], [p, p]):
            n = len(st.page()['objs'])
            roles.clear()
            imported.clear()
            cv.handle_drop(list(order))
            pump()
            ndxf = sum(1 for f in order if f.endswith('.dxf'))
            assert len(st.page()['objs']) == n + ndxf, order
            if png in order:
                assert roles == [1] and imported == [([png], 'foto')], (order, roles, imported)
            else:
                assert roles == [] and imported == [], (order, roles, imported)
    finally:
        cv.import_files = orig_if
    # Fenster-Drop
    orig_box, orig_ip = W.QMessageBox, w.import_paths
    W.QMessageBox = FakeBox
    got = []
    w.import_paths = lambda paths, role, **k: got.append((list(paths), role))
    try:
        for order in ([png, p], [p, png], [p]):
            n = len(st.page()['objs'])
            FakeBox.calls.clear()
            got.clear()
            w._handle_drop(list(order))
            assert len(st.page()['objs']) == n + 1, order
            if png in order:
                assert got == [([png], 'foto')] and len(FakeBox.calls) == 1 and FakeBox.calls[0].startswith('1 '), (got, FakeBox.calls)
            else:
                assert got == [] and FakeBox.calls == []
    finally:
        W.QMessageBox = orig_box
        w.import_paths = orig_ip
    close_window(w)
    print('ok review fixes UI: profile-part checkbox fully visible in all 8 languages (own row), wait cursor during DXF import, '
          'mixed drops (canvas and window): every DXF imported as drawing, only the images go to the image import')


# ---------------------------------------------------------------- 8. Menü
def test_file_menu_shot():
    reset_lang()
    st = dxf_state()
    w = make_window(st)
    m = w.menus['Datei']
    texts = [a.text().split('\t')[0] for a in m.actions() if not a.isSeparator()]
    assert texts.index('DXF/DWG importieren…') == texts.index('Foto importieren…') + 1
    assert texts.index('Exportieren als DXF (CAD)…') == texts.index('Exportieren als JPG…') + 1
    m.popup(QPoint(-31000, -31000))
    pump(8)
    shot(m, 'file_menu_dxf.png')
    m.hide()
    I18N.set_ui_lang('fr')
    pump()
    texts_fr = [a.text().split('\t')[0] for a in m.actions() if not a.isSeparator()]
    assert I18N.t('DXF/DWG importieren…') in texts_fr
    reset_lang()
    close_window(w)
    print('ok File menu: DXF/DWG import after the photo import, DXF export after the JPG export (translated)')


if __name__ == '__main__':
    try:
        web = test_js_parity()
        test_parts_checkbox()
        test_join_button()
        test_inner_side()
        test_import_into_find()
        test_pen_hint()
        test_dxf_export()
        test_dxf_import(web)
        test_review_fixes_parity()
        test_review_fixes_ui()
        test_file_menu_shot()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print('Bildschirmfotos:')
    for s_ in SHOTS:
        print('  ' + s_)
    print('test_gefaess: ALLE TESTS BESTANDEN')
