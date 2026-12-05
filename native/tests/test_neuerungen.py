"""Regressionstests für die Neuerungen aus js/app.next.js:  python native/tests/test_neuerungen.py
1. senkrechte Sektor-Trennlinien  2. Reiter „Ebenen“ (Reihenfolge, Deckkraft, Ausblenden)  3. Maßstab je Sektor.
Kein app.exec(), keine modalen Dialoge. Bildschirmfotos im Scratch-Ordner native_test\\neu."""
import json
import os
import tempfile
import re
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
app = QApplication.instance() or QApplication(sys.argv)
app.setOrganizationName('PotteryDrawerTest')
app.setApplicationName('PotteryDrawerTest')

from scherben import geom as G, imaging as I, model as M, render as R  # noqa: E402
from scherben import mainwindow as W  # noqa: E402
from scherben.canvas import Canvas, GRIP_COLOR  # noqa: E402

SCRATCH = os.path.join(tempfile.gettempdir(), 'potterydrawer_test')
OUT = os.path.join(SCRATCH, 'neu')
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT, exist_ok=True)
L, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
NOMOD, ALT = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.AltModifier
FX = M.FRAME['x']


# ---------------------------------------------------------------- Hilfen
def pump(n=4):
    for _ in range(n):
        app.processEvents()


def _mouse(cv, typ, q, button, buttons, mods):
    QApplication.sendEvent(cv, QMouseEvent(typ, q, QPointF(cv.mapToGlobal(q.toPoint())), button, buttons, mods))


def drag(cv, a, b, mods=NOMOD, steps=4):
    pts = [cv.to_screen({'x': a[0] + (b[0] - a[0]) * i / steps, 'y': a[1] + (b[1] - a[1]) * i / steps}) for i in range(steps + 1)]
    _mouse(cv, QEvent.Type.MouseMove, pts[0], NO, NO, mods)
    _mouse(cv, QEvent.Type.MouseButtonPress, pts[0], L, L, mods)
    for q in pts[1:]:
        _mouse(cv, QEvent.Type.MouseMove, q, NO, L, mods)
    _mouse(cv, QEvent.Type.MouseButtonRelease, pts[-1], L, NO, mods)
    pump()


def combo_pick(cb, data):
    i = cb.findData(data)
    assert i >= 0, (data, [cb.itemData(k) for k in range(cb.count())])
    cb.setCurrentIndex(i)
    cb.activated.emit(i)
    pump()


def type_into(le, text):
    le.setText(text)
    le.editingFinished.emit()
    pump()


def P(x, y):
    return {'x': x, 'y': y, 'ix': 0, 'iy': 0, 'ox': 0, 'oy': 0}


def add_item(st, x, y, scale='1:3', no='', w=30, h=30, fill='none'):
    it = {'id': M.uid(), 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': no, 'showScale': 'auto',
          'ch': [{'id': M.uid(), 't': 'path', 'pts': [P(0, 0), P(w, 0), P(w, h), P(0, h)], 'closed': True,
                  'stroke': M.INK, 'width': 0.5, 'fill': fill, 'dash': 'solid'}]}
    st.page()['objs'].append(it)
    return it


def center(it):
    b = M.item_bbox(it, True)
    return (b['x0'] + b['x1']) / 2, (b['y0'] + b['y1']) / 2


def close(a, b, eps=1e-6):
    return abs(a - b) <= eps


def px_at(img: QImage, x_mm, y_mm):
    k = img.width() / M.PAGE['w']
    return img.pixelColor(int(x_mm * k), int(y_mm * k))


def dark(c: QColor, lim=140):
    return c.red() < lim and c.green() < lim and c.blue() < lim


# ---------------------------------------------------------------- 1. senkrechte Trennlinien (Modell, Export)
def test_vertical_model_export():
    st = M.AppState()
    pg = st.page()
    s = pg['sectors'][0]
    assert [(c['x0'], c['x1'], c['split']) for c in M.cols(s)] == [(FX, FX + 180, None)]
    assert M.add_split(s) is None
    v1 = s['v'][0]
    assert close(v1['x'], 90) and v1['heading'] == '' and v1['title'] == '' and v1['id']
    assert M.add_split(s) is None                 # teilt die breiteste Spalte (die erste bei Gleichstand)
    assert sorted(c['x'] for c in s['v']) == [45, 90]
    cs = M.cols(s)
    assert [(c['x0'], c['x1']) for c in cs] == [(FX, FX + 45), (FX + 45, FX + 90), (FX + 90, FX + 180)]
    assert cs[0]['heading'] == s['heading'] and cs[2]['split'] is v1
    for _ in range(20):
        M.add_split(s)
    assert M.add_split(s) == 'Kein Platz mehr für eine weitere Spalte.'
    s['v'] = [v1]
    # Verschieben: Objekte der rechten Spalte wandern mit, Alt (move_objs False) nicht; MINW-Grenzen
    a = add_item(st, 40, 60)          # linke Spalte (Mitte x 45)
    b = add_item(st, 140, 60)         # rechte Spalte (Mitte x 145)
    t = {'id': 't1', 'type': 'text', 'x': 150, 'y': 70, 'text': 'T', 'size': 7}
    pg['objs'].append(t)
    M.set_split_x(pg, 0, v1, 100, True)
    assert v1['x'] == 100 and a['x'] == 40 and close(b['x'], 150) and close(t['x'], 160)
    M.set_split_x(pg, 0, v1, 80, False)
    assert v1['x'] == 80 and close(b['x'], 150)
    M.set_split_x(pg, 0, v1, -50, False)
    assert v1['x'] == M.MINW
    M.set_split_x(pg, 0, v1, 999, False)
    assert v1['x'] == 180 - M.MINW
    M.set_split_x(pg, 0, v1, 90, False)
    # Zeichnen: Linie und Spaltentexte im SVG
    v1['heading'] = 'FS 2'
    v1['title'] = 'Profil 7'
    svg = R.build_svg(st, vorlagen=False)
    x = G.js_str(FX + 90)
    lay = M.layout(pg)[0]
    assert re.search(r'<line x1="%s" x2="%s" y1="%s" y2="%s"' % (x, x, G.js_str(lay['y0']), G.js_str(lay['y1'])), svg), 'Trennlinie fehlt'
    assert '>FS 2</text>' in svg and '>Profil 7</text>' in svg
    assert 'x="%s" y="%s"' % (G.js_str(M.r3(FX + 90 + 2.6)), G.js_str(M.r3(lay['y0'] + 6.6))) in svg
    pg['showFrame'] = False
    assert not re.search(r'<line x1="%s"' % x, R.build_svg(st, vorlagen=False))
    pg['showFrame'] = True
    # Raster: Linie dunkel, daneben weiß
    img = R.render_image(st, dpi=150, vorlagen=False)
    k = img.width() / M.PAGE['w']
    xs = int((FX + 90) * k)
    ys = int(200 * k)
    assert min(img.pixelColor(xs + d, ys).red() for d in (-1, 0, 1)) < 200
    assert img.pixelColor(xs + 8, ys).red() > 240
    # Projektdatei: Schlüssel bleiben erhalten und kommen zurück
    data = json.loads(M.project_json(st))
    assert data['doc']['pages'][0]['sectors'][0]['v'][0]['x'] == 90
    st2 = M.AppState()
    M.load_project(st2, data)
    assert st2.page()['sectors'][0]['v'] == s['v']
    # ungültige Einträge werden beim Laden verworfen
    data['doc']['pages'][0]['sectors'][0]['v'].append({'x': 'kaputt'})
    M.load_project(st2, data)
    assert len(st2.page()['sectors'][0]['v']) == 1
    print('ok  senkrechte Trennlinien: Modell, SVG, Raster, Projektdatei')


# ---------------------------------------------------------------- 3. Maßstab je Sektor (Modell, Export)
def test_scale_per_sector_model():
    st = M.AppState()
    pg = st.page()
    assert M.add_sector(pg) is None
    L = M.layout(pg)
    a = add_item(st, 40, 50, '1:3', '1')
    b = add_item(st, 100, 50, '1:3', '2')
    c = add_item(st, 40, L[1]['y0'] + 30, '1:2', '3')
    d = add_item(st, 120, L[1]['y0'] + 30, '1:2', '4')
    info = M.si(pg)
    assert not info['uniform'] and [x['scale'] for x in info['cells']] == ['1:3', '1:2']
    assert info['byId'][c['id']] == '1:2' and M.ref_scale(pg, a) == '1:3'
    assert [M.label_text(st, o) for o in (a, b, c, d)] == ['1', '2', '3', '4']
    assert M.caption_text(pg) == 'FS 1.'
    pg['title'] = ''
    assert M.caption_text(pg) == ''
    pg['title'] = 'FS 1'
    svg = R.build_svg(st, vorlagen=False)
    for cell in info['cells']:
        el = ('<text x="' + G.js_str(M.r3((cell['x0'] + cell['x1']) / 2)) + '" y="' + G.js_str(M.r3(cell['y1'] - 2.4)) +
              '" font-size="' + G.js_str(M.r3(8 * M.PT)) + '"')
        assert el in svg, el
    assert '>Funde M. 1:3.</text>' in svg and '>Funde M. 1:2.</text>' in svg
    assert '>FS 1.</text>' in svg
    # abweichender Fund in Zelle 2 -> „soweit nicht anders angegeben“, Beschriftung mit (M. …)
    e = add_item(st, 80, L[1]['y0'] + 60, '1:1', '5')
    assert M.label_text(st, e) == '5 (M. 1:1)' and M.label_text(st, c) == '3'
    assert '>Funde soweit nicht anders angegeben M. 1:2.</text>' in R.build_svg(st, vorlagen=False)
    # Spalte mit eigenem festen Maßstab (split.scale)
    s2 = pg['sectors'][1]
    M.add_split(s2)
    s2['v'][0]['scale'] = '1:1'
    info = M.si(pg)
    assert [x['scale'] for x in info['cells']] == ['1:3', '1:2', '1:1']
    assert M.ref_scale(pg, d) == '1:1' and M.label_text(st, d) == '4 (M. 1:2)'
    del s2['v']
    # fester Sektormaßstab stellt die Funde der Zelle um (Fotos nicht)
    M.set_sector_scale(pg, pg['sectors'][1], '1:4')
    assert pg['sectors'][1]['scale'] == '1:4' and c['scale'] == '1:4' and d['scale'] == '1:4' and e['scale'] == '1:1'
    assert M.ref_scale(pg, e) == '1:4' and a['scale'] == '1:3'
    M.set_sector_scale(pg, pg['sectors'][1], '')
    assert 'scale' not in pg['sectors'][1]
    # einheitlich -> alte Formulierung, keine Zellzeilen
    for o in (c, d, e):
        o['scale'] = '1:3'
    M.si_invalidate()
    assert M.si(pg)['uniform'] and M.caption_text(pg) == 'FS 1. Funde M. 1:3.'
    svg = R.build_svg(st, vorlagen=False)
    assert '>FS 1. Funde M. 1:3.</text>' in svg and svg.count('>Funde M. 1:3.</text>') == 0
    # einheitlich, aber Zellmaßstab ≠ Tafelmaßstab
    for o in (a, b, c, d, e):
        o['scale'] = '1:2'
    M.si_invalidate()
    assert M.caption_text(pg) == 'FS 1. Funde M. 1:2.' and M.label_text(st, a) == '1'
    # ausgeblendete Funde zählen nicht
    a['scale'] = '1:5'
    M.si_invalidate()
    assert not M.si(pg)['uniform']
    a['hidden'] = True
    M.si_invalidate()
    assert M.si(pg)['uniform'] and a['id'] not in M.si(pg)['byId']
    # restate_scale: Größe auf dem Blatt bleibt, Originalmaße und Ø werden umgerechnet
    del a['hidden']
    a['dia'] = 26
    a['approx'] = True
    b0 = M.item_bbox(a, True)
    M.restate_scale(a, '1:2')
    b1 = M.item_bbox(a, True)
    assert all(close(b0[k], b1[k], 1e-9) for k in b0) and a['scale'] == '1:2' and a['approx'] is False
    assert a['dia'] == G.js_round(26 * 0.4 * 100) / 100 == 10.4, a['dia']
    print('ok  Maßstab je Sektor: Zellen, Beschriftung, Unterschrift, Zellzeilen, fester Maßstab, restate_scale')


# ---------------------------------------------------------------- 2. Ebenen (Modell, Export)
def test_layers_model_export():
    st = M.AppState()
    pg = st.page()
    a = add_item(st, 30, 60, no='7', fill=M.INK)
    t = {'id': 'tx', 'type': 'text', 'x': 100, 'y': 200, 'text': 'Hallo Welt, ein langer Text\nZeile 2', 'size': 12}
    pg['objs'].append(t)
    b = add_item(st, 120, 60, no='', fill=M.INK)
    gen = {'id': 'g', 't': 'path', 'pts': [P(0, 0), P(1, 1)], 'closed': False, 'stroke': M.INK, 'gen': True}
    fl = {'id': 'f', 't': 'path', 'pts': [P(0, 0), P(1, 1), P(0, 1)], 'closed': True, 'stroke': 'none', 'fill': M.INK}
    img = {'id': 'i', 't': 'img', 'asset': 'x', 'x': 0, 'y': 0, 'w': 5, 'h': 5, 'role': 'vorlage', 'name': 'kak_42,7_dm26_83g.png'}
    foto = {'id': 'i2', 't': 'img', 'asset': 'x', 'x': 0, 'y': 0, 'w': 5, 'h': 5, 'role': 'foto', 'name': ''}
    assert [M.layer_name(o) for o in (a, t, b, gen, fl, img, foto)] == [
        'Fund 7', 'Text „Hallo Welt, ein la“', 'Fund (ohne Nr.)', 'Hilfslinie (ergänzt)', 'Füllfläche',
        'Vorzeichnung · kak_42,7_dm26_83', 'Foto']
    assert M.layer_name(a['ch'][0]) == 'Umriss, gefüllt · 4 Pkt.'
    a['ch'][0]['closed'] = False
    a['ch'][0]['fill'] = 'none'
    assert M.layer_name(a['ch'][0]) == 'Linie · 4 Pkt.'
    a['ch'][0]['closed'] = True
    a['ch'][0]['fill'] = M.INK
    # Reihenfolge
    arr = pg['objs']
    M.move_in(arr, a, 'front')
    assert arr == [t, b, a]
    M.move_in(arr, a, -1)
    assert arr == [t, a, b]
    M.move_in(arr, a, 'back')
    assert arr == [a, t, b]
    M.move_in(arr, a, 1)
    assert arr == [t, a, b]
    assert M.layer_drop(arr, b, t) and arr == [b, t, a]
    assert not M.layer_drop(arr, b, b) and not M.layer_drop(arr, b, a['ch'][0])
    pg['objs'] = [a, t, b]
    # Deckkraft im Export: SVG-Attribut wie op(), Raster heller
    img0 = R.render_image(st, dpi=100, vorlagen=False)
    ca, cb = center(a), center(b)
    assert dark(px_at(img0, *ca)) and dark(px_at(img0, *cb))
    a['opacity'] = 0.5
    b['ch'][0]['opacity'] = 0.25
    t['opacity'] = 0.4
    svg = R.build_svg(st, vorlagen=False)
    assert '<g id="fund-7" opacity="0.5">' in svg
    assert re.search(r'<path [^>]*opacity="0.25"/>', svg)
    assert re.search(r'<text [^>]*opacity="0.4" xml:space="preserve">', svg)
    img1 = R.render_image(st, dpi=100, vorlagen=False)
    ra, rb = px_at(img1, *ca).red(), px_at(img1, *cb).red()
    assert 110 < ra < 160, ra                   # 50 % Schwarz auf Weiß
    assert 175 < rb < 215, rb                   # 25 %
    a['opacity'] = 1
    assert '<g id="fund-7">' in R.build_svg(st, vorlagen=False)
    # Ausblenden: nicht gezeichnet, nicht exportiert, nicht getroffen, nicht im Rahmen
    a['hidden'] = True
    b['ch'][0]['hidden'] = True
    svg = R.build_svg(st, vorlagen=False)
    assert 'fund-7' not in svg and '<g id="fund-' in svg and 'opacity="0.25"' not in svg
    img2 = R.render_image(st, dpi=100, vorlagen=False)
    assert px_at(img2, *ca).red() > 245 and px_at(img2, *cb).red() > 245
    assert M.hit_object(st, {'x': ca[0], 'y': ca[1]}, 0.1) is None
    assert M.hit_object(st, {'x': cb[0], 'y': cb[1]}, 0.1) is None
    t['hidden'] = True
    tb = M.text_bbox(st, t)
    assert M.hit_object(st, {'x': (tb['x0'] + tb['x1']) / 2, 'y': (tb['y0'] + tb['y1']) / 2}, 0.1) is None
    t['hidden'] = False
    assert M.hit_object(st, {'x': (tb['x0'] + tb['x1']) / 2, 'y': (tb['y0'] + tb['y1']) / 2}, 0.1) is t
    # Projektdatei: hidden/opacity bleiben
    data = json.loads(M.project_json(st))
    o0 = data['doc']['pages'][0]['objs']
    assert o0[0]['hidden'] is True and o0[2]['ch'][0]['hidden'] is True and o0[1]['opacity'] == 0.4
    print('ok  Ebenen: Namen, Reihenfolge, Ablegen, Deckkraft (SVG/Raster), Ausblenden, Projektdatei')


# ---------------------------------------------------------------- Oberfläche
def make_window():
    st = M.AppState()
    st.commit()
    w = W.MainWindow(state=st, autosave_path=None, canvas_factory=Canvas)
    w.show()
    w.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    pump(6)
    w.canvas.fit()
    pump()
    return w


def test_ui_vertical_divider(w):
    st, cv, p = w.state, w.canvas, w.panel
    pg = st.page()
    p.set_tab('props')
    pump()
    row = p.sector_rows[0]
    assert {'scale', 'splits', 'add_split'} <= set(row) and row['splits'] == []
    assert row['add_split'].text() == '┃ Senkrechte Trennlinie'
    h0 = st.hidx
    row['add_split'].click()
    pump()
    s = pg['sectors'][0]
    assert len(s['v']) == 1 and close(s['v'][0]['x'], 90) and st.hidx == h0 + 1
    row = p.sector_rows[0]
    assert len(row['splits']) == 1 and row['splits'][0]['x'].text() == '90'
    texts = [lb.text() for lb in p.widget().findChildren(QLabel)]
    assert any(x.startswith('Waagrechte und senkrechte Trennlinien lassen sich direkt auf der Tafel ziehen') for x in texts)
    # Spaltentexte und Lage über die Leiste
    sp = row['splits'][0]
    type_into(sp['heading'], 'FS 9')
    type_into(sp['title'], 'Profil 12')
    assert s['v'][0]['heading'] == 'FS 9' and s['v'][0]['title'] == 'Profil 12'
    it = add_item(st, 140, 80, '1:3', '20')
    st.commit()
    pump()
    x0 = it['x']
    type_into(p.sector_rows[0]['splits'][0]['x'], '100')
    assert close(s['v'][0]['x'], 100) and close(it['x'], x0 + 10), (s['v'][0]['x'], it['x'], x0)
    # Ziehen auf der Zeichenfläche (Auswahlwerkzeug); Objekte wandern mit
    w.set_tool('select')
    pump()
    yy = 120
    drag(cv, (FX + 100, yy), (FX + 110, yy))
    assert close(s['v'][0]['x'], 110, 0.3) and close(it['x'], x0 + 20, 0.3), (s['v'][0]['x'], it['x'])
    # Alt: Funde bleiben stehen
    drag(cv, (FX + s['v'][0]['x'], yy), (FX + 95, yy), ALT)
    assert close(s['v'][0]['x'], 95, 0.3) and close(it['x'], x0 + 20, 0.3)
    # nicht blockiert von einer Vorzeichnung, die unter der Linie liegt
    v = {'id': M.uid(), 'type': 'item', 'x': FX + 60, 'y': 40, 'scale': '1:1', 'no': '', 'showScale': 'auto',
         'ch': [{'id': M.uid(), 't': 'img', 'asset': 'none', 'x': 0, 'y': 0, 'w': 80, 'h': 100, 'rot': 0, 'opacity': 0.5,
                 'role': 'vorlage', 'name': 'v'}]}
    pg['objs'].append(v)
    st.commit()
    pump()
    assert M.hit_object(st, {'x': FX + 95, 'y': yy}, cv.px()) is v
    drag(cv, (FX + 95, yy), (FX + 105, yy))
    assert close(s['v'][0]['x'], 105, 0.3), s['v'][0]['x']
    pg['objs'].remove(v)
    st.commit()
    pump()
    # Griffdreiecke im Auswahlmodus, nicht beim Zeichnen
    lay = M.layout(pg)[0]
    q = cv.to_screen({'x': FX + s['v'][0]['x'], 'y': lay['y0'] + 2.4})
    img = cv.grab().toImage()
    dpr = img.devicePixelRatio()
    c = img.pixelColor(int(q.x() * dpr), int(q.y() * dpr))
    g = QColor(GRIP_COLOR)
    assert abs(c.red() - g.red()) < 45 and abs(c.green() - g.green()) < 45 and c.red() > c.blue() + 50, c.name()
    w.set_tool('pen')
    pump()
    img = cv.grab().toImage()
    c = img.pixelColor(int(q.x() * dpr), int(q.y() * dpr))
    assert not (c.red() > c.blue() + 50), c.name()
    w.set_tool('select')
    pump()
    # Entfernen über ✕
    p.sector_rows[0]['splits'][0]['remove'].click()
    pump()
    assert 'v' not in s or s['v'] == []
    w.canvas.undo()
    pump()
    assert len(st.page()['sectors'][0]['v']) == 1
    print('ok  Oberfläche senkrechte Trennlinie: Leiste, Ziehen (auch mit Alt, über Vorzeichnung), Griffe, Entfernen')


def test_ui_scale(w):
    st, p = w.state, w.panel
    pg = st.page()
    pg['objs'] = []
    pg['sectors'] = [pg['sectors'][0]]
    pg['sectors'][0].pop('v', None)
    M.add_sector(pg)
    L = M.layout(pg)
    a = add_item(st, 40, 50, '1:3', '1')
    c = add_item(st, 40, L[1]['y0'] + 30, '1:2', '3')
    st.commit()
    p.set_tab('props')
    pump()
    sc = p.sector_rows[1]['scale']
    assert sc.itemText(0) == 'M. auto (1:2)' and sc.currentData() == '' and sc.count() == 1 + len(M.SCALES)
    assert [sc.itemText(i) for i in range(1, sc.count())] == ['M. ' + x for x in M.SCALES]
    assert p.sector_rows[0]['scale'].itemText(0) == 'M. auto (1:3)'
    combo_pick(sc, '1:4')
    assert pg['sectors'][1]['scale'] == '1:4' and c['scale'] == '1:4' and a['scale'] == '1:3'
    assert p.sector_rows[1]['scale'].currentData() == '1:4'
    combo_pick(p.sector_rows[1]['scale'], '')
    assert 'scale' not in pg['sectors'][1] and p.sector_rows[1]['scale'].itemText(0) == 'M. auto (1:4)'
    # Fund-Leiste: Größe beibehalten
    st.sel = {'ids': [c['id']], 'child': None, 'anchors': []}
    p.refresh(True)
    ks = p.fields['keep_size']
    assert ks.text() == 'Größe auf dem Blatt beibehalten (nur Maßstabsangabe ändern)' and not ks.isChecked()
    b0 = M.item_bbox(c, True)
    pts0 = [dict(q) for q in c['ch'][0]['pts']]
    ks.setChecked(True)
    assert st.keep_size is True
    combo_pick(p.fields['scale'], '1:2')
    b1 = M.item_bbox(c, True)
    assert c['scale'] == '1:2' and all(close(b0[k], b1[k], 1e-9) for k in b0)
    assert close(c['ch'][0]['pts'][1]['x'], pts0[1]['x'] * 0.5)
    p.fields['keep_size'].setChecked(False)
    combo_pick(p.fields['scale'], '1:4')
    assert c['scale'] == '1:4' and close(c['ch'][0]['pts'][1]['x'], pts0[1]['x'] * 0.5)
    b2 = M.item_bbox(c, True)
    assert close((b2['x1'] - b2['x0']) * 2, b1['x1'] - b1['x0'], 1e-6)
    combo_pick(p.fields['scale'], '1:2')
    print('ok  Oberfläche Maßstab je Sektor: Auswahl „M. auto (…)“, feste Wahl, Größe beibehalten')


def test_ui_layers(w):
    st, cv, p = w.state, w.canvas, w.panel
    pg = st.page()
    p.set_tab('layers')
    pump()
    assert p.tab_buttons['layers'].isChecked() and not p.tab_buttons['props'].isChecked()
    assert 'sector_add' not in p.fields
    objs = pg['objs']
    names = [r.name_label.full_text() for r in p.layer_rows if r.parent_item is None]
    assert names == [M.layer_name(o) for o in reversed(objs)], names
    # Klick wählt aus (Werkzeug Zeichnen -> Auswahl)
    w.set_tool('pen')
    pump()
    r = p.layer_rows[-1]                                    # unterstes = erstes Objekt
    r.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(40, 8), QPointF(40, 8), L, L, NOMOD))
    r.mouseReleaseEvent(QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(40, 8), QPointF(40, 8), L, NO, NOMOD))
    pump()
    assert st.sel['ids'] == [objs[0]['id']] and st.tool == 'select'
    top = [r for r in p.layer_rows if r.el is objs[0]][0]
    assert top.property('on') is True and top.expand is not None and top.expand.text() == '▾'
    assert p.layer_rows[-1].parent_item is objs[0]          # aufgeklappt, weil ausgewählt
    # aufgeklappt (ausgewählt): Teile erscheinen eingerückt
    it = objs[0]
    it['ch'].append({'id': M.uid(), 't': 'path', 'pts': [P(0, 0), P(5, 5)], 'closed': False, 'stroke': M.INK, 'width': 0.5,
                     'fill': 'none', 'dash': 'solid'})
    st.commit()
    pump()
    subs = [r for r in p.layer_rows if r.parent_item is it]
    assert len(subs) == 2 and subs[0].el is it['ch'][1] and subs[0].property('sub') is True
    # Klick auf ein Teil: Teil-Auswahl, Werkzeug Direktauswahl
    w.set_tool('rect')
    pump()
    p.select_layer(subs[1].el, it)
    pump()
    assert st.sel['child'] == {'item': it['id'], 'id': it['ch'][0]['id']} and st.tool == 'direct'
    # Reihenfolge-Knöpfe wirken auf das Teil
    p.layer_order('front')
    assert it['ch'][-1]['id'] == st.sel['child']['id']
    p.layer_order('back')
    assert it['ch'][0]['id'] == st.sel['child']['id']
    # Deckkraft-Regler für das gewählte Teil
    sl = p.fields['layer_opacity']
    assert sl.isEnabled() and sl.value() == 20
    sl.setValue(10)
    pump()
    assert it['ch'][0]['opacity'] == 0.5 and p.fields['layer_opacity_text'].text() == '50 %'
    # Zuklappen/Aufklappen
    w.set_tool('select')
    st.sel = {'ids': [it['id']], 'child': None, 'anchors': []}
    p.refresh(True)
    top = [r for r in p.layer_rows if r.el is it][0]
    top.expand.click()
    pump()
    assert st.open[it['id']] is False and not [r for r in p.layer_rows if r.parent_item is it]
    [r for r in p.layer_rows if r.el is it][0].expand.click()
    pump()
    assert st.open[it['id']] is True and len([r for r in p.layer_rows if r.parent_item is it]) == 2
    # Objekt-Reihenfolge über Knöpfe und Ablegen
    p.layer_order('front')
    pump()
    assert pg['objs'][-1] is it and p.layer_rows[0].el is it
    p.layer_order(-1)
    assert pg['objs'][-2] is it
    other = pg['objs'][-1]
    assert p.drop_layer(pg['objs'], other, it) and pg['objs'][-1] is it
    # Ziehen & Ablegen über die Zeilen-Ereignisse
    rows = p.layer_rows
    src = [r for r in rows if r.el is other][0]
    dst = [r for r in rows if r.el is it][0]
    p._layer_drag = (src.arr, src.el)
    assert dst._accepts() and not src._accepts()
    sub = [r for r in rows if r.parent_item is it][0]
    assert not sub._accepts()                                 # andere Liste
    p._layer_drag = None
    # keine Auswahl -> Meldung
    st.sel = M.empty_sel()
    p.refresh(True)
    toasts = []
    p.toast.connect(lambda m, ms: toasts.append(m))
    assert not p.layer_order(1) and toasts[-1] == 'Zuerst eine Ebene anklicken.'
    assert not p.fields['layer_opacity'].isEnabled() and p.fields['layer_opacity_text'].text() == '–'
    # Objekt-Deckkraft und Auge
    st.sel = {'ids': [it['id']], 'child': None, 'anchors': []}
    p.refresh(True)
    p.fields['layer_opacity'].setValue(15)
    pump()
    assert it['opacity'] == 0.75
    row = [r for r in p.layer_rows if r.el is it][0]
    assert row.eye.text() == '●'
    row.eye.click()
    pump()
    assert it['hidden'] is True
    row = [r for r in p.layer_rows if r.el is it][0]
    assert row.eye.text() == '○' and row.name_label.property('off') is True
    assert 'fund-' + (it.get('no') or it['id']) not in R.build_svg(st)
    # ausgeblendet: Rahmenauswahl erfasst den Fund nicht
    st.sel = M.empty_sel()
    b = M.item_bbox(it, True)
    drag(cv, (b['x0'] - 3, b['y0'] - 3), (b['x1'] + 3, b['y1'] + 3))
    assert it['id'] not in st.sel['ids']
    row = [r for r in p.layer_rows if r.el is it][0]
    row.eye.click()
    pump()
    assert it['hidden'] is False
    st.sel = M.empty_sel()
    drag(cv, (b['x0'] - 3, b['y0'] - 3), (b['x1'] + 3, b['y1'] + 3))
    assert it['id'] in st.sel['ids']
    print('ok  Oberfläche Ebenen: Reiter, Liste, Auswahl, Teile, Reihenfolge, Ablegen, Deckkraft, Auge')


def screenshots(w):
    st, p = w.state, w.panel
    st.doc = M.new_doc()
    st.pi = 0
    st.sel = M.empty_sel()
    pg = st.page()
    pg['title'] = 'FS 1'
    pg['sectors'] = [{'id': 's1', 'heading': 'FS 1', 'title': 'Profil 83, Nr. 31', 'h': 120,
                      'v': [{'id': 'v1', 'x': 95, 'heading': 'FS 2', 'title': 'Profil 7'}]},
                     {'id': 's2', 'heading': 'FS 3', 'title': 'Planum 2', 'h': 100}]
    L = M.layout(pg)
    # links 1:3, rechts 1:2, unten 1:1 (+ ein abweichender)
    for k, (x, y, sc, no) in enumerate([(30, 55, '1:3', '501'), (70, 60, '1:3', '502'), (125, 55, '1:2', '503'),
                                        (160, 70, '1:2', '504'), (40, L[1]['y0'] + 25, '1:1', '505'),
                                        (110, L[1]['y0'] + 30, '1:1', '506'), (150, L[1]['y0'] + 30, '1:2', '507')]):
        add_item(st, x, y, sc, no, w=24, h=36, fill='none' if k % 2 else '#d0d0d0')
    pg['objs'][2]['opacity'] = 0.4
    pg['objs'][3]['hidden'] = True
    pg['objs'].append({'id': 'tt', 'type': 'text', 'x': 140, 'y': L[1]['y0'] + 70, 'text': 'Text halb', 'size': 9, 'opacity': 0.5})
    st.reset_history()
    st.commit()
    st.notify('load')
    w.canvas.page_changed()
    w.canvas.fit()
    st.sel = {'ids': [pg['objs'][0]['id']], 'child': None, 'anchors': []}
    w.set_tool('select')
    p.set_tab('layers')
    w._toast.hide()
    pump(8)
    f1 = os.path.join(OUT, 'fenster_ebenen_trennlinie.png')
    assert w.grab().save(f1)
    p.set_tab('props')
    st.sel = M.empty_sel()
    w.canvas.refresh()
    p.refresh(True)
    pump(8)
    p.verticalScrollBar().setValue(p.verticalScrollBar().maximum())
    pump(4)
    f2 = os.path.join(OUT, 'fenster_sektoren_leiste.png')
    assert w.grab().save(f2)
    f3 = os.path.join(OUT, 'export_150dpi.png')
    assert R.render_image(st, dpi=150, vorlagen=False).save(f3)
    f4 = os.path.join(OUT, 'export.svg')
    R.export_svg(f4, st, vorlagen=False)
    svg = open(f4, encoding='utf8').read()
    assert '>FS 1.</text>' in svg and svg.count('Funde') == 3 and 'fund-504' not in svg
    print('ok  Bildschirmfotos:')
    for f in (f1, f2, f3, f4):
        print('  ' + f)


def main():
    test_vertical_model_export()
    test_scale_per_sector_model()
    test_layers_model_export()
    w = make_window()
    try:
        test_ui_vertical_divider(w)
        test_ui_scale(w)
        test_ui_layers(w)
        screenshots(w)
    finally:
        w.ask_unsaved = lambda: 'discard'
        w.close()
        pump()
    print('test_neuerungen: ALLE TESTS BESTANDEN')


if __name__ == '__main__':
    main()
