"""Runde 2: Einrasten, Stilvorlagen, Tafelsprache, Maßstabsangabe korrigieren, Über/Lizenz.
python native/tests/test_runde2_funktionen.py
Echte QApplication, kein app.exec(), keine modalen Dialoge. Bildschirmfotos im Scratch-Ordner native_test\\runde2.
Paritätstests: Funktionen aus js/app.js (node) mit Stub-Dokument, Textbreiten in beiden Fassungen gleich vereinfacht."""
import json
import os
import tempfile
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)

from PySide6.QtCore import QByteArray, QEvent, QPointF, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QKeyEvent, QMouseEvent, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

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
from scherben.canvas import Canvas  # noqa: E402

SCRATCH = os.path.join(tempfile.gettempdir(), 'potterydrawer_test')
OUT = os.path.join(SCRATCH, 'runde2')
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT, exist_ok=True)
L, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
NOMOD, ALT = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.AltModifier
SHOTS = []


# ---------------------------------------------------------------- Hilfen
def pump(n=4):
    for _ in range(n):
        app.processEvents()


def _mouse(cv, typ, p, button, buttons, mods):
    q = cv.to_screen({'x': p[0], 'y': p[1]})
    QApplication.sendEvent(cv, QMouseEvent(typ, q, QPointF(cv.mapToGlobal(q.toPoint())), button, buttons, mods))


def press(cv, p, mods=NOMOD):
    _mouse(cv, QEvent.Type.MouseMove, p, NO, NO, mods)
    _mouse(cv, QEvent.Type.MouseButtonPress, p, L, L, mods)


def move(cv, p, mods=NOMOD):
    _mouse(cv, QEvent.Type.MouseMove, p, NO, L, mods)


def release(cv, p, mods=NOMOD):
    _mouse(cv, QEvent.Type.MouseButtonRelease, p, L, NO, mods)
    pump()


def drag_open(cv, a, b, mods=NOMOD, steps=4):
    """Drücken bei a und in Schritten nach b ziehen (Seiten-mm), ohne loszulassen."""
    press(cv, a, mods)
    for i in range(1, steps + 1):
        move(cv, (a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps), mods)
    pump(2)


def drag(cv, a, b, mods=NOMOD):
    drag_open(cv, a, b, mods)
    release(cv, b, mods)


def key(w, k, text):
    for typ in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QApplication.sendEvent(w, QKeyEvent(typ, k, Qt.KeyboardModifier.NoModifier, text))
    pump()


def close(a, b, eps=1e-6):
    return abs(a - b) <= eps


def shot(widget, name):
    pump(6)
    path = os.path.join(OUT, name)
    widget.grab().save(path)
    SHOTS.append(path)
    return path


def profile_item(x, y, dia, no, scale='1:3', uns=False):
    """Fund mit geschlossenem Wandprofil (links, Original-mm) und Randdurchmesser; danach build_vessel."""
    pts = [G.pt(*q) for q in [(0, 0), (-8, 40), (-12, 80), (-4, 115), (30, 121), (30, 115), (2, 110), (-6, 80), (-2, 40), (6, 1)]]
    pts[1].update(ix=1, iy=-14, ox=-1, oy=14)
    pts[2].update(ix=-1, iy=-14, ox=1, oy=14)
    return {'id': M.uid(), 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': no, 'showScale': 'auto', 'dia': dia, 'diaUnsure': uns,
            'ch': [{'id': M.uid(), 't': 'path', 'pts': pts, 'closed': True, 'stroke': '#1a1a1a', 'width': 0.5, 'fill': 'none',
                    'dash': 'solid'}]}


def vessel_state(two=True):
    """Zustand mit Tafel 1: zwei ergänzte Gefäße (Ø 26 cm, Ø 14,5 cm unsicher), Tafel mit einem Sektor."""
    st = M.AppState()
    pg = st.page()
    pg['title'] = 'Grube 12'
    a = profile_item(22, 60, 26, '510')
    pg['objs'].append(a)
    M.build_vessel(st, a)
    if two:
        b = profile_item(118, 150, 14.5, '511', uns=True)
        pg['objs'].append(b)
        M.build_vessel(st, b)
    st.commit()
    return st


def make_window(st):
    w = W.MainWindow(st, autosave_path=None)
    w.resize(1500, 950)
    w.show()
    w.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    pump(10)
    w.canvas.fit()
    pump(4)
    return w


# ---------------------------------------------------------------- 1. Einrasten
def test_snap():
    QSettings().setValue('snap', True)
    st = vessel_state()
    w = make_window(st)
    cv = w.canvas
    assert st.snap and w.btn_snap.isChecked() and w.act_snap.isChecked()
    assert w.btn_snap.text() == '⌖ Einrasten' and 'Alt halten = frei' in w.btn_snap.toolTip()
    pg = st.page()
    a, b = pg['objs']
    ax_a = M.vessel_refs(a)['axis']
    rim_a = M.vessel_refs(a)['rim']
    assert ax_a is not None and rim_a is not None
    u = cv.px()
    # a) Achse an Achse: B so ziehen, dass seine Achse 3 px neben der von A landet -> rastet genau ein
    bb = M.item_bbox(b, True)
    grab = ((bb['x0'] + bb['x1']) / 2, bb['y1'] - 1.0)
    hit = M.hit_object(st, {'x': grab[0], 'y': grab[1]}, u)
    if hit is not b:                                             # Griffpunkt auf einer Linie von B suchen
        c = b['ch'][-1]
        q = M.to_page(b, c['pts'][len(c['pts']) // 2])
        grab = (q['x'], q['y'])
    ax_b = M.vessel_refs(b)['axis']
    dy = -12.0
    for e in (3, -3, 4, -4, 2, -2, 5, -5, 6, -6):                 # Abstand, bei dem die Achse das nächste Ziel ist
        dx = ax_a - ax_b + e * u
        M.snap_move(st, M.snap_prep(st, [b]), {'x': dx, 'y': dy}, u)
        if any(g.get('x') is not None and close(g['x'], ax_a) for g in st.guides):
            break
    st.guides = None
    b0 = (b['x'], b['y'])
    drag_open(cv, grab, (grab[0] + dx, grab[1] + dy))
    assert st.guides and any(g.get('x') is not None and close(g['x'], ax_a) for g in st.guides), st.guides
    shot(w, 'snap_achse_hilfslinie.png')
    release(cv, (grab[0] + dx, grab[1] + dy))
    # (bei einem symmetrischen Gefäß fallen Achse und bbox-Mitte fast zusammen – beide rasten auf die Achse von A)
    assert close(M.vessel_refs(b)['axis'], ax_a, 1e-2), (M.vessel_refs(b)['axis'], ax_a)
    assert not close(b['x'], b0[0] + dx, 1e-3)                     # eingerastet, nicht frei
    assert st.guides is None
    print('ok snap axis-to-axis')
    # d) Alt = frei: dieselbe Bewegung mit Alt -> genau um die Mausbewegung verschoben
    w.cmd_undo()
    pump()
    b = st.page()['objs'][1]
    assert close(b['x'], b0[0]) and close(b['y'], b0[1])
    drag_open(cv, grab, (grab[0] + dx, grab[1] + dy), ALT)
    assert not st.guides
    release(cv, (grab[0] + dx, grab[1] + dy), ALT)
    assert close(b['x'], b0[0] + dx, 1e-6) and close(b['y'], b0[1] + dy, 1e-6)
    print('ok Alt = free')
    # ausgeschaltet (Taste S) -> frei, Knopf und Einstellung folgen
    w.cmd_undo()
    pump()
    b = st.page()['objs'][1]
    key(cv, Qt.Key.Key_S, 's')
    assert not st.snap and not w.btn_snap.isChecked() and not w.act_snap.isChecked()
    assert QSettings().value('snap') in (False, 'false')
    assert w.last_toast == 'Einrasten aus (beim Ziehen Alt halten = frei)'
    drag(cv, grab, (grab[0] + dx, grab[1] + dy))
    assert close(b['x'], b0[0] + dx, 1e-6) and close(b['y'], b0[1] + dy, 1e-6)
    w.btn_snap.click()                                          # Schnellknopf schaltet wieder ein
    pump()
    assert st.snap and w.btn_snap.isChecked() and QSettings().value('snap') in (True, 'true')
    w.cmd_undo()
    pump()
    print('ok snap disabled = free, key S, quick button, QSettings')
    # b) Zellmitte: einziger Fund auf einer neuen Tafel, Mitte 2 px neben der Sektormitte
    w.add_page()
    pump()
    pg2 = st.page()
    c = profile_item(30, 90, 20, '7')
    pg2['objs'].append(c)
    M.build_vessel(st, c)
    w.canvas.commit()
    pump()
    u = cv.px()
    cb = M.item_bbox(c, True)
    q = M.to_page(c, c['ch'][0]['pts'][2])
    cx0 = (cb['x0'] + cb['x1']) / 2
    L0 = M.layout(pg2)[0]
    tdx = 105 - cx0 + 2 * u
    tdy = 40.0
    drag(cv, (q['x'], q['y']), (q['x'] + tdx, q['y'] + tdy))
    cb2 = M.item_bbox(c, True)
    mid = (cb2['x0'] + cb2['x1']) / 2
    assert close(mid, 105, 1e-9) or close(M.vessel_refs(c)['axis'], 105, 1e-9), (mid, M.vessel_refs(c)['axis'])
    assert L0['y0'] < (cb2['y0'] + cb2['y1']) / 2 < L0['y1']
    print('ok snap cell centre')
    # c) Trennlinien: waagrecht an die gleichmäßige Teilung, senkrecht an das Tafelviertel
    M.add_sector(pg2)
    w.canvas.commit()
    pump()
    L = M.layout(pg2)
    tg = M.snap_targets_h(st, pg2, 0)
    target = tg[1]                                              # gleichmäßige Teilung
    assert close(target, M.FRAME['y'] + M.FRAME['h'] / 2)
    ystart = L[1]['y0']
    xs = M.FRAME['x'] + 3
    drag_open(cv, (xs, ystart), (xs, target + 2 * u))
    assert st.guides and close(st.guides[0]['y'], target)
    shot(w, 'snap_trennlinie_hilfslinie.png')
    release(cv, (xs, target + 2 * u))
    assert close(M.layout(pg2)[1]['y0'], target, 1e-9), (M.layout(pg2)[1]['y0'], target)
    # senkrechte Trennlinie im unteren Sektor (leer)
    sec = pg2['sectors'][1]
    assert M.add_split(sec) is None
    w.canvas.commit()
    pump()
    sp = sec['v'][0]
    L = M.layout(pg2)
    tv = M.snap_targets_v(st, pg2, 1, sp)
    quarter = M.FRAME['x'] + M.FRAME['w'] * 3 / 4
    assert any(close(t, quarter) for t in tv)
    ym = (L[1]['y0'] + L[1]['y1']) / 2
    x0 = M.FRAME['x'] + sp['x']
    drag(cv, (x0, ym), (quarter - 2 * u, ym))
    assert close(sp['x'], M.FRAME['w'] * 3 / 4, 1e-9), sp['x']
    # ohne Einrasten bleibt die Linie, wo die Maus ist
    st.snap = False
    drag(cv, (M.FRAME['x'] + sp['x'], ym), (quarter - 20 * u, ym))
    assert close(sp['x'], M.FRAME['w'] * 3 / 4 - 20 * u, 1e-6), sp['x']
    st.snap = True
    print('ok snap divider targets (horizontal + vertical)')
    QSettings().setValue('snap', True)
    w._mark_saved()                                                 # keine Rückfrage beim Schließen
    w.close()
    w.deleteLater()
    pump()


def test_snap_parity():
    """snapPrep/snapMove/snap1/snapTargetsH/snapTargetsV gegen js/app.js."""
    if not JH.node():
        print('WARN: node fehlt – Parität Einrasten übersprungen')
        return
    st = vessel_state()
    pg = st.page()
    M.add_sector(pg)
    pg['sectors'][0]['h'] = 120
    M.add_split(pg['sectors'][1])
    st.commit()
    a, b = pg['objs']
    PX = 0.27
    cases = [(M.vessel_refs(a)['axis'] - M.vessel_refs(b)['axis'] + 1.2, -3.0), (5.0, 7.0), (-40.3, 2.2), (0.3, -0.4)]
    out_py = {'moves': [], 'h': M.snap_targets_h(st, pg, 0), 'v': M.snap_targets_v(st, pg, 1, pg['sectors'][1]['v'][0])}
    for dx, dy in cases:
        SM = M.snap_prep(st, [b])
        d = M.snap_move(st, SM, {'x': dx, 'y': dy}, PX)
        out_py['moves'].append([d, st.guides])
    SM2 = M.snap_prep(st, [a, b])
    out_py['multi'] = [M.snap_move(st, SM2, {'x': 1.0, 'y': 1.0}, PX), st.guides]
    out_py['s1'] = [M.snap1(st, 100.5, [100, 101.5, 50], 'x', 1, 2, PX), st.guides, M.snap1(st, 10, [20], 'y', 0, 1, PX), st.guides]
    src = JH.app_src()
    names = ['num', 'de', 'r3', 'parseScale', 'isc', 'toPage', 'imgCorners', 'childBBox', 'isVorlage', 'itemBBoxLocal', 'itemBBox',
             'objBBox', 'labelText', 'layout', 'anchorY', 'anchorX', 'scalePhrase', 'si', 'refScale', 'cols', 'vesselRefs', 'objRefs',
             'snapPrep', 'snapMove', 'snap1', 'itemsIn', 'snapTargetsH', 'snapTargetsV']
    script = ("const fs = require('fs'); const G = require(" + json.dumps(JH.GEOM_JS) + ").G;\n"
              "var S = { doc: null, pi: 0, guides: null }; var SI = null, els = {}; const MINW = 10; var PX = " + json.dumps(PX) + ";\n"
              "function page() { return S.doc.pages[S.pi]; } function px() { return PX; }\n" + JH.prelude(src) +
              '\n'.join(JH.extract_js(src, n) for n in names) + """
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
S.doc = inp.doc; const pg = page(); const b = pg.objs[1], a = pg.objs[0]; const out = { moves: [] };
out.h = snapTargetsH(pg, 0); out.v = snapTargetsV(pg, 1, pg.sectors[1].v[0]);
inp.cases.forEach(function (c) { SI = null; const SM = snapPrep([b]); const d = snapMove(SM, { x: c[0], y: c[1] }); out.moves.push([d, S.guides]); });
const SM2 = snapPrep([a, b]); out.multi = [snapMove(SM2, { x: 1, y: 1 }), S.guides];
out.s1 = [snap1(100.5, [100, 101.5, 50], 'x', 1, 2), S.guides, snap1(10, [20], 'y', 0, 1), S.guides];
process.stdout.write(JSON.stringify(out));
""")
    js = JH.run(script, {'doc': st.doc, 'cases': cases})
    same(out_py, js)
    print('ok snap parity with js/app.js (%d moves, targets H %d / V %d)' % (len(cases), len(js['h']), len(js['v'])))


# ---------------------------------------------------------------- 2. Stilvorlagen: Parität mit js/app.js
def same(a, b, path='$'):
    if isinstance(a, dict):
        assert set(a) == set(b), (path, sorted(a), sorted(b))
        for k in a:
            same(a[k], b[k], path + '.' + k)
    elif isinstance(a, (list, tuple)):
        assert isinstance(b, list) and len(a) == len(b), (path, a, b)
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, f'{path}[{i}]')
    elif isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(b, (int, float)) and not isinstance(b, bool):
        assert abs(a - b) <= 1e-9 * max(1, abs(a)), (path, a, b)
    else:
        assert a == b, (path, a, b)


def fake_measure(_state, s, size, font=None):
    return len(s) * size * M.PT * 0.5


SVG_FUNCS = ['esc', 'num', 'de', 'r3', 'clone', 'parseScale', 'fmtScale', 'isc', 'toPage', 'imgCorners', 'childBBox', 'isVorlage',
             'itemBBoxLocal', 'itemBBox', 'labelText', 'labelPos', 'captionText', 'layout', 'anchorY', 'scalePhrase', 'si', 'refScale',
             'anchorX', 'op', 'cols', 'fontAttr', 'textEl', 'wrapText', 'scaleBarMarkup', 'pageMarkup', 'pathMarkup', 'imgMarkup',
             'geoMarkup', 'geoTransform', 'labelMarkup', 'showsRadius', 'vesselRefs', 'radiusPos', 'textMarkup', 'buildSVG',
             'applyPreset']


def js_plates(docs: list) -> list:
    """Für jedes Dokument (Tafel 1): buildSVG, Unterschrift, Beschriftungen, Maßstabsphrasen, applyPreset-Ergebnis."""
    src = JH.app_src()
    script = ("const fs = require('fs'); const G = require(" + json.dumps(JH.GEOM_JS) + ").G;\n"
              "var S = { doc: null, pi: 0, style: { stroke: '#1a1a1a', width: 0.5, fill: 'none', dash: 'solid' } };\n"
              "var SI = null, els = {}, assets = {}; const MINW = 10; var lastToast = null;\n"
              "function page() { return S.doc.pages[S.pi]; } function toast(m) { lastToast = m; } function commit() {}\n"
              "function measure(str, sizePt, font) { return str.length * sizePt * PT * 0.5; }\n" + JH.prelude(src) +
              '\n'.join(JH.extract_js(src, n) for n in SVG_FUNCS) + """
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = inp.map(function (job) {
  S.doc = job.doc; S.pi = 0; SI = null; const pg = page(); const r = {};
  r.svg = buildSVG(pg, { vorlagen: true, bg: true }); SI = null;
  r.caption = captionText(pg);
  r.labels = pg.objs.filter(o => o.type === 'item').map(o => [labelText(o), labelPos(o), showsRadius(o), radiusPos(o), labelMarkup(o)]);
  r.phrases = si(pg).cells.map(c => scalePhrase(c.items, c.scale));
  r.bars = ['1:1', '1:2', '1:3', '2:3', '1:5', '1:10', '2:1', '1:2,5'].map(s => scaleBarMarkup(100, 200, s));
  if (job.preset) { S.style = { stroke: '#1a1a1a', width: 0.5, fill: 'none', dash: 'solid' }; applyPreset(job.preset); r.after = clone(S.doc); r.style = clone(S.style); r.toast = lastToast; }
  return r;
});
process.stdout.write(JSON.stringify(out));
""")
    return JH.run(script, docs)


def py_plate(doc: dict, preset=None) -> dict:
    st = M.AppState(json.loads(json.dumps(doc)))
    pg = st.page()
    r = {}
    r['svg'] = R.build_svg(st, pg, vorlagen=True, bg=True)
    with M.doc_scope(st.doc):
        r['caption'] = M.caption_text(pg)
        r['labels'] = [[M.label_text(pg, o), M.label_pos(o, st), M.shows_radius(o, st), M.radius_pos(o, st), R.label_markup(st, pg, o)]
                       for o in pg['objs'] if o['type'] == 'item']
        r['phrases'] = [M.scale_phrase(c['items'], c['scale']) for c in M.si(pg)['cells']]
        r['bars'] = [R.ops_markup(st, R.scale_bar_ops(st, 100, 200, s)) for s in ['1:1', '1:2', '1:3', '2:3', '1:5', '1:10', '2:1', '1:2,5']]
    if preset:
        st.style = {'stroke': '#1a1a1a', 'width': 0.5, 'fill': 'none', 'dash': 'solid'}
        r['toast'] = M.apply_preset(st, preset)
        r['after'] = st.doc
        r['style'] = st.style
    return r


def preset_docs():
    """Prüfdokumente: je Vorlage (+ Varianten) mit zwei Gefäßen, Maßstabsabweichung, ungleichen Sektoren."""
    base = vessel_state()
    pg = base.page()
    pg['objs'][1]['scale'] = '1:2'                                  # Abweichung -> '(M. 1:2)' und 'soweit nicht anders angegeben'
    pg['objs'][1]['approx'] = True
    pg['objs'][0]['label'] = {'dx': 1.5, 'dy': -0.5}
    pg['objs'].append({'id': 'tx', 'type': 'text', 'x': 30, 'y': 250, 'text': 'Notiz\nzweite', 'size': 8})
    jobs = []
    variants = [{}, {'radius': 'above'}, {'radius': 'below', 'labelPos': 'below'}, {'scaleBar': True, 'radius': 'below'},
                {'header': 'running', 'runTitle': 'Die Helenenkapelle von Vilvenich'}, {'capAlign': 'start', 'capSize': 14}]
    for k in M.STYLES:
        for v in variants:
            doc = json.loads(json.dumps(base.doc))
            doc['style'] = dict({'preset': k, 'lang': 'de'}, **v)
            jobs.append({'doc': doc})
    # ungleiche Sektor-Maßstäbe: Maßstabszeilen bzw. -leisten je Zelle
    for k in M.STYLES:
        for v in ({}, {'scaleBar': True}):
            doc = json.loads(json.dumps(base.doc))
            M.add_sector(doc['pages'][0])
            doc['pages'][0]['sectors'][0]['h'] = 140
            doc['pages'][0]['sectors'][1]['scale'] = '1:2'
            doc['style'] = dict({'preset': k, 'lang': 'de'}, **v)
            jobs.append({'doc': doc})
    # leere Tafel und Tafel ohne Bezeichnung
    for k in M.STYLES:
        doc = json.loads(json.dumps(base.doc))
        doc['pages'][0]['title'] = ''
        doc['style'] = {'preset': k, 'lang': 'de'}
        jobs.append({'doc': doc})
        doc = json.loads(json.dumps(base.doc))
        doc['pages'][0]['objs'] = []
        doc['style'] = {'preset': k, 'lang': 'de'}
        jobs.append({'doc': doc})
    # applyPreset von jeder Vorlage zu jeder anderen (Linien mit alter Vorgabe werden umgestellt)
    for k0 in M.STYLES:
        for k1 in M.STYLES:
            doc = json.loads(json.dumps(base.doc))
            doc['style'] = {'preset': k0, 'lang': 'de', 'runTitle': 'RT'}
            doc['pages'][0]['objs'][1]['ch'][0]['width'] = M.STYLES[k0]['lineWidth']
            doc['pages'][0]['objs'][1]['ch'][0]['stroke'] = M.STYLES[k0]['ink']
            jobs.append({'doc': doc, 'preset': k1})
    # andere Tafelsprachen (Texte auf der Tafel, Dezimalpunkt im Englischen, cap1 für Türkisch/Griechisch)
    for lang in ('en', 'fr', 'tr', 'el', 'it'):
        for k in M.STYLES:
            doc = json.loads(json.dumps(base.doc))
            doc['style'] = {'preset': k, 'lang': lang, 'radius': 'above'}
            jobs.append({'doc': doc})
    return jobs


def test_preset_parity():
    if not JH.node():
        print('WARN: node fehlt – Parität der Stilvorlagen übersprungen')
        return
    keep = R.measure
    R.measure = fake_measure
    try:
        jobs = preset_docs()
        js = js_plates(jobs)
        n = 0
        for job, j in zip(jobs, js):
            p = py_plate(job['doc'], job.get('preset'))
            for k in j:
                if k == 'svg' and p['svg'] != j['svg']:
                    import difflib
                    d = '\n'.join(difflib.unified_diff(j['svg'].split('><'), p['svg'].split('><'), 'js', 'py', lineterm='', n=1))
                    raise AssertionError('SVG differs for style %s:\n%s' % (job['doc'].get('style'), d[:3000]))
                same(p[k], j[k], '%s.%s' % (job['doc'].get('style'), k))
            n += 1
        # die wichtigsten Texte für lang=de einzeln (Klartext im Protokoll)
        for j, job in zip(js[:len(M.STYLES) * 6:6], jobs[:len(M.STYLES) * 6:6]):
            if True:
                print('   %-8s Unterschrift: %s | Nr.: %s | Radius: %s' % (
                    job['doc']['style']['preset'], j['caption'], ' / '.join(l[0] for l in j['labels']),
                    'ja' if any(l[2] for l in j['labels']) else 'nein'))
    finally:
        R.measure = keep
    print('ok preset parity with js/app.js: %d plates (buildSVG, captions, labels, radius, scale bars, applyPreset)' % n)


def test_texts_de():
    """Erwartete Klartexte (lang = de) je Vorlage."""
    st = vessel_state()
    pg = st.page()
    a, b = pg['objs']
    exp = {
        'standard': ('Grube 12. Funde M. 1:3.', '510', 'Tafel 1'),
        'air': ('1 Grube 12', '510', None),
        'bjb': ('Tafel 1  Grube 12, ein Drittel natürlicher Größe.', '510', 'Tafel 1'),
        'kjb': ('Abb. 1. Grube 12 M 1 : 3.', '510', 'Tafel 1'),
    }
    for k, (cap, lab, head) in exp.items():
        M.apply_preset(st, k)
        assert M.caption_text(pg) == cap, (k, M.caption_text(pg))
        assert M.label_text(st, a) == lab
        svg = R.build_svg(st)
        if head:
            assert '>' + head + '</text>' in svg
        else:
            assert '>Tafel 1</text>' not in svg
    # Radius und Maßstabsleiste
    M.apply_preset(st, 'kjb')
    assert M.radius_text(a, st) == 'r = 13 cm' and M.radius_text(b, st) == 'r = ca. 7,25 cm'
    b['scale'] = '1:2'
    M.set_style_key(st.doc, 'capMode', 'kjb')
    assert M.label_text(st, b) == '511 (M 1 : 2)'
    M.apply_preset(st, 'bjb')
    assert M.label_text(st, b) == '511 (M. 1:2)'
    assert M.caption_text(pg) == 'Tafel 1  Grube 12, ein Drittel natürlicher Größe, soweit nicht anders angegeben.'
    b['scale'] = '1:3'
    M.apply_preset(st, 'air')
    svg = R.build_svg(st)
    assert '>10 cm</text>' in svg and '>0</text>' in svg and '<path d="M' in svg       # Leiste 10 cm = 33,3 mm bei 1:3
    print('ok texts per preset (lang=de)')


def test_svg_bar_radius():
    st = vessel_state()
    M.apply_preset(st, 'standard')
    M.set_style_key(st.doc, 'radius', 'above')
    M.set_style_key(st.doc, 'scaleBar', True)
    st.page()['objs'][1]['showRadius'] = False
    st.commit()
    svg = R.build_svg(st)
    assert 'r = 13 cm' in svg and 'r = ca. 7,25 cm' not in svg
    bar = R.ops_markup(st, R.scale_bar_ops(st, 105, M.FRAME['y'] + M.FRAME['h'] - 3, '1:3'))
    assert bar in svg, bar
    assert 'Funde M.' not in svg                                     # Leiste ersetzt die Maßstabsangabe der Unterschrift
    p = os.path.join(OUT, 'export_leiste_radius.svg')
    R.export_svg(p, st)
    r = QSvgRenderer(QByteArray(open(p, encoding='utf-8').read().encode('utf-8')))
    assert r.isValid()
    print('ok SVG export contains scale bar and radius text')


# ---------------------------------------------------------------- 4. Tafelsprache
def test_plate_language():
    st = vessel_state()
    w = make_window(st)
    pg = st.page()
    a, b = pg['objs']
    M.set_style_key(st.doc, 'radius', 'above')
    st.commit()
    hint_de = M.status_hint(st)
    combo_pick(w.panel.fields['plate_lang'], 'en')
    pump()
    assert M.plate_lang(st) == 'en'
    assert M.caption_text(pg) == 'Grube 12. Finds at scale 1:3.', M.caption_text(pg)
    assert M.radius_text(b, st) == 'r = c. 7.25 cm', M.radius_text(b, st)
    svg = R.build_svg(st)
    assert '>Plate 1</text>' in svg and 'r = 13 cm' in svg
    # Oberfläche bleibt deutsch
    heads = [lb.text() for lb in w.panel.findChildren(QLabel) if lb.objectName() == 'h4']
    assert 'STIL & BESCHRIFTUNG' in heads and 'TAFEL' in heads, heads
    assert M.status_hint(st) == hint_de
    assert [a.text() for a in w.menuBar().actions() if a.menu()] == ['Datei', 'Bearbeiten', 'Fund', 'Ansicht', 'Hilfe']
    assert w.act_snap.text().startswith('Einrasten ein/aus')
    shot(w, 'sprache_en.png')
    combo_pick(w.panel.fields['plate_lang'], 'fr')
    pump()
    assert M.caption_text(pg) == "Grube 12. Mobilier à l'échelle 1:3.", M.caption_text(pg)
    M.apply_preset(st, 'bjb')
    assert M.plate_lang(st) == 'fr'                                  # Vorlagenwechsel behält die Sprache
    assert M.caption_text(pg) == 'Planche 1  Grube 12, au tiers de la grandeur nature.', M.caption_text(pg)
    M.apply_preset(st, 'kjb')
    assert M.caption_text(pg) == 'Fig. 1. Grube 12 Éch. 1 : 3.', M.caption_text(pg)
    # neue Tafel: Vorgabetexte in der Tafelsprache, neuer Text ebenso
    M.set_style_key(st.doc, 'lang', 'en')
    np_ = M.new_page(5, M.plate_lang(st))
    assert np_['title'] == 'Site 1' and np_['sectors'][0]['title'] == 'Section 1, no. 1'
    t = M.new_text(st, {'x': 50, 'y': 50})
    assert t['text'] == 'Text'
    M.set_style_key(st.doc, 'lang', 'fr')
    t = M.new_text(st, {'x': 50, 'y': 60})
    assert t['text'] == 'Texte'
    assert M.add_sector(st.page()) is None and st.page()['sectors'][-1]['title'] == 'Coupe …'
    # Türkisch: cap1 mit i -> İ ; Griechisch behält Akzent
    M.set_style_key(st.doc, 'lang', 'tr')
    assert M.cap1('ilk', st) == 'İlk'
    M.set_style_key(st.doc, 'lang', 'el')
    assert M.cap1('ένα', st) == 'Ένα'
    # Projektdatei behält doc.style mit camelCase-Schlüsseln
    data = json.loads(M.project_json(st))
    assert data['doc']['style']['lang'] == 'el' and data['doc']['style']['preset'] == 'kjb' and 'capMode' in data['doc']['style']
    st2 = M.AppState()
    M.load_project(st2, data)
    assert M.ST(st2)['capMode'] == 'kjb' and st2.style['width'] == 0.3 and st2.style['stroke'] == '#1a1a1a'
    st.activate()
    w._mark_saved()                                                 # keine Rückfrage beim Schließen
    w.close()
    w.deleteLater()
    pump()
    print('ok plate language en/fr/tr/el (plate texts change, UI stays German)')


def combo_pick(cb, data):
    i = cb.findData(data)
    assert i >= 0, (data, [cb.itemData(k) for k in range(cb.count())])
    cb.setCurrentIndex(i)
    cb.activated.emit(i)
    pump()


# ---------------------------------------------------------------- 3. Leiste
def test_panel_style():
    st = vessel_state()
    w = make_window(st)
    pn = w.panel
    f = pn.fields
    for k in ('preset', 'plate_lang', 'st_frame', 'st_hlines', 'st_vlines', 'st_titles', 'st_header', 'st_labelPos', 'st_labelSize',
              'st_radius', 'st_radiusSize', 'st_scaleBar', 'doc_font', 'st_capFont', 'st_capSize', 'st_capAlign'):
        assert k in f, k
    assert [f['preset'].itemText(i) for i in range(f['preset'].count())] == [v['name'] for v in M.STYLES.values()]
    assert [f['plate_lang'].itemData(i) for i in range(f['plate_lang'].count())] == ['de', 'en', 'fr', 'it', 'el', 'tr', 'ro', 'es']
    shot(pn, 'leiste_stil_standard.png')
    combo_pick(f['preset'], 'bjb')
    pump(6)
    f = pn.fields
    assert M.ST(st)['preset'] == 'bjb' and st.doc['font'] == M.STYLES['bjb']['font'] and st.style['width'] == 0.35
    assert w.last_toast == 'Stil „Bonner Jahrbücher“ übernommen – Linien 0,35 pt.', w.last_toast
    assert 'st_runTitle' in f                                       # Kopfzeile „Kolumnentitel“ zeigt das Feld
    f['st_runTitle'].setText('Die Helenenkapelle von Vilvenich')
    f['st_runTitle'].editingFinished.emit()
    pump()
    assert st.doc['style']['runTitle'] == 'Die Helenenkapelle von Vilvenich'
    combo_pick(f['st_radius'], 'below')
    f = pn.fields
    assert st.doc['style']['radius'] == 'below'
    f['st_frame'].setChecked(True)
    pump()
    assert st.doc['style']['frame'] is True
    f = pn.fields
    f['st_labelSize'].setValue(9.5)
    f['st_labelSize'].editingFinished.emit()
    pump()
    assert st.doc['style']['labelSize'] == 9.5
    shot(pn, 'leiste_stil_bjb.png')
    pn.ensureWidgetVisible(pn.fields['st_capAlign'])
    shot(pn, 'leiste_stil_bjb_unten.png')
    # Fund: Maßstabsangabe korrigieren, Radius-Schalter
    a = st.page()['objs'][0]
    st.select([a['id']])
    w.canvas.refresh()
    pn.refresh(True)
    pump()
    f = pn.fields
    assert f['restate'].text() == 'Maßstabsangabe korrigieren …' and 'keep_size' in f and f['show_radius'].isChecked()
    f['show_radius'].setChecked(False)
    pump()
    assert a['showRadius'] is False and not M.shows_radius(a, st)
    shot(pn, 'leiste_fund.png')
    w._mark_saved()                                                 # keine Rückfrage beim Schließen
    w.close()
    w.deleteLater()
    pump()
    print('ok panel „Stil & Beschriftung“ and Fund additions')


# ---------------------------------------------------------------- 5. restate_scale
def test_restate():
    st = vessel_state()
    w = make_window(st)
    a = st.page()['objs'][0]
    st.select([a['id']])
    w.panel.refresh(True)
    pump()
    b0 = M.item_bbox(a, False)
    pb0 = M.item_bbox({'x': a['x'], 'y': a['y'], 'scale': a['scale'], 'ch': [M.child_by_id(a, a['vprof'])]})
    dia0 = a['dia']
    asked = []
    w.panel.prompt_text = lambda title, label, default='': (asked.append((title, label, default)), '1:2')[1]
    w.panel.fields['restate'].click()
    pump()
    b1 = M.item_bbox(a, False)
    assert asked and asked[0][2] == '1:3' and 'Welcher Maßstab stimmt' in asked[0][1]
    assert a['scale'] == '1:2' and a['approx'] is False
    # die Gegenseite folgt automatisch (syncVessels): Ø wird auf 0,01 cm gerundet, daher minimal andere Spiegelung
    prof = M.child_by_id(a, a['vprof'])
    pb1 = M.item_bbox({'x': a['x'], 'y': a['y'], 'scale': a['scale'], 'ch': [prof]})
    for k in b0:
        assert close(b0[k], b1[k], 0.05), (k, b0[k], b1[k])
    assert all(close(pb0[k], pb1[k], 1e-9) for k in pb0), (pb0, pb1)
    assert close(a['dia'], round(dia0 * (1 / 3) / (1 / 2) * 100) / 100)
    assert w.last_toast == 'Maßstabsangabe auf 1:2 korrigiert – Größe auf dem Blatt unverändert.'
    w.panel.prompt_text = lambda *a_, **k_: None                     # Abbrechen ändert nichts
    w.panel.fields['restate'].click()
    pump()
    assert a['scale'] == '1:2'
    w._mark_saved()                                                 # keine Rückfrage beim Schließen
    w.close()
    w.deleteLater()
    pump()
    print('ok restate_scale keeps the paper size')


# ---------------------------------------------------------------- 6. Über / Lizenz
def test_about():
    st = vessel_state(False)
    w = make_window(st)
    menus = {a.text().replace('&', ''): a.menu() for a in w.menuBar().actions() if a.menu()}
    assert w.act_about in menus['Hilfe'].actions()
    assert w.act_about.text() == 'Über PotteryDrawer / Lizenz'
    assert w.act_snap in menus['Ansicht'].actions() and w.act_snap.text() == 'Einrasten ein/aus\tS'
    dlg = w.about_dialog()
    dlg.show()                                                      # nicht modal
    pump()
    texts = ' '.join(lb.text() for lb in dlg.findChildren(QLabel))
    for s in ('© 2026 Peter Meurer', 'OpenSource Software (GNU GPL v3)', 'OHNE JEDE GEWÄHRLEISTUNG', 'keine Haftung', 'Datei LICENSE',
              'Unterstützung und Weiterentwicklung sind willkommen.'):
        assert s in texts, s
    assert dlg.paypal_url == 'https://paypal.me/PeMeurer' and dlg.btn_paypal.text() == 'Es hat funktioniert? Bezahl mein Malzbier!'
    opened = []
    dlg.open_paypal = lambda: opened.append(dlg.paypal_url) or True    # im Test keinen Browser öffnen
    dlg.btn_paypal.clicked.disconnect()
    dlg.btn_paypal.clicked.connect(lambda _=False: dlg.open_paypal())
    dlg.btn_paypal.click()
    assert opened == ['https://paypal.me/PeMeurer']
    shot(dlg, 'dialog_ueber.png')
    dlg.close()
    # Hinweis unten rechts in der Statusleiste öffnet denselben Dialog
    assert w._credit.text() == '© 2026 Peter Meurer · GNU GPL v3' and w._credit.isVisible()
    calls = []
    w.cmd_about = lambda: calls.append(1)
    w._credit.click()
    assert calls == [1]
    bottom = w._credit.parentWidget()
    assert w._credit.geometry().right() > bottom.width() - 40       # ganz rechts
    shot(bottom, 'statusleiste_credit.png')
    # main.py beginnt mit dem Lizenzvermerk
    with open(os.path.join(HERE, '..', 'main.py'), encoding='utf-8') as fh:
        assert fh.readline().startswith('"""© 2026 Peter Meurer – GNU GPL v3')
    w._mark_saved()                                                 # keine Rückfrage beim Schließen
    w.close()
    w.deleteLater()
    pump()
    print('ok about dialog (non-modal), PayPal URL, status bar credit')


# ---------------------------------------------------------------- Bildschirmfotos
def test_screenshots():
    """Tafel in allen vier Vorlagen: zwei ergänzte Gefäße, eines mit Radius darüber, Maßstabsleiste an. Daneben dieselbe Tafel
    aus js/app.js (buildSVG über node, mit Qt-SVG gerastert) zum Vergleich der Konventionen."""
    st = vessel_state()
    w = make_window(st)
    st.page()['objs'][1]['showRadius'] = False
    js_jobs = []
    for k in M.STYLES:
        M.apply_preset(st, k)
        M.set_style_key(st.doc, 'radius', 'above')
        M.set_style_key(st.doc, 'scaleBar', True)
        st.commit()
        w.canvas.refresh()
        w.panel.refresh(True)
        pump(6)
        img = R.render_image(st, dpi=150)
        p = os.path.join(OUT, 'tafel_%s_150dpi.png' % k)
        img.save(p)
        SHOTS.append(p)
        shot(w, 'fenster_%s.png' % k)
        js_jobs.append({'doc': json.loads(json.dumps(st.doc))})
    # Vorlage pur (ohne Radius/Leiste-Überschreibung)
    for k in M.STYLES:
        M.apply_preset(st, k)
        img = R.render_image(st, dpi=110)
        p = os.path.join(OUT, 'tafel_%s_pur.png' % k)
        img.save(p)
        SHOTS.append(p)
    if JH.node():
        keep = R.measure
        try:
            js = js_plates(js_jobs)
        finally:
            R.measure = keep
        for k, j in zip(M.STYLES, js):
            r = QSvgRenderer(QByteArray(j['svg'].encode('utf-8')))
            assert r.isValid()
            im = QImage(int(210 / 25.4 * 150), int(297 / 25.4 * 150), QImage.Format.Format_ARGB32)
            im.fill(QColor('white'))
            pt = QPainter(im)
            r.render(pt)
            pt.end()
            p = os.path.join(OUT, 'web_%s_150dpi.png' % k)
            im.save(p)
            SHOTS.append(p)
    w._mark_saved()                                                 # keine Rückfrage beim Schließen
    w.close()
    w.deleteLater()
    pump()
    print('ok screenshots')


if __name__ == '__main__':
    test_texts_de()
    test_svg_bar_radius()
    test_preset_parity()
    test_snap_parity()
    test_snap()
    test_plate_language()
    test_panel_style()
    test_restate()
    test_about()
    test_screenshots()
    print('Bildschirmfotos:')
    for s in SHOTS:
        print('  ' + s)
    print('test_runde2_funktionen: ALLE TESTS BESTANDEN')
