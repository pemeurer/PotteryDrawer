"""Kompletter Arbeitsablauf durch das echte Hauptfenster:  python native/tests/test_e2e.py
Maus/Tasten als künstliche Ereignisse auf der echten Zeichenfläche, Felder der echten Seitenleiste.
Kein app.exec(), keine modalen Dialoge. Bildschirmfotos und Exporte landen im Scratch-Ordner."""
import json
import os
import tempfile
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QImage, QKeyEvent, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
app = QApplication.instance() or QApplication(sys.argv)
app.setOrganizationName('PotteryDrawerTest')
app.setApplicationName('PotteryDrawerTest')

from scherben import geom as G, model as M, render as R  # noqa: E402
from scherben import mainwindow as W  # noqa: E402
from scherben.canvas import Canvas  # noqa: E402

SCRATCH = os.path.join(tempfile.gettempdir(), 'potterydrawer_test')
OUT = os.path.join(SCRATCH, 'e2e')
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT, exist_ok=True)
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from samplepath import SCANBASE  # noqa: E402
BASE = SCANBASE
PNG = BASE + r'\1\kak_42,7_dm26_83g.png'
TIF = BASE + r'\2\Kartonkiste (2).tif'
from samplepath import SAMPLE_JPG as REAL_JPG  # noqa: E402

L, NO, NOMOD = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier
K = Qt.Key


def pump(n=4):
    for _ in range(n):
        app.processEvents()


def _mouse(cv, typ, pt, button, buttons, mods=NOMOD):
    q = pt if isinstance(pt, QPointF) else cv.to_screen({'x': pt[0], 'y': pt[1]})
    QApplication.sendEvent(cv, QMouseEvent(typ, q, QPointF(cv.mapToGlobal(q.toPoint())), button, buttons, mods))


def click(cv, pt):
    _mouse(cv, QEvent.Type.MouseMove, pt, NO, NO)
    _mouse(cv, QEvent.Type.MouseButtonPress, pt, L, L)
    _mouse(cv, QEvent.Type.MouseButtonRelease, pt, L, NO)
    pump(2)


def drag(cv, a, b, steps=5):
    """Ziehen von a nach b (Seiten-mm; vorab in Bildschirmpunkte umgerechnet)."""
    pts = [cv.to_screen({'x': a[0] + (b[0] - a[0]) * i / steps, 'y': a[1] + (b[1] - a[1]) * i / steps}) for i in range(steps + 1)]
    _mouse(cv, QEvent.Type.MouseMove, pts[0], NO, NO)
    _mouse(cv, QEvent.Type.MouseButtonPress, pts[0], L, L)
    for q in pts[1:]:
        _mouse(cv, QEvent.Type.MouseMove, q, NO, L)
    _mouse(cv, QEvent.Type.MouseButtonRelease, pts[-1], L, NO)
    pump(2)


def key(cv, k, text='', mods=NOMOD):
    QApplication.sendEvent(cv, QKeyEvent(QEvent.Type.KeyPress, k, mods, text))
    QApplication.sendEvent(cv, QKeyEvent(QEvent.Type.KeyRelease, k, mods, text))
    pump(2)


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


def shot(w, name):
    pump(6)
    path = os.path.join(OUT, name)
    assert w.grab().save(path), path
    return path


def doc_json(st):
    return json.dumps(st.doc, sort_keys=True, ensure_ascii=False)


def close(a, b, eps=1e-6):
    return abs(a - b) <= eps


def main():
    shots = []
    w = W.MainWindow(autosave_path=os.path.join(OUT, 'autosave', 'autosave.scherben.json'))
    assert type(w.canvas) is Canvas
    w.resize(1500, 950)
    w.show()
    w.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    pump(8)
    st, cv, p = w.state, w.canvas, w.panel
    zooms, texts = [], []
    cv.zoomChanged.connect(zooms.append)
    cv.textEditRequested.connect(lambda: texts.append(1))
    seen = {}                                   # Verlaufsstand -> Dokument (für Undo/Redo-Vergleiche)

    def rec():
        seen[st.hidx] = doc_json(st)
        return st.hidx

    def chk():
        assert st.hidx in seen and doc_json(st) == seen[st.hidx], 'Dokument passt nicht zum Verlaufsstand %d' % st.hidx

    assert st.hidx == 0 and not w.btn_undo.isEnabled()
    rec()

    # ---- 1. echte Bleistiftskizze als Vorzeichnung
    items = w.import_paths([PNG], 'vorlage')
    pump()
    assert len(items) == 1
    it = items[0]
    img = it['ch'][0]
    assert img['t'] == 'img' and img['role'] == 'vorlage' and close(img['w'], 3088 / 599.9988 * 25.4, 1e-3)
    assert it['dia'] == 26 and it['scale'] == '1:3' and st.sel['ids'] == [it['id']]
    assert st.tool == 'pen' and w.tool_buttons['pen'].isChecked() and st.show_vorlagen
    assert 'dia' in p.fields and p.fields['dia'].text() == '26' and len(p.image_rows) == 1
    assert st.hidx == 1 and w.btn_undo.isEnabled()
    rec()

    # ---- 2. auf die Auswahl zoomen (Taste F)
    cv.setFocus()
    z0 = cv.view['z']
    key(cv, K.Key_F, 'f')
    b = M.item_bbox(it)
    assert cv.view['z'] > z0 * 2 and zooms, (z0, cv.view['z'])
    assert close(cv.view['z'], min(cv.width() / ((b['x1'] - b['x0']) * 1.3), cv.height() / ((b['y1'] - b['y0']) * 1.3)), 1e-6)
    c0, c1 = cv.to_screen({'x': b['x0'], 'y': b['y0']}), cv.to_screen({'x': b['x1'], 'y': b['y1']})
    assert 0 < c0.x() < c1.x() < cv.width() and 0 < c0.y() < c1.y() < cv.height()

    # ---- 3. geschlossenes Profil mit dem Zeichenstift (teils Kurvenpunkte)
    bw, bh = b['x1'] - b['x0'], b['y1'] - b['y0']

    def at(fx, fy):
        return (b['x0'] + fx * bw, b['y0'] + fy * bh)
    prof = [((0.10, 0.10), None), ((0.06, 0.45), (0.06, 0.60)), ((0.14, 0.85), (0.19, 0.90)), ((0.30, 0.92), None),
            ((0.30, 0.86), None), ((0.18, 0.80), (0.14, 0.72)), ((0.11, 0.45), (0.11, 0.33)), ((0.14, 0.12), None)]
    for i, (a, h) in enumerate(prof):
        if h:
            drag(cv, at(*a), at(*h))
        else:
            click(cv, at(*a))
        assert cv.is_pen_active() and st.hidx == 1, i
        if i == 3:
            _mouse(cv, QEvent.Type.MouseMove, at(0.33, 0.80), NO, NO)      # Gummiband sichtbar
            shots.append(shot(w, '1_stift_vorlage.png'))
    path = M.child_by_id(it, st.pen['path'])
    assert path is not None and len(path['pts']) == 8 and not path['closed'] and len(it['ch']) == 2
    assert w.btn_undo.isEnabled()
    # Rücktaste nimmt den letzten Stiftpunkt zurück, danach wird er neu gesetzt
    key(cv, K.Key_Backspace)
    assert len(path['pts']) == 7 and cv.is_pen_active() and st.hidx == 1
    click(cv, at(0.14, 0.12))
    assert len(path['pts']) == 8
    click(cv, at(0.10, 0.10))                                # Klick auf den Startpunkt schließt
    assert path['closed'] and not cv.is_pen_active() and st.hidx == 2 and len(path['pts']) == 8
    assert st.sel['ids'] == [it['id']]
    isc = M.isc(it)
    for i, (a, h) in enumerate(prof):
        q, pt = at(*a), M.to_page(it, path['pts'][i])
        assert close(q[0], pt['x'], 1e-6) and close(q[1], pt['y'], 1e-6), i
        o = path['pts'][i]
        if h:
            assert close(o['ox'] * isc, at(*h)[0] - q[0], 1e-6) and close(o['oy'] * isc, at(*h)[1] - q[1], 1e-6)
            assert close(o['ix'], -o['ox']) and close(o['iy'], -o['oy'])
        else:
            assert o['ox'] == o['oy'] == o['ix'] == o['iy'] == 0
    assert path['stroke'] == M.INK and path['width'] == 0.5 and path['fill'] == 'none'
    rec()

    # ---- 4. Fundnummer und Randdurchmesser über die Leiste, Gefäß ergänzen
    assert 'no' in p.fields and 'vessel' in p.fields
    type_into(p.fields['no'], '12')
    assert it['no'] == '12' and st.hidx == 3
    rec()
    type_into(p.fields['dia'], '24')
    assert it['dia'] == 24 and st.hidx == 4
    rec()
    p.fields['vessel'].click()
    pump()
    gen = [c for c in it['ch'] if c.get('gen')]
    assert len(gen) >= 3 and st.hidx == 5, (len(gen), st.hidx)
    top = path['pts'][0]
    axis = [c for c in gen if len(c['pts']) == 2 and close(c['pts'][0]['x'], c['pts'][1]['x'], 1e-6)]
    assert axis and close(abs(axis[0]['pts'][0]['x'] - top['x']), 24 * 5, 1e-6), 'Achse liegt nicht bei Ø/2'
    assert all(c['fill'] == 'none' and c['dash'] == 'solid' for c in gen)
    assert it.get('label') == {'dx': 0, 'dy': 0}
    assert M.label_text(st, it) == '12'
    rec()

    # ---- 5. Profil mit dem Füllwerkzeug füllen
    key(cv, K.Key_G, 'g')
    assert st.tool == 'fill' and w.tool_buttons['fill'].isChecked()
    fp = at(0.085, 0.45)
    click(cv, fp)
    assert st.hidx == 6, w.last_toast
    filled = [c for c in it['ch'] if c['t'] == 'path' and c.get('closed') and c.get('fill') not in (None, '', 'none')]
    assert len(filled) == 1 and filled[0]['fill'] == M.INK
    assert G.point_in_poly(M.to_local(it, {'x': fp[0], 'y': fp[1]}), G.flatten(filled[0]))
    rec()
    cv.zoom_selection()
    shots.append(shot(w, '2_gefaess_gefuellt.png'))

    # ---- 6. Fundmaßstab 1:2 über die Leiste: Beschriftung und Tafelunterschrift
    key(cv, K.Key_V, 'v')
    assert st.tool == 'select' and st.sel['ids'] == [it['id']]
    cb0 = M.item_bbox(it, True)
    combo_pick(p.fields['scale'], '1:2')
    assert it['scale'] == '1:2' and st.hidx == 7
    cb1 = M.item_bbox(it, True)
    assert close((cb0['x0'] + cb0['x1']) / 2, (cb1['x0'] + cb1['x1']) / 2, 1e-6), 'Inhaltsmitte wandert'
    assert close((cb1['x1'] - cb1['x0']) / (cb0['x1'] - cb0['x0']), 1.5, 1e-6)
    # Maßstab je Sektor (app.next.js): einziger Fund im Sektor -> Sektor automatisch M. 1:2, keine Abweichung
    assert M.label_text(st, it) == '12'
    assert M.ref_scale(st.page(), it) == '1:2'
    assert M.caption_text(st.page()) == 'FS 1. Funde M. 1:2.'
    st.page()['sectors'][0]['scale'] = '1:3'            # fester Sektormaßstab 1:3 -> Abweichung wird angegeben
    M.si_invalidate()
    assert M.label_text(st, it) == '12 (M. 1:2)'
    lo = M.label_obj(st, it)
    assert lo and lo['text'] == '12 (M. 1:2)' and lo['size'] == 7
    assert M.caption_text(st.page()) == 'FS 1. Funde soweit nicht anders angegeben M. 1:3.'
    assert '(M. 1:2)' in R.build_svg(st, vorlagen=False) and 'soweit nicht anders angegeben' in R.build_svg(st, vorlagen=False)
    del st.page()['sectors'][0]['scale']
    M.si_invalidate()
    rec()

    # ---- 7. zweiter Sektor, Trennlinie auf der Zeichenfläche ziehen
    pg = st.page()
    p.fields['sector_add'].click()
    pump()
    assert len(pg['sectors']) == 2 and st.hidx == 8 and len(p.sector_rows) == 2
    y_div = M.layout(pg)[1]['y0']
    assert close(y_div, 144.5)
    assert M.anchor_y(it) >= y_div, 'Fund liegt nicht im zweiten Sektor'
    rec()
    cv.fit()
    pump()
    y_item = it['y']
    drag(cv, (17, y_div), (17, y_div - 30))
    assert close(M.layout(pg)[1]['y0'], y_div - 30, 1e-6) and close(pg['sectors'][0]['h'], 89.5, 1e-6)
    assert close(it['y'], y_item - 30, 1e-6), 'Fund ist nicht mit der Trennlinie gewandert'
    assert st.hidx == 9
    pump()
    assert p.sector_rows[0]['height'].text() == '89,5', p.sector_rows[0]['height'].text()
    rec()

    # ---- 8. echtes TIFF als zweite Vorzeichnung, JPG als Foto
    t_items = w.import_paths([TIF], 'vorlage', at={'x': 105, 'y': 80})
    pump()
    assert len(t_items) == 1 and st.hidx == 10
    tif = t_items[0]
    timg = tif['ch'][0]
    assert timg['role'] == 'vorlage' and close(timg['w'], 4208 / 600 * 25.4, 1e-3) and close(timg['h'], 1968 / 600 * 25.4, 1e-3)
    ta = st.assets[timg['asset']]
    assert ta.data_url.startswith('data:image/png;base64,') and (ta.width, ta.height) == (4208, 1968)
    assert st.tool == 'pen' and st.sel['ids'] == [tif['id']]
    rec()
    jpg = REAL_JPG
    if not os.path.isfile(jpg):
        from PIL import Image
        jpg = os.path.join(OUT, 'foto_test.jpg')
        im = Image.radial_gradient('L').resize((800, 600)).convert('RGB')
        im.save(jpg, quality=90)
        print('   Hinweis: %s fehlt, Foto-Import mit erzeugtem JPG (800x600, ohne dpi)' % REAL_JPG)
    f_items = w.import_paths([jpg], 'foto', at={'x': 150, 'y': 215})
    pump()
    assert len(f_items) == 1 and st.hidx == 11
    foto = f_items[0]
    fimg = foto['ch'][0]
    assert fimg['role'] == 'foto' and st.assets[fimg['asset']].data_url.startswith('data:image/jpeg;base64,')
    assert st.tool == 'select' and w.tool_buttons['select'].isChecked() and st.sel['ids'] == [foto['id']]
    if jpg != REAL_JPG:
        fb = M.item_bbox(foto)
        assert close(fb['x1'] - fb['x0'], 55, 1e-6) and foto.get('approx') is True
    assert len(pg['objs']) == 3
    rec()
    shots.append(shot(w, '3_tafel_sektoren_importe.png'))

    # ---- 9. Rückgängig / Wiederholen, Vergleich mit den gemerkten Ständen
    for want in (10, 9, 8, 7, 6):
        w.act_undo.trigger()
        pump()
        assert st.hidx == want
        chk()
    assert len(pg := st.page()) and len(st.page()['objs']) == 1 and len(st.page()['sectors']) == 1
    it = st.page()['objs'][0]
    assert it['scale'] == '1:3' and M.label_text(st, it) == '12' and w.btn_redo.isEnabled()
    assert M.caption_text(st.page()) == 'FS 1. Funde M. 1:3.'
    for want in (7, 8, 9):
        w.act_redo.trigger()
        pump()
        assert st.hidx == want
        chk()
    w.btn_redo.click()
    pump()
    w.btn_redo.click()
    pump()
    assert st.hidx == 11 and not w.btn_redo.isEnabled()
    chk()
    # Rücktaste auf der Zeichenfläche = Rückgängig
    cv.setFocus()
    key(cv, K.Key_Backspace)
    assert st.hidx == 10 and len(st.page()['objs']) == 2
    chk()
    w.act_redo.trigger()
    pump()
    assert st.hidx == 11 and len(st.page()['objs']) == 3
    chk()
    # echte Tastenkürzel des Hauptfensters (Strg+Z / Strg+Umschalt+Z), Fokus auf der Zeichenfläche
    w.activateWindow()
    cv.setFocus()
    pump()
    if w.isActiveWindow():
        from PySide6.QtTest import QTest
        CTRL, SHIFT = Qt.KeyboardModifier.ControlModifier, Qt.KeyboardModifier.ShiftModifier
        QTest.keyClick(cv, K.Key_Z, CTRL)
        pump()
        assert st.hidx == 10, 'Strg+Z wirkt nicht'
        chk()
        QTest.keyClick(cv, K.Key_Z, CTRL | SHIFT)
        pump()
        assert st.hidx == 11, 'Strg+Umschalt+Z wirkt nicht'
        chk()
    else:
        print('   Hinweis: Fenster nicht aktiv, Strg-Kürzel nicht geprüft')
    pg = st.page()
    it, tif, foto = pg['objs']
    assert M.label_text(st, it) == '12 (M. 1:2)' and len(pg['sectors']) == 2

    # ---- 10. Textwerkzeug, Bearbeiten über die Leiste
    key(cv, K.Key_T, 't')
    assert st.tool == 'text'
    click(cv, (30, 250))
    pump()
    assert st.hidx == 12 and st.tool == 'select' and texts == [1]
    txt = st.sel_objs()[0]
    assert txt['type'] == 'text' and close(txt['x'], 30, 1e-6) and close(txt['y'], 250, 1e-6)
    assert 'text' in p.fields and p.fields['text'].toPlainText() == txt['text']
    p.fields['text'].setPlainText('Grab 5\nSchicht 3')
    assert txt['text'] == 'Grab 5\nSchicht 3'
    p.fields['text'].editingFinished.emit()
    pump()
    assert st.hidx == 13
    p.fields['text_size'].setValue(12)
    p.fields['text_bold'].setChecked(True)
    pump()
    assert txt['size'] == 12 and txt['bold'] is True
    tb = M.obj_bbox(st, txt)
    assert tb['x1'] - tb['x0'] > 10 and close(tb['y1'] - tb['y0'], 12 * M.PT * 1.2 + (R.text_rect_doc(dict(txt, text='G'), st.doc['font']).height()), 1e-6)
    cv.setFocus()
    pump()
    shots.append(shot(w, '4_text_leiste.png'))
    h_text = st.hidx

    # ---- 11. Tafel duplizieren, Reiter wechseln
    p.fields['page_duplicate'].click()
    pump()
    assert len(st.doc['pages']) == 2 and st.pi == 1 and [x.text() for x in w.tab_buttons] == ['Tafel 1', 'Tafel 2']
    assert w.tab_buttons[1].isChecked() and len(st.page()['objs']) == 4
    assert st.page()['objs'][0]['id'] != it['id'] and st.page()['objs'][0]['no'] == '12'
    assert st.hidx == h_text + 1
    w.tab_buttons[0].click()
    pump()
    assert st.pi == 0 and w.tab_buttons[0].isChecked() and st.page() is st.doc['pages'][0] and st.hidx == h_text + 1
    w.tab_buttons[1].click()
    pump()
    assert st.pi == 1
    w.tab_buttons[0].click()
    pump()
    pg = st.page()
    it, tif, foto, txt = pg['objs']

    # ---- 12. Export SVG, PNG 300 dpi, JPG
    svg_path = w.export_pages('svg', os.path.join(OUT, 'export.svg'))[0]
    png_path = w.export_pages('png', os.path.join(OUT, 'export_300dpi.png'), dpi=300)[0]
    jpg_path = w.export_pages('jpg', os.path.join(OUT, 'export.jpg'), dpi=150)[0]
    with_v = w.export_pages('png', os.path.join(OUT, 'export_mit_vorlage.png'), dpi=300, vorlagen=True)[0]
    svg = open(svg_path, encoding='utf-8').read()
    assert svg.startswith('<?xml') and 'viewBox="0 0 210 297"' in svg and 'id="fund-12"' in svg
    assert '12 (M. 1:2)' in svg and 'Grab 5' in svg and 'Schicht 3' in svg and 'Tafel 1' in svg
    assert svg.count('<image') == 1 and 'data:image/jpeg' in svg and 'data:image/png' not in svg, 'Vorzeichnung im SVG'
    from PySide6.QtSvg import QSvgRenderer
    assert QSvgRenderer(svg.encode('utf-8')).isValid()
    ex, exv = QImage(png_path), QImage(with_v)
    assert (ex.width(), ex.height()) == (2480, 3508) and round(ex.dotsPerMeterX() * 0.0254) == 300
    ej = QImage(jpg_path)
    assert (ej.width(), ej.height()) == (1240, 1754) and round(ej.dotsPerMeterX() * 0.0254) == 150

    def lum(im, x_mm, y_mm):
        c = im.pixelColor(int(x_mm / 25.4 * 300), int(y_mm / 25.4 * 300))
        return (c.red() + c.green() + c.blue()) / 3

    # gezeichnete Linien liegen an den erwarteten Papierpositionen
    n_line = 0
    for c in it['ch']:
        if c['t'] != 'path':
            continue
        fl = G.flatten(c)
        for q in fl[::3]:
            pp = M.to_page(it, q)
            if not (16 < pp['x'] < 194 and 26 < pp['y'] < 263):
                continue
            v = min(lum(ex, pp['x'] + dx, pp['y'] + dy) for dx in (-0.085, 0, 0.085) for dy in (-0.085, 0, 0.085))
            assert v < 110, ('Linie fehlt', c.get('gen'), c['width'], pp, v)
            n_line += 1
    assert n_line > 40, n_line
    assert lum(ex, *[M.to_page(it, M.to_local(it, {'x': 0, 'y': 0}))[k] for k in ('x', 'y')]) == 255       # Papier oben links
    fl = G.flatten([c for c in it['ch'] if c['t'] == 'path' and c.get('fill') == M.INK][0])
    cx, cy = sum(q['x'] for q in fl) / len(fl), sum(q['y'] for q in fl) / len(fl)
    inside = next(q for q in ({'x': cx + dx, 'y': cy + dy} for dx in (0, -2, 2, -4, 4) for dy in (0, -6, 6, -12, 12)) if G.point_in_poly(q, fl))
    pin = M.to_page(it, inside)
    assert lum(ex, pin['x'], pin['y']) < 60, 'Füllung fehlt im Export'
    # Beschriftung: dunkle Pixel im Beschriftungsrechteck
    lb = M.label_bbox(st, it)
    dark = sum(1 for i in range(40) for j in range(8)
               if lum(ex, lb['x0'] + (lb['x1'] - lb['x0']) * (i + 0.5) / 40, lb['y0'] + (lb['y1'] - lb['y0']) * (j + 0.5) / 8) < 128)
    assert dark > 15, dark
    # Vorzeichnungen fehlen: Rasterpunkte auf den Vorlagen, fern von allem Gezeichneten, sind reinweiß
    polys = []
    for o in pg['objs']:
        if o['type'] == 'item':
            polys += [[M.to_page(o, q) for q in G.flatten(c)] + ([M.to_page(o, c['pts'][0])] if c.get('closed') else [])
                      for c in o['ch'] if c['t'] == 'path']
    keep_out = [M.item_bbox(foto), M.obj_bbox(st, txt), lb, M.label_bbox(st, foto) or lb]
    n_white = n_scan = 0
    for o in (it, tif):
        vb = M.item_bbox(o)
        y = vb['y0'] + 1
        while y < vb['y1'] - 1:
            x = vb['x0'] + 1
            while x < vb['x1'] - 1:
                q = {'x': x, 'y': y}
                x += 1.7
                if not (16 < q['x'] < 194 and 26 < q['y'] < 263) or any(M.in_box(q, kb, 1) for kb in keep_out):
                    continue
                if any(G.dist_seg(q, pl[i], pl[i + 1]) < 0.8 for pl in polys for i in range(len(pl) - 1)):
                    continue
                if G.point_in_poly(M.to_local(it, q), fl):
                    continue
                assert lum(ex, x - 1.7, y) == 255, ('Vorzeichnung im Export', o is tif, q)
                n_white += 1
                n_scan += lum(exv, x - 1.7, y) < 250
            y += 1.7
    assert n_white > 300 and n_scan > 20, (n_white, n_scan)
    shutil.copyfile(png_path, os.path.join(SCRATCH, 'e2e_export_300dpi.png'))

    # ---- 13. Projekt speichern, in neuem Fenster öffnen, vergleichen
    proj = os.path.join(OUT, 'reise.scherben.json')
    assert w.save_to(proj) and not w.is_modified() and st.file_path == proj
    raw = json.load(open(proj, encoding='utf-8'))
    assert set(raw) == {'app', 'version', 'doc', 'assets'} and raw['app'] == 'PotteryDrawer' and raw['version'] == 1
    assert set(raw['doc']) >= {'pages', 'font'} and len(raw['doc']['pages']) == 2
    rp = raw['doc']['pages'][0]
    assert {'id', 'number', 'title', 'scale', 'captionAuto', 'caption', 'showFrame', 'sectors', 'objs'} <= set(rp)
    ri = rp['objs'][0]
    assert {'id', 'type', 'x', 'y', 'scale', 'no', 'showScale', 'ch', 'dia', 'label'} <= set(ri) and ri['type'] == 'item'
    assert ri['showScale'] == 'auto' and ri['scale'] == '1:2' and ri['no'] == '12' and ri['dia'] == 24
    rpath = [c for c in ri['ch'] if c['t'] == 'path'][0]
    assert {'id', 't', 'pts', 'closed', 'stroke', 'width', 'fill', 'dash'} <= set(rpath)
    assert set(rpath['pts'][0]) == {'x', 'y', 'ix', 'iy', 'ox', 'oy'}
    rimg = ri['ch'][0]
    assert {'id', 't', 'asset', 'x', 'y', 'w', 'h', 'rot', 'opacity', 'role', 'name'} <= set(rimg) and rimg['t'] == 'img'
    rt = rp['objs'][3]
    assert {'id', 'type', 'x', 'y', 'text', 'size', 'bold', 'italic', 'align', 'font'} <= set(rt) and rt['type'] == 'text'
    assert not any('_' in k for o in rp['objs'] for k in o), 'snake_case-Schlüssel im Dokument'
    used = {c['asset'] for pgx in raw['doc']['pages'] for o in pgx['objs'] if o['type'] == 'item' for c in o['ch'] if c['t'] == 'img'}
    assert set(raw['assets']) == used and len(used) == 3
    assert all(isinstance(v, str) and v.startswith('data:image/') for v in raw['assets'].values())

    w2 = W.MainWindow(autosave_path=None)
    w2.resize(1500, 950)
    w2.show()
    w2.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    pump(6)
    assert w2.open_path(proj)
    pump(6)
    s2 = w2.state
    assert s2.doc == st.doc and s2.doc is not st.doc and not w2.is_modified()
    assert [x.text() for x in w2.tab_buttons] == ['Tafel 1', 'Tafel 2'] and set(s2.assets) >= used
    a, bimg = R.render_image(st, st.doc['pages'][0], dpi=72), R.render_image(s2, s2.doc['pages'][0], dpi=72)
    assert a == bimg, 'neu geladenes Projekt zeichnet anders'
    assert M.project_dict(s2)['doc'] == raw['doc']
    w2.close()
    w.autosave_path = None
    w._saved_key = w._doc_key()
    w.close()
    pump()
    print('ok  Arbeitsablauf komplett (Verlauf %d Schritte)' % (len(st.history) - 1))
    print('Bildschirmfotos:')
    for s in shots:
        print('  ' + s)
    print('  ' + os.path.join(SCRATCH, 'e2e_export_300dpi.png'))
    print('ALLE E2E-TESTS BESTANDEN')


if __name__ == '__main__':
    main()
