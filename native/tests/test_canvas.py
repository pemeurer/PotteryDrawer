"""Tests für scherben.canvas:  python native/tests/test_canvas.py"""
import math
import os
import tempfile
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent, QMouseEvent, QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)

from scherben import geom as G, model as M, render as R  # noqa: E402
from scherben.canvas import Canvas  # noqa: E402

SCRATCH = os.path.join(tempfile.gettempdir(), 'potterydrawer_test')
os.makedirs(SCRATCH, exist_ok=True)
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from samplepath import SCANBASE  # noqa: E402
PNG = SCANBASE + r'\1\kak_42,7_dm26_83g.png'
L, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
NOMOD, SHIFT, ALT, CTRL = (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier,
                           Qt.KeyboardModifier.AltModifier, Qt.KeyboardModifier.ControlModifier)


# ---------------------------------------------------------------- Hilfen
def mk(w=1000, h=800):
    st = M.AppState()
    st.commit()
    cv = Canvas(st)
    cv.resize(w, h)
    cv.fit()
    cv.log = {'sel': 0, 'doc': 0, 'hint': [], 'tool': [], 'toast': [], 'text': 0, 'zoom': [], 'pos': [], 'proj': []}
    cv.selectionChanged.connect(lambda: cv.log.__setitem__('sel', cv.log['sel'] + 1))
    cv.documentChanged.connect(lambda: cv.log.__setitem__('doc', cv.log['doc'] + 1))
    cv.hintChanged.connect(cv.log['hint'].append)
    cv.toolChanged.connect(cv.log['tool'].append)
    cv.toast.connect(lambda m, ms: cv.log['toast'].append((m, ms)))
    cv.textEditRequested.connect(lambda: cv.log.__setitem__('text', cv.log['text'] + 1))
    cv.zoomChanged.connect(cv.log['zoom'].append)
    cv.cursorMoved.connect(lambda x, y: cv.log['pos'].append((x, y)))
    cv.projectDropped.connect(cv.log['proj'].append)
    return st, cv


def _mouse(cv, typ, x, y, button, buttons, mods):
    q = (x if isinstance(x, QPointF) else cv.to_screen({'x': x, 'y': y}))
    ev = QMouseEvent(typ, q, QPointF(cv.mapToGlobal(q.toPoint())), button, buttons, mods)
    QApplication.sendEvent(cv, ev)


def press(cv, x, y, mods=NOMOD, btn=L):
    _mouse(cv, QEvent.Type.MouseButtonPress, x, y, btn, btn, mods)


def move(cv, x, y, mods=NOMOD, btn=L):
    _mouse(cv, QEvent.Type.MouseMove, x, y, NO, btn, mods)


def release(cv, x, y, mods=NOMOD, btn=L):
    _mouse(cv, QEvent.Type.MouseButtonRelease, x, y, btn, NO, mods)


def click(cv, x, y, mods=NOMOD):
    move(cv, x, y, mods, NO)
    press(cv, x, y, mods)
    release(cv, x, y, mods)


def dblclick(cv, x, y):
    click(cv, x, y)
    _mouse(cv, QEvent.Type.MouseButtonDblClick, x, y, L, L, NOMOD)
    release(cv, x, y)


def drag(cv, a, b, mods=NOMOD, steps=4, btn=L):
    """Ziehen von a nach b (Seiten-mm, vorab in Bildschirmpunkte umgerechnet – die Ansicht darf sich dabei ändern)."""
    pts = [cv.to_screen({'x': a[0] + (b[0] - a[0]) * i / steps, 'y': a[1] + (b[1] - a[1]) * i / steps}) for i in range(steps + 1)]
    press(cv, pts[0], None, mods, btn)
    for q in pts[1:]:
        move(cv, q, None, mods, btn)
    release(cv, pts[-1], None, mods, btn)


def key(cv, k, text='', mods=NOMOD):
    ev = QKeyEvent(QEvent.Type.KeyPress, k, mods, text)
    QApplication.sendEvent(cv, ev)
    acc = ev.isAccepted()
    QApplication.sendEvent(cv, QKeyEvent(QEvent.Type.KeyRelease, k, mods, text))
    return acc


def close(a, b, eps=1e-6):
    return abs(a - b) <= eps


def add_item(st, x, y, pts, closed=False, scale='1:3', **kw):
    it = {'id': M.uid(), 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': kw.pop('no', ''), 'showScale': 'auto',
          'ch': [dict({'id': M.uid(), 't': 'path', 'pts': [G.pt(px, py) for px, py in pts], 'closed': closed,
                       'stroke': M.INK, 'width': 0.5, 'fill': 'none', 'dash': 'solid'}, **kw)]}
    st.page()['objs'].append(it)
    return it


# ---------------------------------------------------------------- Tests
def test_contract():
    st, cv = mk()
    for n in ('selectionChanged', 'documentChanged', 'hintChanged', 'cursorMoved', 'zoomChanged', 'toolChanged', 'toast',
              'textEditRequested', 'projectDropped', 'set_tool', 'tool', 'fit', 'zoom_100', 'zoom_selection', 'zoom_by',
              'refresh', 'commit', 'undo', 'redo', 'finish_pen', 'start_calibration', 'view_center', 'page_changed',
              'is_pen_active'):
        assert hasattr(cv, n), n
    assert cv.focusPolicy() == Qt.FocusPolicy.StrongFocus and cv.hasMouseTracking() and cv.acceptDrops()
    # fit wie JS
    z = min(1000 / 226, 800 / 313)
    assert close(cv.view['z'], z) and close(cv.view['x'], -(1000 / z - 210) / 2) and close(cv.view['y'], -(800 / z - 297) / 2)
    cx, cy = cv.view_center()
    assert close(cx, 105) and close(cy, 148.5)
    cv.zoom_100()
    assert close(cv.view['z'], 96 / 25.4) and cv.log['zoom'][-1] == 100.0
    assert close(cv.view_center()[0], 105)
    cv.zoom_by(1000)
    assert cv.view['z'] == 120
    cv.zoom_by(1e-6)
    assert cv.view['z'] == 0.4
    cv.fit()
    for t in M.TOOLS:
        cv.set_tool(t)
        assert cv.tool() == t == st.tool
    assert cv.log['tool'] == M.TOOLS[1:], cv.log['tool']
    assert cv.cursor().shape() == Qt.CursorShape.OpenHandCursor
    cv.set_tool('pen')
    assert cv.cursor().shape() == Qt.CursorShape.CrossCursor and cv.log['hint'][-1] == M.HINTS['pen']
    cv.set_tool('text')
    assert cv.cursor().shape() == Qt.CursorShape.IBeamCursor
    cv.set_tool('select')
    assert cv.cursor().shape() == Qt.CursorShape.ArrowCursor
    move(cv, 50, 60, btn=NO)
    assert close(cv.log['pos'][-1][0], 50) and close(cv.log['pos'][-1][1], 60)
    print('ok contract')


def test_pen():
    st, cv = mk()
    cv.set_tool('pen')
    h0 = len(st.history)
    click(cv, 40, 60)
    assert cv.is_pen_active() and len(st.page()['objs']) == 1
    it = st.page()['objs'][0]
    assert it['x'] == 40 and it['y'] == 60 and it['scale'] == '1:3' and st.sel['ids'] == [it['id']]
    click(cv, 80, 60)
    drag(cv, (80, 100), (90, 110))                       # Kurvenpunkt
    path = it['ch'][0]
    assert len(path['pts']) == 3 and not path['closed']
    c = path['pts'][2]
    assert close(c['x'], 120, 1e-6) and close(c['y'], 120, 1e-6)
    assert close(c['ox'], 30, 1e-6) and close(c['oy'], 30, 1e-6) and close(c['ix'], -30, 1e-6) and close(c['iy'], -30, 1e-6)
    assert path['pts'][1]['ox'] == 0 and path['pts'][1]['ix'] == 0
    assert len(st.history) == h0, 'Stift schreibt erst am Ende in den Verlauf'
    assert 'Zeichnet in Fund (ohne Nr.)' in cv.log['hint'][-1]
    # ⇧ = 45°
    click(cv, 40.5, 100 + 30, SHIFT)                      # von (80,100) aus: links unten -> 135°
    d = path['pts'][3]
    assert close(abs(d['x'] - 120), abs(d['y'] - 120), 1e-6), d
    click(cv, 20, 90)
    assert len(path['pts']) == 5
    # Rückgängig beim Zeichnen nimmt den letzten Punkt weg
    cv.undo()
    assert len(path['pts']) == 4 and cv.is_pen_active()
    assert key(cv, Qt.Key.Key_Backspace)
    assert len(path['pts']) == 3 and cv.is_pen_active() and len(st.history) == h0
    cv.grab()                                             # Vorschau zeichnen darf nicht scheitern
    click(cv, 40, 60)                                     # Startpunkt = schließen
    assert not cv.is_pen_active() and path['closed'] and len(path['pts']) == 3
    assert len(st.history) == h0 + 1 and st.sel['ids'] == [it['id']] and cv.log['doc'] >= 1
    # Strg-Kürzel behandelt die Zeichenfläche nicht
    assert not key(cv, Qt.Key.Key_Z, 'z', CTRL)
    assert len(st.page()['objs']) == 1 and st.hidx == h0
    # ⌫ = Rückgängig, danach Wiederherstellen
    assert key(cv, Qt.Key.Key_Backspace)
    assert st.page()['objs'] == [] and st.hidx == h0 - 1
    cv.redo()
    assert len(st.page()['objs']) == 1 and st.page()['objs'][0]['ch'][0]['closed']
    # Enter beendet, Esc beendet, Doppelklick beendet
    key(cv, Qt.Key.Key_N, 'n')
    assert st.sel['ids'] == [] and cv.log['toast'][-1][0] == 'Die nächste Linie beginnt einen neuen Fund.'
    click(cv, 100, 60); click(cv, 120, 60); click(cv, 120, 80)
    key(cv, Qt.Key.Key_Return, '\r')
    assert not cv.is_pen_active() and len(st.page()['objs']) == 2
    p2 = st.page()['objs'][1]['ch'][0]
    assert len(p2['pts']) == 3 and not p2['closed']
    click(cv, 123, 84); click(cv, 150, 90)                # zeichnet in denselben (gewählten) Fund weiter (Start ≤ 5 mm daneben)
    key(cv, Qt.Key.Key_Escape)
    assert not cv.is_pen_active() and len(st.page()['objs']) == 2 and len(st.page()['objs'][1]['ch']) == 2
    click(cv, 130, 94); click(cv, 150, 120)
    dblclick(cv, 170, 120)                                # wie JS: der Doppelklick-Punkt selbst wird verworfen
    assert not cv.is_pen_active()
    p4 = st.page()['objs'][1]['ch'][2]
    assert len(p4['pts']) == 2, len(p4['pts'])
    # Werkzeugwechsel schließt offenen Pfad ab
    click(cv, 100, 124); click(cv, 50, 200)
    assert key(cv, Qt.Key.Key_V, 'v')
    assert st.tool == 'select' and not cv.is_pen_active() and len(st.page()['objs'][1]['ch']) == 4
    print('ok pen')


def test_shapes():
    st, cv = mk()
    assert key(cv, Qt.Key.Key_L, 'l') and st.tool == 'line'
    drag(cv, (30, 150), (60, 170))
    it = st.page()['objs'][0]
    ln = it['ch'][0]

    def allp():             # Formen, die mehr als 5 mm neben dem gewählten Fund beginnen, sind neue Funde
        return [c for o in st.page()['objs'] for c in o['ch']]
    assert len(ln['pts']) == 2 and not ln['closed']
    assert close(ln['pts'][1]['x'], 90, 1e-6) and close(ln['pts'][1]['y'], 60, 1e-6)
    drag(cv, (30, 180), (60, 182), SHIFT)                 # ⇧ = waagrecht
    l2 = allp()[1]
    assert close(l2['pts'][0]['y'], l2['pts'][1]['y'], 1e-6) and l2['pts'][1]['x'] > l2['pts'][0]['x']
    n = len(allp())
    drag(cv, (100, 100), (100.3, 100.2))                  # zu kurz: nichts
    assert len(allp()) == n
    key(cv, Qt.Key.Key_R, 'r')
    drag(cv, (70, 150), (100, 170))
    rc = allp()[-1]
    rit = next(o for o in st.page()['objs'] if any(c is rc for c in o['ch']))
    assert rc['closed'] and [(round(M.to_page(rit, p)['x'], 6), round(M.to_page(rit, p)['y'], 6)) for p in rc['pts']] ==         [(70, 150), (100, 150), (100, 170), (70, 170)]
    drag(cv, (70, 180), (100, 190), SHIFT)                # Quadrat
    sqr = allp()[-1]
    assert close(sqr['pts'][2]['x'] - sqr['pts'][0]['x'], 90, 1e-6) and close(sqr['pts'][2]['y'] - sqr['pts'][0]['y'], 90, 1e-6)
    key(cv, Qt.Key.Key_E, 'e')
    drag(cv, (110, 150), (150, 170))
    el = allp()[-1]
    assert el['closed'] and len(el['pts']) == 4 and any(p['ox'] or p['oy'] for p in el['pts'])
    bb = G.poly_bbox(G.flatten(el))
    assert abs(bb['x1'] - bb['x0'] - 120) < 0.5 and abs(bb['y1'] - bb['y0'] - 60) < 0.5
    drag(cv, (110, 180), (150, 190), SHIFT)               # Kreis
    bb = G.poly_bbox(G.flatten(allp()[-1]))
    assert abs((bb['x1'] - bb['x0']) - (bb['y1'] - bb['y0'])) < 0.5
    assert len(st.history) == 1 + 6                       # jede Form ein Verlaufsschritt, der verworfene Klick keiner
    print('ok shapes')


def test_free():
    st, cv = mk()
    key(cv, Qt.Key.Key_B, 'b')
    pts = [(30 + i * 1.5, 80 + 12 * math.sin(i / 6)) for i in range(60)]
    press(cv, *pts[0])
    for q in pts[1:]:
        move(cv, *q)
    assert st.free and len(st.free['pts']) == 60
    cv.grab()
    release(cv, *pts[-1])
    assert st.free is None
    path = st.page()['objs'][0]['ch'][0]
    assert 3 <= len(path['pts']) < 40 and not path['closed'], len(path['pts'])
    assert any(p['ox'] or p['oy'] for p in path['pts']), 'geglättet'
    for q in pts[::7]:                                    # Kurve bleibt nah an der Spur
        l = M.to_local(st.page()['objs'][0], {'x': q[0], 'y': q[1]})
        assert G.nearest(path, l)['dist'] * M.isc(st.page()['objs'][0]) < 1.2
    # geschlossene Schleife
    key(cv, Qt.Key.Key_N, 'n')
    circ = [(120 + 20 * math.cos(a / 40 * 2 * math.pi), 180 + 20 * math.sin(a / 40 * 2 * math.pi)) for a in range(41)]
    press(cv, *circ[0])
    for q in circ[1:]:
        move(cv, *q)
    release(cv, *circ[-1])
    loop = st.page()['objs'][1]['ch'][0]
    assert loop['closed'] and len(loop['pts']) >= 4
    # zu kurzer Strich: leerer Fund verschwindet wieder
    key(cv, Qt.Key.Key_N, 'n')
    click(cv, 60, 240)
    assert len(st.page()['objs']) == 2
    print('ok free')


def test_select():
    st, cv = mk()
    st.snap = False                                        # genaue Verschiebung; Einrasten prüft test_runde2_funktionen
    a = add_item(st, 40, 60, [(0, 0), (90, 0), (90, 60), (0, 60)], True)      # 30 x 20 mm auf dem Papier
    b = add_item(st, 120, 60, [(0, 0), (60, 60)])
    t = {'id': M.uid(), 'type': 'text', 'x': 40, 'y': 120, 'text': 'Hallo Welt', 'size': 10, 'bold': False, 'italic': False,
         'align': 'start', 'font': None}
    st.page()['objs'].append(t)
    cv.commit()
    h0 = len(st.history)
    # Klick wählt, Ziehen verschiebt
    drag(cv, (55, 60), (65, 65))
    assert st.sel['ids'] == [a['id']] and close(a['x'], 50, 1e-6) and close(a['y'], 65, 1e-6)
    assert len(st.history) == h0 + 1 and cv.log['sel'] >= 1
    click(cv, 135, 75)                                    # nur Klick: keine Bewegung, kein Verlauf
    assert st.sel['ids'] == [b['id']] and len(st.history) == h0 + 1
    click(cv, 55, 65, SHIFT)                              # ⇧ schaltet um
    assert st.sel['ids'] == [b['id'], a['id']]
    drag(cv, (135, 75), (135, 85))                        # beide zusammen
    assert close(a['y'], 75, 1e-6) and close(b['y'], 70, 1e-6)
    click(cv, 135, 85, SHIFT)
    assert st.sel['ids'] == [a['id']]
    # Text treffen (Box aus Schriftmetrik)
    tb = M.obj_bbox(st, t)
    click(cv, (tb['x0'] + tb['x1']) / 2, (tb['y0'] + tb['y1']) / 2)
    assert st.sel['ids'] == [t['id']]
    dblclick(cv, (tb['x0'] + tb['x1']) / 2, (tb['y0'] + tb['y1']) / 2)
    assert cv.log['text'] == 1
    # Klick ins Leere leert, Rahmen wählt vollständig umschlossene Objekte
    click(cv, 100, 200)
    assert st.sel['ids'] == []
    press(cv, 45, 70)
    move(cv, 100, 100)
    assert cv.marquee and close(cv.marquee['x1'], 100, 1e-6)
    cv.grab()
    move(cv, 190, 100)
    release(cv, 190, 100)
    assert cv.marquee is None and st.sel['ids'] == [a['id'], b['id']], st.sel
    drag(cv, (30, 110), (200, 130))
    assert st.sel['ids'] == [t['id']]
    # Pfeiltasten, Entf, Esc
    key(cv, Qt.Key.Key_Right)
    key(cv, Qt.Key.Key_Down, mods=SHIFT)
    assert close(t['x'], 40.1, 1e-9) and close(t['y'], 121, 1e-9)
    key(cv, Qt.Key.Key_Delete)
    assert t not in st.page()['objs'] and len(st.page()['objs']) == 2
    click(cv, 55, 75)
    assert st.sel['ids'] == [a['id']]
    key(cv, Qt.Key.Key_Escape)
    assert st.sel['ids'] == []
    # Doppelklick auf Linie -> Direktauswahl mit gewähltem Teil
    dblclick(cv, 65, 75)
    assert st.tool == 'direct' and st.sel['child'] == {'item': a['id'], 'id': a['ch'][0]['id']}
    assert cv.log['tool'][-1] == 'direct'
    print('ok select')


def test_scale_corner():
    st, cv = mk()
    a = add_item(st, 40, 60, [(0, 0), (90, 0), (90, 60), (0, 60)], True)
    cv.commit()
    click(cv, 55, 60)
    assert st.sel_item() is a
    # Ecke unten rechts (70,80) von der festen Ecke (40,60) wegziehen: Faktor 1,52 -> rastet auf 1:2
    press(cv, 70, 80)
    move(cv, 40 + 30 * 1.2, 60 + 20 * 1.2)
    assert a['scale'] != '1:3' and 'Maßstab' in cv.log['hint'][-1]
    move(cv, 40 + 30 * 1.52, 60 + 20 * 1.52)
    release(cv, 40 + 30 * 1.52, 60 + 20 * 1.52)
    assert a['scale'] == '1:2', a['scale']
    bb = M.item_bbox(a, False)
    assert close(bb['x0'], 40, 1e-6) and close(bb['y0'], 60, 1e-6) and close(bb['x1'], 85, 1e-6) and close(bb['y1'], 90, 1e-6)
    assert cv.log['hint'][-1] == M.HINTS['select']
    # Alt = ohne Einrasten; Ecke oben links, feste Ecke unten rechts
    # (der Eckgriff sitzt wie im JS am um 1,5 px gepolsterten Auswahlrahmen)
    pd = 1.5 * cv.px()
    press(cv, 40 - pd, 60 - pd)
    move(cv, 85 - (45 + pd) * 1.03, 90 - (30 + pd) * 1.03, ALT)
    release(cv, 85 - (45 + pd) * 1.03, 90 - (30 + pd) * 1.03, ALT)
    assert a['scale'] not in M.SCALES and close(M.isc(a), 0.515, 0.003), a['scale']
    bb = M.item_bbox(a, False)
    # wie scaleObj im JS: Position exakt um den Faktor, Maßstab als Text auf 2 Stellen gerundet -> feste Ecke bis ~0,1 mm
    assert close(bb['x1'], 85, 0.1) and close(bb['y1'], 90, 0.1)
    assert len(st.history) == 4
    print('ok scale corner')


def test_divider():
    st, cv = mk()
    pg = st.page()
    assert M.add_sector(pg) is None
    pg['sectors'][0]['h'] = 60
    above = add_item(st, 40, 50, [(0, 0), (60, 30)])
    below = add_item(st, 40, 120, [(0, 0), (60, 30)])
    txt = {'id': M.uid(), 'type': 'text', 'x': 150, 'y': 150, 'text': 'x', 'size': 7, 'bold': False, 'italic': False, 'align': 'start', 'font': None}
    pg['objs'].append(txt)
    cv.commit()
    L0 = M.layout(pg)
    assert L0[1]['y0'] == 85
    drag(cv, (100, 85), (100, 105))
    L1 = M.layout(pg)
    assert close(L1[1]['y0'], 105, 1e-6) and close(pg['sectors'][0]['h'], 80, 1e-6)
    assert close(below['y'], 140, 1e-6) and close(txt['y'], 170, 1e-6) and above['y'] == 50
    assert st.sel['ids'] == [] and len(st.history) == 3
    drag(cv, (100, 105), (100, 95), ALT)                  # Alt: Inhalte bleiben stehen
    assert close(M.layout(pg)[1]['y0'], 95, 1e-6) and close(below['y'], 140, 1e-6)
    # Trennlinie hat Vorrang vor einer Vorzeichnung, die darüber liegt
    st.assets['a1'] = M.Asset('data:image/png;base64,', 10, 10)
    v = {'id': M.uid(), 'type': 'item', 'x': 20, 'y': 60, 'scale': '1:3', 'no': '', 'showScale': 'auto',
         'ch': [{'id': M.uid(), 't': 'img', 'asset': 'a1', 'x': 0, 'y': 0, 'w': 450, 'h': 300, 'rot': 0, 'opacity': 1, 'role': 'vorlage', 'name': 'v'}]}
    pg['objs'].append(v)
    cv.commit()
    drag(cv, (100, 95), (100, 100))
    assert close(M.layout(pg)[1]['y0'], 100, 1e-6) and v['x'] == 20
    cv.grab()
    print('ok divider')


def test_label_drag():
    st, cv = mk()
    a = add_item(st, 40, 60, [(0, 0), (90, 0), (90, 60), (0, 60)], True, no='12')
    cv.commit()
    lp = M.label_pos(a)
    lb = M.label_bbox(st, a)
    assert lb and lb['x1'] > lb['x0']
    drag(cv, (lp['x'], lp['y'] - 1), (lp['x'] + 10, lp['y'] + 4))
    assert a['x'] == 40 and close(a['label']['dx'], 10, 1e-6) and close(a['label']['dy'], 5, 1e-6)
    assert st.sel['ids'] == [a['id']]
    print('ok label drag')


def test_direct():
    st, cv = mk()
    a = add_item(st, 40, 60, [(0, 0), (90, 0), (90, 60), (0, 60)], True, width=1.0, dash='dashed')
    cv.commit()
    cv.set_tool('direct')
    click(cv, 55, 60)                                     # Teil wählen: Stil wird übernommen
    path = a['ch'][0]
    assert st.sel['child'] == {'item': a['id'], 'id': path['id']} and st.style['width'] == 1.0 and st.style['dash'] == 'dashed'
    h0 = len(st.history)
    drag(cv, (70, 80), (75, 83))                          # Ankerpunkt 2 verschieben
    assert st.sel['anchors'] == [2] and close(path['pts'][2]['x'], 105, 1e-6) and close(path['pts'][2]['y'], 69, 1e-6)
    assert len(st.history) == h0 + 1
    click(cv, 40, 60, SHIFT)                              # ⇧: zweiter Anker
    assert st.sel['anchors'] == [2, 0]
    key(cv, Qt.Key.Key_Left, mods=SHIFT)                  # Pfeil verschiebt gewählte Anker um 1 mm Papier
    assert close(path['pts'][0]['x'], -3, 1e-6) and close(path['pts'][2]['x'], 102, 1e-6) and path['pts'][1]['x'] == 90
    key(cv, Qt.Key.Key_Right, mods=SHIFT)
    # Doppelklick auf die Linie fügt einen Punkt ein
    dblclick(cv, 55, 60)
    assert len(path['pts']) == 5 and st.sel['anchors'] == [1]
    assert close(path['pts'][1]['x'], 45, 0.2) and close(path['pts'][1]['y'], 0, 0.2), path['pts'][1]
    # Doppelklick auf einen Punkt: Ecke -> Kurve -> Ecke
    dblclick(cv, 70, 60)
    q = path['pts'][2]
    assert st.sel['anchors'] == [2] and (q['ox'] or q['oy']) and (q['ix'] or q['iy'])
    cv.grab()
    # Griff ziehen: glatter Punkt spiegelt die Richtung des anderen Griffs
    hp = M.to_page(a, {'x': q['x'] + q['ox'], 'y': q['y'] + q['oy']})
    il = math.hypot(q['ix'], q['iy'])
    drag(cv, (hp['x'], hp['y']), (hp['x'] + 6, hp['y'] - 4))
    assert close(math.hypot(q['ix'], q['iy']), il, 1e-6)
    assert abs(q['ix'] * q['oy'] - q['iy'] * q['ox']) < 1e-6 and q['ix'] * q['ox'] + q['iy'] * q['oy'] < 0
    hp = M.to_page(a, {'x': q['x'] + q['ox'], 'y': q['y'] + q['oy']})
    ix0 = q['ix']
    drag(cv, (hp['x'], hp['y']), (hp['x'] - 3, hp['y'] + 8), ALT)      # Alt: unabhängig
    assert q['ix'] == ix0 and abs(q['ix'] * q['oy'] - q['iy'] * q['ox']) > 1
    dblclick(cv, 70, 60)
    assert not (q['ox'] or q['oy'] or q['ix'] or q['iy'])
    # Entf löscht gewählte Anker
    key(cv, Qt.Key.Key_Delete)
    assert len(path['pts']) == 4
    # ganzes Teil ziehen
    x0 = [p['x'] for p in path['pts']]
    click(cv, 100, 200)
    assert st.sel['child'] is None
    drag(cv, (40, 70), (50, 70))
    assert st.sel['child'] and all(close(p['x'], x + 30, 1e-6) for p, x in zip(path['pts'], x0)) and a['x'] == 40
    # Bild: drehen (⇧ = 15°) und um die Mitte skalieren
    st.assets['a1'] = M.Asset('data:image/png;base64,', 10, 10)
    im = {'id': M.uid(), 't': 'img', 'asset': 'a1', 'x': 0, 'y': 0, 'w': 120, 'h': 90, 'rot': 0, 'opacity': 1, 'role': 'foto', 'name': 'f'}
    b = {'id': M.uid(), 'type': 'item', 'x': 120, 'y': 160, 'scale': '1:3', 'no': '', 'showScale': 'auto', 'ch': [im]}
    st.page()['objs'].append(b)
    cv.commit()
    click(cv, 140, 175)
    assert st.sel['child'] == {'item': b['id'], 'id': im['id']}
    cv.grab().save(os.path.join(SCRATCH, 'canvas_direct_img.png'))
    rh = M.rot_handle(b, im, cv.px())['p']
    cen = (140, 175)
    r = math.hypot(rh['x'] - cen[0], rh['y'] - cen[1])
    ang = math.radians(-90 + 40)
    drag(cv, (rh['x'], rh['y']), (cen[0] + r * math.cos(ang), cen[1] + r * math.sin(ang)), SHIFT, steps=6)
    assert im['rot'] == 45, im['rot']
    im['rot'] = 0
    drag(cv, (160, 190), (170, 197.5))                    # Ecke: Faktor 1,5 um die Mitte
    assert close(im['w'], 180, 1e-6) and close(im['h'], 135, 1e-6) and close(im['x'] + im['w'] / 2, 60, 1e-6)
    print('ok direct')


def test_fill():
    st, cv = mk()
    a = add_item(st, 40, 60, [(0, 0), (90, 0), (90, 60), (0, 60)], True)
    cv.commit()
    key(cv, Qt.Key.Key_G, 'g')
    assert st.tool == 'fill'
    h0 = len(st.history)
    click(cv, 55, 70)
    fills = [c for c in a['ch'] if c.get('fill') not in (None, 'none')]
    assert len(fills) == 1 and fills[0]['fill'] == '#1a1a1a' and len(st.history) == h0 + 1
    n = len(cv.log['toast'])
    click(cv, 150, 200)                                   # keine Fläche
    assert len(cv.log['toast']) == n + 1 and cv.log['toast'][-1][0] == M.FILL_FAIL and len(st.history) == h0 + 1
    # Fläche zwischen zwei offenen Linienzügen: Flutfüllung legt einen neuen Füllpfad an
    st2, cv2 = mk()
    b = add_item(st2, 40, 150, [(0, 0), (90, 0), (90, 60)])
    b['ch'].append({'id': M.uid(), 't': 'path', 'pts': [G.pt(90, 60), G.pt(0, 60), G.pt(0, 0)], 'closed': False,
                    'stroke': M.INK, 'width': 0.5, 'fill': 'none', 'dash': 'solid'})
    cv2.commit()
    st2.style['fill'] = '#8c8c8c'
    cv2.set_tool('fill')
    click(cv2, 55, 160)
    assert len(b['ch']) == 3 and b['ch'][0]['stroke'] == 'none' and b['ch'][0]['fill'] == '#8c8c8c' and b['ch'][0]['closed']
    print('ok fill')


def test_text_tool():
    st, cv = mk()
    key(cv, Qt.Key.Key_T, 't')
    assert st.tool == 'text'
    click(cv, 60, 90)
    o = st.page()['objs'][0]
    assert o['type'] == 'text' and o['x'] == 60 and o['y'] == 90 and o['text'] == 'Text' and o['size'] == 7
    assert st.tool == 'select' and st.sel['ids'] == [o['id']] and cv.log['text'] == 1 and cv.log['tool'][-1] == 'select'
    assert len(st.history) == 2
    print('ok text')


def test_view():
    st, cv = mk()
    # Rad: Punkt unter dem Zeiger bleibt stehen
    pos = QPointF(300, 250)
    before = cv.ev_pt(300, 250)
    z0 = cv.view['z']
    ev = QWheelEvent(pos, QPointF(cv.mapToGlobal(pos.toPoint())), QPoint(0, 0), QPoint(0, 120), NO, NOMOD, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(cv, ev)
    after = cv.ev_pt(300, 250)
    assert close(cv.view['z'], z0 * 1.0016 ** 100, 1e-9) and close(before['x'], after['x'], 1e-9) and close(before['y'], after['y'], 1e-9)
    ev = QWheelEvent(pos, QPointF(cv.mapToGlobal(pos.toPoint())), QPoint(0, 0), QPoint(0, -360), NO, NOMOD, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(cv, ev)
    assert cv.view['z'] < z0 and close(cv.ev_pt(300, 250)['x'], before['x'], 1e-9)
    for _ in range(80):
        QApplication.sendEvent(cv, QWheelEvent(pos, pos, QPoint(0, 0), QPoint(0, 1200), NO, NOMOD, Qt.ScrollPhase.NoScrollPhase, False))
    assert cv.view['z'] == 120
    for _ in range(80):
        QApplication.sendEvent(cv, QWheelEvent(pos, pos, QPoint(0, 0), QPoint(0, -1200), NO, NOMOD, Qt.ScrollPhase.NoScrollPhase, False))
    assert cv.view['z'] == 0.4
    cv.fit()
    vx, z = cv.view['x'], cv.view['z']
    QApplication.sendEvent(cv, QWheelEvent(pos, pos, QPoint(0, 0), QPoint(0, -120), NO, SHIFT, Qt.ScrollPhase.NoScrollPhase, False))
    assert close(cv.view['x'], vx + 100 / z, 1e-9) and cv.view['z'] == z
    cv.fit()
    # mittlere / rechte Taste, Hand, Leertaste verschieben die Ansicht
    vx, vy = cv.view['x'], cv.view['y']
    drag(cv, (50, 50), (60, 70), btn=Qt.MouseButton.MiddleButton)
    assert close(cv.view['x'], vx - 10, 1e-6) and close(cv.view['y'], vy - 20, 1e-6) and st.page()['objs'] == []
    cv.fit()
    drag(cv, (50, 50), (40, 50), btn=Qt.MouseButton.RightButton)
    assert close(cv.view['x'], vx + 10, 1e-6)
    cv.fit()
    cv.set_tool('pen')
    QApplication.sendEvent(cv, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, NOMOD, ' '))
    assert cv.space and cv.cursor().shape() == Qt.CursorShape.OpenHandCursor
    drag(cv, (50, 50), (60, 50))
    assert close(cv.view['x'], vx - 10, 1e-6) and st.page()['objs'] == [] and not cv.is_pen_active()
    QApplication.sendEvent(cv, QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Space, NOMOD, ' '))
    assert not cv.space and cv.cursor().shape() == Qt.CursorShape.CrossCursor
    cv.fit()
    key(cv, Qt.Key.Key_H, 'h')
    drag(cv, (50, 50), (50, 60))
    assert close(cv.view['y'], vy - 10, 1e-6)
    # + / - / F
    cv.fit()
    z = cv.view['z']
    key(cv, Qt.Key.Key_Plus, '+')
    assert close(cv.view['z'], z * 1.25, 1e-9)
    key(cv, Qt.Key.Key_Minus, '-')
    assert close(cv.view['z'], z, 1e-9)
    a = add_item(st, 40, 60, [(0, 0), (90, 0), (90, 60), (0, 60)], True)
    cv.commit()
    st.select([a['id']])
    key(cv, Qt.Key.Key_F, 'f')
    assert close(cv.view['z'], min(1000 / (30 * 1.3), 800 / (20 * 1.3), 60), 1e-6)
    cx, cy = cv.view_center()
    assert close(cx, 55, 1e-6) and close(cy, 70, 1e-6)
    st.select([])
    cv.zoom_selection()
    assert close(cv.view['z'], min(1000 / 226, 800 / 313))
    # O = Vorzeichnungen ein/aus
    key(cv, Qt.Key.Key_O, 'o')
    assert st.show_vorlagen is False and cv.log['toast'][-1][0] == 'Vorzeichnungen ausgeblendet'
    key(cv, Qt.Key.Key_O, 'o')
    assert st.show_vorlagen is True
    assert not key(cv, Qt.Key.Key_F1) and not key(cv, Qt.Key.Key_S, 's', CTRL) and not key(cv, Qt.Key.Key_Q, 'q')
    print('ok view')


def test_calibration_and_pages():
    st, cv = mk()
    a = add_item(st, 40, 60, [(0, 0), (90, 0)])
    cv.commit()
    cv.start_calibration(a['id'])
    assert st.calib == {'item': a['id']} and cv.log['hint'][-1] == M.CALIB_HINT and cv.log['toast'][-1][1] == 6000
    asked = []
    cv._ask_calib_length = lambda d: (asked.append(d), '45')[1]
    click(cv, 40, 60)
    assert st.calib and st.calib['p1'] and len(st.page()['objs'][0]['ch'][0]['pts']) == 2
    move(cv, 60, 60, btn=NO)
    cv.grab()
    click(cv, 70, 60)
    assert asked == ['90'] and st.calib is None
    assert close(a['ch'][0]['pts'][1]['x'], 45, 1e-6) and a['approx'] is False and 'Kalibriert' in cv.log['toast'][-1][0]
    assert len(st.history) == 3 and cv.log['hint'][-1] == M.HINTS['select']
    cv.start_calibration(a['id'])
    key(cv, Qt.Key.Key_Escape)
    assert st.calib is None
    # Tafelwechsel
    M.add_page(st)
    cv.page_changed()
    assert st.pi == 1 and cv.drag is None
    cv.grab()
    M.switch_page(st, 0)
    cv.page_changed()
    assert st.page()['objs'][0]['id'] == a['id']
    # Projektdatei ablegen -> Signal
    cv.handle_drop([r'C:\x\Tafeln.scherben.JSON'])
    assert cv.log['proj'] == [r'C:\x\Tafeln.scherben.JSON']
    # unlesbares Bild -> Meldung, kein Fund
    bad = os.path.join(SCRATCH, 'kaputt.png')
    with open(bad, 'wb') as f:
        f.write(b'kein Bild')
    n = len(st.page()['objs'])
    cv.import_files([bad], 'foto')
    assert len(st.page()['objs']) == n and cv.log['toast'][-1][0].startswith('„kaputt.png“') and cv.log['toast'][-1][1] == 6000
    print('ok calibration, pages, drop')


def test_real_image_and_screenshots():
    if not os.path.exists(PNG):
        print('SKIP Beispielbild fehlt:', PNG)
        return
    st, cv = mk()
    pg = st.page()
    M.add_sector(pg)
    pg['sectors'][0]['h'] = 150
    cv.commit()
    cv.set_tool('select')
    t0 = time.perf_counter()
    cv.import_files([PNG], 'vorlage', {'x': 105, 'y': 100})      # 600 dpi im Bild: keine Rückfrage
    t_imp = time.perf_counter() - t0
    it = st.sel_item()
    assert it and it['ch'][0]['role'] == 'vorlage' and it.get('dia') == 26
    assert st.tool == 'pen' and st.show_vorlagen and cv.log['tool'][-1] == 'pen' and 'importiert' in cv.log['toast'][-1][0]
    assert len(st.history) == 3
    cv.zoom_selection()
    b = M.item_bbox(it, False)
    w, h = b['x1'] - b['x0'], b['y1'] - b['y0']
    q = lambda fx, fy: (b['x0'] + w * fx, b['y0'] + h * fy)      # noqa: E731
    cv.grab()                                                    # erster Aufbau (Mip-Stufen)
    click(cv, *q(0.25, 0.2))
    drag(cv, q(0.35, 0.45), q(0.40, 0.60))
    drag(cv, q(0.55, 0.70), q(0.65, 0.72))
    move(cv, *q(0.8, 0.5), btn=NO)
    assert cv.is_pen_active() and len(it['ch']) == 2 and len(it['ch'][1]['pts']) == 3
    shot1 = os.path.join(SCRATCH, 'canvas_pen_vorlage.png')
    assert cv.grab().save(shot1)
    # Leistung: Zeichnen mit sichtbarer Vorzeichnung (jede Bewegung baut die Szene neu auf)
    t0 = time.perf_counter()
    n = 30
    for i in range(n):
        cv.view['x'] += 0.5
        cv._apply_view()
        cv.grab()
    t_pan = (time.perf_counter() - t0) / n
    t0 = time.perf_counter()
    for i in range(n):
        move(cv, *q(0.8, 0.5 + i * 0.005), btn=NO)
        cv.grab()
    t_ui = (time.perf_counter() - t0) / n
    print('   Import %.2f s, Neuaufbau je Bild %.1f ms, nur Bedienebene %.1f ms' % (t_imp, t_pan * 1000, t_ui * 1000))
    assert t_pan < 0.12 and t_ui < 0.05
    key(cv, Qt.Key.Key_Return, '\r')
    assert not cv.is_pen_active()
    # zweites Bild: gewählter Fund mit Griffen, Sektor-Griffe, Beschriftung
    cv.set_tool('select')
    it['no'] = '1'
    a = add_item(st, 40, 200, [(0, 0), (120, 0), (150, 90), (-20, 90)], True, fill='#d0d0d0', no='2')
    cv.commit()
    st.select([a['id']])
    cv.fit()
    cv.zoom_by(1.6)
    cv.refresh()
    shot2 = os.path.join(SCRATCH, 'canvas_select_handles.png')
    assert cv.grab().save(shot2)
    # Direktauswahl am echten Bild
    cv.set_tool('direct')
    st.select([it['id']], {'item': it['id'], 'id': it['ch'][1]['id']}, [1])
    cv.refresh()
    assert cv.grab().save(os.path.join(SCRATCH, 'canvas_direct_path.png'))
    print('ok real image + screenshots:', shot1, shot2)


def test_perf_large_vorlage():
    """Flüssiges Neuzeichnen mit einer 3088x2120-Vorzeichnung (600 dpi) im Bild."""
    import numpy as np
    from PIL import Image
    rng = np.random.default_rng(1)
    arr = (200 + rng.integers(0, 55, (2120, 3088))).astype('uint8')
    arr[::40, :] = 60
    big = os.path.join(SCRATCH, 'gross_3088x2120.png')
    Image.fromarray(arr, 'L').save(big, dpi=(600, 600))
    st, cv = mk()
    cv.import_files([big], 'vorlage')
    it = st.sel_item()
    im = it['ch'][0]
    assert close(im['w'], 3088 / 600 * 25.4, 0.01) and st.tool == 'pen'
    cv.grab()                                              # dekodieren + Mip-Stufen (einmalig)
    res = []
    for zoom in ('fit', 'sel', 'close'):
        cv.fit() if zoom == 'fit' else cv.zoom_selection()
        if zoom == 'close':
            cv.zoom_by(4)
        cv.grab()
        t0 = time.perf_counter()
        for i in range(20):
            cv.view['x'] += 0.3
            cv._apply_view()
            cv.grab()
        res.append((time.perf_counter() - t0) / 20 * 1000)
    # Zeichenstift-Ziehen (Modell ändert sich bei jeder Bewegung)
    cv.zoom_selection()
    b = M.item_bbox(it, False)
    press(cv, b['x0'] + 10, b['y0'] + 10)
    t0 = time.perf_counter()
    for i in range(20):
        move(cv, b['x0'] + 11 + i * 0.3, b['y0'] + 12)
        cv.grab()
    t_pen = (time.perf_counter() - t0) / 20 * 1000
    release(cv, b['x0'] + 17, b['y0'] + 12)
    print('   Neuaufbau je Bild: ganze Tafel %.1f ms, Fund %.1f ms, nah %.1f ms; Stift ziehen %.1f ms' % (*res, t_pen))
    assert max(res) < 60 and t_pen < 60, (res, t_pen)
    print('ok perf')


if __name__ == '__main__':
    test_contract()
    test_pen()
    test_shapes()
    test_free()
    test_select()
    test_scale_corner()
    test_divider()
    test_label_drag()
    test_direct()
    test_fill()
    test_text_tool()
    test_view()
    test_calibration_and_pages()
    test_real_image_and_screenshots()
    test_perf_large_vorlage()
    print('ALLE CANVAS-TESTS OK')
