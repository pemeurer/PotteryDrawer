"""Messwerkzeug (Lineal, M): Parität von measureSnap/measureText/measureScaleAt mit js/app.js (node), Messen auf der
echten Zeichenfläche (Abstand ziehen, Linienlänge, Umfang, ⇧ = 45°, Esc), nicht im Verlauf, Werkzeugknopf + Taste M,
Dezimalpunkt bei englischer Oberfläche, Hilfe-Zeile.
python native/tests/test_lineal.py
Echte QApplication, kein app.exec(), keine modalen Dialoge. Bildschirmfotos nach $PD_SHOT_DIR (sonst Temp\\potterydrawer_test\\lineal)."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)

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

import jsharness as JH  # noqa: E402
from scherben import geom as G, i18n as I18N, model as M  # noqa: E402
from scherben import mainwindow as W  # noqa: E402

OUT = os.environ.get('PD_SHOT_DIR') or os.path.join(tempfile.gettempdir(), 'potterydrawer_test', 'lineal')
os.makedirs(OUT, exist_ok=True)
L, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
NOMOD, ALT, SHIFT = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.AltModifier, Qt.KeyboardModifier.ShiftModifier
SHOTS = []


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


def press_move(cv, a, b, mods=NOMOD, steps=5):
    _mouse(cv, QEvent.Type.MouseMove, a, NO, NO, mods)
    _mouse(cv, QEvent.Type.MouseButtonPress, a, L, L, mods)
    for i in range(1, steps + 1):
        _mouse(cv, QEvent.Type.MouseMove, (a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps), NO, L, mods)
    pump(2)


def release(cv, b, mods=NOMOD):
    _mouse(cv, QEvent.Type.MouseButtonRelease, b, L, NO, mods)
    pump(2)


def drag(cv, a, b, mods=NOMOD, steps=5):
    press_move(cv, a, b, mods, steps)
    release(cv, b, mods)


def key(cv, k, text=''):
    QApplication.sendEvent(cv, QKeyEvent(QEvent.Type.KeyPress, k, NOMOD, text))
    QApplication.sendEvent(cv, QKeyEvent(QEvent.Type.KeyRelease, k, NOMOD, text))
    pump(2)


def make_window(st=None, w_=1400, h_=900):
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
    I18N.set_ui_lang('de', persist=False)
    QSettings().remove('lang')


def shot(widget, name):
    pump(6)
    path = os.path.join(OUT, name)
    widget.grab().save(path)
    SHOTS.append(path)
    return path


def path_ch(pts, closed=False, cid=None):
    return {'id': cid or M.uid(), 't': 'path', 'pts': [G.pt(*q) for q in pts], 'closed': closed, 'stroke': '#1a1a1a',
            'width': 0.5, 'fill': 'none', 'dash': 'solid'}


def item(x, y, chs, scale='1:2', iid=None, hidden=False):
    o = {'id': iid or M.uid(), 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': '', 'showScale': 'auto', 'ch': chs}
    if hidden:
        o['hidden'] = True
    return o


def sample_page():
    """Fund X (zwei sich kreuzende Linien, M. 1:2), Fund R (Rechteck, geschlossen, M. 1:2), Fund C (Kurve, M. 1:3),
    ausgeblendeter Fund, zwei Sektoren, senkrechte Trennlinie im ersten Sektor."""
    pg = M.new_page(1, 'de')
    s2 = {'id': 's2', 'heading': 'FS 2', 'title': 'B', 'h': 60}
    pg['sectors'][0]['h'] = 90
    pg['sectors'][0]['v'] = [{'id': 'v1', 'x': 120, 'heading': '', 'title': ''}]
    pg['sectors'].append(s2)
    x_ = item(40, 60, [path_ch([(0, 0), (40, 40)], cid='x1'), path_ch([(0, 40), (40, 0)], cid='x2')], iid='X')
    r_ = item(100, 150, [path_ch([(0, 0), (20, 0), (20, 20), (0, 20)], True, cid='r1')], iid='R')
    c_ = path_ch([(0, 0), (30, 0), (60, 0)], cid='c1')
    c_['pts'][1].update(ix=-10, iy=-15, ox=10, oy=-15)
    cc = item(40, 200, [c_], scale='1:3', iid='C')
    h_ = item(150, 60, [path_ch([(0, 0), (30, 30)], cid='h1')], iid='H', hidden=True)
    pg['objs'] = [x_, r_, cc, h_]
    return pg


# ---------------------------------------------------------------- 1. Parität mit js/app.js
PROBES = [
    ({'x': 50.3, 'y': 70.2}, False),        # Schnittpunkt der beiden Linien von X (50, 70)
    ({'x': 40.2, 'y': 60.1}, False),        # Endpunkt (Ankerpunkt) von X
    ({'x': 45.0, 'y': 65.4}, False),        # auf der Linie von X
    ({'x': 15.3, 'y': 100.0}, False),       # linke Rahmenlinie
    ({'x': 15.2, 'y': 25.3}, False),        # Rahmenecke (Schnittpunkt zweier Rahmenlinien)
    ({'x': 194.8, 'y': 115.3}, False),      # rechte Rahmenlinie x waagerechte Sektortrennlinie (y = 115)
    ({'x': 135.4, 'y': 40.0}, False),       # senkrechte Trennlinie (x = 135)
    ({'x': 135.2, 'y': 114.8}, False),      # Ende der senkrechten Trennlinie auf der waagerechten
    ({'x': 50.3, 'y': 70.2}, True),         # Alt = frei
    ({'x': 160.0, 'y': 75.0}, False),       # ausgeblendeter Fund: kein Einrasten
    ({'x': 43.6, 'y': 197.8}, False),       # Kurve von C
    ({'x': 110.1, 'y': 150.2}, False),      # Rechteck-Ecke / Mittelpunkt der Oberkante
    ({'x': 110.3, 'y': 155.0}, False),      # rechte Kante des Rechtecks (100…110)
    ({'x': 80.0, 'y': 120.0}, False),       # nichts in der Nähe
]
CONFIGS = [  # (Name, px, snap, preset, showFrame, Sprache)
    ('standard', 0.1, True, 'standard', True, 'de'),
    ('coarse', 0.25, True, 'standard', True, 'en'),
    ('snapoff', 0.1, False, 'standard', True, 'de'),
    ('air', 0.1, True, 'air', True, 'en'),          # kein Rahmen, keine Trennlinien
    ('bjb', 0.1, True, 'bjb', True, 'de'),          # Trennlinien, kein Rahmen
    ('noframe', 0.1, True, 'standard', False, 'de'),
]
MEASURES = [
    {'a': {'x': 40, 'y': 60}, 'b': {'x': 50, 'y': 70}},
    {'a': {'x': 10, 'y': 10}, 'b': {'x': 3.3, 'y': 10}},
    {'a': {'x': 10, 'y': 10}, 'b': {'x': 10, 'y': 30.25}},
    {'a': {'x': 10, 'y': 10}, 'b': {'x': 10, 'y': 10}},
    {'path': ('X', 0)}, {'path': ('R', 0)}, {'path': ('C', 0)},
]


def _round(v):
    if isinstance(v, dict):
        return {k: _round(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_round(x) for x in v]
    if isinstance(v, float) or isinstance(v, int) and not isinstance(v, bool):
        return round(float(v), 7) + 0.0
    return v


def _py_cases(cases):
    out = []
    for cs in cases:
        st = M.AppState()
        st.doc['style'] = {'preset': cs['preset'], 'lang': 'de'}
        st.doc['pages'][0] = json.loads(json.dumps(cs['page']))
        st.snap = cs['snap']
        I18N.set_ui_lang(cs['lang'], persist=False)
        pg = st.page()
        snaps = []
        for p, alt in cs['probes']:
            r = M.measure_snap(st, p, cs['px'], alt)
            snaps.append([r['kind'], r['p']['x'], r['p']['y'], r.get('d')])
        scales = [M.measure_scale_at(st, p) for p, _ in cs['probes']]
        texts = []
        for m in cs['measures']:
            if 'path' in m:
                it = M.obj_by_id(pg, m['path'][0])
                st.measure = {'item': it, 'path': it['ch'][m['path'][1]]}
            else:
                st.measure = {'a': m['a'], 'b': m['b'], 'scale': M.measure_scale_at(st, m['a'])}
            texts.append([M.measure_text(st, True), M.measure_text(st, False)])
        st.measure = None
        texts.append(M.measure_text(st, True))
        segx = [M.seg_x(*q) for q in cs['segx']]
        out.append({'snaps': snaps, 'scales': scales, 'texts': texts, 'segx': segx})
    I18N.set_ui_lang('de', persist=False)
    return out


def _js_cases(cases):
    src = JH.app_src()
    names = ['parseScale', 'de', 'imgCorners', 'childBBox', 'isVorlage', 'itemBBoxLocal', 'itemBBox', 'layout', 'cols',
             'decUI', 'segX', 'measureSnap', 'measureScaleAt', 'measureText']
    funcs = '\n'.join(JH.extract_js(src, n) for n in names)
    script = """
const fs = require('fs');
const G = require(%s).G;
%s
var PG = null, PX = 0.1, LANG = 'de';
const S = { doc: { style: { preset: 'standard', lang: 'de' } }, snap: true, measure: null, msnap: null };
var PD = { i18n: { lang: function () { return LANG; } } };
function fillP(s, p) { return String(s).replace(/\\{(\\w+)\\}/g, function (m, k) { return p && p[k] != null ? String(p[k]) : m; }); }
t = function (s, p) { var tb = I18N_STRINGS[LANG], v = LANG !== 'de' && tb && tb[s]; return fillP(v || s, p); };
function page() { return PG; }
function px() { return PX; }
function isc(item) { return parseScale(item.scale); }
function toPage(item, p) { var s = isc(item); return { x: item.x + p.x * s, y: item.y + p.y * s }; }
%s
const cases = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const res = cases.map(function (cs) {
  PG = cs.page; PX = cs.px; LANG = cs.lang; S.snap = cs.snap; S.doc = { style: { preset: cs.preset, lang: 'de' } };
  const out = {};
  out.snaps = cs.probes.map(function (q) { var r = measureSnap(q[0], { altKey: q[1] }); return [r.kind, r.p.x, r.p.y, r.d == null ? null : r.d]; });
  out.scales = cs.probes.map(function (q) { return measureScaleAt(q[0]); });
  out.texts = cs.measures.map(function (m) {
    if (m.path) { var it = PG.objs.find(function (o) { return o.id === m.path[0]; }); S.measure = { item: it, path: it.ch[m.path[1]] }; }
    else S.measure = { a: m.a, b: m.b, scale: measureScaleAt(m.a) };
    return [measureText(true), measureText(false)];
  });
  S.measure = null; out.texts.push(measureText(true));
  out.segx = cs.segx.map(function (q) { return segX(q[0], q[1], q[2], q[3]); });
  return out;
});
process.stdout.write(JSON.stringify(res));
""" % (json.dumps(JH.GEOM_JS), JH.prelude(src), funcs)
    return JH.run(script, cases)


def test_js_parity():
    if not JH.node():
        print('WARN: node fehlt – Parität übersprungen')
        return
    pg = sample_page()
    P = lambda x, y: {'x': x, 'y': y}  # noqa: E731
    segx = [[P(0, 0), P(10, 10), P(0, 10), P(10, 0)], [P(0, 0), P(10, 0), P(0, 1), P(10, 1)], [P(0, 0), P(10, 0), P(10, 0), P(20, 5)],
            [P(0, 0), P(1, 1), P(2, 0), P(3, -1)], [P(0, 0), P(10, 0), P(5, -1), P(5, 1)]]
    cases = [{'name': n, 'page': pg, 'px': px, 'snap': sn, 'preset': pre, 'lang': lg,
              'probes': [[p, a] for p, a in PROBES], 'measures': MEASURES, 'segx': segx}
             for n, px, sn, pre, sf, lg in CONFIGS]
    for cs in cases:
        cs['page'] = json.loads(json.dumps(pg))
        cs['page']['showFrame'] = [c for c in CONFIGS if c[0] == cs['name']][0][4]
    js = _js_cases(cases)
    py = _py_cases(cases)
    kinds = set()
    for cs, j, p in zip(cases, js, py):
        for key in ('snaps', 'scales', 'texts', 'segx'):
            a, b = _round(p[key]), _round(j[key])
            assert a == b, (cs['name'], key, a, b)
        kinds |= {s[0] for s in j['snaps']}
    std = {c['name']: j for c, j in zip(cases, js)}
    ks = [s[0] for s in std['standard']['snaps']]
    assert ks[:8] == ['cross', 'point', 'line', 'line', 'cross', 'cross', 'line', 'cross'], ks
    assert ks[8] is None and ks[9] is None and ks[10] == 'line' and ks[13] is None, ks
    assert abs(std['standard']['snaps'][0][1] - 50) < 1e-9 and abs(std['standard']['snaps'][0][2] - 70) < 1e-9
    assert all(s[0] is None for s in std['snapoff']['snaps'])
    assert [s[0] for s in std['air']['snaps']][3:8] == [None] * 5            # ohne Rahmen/Trennlinien
    assert std['bjb']['snaps'][3][0] is None and std['bjb']['snaps'][6][0] == 'line'
    assert all(s[0] is None for s in std['noframe']['snaps'][3:8])
    t_de, t_en = std['standard']['texts'], std['coarse']['texts']
    assert t_de[0][1] == '28,3 mm' and t_en[0][1] == '28.3 mm', (t_de[0], t_en[0])
    assert t_de[5][0].startswith('Umfang: 80 mm am Original (M. 1:2) · 40 mm'), t_de[5]
    assert t_en[5][0].startswith('Perimeter: 80 mm'), t_en[5]
    assert t_de[4][0].startswith('Linie: 56,6 mm') and t_en[4][0].startswith('Line: 56.6 mm'), (t_de[4], t_en[4])
    assert t_de[0][0].endswith('· -45°') and t_de[1][0].endswith('· -180°'), t_de[:2]
    assert t_de[-1] == ''
    assert kinds == {None, 'point', 'cross', 'line'}, kinds
    print('ok js parity: measureSnap, measureScaleAt, measureText, segX, decUI (%d configs x %d probes; de/en)'
          % (len(cases), len(PROBES)))


# ---------------------------------------------------------------- 2. Messen auf der Zeichenfläche
def test_canvas_measure():
    reset_lang()
    st = M.AppState()
    st.doc['pages'][0] = sample_page()
    st.reset_history()
    w = make_window(st)
    cv = w.canvas
    hints = []
    cv.hintChanged.connect(hints.append)
    cv.zoom_to({'x0': 30, 'y0': 50, 'x1': 130, 'y1': 175})
    pump(4)
    snap0, hidx0, nh0 = json.dumps(st.doc, sort_keys=True), st.hidx, len(st.history)
    # Werkzeug über Taste M; Knopf ist gedrückt; Hinweis
    cv.setFocus()
    key(cv, Qt.Key.Key_M, 'm')
    assert st.tool == 'measure' and w.tool_buttons['measure'].isChecked(), st.tool
    assert list(w.tool_buttons).index('measure') == list(w.tool_buttons).index('text') + 1
    assert w.tool_buttons['measure'].toolTip() == 'Messen – Länge von Linien und Abständen (M)'
    assert not w.tool_buttons['measure'].icon().isNull()
    assert hints[-1] == I18N.t(M.HINTS['measure']), hints[-1:]
    # Zeigen: Einrastmarke am Schnittpunkt
    hover(cv, (50.3, 70.2))
    assert st.msnap and st.msnap['kind'] == 'cross', st.msnap
    hover(cv, (50.3, 70.2), ALT)
    assert st.msnap is None
    # Abstand ziehen: vom Endpunkt (40,60) zum Schnittpunkt (50,70)
    cv.zoom_to({'x0': 36, 'y0': 56, 'x1': 64, 'y1': 84})
    pump(3)
    press_move(cv, (40.08, 60.05), (50.1, 70.08))
    assert st.measure['a'] == {'x': 40, 'y': 60} and abs(st.measure['b']['x'] - 50) < 1e-9 and abs(st.measure['b']['y'] - 70) < 1e-9, st.measure
    assert st.msnap and st.msnap['kind'] == 'cross'
    assert st.measure['scale'] == '1:2'
    exp = '28,3 mm am Original (M. 1:2) · 14,1 mm auf der Tafel · -45°'
    assert hints[-1] == exp and w._hint.full_text() == exp, (hints[-1], w._hint.full_text())
    release(cv, (50.1, 70.08))
    # Bildschirmfoto: frei beginnende Strecke, Ende rastet am Schnittpunkt ein
    press_move(cv, (56, 80), (50.1, 70.08))
    assert st.msnap and st.msnap['kind'] == 'cross' and abs(st.measure['b']['x'] - 50) < 1e-9
    shot(w, 'lineal_abstand_schnittpunkt.png')
    release(cv, (50.1, 70.08))
    drag(cv, (40.08, 60.05), (50.1, 70.08))
    cv.zoom_to({'x0': 30, 'y0': 50, 'x1': 130, 'y1': 175})
    pump(3)
    assert st.msnap is None and st.measure and M.measure_text(st, True) == exp
    assert hints[-1] == exp
    # Esc verwirft die Messung, Auswahl bleibt
    key(cv, Qt.Key.Key_Escape)
    assert st.measure is None and hints[-1] == I18N.t(M.HINTS['measure'])
    # ⇧ = 45°: frei auf der leeren Fläche
    drag(cv, (70, 120), (90, 124), SHIFT)
    m = st.measure
    assert abs(m['b']['y'] - 120) < 1e-9 and m['b']['x'] > 89, m
    assert M.measure_text(st, True).endswith('· 0°'), M.measure_text(st, True)
    drag(cv, (70, 120), (81, 109.5), SHIFT)
    ang = M.measure_text(st, True).rsplit('· ', 1)[1]
    assert ang == '45°', ang
    # Klick auf eine Linie = ihre Länge
    click(cv, (60, 80))
    assert st.measure and st.measure.get('path') and st.measure['path']['id'] == 'x1', st.measure
    assert hints[-1] == 'Linie: 56,6 mm am Original (M. 1:2) · 28,3 mm auf der Tafel', hints[-1]
    # Klick auf geschlossenen Pfad = Umfang
    click(cv, (110.05, 155))
    assert st.measure['path']['id'] == 'r1'
    assert hints[-1] == 'Umfang: 80 mm am Original (M. 1:2) · 40 mm auf der Tafel', hints[-1]
    shot(w, 'lineal_umfang.png')
    # Klick ins Leere: keine Messung
    click(cv, (80, 120))
    assert st.measure is None and hints[-1] == I18N.t(M.HINTS['measure'])
    # Einrasten aus (S): Ziehen bleibt frei
    drag(cv, (40.2, 60.1), (50.25, 70.2))
    assert st.measure['a'] == {'x': 40, 'y': 60}
    st.snap = False
    drag(cv, (40.2, 60.1), (50.25, 70.2))
    assert abs(st.measure['a']['x'] - 40.2) < 0.02 and st.msnap is None, st.measure
    st.snap = True
    # Werkzeugwechsel verwirft die Messung
    key(cv, Qt.Key.Key_V, 'v')
    assert st.tool == 'select' and st.measure is None and st.msnap is None
    w.tool_buttons['measure'].click()
    pump(2)
    assert st.tool == 'measure'
    # nicht im Dokument, nicht im Verlauf
    assert json.dumps(st.doc, sort_keys=True) == snap0
    assert st.hidx == hidx0 and len(st.history) == nh0 and not st.can_undo()
    assert 'measure' not in json.dumps(st.doc)
    # englische Oberfläche: Dezimalpunkt, Tooltip übersetzt
    I18N.set_ui_lang('en', persist=False)
    pump(3)
    drag(cv, (40.2, 60.1), (50.25, 70.2))
    assert hints[-1] == '28.3 mm actual size (scale 1:2) · 14.1 mm on the plate · -45°', hints[-1]
    assert w.tool_buttons['measure'].toolTip() == 'Measure – length of lines and distances (M)'
    assert 'Measure (length, distance)' in W.help_html()
    reset_lang()
    assert 'Messen (Länge, Abstand)' in W.help_html()
    close_window(w)
    print('ok canvas: key M + button, snap marker, drag distance, ⇧ 45°, click length/perimeter, Esc, tool switch, '
          'not in undo history, English decimal point')


if __name__ == '__main__':
    test_js_parity()
    test_canvas_measure()
    print('Bildschirmfotos:')
    for s in SHOTS:
        print('  ' + s)
    print('test_lineal: ALLE TESTS BESTANDEN')
