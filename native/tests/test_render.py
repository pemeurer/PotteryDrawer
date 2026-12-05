"""Tests für scherben.render:  python native/tests/test_render.py"""
import os
import tempfile
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from PySide6.QtCore import QByteArray, QRectF  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)

from scherben import geom as G, imaging as I, model as M, render as R  # noqa: E402

SCRATCH = os.path.join(tempfile.gettempdir(), 'potterydrawer_test')
os.makedirs(SCRATCH, exist_ok=True)
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from samplepath import SCANBASE  # noqa: E402
PNG = SCANBASE + r'\1\kak_42,7_dm26_83g.png'


def P(x, y, ix=0, iy=0, ox=0, oy=0):
    return {'x': x, 'y': y, 'ix': ix, 'iy': iy, 'ox': ox, 'oy': oy}


def make_state():
    st = M.AppState()
    st.commit()
    pg = st.page()
    assert M.add_sector(pg) is None
    pg['sectors'][0]['h'] = 110
    pg['sectors'][1]['heading'] = 'FS 2'
    pg['sectors'][1]['title'] = 'Profil 2, Nr. 7'
    # Vorzeichnung (echter Scan) als Fund
    if os.path.exists(PNG):
        info = I.import_image(PNG)
        it = I.add_image_item(st, info, 'vorlage', {'x': 70, 'y': 80})
    else:
        it = {'id': M.uid(), 'type': 'item', 'x': 50, 'y': 60, 'scale': '1:3', 'no': '', 'showScale': 'auto', 'ch': []}
        pg['objs'].append(it)
    it['no'] = '1014'
    # geschlossenes Bézier-Profil (Rand bis Wandung, lokal mm), rechts am Scan
    prof = {'id': M.uid(), 't': 'path', 'closed': True, 'stroke': M.INK, 'width': 0.5, 'fill': 'none', 'dash': 'solid',
            'pts': [P(10, 10), P(18, 10), P(17, 40, 0, -10, 0, 10), P(22, 70), P(14, 70), P(10, 40, 0, 10, 0, -10)]}
    it['ch'].append(prof)
    it['dia'] = 26
    st.select([it['id']])
    msg = M.build_vessel(st, it)
    assert 'Gefäß ergänzt' in msg
    # Textobjekt, mehrzeilig, zentriert
    t = {'id': M.uid(), 'type': 'text', 'x': 105, 'y': 200, 'text': 'Grube 12\nzweite Zeile', 'size': 10, 'bold': True,
         'italic': False, 'align': 'middle', 'font': None, 'color': '#c0392b'}
    pg['objs'].append(t)
    st.commit()
    return st, it, t


def dark(img, x0, y0, x1, y1, thr=200):
    """Anzahl dunkler Pixel im Pixelrechteck."""
    n = 0
    for y in range(max(0, y0), min(img.height(), y1)):
        for x in range(max(0, x0), min(img.width(), x1)):
            c = img.pixelColor(x, y)
            if c.alpha() > 0 and min(c.red(), c.green(), c.blue()) < thr:
                n += 1
    return n


def test_metrics(st, it, t):
    lr = R.label_rect(st, it)
    assert lr is not None
    assert 2.5 < lr.width() < 6, lr.width()                       # '1014' bei 7 pt
    assert 2.0 < lr.height() < 3.2, lr.height()
    lp = M.label_pos(it)
    assert abs(lr.center().x() - lp['x']) < 1e-6 and lr.top() < lp['y'] < lr.bottom()
    tr = R.text_rect(st, t)
    assert abs(tr.center().x() - 105) < 1e-6
    fs = 10 * M.PT
    assert tr.top() < 200 - fs * 0.6 and tr.bottom() > 200 + fs * 1.2, (tr.top(), tr.bottom())
    # Modell nutzt die Messung
    b = M.obj_bbox(st, t)
    assert abs(b['x0'] - tr.left()) < 1e-9 and abs(b['y1'] - tr.bottom()) < 1e-9
    assert abs(M.label_bbox(st, it)['x1'] - M.label_bbox(st, it)['x0'] - lr.width()) < 1e-9
    # Ausrichtung
    t2 = dict(t, text='Abc', align='end')
    r2 = R.text_rect(st, t2)
    assert abs(r2.right() - t['x']) < 1e-9
    t3 = dict(t, text='Abc', align='start')
    assert abs(R.text_rect(st, t3).left() - t['x']) < 1e-9
    # Schriftauflösung
    assert R.resolve_family("'Helvetica Neue', Helvetica, Arial, sans-serif") == 'Arial'
    assert R.resolve_family("'Nichtda', serif") == 'Times New Roman'
    assert R.resolve_family("'Courier New', monospace") == 'Courier New'
    f = R.resolve_font("'Arial Narrow', Arial, sans-serif", 7, True, True)
    assert f.bold() and f.italic()
    print('metrics ok: label %.2f x %.2f mm' % (lr.width(), lr.height()))


def test_render(st, it, t):
    dpi = 150
    img = R.render_image(st, st.page(), dpi, vorlagen=True, bg=True)
    W, H = R.page_pixel_size(dpi)
    assert (img.width(), img.height()) == (W, H) == (1240, 1754)
    assert abs(img.dotsPerMeterX() - 150 / 0.0254) < 1
    out = os.path.join(SCRATCH, 'render_150.png')
    assert img.save(out)
    k = W / 210

    def px(mm):
        return int(mm * k)
    # weiße Ecke, Rahmenlinie links bei x=15 mm, Trennlinie bei y=135 mm
    assert dark(img, 0, 0, 20, 20) == 0
    assert dark(img, px(15) - 2, px(150), px(15) + 3, px(160)) > 10
    y_div = M.layout(st.page())[1]['y0']
    assert abs(y_div - 135) < 1e-9
    assert dark(img, px(100), px(y_div) - 2, px(110), px(y_div) + 3) > 10
    assert dark(img, px(100), px(y_div) + 5, px(110), px(y_div) + 12) == 0
    # Beschriftung
    lr = R.label_rect(st, it)
    assert dark(img, px(lr.left()), px(lr.top()), px(lr.right()) + 1, px(lr.bottom()) + 1) > 15
    # Tafel 1 rechts oben (ungerade Nummer)
    assert dark(img, px(180), px(14), px(195), px(18.5)) > 10
    assert dark(img, px(15), px(14), px(30), px(18.5)) == 0
    # Textobjekt rot
    tr = R.text_rect(st, t)
    reds = 0
    for y in range(px(tr.top()), px(tr.bottom())):
        for x in range(px(tr.left()), px(tr.right())):
            c = img.pixelColor(x, y)
            if c.red() > 150 and c.green() < 120:
                reds += 1
    assert reds > 30, reds
    # Unterschrift zentriert
    assert dark(img, px(80), px(267), px(130), px(272)) > 30
    # Vorzeichnung
    if os.path.exists(PNG):
        c = it['ch'][0]
        s = M.isc(it)
        x0, y0 = it['x'] + c['x'] * s, it['y'] + c['y'] * s
        x1, y1 = x0 + c['w'] * s, y0 + c['h'] * s
        img2 = R.render_image(st, st.page(), dpi, vorlagen=False, bg=True)
        img2.save(os.path.join(SCRATCH, 'render_150_ohne_vorlage.png'))
        # Bleistiftzeichnung im Scan (lokal x 25..75, y 20..85 mm), frei von Profil- und Gefäßlinien
        ax0, ax1 = it['x'] + 25 * s, it['x'] + 75 * s
        ay0, ay1 = it['y'] + 20 * s, it['y'] + 85 * s
        assert x0 <= ax0 and ax1 <= x1 and y0 <= ay0 and ay1 <= y1
        n_with = dark(img, px(ax0), px(ay0), px(ax1), px(ay1), thr=235)
        n_without = dark(img2, px(ax0), px(ay0), px(ax1), px(ay1), thr=235)
        print('vorlage dark px with/without:', n_with, n_without)
        assert n_with > 200 and n_without == 0
    # transparenter Hintergrund
    img3 = R.render_image(st, st.page(), 30, vorlagen=False, bg=False)
    assert img3.pixelColor(2, 2).alpha() == 0
    print('render ok ->', out)


def test_svg(st, it, t):
    svg = R.build_svg(st, st.page(), vorlagen=True, bg=True)
    root = ET.fromstring(svg.encode('utf-8'))
    assert root.get('width') == '210mm' and root.get('viewBox') == '0 0 210 297'
    texts = [''.join(e.itertext()) for e in root.iter('{http://www.w3.org/2000/svg}text')]
    for s in ('Tafel 1', 'FS 1', 'Profil 1, Nr. 1', 'FS 2', 'Profil 2, Nr. 7', '1014', 'FS 1. Funde M. 1:3.'):
        assert s in texts, (s, texts)
    assert 'Grube 12zweite Zeile' in texts
    assert '<g id="fund-1014"><g transform="translate(' in svg
    assert 'stroke-width="0.141"' in svg                             # 0,4 pt Rahmen
    assert 'stroke-width="0.529"' in svg                             # 0,5 pt bei 1:3
    assert 'font-size="2.469"' in svg and 'text-anchor="middle"' in svg
    imgs = list(root.iter('{http://www.w3.org/2000/svg}image'))
    if os.path.exists(PNG):
        assert len(imgs) == 1 and imgs[0].get('href').startswith('data:image/png;base64,')
        assert 'mix-blend-mode' not in svg
    assert '<tspan x="105" dy="0">Grube 12</tspan><tspan x="105" dy="4.233">zweite Zeile</tspan>' in svg
    r = QSvgRenderer(QByteArray(svg.encode('utf-8')))
    assert r.isValid()
    vb = r.viewBoxF()
    assert (vb.width(), vb.height()) == (210, 297)
    im = QImage(420, 594, QImage.Format.Format_ARGB32)
    im.fill(QColor('white'))
    p = QPainter(im)
    r.render(p)
    p.end()
    im.save(os.path.join(SCRATCH, 'svg_qt.png'))
    R.export_svg(os.path.join(SCRATCH, 'Tafel_1.svg'), st, None, True, True)
    svg2 = R.build_svg(st, st.page(), vorlagen=False, bg=False)
    assert '<image' not in svg2 and '<rect x="0" y="0"' not in svg2
    # Kleinkram: Spiegelung/Drehung/Deckkraft im Bild-Markup
    c = dict(it['ch'][0], rot=12.5, flip=True, opacity=0.5)
    m = R.img_markup(st, c, exp=False) if c.get('asset') in st.assets else ''
    if m:
        cx = M.r3(c['x'] + c['w'] / 2)
        assert ' opacity="0.5"' in m and 'style="mix-blend-mode:multiply"' in m
        assert ('transform="rotate(12.5 ' + G.js_str(cx)) in m and 'scale(-1 1) translate(-' + G.js_str(cx) + ' 0)' in m
    # gestrichelt / gepunktet
    pth = {'pts': [P(0, 0), P(10, 0)], 'stroke': '#000', 'width': 0.5, 'fill': 'none', 'dash': 'dashed', 'closed': False}
    assert 'stroke-dasharray="3.9 2.7"' in R.path_markup(pth, 1 / 3)
    pth['dash'] = 'dotted'
    mm = R.path_markup(pth, 1 / 3)
    assert 'stroke-dasharray="0.03 2.1"' in mm and 'stroke-linecap="round"' in mm
    print('svg ok (%d KB)' % (len(svg) // 1024))


def test_exports(st):
    from PIL import Image
    pp = os.path.join(SCRATCH, 'Tafel_1.png')
    jp = os.path.join(SCRATCH, 'Tafel_1.jpg')
    assert R.export_png(pp, st, None, 100, False, False)
    assert R.export_jpg(jp, st, None, 100, False)
    a = Image.open(pp)
    b = Image.open(jp)
    assert a.size == b.size == (827, 1169)
    assert abs(a.info['dpi'][0] - 100) < 0.5, a.info.get('dpi')
    assert abs(b.info['dpi'][0] - 100) < 0.5, b.info.get('dpi')
    assert a.mode == 'RGBA' and a.getpixel((1, 1))[3] == 0
    assert b.getpixel((1, 1)) == (255, 255, 255)
    assert R.export_name(st.page()) == 'Tafel_1'
    print('exports ok')


def test_fill():
    st = M.AppState()
    st.commit()
    pg = st.page()
    # 1) geschlossenes Rechteck
    it = {'id': 'a', 'type': 'item', 'x': 40, 'y': 60, 'scale': '1:3', 'no': '', 'showScale': 'auto', 'ch': []}
    rect = {'id': 'r', 't': 'path', 'closed': True, 'stroke': M.INK, 'width': 0.5, 'fill': 'none', 'dash': 'solid',
            'pts': [P(0, 0), P(60, 0), P(60, 30), P(0, 30)]}
    it['ch'].append(rect)
    pg['objs'].append(it)
    st.commit()
    msg, ch = R.fill_at(st, {'x': 40 + 30 / 3, 'y': 60 + 15 / 3})
    assert msg is None and ch
    it = st.page()['objs'][0]
    assert it['ch'][0]['fill'] == M.INK and len(it['ch']) == 1, it['ch']
    # 2) vier einzelne Linien, die sich kreuzen
    it2 = {'id': 'b', 'type': 'item', 'x': 120, 'y': 60, 'scale': '1:3', 'no': '', 'showScale': 'auto', 'ch': []}

    def line(a, b):
        return {'id': M.uid(), 't': 'path', 'closed': False, 'stroke': M.INK, 'width': 0.5, 'fill': 'none', 'dash': 'solid',
                'pts': [P(*a), P(*b)]}
    it2['ch'] += [line((-5, 0), (65, 0)), line((60, -5), (60, 45)), line((65, 40), (-5, 40)), line((0, 45), (0, -5))]
    st.page()['objs'].append(it2)
    st.commit()
    st.style['fill'] = '#8c8c8c'
    msg, ch = R.fill_at(st, {'x': 120 + 30 / 3, 'y': 60 + 20 / 3})
    assert msg is None and ch, msg
    it2 = M.obj_by_id(st.page(), 'b')
    f = [c for c in it2['ch'] if c.get('stroke') == 'none']
    assert len(f) == 1 and it2['ch'][0] is f[0], it2['ch']
    fp = f[0]
    assert fp['fill'] == '#8c8c8c' and fp['closed']
    bb = G.poly_bbox(fp['pts'])
    assert -0.5 < bb['x0'] < 0.6 and 59.4 < bb['x1'] < 60.5 and -0.5 < bb['y0'] < 0.6 and 39.4 < bb['y1'] < 40.5, bb
    assert st.sel['ids'] == ['b']
    reg = R.flood_region(st, it2, {'x': 120 + 30 / 3, 'y': 60 + 20 / 3}, '#000')
    assert reg and abs(reg['area'] - 60 * 40 / 9) < 15, reg['area']
    # 3) offene Fläche: außerhalb des Kreuzes, aber innerhalb der Fund-Box -> nichts
    n_hist = len(st.history)
    msg, ch = R.fill_at(st, {'x': 120 - 3 / 3, 'y': 60 + 20 / 3})
    assert msg == M.FILL_FAIL and not ch
    # offener Bereich zwischen zwei parallelen Linien
    it3 = {'id': 'c', 'type': 'item', 'x': 40, 'y': 150, 'scale': '1:3', 'no': '', 'showScale': 'auto',
           'ch': [line((0, 0), (60, 0)), line((0, 30), (60, 30))]}
    st.page()['objs'].append(it3)
    st.commit()
    n_hist = len(st.history)
    msg, ch = R.fill_at(st, {'x': 40 + 10, 'y': 150 + 5})
    assert msg == M.FILL_FAIL and not ch and len(st.history) == n_hist
    print('fill ok')


def test_ensure_image():
    from PIL import Image
    import io
    buf = io.BytesIO()
    Image.new('RGB', (33, 21), 'red').save(buf, 'PNG')
    a = M.Asset(I.data_url_from_bytes(buf.getvalue(), 'image/png'))
    im = R.ensure_image(a)
    assert not im.isNull() and (a.width, a.height) == (33, 21) and a.cache is im
    assert R.ensure_image(a) is im
    bad = M.Asset('data:image/png;base64,AAAA')
    assert R.ensure_image(bad).isNull()
    print('ensure_image ok')


if __name__ == '__main__':
    st, it, t = make_state()
    test_metrics(st, it, t)
    test_render(st, it, t)
    test_svg(st, it, t)
    test_exports(st)
    test_fill()
    test_ensure_image()
    print('ALL RENDER TESTS PASSED')
