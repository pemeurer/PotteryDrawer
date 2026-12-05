"""Erzeugt die Screenshots für das README (docs/screenshots) mit Demo-Inhalten – ohne echte Funde/Scans.

Aufruf:  python native/tools_screenshots.py
© 2026 Peter Meurer – GNU GPL v3
"""
import math
import os
import shutil
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
OUT = os.path.join(os.path.dirname(HIER), 'docs', 'screenshots')

from PySide6.QtCore import QCoreApplication, QPoint, Qt, QPointF          # noqa: E402
from PySide6.QtGui import QMouseEvent                                     # noqa: E402
from PySide6.QtWidgets import QApplication                                # noqa: E402

QCoreApplication.setOrganizationName('PotteryDrawerScreenshots')
QCoreApplication.setApplicationName('PotteryDrawerScreenshots')
app = QApplication(sys.argv)

from scherben import geom as G, model as M, i18n as I18N                  # noqa: E402
from scherben.mainwindow import MainWindow                                # noqa: E402

P = lambda x, y: {'x': x, 'y': y, 'ix': 0, 'iy': 0, 'ox': 0, 'oy': 0}

# Demo-Profile (Originalmaße in mm, Profil links der späteren Achse; erster Punkt = Randoberkante)
PROFILES = {
    'schale': [(0, 0), (9, 0), (10, 3), (7, 6), (9, 22), (16, 36), (24, 40), (24, 44), (14, 40), (5, 25), (2, 8), (-1, 4)],
    'topf': [(0, 0), (7, 0), (9, 3), (6, 7), (8, 12), (4, 30), (3, 52), (-2, 52), (-1, 30), (1, 13), (-3, 9), (-4, 3)],
    'teller': [(0, 0), (12, 0), (14, 2), (12, 5), (30, 18), (40, 20), (40, 24), (28, 22), (8, 9), (-1, 5)],
    'becher': [(0, 0), (4, 0), (5, 4), (6, 22), (9, 40), (12, 58), (6, 60), (2, 41), (-1, 22), (-1, 5)],
    'krug': [(0, 0), (6, 0), (7, 5), (5, 10), (7, 25), (2, 26), (0, 11), (-3, 6)],
}


def profile_path(name, fill='#8c8c8c', width=0.5):
    pts = PROFILES[name]
    poly = [{'x': x, 'y': y} for x, y in pts]
    return {'id': M.uid(), 't': 'path', 'pts': G.smooth(poly, True, 70), 'closed': True,
            'stroke': '#1a1a1a', 'width': width, 'fill': fill, 'dash': 'solid'}


def vessel(st, name, x, y, no, dia, scale='1:3', unsure=False):
    it = {'id': M.uid(), 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': no, 'showScale': 'auto',
          'dia': dia, 'diaUnsure': unsure, 'ch': [profile_path(name)]}
    st.page()['objs'].append(it)
    st.sel = {'ids': [it['id']], 'child': None, 'anchors': []}
    M.build_vessel(st, it)
    return it


def pencil_sketch(path):
    """Künstliche Bleistift-Vorzeichnung (600 dpi) eines Randprofils mit Beschriftung."""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    W, H = 2400, 1500
    im = Image.new('L', (W, H), 255)
    d = ImageDraw.Draw(im)
    s = 600 / 25.4                                  # px je mm
    pts = PROFILES['schale']
    poly = [{'x': x, 'y': y} for x, y in pts]
    sm = G.smooth(poly, True, 70)
    flat = G.flatten({'pts': sm, 'closed': True}, 20)
    ox, oy = 18 * s, 14 * s
    xy = [(ox + q['x'] * s * 2.0 + math.sin(i * .7) * 2, oy + q['y'] * s * 2.0 + math.cos(i * .9) * 2) for i, q in enumerate(flat)]
    for k in range(3):                              # mehrfach nachgezogen wie mit Bleistift
        d.line([(x + k * .8, y - k * .6) for x, y in xy] + [xy[0]], fill=105 + k * 25, width=3)
    d.line((ox - 6 * s, oy, ox + 70 * s, oy), fill=120, width=3)          # Randlinie
    d.line((ox - 6 * s, oy + 4 * s, ox + 16 * s, oy + 4 * s), fill=150, width=2)
    try:
        f = ImageFont.truetype('segoepr.ttf', 150)
    except OSError:
        f = ImageFont.load_default()
    d.text((ox + 45 * s, oy + 20 * s), '42,7', fill=110, font=f)
    d.text((ox + 45 * s, oy + 32 * s), 'Ø 26', fill=110, font=f)
    im = im.filter(ImageFilter.GaussianBlur(0.7))
    im.save(path, dpi=(600, 600))


def grab(w, name):
    w._toast.hide()
    for _ in range(4):
        app.processEvents()
    w.grab().save(os.path.join(OUT, name))
    print('  ', name)


def mouse(c, kind, p, buttons=Qt.MouseButton.LeftButton, mods=Qt.KeyboardModifier.NoModifier):
    sp = c.to_screen(p)
    t = {'down': QMouseEvent.Type.MouseButtonPress, 'move': QMouseEvent.Type.MouseMove, 'up': QMouseEvent.Type.MouseButtonRelease}[kind]
    btn = Qt.MouseButton.LeftButton if kind != 'move' else Qt.MouseButton.NoButton
    ev = QMouseEvent(t, QPointF(sp), QPointF(c.mapToGlobal(sp.toPoint())), btn,
                     buttons if kind != 'up' else Qt.MouseButton.NoButton, mods)
    QApplication.sendEvent(c, ev)


def plate(st, preset):
    pg = st.page()
    M.apply_preset(st, preset)
    pg['title'] = 'Grube 12'
    pg['objs'] = []
    pg['sectors'] = [dict(pg['sectors'][0], heading='FS 3', title='Grube 12, Planum 1', h=118)]
    M.add_sector(pg)
    pg['sectors'][1]['title'] = 'Grube 12, Verfüllung'
    vessel(st, 'schale', 24, 46, '101', 22)
    vessel(st, 'teller', 106, 50, '102', 24)
    vessel(st, 'topf', 30, 92, '103', 16)
    vessel(st, 'becher', 125, 88, '104', 9, unsure=True)
    vessel(st, 'krug', 40, 168, '105', 6, scale='2:3')
    vessel(st, 'schale', 112, 172, '106', 20)
    vessel(st, 'topf', 34, 215, '107', 18)
    vessel(st, 'becher', 130, 212, '108', 8)


def main():
    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='pd_shots_')
    sketch = os.path.join(tmp, 'skizze_demo.png')
    pencil_sketch(sketch)
    I18N.set_ui_lang('de', persist=False)
    w = MainWindow()
    w.resize(1500, 950)
    w.show()
    app.processEvents()
    st, c = w.state, w.canvas

    # 1) Übersicht: Tafel im Standardstil mit mehreren Gefäßen
    plate(st, 'standard')
    st.sel = {'ids': [st.page()['objs'][1]['id']], 'child': None, 'anchors': []}
    c.commit(); c.fit(); w.panel.refresh(True) if hasattr(w.panel, 'refresh') else None
    grab(w, '01_tafel_standard.png')

    # 2) Kölner Jahrbuch mit Radius und Maßstabsleiste, Einrasten mit Hilfslinie
    plate(st, 'kjb')
    M.set_style_key(st.doc, 'scaleBar', True)
    c.commit(); c.fit()
    it = st.page()['objs'][3]
    b = M.item_bbox(it, True)
    start = {'x': (b['x0'] + b['x1']) / 2, 'y': (b['y0'] + b['y1']) / 2}
    c.set_tool('select')
    mouse(c, 'down', start)
    mouse(c, 'move', {'x': start['x'] + 2, 'y': start['y'] + 1}, Qt.MouseButton.LeftButton)
    ax0 = M.vessel_refs(st.page()['objs'][1])['axis']; ax1 = M.vessel_refs(it)['axis']
    mouse(c, 'move', {'x': start['x'] + (ax0 - ax1) + 0.6, 'y': start['y'] + 4}, Qt.MouseButton.LeftButton)
    grab(w, '02_kjb_einrasten.png')
    mouse(c, 'up', {'x': start['x'] + (ax0 - ax1) + 0.6, 'y': start['y'] + 4})

    # 3) Nachzeichnen einer Bleistift-Vorzeichnung mit dem Zeichenstift
    st.doc = M.new_doc(); st.commit()
    M.apply_preset(st, 'standard')
    w.import_paths([sketch], 'vorlage')
    vit = st.page()['objs'][0]
    c.zoom_selection()
    c.set_tool('pen')
    img = vit['ch'][0]
    sc = M.isc(vit)
    pts = PROFILES['schale']
    ox, oy = img['x'] + 18, img['y'] + 14                             # wie in pencil_sketch (mm im Bild)
    for i, (x, y) in enumerate(pts[:8]):
        q = M.to_page(vit, {'x': ox + x * 2.0, 'y': oy + y * 2.0})
        mouse(c, 'down', q); mouse(c, 'up', q)
    q = M.to_page(vit, {'x': ox + pts[8][0] * 2.0, 'y': oy + pts[8][1] * 2.0})
    mouse(c, 'move', q, Qt.MouseButton.NoButton)
    grab(w, '03_nachzeichnen.png')
    c.finish_pen()

    # 4) Ebenen-Reiter, Bonner Jahrbücher, griechische Oberfläche
    plate(st, 'bjb')
    M.set_style_key(st.doc, 'runTitle', 'Grube 12')
    c.commit(); c.fit()
    w.set_ui_language('el')
    if hasattr(w.panel, 'set_tab'):
        w.panel.set_tab('layers')
    grab(w, '04_ebenen_griechisch.png')
    w.set_ui_language('en')
    if hasattr(w.panel, 'set_tab'):
        w.panel.set_tab('props')
    plate(st, 'air')
    c.commit(); c.fit()
    grab(w, '05_air_englisch.png')

    # 5) Exportierte Tafel (PNG, 200 dpi)
    w.set_ui_language('de')
    plate(st, 'standard')
    c.commit()
    from scherben import render as R
    img = R.render_image(st, st.page(), 200, False, True)
    img.save(os.path.join(OUT, '06_export_tafel.png'))
    print('   06_export_tafel.png')

    w.state.dirty = False
    w._closing = True
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
