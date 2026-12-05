"""Runde 2: mehrsprachige Oberfläche (8 Sprachen, gemeinsame Tabellen i18n/*.json mit der Browser-Fassung).
python native/tests/test_runde2_sprachen.py
Echte QApplication, kein app.exec(), keine modalen Dialoge. Bildschirmfotos im Scratch-Ordner native_test\\runde2\\sprachen."""
import json
import os
import tempfile
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)

from PySide6.QtCore import QPoint, QSettings, QSize, Qt  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QPushButton  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
app = QApplication.instance() or QApplication(sys.argv)
app.setOrganizationName('PotteryDrawerTest')
app.setApplicationName('PotteryDrawerTest')

from scherben import geom as G, i18n as I18N, model as M, render as R  # noqa: E402
from scherben import mainwindow as W  # noqa: E402
from scherben.flags import flag_icon, flag_pixmap  # noqa: E402
from scherben.panel import Check  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
SCRATCH = os.path.join(tempfile.gettempdir(), 'potterydrawer_test')
OUT = os.path.join(SCRATCH, 'runde2', 'sprachen')
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT, exist_ok=True)
SHOTS = []
CODES = [c for c, _n in I18N.languages()]
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import gen_i18n  # noqa: E402


def pump(n=4):
    for _ in range(n):
        app.processEvents()


def shot(widget, name):
    pump(6)
    path = os.path.join(OUT, name)
    widget.grab().save(path)
    SHOTS.append(path)
    return path


def profile_item(x, y, dia, no, scale='1:3'):
    pts = [G.pt(*q) for q in [(0, 0), (-8, 40), (-12, 80), (-4, 115), (30, 121), (30, 115), (2, 110), (-6, 80), (-2, 40), (6, 1)]]
    pts[1].update(ix=1, iy=-14, ox=-1, oy=14)
    pts[2].update(ix=-1, iy=-14, ox=1, oy=14)
    return {'id': M.uid(), 'type': 'item', 'x': x, 'y': y, 'scale': scale, 'no': no, 'showScale': 'auto', 'dia': dia,
            'ch': [{'id': M.uid(), 't': 'path', 'pts': pts, 'closed': True, 'stroke': '#1a1a1a', 'width': 0.5, 'fill': 'none',
                    'dash': 'solid'}]}


def vessel_state():
    st = M.AppState()
    pg = st.page()
    pg['title'] = 'Grube 12'
    a = profile_item(22, 60, 26, '510')
    pg['objs'].append(a)
    M.build_vessel(st, a)
    b = profile_item(118, 150, 14.5, '511')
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


def close_window(w):
    w._mark_saved()                                     # keine Rückfrage beim Schließen
    w.close()
    w.deleteLater()
    pump()


def reset_lang():
    I18N.set_ui_lang('de')
    QSettings().remove('lang')


# ---------------------------------------------------------------- 1. Schlüssel vollständig (auch über --check)
def test_keys_complete():
    native = gen_i18n.collect_native_keys()
    assert len(native) > 300, len(native)
    for code in CODES:
        if code == 'de':
            continue
        tab = I18N.table(code)
        missing = [k for k in native if not tab.get(k)]
        assert not missing, (code, missing[:5])
    # Platzhalter und Markup stimmen in allen Sprachen
    for code in CODES[1:]:
        for k, v in I18N.table(code).items():
            src = k[6:] if k.startswith('plate:') else k
            assert gen_i18n.placeholders(src) == gen_i18n.placeholders(v), (code, k)
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'gen_i18n.py'), '--check'], capture_output=True, text=True,
                       encoding='utf-8')
    assert r.returncode == 0, r.stdout[-2000:]
    assert 'native Fassung' in r.stdout and 'Alles in Ordnung.' in r.stdout
    # Erkennung: Mehrzeilige Literale, I18N.tp(lang, …), N_ und M.tp werden gefunden
    for k in ('Kein Platz mehr für eine weitere Spalte.', 'plate:FS {n}', 'plate:Profil {p}, Nr. {n}', 'plate:{n} cm', 'Bild hier ablegen',
              'Nichts ausgewählt. „＋ Vorzeichnung“ lädt einen Scan zum Nachzeichnen; jede neue Linie ohne Auswahl beginnt einen neuen Fund.'):
        assert k in native, k
    print('ok keys: %d native keys present in %d languages, --check passes' % (len(native), len(CODES) - 1))


# ---------------------------------------------------------------- 2. t(), Rückfall, Beobachter
def test_i18n_core():
    reset_lang()
    assert I18N.t('Gespeichert: {name}', name='a.json') == 'Gespeichert: a.json'
    assert I18N.t('gibt es nicht {x}', x=1) == 'gibt es nicht 1'
    seen = []

    class Obs:
        def cb(self, code):
            seen.append(('m', code))
    o = Obs()
    I18N.add_listener(o.cb)
    fn = lambda code: seen.append(('f', code))  # noqa: E731
    I18N.add_listener(fn)
    sig = []
    I18N.notifier().languageChanged.connect(sig.append)
    assert I18N.set_ui_lang('fr') and I18N.ui_lang() == 'fr'
    assert I18N.t('Gespeichert: {name}', name='a.json') == 'Enregistré : a.json'
    assert I18N.t('Text, der fehlt') == 'Text, der fehlt'                     # Rückfall Deutsch
    assert QSettings().value('lang') == 'fr' and I18N.saved_lang() == 'fr'
    assert ('m', 'fr') in seen and ('f', 'fr') in seen and sig == ['fr']
    n = len(seen)
    assert I18N.set_ui_lang('fr') and len(seen) == n                          # keine Meldung ohne Wechsel
    assert not I18N.set_ui_lang('xx') and I18N.ui_lang() == 'fr'
    del o                                                                     # gebundene Methoden nur schwach gehalten
    I18N.set_ui_lang('en')
    assert ('m', 'en') not in seen and ('f', 'en') in seen
    I18N.remove_listener(fn)
    I18N.notifier().languageChanged.disconnect(sig.append)
    # Start: gespeicherte Sprache, sonst Systemsprache
    assert I18N.init_ui_lang() == 'en'
    QSettings().remove('lang')
    assert I18N.init_ui_lang() == I18N.system_lang() and I18N.system_lang() in CODES
    # Tafeltexte folgen nur doc.style.lang
    I18N.set_ui_lang('tr')
    d = M.new_doc()
    assert d['style']['lang'] == 'tr' and d['pages'][0]['title'] == I18N.tp('tr', 'FS {n}', {'n': 1})
    reset_lang()
    print('ok t()/fallback/listeners/QSettings/init')


# ---------------------------------------------------------------- 3. Flaggen
def test_flags():
    imgs = {}
    for code in CODES:
        ic = flag_icon(code)
        assert not ic.isNull(), code
        pm = ic.pixmap(QSize(30, 20))
        assert not pm.isNull() and pm.width() >= 30
        im = flag_pixmap(code, 2).toImage().convertToFormat(QImage.Format.Format_ARGB32)
        imgs[code] = bytes(im.constBits())
    assert len(set(imgs.values())) == len(CODES), 'Flaggen nicht unterscheidbar'

    def px(code, x, y):
        return flag_pixmap(code, 1).toImage().pixelColor(x, y).name()
    assert px('de', 15, 3) == '#000000' and px('de', 15, 10) == '#dd0000' and px('de', 15, 16) == '#ffce00'
    assert px('fr', 4, 10) == '#0055a4' and px('it', 4, 10) == '#009246' and px('ro', 15, 10) == '#fcd116'
    assert px('es', 15, 10) == '#f1bf00' and px('tr', 25, 3) == '#e30a17' and px('tr', 6, 10) == '#ffffff'
    assert px('el', 3, 3) == '#0d5eaf' and px('en', 15, 10) in ('#c8102e',)
    # Vorschau aller Flaggen
    big = QImage(8 * 70 + 10, 60, QImage.Format.Format_ARGB32)
    big.fill(Qt.GlobalColor.white)
    p = QPainter(big)
    for i, code in enumerate(CODES):
        p.drawPixmap(10 + i * 70, 10, flag_pixmap(code, 2))
    p.end()
    path = os.path.join(OUT, 'flaggen.png')
    big.save(path)
    SHOTS.append(path)
    print('ok flags (8 distinct icons)')


# ---------------------------------------------------------------- 4. Umschalten im Hauptfenster
def _menu_titles(w):
    return [a.text() for a in w.menuBar().actions() if a.menu()]


def _texts(w):
    p = w.panel
    return {'menus': _menu_titles(w), 'new': w.act_new.text(), 'snap': w.act_snap.text(), 'pen': w.tool_buttons['pen'].toolTip(),
            'snapbtn': (w.btn_snap.text(), w.btn_snap.toolTip()), 'tab': w.tab_buttons[0].text(), 'hint': w._hint.full_text(),
            'restate': p.fields['restate'].text(), 'ptab': p.tab_buttons['props'].text(), 'title': w.windowTitle(),
            'labels': sorted(lb.text() for lb in p.widget().findChildren(QLabel) if lb.text()),
            'export': w.btn_export.text()}


def test_switch_window():
    reset_lang()
    st = vessel_state()
    w = make_window(st)
    a = st.page()['objs'][0]
    st.sel = {'ids': [a['id']], 'child': None, 'anchors': []}
    w.set_tool('select')
    w.panel.refresh(True)
    pump(6)
    M.set_item_scale(a, '1:2')                         # ein Verlaufsschritt mehr
    st.commit()
    w._after(True)
    pump(4)
    doc0 = json.dumps(st.doc, sort_keys=True)
    hist0, hidx0, sel0, tool0 = list(st.history), st.hidx, json.dumps(st.sel), st.tool
    svg0 = R.build_svg(st, st.page())
    de = _texts(w)
    assert de['menus'] == ['Datei', 'Bearbeiten', 'Fund', 'Ansicht', 'Hilfe'] and de['tab'] == 'Tafel 1'
    assert w.btn_lang.text() == 'DE' and not w.btn_lang.icon().isNull()
    assert [a.data() for a in w.lang_menu.actions()] == CODES and all(not a.icon().isNull() for a in w.lang_menu.actions())
    assert [a.text() for a in w.lang_menu.actions()] == [n for _c, n in I18N.languages()]
    about = w.about_dialog()
    about.show()
    about.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    exp = w.export_dialog('png')
    exp.show()
    exp.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    helpd = w.help_dialog()
    helpd.show()
    helpd.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    pump(4)
    seen_titles = set()
    for code in CODES[1:] + ['de']:
        w.set_ui_language(code)
        pump(6)
        T = I18N.t
        x = _texts(w)
        assert x['menus'] == [T(s) for s in ('Datei', 'Bearbeiten', 'Fund||Menü', 'Ansicht', 'Hilfe')], (code, x['menus'])
        assert x['new'] == W.amp(T('Neues Projekt')) and x['snap'] == T('Einrasten ein/aus') + '\tS'
        assert x['pen'] == T(M.TOOL_TITLES['pen']) and x['tab'] == T('Tafel {n}', n=1)
        assert x['snapbtn'] == ('⌖ ' + T('Einrasten'), T(W.N_('Einrasten an Sektormitte, Trennlinie Innen/Außen (Achse) und '
                                                                'Nachbarzeichnungen – S; beim Ziehen Alt halten = frei')))
        assert x['hint'] == T(M.HINTS['select']) and x['restate'] == T('Maßstabsangabe korrigieren …')
        assert x['ptab'] == T('Eigenschaften') and x['export'] == T('Exportieren')
        assert x['title'].startswith(T('Unbenannt'))
        assert w.btn_lang.text() == code.upper() and w.lang_actions[code].isChecked()
        assert about.windowTitle() == T('Über PotteryDrawer / Lizenz') and about.btn_paypal.text() == T(W.PAYPAL_TEXT)
        assert exp.windowTitle() == T('Tafel exportieren') and exp.bg.text() == T('Weißer Hintergrund')
        assert exp.fmt.currentData() == 'png' and exp.fmt.itemText(0) == T('SVG (Vektor)')
        assert helpd.windowTitle() == T('Kurzanleitung & Tastenkürzel') and T('Rückgängig') in helpd.label.text()
        assert QSettings().value('lang') == code
        if code != 'de':
            assert x['menus'] != de['menus'] and x['pen'] != de['pen'] and x['labels'] != de['labels'], code
        seen_titles.add(tuple(x['menus']) + (x['pen'],))
        # Dokument, Auswahl, Werkzeug und Verlauf unverändert, Tafel identisch
        assert json.dumps(st.doc, sort_keys=True) == doc0, code
        assert st.history == hist0 and st.hidx == hidx0 and json.dumps(st.sel) == sel0 and st.tool == tool0, code
        assert R.build_svg(st, st.page()) == svg0, code
        assert w.panel.fields.get('no') is not None and w.panel.fields['no'].text() == '510'
    assert len(seen_titles) == len(CODES)
    # Rückgängig funktioniert nach den Wechseln wie zuvor
    w.cmd_undo()
    pump()
    assert st.page()['objs'][0]['scale'] == '1:3'
    w.cmd_redo()
    pump()
    assert json.dumps(st.doc, sort_keys=True) == doc0
    for d in (about, exp, helpd):
        d.close()
    close_window(w)
    reset_lang()
    print('ok switching through %d languages: menus/tooltips/panel/dialogs change, document + undo history unchanged' % len(CODES))


# ---------------------------------------------------------------- 5. Tafelsprache bleibt beim Wechsel der Oberfläche
def test_plate_lang_independent():
    reset_lang()
    st = vessel_state()
    M.set_style_key(st.doc, 'lang', 'it')
    st.commit()
    w = make_window(st)
    svg_it = R.build_svg(st, st.page())
    for code in ('el', 'tr', 'de'):
        w.set_ui_language(code)
        pump(3)
        assert M.plate_lang(st) == 'it' and R.build_svg(st, st.page()) == svg_it
        assert w.panel.fields['plate_lang'].currentData() == 'it'
    close_window(w)
    reset_lang()
    print('ok plate texts follow doc.style.lang only')


# ---------------------------------------------------------------- 6. Layout: nichts abgeschnitten
def _check_no_clipping(w, code):
    """Beschriftungen der Leiste: Zeilenbeschriftungen umbrechen, Ankreuzfelder passen in ihre Breite oder brechen um."""
    p = w.panel
    bad = []
    for lb in p.widget().findChildren(QLabel):
        if not lb.isVisible() or not lb.text() or lb.wordWrap():
            continue
        if lb.objectName() == 'layerName':          # Ebenenname: passt oder endet mit …
            if lb.fontMetrics().horizontalAdvance(lb.text()) > lb.width() + 1 or (
                    lb.text() != lb.full_text() and not lb.text().endswith('…')):
                bad.append(('layer', lb.text(), lb.full_text(), lb.width()))
            continue
        need = lb.fontMetrics().horizontalAdvance(lb.text())
        if need > lb.width() + 1:
            bad.append(('label', lb.text(), need, lb.width()))
    for cb in p.widget().findChildren(Check):
        if not cb.isVisible():
            continue
        if cb.height() + 1 < cb.heightForWidth(cb.width()):
            bad.append(('check', cb.text(), cb.height(), cb.heightForWidth(cb.width())))
    for b in p.widget().findChildren(QPushButton):
        if b.isVisible() and b.text() and b.fontMetrics().horizontalAdvance(b.text()) > b.width():
            bad.append(('button', b.text(), b.fontMetrics().horizontalAdvance(b.text()), b.width()))
    for b in w.findChild(QPushButton, 'primary').parent().findChildren(QPushButton):
        if b.isVisible() and b.text() and b.fontMetrics().horizontalAdvance(b.text()) > b.width():
            bad.append(('quick', b.text()))
    assert not bad, (code, bad)


def test_layout_and_screenshots():
    reset_lang()
    st = vessel_state()
    w = make_window(st)
    a = st.page()['objs'][0]
    st.sel = {'ids': [a['id']], 'child': None, 'anchors': []}
    w.set_tool('select')
    w.panel.refresh(True)
    pump(8)
    for code in ('el', 'fr', 'tr', 'en', 'de', 'it', 'ro', 'es'):
        w.set_ui_language(code)
        pump(10)
        _check_no_clipping(w, code)
        w.panel.verticalScrollBar().setValue(w.panel.verticalScrollBar().maximum())
        pump(4)
        _check_no_clipping(w, code)
        w.panel.verticalScrollBar().setValue(0)
        pump(4)
        if code in ('el', 'fr', 'tr', 'en'):
            shot(w, 'fenster_%s.png' % code)
            w.panel.verticalScrollBar().setValue(w.panel.verticalScrollBar().maximum() // 2)
            shot(w.panel, 'leiste_mitte_%s.png' % code)
            w.panel.verticalScrollBar().setValue(w.panel.verticalScrollBar().maximum())
            shot(w.panel, 'leiste_unten_%s.png' % code)
            w.panel.verticalScrollBar().setValue(0)
            w.panel.set_tab('layers')
            shot(w.panel, 'ebenen_%s.png' % code)
            w.panel.set_tab('props')
            pump(4)
    # offenes Sprachmenü (eigenes Fenster: in das Fensterbild eingesetzt)
    w.set_ui_language('el')
    pump(6)
    m = w.lang_menu
    pos = w.btn_lang.mapToGlobal(QPoint(0, w.btn_lang.height()))
    m.popup(pos)
    pump(10)
    assert m.isVisible()
    base = w.grab().toImage()
    p = QPainter(base)
    rel = w.mapFromGlobal(m.pos())
    menu_img = m.grab()
    x = min(rel.x(), base.width() - menu_img.width() - 2)
    p.drawPixmap(x, rel.y(), menu_img)
    p.end()
    path = os.path.join(OUT, 'sprachmenue_offen.png')
    base.save(path)
    SHOTS.append(path)
    path2 = os.path.join(OUT, 'sprachmenue.png')
    menu_img.save(path2)
    SHOTS.append(path2)
    for act in m.actions():
        assert m.actionGeometry(act).width() >= m.fontMetrics().horizontalAdvance(act.text()) + 20
    m.hide()
    pump()
    # Dialoge auf Griechisch/Französisch
    for code, dlg_fn, name in (('el', lambda: w.help_dialog(), 'hilfe_el.png'), ('el', lambda: w.about_dialog(), 'ueber_el.png'),
                               ('fr', lambda: w.export_dialog('png'), 'export_fr.png'), ('tr', lambda: w.export_dialog('png'), 'export_tr.png')):
        w.set_ui_language(code)
        d = dlg_fn()
        d.show()
        d.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
        pump(6)
        for c in d.findChildren(Check):
            assert not c.isVisible() or c.height() + 1 >= c.heightForWidth(c.width()), (code, c.text())
        for b in d.findChildren(QPushButton):
            assert not b.isVisible() or b.fontMetrics().horizontalAdvance(b.text()) <= b.width(), (code, b.text())
        shot(d, name)
        d.hide()
    # Menü „Datei“ auf Griechisch
    w.set_ui_language('el')
    pump(4)
    mf = w.menus['Datei']
    mf.popup(w.mapToGlobal(QPoint(60, 30)))
    pump(8)
    path = os.path.join(OUT, 'menue_datei_el.png')
    mf.grab().save(path)
    SHOTS.append(path)
    mf.hide()
    close_window(w)
    reset_lang()
    print('ok layout without clipping (8 languages) + screenshots')


if __name__ == '__main__':
    try:
        test_keys_complete()
        test_i18n_core()
        test_flags()
        test_switch_window()
        test_plate_lang_independent()
        test_layout_and_screenshots()
    finally:
        reset_lang()
    print('Bildschirmfotos:')
    for s in SHOTS:
        print('  ' + s)
    print('test_runde2_sprachen: ALLE TESTS BESTANDEN')
