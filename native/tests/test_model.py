"""Tests für scherben.model. Aufruf: python native/tests/test_model.py"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np  # noqa: E402

from scherben import geom as G  # noqa: E402
from scherben import model as M  # noqa: E402


def approx(a, b, tol=1e-9):
    return abs(a - b) <= tol * max(1, abs(a), abs(b))


def make_item(state, x, y, pts, scale='1:3', closed=False, **kw):
    it = {'id': M.uid(), 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': '', 'showScale': 'auto',
          'ch': [M.new_path(state, [G.pt(*p) for p in pts], closed)]}
    it.update(kw)
    state.page()['objs'].append(it)
    return it


def test_helpers():
    assert approx(M.parse_scale('1:3'), 1 / 3)
    assert approx(M.parse_scale('1:2,5'), 0.4)
    assert approx(M.parse_scale('2:1'), 2)
    assert approx(M.parse_scale(''), 1 / 3) and approx(M.parse_scale(None), 1 / 3) and approx(M.parse_scale('abc'), 1 / 3)
    assert approx(M.parse_scale('0:1'), 1 / 3)
    assert approx(M.parse_scale('M. 3 : 4'), 0.75)
    assert M.fmt_scale(1 / 3) == '1:3' and M.fmt_scale(2 / 3) == '2:3' and M.fmt_scale(0.75) == '3:4'
    assert M.fmt_scale(0.4) == '1:2,5', M.fmt_scale(0.4)
    assert M.fmt_scale(2.5) == '2,5:1'
    assert M.fmt_scale(1 / 2.54) == '1:2,54'
    assert M.fmt_scale(M.parse_scale('1:3.001')) == '1:3'
    assert M.de(26, 1) == '26' and M.de(0.35, 2) == '0,35' and M.de(12.345, 1) == '12,3' and M.de(2.25, 1) == '2,3'
    assert M.de(-1.5, 0) == '-1'
    assert M.num('2,5') == 2.5 and M.num('x', 7) == 7 and M.num(None, 0) == 0 and M.num('26 cm') == 26
    assert M.num(3) == 3 and M.num('', None) is None and M.num('1,2,3') == 1.2
    u = M.uid()
    assert len(u) == 7 and all(c in '0123456789abcdefghijklmnopqrstuvwxyz' for c in u)
    print('helpers ok')


def test_layout_sectors():
    st = M.AppState()
    pg = st.page()
    L = M.layout(pg)
    assert len(L) == 1 and L[0]['y0'] == 25 and L[0]['y1'] == 264
    assert M.add_sector(pg) is None
    L = M.layout(pg)
    assert len(L) == 2 and approx(L[0]['y1'] - L[0]['y0'], 119.5) and approx(L[1]['y1'], 264)
    assert M.add_sector(pg) is None
    L = M.layout(pg)
    assert [round(l['y1'] - l['y0'], 6) for l in L] == [119.5, 59.75, 59.75], [l['y1'] - l['y0'] for l in L]
    M.set_sector_height(pg, 0, 60, False)
    L = M.layout(pg)
    assert [round(l['y1'] - l['y0'], 6) for l in L] == [60, 59.75, 119.25], [l['y1'] - l['y0'] for l in L]
    # Objekte: a im Sektor 0, b im Sektor 1, c im Sektor 2, Text in Sektor 2
    a = make_item(st, 30, 40, [(0, 0), (30, 0), (30, 30)])    # Mitte y = 40 + 5 = 45
    b = make_item(st, 30, 100, [(0, 0), (30, 30)])            # 105
    c = make_item(st, 30, 200, [(0, 0), (30, 30)])            # 205
    t = {'id': M.uid(), 'type': 'text', 'x': 50, 'y': 230, 'text': 'x', 'size': 7, 'bold': False, 'italic': False, 'align': 'start', 'font': None}
    pg['objs'].append(t)
    assert approx(M.anchor_y(a), 45) and M.anchor_y(t) == 230
    M.set_sector_height(pg, 0, 70, True)
    L = M.layout(pg)
    assert approx(L[0]['y1'] - L[0]['y0'], 70) and approx(L[1]['y1'] - L[1]['y0'], 59.75)
    assert a['y'] == 40 and approx(b['y'], 110) and approx(c['y'], 210) and approx(t['y'], 240)
    # ohne Objekte mitzunehmen
    M.set_sector_height(pg, 0, 60, False)
    assert approx(b['y'], 110)
    # Begrenzung: max = 264 - 25 - 2*8
    M.set_sector_height(pg, 0, 500, False)
    assert approx(pg['sectors'][0]['h'], 264 - 25 - 16)
    M.set_sector_height(pg, 0, 1, False)
    assert pg['sectors'][0]['h'] == M.MINH
    assert pg['sectors'][1]['h'] == M.MINH     # war zwischendurch auf MINH gedrückt
    pg['sectors'][1]['h'] = 59.75
    M.set_sector_height(pg, 0, 60, False)
    M.set_sector_height(pg, 2, 10, True)   # letzter Sektor: keine Wirkung
    # Tauschen 0 <-> 1: a (Sektor 0) wandert um h1 nach unten, b (Sektor 1) um h0 nach oben
    L = M.layout(pg)
    h0, h1 = L[0]['y1'] - L[0]['y0'], L[1]['y1'] - L[1]['y0']
    b['y'] = 100  # Mitte 105 -> Sektor 1 (85 .. 144.75)
    ids = [s['id'] for s in pg['sectors']]
    ya, yb, yc = a['y'], b['y'], c['y']
    M.swap_sectors(pg, 0)
    assert [s['id'] for s in pg['sectors']] == [ids[1], ids[0], ids[2]]
    assert approx(a['y'], ya + h1) and approx(b['y'], yb - h0) and c['y'] == yc
    L2 = M.layout(pg)
    assert approx(L2[0]['y1'] - L2[0]['y0'], h1) and approx(L2[1]['y1'] - L2[1]['y0'], h0)
    # Entfernen
    n0 = len(pg['sectors'])
    hx = L2[1]['y1'] - L2[1]['y0']
    hprev = L2[0]['y1'] - L2[0]['y0']
    assert M.remove_sector(pg, 1)
    assert len(pg['sectors']) == n0 - 1 and approx(pg['sectors'][0]['h'], hprev + hx)
    M.remove_sector(pg, 0)
    assert not M.remove_sector(pg, 0)
    # Kein Platz
    pg['sectors'] = [{'id': 'a', 'heading': '', 'title': '', 'h': 225}, {'id': 'b', 'heading': '', 'title': '', 'h': 10}]
    assert M.add_sector(pg) == 'Kein Platz mehr – erst einen Sektor verkleinern.'
    print('layout/sectors ok')


def test_labels_caption():
    st = M.AppState()
    pg = st.page()
    it = make_item(st, 50, 50, [(0, 0), (60, 0), (60, 30)], no='510')
    assert M.label_text(st, it) == '510'
    assert M.caption_text(pg) == 'FS 1. Funde M. 1:3.'
    it['scale'] = '2:3'
    # Maßstab je Sektor: allein im Sektor bestimmt der Fund den Sektormaßstab -> keine Abweichung
    assert M.label_text(st, it) == '510' and M.caption_text(pg) == 'FS 1. Funde M. 2:3.'
    make_item(st, 120, 50, [(0, 0), (10, 0)], no='511')    # zweiter Fund 1:3 -> Gleichstand, Tafelmaßstab gewinnt
    assert M.label_text(st, it) == '510 (M. 2:3)'
    assert M.label_text(pg, it) == '510 (M. 2:3)' and M.label_text('2:3', it) == '510'
    it['approx'] = True
    assert M.label_text(st, it) == '510 (M. ca. 2:3)'
    assert M.caption_text(pg) == 'FS 1. Funde soweit nicht anders angegeben M. 1:3.'
    it['showScale'] = 'never'
    assert M.label_text(st, it) == '510'
    it['no'] = '  '
    assert M.label_text(st, it) == ''
    assert M.label_obj(st, it) is None and M.label_bbox(st, it) is None
    it['showScale'] = 'always'
    it['scale'] = '1:3'
    it['approx'] = False
    assert M.label_text(st, it) == '(M. 1:3)'
    pg['title'] = ''
    assert M.caption_text(pg) == 'Funde M. 1:3.'
    pg['captionAuto'] = False
    pg['caption'] = 'Eigen'
    assert M.caption_text(pg) == 'Eigen'
    M.set_caption_auto(pg, False)
    assert pg['caption'] == 'Funde M. 1:3.'
    # Beschriftungsposition: Mitte unter der Inhalts-BBox + 3,6 mm
    it['label'] = {'dx': 1, 'dy': 2}
    p = M.label_pos(it)
    assert approx(p['x'], 50 + 10 + 1) and approx(p['y'], 50 + 10 + 3.6 + 2)
    it['label'] = None
    assert approx(M.label_pos(it)['y'], 63.6)
    # Text-BBox: Ersatzbox ohne Provider, Provider wird benutzt
    t = {'id': 't', 'type': 'text', 'x': 10, 'y': 20, 'text': 'Hallo', 'size': 7}
    assert M.obj_bbox(st, t) == {'x0': 10, 'y0': 17, 'x1': 20, 'y1': 20}
    M.text_bbox_provider = lambda obj, font: {'x0': obj['x'], 'y0': obj['y'] - 2, 'x1': obj['x'] + 5, 'y1': obj['y'] + 1}
    try:
        assert M.obj_bbox(st, t) == {'x0': 10, 'y0': 18, 'x1': 15, 'y1': 21}
        assert M.label_bbox(st, it)['x0'] == M.label_pos(it)['x']
    finally:
        M.text_bbox_provider = None
    print('labels/caption ok')


def test_history():
    st = M.AppState()
    calls = []
    st.on_change.append(calls.append)
    assert st.commit() is True
    assert not st.can_undo() and not st.can_redo()
    assert st.commit() is False
    it = make_item(st, 50, 50, [(0, 0), (10, 10)])
    st.sel = {'ids': [it['id']], 'child': None, 'anchors': []}
    assert st.commit()
    it['x'] = 80
    st.commit(True)
    assert st.can_undo() and len(st.history) == 3
    st.undo()
    assert st.page()['objs'][0]['x'] == 50 and st.can_redo()
    assert st.sel['ids'] == [it['id']]
    st.undo()
    assert st.page()['objs'] == [] and st.sel['ids'] == []
    st.redo()
    st.redo()
    assert st.page()['objs'][0]['x'] == 80 and not st.can_redo()
    st.undo()
    st.page()['objs'][0]['x'] = 99
    st.commit()
    assert not st.can_redo() and len(st.history) == 3
    assert calls[:2] == ['commit', 'commit'] and 'commit-light' in calls and 'undo' in calls and 'redo' in calls
    # Aufräumen: Pfade < 2 Punkte und leere Funde verschwinden
    it2 = make_item(st, 0, 0, [(0, 0)])
    st.commit()
    assert it2['id'] not in [o['id'] for o in st.page()['objs']]
    # Maximal 300 Einträge
    for k in range(320):
        st.page()['objs'][0]['x'] = k
        st.commit()
    assert len(st.history) == 300 and st.hidx == 299
    # Zeichenstift-Rückgängig
    st.pen = None
    it3 = M.active_item(M.AppState(), {'x': 1, 'y': 1})
    assert it3['ch'] == []
    print('history ok')


def test_vessel():
    st = M.AppState()
    # Profil: Rand oben links bei (0,0), nach unten/außen; Achse rechts davon
    prof = [(0, 0), (-5, 20), (-3, 40), (8, 45)]
    it = make_item(st, 60, 60, prof)
    st.sel = {'ids': [it['id']], 'child': None, 'anchors': []}
    try:
        M.build_vessel(st, it)
        raise AssertionError('ValueError erwartet')
    except ValueError as e:
        assert str(e) == 'Bitte zuerst den Randdurchmesser (cm) eintragen.'
    it['dia'] = 26
    msg = M.build_vessel(st, it)
    assert msg == 'Gefäß ergänzt (Ø 26 cm). Die neuen Linien lassen sich mit der Direktauswahl nachbearbeiten.', msg
    gen = [c for c in it['ch'] if c.get('gen')]
    assert len(gen) == 3, len(gen)
    rim, axis, contour = gen
    ax = 0 + 26 * 5
    assert rim['pts'][0]['x'] == 0 and rim['pts'][0]['y'] == 0 and approx(rim['pts'][1]['x'], 2 * ax) and rim['pts'][1]['y'] == 0
    assert axis['pts'][0]['x'] == ax and axis['pts'][1]['x'] == ax
    s = 1 / 3
    assert approx(axis['pts'][1]['y'], 45 + 1.6 / s)
    assert all(c['fill'] == 'none' and c['dash'] == 'solid' for c in gen)
    # gespiegelte Außenkontur: x = 2*ax - min(x des Profils in Höhe y)
    assert contour['pts'][0]['x'] == 2 * ax - 0 and contour['pts'][0]['y'] == 0
    assert all(p['x'] >= 2 * ax - 8 - 1e-6 for p in contour['pts'])
    assert approx(min(p['x'] for p in contour['pts']), 2 * ax - 8, 1e-6) or max(p['x'] for p in contour['pts']) <= 2 * ax + 5 + 1e-6
    assert approx(max(p['x'] for p in contour['pts']), 2 * ax + 5, 1e-3)
    assert it['label'] == {'dx': 0, 'dy': 0}
    # Wiederholt: alte gen-Linien werden ersetzt
    it['diaUnsure'] = True
    M.build_vessel(st, it)
    gen = [c for c in it['ch'] if c.get('gen')]
    assert len(gen) == 4
    gap = min(130 * 0.14, 14)
    assert approx(gen[0]['pts'][1]['x'], ax - gap) and approx(gen[1]['pts'][0]['x'], ax + gap)
    assert approx(gen[2]['pts'][0]['y'], 1.6 / s)
    # Profil rechts
    it['profRight'] = True
    it['diaUnsure'] = False
    M.build_vessel(st, it)
    gen = [c for c in it['ch'] if c.get('gen')]
    assert gen[1]['pts'][0]['x'] == 0 - 130
    st2 = M.AppState()
    it2 = {'id': 'x', 'type': 'item', 'x': 0, 'y': 0, 'scale': '1:3', 'ch': [{'id': 'i', 't': 'img', 'asset': 'a', 'x': 0, 'y': 0, 'w': 10, 'h': 10, 'role': 'vorlage'}], 'dia': 5}
    st2.page()['objs'].append(it2)
    try:
        M.build_vessel(st2, it2)
        raise AssertionError
    except ValueError as e:
        assert str(e) == 'Bitte zuerst das Profil (Schnitt) zeichnen.'
    print('vessel ok')


def test_commands():
    st = M.AppState()
    st.commit()
    it = make_item(st, 50, 50, [(0, 0), (30, 0), (30, 30), (0, 30)], closed=True)
    st.sel = {'ids': [it['id']], 'child': None, 'anchors': []}
    st.commit()
    # Maßstab: Mitte bleibt
    cx0 = (M.item_bbox(it)['x0'] + M.item_bbox(it)['x1']) / 2
    M.set_item_scale(it, '1:2')
    b = M.item_bbox(it)
    assert it['scale'] == '1:2' and approx((b['x0'] + b['x1']) / 2, cx0) and approx(b['x1'] - b['x0'], 15)
    # Spiegeln
    it['ch'][0]['pts'][0]['ox'] = 3
    M.transform_item(st, it, 'flip')
    assert approx(it['ch'][0]['pts'][0]['x'], 30) and approx(it['ch'][0]['pts'][0]['ox'], -3)
    M.transform_item(st, it, 'rot', 90)
    bb = M.item_bbox_local(it)
    assert approx(bb['x0'], 0) and approx(bb['x1'], 30)
    # Stil
    M.set_style(st, 'width', 1, True)
    assert it['ch'][0]['width'] == 1 and st.style['width'] == 1
    M.set_style(st, 'fill', '#8c8c8c', True)
    assert it['ch'][0]['fill'] == '#8c8c8c'
    # Kopieren / Einfügen / Duplizieren
    M.copy_selection(st)
    assert M.paste_clipboard(st) is None
    objs = st.page()['objs']
    assert len(objs) == 2 and objs[1]['id'] != it['id'] and approx(objs[1]['x'], it['x'] + 4)
    assert objs[1]['ch'][0]['id'] != it['ch'][0]['id'] and st.sel['ids'] == [objs[1]['id']]
    M.duplicate(st)
    assert len(st.page()['objs']) == 3
    # Reihenfolge
    st.sel = {'ids': [it['id']], 'child': None, 'anchors': []}
    M.order(st, True)
    assert st.page()['objs'][-1] is it
    M.order(st, False)
    assert st.page()['objs'][0] is it
    # Teil kopieren und in anderen Fund einfügen
    other = st.page()['objs'][1]
    st.sel = {'ids': [it['id']], 'child': {'item': it['id'], 'id': it['ch'][0]['id']}, 'anchors': []}
    assert st.sel_child()['ch'] is it['ch'][0]
    M.copy_selection(st)
    st.sel = {'ids': [other['id']], 'child': None, 'anchors': []}
    M.paste_clipboard(st)
    assert len(other['ch']) == 2 and st.sel['child']['item'] == other['id']
    st.sel = empty = {'ids': [], 'child': None, 'anchors': []}
    assert M.paste_clipboard(st) == 'Zum Einfügen einen Fund auswählen.'
    # Ankerpunkte löschen (Direktauswahl)
    st.tool = 'direct'
    st.sel = {'ids': [it['id']], 'child': {'item': it['id'], 'id': it['ch'][0]['id']}, 'anchors': [0, 2]}
    M.delete_selection(st)
    assert len(it['ch'][0]['pts']) == 2
    M.delete_selection(st)      # ganzes Teil -> Fund leer -> entfernt
    assert M.obj_by_id(st.page(), it['id']) is None
    st.tool = 'select'
    st.sel = {'ids': [o['id'] for o in st.page()['objs']], 'child': None, 'anchors': []}
    M.delete_selection(st)
    assert st.page()['objs'] == [] and empty
    # Tafeln
    st.page()['title'] = 'FS 7'
    np_ = M.add_page(st)
    assert st.pi == 1 and np_['number'] == 2 and np_['title'] == 'FS 7' and np_['sectors'][0]['heading'] == 'FS 7'
    make_item(st, 10, 10, [(0, 0), (5, 5)])
    dp = M.duplicate_page(st)
    assert st.pi == 2 and dp['number'] == 3 and dp['objs'][0]['id'] != st.doc['pages'][1]['objs'][0]['id']
    assert M.delete_page(st) is None and st.pi == 1 and len(st.doc['pages']) == 2
    M.switch_page(st, 0)
    assert st.pi == 0
    M.delete_page(st)
    assert M.delete_page(st) == 'Die letzte Tafel kann nicht gelöscht werden.'
    # Kalibrieren
    it = make_item(st, 0, 0, [(0, 0), (10, 0)])
    it['ch'].append({'id': 'im', 't': 'img', 'asset': 'a', 'x': 0, 'y': -5, 'w': 20, 'h': 10, 'rot': 0, 'opacity': 1, 'role': 'foto', 'name': 'f'})
    it['approx'] = True
    assert M.calibrate_item(it, {'x': 0, 'y': 0}, {'x': 10, 'y': 0}, 25)
    assert approx(it['ch'][0]['pts'][1]['x'], 25) and approx(it['ch'][1]['w'], 50) and approx(it['ch'][1]['y'], -12.5) and it['approx'] is False
    assert not M.calibrate_item(it, {'x': 0, 'y': 0}, {'x': 0, 'y': 0}, 25)
    # Zeichenstift-Rückgängig
    st.sel = M.empty_sel()
    it = M.active_item(st, {'x': 100, 'y': 100})
    path = M.new_path(st, [G.pt(0, 0), G.pt(5, 5)])
    it['ch'].append(path)
    st.pen = {'item': it['id'], 'path': path['id']}
    assert st.can_undo()
    st.undo()
    assert len(path['pts']) == 1 and st.pen
    st.undo()
    assert st.pen is None and M.obj_by_id(st.page(), it['id']) is None
    # Werkzeug
    M.set_tool(st, 'pen')
    assert st.tool == 'pen' and st.sel['child'] is None
    print('commands ok')


def test_fill():
    st = M.AppState()
    it = make_item(st, 50, 50, [(0, 0), (30, 0), (30, 30), (0, 30)], closed=True)
    st.commit()
    msg = M.fill_at(st, {'x': 55, 'y': 55}, lambda item, p, color: None)
    assert msg is None and it['ch'][0]['fill'] == '#1a1a1a'
    assert M.fill_at(st, {'x': 150, 'y': 150}, lambda item, p, color: None) == M.FILL_FAIL
    # Flutfüllungs-Hilfen mit selbst gebautem Wandraster
    st2 = M.AppState()
    it2 = make_item(st2, 50, 50, [(0, 0), (30, 0), (30, 30), (0, 30)], closed=False)   # offen -> Flutfüllung
    su = M.flood_setup(it2)
    assert su['W'] == math.ceil((30 + 12) * su['res']) and approx(su['x0'], -6)
    wall = np.zeros((su['H'], su['W']), np.uint8)

    def to_px(x, y):
        return int((x - su['x0']) * su['res']), int((y - su['y0']) * su['res'])
    x0, y0 = to_px(0, 0)
    x1, y1 = to_px(30, 30)
    wall[y0 - 2:y0 + 3, x0:x1 + 1] = 1
    wall[y1 - 2:y1 + 3, x0:x1 + 1] = 1
    wall[y0:y1 + 1, x0 - 2:x0 + 3] = 1
    wall[y0:y1 + 1, x1 - 2:x1 + 3] = 1
    assert len(M.flood_wall_paths(it2, su)) == 1
    reg = M.flood_finish(it2, su, wall, {'x': 55, 'y': 55}, '#d0d0d0')
    assert reg and reg['index'] == 0 and reg['path']['fill'] == '#d0d0d0' and reg['path']['stroke'] == 'none'
    assert 70 < reg['area'] < 100, reg['area']      # ~ (30/3)² Tafel-mm²
    bb = G.poly_bbox(reg['path']['pts'])
    assert -1 < bb['x0'] < 1.5 and 28.5 < bb['x1'] < 31
    msg = M.fill_at(st2, {'x': 55, 'y': 55}, lambda item, p, color: M.flood_finish(item, su, wall, p, color))
    assert msg is None and len(it2['ch']) == 2 and it2['ch'][0]['stroke'] == 'none'
    print('fill ok')


def test_project():
    st = M.AppState()
    st.assets['a1'] = M.Asset('data:image/png;base64,AAAA', 4, 4)
    st.assets['unused'] = M.Asset('data:image/png;base64,BBBB', 4, 4)
    r = M.place_image(st, 'a1', 6000, 3000, 'kak_42,7_dm26_83g.png', 'vorlage', dpi=600, center={'x': 100, 'y': 100})
    assert r['known'] and approx(r['w_real'], 254) and approx(r['h_real'], 127) and r['item']['dia'] == 26
    assert r['message'] == '„kak_42,7_dm26_83g.png“ importiert – Originalgröße 254 × 127 mm, dargestellt M. 1:3'
    r2 = M.place_image(st, 'a1', 1000, 500, 'foto.jpg', 'foto', dpi=72, n=1)
    assert not r2['known'] and r2['item']['approx'] and approx(r2['w_real'], 165)
    M.finish_import(st, r['item']['id'], 'vorlage')
    assert st.tool == 'pen' and st.sel['ids'] == [r['item']['id']]
    make_item(st, 20, 20, [(0, 0), (5, 5)], no='12')
    st.commit()
    d = M.project_dict(st)
    assert d['app'] == 'PotteryDrawer' and d['version'] == 1 and list(d['assets']) == ['a1']
    txt = M.project_json(st)
    st2 = M.AppState()
    M.load_project(st2, json.loads(txt))
    assert st2.doc == json.loads(txt)['doc'] and st2.assets['a1'].data_url == 'data:image/png;base64,AAAA'
    assert st2.assets['a1'].width == 0 and st2.assets['a1'].cache is None
    assert len(st2.history) == 1 and st2.pi == 0 and st2.sel['ids'] == []
    assert M.project_json(st2) == txt
    for bad in [{}, {'doc': {}}, {'doc': {'pages': []}}, []]:
        try:
            M.load_project(st2, bad)
            raise AssertionError('ValueError erwartet')
        except ValueError as e:
            assert str(e) == M.NOT_A_PROJECT
    M.new_project(st2)
    assert len(st2.doc['pages']) == 1 and st2.doc['font'] == M.FONTS[0][1]
    print('project ok')


JS_FUNCS = ['num', 'de', 'parseScale', 'fmtScale', 'isc', 'imgCorners', 'childBBox', 'isVorlage', 'itemBBoxLocal', 'itemBBox',
            'labelText', 'labelPos', 'captionText', 'layout', 'anchorY', 'setSectorHeight', 'swapSectors', 'newPath', 'buildVessel',
            'setItemScale', 'scalePhrase', 'si', 'refScale', 'anchorX', 'cols', 'setSplitX', 'restateScale', 'layerName', 'moveIn',
            'showsRadius', 'vesselParts', 'vesselSig', 'vesselProfile', 'vesselCore', 'childById']


def extract_js(src, name):
    i = src.index('function ' + name + '(')
    j = src.index('{', i)
    depth = 0
    for k in range(j, len(src)):
        if src[k] == '{':
            depth += 1
        elif src[k] == '}':
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    raise ValueError(name)


def test_js_parity():
    """Vergleicht Kernfunktionen mit den aus js/app.js herausgelösten Originalen (node)."""
    import shutil
    import subprocess
    import tempfile
    node = shutil.which('node')
    if not node:
        print('WARN: node fehlt – JS-Parität übersprungen')
        return
    root = os.path.dirname(os.path.dirname(HERE))
    sys.path.insert(0, HERE)
    import jsharness as JH
    src = JH.app_src()
    funcs = JH.prelude(src) + '\n'.join(extract_js(src, n) for n in JS_FUNCS)
    geom_js = os.path.join(root, 'js', 'geom.js').replace('\\', '/')
    script = f"""
const fs = require('fs');
const G = require({json.dumps(geom_js)}).G;
const MINW = 10;
var SI = null;
let PG = null, lastToast = null;
const S = {{ doc: {{ style: {{ preset: 'standard', lang: 'de' }} }}, sel: {{ ids: [], child: null, anchors: [] }}, style: {{ stroke: '#1a1a1a', width: 0.5, fill: 'none', dash: 'solid' }} }};
function page() {{ return PG; }} function selChild() {{ return null; }} function toast(m) {{ lastToast = m; }} function commit() {{}}
function uid() {{ return 'id'; }}
{funcs}
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = {{}};
out.de = inp.nums.map(n => [de(n, 0), de(n, 1), de(n, 2)]);
out.num = inp.strs.map(s => {{ const v = num(s, null); return v; }});
out.parse = inp.strs.map(s => parseScale(s));
out.fmt = inp.vals.map(v => fmtScale(v));
PG = inp.page;
out.labels = PG.objs.map(o => o.type === 'item' ? [labelText(o), labelPos(o)] : null);
out.caption = captionText(PG);
const I0 = si(PG);
out.si = {{ uniform: I0.uniform, R: I0.R, byId: I0.byId, all: I0.all.map(o => o.id),
  cells: I0.cells.map(c => [c.x0, c.x1, c.y0, c.y1, c.scale, c.items.map(o => o.id)]) }};
out.cols = PG.sectors.map(s => cols(s).map(c => [c.x0, c.x1, c.split ? c.split.id : null, c.heading, c.title]));
out.phrases = I0.cells.map(c => scalePhrase(c.items, c.scale));
out.layerNames = PG.objs.map(o => layerName(o)).concat(PG.objs.filter(o => o.type === 'item').map(o => o.ch.map(c => layerName(c))));
{{ const keep = PG; PG = JSON.parse(JSON.stringify(PG)); const v = PG.sectors[1].v;
   setSplitX(PG, 1, v[0], 40, true); setSplitX(PG, 1, v[1], 500, true); setSplitX(PG, 1, v[0], -9, false);
   out.afterSplit = JSON.parse(JSON.stringify(PG)); PG = keep; SI = null; }}
{{ const a = [1, 2, 3, 4, 5]; const r = []; moveIn(a, 3, 'front'); r.push(a.slice()); moveIn(a, 3, 'back'); r.push(a.slice());
   moveIn(a, 1, 1); r.push(a.slice()); moveIn(a, 5, -1); r.push(a.slice()); moveIn(a, 4, 9); r.push(a.slice()); out.moveIn = r; }}
out.layout = layout(PG).map(l => [l.y0, l.y1]);
setSectorHeight(PG, 0, 77.3, true); out.afterSet = JSON.parse(JSON.stringify(PG));
swapSectors(PG, 1); out.afterSwap = JSON.parse(JSON.stringify(PG));
setItemScale(PG.objs[0], '1:2,5'); out.afterScale = JSON.parse(JSON.stringify(PG.objs[0]));
restateScale(PG.objs[1], '1:5'); PG.objs[2].dia = 23.456; restateScale(PG.objs[2], '2:3');
out.afterRestate = JSON.parse(JSON.stringify([PG.objs[1], PG.objs[2]]));
out.vessels = inp.vessels.map(it => {{ buildVessel(it); return [it, lastToast]; }});
process.stdout.write(JSON.stringify(out));
"""
    rng = __import__('random').Random(7)
    st = M.AppState()
    pg = st.page()
    pg['sectors'] = [{'id': 'a', 'heading': 'FS 1', 'title': 'x', 'h': 50},
                     {'id': 'b', 'heading': '', 'title': 'y', 'h': 70,
                      'v': [{'id': 'v2', 'x': 120, 'heading': 'FS 3', 'title': 'Profil 9'}, {'id': 'v1', 'x': 60, 'heading': '', 'title': 'Sp. 2'}]},
                     {'id': 'c', 'heading': '', 'title': 'z', 'h': 40, 'scale': '1:2'}, {'id': 'd', 'heading': '', 'title': 'w', 'h': 40}]
    for k in range(8):
        pts = [(rng.uniform(-20, 20), rng.uniform(-20, 40)) for _ in range(4)]
        it = make_item(st, rng.uniform(20, 180), rng.uniform(30, 250), pts, scale=rng.choice(M.SCALES), no=str(500 + k),
                       showScale=rng.choice(['auto', 'always', 'never']), approx=rng.random() < 0.3)
        if k % 3 == 0:
            it['ch'][0]['pts'][1].update(ix=-3, iy=2, ox=3, oy=-2)
            it['label'] = {'dx': 1.5, 'dy': -0.7}
    pg['objs'].append({'id': 't', 'type': 'text', 'x': 30, 'y': 150, 'text': 'T', 'size': 7})
    vessels = []
    for k, (dia, uns, right) in enumerate([(26, False, False), (14.5, True, False), (31, False, True), (8, True, True)]):
        pts = [G.pt(0, 0), G.pt(-4, 10), G.pt(-6, 25), G.pt(2, 38)]
        pts[1].update(ix=1, iy=-4, ox=-1, oy=4)
        pts[2].update(ix=0, iy=-5, ox=0, oy=5)
        if right:
            for p in pts:
                p['x'] = -p['x']; p['ix'] = -p['ix']; p['ox'] = -p['ox']  # noqa: E702
        ch = [{'id': 'p', 't': 'path', 'pts': pts, 'closed': k == 3, 'stroke': '#1a1a1a', 'width': 0.5, 'fill': 'none', 'dash': 'solid'},
              {'id': 'q', 't': 'path', 'pts': [G.pt(0, 0), G.pt(3, 1)], 'closed': False, 'stroke': '#1a1a1a', 'width': 0.5, 'fill': 'none', 'dash': 'solid'}]
        vessels.append({'id': 'v', 'type': 'item', 'x': 50, 'y': 50, 'scale': ['1:3', '1:2', '2:3', '1:1'][k], 'no': '', 'showScale': 'auto',
                        'dia': dia, 'diaUnsure': uns, 'profRight': right, 'ch': ch})
    inp = {'nums': [0, 1.25, 2.5, -2.5, 12.345, 1 / 3, 254.0000001, 0.005, 99.95, 1e-7],
           'strs': ['1:3', '1:2,5', ' 3 : 4 ', '', 'abc', '2,5', '1,2,3', '26 cm', '.5', '0:1', '1.2.3:4', '-3'],
           'vals': [1 / 3, 0.4, 0.75, 2.5, 1 / 2.54, 0.123, 7, 1 / 6, 1 / 20.0001],
           'page': pg, 'vessels': vessels}
    tmp = tempfile.mkdtemp()
    try:
        with open(os.path.join(tmp, 'in.json'), 'w', encoding='utf8') as f:
            json.dump(inp, f)
        with open(os.path.join(tmp, 'run.js'), 'w', encoding='utf8') as f:
            f.write(script)
        res = subprocess.run([node, os.path.join(tmp, 'run.js'), os.path.join(tmp, 'in.json')], capture_output=True, text=True, encoding='utf8')
        assert res.returncode == 0, res.stderr
        js = json.loads(res.stdout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    def same(a, b, path='$'):
        if isinstance(a, dict):
            assert set(a) == set(b), (path, sorted(a), sorted(b))
            for k in a:
                same(a[k], b[k], path + '.' + k)
        elif isinstance(a, list):
            assert len(a) == len(b), (path, len(a), len(b))
            for i, (x, y) in enumerate(zip(a, b)):
                same(x, y, f'{path}[{i}]')
        elif isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(b, (int, float)) and not isinstance(b, bool):
            assert abs(a - b) <= 1e-9 * max(1, abs(a)), (path, a, b)
        else:
            assert a == b, (path, a, b)

    same([[M.de(n, 0), M.de(n, 1), M.de(n, 2)] for n in inp['nums']], js['de'])
    same([M.num(s, None) for s in inp['strs']], js['num'])
    same([M.parse_scale(s) for s in inp['strs']], js['parse'])
    same([M.fmt_scale(v) for v in inp['vals']], js['fmt'])
    pg2 = json.loads(json.dumps(pg))
    same([[M.label_text(pg2, o), M.label_pos(o)] if o['type'] == 'item' else None for o in pg2['objs']], js['labels'])
    assert M.caption_text(pg2) == js['caption']
    i0 = M.si(pg2)
    same({'uniform': i0['uniform'], 'R': i0['R'], 'byId': i0['byId'], 'all': [o['id'] for o in i0['all']],
          'cells': [[c['x0'], c['x1'], c['y0'], c['y1'], c['scale'], [o['id'] for o in c['items']]] for c in i0['cells']]}, js['si'])
    same([[[c['x0'], c['x1'], c['split']['id'] if c['split'] else None, c['heading'], c['title']] for c in M.cols(s)]
          for s in pg2['sectors']], js['cols'])
    same([M.scale_phrase(c['items'], c['scale']) for c in i0['cells']], js['phrases'])
    same([M.layer_name(o) for o in pg2['objs']] + [[M.layer_name(c) for c in o['ch']] for o in pg2['objs'] if o['type'] == 'item'],
         js['layerNames'])
    pg3 = json.loads(json.dumps(pg2))
    v = pg3['sectors'][1]['v']
    M.set_split_x(pg3, 1, v[0], 40, True)
    M.set_split_x(pg3, 1, v[1], 500, True)
    M.set_split_x(pg3, 1, v[0], -9, False)
    same(pg3, js['afterSplit'])
    mv = []
    a = [1, 2, 3, 4, 5]
    for el, how in ((3, 'front'), (3, 'back'), (1, 1), (5, -1), (4, 9)):
        M.move_in(a, next(x for x in a if x == el), how)
        mv.append(list(a))
    same(mv, js['moveIn'])
    same([[l['y0'], l['y1']] for l in M.layout(pg2)], js['layout'])
    M.set_sector_height(pg2, 0, 77.3, True)
    same(pg2, js['afterSet'])
    M.swap_sectors(pg2, 1)
    same(pg2, js['afterSwap'])
    M.set_item_scale(pg2['objs'][0], '1:2,5')
    same(pg2['objs'][0], js['afterScale'])
    M.restate_scale(pg2['objs'][1], '1:5')
    pg2['objs'][2]['dia'] = 23.456
    M.restate_scale(pg2['objs'][2], '2:3')
    same([pg2['objs'][1], pg2['objs'][2]], js['afterRestate'])
    for v, (jv, jmsg) in zip(vessels, js['vessels']):
        vs = M.AppState()
        vs.page()['objs'].append(v)
        msg = M.build_vessel(vs, v)
        for c in v['ch']:
            c['id'] = 'id' if c.get('gen') else c['id']
        same(v, jv)
        assert msg == jmsg, (msg, jmsg)
    print(f'js parity ok ({len(JS_FUNCS)} functions from app.js, {len(vessels)} vessels)')


if __name__ == '__main__':
    test_js_parity()
    test_helpers()
    test_layout_sectors()
    test_labels_caption()
    test_history()
    test_vessel()
    test_commands()
    test_fill()
    test_project()
    print('test_model: OK')
