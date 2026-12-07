"""Tests für Hauptfenster und Seitenleiste:  python native/tests/test_window.py
Kein app.exec(), keine modalen Dialoge. Bildschirmfotos landen im Scratch-Ordner."""
import json
import os
import tempfile
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
app = QApplication.instance() or QApplication(sys.argv)
app.setOrganizationName('PotteryDrawerTest')
app.setApplicationName('PotteryDrawerTest')

from scherben import imaging as I, model as M, render as R  # noqa: E402
from scherben import mainwindow as W  # noqa: E402
from scherben.panel import Panel  # noqa: E402

SCRATCH = os.path.join(tempfile.gettempdir(), 'potterydrawer_test')
OUT = os.path.join(SCRATCH, 'window')
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT, exist_ok=True)
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from samplepath import SCANBASE  # noqa: E402
PNG = SCANBASE + r'\1\kak_42,7_dm26_83g.png'
AUTOSAVE = os.path.join(OUT, 'autosave', 'autosave.scherben.json')

from scherben.canvas import Canvas  # noqa: E402

REAL_CANVAS = True


def pump(n=4):
    for _ in range(n):
        app.processEvents()


def P(x, y):
    return {'x': x, 'y': y, 'ix': 0, 'iy': 0, 'ox': 0, 'oy': 0}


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


def add_profile(st, at=(60, 150)):
    """Fund mit einem Profil (offene Linie) direkt ins Modell."""
    it = {'id': M.uid(), 'type': 'item', 'x': at[0], 'y': at[1], 'scale': st.page()['scale'], 'no': '', 'showScale': 'auto',
          'ch': [{'id': M.uid(), 't': 'path', 'pts': [P(0, 0), P(6, 20), P(2, 60), P(14, 90)], 'closed': False,
                  'stroke': M.INK, 'width': 0.5, 'fill': 'none', 'dash': 'solid'}]}
    st.page()['objs'].append(it)
    return it


# ---------------------------------------------------------------- Fenster anlegen
def test_window_basics():
    w = W.MainWindow(autosave_path=AUTOSAVE, canvas_factory=Canvas)
    w.show()
    w.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    pump(6)
    assert (w.width(), w.height()) == (1500, 950) or w.isMaximized(), (w.width(), w.height())
    assert isinstance(w.panel, Panel) and w.panel.width() == 300
    titles = [a.text() for a in w.menuBar().actions()]
    assert titles == ['Datei', 'Bearbeiten', 'Fund', 'Ansicht', 'Hilfe'], titles
    datei = [a.text().split('\t')[0] for a in w.menuBar().actions()[0].menu().actions() if not a.isSeparator()]
    assert datei[:11] == ['Neues Projekt', 'Projekt öffnen…', 'Projekt speichern', 'Speichern unter…', 'Vorzeichnung importieren…',
                          'Foto importieren…', 'DXF/DWG importieren…', 'Exportieren als SVG…', 'Exportieren als PNG…',
                          'Exportieren als JPG…', 'Exportieren als DXF (CAD)…'], datei
    assert w.act_open.shortcut().toString() == 'Ctrl+O' and w.act_save.shortcut().toString() == 'Ctrl+S'
    assert [k.toString() for k in w.act_redo.shortcuts()] == ['Ctrl+Y', 'Ctrl+Shift+Z']
    assert w.act_help.shortcut().toString() == 'F1' and w.act_fit.shortcut().toString() == 'Ctrl+0'
    assert list(w.tool_buttons) == M.TOOLS and w.tool_buttons['select'].isChecked()
    assert w.tool_buttons['pen'].toolTip() == M.TOOL_TITLES['pen']
    assert not w.tool_buttons['pen'].icon().isNull()
    assert [b.text() for b in w.tab_buttons] == ['Tafel 1'] and w.btn_add_page.text() == '＋'
    assert not w.btn_undo.isEnabled() and not w.btn_redo.isEnabled()
    assert not w.is_modified() and w.windowTitle().startswith('Unbenannt')
    # Werkzeugwechsel über die Leiste
    w.tool_buttons['rect'].click()
    pump()
    assert w.state.tool == 'rect' and w.canvas.tool() == 'rect' and w.tool_buttons['rect'].isChecked()
    w.set_tool('select')
    pump()
    assert w.tool_buttons['select'].isChecked()
    # Meldung
    w.show_toast('Hallo Scherbe', 500)
    assert w.last_toast == 'Hallo Scherbe' and w._toast.isVisible()
    # Export-/Hilfe-Dialog lassen sich ohne exec() aufbauen
    d = W.ExportDialog('png', w)
    assert d.values() == {'fmt': 'png', 'dpi': 300, 'vorlagen': False, 'bg': True, 'all_pages': False}
    d.deleteLater()
    return w


# ---------------------------------------------------------------- Import der echten Vorzeichnung
def test_import(w):
    st = w.state
    if os.path.exists(PNG):
        items = w.import_paths([PNG], 'vorlage')
        pump()
        assert len(items) == 1
        it = items[0]
        img = it['ch'][0]
        assert abs(img['w'] - 131) < 0.6, img['w']
        assert it.get('dia') == 26, it.get('dia')
        assert img['role'] == 'vorlage' and it['scale'] == '1:3'
        assert 'Originalgröße 131 ×' in w.last_toast and 'M. 1:3' in w.last_toast, w.last_toast
        real = True
    else:
        print('Hinweis: Beispielscan nicht gefunden – Ersatzbild (600 dpi) wird benutzt.')
        from PIL import Image
        tmp = os.path.join(OUT, 'ersatz_dm26.png')
        Image.new('L', (3094, 1000), 230).save(tmp, dpi=(600, 600))
        items = w.import_paths([tmp], 'vorlage')
        it = items[0]
        assert abs(it['ch'][0]['w'] - 131) < 0.6 and it.get('dia') == 26
        real = False
    assert st.sel['ids'] == [it['id']] and st.tool == 'pen' and st.show_vorlagen
    assert w.tool_buttons['pen'].isChecked()
    assert w.is_modified() and w.btn_undo.isEnabled()
    # Vorzeichnung ohne dpi: dpi_override bestimmt die Größe; Foto ohne dpi: 55 mm auf dem Papier
    from PIL import Image
    nodpi = os.path.join(OUT, 'ohne_dpi.png')
    Image.new('RGB', (1200, 600), (200, 190, 180)).save(nodpi)
    a = w.import_paths([nodpi], 'vorlage', dpi_override=600)[0]
    assert abs(a['ch'][0]['w'] - 1200 / 600 * 25.4) < 1e-6
    asked = []
    b = w.import_paths([nodpi], 'vorlage', ask_dpi=lambda name: asked.append(name) or 150)[0]
    assert asked == ['ohne_dpi.png'] and abs(b['ch'][0]['w'] - 1200 / 150 * 25.4) < 1e-6
    f = w.import_paths([nodpi], 'foto')[0]
    assert f.get('approx') is True and abs(f['ch'][0]['w'] * M.isc(f) - 55) < 1e-6 and st.tool == 'select'
    assert 'Kalibrieren' in w.last_toast
    bad = os.path.join(OUT, 'kein_bild.png')
    with open(bad, 'w') as fh:
        fh.write('nix')
    n = len(st.page()['objs'])
    assert w.import_paths([bad], 'foto') == [] and len(st.page()['objs']) == n and w.last_toast.startswith('„kein_bild.png“')
    # die drei Zusatzbilder wieder entfernen, der Scan bleibt
    for o in (a, b, f):
        st.page()['objs'].remove(o)
    st.select([it['id']])
    w.canvas.commit()
    pump()
    return it, real


# ---------------------------------------------------------------- Seitenleiste: Fund
def test_panel_item(w, it):
    st, p = w.state, w.panel
    p.refresh(True)
    assert {'no', 'scale', 'show_scale', 'dia', 'vessel', 'size_hint'} <= set(p.fields), sorted(p.fields)
    assert p.fields['dia'].text() == '26'
    assert 'Originalgröße 131 ×' in p.fields['size_hint'].text()
    assert len(p.image_rows) == 1 and p.image_rows[0]['role'].currentData() == 'vorlage'
    # Fundnummer: Tippen wirkt sofort, Verlaufseintrag erst am Ende, Leiste bleibt stehen
    no = p.fields['no']
    h0 = len(st.history)
    no.setText('51')
    assert it['no'] == '51' and len(st.history) == h0
    no.setText('510')
    no.editingFinished.emit()
    pump()
    assert it['no'] == '510' and len(st.history) == h0 + 1
    assert p.fields['no'] is no, 'Leiste wurde beim Tippen neu aufgebaut'
    assert M.label_text(st, it) == '510'
    # Maßstab über die Auswahlliste (Sektor fest auf 1:3, damit die Abweichung angezeigt wird – Maßstab je Sektor)
    st.page()['sectors'][0]['scale'] = '1:3'
    cx0 = (M.item_bbox(it, True)['x0'] + M.item_bbox(it, True)['x1']) / 2
    combo_pick(p.fields['scale'], '2:3')
    assert it['scale'] == '2:3'
    assert abs((M.item_bbox(it, True)['x0'] + M.item_bbox(it, True)['x1']) / 2 - cx0) < 1e-6
    assert M.label_text(st, it) == '510 (M. 2:3)', M.label_text(st, it)
    assert p.fields['no'] is not no and p.fields['scale'].currentData() == '2:3'
    assert 'auf der Tafel 87,' in p.fields['size_hint'].text(), p.fields['size_hint'].text()
    # Eigener Maßstab über die (ersetzte) Rückfrage
    p.prompt_text = lambda *a: '1:2,5'
    combo_pick(p.fields['scale'], '?')
    assert it['scale'] == '1:2,5' and M.label_text(st, it) == '510 (M. 1:2,5)'
    assert p.fields['scale'].currentData() == '1:2,5'
    p.prompt_text = lambda *a: None                      # abgebrochen -> unverändert
    combo_pick(p.fields['scale'], '?')
    assert it['scale'] == '1:2,5'
    combo_pick(p.fields['show_scale'], 'never')
    assert M.label_text(st, it) == '510'
    combo_pick(p.fields['show_scale'], 'auto')
    combo_pick(p.fields['scale'], '1:3')
    assert it['scale'] == '1:3' and M.label_text(st, it) == '510'
    del st.page()['sectors'][0]['scale']
    # Durchmesser mit Dezimalkomma, Bildbreite, Deckkraft, Drehung
    p.fields['dia'].setText('26,5')
    assert it['dia'] == 26.5
    type_into(p.fields['dia'], '26')
    img = it['ch'][0]
    row = p.image_rows[0]
    w0, c0 = img['w'], img['x'] + img['w'] / 2
    type_into(row['width'], '140,5')
    assert abs(img['w'] - 140.5) < 1e-9 and abs(img['x'] + img['w'] / 2 - c0) < 1e-9
    type_into(row['width'], M.de(w0, 3))
    row['opacity'].setValue(10)
    pump()
    assert img['opacity'] == 0.5
    row['rot'].setValue(12.5)
    assert img['rot'] == 12.5
    row['rot'].setValue(0)
    row['opacity'].setValue(20)
    # Undo/Redo über das Fenster
    w.canvas.commit()
    n = it['no']
    p.fields['no'].setText('77')
    p.fields['no'].editingFinished.emit()
    pump()
    w.cmd_undo()
    pump()
    assert st.sel_item()['no'] == n and w.btn_redo.isEnabled()
    w.cmd_redo()
    pump()
    assert st.sel_item()['no'] == '77'
    w.cmd_undo()
    pump()
    return st.sel_item()


def test_panel_style_text_vessel(w):
    st, p = w.state, w.panel
    prof = add_profile(st)
    st.select([prof['id']])
    w.canvas.commit()
    pump()
    assert 'dia' in p.fields and p.fields['dia'].text() == ''
    path = prof['ch'][0]
    # Linienstärke: Zahlenfeld (pt) und Chips wirken auf die ausgewählte Linie
    p.fields['width'].setValue(0.35)
    assert st.style['width'] == 0.35 and path['width'] == 0.35
    assert [b.isChecked() for b in p.fields['width_chips']] == [False, True, False, False, False, False]
    p.fields['width_chips'][3].click()
    pump()
    assert path['width'] == 0.75 and p.fields['width'].value() == 0.75
    assert p.fields['width'].text() == '0,75'
    p.fields['stroke_swatches'][3].click()
    pump()
    assert path['stroke'] == '#c0392b' and p.fields['stroke_swatches'][3].selected
    p.fields['fill_swatches'][2].click()                 # offene Linie: Füllung bleibt none
    pump()
    assert st.style['fill'] == '#8c8c8c' and path['fill'] == 'none'
    combo_pick(p.fields['dash'], 'dashed')
    assert path['dash'] == 'dashed'
    p.set_style_value('stroke', M.INK)
    p.set_style_value('fill', 'none')
    p.set_style_value('dash', 'solid')
    p.set_style_value('width', 0.5)
    p.fields['smooth'].setValue(30)
    assert st.smooth == 3.0
    # Gefäß ergänzen: erst Fehlermeldung, dann mit Durchmesser
    pump()
    p.fields['vessel'].click()
    pump()
    assert w.last_toast == 'Bitte zuerst den Randdurchmesser (cm) eintragen.', w.last_toast
    type_into(p.fields['dia'], '18')
    p.fields['vessel'].click()
    pump()
    assert w.last_toast.startswith('Gefäß ergänzt (Ø 18 cm)'), w.last_toast
    gen = [c for c in prof['ch'] if c.get('gen')]
    assert len(gen) == 3, len(gen)
    assert abs(gen[1]['pts'][0]['x'] - 90) < 1e-6          # Achse bei top.x + dia*5
    # Spiegeln über das Menü
    xs = [q['x'] for q in path['pts']]
    w.act_flip.trigger()
    pump()
    assert [q['x'] for q in path['pts']] != xs
    w.act_flip.trigger()
    pump()
    # Pfad-Knöpfe bei Direktauswahl
    st.sel['child'] = {'item': prof['id'], 'id': path['id']}
    w.set_tool('direct')
    pump()
    assert 'path_buttons' in p.fields and p.fields['path_buttons'][0].text() == 'Schließen'
    p.fields['path_buttons'][0].click()
    pump()
    assert path['closed'] is True and p.fields['path_buttons'][0].text() == 'Öffnen'
    p.fields['path_buttons'][1].click()
    pump()
    assert any(q['ox'] or q['oy'] for q in path['pts'])
    p.fields['path_buttons'][2].click()
    pump()
    assert all(not (q['ix'] or q['iy'] or q['ox'] or q['oy']) for q in path['pts'])
    p.fields['path_buttons'][0].click()
    pump()
    w.set_tool('select')
    # Text
    t = M.new_text(st, {'x': 120, 'y': 200})
    w.canvas.refresh()
    pump()
    assert 'text' in p.fields
    p.fields['text'].setPlainText('Grab 12\nNordprofil')
    assert t['text'] == 'Grab 12\nNordprofil'
    p.fields['text_size'].setValue(9.5)
    combo_pick(p.fields['text_align'], 'middle')
    combo_pick(p.fields['text_font'], M.FONTS[6][1])
    p.fields['text_bold'].setChecked(True)
    p.fields['text_italic'].setChecked(True)
    pump()
    assert (t['size'], t['align'], t['font'], t['bold'], t['italic']) == (9.5, 'middle', M.FONTS[6][1], True, True)
    combo_pick(p.fields['text_font'], '')
    assert t['font'] is None
    p.focus_text()
    # Mehrfachauswahl
    w.cmd_select_all()
    pump()
    assert 'multi_scale' in p.fields and len(st.sel['ids']) == len(st.page()['objs']) >= 3
    w.canvas.commit()
    return prof, t


# ---------------------------------------------------------------- Seitenleiste: Tafel und Sektoren
def test_panel_page_sectors(w, scan, prof):
    st, p = w.state, w.panel
    pg = st.page()
    st.select([])
    w.canvas.refresh()
    pump()
    p.refresh(True)
    assert not any(k in p.fields for k in ('no', 'text', 'multi_scale'))
    # Tafel
    p.fields['page_number'].setValue(7)
    pump()
    assert pg['number'] == 7 and w.tab_buttons[0].text() == 'Tafel 7'
    type_into(p.fields['page_title'], 'FS 9')
    assert pg['title'] == 'FS 9' and M.caption_text(pg).startswith('FS 9.')
    assert p.fields['caption'].isEnabled() is False
    p.fields['caption_auto'].setChecked(False)
    pump()
    assert pg['captionAuto'] is False and pg['caption'] == 'FS 9. Funde M. 1:3.' and p.fields['caption'].isEnabled()
    p.fields['caption'].setPlainText('Eigene Unterschrift')
    assert M.caption_text(pg) == 'Eigene Unterschrift'
    p.fields['caption_auto'].setChecked(True)
    pump()
    p.fields['show_frame'].setChecked(False)
    assert pg['showFrame'] is False
    p.fields['show_frame'].setChecked(True)
    # Standard-Maßstab: Funde auf dem alten Standard folgen, außer mit Foto
    foto = add_profile(st, (150, 200))
    foto['ch'].append({'id': M.uid(), 't': 'img', 'asset': 'fehlt', 'x': 0, 'y': 0, 'w': 30, 'h': 20, 'rot': 0, 'opacity': 1,
                       'role': 'foto', 'name': 'f.jpg'})
    w.canvas.commit()
    combo_pick(p.fields['page_scale'], '1:2')
    assert pg['scale'] == '1:2' and scan['scale'] == '1:2' and prof['scale'] == '1:2' and foto['scale'] == '1:3'
    assert M.caption_text(pg) == 'FS 9. Funde soweit nicht anders angegeben M. 1:2.', M.caption_text(pg)
    assert M.label_text(st, foto) == ' (M. 1:3)'.strip() or '(M. 1:3)' in M.label_text(st, foto)
    combo_pick(p.fields['page_scale'], '1:3')
    assert scan['scale'] == '1:3' and prof['scale'] == '1:3'
    st.page()['objs'].remove(foto)
    w.canvas.commit()
    combo_pick(p.fields['doc_font'], M.FONTS[3][1])
    assert st.doc['font'] == M.FONTS[3][1]
    p.set_doc_font(M.set_doc_font_custom('Frutiger'))
    pump()
    assert st.doc['font'] == "'Frutiger', sans-serif" and p.fields['doc_font'].currentData() == st.doc['font']
    combo_pick(p.fields['doc_font'], M.FONTS[0][1])

    # Sektoren: anlegen (Scan liegt oben, Profil unten)
    scan['y'] -= 60
    w.canvas.commit()
    pump()
    assert len(p.sector_rows) == 1 and not p.sector_rows[0]['height'].isEnabled()
    assert not p.sector_rows[0]['remove'].isEnabled()
    p.fields['sector_add'].click()
    pump()
    assert len(pg['sectors']) == 2 and len(p.sector_rows) == 2
    assert pg['sectors'][0]['h'] == 119.5 and p.sector_rows[0]['height'].text() == '119,5'
    type_into(p.sector_rows[1]['heading'], 'FS 2')
    type_into(p.sector_rows[1]['title'], 'Profil 2, Nr. 7')
    assert (pg['sectors'][1]['heading'], pg['sectors'][1]['title']) == ('FS 2', 'Profil 2, Nr. 7')
    # Höhe ändern: Funde darunter wandern mit
    y_scan, y_prof = scan['y'], prof['y']
    a_scan, a_prof = M.anchor_y(scan), M.anchor_y(prof)
    L = M.layout(pg)
    assert a_scan < L[0]['y1'] <= a_prof, (a_scan, a_prof, L[0]['y1'])
    type_into(p.sector_rows[0]['height'], '100,5')
    assert pg['sectors'][0]['h'] == 100.5 and scan['y'] == y_scan and abs(prof['y'] - (y_prof - 19)) < 1e-9
    assert p.sector_rows[0]['height'].text() == '100,5'
    # Reihenfolge tauschen: Inhalt wandert mit
    L = M.layout(pg)
    hA, hB = L[0]['y1'] - L[0]['y0'], L[1]['y1'] - L[1]['y0']
    y_scan, y_prof = scan['y'], prof['y']
    assert p.sector_rows[0]['down'].isEnabled() and not p.sector_rows[0]['up'].isEnabled()
    assert p.sector_rows[1]['up'].isEnabled() and not p.sector_rows[1]['down'].isEnabled()
    p.sector_rows[0]['down'].click()
    pump()
    assert [s['heading'] for s in pg['sectors']] == ['FS 2', 'FS 1']
    assert abs(scan['y'] - (y_scan + hB)) < 1e-9 and abs(prof['y'] - (y_prof - hA)) < 1e-9
    assert p.sector_rows[0]['heading'].text() == 'FS 2'
    p.sector_rows[1]['up'].click()
    pump()
    assert [s['heading'] for s in pg['sectors']] == ['FS 1', 'FS 2']
    assert abs(scan['y'] - y_scan) < 1e-9 and abs(prof['y'] - y_prof) < 1e-9
    # dritter Sektor, mittleren entfernen (Inhalt bleibt)
    p.fields['sector_add'].click()
    pump()
    assert len(p.sector_rows) == 3
    type_into(p.sector_rows[2]['heading'], 'FS 3')
    n_objs = len(pg['objs'])
    p.sector_rows[1]['remove'].click()
    pump()
    assert [s['heading'] for s in pg['sectors']] == ['FS 1', 'FS 3'] and len(pg['objs']) == n_objs
    assert len(p.sector_rows) == 2
    # kein Platz mehr -> Meldung
    for _ in range(12):
        if not p.add_sector():
            break
        pump()
    assert w.last_toast == 'Kein Platz mehr – erst einen Sektor verkleinern.', w.last_toast
    while len(pg['sectors']) > 2:
        assert p.remove_sector(len(pg['sectors']) - 1)
    pump()
    assert len(p.sector_rows) == 2

    # Tafeln: neu, wechseln, duplizieren, löschen
    w.btn_add_page.click()
    pump()
    assert len(st.doc['pages']) == 2 and st.pi == 1 and [b.text() for b in w.tab_buttons] == ['Tafel 7', 'Tafel 8']
    assert w.tab_buttons[1].isChecked() and st.page()['title'] == 'FS 9'
    w.tab_buttons[0].click()
    pump()
    assert st.pi == 0 and w.tab_buttons[0].isChecked() and p.fields['page_number'].value() == 7
    p.fields['page_duplicate'].click()
    pump()
    assert len(st.doc['pages']) == 3 and st.pi == 1 and st.page()['number'] == 9
    assert [b.text() for b in w.tab_buttons] == ['Tafel 7', 'Tafel 9', 'Tafel 8']
    assert len(st.page()['objs']) == n_objs and st.page()['objs'][0]['id'] != pg['objs'][0]['id']
    assert p.delete_page(confirm=False)
    pump()
    assert len(st.doc['pages']) == 2 and st.pi == 0 and [b.text() for b in w.tab_buttons] == ['Tafel 7', 'Tafel 8']


# ---------------------------------------------------------------- Export
def test_export(w):
    st = w.state
    w.switch_page(0)
    pump()
    exp = os.path.join(OUT, 'export')
    os.makedirs(exp, exist_ok=True)
    files = w.export_pages('svg', exp, vorlagen=False, bg=True)
    assert files == [os.path.join(exp, 'Tafel_7.svg')] and w.last_toast == 'Tafel 7 exportiert'
    svg = open(files[0], encoding='utf-8').read()
    assert svg.startswith('<?xml') and 'viewBox="0 0 210 297"' in svg and 'id="fund-510"' in svg and '<image' not in svg
    assert 1500 < os.path.getsize(files[0]) < 200000, os.path.getsize(files[0])
    with_v = w.export_pages('svg', os.path.join(exp, 'mit_vorlage.svg'), vorlagen=True)
    assert '<image' in open(with_v[0], encoding='utf-8').read() and os.path.getsize(with_v[0]) > 100000
    png = w.export_pages('png', exp, dpi=300, vorlagen=False, bg=True)[0]
    img = QImage(png)
    assert (img.width(), img.height()) == (2480, 3508), (img.width(), img.height())
    assert abs(img.dotsPerMeterX() - 300 / 0.0254) <= 1 and abs(img.dotsPerMeterY() - 300 / 0.0254) <= 1
    assert 20000 < os.path.getsize(png) < 5_000_000, os.path.getsize(png)
    assert img.pixelColor(5, 5).name() == '#ffffff'
    from PIL import Image
    with Image.open(png) as im:
        assert im.size == (2480, 3508) and abs(im.info['dpi'][0] - 300) < 0.5, im.info.get('dpi')
    jpg = w.export_pages('jpg', exp, dpi=300, vorlagen=True)[0]
    with Image.open(jpg) as im:
        assert im.format == 'JPEG' and im.size == (2480, 3508) and tuple(round(v) for v in im.info['dpi']) == (300, 300)
    assert 50000 < os.path.getsize(jpg) < 8_000_000, os.path.getsize(jpg)
    # transparenter PNG-Hintergrund, 150 dpi, alle Tafeln
    alle = w.export_pages('png', exp + '_alle' if os.makedirs(exp + '_alle', exist_ok=True) is None else exp, dpi=150, bg=False,
                          all_pages=True)
    assert [os.path.basename(f) for f in alle] == ['Tafel_7.png', 'Tafel_8.png'] and w.last_toast == '2 Tafeln exportiert'
    img = QImage(alle[0])
    assert (img.width(), img.height()) == (1240, 1754) and img.pixelColor(5, 5).alpha() == 0
    # Fehler -> Meldung, keine Ausnahme
    assert w.export_pages('png', os.path.join(exp, 'gibt', 'es', 'nicht', 'x.png')) == []
    assert w.last_toast.startswith('Export fehlgeschlagen'), w.last_toast
    return png


# ---------------------------------------------------------------- Projekt speichern / laden
def test_project(w):
    st = w.state
    path = os.path.join(OUT, 'Tafeln.scherben.json')
    assert w.is_modified() and w.isWindowModified()
    assert w.save_to(path) and w.last_toast == 'Gespeichert: Tafeln.scherben.json'
    assert not w.is_modified() and not w.isWindowModified() and w.windowTitle().startswith('Tafeln.scherben.json')
    data = json.load(open(path, encoding='utf-8'))
    assert list(data) == ['app', 'version', 'doc', 'assets'] and data['app'] == 'PotteryDrawer' and data['version'] == 1
    assert len(data['assets']) == 1 and next(iter(data['assets'].values())).startswith('data:image/png;base64,')
    # in einen zweiten Zustand laden und vergleichen
    st2 = M.AppState()
    M.load_project(st2, json.load(open(path, encoding='utf-8')))
    assert st2.doc == st.doc and set(st2.assets) == set(data['assets'])
    assert M.project_dict(st2)['assets'] == data['assets']
    # zweites Fenster: öffnen, Bildgröße wird nachgetragen, Export identisch
    w2 = W.MainWindow(M.AppState(), autosave_path=None, canvas_factory=Canvas)
    assert w2.open_path(path) and w2.last_toast == 'Projekt geöffnet: Tafeln.scherben.json'
    assert w2.state.doc == st.doc and not w2.is_modified() and w2.state.file_path == os.path.abspath(path)
    assert [b.text() for b in w2.tab_buttons] == ['Tafel 7', 'Tafel 8']
    assert R.build_svg(w2.state, vorlagen=True) == R.build_svg(st, vorlagen=True)
    # Änderung -> geändert; Rückgängig -> wieder ungeändert
    w2.state.page()['title'] = 'X'
    w2.canvas.commit()
    assert w2.is_modified()
    w2.cmd_undo()
    assert not w2.is_modified()
    # ungültige Datei
    bad = os.path.join(OUT, 'falsch.json')
    with open(bad, 'w') as fh:
        fh.write('{"foo": 1}')
    assert not w2.open_path(bad) and w2.last_toast == M.NOT_A_PROJECT and w2.state.doc == st.doc
    assert not w2.open_path(os.path.join(OUT, 'fehlt.json'))
    # neues Projekt
    w2.new_project()
    assert len(w2.state.doc['pages']) == 1 and not w2.state.doc['pages'][0]['objs'] and w2.state.file_path is None
    assert not w2.is_modified() and w2.windowTitle().startswith('Unbenannt')
    w2.close()
    pump()
    return path


# ---------------------------------------------------------------- Autosave
def test_autosave(w):
    st = w.state
    assert w.autosave_path == AUTOSAVE
    # Entprellung: nach einer Änderung läuft der 0,8-s-Zeitgeber
    st.page()['title'] = 'FS 10'
    w.canvas.commit()
    pump()
    assert st.dirty and w._autosave_timer.isActive() and w._autosave_timer.interval() == 800
    assert w.autosave_now() and not st.dirty
    assert os.path.exists(AUTOSAVE) and os.path.getsize(AUTOSAVE) < 200000          # Bilder liegen daneben, je einmal
    assets = os.listdir(AUTOSAVE + '.assets')
    assert len(assets) == 1 and os.path.getsize(os.path.join(AUTOSAVE + '.assets', assets[0])) > 100000
    mt = os.path.getmtime(os.path.join(AUTOSAVE + '.assets', assets[0]))
    w.autosave_now()
    assert os.path.getmtime(os.path.join(AUTOSAVE + '.assets', assets[0])) == mt
    data = W.read_autosave(AUTOSAVE)
    assert data['doc'] == st.doc and len(data['assets']) == 1 and data['autosave']['modified'] is True
    # Neustart: Fenster ohne Zustand stellt den gesicherten Stand wieder her
    w3 = W.MainWindow(autosave_path=AUTOSAVE, canvas_factory=Canvas)
    assert w3.state is not st and w3.state.doc == st.doc and w3.state.pi == st.pi
    assert set(w3.state.assets) == set(M.used_assets(st)) and w3.is_modified()
    assert w3.state.file_path == st.file_path and [b.text() for b in w3.tab_buttons] == ['Tafel 7', 'Tafel 8']
    assert R.build_svg(w3.state, vorlagen=True) == R.build_svg(st, vorlagen=True)
    # Schließen mit „Verwerfen“ löscht die Sicherung
    w3.ask_unsaved = lambda: 'cancel'
    w3.show()
    w3.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    pump()
    w3.close()
    pump()
    assert w3.isVisible() and os.path.exists(AUTOSAVE)
    w3.ask_unsaved = lambda: 'discard'
    w3.close()
    pump()
    assert not w3.isVisible() and not os.path.exists(AUTOSAVE) and not os.path.exists(AUTOSAVE + '.assets')
    # ohne Sicherung: frisches Projekt
    w4 = W.MainWindow(autosave_path=AUTOSAVE, canvas_factory=Canvas)
    assert len(w4.state.doc['pages']) == 1 and not w4.state.page()['objs'] and not w4.is_modified()
    w4.close()                                           # ungeändert: keine Rückfrage, Sicherung wird geschrieben
    pump()
    assert os.path.exists(AUTOSAVE)
    W.delete_autosave(AUTOSAVE)
    # kaputte Sicherung wird ignoriert
    os.makedirs(os.path.dirname(AUTOSAVE), exist_ok=True)
    with open(AUTOSAVE, 'w') as fh:
        fh.write('{kaputt')
    assert W.read_autosave(AUTOSAVE) is None
    W.delete_autosave(AUTOSAVE)


# ---------------------------------------------------------------- Bildschirmfotos
def test_screenshots(w, scan):
    st = w.state
    st.page()['title'] = 'FS 9'
    st.select([scan['id']])
    w.set_tool('select')
    w.canvas.commit()
    w.canvas.fit()
    w.show_toast('„kak_42,7_dm26_83g.png“ importiert – Originalgröße 131 × 60 mm, dargestellt M. 1:3', 4000)
    pump(8)
    shots = []
    for name, prep in (('fenster_fund.png', None), ('fenster_leer.png', lambda: (st.select([]), w.canvas.refresh())),
                       ('fenster_text.png', lambda: (st.select([o['id'] for o in st.page()['objs'] if o.get('type') == 'text'][:1]),
                                                     w.canvas.refresh()))):
        if prep:
            prep()
            pump(8)
        f = os.path.join(OUT, name)
        assert w.grab().save(f)
        shots.append(f)
    w.panel.verticalScrollBar().setValue(w.panel.verticalScrollBar().maximum())
    pump(4)
    f = os.path.join(OUT, 'leiste_unten.png')
    assert w.panel.grab().save(f)
    shots.append(f)
    for dlg, name in ((W.ExportDialog('png', w), 'dialog_export.png'), (W.HelpDialog(w), 'dialog_hilfe.png')):
        dlg.setModal(False)
        dlg.show()
        dlg.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
        pump(6)
        f = os.path.join(OUT, name)
        assert dlg.grab().save(f)
        shots.append(f)
        dlg.close()
    m = w.menuBar().actions()[1].menu()
    m.popup(w.mapToGlobal(w.rect().topLeft()))
    pump(6)
    f = os.path.join(OUT, 'menue_bearbeiten.png')
    assert m.grab().save(f)
    shots.append(f)
    m.close()
    return shots


def main():
    w = test_window_basics()
    print('ok  Fenster, Menüs, Werkzeugleiste')
    scan, real = test_import(w)
    print('ok  Import Vorzeichnung (%s): 131 mm breit, Ø 26' % ('echter Scan' if real else 'Ersatzbild'))
    scan = test_panel_item(w, scan)
    print('ok  Seitenleiste Fund: Nummer, Maßstab, Beschriftung, Bildfelder, Undo/Redo')
    prof, _t = test_panel_style_text_vessel(w)
    print('ok  Seitenleiste Stil, Gefäß ergänzen, Pfad, Text, Mehrfachauswahl')
    scan = w.state.obj_by_id(scan['id'])
    prof = w.state.obj_by_id(prof['id'])
    test_panel_page_sectors(w, scan, prof)
    print('ok  Seitenleiste Tafel und Sektoren, Tafel-Reiter')
    test_export(w)
    print('ok  Export SVG/PNG/JPG (PNG 2480x3508 bei 300 dpi)')
    test_project(w)
    print('ok  Projekt speichern/laden, Geändert-Marke')
    test_autosave(w)
    print('ok  Autosave: sichern, wiederherstellen, verwerfen')
    scan = w.state.obj_by_id(scan['id'])
    shots = test_screenshots(w, scan)
    print('ok  Bildschirmfotos: ' + ', '.join(os.path.basename(s) for s in shots))
    w.state.page()['title'] = 'FS 11'                    # ungespeicherte Änderung -> Rückfrage -> Verwerfen
    w.canvas.commit()
    assert w.is_modified()
    w.ask_unsaved = lambda: 'discard'
    w.close()
    pump()
    assert not w.isVisible() and not os.path.exists(AUTOSAVE)
    print('Zeichenfläche: ' + ('echte scherben.canvas.Canvas' if REAL_CANVAS else 'Stub (canvas.py nicht importierbar)'))
    print('ALLE TESTS BESTANDEN')


if __name__ == '__main__':
    main()
