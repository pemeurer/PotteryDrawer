"""Grenzwarnungen, Illustrator-Griffe und Durchmesser-Ziehgriff:  python native/tests/test_warnungen.py
Parität gegen js/app.js (node), Warnknopf in der Statusleiste, Durchklicken der Warnungen, Nachbargriffe der
Direktauswahl, Rand-Ø ziehen mit Statushinweis (drag_hint). Echte QApplication, kein app.exec(), keine modalen
Dialoge, Fenster außerhalb des Bildschirms. Bildschirmfotos im Scratch-Ordner native_test\\warnungen."""
import json
import os
import sys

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
from scherben import geom as G, i18n as I18N, model as M, render as R  # noqa: E402,F401
from scherben import mainwindow as W  # noqa: E402

OUT = os.environ.get('PD_WARNUNGEN_OUT', r'C:\Users\meure\AppData\Local\Temp\claude\3d248684002284a3'
                     r'\738d1da2-c391-44aa-ba96-72952b0d556a\scratchpad\native_test\warnungen')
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


def text(oid, x, y, s, **kw):
    o = {'id': oid, 'type': 'text', 'x': x, 'y': y, 'text': s, 'size': 7, 'bold': False, 'italic': False,
         'align': 'start', 'font': None, 'color': M.INK}
    o.update(kw)
    return o


def clone(o):
    return json.loads(json.dumps(o))


# ---------------------------------------------------------------- 1. Parität checkBoundaries (node)
def _warn_page(show_frame=True):
    """Tafel mit Rahmen, zwei Sektoren (Trennlinie bei y = 125) und einer senkrechten Trennlinie (x = 105, Sektor 1)."""
    objs = [
        item('A', 10, 100, '1:1', [path('a1', [P(0, 0), P(10, 0)])], no='1'),                 # kreuzt den Rahmen links
        item('B', 50, 60, '1:1', [path('b1', [P(0, 0), P(10, 5)])], no='2'),                  # ganz innen
        item('C', 60, 115, '1:1', [{'id': 'c1', 't': 'img', 'x': 0, 'y': 0, 'w': 10, 'h': 10,  # gedrehtes Bild über
                                    'rot': 45, 'asset': 'as1', 'role': 'foto'}], no='3'),      # der Trennlinie y = 125
        item('D', 100, 50, '1:1', [path('d1', [P(0, 0), P(10, 0)])]),                          # kreuzt die senkrechte x = 105
        item('E', 10, 100, '1:1', [path('e1', [P(0, 0), P(10, 0)])], no='5', hidden=True),     # verborgen -> ignoriert
        item('Eh', 10, 110, '1:1', [path('eh1', [P(0, 0), P(10, 0)], hidden=True)], no='6'),   # verborgenes Teil -> ignoriert
        item('F', 0, 0, '1:1', [path('f1', [P(100, 119), P(100, 129), P(110, 129)], closed=True)], no='7'),   # nur die
        item('F2', 0, 0, '1:1', [path('f2', [P(100, 119), P(100, 129), P(110, 129)])], no='8'),               # Schließkante kreuzt
        item('G', 12, 120, '1:1', [path('g1', [P(0, 0), P(30, 10)])], no='9'),                 # kreuzt Rahmen UND Trennlinie
        text('T', 12, 26, 'Am Rahmen'),                                                        # Text auf dem Rahmen
        text('T2', 50, 60, 'Innen'),
    ]
    return {'id': 'pg1', 'number': 1, 'title': '', 'scale': '1:1', 'captionAuto': False, 'caption': '',
            'showFrame': show_frame,
            'sectors': [{'id': 's1', 'heading': '', 'title': '', 'h': 100, 'v': [{'id': 'v1', 'x': 90}]},
                        {'id': 's2', 'heading': '', 'title': '', 'h': 139}],
            'objs': objs}


def _warn_doc(style=None, show_frame=True):
    s = {'preset': 'standard', 'lang': 'de'}
    s.update(style or {})
    return {'app': 'PotteryDrawer', 'version': 1, 'font': M.FONTS[0][1], 'style': s, 'pages': [_warn_page(show_frame)]}


def _py_warnings(doc):
    old = M.text_bbox_provider
    M.text_bbox_provider = None                 # wie die JS-Ersatzbox ohne DOM (els leer)
    try:
        st = M.AppState(doc=clone(doc))
        M.check_boundaries(st)
        return clone(st.warnings)
    finally:
        M.text_bbox_provider = old


def _js_warnings(docs):
    src = JH.app_src()
    names = ['parseScale', 'imgCorners', 'childBBox', 'isVorlage', 'itemBBoxLocal', 'itemBBox', 'objBBox',
             'layout', 'cols', 'segX', 'boundarySegs', 'polyCrosses', 'childHullBBox', 'segOverlaps', 'hullPage', 'checkBoundaries']
    funcs = '\n'.join(JH.extract_js(src, n) for n in names)
    script = """
const fs = require('fs');
const G = require(%s).G;
%s
%s
var S = null, els = {};
function page() { return S.doc.pages[S.pi]; }
function isc(item) { return parseScale(item.scale); }
function toPage(item, p) { var s = isc(item); return { x: item.x + p.x * s, y: item.y + p.y * s }; }
function updateWarnUI() {}
const docs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const res = docs.map(function (doc) {
  S = { doc: doc, pi: 0, warnings: [], warnIdx: 0 };
  checkBoundaries();
  return S.warnings;
});
process.stdout.write(JSON.stringify(res));
""" % (json.dumps(JH.GEOM_JS), JH.prelude(src), funcs)
    return JH.run(script, docs)


def test_js_parity_check_boundaries():
    if not JH.node():
        print('WARN: node fehlt – Parität übersprungen')
        return
    docs = [
        _warn_doc(),                                                                    # alles an
        _warn_doc({'frame': False, 'hlines': False, 'vlines': False}),                  # Stil zeichnet keine Linien
        _warn_doc(show_frame=False),                                                    # Tafel ohne Rahmen
        _warn_doc({'frame': False, 'vlines': False}),                                   # nur Sektor-Trennlinien
    ]
    js = _js_warnings(docs)
    py = [_py_warnings(d) for d in docs]
    assert py == js, (py, js)
    w0 = js[0]
    assert {(x['id'], x['kind']) for x in w0} == {('A', 'frame'), ('C', 'divider'), ('D', 'vsplit'),
                                                 ('F', 'vsplit'), ('F', 'divider'), ('F2', 'divider'),
                                                 ('G', 'frame'), ('G', 'divider'), ('T', 'frame')}, w0
    assert all('ch' in x for x in w0 if x['id'] != 'T') and all(x['id'] != 'T' or 'ch' not in x for x in w0)
    assert js[1] == [] and js[2] == []
    assert {(x['id'], x['kind']) for x in js[3]} == {('C', 'divider'), ('F', 'divider'), ('F2', 'divider'),
                                                     ('G', 'divider')}, js[3]
    # warn_label
    old = M.text_bbox_provider
    M.text_bbox_provider = None
    try:
        st = M.AppState(doc=clone(docs[0]))
        M.check_boundaries(st)
        labels = [M.warn_label(st, w) for w in st.warnings]
    finally:
        M.text_bbox_provider = old
    assert 'Fund 1 kreuzt den Rahmen' in labels, labels
    assert 'Fund 3 kreuzt eine Trennlinie' in labels, labels
    assert 'Fund (ohne Nr.) kreuzt eine senkrechte Trennlinie' in labels, labels     # D ohne Nummer
    assert 'Text kreuzt den Rahmen' in labels, labels
    print('ok Parität checkBoundaries (Rahmen/Trennlinien/senkrechte, Bild gedreht, Text, verborgen, Stile) + warn_label')


# ---------------------------------------------------------------- 2. Parität handleSet (node)
def _js_handle_set(cases):
    src = JH.app_src()
    script = """
const fs = require('fs');
var S = { sel: { anchors: [] } };
%s
const cases = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const res = cases.map(function (cs) { S.sel.anchors = cs.anchors.slice(); return handleSet(cs.c); });
process.stdout.write(JSON.stringify(res));
""" % JH.extract_js(src, 'handleSet')
    return JH.run(script, cases)


def test_js_parity_handle_set():
    if not JH.node():
        print('WARN: node fehlt – Parität übersprungen')
        return
    open4 = path('o', [P(0, 0), P(10, 0), P(20, 0), P(30, 0)])
    closed4 = path('c', [P(0, 0), P(10, 0), P(10, 10), P(0, 10)], closed=True)
    cases = [{'c': open4, 'anchors': [1]}, {'c': open4, 'anchors': [0]}, {'c': open4, 'anchors': [3]},
             {'c': open4, 'anchors': [0, 2]}, {'c': open4, 'anchors': [9]}, {'c': open4, 'anchors': []},
             {'c': closed4, 'anchors': [0]}, {'c': closed4, 'anchors': [3]}, {'c': closed4, 'anchors': [1, 2]}]
    js = _js_handle_set(cases)
    st = M.AppState()
    for cs, j in zip(cases, js):
        st.sel['anchors'] = list(cs['anchors'])
        assert M.handle_set(st, cs['c']) == j, (cs['anchors'], M.handle_set(st, cs['c']), j)
    # Punkt 1 gewählt: eigener Griff beidseitig, Nachbarn zeigen die zugewandte Seite
    st.sel['anchors'] = [1]
    assert M.handle_set(st, open4) == [{'i': 0, 'ix': False, 'ox': True}, {'i': 1, 'ix': True, 'ox': True},
                                       {'i': 2, 'ix': True, 'ox': False}]
    # geschlossener Pfad läuft um
    st.sel['anchors'] = [0]
    assert M.handle_set(st, closed4) == [{'i': 0, 'ix': True, 'ox': True}, {'i': 1, 'ix': True, 'ox': False},
                                         {'i': 3, 'ix': False, 'ox': True}]
    print('ok Parität handleSet (offen, geschlossen, mehrere, außerhalb)')


# ---------------------------------------------------------------- 3. Warnknopf: erscheinen, klicken, durchwechseln
def test_warn_button():
    I18N.set_ui_lang('de')
    QSettings().remove('lang')
    st = M.AppState()
    pg = st.page()
    pg['sectors'] = [{'id': 's1', 'heading': '', 'title': '', 'h': 100, 'v': [{'id': 'v1', 'x': 90}]},
                     {'id': 's2', 'heading': '', 'title': '', 'h': 139}]
    A = item('A', 10, 100, '1:1', [path('a1', [P(0, 0), P(10, 0)])], no='1')
    D = item('D', 100, 50, '1:1', [path('d1', [P(0, 0), P(10, 0)])], no='4')
    pg['objs'] += [A, D]
    st.commit()
    assert [w['id'] for w in st.warnings] == ['A', 'D'], st.warnings
    w = make_window(st)
    cv = w.canvas
    assert w._warn.isVisible() and w._warn.text() == '\u26A0\uFE0E 2', (w._warn.isVisible(), w._warn.text())
    tip = w._warn.toolTip()
    assert 'Fund 1 kreuzt den Rahmen' in tip and 'Fund 4 kreuzt eine senkrechte Trennlinie' in tip
    assert 'Klick: betroffene Linie markieren (erlaubt bleibt es trotzdem)' in tip, tip

    # Klick aus einem Zeichenwerkzeug: Auswahlwerkzeug, Objekt samt Teil gewählt, Meldung mit (1/2)
    w.set_tool('pen')
    pump()
    v0 = dict(cv.view)
    w._warn.click()
    pump()
    assert st.tool == 'select'
    assert st.sel['ids'] == ['A'] and st.sel['child'] == {'item': 'A', 'id': 'a1'}, st.sel
    assert 'Fund 1 kreuzt den Rahmen' in w.last_toast and '(1/2)' in w.last_toast, w.last_toast
    assert cv.view == v0, (cv.view, v0)                        # Objekt war sichtbar: Ansicht bleibt
    shot(w, 'warn_statusleiste.png')

    # zweiter Klick: nächste Warnung; dritter: wieder die erste (Durchwechseln)
    w._warn.click()
    pump()
    assert st.sel['ids'] == ['D'] and st.sel['child'] == {'item': 'D', 'id': 'd1'} and '(2/2)' in w.last_toast
    w._warn.click()
    pump()
    assert st.sel['ids'] == ['A'] and '(1/2)' in w.last_toast

    # Ansicht weit weg: erst dann zoomt der Klick das Objekt heran
    cv.view = {'x': 1000.0, 'y': 1000.0, 'z': cv.view['z']}
    cv._apply_view()
    pump()
    w._warn.click()
    pump()
    v = cv.view
    b = M.obj_bbox(st, D)
    assert st.sel['ids'] == ['D']               # Durchwechseln geht weiter: nach A, D, A kommt wieder D
    assert v['x'] <= b['x0'] and v['y'] <= b['y0'] and b['x1'] <= v['x'] + cv.width() / v['z'] \
        and b['y1'] <= v['y'] + cv.height() / v['z'], (v, b)

    # im Direktauswahl-Werkzeug bleibt das Werkzeug stehen
    w.set_tool('direct')
    pump()
    w._warn.click()
    pump()
    assert st.tool == 'direct'

    # Kreuzen bleibt erlaubt: Objekte bleiben unverändert, nur die Warnung verschwindet mit dem Objekt
    A2 = st.obj_by_id('A')
    D2 = st.obj_by_id('D')
    A2['hidden'] = True
    D2['x'] = 50
    D2['y'] = 60
    cv.commit()
    pump()
    assert st.warnings == [] and not w._warn.isVisible()
    close_window(w)
    print('ok Warnknopf: erscheint/verschwindet, wählt Objekt + Teil, wechselt durch, zoomt nur außerhalb der Ansicht')


# ---------------------------------------------------------------- 4. Direktauswahl: Nachbargriffe ziehen
def test_neighbour_handle_drag():
    I18N.set_ui_lang('de')
    st = M.AppState()
    c = path('p1', [P(0, 0, 0, 0, 3, 1), P(10, 0, -3, -1, 3, 1), P(20, 0, -3, -1, 0, 0)])
    it = item('V', 60, 80, '1:1', [c], no='1')
    st.page()['objs'].append(it)
    st.commit()
    w = make_window(st)
    cv = w.canvas
    w.set_tool('direct')
    st.sel = {'ids': ['V'], 'child': {'item': 'V', 'id': 'p1'}, 'anchors': [1], 'seg': None}
    cv.zoom_to({'x0': 50, 'y0': 70, 'x1': 90, 'y1': 95})
    cv.refresh()
    pump()
    shot(w, 'direkt_nachbargriffe.png')

    # Ausgangsgriff des VORIGEN Punkts (zugewandt) ziehen: nur er ändert sich
    a0 = M.to_page(it, {'x': 0 + 3, 'y': 0 + 1})               # Griffende von P0.out in Seiten-mm
    drag(cv, (a0['x'], a0['y']), (a0['x'] + 2, a0['y'] + 3))
    p0, p1, p2 = it['ch'][0]['pts']
    assert abs(p0['ox'] - 5) < 1e-9 and abs(p0['oy'] - 4) < 1e-9, p0
    assert p0['ix'] == 0 and p0['iy'] == 0, p0                 # kein Griff auf der anderen Seite: bleibt 0
    assert (p1['ix'], p1['iy'], p1['ox'], p1['oy']) == (-3, -1, 3, 1), p1
    assert (p2['ix'], p2['iy']) == (-3, -1), p2

    # Eingangsgriff des NÄCHSTEN Punkts ziehen
    a2 = M.to_page(it, {'x': 20 - 3, 'y': 0 - 1})
    drag(cv, (a2['x'], a2['y']), (a2['x'] - 1, a2['y'] - 2))
    p0, p1, p2 = it['ch'][0]['pts']
    assert abs(p2['ix'] - (-4)) < 1e-9 and abs(p2['iy'] - (-3)) < 1e-9, p2
    assert (p1['ix'], p1['iy'], p1['ox'], p1['oy']) == (-3, -1, 3, 1), p1
    close_window(w)
    print('ok Direktauswahl: zugewandte Nachbargriffe sichtbar und ziehbar, ändern genau diesen Griff')


# ---------------------------------------------------------------- 5. Durchmesser-Ziehgriff
def test_dia_handle_drag():
    I18N.set_ui_lang('de')
    st = M.AppState()
    prof = path('pf', [P(0, 0), P(-8, 30, 2, -10, -2, 10), P(-5, 60), P(20, 62)])
    v = item('V', 60, 50, '1:2', [prof], dia=10, no='1')
    st.page()['objs'].append(v)
    st.commit()
    M.build_vessel(st, v)
    assert v['vprof'] == 'pf' and v['dia'] == 10
    w = make_window(st)
    cv = w.canvas
    st.select(['V'])
    cv.refresh()
    w.panel.refresh(True)
    pump()
    assert w.panel.fields['dia'].text() == '10'
    dh = M.dia_handle(v)
    vr = M.vessel_refs(v)
    assert dh is not None and abs(dh['x'] - (vr['axis'] + 10 * 5 * 0.5)) < 1e-9 and abs(dh['y'] - vr['rim']) < 1e-9
    shot(w, 'durchmesser_griff.png')

    hints = []
    cv.hintChanged.connect(hints.append)

    # 10 -> 14 cm: Griff nach außen ziehen (0,5-cm-Schritte); Hinweis während des Ziehens, Feld rechts danach
    target = (vr['axis'] + 14 * 5 * 0.5, dh['y'])
    press_move(cv, (dh['x'], dh['y']), target)
    assert st.drag_hint and 'Rand-Ø' in st.drag_hint and '14' in st.drag_hint, st.drag_hint
    assert M.status_hint(st) == st.drag_hint                   # status_hint bevorzugt den Zieh-Hinweis
    assert any('Rand-Ø' in h and '14' in h for h in hints), hints   # hintChanged hat ihn gemeldet
    release(cv, target)
    pump(6)
    assert v['dia'] == 14, v['dia']
    assert st.drag_hint is None and 'Rand-Ø' not in M.status_hint(st)
    assert any('Rand-Ø' not in h for h in hints[-1:]), hints[-3:]   # nach dem Loslassen wieder der normale Hinweis
    assert w.panel.fields['dia'].text() == '14', w.panel.fields['dia'].text()
    dh2 = M.dia_handle(v)
    assert abs(dh2['x'] - (M.vessel_refs(v)['axis'] + 14 * 5 * 0.5)) < 1e-9     # Griff sitzt am neuen Randende

    # ⇧ = 1-mm-Schritte (0,1 cm)
    raw = 13.87
    tgt2 = (M.vessel_refs(v)['axis'] + raw * 5 * 0.5, dh2['y'])
    drag(cv, (dh2['x'], dh2['y']), tgt2, SHIFT)
    assert abs(v['dia'] - 13.9) < 1e-9, v['dia']
    # ohne ⇧ hätte derselbe Zug 14 ergeben (0,5er-Raster) – zurück und nachprüfen
    dh3 = M.dia_handle(v)
    drag(cv, (dh3['x'], dh3['y']), tgt2)
    assert v['dia'] == 14, v['dia']

    # kleiner als 0,5 cm geht nicht: Zug bis zur Achse lässt den letzten gültigen Wert stehen
    dh4 = M.dia_handle(v)
    drag(cv, (dh4['x'], dh4['y']), (M.vessel_refs(v)['axis'], dh4['y']))
    assert v['dia'] >= 0.5, v['dia']

    # Rückgängig stellt 14 bzw. 13,9 bzw. 10 wieder her
    while st.obj_by_id('V')['dia'] != 10 and st.can_undo():
        cv.undo()
        pump()
    assert st.obj_by_id('V')['dia'] == 10
    pump(4)
    assert w.panel.fields['dia'].text() == '10', w.panel.fields['dia'].text()
    close_window(w)
    print('ok Rand-Ø ziehen: 10 -> 14 exakt, ⇧ = 0,1-Schritte, Minimum, Feld aktualisiert, drag_hint gesetzt/gelöscht, Rückgängig')


# ---------------------------------------------------------------- 6. drag_hint bei Drehen und Eckgriff
def test_drag_hint_rotate_scale():
    I18N.set_ui_lang('de')
    st = M.AppState()
    it = item('V', 60, 80, '1:1', [path('p1', [P(0, 0), P(20, 0), P(20, 20)])], no='1')
    st.page()['objs'].append(it)
    st.commit()
    w = make_window(st)
    cv = w.canvas
    st.select(['V'])
    cv.refresh()
    pump()
    px = cv.px()
    gb = M.sel_bbox(st, st.sel_objs())
    pd = 1.5 * px
    G2 = {'x0': gb['x0'] - pd, 'y0': gb['y0'] - pd, 'x1': gb['x1'] + pd, 'y1': gb['y1'] + pd}
    RH = M.rot_handle_sel(G2, px)
    press_move(cv, (RH['x'], RH['y']), (G2['x1'] + 20, (G2['y0'] + G2['y1']) / 2))
    assert st.drag_hint and 'Drehen um' in st.drag_hint, st.drag_hint
    assert M.status_hint(st) == st.drag_hint
    release(cv, (G2['x1'] + 20, (G2['y0'] + G2['y1']) / 2))
    pump()
    assert st.drag_hint is None
    cv.undo()
    pump()

    st.select(['V'])
    cv.refresh()
    pump()
    gb = M.sel_bbox(st, st.sel_objs())
    pd = 1.5 * cv.px()
    corner = (gb['x1'] + pd, gb['y1'] + pd)
    press_move(cv, corner, (corner[0] + 8, corner[1] + 8))
    assert st.drag_hint and 'Maßstab' in st.drag_hint, st.drag_hint
    release(cv, (corner[0] + 8, corner[1] + 8))
    pump()
    assert st.drag_hint is None
    close_window(w)
    print('ok drag_hint: Drehen und Eckgriff melden über status_hint, gelöscht nach dem Loslassen')


# ---------------------------------------------------------------- 7. Nachbesserungen (Review)
def _naive_warnings(st):
    """Referenz OHNE Vorfilter und ohne Kanten-Überspringen: jedes sichtbare Teil gegen jede Grenz-Strecke,
    Kreuzungstest direkt über M.seg_x auf der bei 8 abgeflachten Kurve (das alte, exakte Verhalten)."""
    def cross(poly, sg, closed):
        A, B = {'x': sg[0], 'y': sg[1]}, {'x': sg[2], 'y': sg[3]}
        n = len(poly)
        return any(M.seg_x(poly[i], poly[(i + 1) % n], A, B) for i in range(n if closed else n - 1))
    pg = st.page()
    segs = M.boundary_segs(st, pg)
    out = []
    for o in pg['objs']:
        if o.get('hidden'):
            continue
        if o.get('type') == 'item':
            for c in o['ch']:
                if c.get('hidden'):
                    continue
                if c.get('t') == 'img':
                    poly = [M.to_page(o, q) for q in M.img_corners(c)]
                elif c.get('t') == 'path' and len(c.get('pts') or []) > 1:
                    poly = [M.to_page(o, q) for q in G.flatten(c, 8)]
                else:
                    continue
                kinds = {}
                for sg in segs:
                    if sg[4] not in kinds and cross(poly, sg, c.get('t') == 'img' or bool(c.get('closed'))):
                        kinds[sg[4]] = 1
                        out.append({'id': o['id'], 'ch': c['id'], 'kind': sg[4], 'no': o.get('no')})
        else:
            b = M.obj_bbox(st, o)
            poly = [{'x': b['x0'], 'y': b['y0']}, {'x': b['x1'], 'y': b['y0']},
                    {'x': b['x1'], 'y': b['y1']}, {'x': b['x0'], 'y': b['y1']}]
            kinds = {}
            for sg in segs:
                if sg[4] not in kinds and cross(poly, sg, True):
                    kinds[sg[4]] = 1
                    out.append({'id': o['id'], 'kind': sg[4], 'no': None})
    return out


def test_check_boundaries_vorfilter_korrekt():
    """Der billige Kontrollpolygon-Vorfilter (child_hull_bbox) und das Kanten-Überspringen in poly_crosses ändern
    die Warnliste nie: Vergleich gegen die filterlose Referenz, auch wenn NUR die Griffe die Kurve über die Grenze
    ziehen (Anker-BBox allein läge ganz innen) oder eine Kante die Grenze exakt im Endpunkt berührt."""
    docs = [
        _warn_doc(),
        _warn_doc({'frame': False, 'vlines': False}),
    ]
    # Griffe ziehen die Kurve über die Trennlinie y = 125; die Anker (y = 120) bleiben ganz im Sektor 1:
    d = _warn_doc()
    d['pages'][0]['objs'] = [
        item('H', 0, 0, '1:1', [path('h1', [P(40, 120, ox=0, oy=14), P(60, 120, ix=0, iy=14)])], no='21'),
        item('H2', 0, 0, '1:1', [path('h2', [P(40, 110), P(60, 110)])], no='22'),       # ganz innen
        item('H3', 0, 0, '1:1', [path('h3', [P(50, 115), P(50, 125)])], no='23'),       # berührt y=125 exakt im Endpunkt
        item('H4', 0, 0, '1:1', [path('h4', [P(40, 125), P(60, 125)])], no='24'),       # kollinear auf der Trennlinie
    ]
    docs.append(d)
    old = M.text_bbox_provider
    M.text_bbox_provider = None
    try:
        for doc in docs:
            st = M.AppState(doc=clone(doc))
            M.check_boundaries(st)
            assert st.warnings == _naive_warnings(st), (st.warnings, _naive_warnings(st))
        st = M.AppState(doc=clone(docs[-1]))
        M.check_boundaries(st)
        ids = {w['id'] for w in st.warnings}
        assert 'H' in ids and 'H3' in ids and 'H2' not in ids, st.warnings   # Griff-Fall gewarnt, Innen-Fall nicht
    finally:
        M.text_bbox_provider = old
    print('ok Vorfilter: Kontrollpolygon-Hülle und Kanten-Überspringen ändern die Warnliste nicht (Griff-/Berühr-Fälle)')


def test_check_boundaries_budget():
    """Leistung: check_boundaries läuft bei jedem commit – auch eine volle Tafel (40 Funde, 30-Punkt-Kurven)
    muss deutlich unter dem alten Stand bleiben (vorher ~24/52 ms: BBox-Vorfilter flachte jede Kurve bei 16 ab)."""
    import time

    def mkpts(n=30):
        return [P(j * 0.6, 0.3 * ((j * 7) % 5), ix=-0.2, iy=0.1, ox=0.2, oy=-0.1) for j in range(n)]
    inner = [item('I%d' % i, 20 + (i % 8) * 8, 35 + (i // 8) * 10, '1:1', [path('c%d' % i, mkpts())], no=str(i))
             for i in range(40)]
    bad = []
    for i in range(40):
        pts = [P(j * 2.0, (i % 10) + 0.3 * ((j * 7) % 5), ix=-0.5, iy=0.2, ox=0.5, oy=-0.2) for j in range(30)]
        bad.append(item('B%d' % i, 15 + (i % 8) * 20, 30 + (i // 8) * 20, '1:1', [path('b%d' % i, pts)], no=str(i)))
    res = []
    for objs, limit in ((inner, 10.0), (bad, 35.0)):
        doc = _warn_doc()
        doc['pages'][0]['objs'] = objs
        st = M.AppState(doc=clone(doc))
        M.check_boundaries(st)
        best = min(_time_cb(st) for _ in range(3))                  # Bestwert von 3 Messungen gegen Lastspitzen
        res.append('%.2f ms (%d Warnungen, Grenze %g ms)' % (best, len(st.warnings), limit))
        assert best < limit, (best, limit, len(st.warnings))
    print('ok Budget check_boundaries: 40 innen %s; 40 kreuzend %s' % (res[0], res[1]))


def _time_cb(st, runs=10):
    import time
    t0 = time.perf_counter()
    for _ in range(runs):
        M.check_boundaries(st)
    return (time.perf_counter() - t0) / runs * 1000


def test_warn_button_textstil():
    """Warnzeichen als Textglyphe, nicht als Farb-Emoji: die Stilregel erzwingt 'Segoe UI Symbol' (Windows zeichnet
    U+26A0 sonst trotz VS15 als gelbes Emoji), und im gerenderten Knopf kommt kein Emoji-Gelb vor."""
    rule = W.WINDOW_STYLE.split('QPushButton#warn ')[1].split('}')[0]
    assert 'Segoe UI Symbol' in rule, rule
    st = M.AppState()
    st.page()['objs'].append(item('A', 10, 100, '1:1', [path('a1', [P(0, 0), P(10, 0)])], no='1'))
    M.check_boundaries(st)
    w = make_window(st)
    assert w._warn.isVisible() and w._warn.text() == '⚠︎ 1', w._warn.text()
    if sys.platform == 'win32':                     # Stilschrift aufgelöst und mit eigener ⚠-Glyphe (kein Emoji-Ersatz)
        from PySide6.QtGui import QFontInfo, QRawFont
        f = w._warn.font()
        assert QFontInfo(f).family() == 'Segoe UI Symbol', QFontInfo(f).family()
        assert QRawFont.fromFont(f).glyphIndexesForString('⚠')[0] != 0
    img = w._warn.grab().toImage()
    yellow = 0
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.red() > 240 and c.green() >= 195 and c.blue() < 110:   # sattes Emoji-Gelb (#ffcc4d); ClearType-
                yellow += 1                                             # Säume des Textglyphs bleiben unter g=195
    assert yellow == 0, '%d Emoji-gelbe Pixel im Warnknopf' % yellow
    pm = w._warn.grab()
    pm.scaled(pm.width() * 4, pm.height() * 4).save(os.path.join(OUT, 'warnknopf_textglyphe.png'))
    SHOTS.append(os.path.join(OUT, 'warnknopf_textglyphe.png'))
    close_window(w)
    print('ok Warnknopf: Textglyphe (Segoe UI Symbol), keine Emoji-Farbpixel')


if __name__ == '__main__':
    test_js_parity_check_boundaries()
    test_js_parity_handle_set()
    test_warn_button()
    test_neighbour_handle_drag()
    test_dia_handle_drag()
    test_drag_hint_rotate_scale()
    test_check_boundaries_vorfilter_korrekt()
    test_check_boundaries_budget()
    test_warn_button_textstil()
    print('Bildschirmfotos:')
    for s in SHOTS:
        print(' ', s)
    print('ALLE WARNUNGEN-TESTS BESTANDEN')
