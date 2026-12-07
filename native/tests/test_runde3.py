"""Runde 3: Zeichenstift (fortsetzen, verbinden, Punkt +/−), Direktauswahl (Segment biegen/wählen/löschen, Rahmen,
Alt+Punkt), Knöpfe der Linie, Robustheit (⇧-Klick, doc.style, Tafelnummer, meta.json), Großschreibung el/tr,
Schrift-Ausweichliste, Ebenennamen, Ankreuzfelder, Tastennamen, Hilfe, Menüleiste.
python native/tests/test_runde3.py
Echte QApplication, kein app.exec(), keine modalen Dialoge. Bildschirmfotos im Scratch-Ordner native_test\\runde2."""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)

from PySide6.QtCore import QEvent, QPointF, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QFontDatabase, QKeySequence, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolButton  # noqa: E402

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
from scherben import panel as P  # noqa: E402

SCRATCH = os.path.join(tempfile.gettempdir(), 'potterydrawer_test')
OUT = os.path.join(SCRATCH, 'runde2')
os.makedirs(OUT, exist_ok=True)
L, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
NOMOD, ALT, SHIFT = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.AltModifier, Qt.KeyboardModifier.ShiftModifier
SHOTS = []
LANGS = ('de', 'en', 'fr', 'it', 'el', 'tr', 'ro', 'es')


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


def drag(cv, a, b, mods=NOMOD, steps=5):
    _mouse(cv, QEvent.Type.MouseMove, a, NO, NO, mods)
    _mouse(cv, QEvent.Type.MouseButtonPress, a, L, L, mods)
    for i in range(1, steps + 1):
        _mouse(cv, QEvent.Type.MouseMove, (a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps), NO, L, mods)
    _mouse(cv, QEvent.Type.MouseButtonRelease, b, L, NO, mods)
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


def reset_lang():
    I18N.set_ui_lang('de')
    QSettings().remove('lang')


def shot(widget, name):
    pump(6)
    path = os.path.join(OUT, name)
    widget.grab().save(path)
    SHOTS.append(path)
    return path


def wait_pen_dbl():
    """Zeichenstift: Klicks im selben Punkt innerhalb 350 ms wären ein Doppelklick."""
    import time
    time.sleep(0.4)


def line_item(x, y, pts, closed=False, scale='1:1'):
    return {'id': M.uid(), 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': '', 'showScale': 'auto',
            'ch': [{'id': M.uid(), 't': 'path', 'pts': [G.pt(*q) for q in pts], 'closed': closed, 'stroke': '#1a1a1a',
                    'width': 0.5, 'fill': 'none', 'dash': 'solid'}]}


# ---------------------------------------------------------------- 1. Parität mit js/app.js
def _py_case(case):
    st = M.AppState()
    st.doc['pages'][0]['objs'] = json.loads(json.dumps(case['objs']))
    pg = st.page()
    out = {}
    # findEndpoint / penHover ohne laufenden Stift
    st.sel = M.empty_sel()
    st.sel['ids'] = list(case['selIds'])
    if case.get('selChild'):
        st.sel['child'] = dict(case['selChild'])
    hv = []
    for q in case['probes']:
        h = M.pen_hover(st, q, case['px'])
        hv.append(None if h is None else [h['kind'], h.get('item', {}).get('id'), h.get('ch', {}).get('id'), h.get('end'),
                                          h.get('i'), h.get('seg'), None if h.get('t') is None else round(h['t'], 9)])
    out['hover'] = hv
    out['smooth'] = [M.is_smooth(a) for a in case['smoothPts']]
    # joinPaths: Pfad 0 von Fund 0 mit Ende von Fund 1 verbinden
    it0, it1 = pg['objs'][0], pg['objs'][1]
    M.join_paths(it0, it0['ch'][0], {'item': it1, 'ch': it1['ch'][0], 'end': case['joinEnd']})
    out['join'] = json.loads(json.dumps(pg['objs']))
    # splitAt / deleteSegment auf Kopien
    res = []
    for i in case['splits']:
        o = json.loads(json.dumps(case['objs'][2]))
        M.split_at(o, o['ch'][0], i)
        res.append([[c['pts'], c.get('closed')] for c in o['ch']])
    out['split'] = res
    res = []
    for sg in case['dels']:
        o = json.loads(json.dumps(case['objs'][2]))
        M.delete_segment(o, o['ch'][0], sg)
        res.append([[c['pts'], c.get('closed')] for c in o['ch']])
        o = json.loads(json.dumps(case['objs'][3]))
        M.delete_segment(o, o['ch'][0], sg)
        res.append([[c['pts'], c.get('closed')] for c in o['ch']])
    out['del'] = res
    return out


def _js_cases(cases):
    src = JH.app_src()
    names = ['parseScale', 'editablePath', 'hitAnchorIdx', 'hitSegment', 'findEndpoint', 'isSmooth', 'penHover', 'joinPaths',
             'deleteSegment', 'splitAt']
    funcs = '\n'.join(JH.extract_js(src, n) for n in names)
    script = """
const fs = require('fs');
const G = require(%s).G;
%s
var PG = null, PX = 0.1;
const S = { doc: { style: { preset: 'standard', lang: 'de' } }, sel: { ids: [], child: null, anchors: [] }, pen: null };
function page() { return PG; }
function px() { return PX; }
function uid() { return 'nid'; }
function clone(o) { return JSON.parse(JSON.stringify(o)); }
function isc(item) { return parseScale(item.scale); }
function toLocal(item, p) { var s = isc(item); return { x: (p.x - item.x) / s, y: (p.y - item.y) / s }; }
function toPage(item, p) { var s = isc(item); return { x: item.x + p.x * s, y: item.y + p.y * s }; }
function near(a, b, tolPx) { return Math.hypot(a.x - b.x, a.y - b.y) <= (tolPx || 6) * px(); }
function objById(id) { return PG.objs.find(function (o) { return o.id === id; }) || null; }
function childById(it, id) { return it.ch.find(function (c) { return c.id === id; }) || null; }
function selObjs() { return S.sel.ids.map(objById).filter(Boolean); }
function selItem() { var o = selObjs(); return o.length === 1 && o[0].type === 'item' ? o[0] : null; }
function selChild() { var sc = S.sel.child; if (!sc) return null; var it = objById(sc.item); var c = it && childById(it, sc.id); return c ? { item: it, ch: c } : null; }
%s
const cases = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const res = cases.map(function (cs) {
  PG = { objs: clone(cs.objs) }; PX = cs.px; S.sel = { ids: cs.selIds.slice(), child: cs.selChild || null, anchors: [] }; S.pen = null;
  const out = {};
  out.hover = cs.probes.map(function (q) { var h = penHover(q); return h ? [h.kind, h.item ? h.item.id : null, h.ch ? h.ch.id : null,
    h.end == null ? null : h.end, h.i == null ? null : h.i, h.seg == null ? null : h.seg, h.t == null ? null : Math.round(h.t * 1e9) / 1e9] : null; });
  out.smooth = cs.smoothPts.map(function (a) { return !!isSmooth(a); });
  var it0 = PG.objs[0], it1 = PG.objs[1];
  joinPaths(it0, it0.ch[0], { item: it1, ch: it1.ch[0], end: cs.joinEnd });
  out.join = clone(PG.objs);
  out.split = cs.splits.map(function (i) { var o = clone(cs.objs[2]); splitAt(o, o.ch[0], i); return o.ch.map(function (c) { return [c.pts, c.closed]; }); });
  out.del = [];
  cs.dels.forEach(function (sg) {
    var o = clone(cs.objs[2]); deleteSegment(o, o.ch[0], sg); out.del.push(o.ch.map(function (c) { return [c.pts, c.closed]; }));
    o = clone(cs.objs[3]); deleteSegment(o, o.ch[0], sg); out.del.push(o.ch.map(function (c) { return [c.pts, c.closed]; }));
  });
  return out;
});
process.stdout.write(JSON.stringify(res));
""" % (json.dumps(JH.GEOM_JS), JH.prelude(src), funcs)
    return JH.run(script, cases)


def _norm(v):
    """Vergleichbar machen: Zahlen runden, neue IDs gleichsetzen."""
    if isinstance(v, dict):
        return {k: ('ID' if k == 'id' and str(x) == 'nid' or k == 'id' and len(str(x)) == 7 and x not in _norm.keep else _norm(x))
                for k, x in v.items()}
    if isinstance(v, list):
        return [_norm(x) for x in v]
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return round(float(v), 7) + 0.0
    return v


def test_js_parity_paths():
    if not JH.node():
        print('WARN: node fehlt – Parität übersprungen')
        return
    cases = []
    for k in range(3):
        a = line_item(20 + k, 30, [(0, 0), (10, 2), (20, 0)], scale='1:2')
        a['id'], a['ch'][0]['id'] = 'A%d' % k, 'a%d' % k
        a['ch'][0]['pts'][1].update(ix=-3, iy=-1, ox=3, oy=1)
        b = line_item(60, 30 + k, [(0, 0), (5, 8), (12, 3), (20, 9)], scale='1:3' if k else '1:2')
        b['id'], b['ch'][0]['id'] = 'B%d' % k, 'b%d' % k
        b['ch'][0]['pts'][2].update(ix=-2, iy=1, ox=2, oy=-1)
        if k == 2:                                      # Startpunkt von B fällt auf das Ende von A
            b['x'], b['y'], b['scale'] = 40 + k, 30, '1:2'
        o_ = line_item(20, 120, [(0, 0), (10, 0), (20, 5), (30, 0), (40, 4), (50, 0), (60, 3), (70, 0), (80, 2), (90, 0)])
        o_['id'], o_['ch'][0]['id'] = 'O%d' % k, 'o%d' % k
        o_['ch'][0]['pts'][4].update(ix=-2, iy=-2, ox=2, oy=2)
        c_ = line_item(150, 150, [(0, 0), (20, 0), (20, 20), (0, 20)], closed=True)
        c_['id'], c_['ch'][0]['id'] = 'C%d' % k, 'c%d' % k
        c_['ch'][0]['pts'][1].update(ix=-4, iy=0, ox=4, oy=0)
        objs = [a, b, o_, c_]
        sel = [['O%d' % k], [], ['C%d' % k]][k]
        probes = [{'x': 20 + k, 'y': 30}, {'x': 20 + k + 10, 'y': 30}, {'x': 60, 'y': 30 + k}, {'x': 70, 'y': 120},
                  {'x': 25, 'y': 120.1}, {'x': 170, 'y': 160}, {'x': 160, 'y': 150.05}, {'x': 190, 'y': 190},
                  {'x': 110, 'y': 120}, {'x': 20 + k + 5, 'y': 30.7}]
        smooth_pts = [{'x': 0, 'y': 0, 'ix': -1, 'iy': 0, 'ox': 2, 'oy': 0}, {'x': 0, 'y': 0, 'ix': -1, 'iy': 0, 'ox': 2, 'oy': 0.5},
                      {'x': 0, 'y': 0, 'ix': 0, 'iy': 0, 'ox': 2, 'oy': 0}, {'x': 0, 'y': 0, 'ix': 1, 'iy': 0, 'ox': 2, 'oy': 0}]
        cases.append({'objs': objs, 'px': [0.1, 0.25, 0.5][k], 'selIds': sel, 'selChild': None if k != 2 else {'item': 'C2', 'id': 'c2'},
                      'probes': probes, 'smoothPts': smooth_pts, 'joinEnd': ['start', 'end', 'start'][k],
                      'splits': [0, 1, 4, 8, 9], 'dels': [0, 3, 7, 8]})
    js = _js_cases(cases)
    _norm.keep = set()
    for case, j in zip(cases, js):
        _norm.keep = {o['id'] for o in case['objs']} | {c['id'] for o in case['objs'] for c in o['ch']}
        py = _py_case(case)
        for key in ('hover', 'smooth', 'join', 'split', 'del'):
            a, b = _norm(py[key]), _norm(j[key])
            assert a == b, (key, a, b)
    # Punktezahl beim Auftrennen eines 10-Punkte-Pfads an Punkt 4 (JS: 5 und 6)
    assert [len(x[0]) for x in js[0]['split'][2]] == [5, 6]
    kinds = sorted({h[0] for j in js for h in j['hover'] if h})
    assert kinds == ['add', 'continue', 'remove'], kinds
    print('ok js parity: penHover, findEndpoint, isSmooth, joinPaths, splitAt, deleteSegment (%d cases, kinds %s)' % (len(cases), kinds))


# ---------------------------------------------------------------- 2. Zeichenstift auf der Zeichenfläche
def test_pen_canvas():
    reset_lang()
    w = make_window()
    st, cv = w.state, w.canvas
    w.set_tool('pen')
    pump()
    for q in ((40, 60), (60, 62), (80, 60)):
        click(cv, q)
        wait_pen_dbl()
    cv.finish_pen()
    pump()
    it = st.page()['objs'][0]
    path = it['ch'][0]
    assert len(path['pts']) == 3 and st.pen is None and st.sel['ids'] == [it['id']]
    # Zeiger auf das Linienende: Hinweis und Zeichen
    hover(cv, (80.1, 60))
    assert w._hint.full_text() == 'Klick: diese Linie fortsetzen', w._hint.full_text()
    shot(cv, 'r3_pen_hover_continue.png')
    # Klick auf das Ende: fortsetzen
    click(cv, (80, 60))
    assert st.pen and st.pen['path'] == path['id'] and st.tool == 'pen'
    wait_pen_dbl()
    click(cv, (100, 70))
    wait_pen_dbl()
    w.canvas.finish_pen()
    pump()
    assert len(st.page()['objs']) == 1 and len(path['pts']) == 4
    assert abs(M.to_page(it, path['pts'][-1])['x'] - 100) < 1e-6
    # Klick auf den Anfang: Linie wird umgedreht und am Anfang fortgesetzt
    click(cv, (40, 60))
    assert st.pen and abs(M.to_page(it, path['pts'][-1])['x'] - 40) < 1e-6
    wait_pen_dbl()
    click(cv, (30, 80))
    wait_pen_dbl()
    cv.finish_pen()
    pump()
    assert len(path['pts']) == 5
    # zweite Linie (neuer Fund), dann mit der ersten verbinden
    M.new_item(st)
    click(cv, (60, 120))
    wait_pen_dbl()
    click(cv, (70, 110))
    wait_pen_dbl()
    hover(cv, (30, 80.1))
    assert w._hint.full_text() == 'Klick: mit dieser Linie verbinden', w._hint.full_text()
    shot(cv, 'r3_pen_hover_join.png')
    click(cv, (30, 80))
    pump()
    assert st.pen is None
    items = [o for o in st.page()['objs'] if o.get('type') == 'item']
    assert len(items) == 1 and len(items[0]['ch']) == 1, [len(o['ch']) for o in items]
    joined = items[0]['ch'][0]
    assert len(joined['pts']) == 7
    # Ankerpunkt einfügen (auf der Linie des gewählten Fundes) und löschen (auf einem Punkt)
    st.select([items[0]['id']])
    cv.refresh()
    pump()
    a0, a1 = M.to_page(items[0], joined['pts'][2]), M.to_page(items[0], joined['pts'][3])
    mid = ((a0['x'] + a1['x']) / 2, (a0['y'] + a1['y']) / 2)
    hover(cv, mid)
    assert w._hint.full_text() == 'Klick: Ankerpunkt hinzufügen'
    click(cv, mid)
    assert len(joined['pts']) == 8 and st.sel['anchors'] == [3]
    p3 = M.to_page(items[0], joined['pts'][3])
    hover(cv, (p3['x'], p3['y']))
    assert w._hint.full_text() == 'Klick: Ankerpunkt löschen'
    shot(cv, 'r3_pen_hover_remove.png')
    click(cv, (p3['x'], p3['y']))
    assert len(joined['pts']) == 7
    # Zeichenstift: Ziehen vom zuletzt gesetzten Punkt zieht nur dessen ausgehenden Griff
    M.new_item(st)
    click(cv, (120, 200))
    wait_pen_dbl()
    click(cv, (140, 200))
    wait_pen_dbl()
    pit = st.obj_by_id(st.pen['item'])
    pp = M.child_by_id(pit, st.pen['path'])
    drag(cv, (140, 200), (150, 190))
    la = pp['pts'][-1]
    assert len(pp['pts']) == 2 and abs(la['ox'] - 10 / M.isc(pit)) < 1e-6 and la['ix'] == 0 and la['iy'] == 0, la
    cv.finish_pen()
    # Hinweis ohne Treffer = normaler Hinweis
    hover(cv, (10, 280))
    assert w._hint.full_text() == M.status_hint(st)
    assert 'Linienende = fortsetzen/verbinden' in M.HINTS['pen']
    close_window(w)
    print('ok pen: continue (end/start), join, add/remove anchor, outgoing handle, hover hints')


# ---------------------------------------------------------------- 3. Direktauswahl
def test_direct_canvas():
    reset_lang()
    st = M.AppState()
    it = line_item(40, 60, [(0, 0), (30, 0), (60, 0), (90, 0)])
    it['ch'][0]['pts'][1].update(ix=-5, iy=0, ox=5, oy=0)           # glatter Punkt
    st.page()['objs'].append(it)
    st.commit()
    w = make_window(st)
    cv = w.canvas
    c = it['ch'][0]
    w.set_tool('direct')
    st.sel = {'ids': [it['id']], 'child': {'item': it['id'], 'id': c['id']}, 'anchors': [], 'seg': None}
    cv.refresh()
    pump()
    # Segment biegen: der Kurvenpunkt bei t folgt dem Zeiger genau
    hs = M.hit_segment(it, c, {'x': 85, 'y': 60}, cv.px())
    assert hs and hs['seg'] == 1
    drag(cv, (85, 60), (85, 70))
    seg = G.segments(c)[1]
    q = G.bez(seg, max(0.15, min(0.85, hs['t'])))
    assert abs(q['y'] - 10) < 1e-3 and abs(q['x'] - 45) < 1e-3, q
    a1 = c['pts'][1]
    assert a1['ix'] == -5 and a1['iy'] == 0, a1                     # nur dieses Segment biegt sich, der Nachbar bleibt
    assert st.sel['seg'] is None
    shot(cv, 'r3_direct_bend.png')
    # Klick auf ein Segment wählt es; Panel zeigt „Segment löschen“
    s2 = G.bez(G.segments(c)[2], 0.5)
    click(cv, (40 + s2['x'], 60 + s2['y']))
    assert st.sel['seg'] == 2 and st.sel['anchors'] == []
    pump(4)
    b2 = w.panel.fields['path_buttons2']
    assert 'Segment löschen' in b2 and 'Hier auftrennen' not in b2 and 'Fortsetzen' in b2 and 'Richtung umkehren' in b2
    shot(w, 'r3_direct_segment_selected.png')
    # Entf löscht das Segment: offene Linie wird geteilt
    QApplication.sendEvent(cv, __import__('PySide6.QtGui', fromlist=['QKeyEvent']).QKeyEvent(
        QEvent.Type.KeyPress, Qt.Key.Key_Delete, NOMOD, ''))
    pump()
    lens = [len(x['pts']) for x in it['ch']]
    assert lens == [3], lens                        # 4 Punkte, Segment 2 weg: Rest aus einem Punkt entfällt (wie JS)
    assert st.sel['seg'] is None
    # geschlossene Linie: Segment löschen öffnet sie
    st2 = M.AppState()
    sq = line_item(40, 60, [(0, 0), (40, 0), (40, 40), (0, 40)], closed=True)
    st2.page()['objs'].append(sq)
    st2.commit()
    st2.tool = 'direct'
    st2.sel = {'ids': [sq['id']], 'child': {'item': sq['id'], 'id': sq['ch'][0]['id']}, 'anchors': [], 'seg': 1}
    M.delete_selection(st2)
    cc = sq['ch'][0]
    assert not cc['closed'] and [(p_['x'], p_['y']) for p_ in cc['pts']] == [(40, 40), (0, 40), (0, 0), (40, 0)]
    # offene Linie mit 4 Segmenten: mittleres Segment löschen -> zwei Linien
    st3 = M.AppState()
    ol = line_item(40, 60, [(0, 0), (10, 0), (20, 0), (30, 0), (40, 0)])
    st3.page()['objs'].append(ol)
    st3.commit()
    st3.tool = 'direct'
    st3.sel = {'ids': [ol['id']], 'child': {'item': ol['id'], 'id': ol['ch'][0]['id']}, 'anchors': [], 'seg': 2}
    M.delete_selection(st3)
    assert [len(x['pts']) for x in ol['ch']] == [3, 2] and ol['ch'][1]['id'] != ol['ch'][0]['id']
    # Rahmen auf leerer Fläche wählt Ankerpunkte der gewählten Linie (⇧ ergänzt)
    st.select([it['id']], {'item': it['id'], 'id': it['ch'][0]['id']})
    cv.refresh()
    pump()
    c = it['ch'][0]
    drag(cv, (35, 50), (75, 75))
    inside = [i for i, a in enumerate(c['pts']) if 35 <= 40 + a['x'] <= 75 and 50 <= 60 + a['y'] <= 75]
    assert st.sel['anchors'] == inside and inside, (st.sel['anchors'], inside)
    shot(cv, 'r3_direct_marquee.png')
    drag(cv, (95, 50), (135, 75), SHIFT)
    inside2 = inside + [i for i, a in enumerate(c['pts']) if 95 <= 40 + a['x'] <= 135 and 50 <= 60 + a['y'] <= 75 and i not in inside]
    assert st.sel['anchors'] == inside2, (st.sel['anchors'], inside2)
    # kleiner Klick ins Leere: Teil abwählen
    click(cv, (150, 250))
    assert st.sel.get('child') is None and st.sel['anchors'] == [] and st.sel['ids'] == []
    # Alt+Ziehen am Punkt: neue symmetrische Griffe; Alt+Klick: Ecke
    st.select([it['id']], {'item': it['id'], 'id': c['id']})
    cv.refresh()
    pump()
    P0 = M.to_page(it, c['pts'][0])
    drag(cv, (P0['x'], P0['y']), (P0['x'] + 6, P0['y'] - 4), ALT)
    a = c['pts'][0]
    assert abs(a['ox'] - 6) < 1e-6 and abs(a['oy'] + 4) < 1e-6 and a['ix'] == -a['ox'] and a['iy'] == -a['oy'], a
    click(cv, (P0['x'], P0['y']), ALT)
    assert a['ix'] == a['iy'] == a['ox'] == a['oy'] == 0, a
    assert st.sel['anchors'] == [0]
    assert 'Segment ziehen = biegen' in M.HINTS['direct']
    close_window(w)
    print('ok direct: bend (point follows cursor, smooth kept), segment select/delete (open/closed), marquee (+⇧), Alt handles/corner')


# ---------------------------------------------------------------- 4. Knöpfe der gewählten Linie
def test_path_buttons():
    reset_lang()
    st = M.AppState()
    pts = [(i * 10, (i % 2) * 5) for i in range(10)]
    it = line_item(30, 60, pts)
    st.page()['objs'].append(it)
    st.commit()
    w = make_window(st)
    c = it['ch'][0]
    w.set_tool('direct')
    st.sel = {'ids': [it['id']], 'child': {'item': it['id'], 'id': c['id']}, 'anchors': [], 'seg': None}
    w.canvas.refresh()
    w.panel.refresh(True)
    pump()
    b = w.panel.fields['path_buttons2']
    assert list(b) == ['Fortsetzen', 'Richtung umkehren', 'Innenseite erzeugen …'], list(b)
    assert b['Fortsetzen'].toolTip().startswith('Am Linienende mit dem Zeichenstift')
    # Umkehren
    before = [(p_['x'], p_['y']) for p_ in c['pts']]
    b['Richtung umkehren'].click()
    pump()
    assert [(p_['x'], p_['y']) for p_ in c['pts']] == before[::-1]
    G.reverse(c)
    # ein Punkt gewählt: Punkt löschen + Hier auftrennen
    st.sel['anchors'] = [4]
    w.canvas.refresh()
    pump(4)
    b = w.panel.fields['path_buttons2']
    assert list(b) == ['Fortsetzen', 'Punkt löschen', 'Hier auftrennen', 'Richtung umkehren', 'Innenseite erzeugen …'], list(b)
    shot(w.panel, 'r3_path_buttons.png')
    b['Hier auftrennen'].click()
    pump()
    assert [len(x['pts']) for x in it['ch']] == [5, 6], [len(x['pts']) for x in it['ch']]
    assert st.sel['anchors'] == []
    # zwei Punkte gewählt: kein „Hier auftrennen“; Punkt löschen entfernt beide
    st.select([it['id']], {'item': it['id'], 'id': c['id']}, [1, 2])
    w.canvas.refresh()
    pump(4)
    b = w.panel.fields['path_buttons2']
    assert 'Hier auftrennen' not in b and 'Punkt löschen' in b
    b['Punkt löschen'].click()
    pump()
    assert len(c['pts']) == 3
    # geschlossene Linie: kein „Fortsetzen“
    c['closed'] = True
    st.select([it['id']], {'item': it['id'], 'id': c['id']})
    w.canvas.refresh()
    w.panel.refresh(True)
    pump()
    assert 'Fortsetzen' not in w.panel.fields['path_buttons2']
    # Fortsetzen (offene zweite Linie): Zeichenstift ist aktiv
    c2 = it['ch'][1]
    st.select([it['id']], {'item': it['id'], 'id': c2['id']})
    w.canvas.refresh()
    w.panel.refresh(True)
    pump()
    w.panel.fields['path_buttons2']['Fortsetzen'].click()
    pump()
    assert st.tool == 'pen' and st.pen and st.pen['path'] == c2['id']
    w.canvas.finish_pen()
    close_window(w)
    print('ok path buttons: shown by condition, split 10 pts at 4 -> 5 + 6, reverse, delete points, continue')


# ---------------------------------------------------------------- 5. Robustheit
def test_robust():
    # ⇧-Klick auf das einzige gewählte Objekt
    st = M.AppState()
    it = line_item(60, 60, [(0, 0), (40, 0)])
    st.page()['objs'].append(it)
    st.commit()
    assert M.snap_prep(st, []) == {'objs': [], 'b': None, 'xs': [], 'ys': [], 'ax': None, 'rim': None}
    d = M.snap_move(st, M.snap_prep(st, []), {'x': 1, 'y': 2}, 0.1)
    assert d == {'x': 1, 'y': 2} and st.guides is None
    w = make_window(st)
    st.select([it['id']])
    w.canvas.refresh()
    errors = []
    old_hook = sys.excepthook
    sys.excepthook = lambda *a: errors.append(a)
    try:
        click(w.canvas, (80, 60), SHIFT)
    finally:
        sys.excepthook = old_hook
    assert st.sel['ids'] == [] and not errors, errors
    close_window(w)
    # doc.style mit falschen Typen
    data = {'doc': {'app': 'PotteryDrawer', 'version': 1, 'font': M.FONTS[0][1],
                    'style': {'preset': 'standard', 'labelSize': '8', 'capSize': None, 'lineWidth': None, 'headerSize': None,
                              'radiusSize': 'x', 'labelPos': 7, 'radius': 'above', 'frame': 'yes', 'lang': 3, 'header': 'tafel'},
                    'pages': [M.new_page(1)]}, 'assets': {}}
    data['doc']['pages'][0]['objs'].append(line_item(60, 60, [(0, 0), (40, 0)]))
    st2 = M.AppState()
    M.load_project(st2, data)
    s_ = st2.doc['style']
    assert s_['labelSize'] == 8.0 and 'capSize' not in s_ and 'lineWidth' not in s_ and 'headerSize' not in s_
    assert 'radiusSize' not in s_ and 'labelPos' not in s_ and 'frame' not in s_ and 'lang' not in s_ and s_['radius'] == 'above'
    full = M.ST(st2)
    assert full['capSize'] == M.STYLES['standard']['capSize'] and full['lineWidth'] == M.STYLES['standard']['lineWidth']
    svg = R.build_svg(st2, st2.page())
    assert svg.startswith('<svg') or '<svg' in svg
    M.apply_preset(st2, 'kjb')
    # Tafelnummer kein Zahlwert
    for bad, want in (('IV', 1), ('3a', 3), (None, 1), ([2], 1), (True, 1), (7.6, 8), (-4, 1)):
        d2 = {'doc': {'app': 'PotteryDrawer', 'version': 1, 'pages': [dict(M.new_page(1), number=bad)]}, 'assets': {}}
        st3 = M.AppState()
        M.load_project(st3, d2)
        assert st3.page()['number'] == want, (bad, st3.page()['number'])
        R.build_svg(st3, st3.page())
    # page_ops direkt mit „IV“ (wie NaN % 2 im JS: Kopfzeile rechts)
    pg = dict(M.new_page(1), number='IV')
    R.page_ops(st3, pg)
    w = make_window(st3)
    st3.page()['number'] = 'IV'                                        # auch ohne Normalisierung baut die Leiste
    w.panel.refresh(True)
    pump()
    assert w.panel.fields['page_number'].value() == 1
    st3.page()['number'] = 1
    close_window(w)
    # beschädigte meta.json
    tmp = tempfile.mkdtemp()
    keep_dir, keep_meta = I18N.I18N_DIR, I18N._meta
    try:
        for bad in ('{"languages": [{"name": "X"}, "en", {"code": "fr"}, {"code": "fr", "name": "F2"}, 5]}', '{"languages": []}',
                    '[1,2]', 'kaputt'):
            with open(os.path.join(tmp, 'meta.json'), 'w', encoding='utf8') as f:
                f.write(bad)
            I18N.I18N_DIR = tmp
            I18N._meta = None
            langs = I18N.languages()
            assert langs[0] == ('de', 'Deutsch') and all(isinstance(c, str) and isinstance(n, str) for c, n in langs), langs
            I18N.init_ui_lang()
        assert I18N.languages() == [('de', 'Deutsch')]
        with open(os.path.join(tmp, 'meta.json'), 'w', encoding='utf8') as f:
            f.write('{"languages": [{"name": "X"}, {"code": "fr"}, 5]}')
        I18N._meta = None
        assert I18N.languages() == [('de', 'Deutsch'), ('fr', 'fr')]
    finally:
        I18N.I18N_DIR, I18N._meta = keep_dir, None
        I18N.meta()
        shutil.rmtree(tmp, ignore_errors=True)
        reset_lang()
    print('ok robust: shift-deselect, snap_prep([]), doc.style types, page number, meta.json')


# ---------------------------------------------------------------- 6. Optik
def test_upper_and_fonts():
    assert P.ui_upper('Επίπεδα', 'el') == 'ΕΠΙΠΕΔΑ'
    assert P.ui_upper('Στυλ & ετικέτες', 'el') == 'ΣΤΥΛ & ΕΤΙΚΕΤΕΣ'
    assert P.ui_upper('Προϊόν', 'el') == 'ΠΡΟΪΟΝ'
    assert P.ui_upper('Stil & Etiketler', 'tr') == 'STİL & ETİKETLER'
    assert P.ui_upper('Katmanlar – üstteki öndedir', 'tr') == 'KATMANLAR – ÜSTTEKİ ÖNDEDİR'
    assert P.ui_upper('Stil & Beschriftung', 'de') == 'STIL & BESCHRIFTUNG'
    # Überschriften der Leiste in el/tr
    from PySide6.QtWidgets import QLabel
    w = make_window(M.AppState())
    for code, src, want in (('tr', 'Stil & Beschriftung', 'STİL & ETİKETLER'), ('el', 'Ebenen', None)):
        I18N.set_ui_lang(code, persist=False)
        pump(3)
        w.panel.refresh(True)
        pump(2)
        heads = [lb.text() for lb in w.panel.widget().findChildren(QLabel) if lb.objectName() == 'h4']
        if want:
            assert want in heads, heads
        if code == 'el':
            assert heads and not any(ch in h for h in heads for ch in 'ΆΈΉΊΌΎΏ'), heads
    reset_lang()
    close_window(w)
    # Schrift-Ausweichliste
    fams = R.resolve_families(M.GARAMOND)
    assert fams[0] == R.resolve_family(M.GARAMOND) and fams[-1] == R.resolve_family('serif') or 'Times New Roman' in fams
    first = fams[0]
    has_greek = QFontDatabase.WritingSystem.Greek in QFontDatabase.writingSystems(first)
    p_list, _ = R._line_geom(fams, False, False, 'Πίνακας')
    p_one, _ = R._line_geom((first,), False, False, 'Πίνακας')
    nxt = next(f for f in fams if QFontDatabase.WritingSystem.Greek in QFontDatabase.writingSystems(f))
    p_nxt, _ = R._line_geom((nxt,), False, False, 'Πίνακας')
    if not has_greek:
        assert p_list.boundingRect() != p_one.boundingRect() or p_list.elementCount() != p_one.elementCount()
        assert abs(p_list.boundingRect().width() - p_nxt.boundingRect().width()) < 0.5, (p_list.boundingRect(), p_nxt.boundingRect())
        print('  Greek in %s: taken from the next family of the CSS list, %s (%s)' % (first, nxt, ', '.join(fams)))
    else:
        print('  %s has Greek glyphs: no fallback needed (%d families)' % (first, len(fams)))
    print('ok upper (el/tr), font fallback list')


def test_layer_elide_and_checks():
    from PySide6.QtWidgets import QLabel
    st = M.AppState()
    it = line_item(60, 60, [(0, 0), (40, 0)])
    it['no'] = 'Sehr langer Fundname mit vielen Wörtern 12345 abcdefghijklmnopqrstuvwxyz'
    st.page()['objs'].append(it)
    st.commit()
    w = make_window(st, 1100, 700)
    w.panel.set_tab('layers')
    pump(6)
    names = [lb for lb in w.panel.widget().findChildren(QLabel) if lb.objectName() == 'layerName' and lb.isVisible()]
    assert names
    for lb in names:
        assert lb.fontMetrics().horizontalAdvance(lb.text()) <= lb.width() + 1, (lb.text(), lb.width())
        assert lb.text() == lb.full_text() or lb.text().endswith('…')
        assert lb.toolTip() == lb.full_text()
    assert any(lb.text().endswith('…') for lb in names)
    shot(w.panel, 'r3_layers_elided.png')
    w.panel.set_tab('props')
    pump()
    # Ankreuzfeld Maßstabsleiste: eine Zeile, wenn der Text passt
    for code in ('tr', 'de'):
        I18N.set_ui_lang(code, persist=False)
        pump(3)
        w.panel.refresh(True)
        pump(4)
        boxes = [cb for cb in w.panel.widget().findChildren(P.WrapCheck)]
        assert boxes
        for cb in boxes:
            one = max(cb.fontMetrics().height() + 4, cb.BOX + 5)
            fits = cb.fontMetrics().horizontalAdvance(cb.text()) <= cb._text_w(cb.width())
            assert (cb.height() == one) if fits else (cb.height() > one), (code, cb.text(), cb.height(), one, fits)
        shot(w.panel, 'r3_panel_checks_%s.png' % code)
    tr_box = None
    I18N.set_ui_lang('tr', persist=False)
    pump(3)
    w.panel.refresh(True)
    pump(3)
    for cb in w.panel.widget().findChildren(P.WrapCheck):
        if 'ölçek çubuğu' in cb.text():
            tr_box = cb
    if tr_box is not None:
        assert tr_box.heightForWidth(265) == max(tr_box.fontMetrics().height() + 4, tr_box.BOX + 5), tr_box.heightForWidth(265)
    reset_lang()
    close_window(w)
    print('ok layer names elided, WrapCheck one line when text fits')


def test_keys_help_menubar():
    w = make_window(M.AppState(), 1100, 700)
    for code in ('tr', 'fr', 'de', 'en'):
        I18N.set_ui_lang(code, persist=False)
        pump(3)
        h = W.help_html()
        kz = QKeySequence('Ctrl+Z').toString(QKeySequence.SequenceFormat.NativeText)
        kd = QKeySequence('Del').toString(QKeySequence.SequenceFormat.NativeText)
        assert kz in h and kd in h, (code, kz, kd)
        assert w.act_delete.text().endswith('\t' + kd), (code, w.act_delete.text(), kd)
        assert 'Segoe UI Symbol' not in h and 'font-size:14px' not in h
        assert "Cambria Math" in h
        if code == 'tr':
            assert 'Strg' not in h and ('Ctrl+Z' not in h or kz == 'Ctrl+Z')
    reset_lang()
    # Menüleiste: alle fünf Menüs sichtbar bei 1100 px in allen Sprachen
    for code in LANGS:
        I18N.set_ui_lang(code, persist=False)
        w.resize(1100, 700)
        pump(6)
        mb = w.menuBar()
        ext = mb.findChild(QToolButton, 'qt_menubar_ext_button')
        assert ext is None or not ext.isVisible(), code
        for a in mb.actions():
            g = mb.actionGeometry(a)
            assert g.width() > 0 and g.right() <= w._quick.geometry().left() + 1, (code, a.text(), g, w._quick.geometry())
        assert not w._brand.isVisible()
        if code == 'el':
            shot(w, 'r3_menubar_el_1100.png')
    # breit: Schriftzug und volle Texte zurück
    I18N.set_ui_lang('de', persist=False)
    w.resize(1500, 800)
    pump(6)
    assert w._brand.isVisible() and w.btn_snap.text() == '⌖ Einrasten'
    reset_lang()
    close_window(w)
    print('ok key names follow Qt (help + Delete action), ⇧ glyph, menu bar fits at 1100 px in 8 languages')


if __name__ == '__main__':
    test_js_parity_paths()
    test_pen_canvas()
    test_direct_canvas()
    test_path_buttons()
    test_robust()
    test_upper_and_fonts()
    test_layer_elide_and_checks()
    test_keys_help_menubar()
    print('Bildschirmfotos:')
    for s in SHOTS:
        print('  ' + s)
    print('test_runde3: ALLE TESTS BESTANDEN')
