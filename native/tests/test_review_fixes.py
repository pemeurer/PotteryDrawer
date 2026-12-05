"""Regressionstests zu den Review-Befunden:  python native/tests/test_review_fixes.py
Kein app.exec(), keine modalen Dialoge. Scratch-Dateien im Scratch-Ordner."""
import copy
import io
import json
import os
import tempfile
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
app = QApplication.instance() or QApplication(sys.argv)
app.setOrganizationName('PotteryDrawerTest')
app.setApplicationName('PotteryDrawerTest')

from PIL import Image  # noqa: E402

from scherben import imaging as I, model as M, render as R  # noqa: E402
from scherben import mainwindow as W  # noqa: E402
from scherben.canvas import Canvas, DROP_TEXT  # noqa: E402
from scherben.panel import Combo  # noqa: E402

SCRATCH = os.path.join(tempfile.gettempdir(), 'potterydrawer_test')
OUT = os.path.join(SCRATCH, 'review_fixes')
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT, exist_ok=True)
L, NO = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
NOMOD = Qt.KeyboardModifier.NoModifier
CTRL = Qt.KeyboardModifier.ControlModifier


def pump(n=4):
    for _ in range(n):
        app.processEvents()


def P(x, y):
    return {'x': x, 'y': y, 'ix': 0, 'iy': 0, 'ox': 0, 'oy': 0}


def add_profile(st, at=(60, 150)):
    it = {'id': M.uid(), 'type': 'item', 'x': at[0], 'y': at[1], 'scale': st.page()['scale'], 'no': '', 'showScale': 'auto',
          'ch': [{'id': M.uid(), 't': 'path', 'pts': [P(0, 0), P(6, 20), P(2, 60), P(14, 90)], 'closed': False,
                  'stroke': M.INK, 'width': 0.5, 'fill': 'none', 'dash': 'solid'}]}
    st.page()['objs'].append(it)
    return it


def mouse(cv, typ, p, button, buttons):
    q = cv.to_screen(p)
    QApplication.sendEvent(cv, QMouseEvent(typ, q, QPointF(cv.mapToGlobal(q.toPoint())), button, buttons, NOMOD))


def write_json(name, data):
    path = os.path.join(OUT, name)
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(data, fh)
    return path


def make_window(name='w'):
    ap = os.path.join(OUT, name, 'autosave.scherben.json')
    w = W.MainWindow(None, autosave_path=ap, canvas_factory=Canvas)
    w.ask_unsaved = lambda: 'discard'          # keine modalen Rückfragen im Test
    w.ask = lambda *a, **k: None
    return w, ap


def activate(w):
    w.show()
    w.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    w.raise_()
    w.activateWindow()
    QTest.qWaitForWindowActive(w, 3000)
    pump(6)


# ------------------------------------------------------------ 1: unvollständige Tafel / Autosave
def test_normalize_and_autosave():
    # normalize_doc ergänzt fehlende Schlüssel
    doc = {'pages': [{'number': 1, 'objs': [
        {'id': 'a', 'type': 'item', 'x': 10, 'y': 20, 'no': 12, 'ch': [{'id': 'p', 't': 'path', 'pts': [P(0, 0), P(5, 5)]}, 'junk', {'t': 'img', 'asset': 5}]},
        {'id': 'b', 'type': 'item', 'x': 1, 'y': 2},                     # ohne ch -> weg
        {'id': 'c', 'type': 'text', 'x': 1, 'y': 2, 'text': 42},
        {'id': 'd', 'type': 'bogus', 'x': 1, 'y': 2}, 'x', {'type': 'text', 'x': 'a', 'y': 1}]},
        {'number': 2, 'sectors': [{'h': 'x'}]}]}
    M.normalize_doc(doc)
    p0, p1 = doc['pages']
    assert p0['sectors'] and p0['scale'] == '1:3' and p0['title'] and p0['showFrame'] is True
    assert [o['id'] for o in p0['objs']] == ['a', 'c'], p0['objs']
    it = p0['objs'][0]
    assert it['no'] == '12' and it['scale'] == '1:3' and len(it['ch']) == 1
    assert p0['objs'][1]['text'] == '42'
    assert p1['objs'] == [] and p1['sectors'][0]['h'] == 60 and 'id' in p1['sectors'][0]
    for bad in ({'pages': ['x']}, {'pages': []}, {'pages': 3}):
        try:
            M.normalize_doc(bad)
            raise AssertionError('kein ValueError')
        except ValueError as e:
            assert str(e) == M.NOT_A_PROJECT
    # label_text verträgt Zahlen
    assert M.label_text('1:3', {'no': 12, 'scale': '1:3', 'ch': []}) == '12'

    # Datei ohne 'sectors' öffnen -> wird ergänzt, Zeichnen/Autosave/Neustart funktionieren
    w, ap = make_window('nosect')
    path = write_json('nosect.json', {'doc': {'pages': [{'number': 1, 'objs': [], 'scale': '1:3', 'title': 'x'}]}})
    assert w.open_path(path)
    assert M.layout(w.state.page()) and w.state.page()['sectors']
    w.grab().save(os.path.join(OUT, 'nosect.png'))
    pth = write_json('numno.json', {'doc': {'pages': [{'number': 1, 'objs': [
        {'id': 'q', 'type': 'item', 'x': 50, 'y': 60, 'no': 12, 'scale': '1:3', 'ch': [{'id': 'r', 't': 'path', 'pts': [P(0, 0), P(9, 9)]}]}]}]}})
    assert w.open_path(pth)
    w.grab()
    assert w.autosave_now()
    w.close()
    w2 = W.MainWindow(None, autosave_path=ap, canvas_factory=Canvas)
    w2.ask_unsaved = lambda: 'discard'
    assert w2.state.page()['objs'][0]['no'] == '12'
    w2.close()

    # beschädigte Sicherung (Sektor ohne Zahl lässt sich nicht normalisieren?) -> direkt Kaputtes schreiben
    os.makedirs(os.path.dirname(ap), exist_ok=True)
    with open(ap, 'w', encoding='utf-8') as fh:
        json.dump({'doc': {'pages': [{'number': 1, 'objs': [], 'sectors': [{'id': 's', 'heading': 'a', 'title': 'b', 'h': 60}],
                                      'scale': '1:3', 'title': 'x'}]}}, fh)
    # Panel-Aufbau künstlich scheitern lassen: Autosave wird beiseitegelegt, das Programm startet leer
    orig = W.Panel.__init__
    calls = {'n': 0}

    def boom(self, *a, **k):
        calls['n'] += 1
        orig(self, *a, **k)
        if calls['n'] == 1:
            raise KeyError('sectors')
    W.Panel.__init__ = boom
    try:
        w3 = W.MainWindow(None, autosave_path=ap, canvas_factory=Canvas)
    finally:
        W.Panel.__init__ = orig
    w3.ask_unsaved = lambda: 'discard'
    assert os.path.exists(ap + '.bad') and len(w3.state.doc['pages']) == 1 and not w3.is_modified()
    w3.close()


# ------------------------------------------------------------ 2: atomares Laden
def test_atomic_load():
    w, _ap = make_window('atomic')
    st = w.state
    add_profile(st)
    st.commit()
    good = os.path.join(OUT, 'good.scherben.json')
    assert w.save_to(good)
    before = json.dumps(st.doc, sort_keys=True)
    hist = (list(st.history), st.hidx)
    bad = write_json('bad.json', {'doc': {'pages': [{'number': 1}, 'kein dict']}})
    assert not w.open_path(bad)
    assert w.last_toast == M.NOT_A_PROJECT
    assert json.dumps(st.doc, sort_keys=True) == before and (list(st.history), st.hidx) == hist
    assert st.file_path == os.path.abspath(good)
    # Fehler mitten im Laden (commit) -> alter Zustand + keine neuen Assets
    s2 = M.AppState()
    add_profile(s2)
    s2.commit()
    old_doc, old_h = json.dumps(s2.doc), (list(s2.history), s2.hidx)
    orig = M.AppState.cleanup

    def boom(self):
        raise KeyError('objs')
    M.AppState.cleanup = boom
    try:
        M.load_project(s2, {'doc': M.new_doc(), 'assets': {'zz1': 'data:image/png;base64,AA=='}})
        raise AssertionError('kein ValueError')
    except ValueError as e:
        assert str(e) == M.NOT_A_PROJECT
    finally:
        M.AppState.cleanup = orig
    assert json.dumps(s2.doc) == old_doc and (list(s2.history), s2.hidx) == old_h and 'zz1' not in s2.assets
    # Speichern eines kaputten Dokuments wirft nicht, sondern meldet
    st.doc['pages'][0].pop('objs')
    assert w.save_to(os.path.join(OUT, 'broken.json')) is False
    assert w.last_toast.startswith('Speichern fehlgeschlagen')
    assert w.autosave_now() is False
    st.doc['pages'][0]['objs'] = []
    w.close()


# ------------------------------------------------------------ 3: Rückgängig während Freihand-Ziehen
def test_undo_during_free_drag():
    for how in ('undo', 'backspace', 'redo'):
        st = M.AppState()
        st.commit()
        add_profile(st)
        st.commit()
        if how == 'redo':
            st.undo()
        cv = Canvas(st)
        cv.resize(900, 700)
        cv.fit()
        cv.set_tool('free')
        mouse(cv, QEvent.Type.MouseMove, {'x': 100, 'y': 100}, NO, NO)
        mouse(cv, QEvent.Type.MouseButtonPress, {'x': 100, 'y': 100}, L, L)
        for i in range(5):
            mouse(cv, QEvent.Type.MouseMove, {'x': 100 + i * 3, 'y': 100 + i * 2}, NO, L)
        if how == 'undo':
            cv.undo()
        elif how == 'redo':
            cv.redo()
        else:
            QApplication.sendEvent(cv, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Backspace, NOMOD, ''))
        assert cv.drag is None and st.free is None
        for i in range(5):   # darf keine Ausnahme werfen
            mouse(cv, QEvent.Type.MouseMove, {'x': 120 + i * 3, 'y': 110 + i * 2}, NO, L)
        mouse(cv, QEvent.Type.MouseButtonRelease, {'x': 135, 'y': 120}, L, NO)
        # Schutz in der move-Closure: free von anderer Stelle gelöscht
        mouse(cv, QEvent.Type.MouseButtonPress, {'x': 50, 'y': 50}, L, L)
        st.free = None
        mouse(cv, QEvent.Type.MouseMove, {'x': 60, 'y': 60}, NO, L)
        mouse(cv, QEvent.Type.MouseButtonRelease, {'x': 60, 'y': 60}, L, NO)
        cv.deleteLater()
    pump()


# ------------------------------------------------------------ 4/5: Fokus und Tastenkürzel
def test_focus_and_shortcuts():
    w, _ap = make_window('focus')
    activate(w)
    st = w.state
    it = add_profile(st)
    st.select([it['id']])
    st.commit()
    w._after(True)
    pump(6)
    assert w.panel.focusPolicy() == Qt.FocusPolicy.NoFocus and w._tabs_area.focusPolicy() == Qt.FocusPolicy.NoFocus
    # Klick auf einen Linienstärke-Chip -> Kürzel wirken weiter
    chip = [b for b in w.panel.findChildren(QPushButton) if b.objectName() == 'chip' and b.isVisible()][0]
    QTest.mouseClick(chip, L)
    pump(6)
    assert not isinstance(app.focusWidget(), type(w.panel)), app.focusWidget()
    QTest.keyClick(w, Qt.Key.Key_P)
    pump()
    assert st.tool == 'pen', st.tool
    QTest.keyClick(w, Qt.Key.Key_V)
    pump()
    assert st.tool == 'select'
    # Klick auf leere Fläche der Leiste, dann Entf
    st.select([it['id']])
    w._after(True)
    pump(6)
    body = w.panel.widget()
    QTest.mouseClick(body, L, NOMOD, QPoint(body.width() - 8, 4))
    pump()
    QTest.keyClick(app.focusWidget() or w, Qt.Key.Key_Delete)
    pump(6)
    assert not st.page()['objs'], st.page()['objs']
    # Reiter: neue Tafel + Klick -> Fokus auf der Zeichenfläche
    w.add_page()
    pump(6)
    assert app.focusWidget() is w.canvas
    QTest.mouseClick(w.tab_buttons[0], L)
    pump(6)
    assert st.pi == 0 and app.focusWidget() is w.canvas, (st.pi, app.focusWidget())
    QTest.keyClick(app.focusWidget(), Qt.Key.Key_R)
    pump()
    assert st.tool == 'rect'
    w.set_tool('select')
    # 5: Strg+D/0/1 und F1 beim Tippen in ein Feld wirken nicht; Strg+S schon
    it = add_profile(st)
    st.select([it['id']])
    st.commit()
    w._after(True)
    pump(6)
    fired = []
    for a, n in ((w.act_duplicate, 'dup'), (w.act_fit, 'fit'), (w.act_zoom100, 'z100'), (w.act_help, 'help'), (w.act_save, 'save')):
        a.triggered.connect(lambda _=False, n=n: fired.append(n))
    W.HelpDialog.exec = lambda self: fired.append('help-dialog') or 0     # kein modaler Dialog im Test
    w.state.file_path = os.path.join(OUT, 'focus.scherben.json')        # Strg+S speichert ohne Dateidialog
    le = w.panel.fields['no']
    le.setFocus()
    pump()
    assert app.focusWidget() is le
    for k in (Qt.Key.Key_D, Qt.Key.Key_0, Qt.Key.Key_1):
        QTest.keyClick(le, k, CTRL)
    QTest.keyClick(le, Qt.Key.Key_F1)
    pump()
    assert fired == [] and len(st.page()['objs']) == 1, fired
    QTest.keyClicks(le, 'A7')
    assert le.text() == 'A7' and st.tool == 'select'
    QTest.keyClick(le, Qt.Key.Key_S, CTRL)
    pump()
    assert fired == ['save'] and os.path.exists(w.state.file_path), fired
    # außerhalb von Feldern feuern die Kürzel weiterhin; Menüeintrag geht auch beim Tippen
    w.canvas.setFocus()
    pump()
    QTest.keyClick(w.canvas, Qt.Key.Key_D, CTRL)
    pump()
    assert 'dup' in fired and len(st.page()['objs']) == 2
    le = w.panel.fields.get('no')
    if le is not None:
        le.setFocus()
        w.act_fit.trigger()
        assert 'fit' in fired
    w.close()


# ------------------------------------------------------------ 6: abgeschnittenes PNG
def test_truncated_png():
    im = Image.effect_noise((400, 300), 60).convert('RGB')
    buf = io.BytesIO()
    im.save(buf, 'PNG', dpi=(300, 300))
    raw = buf.getvalue()
    full = os.path.join(OUT, 'ok300.png')
    with open(full, 'wb') as fh:
        fh.write(raw)
    assert I.import_image(full)['width'] == 400
    tr = os.path.join(OUT, 'trunc300.png')
    with open(tr, 'wb') as fh:
        fh.write(raw[:len(raw) // 2])
    for path in (tr, os.path.join(OUT, 'nosuch.png.txt')):
        if path.endswith('.txt'):
            with open(path, 'w') as fh:
                fh.write('kein Bild')
        try:
            I.import_image(path)
            raise AssertionError('kein ValueError für ' + path)
        except ValueError as e:
            assert str(e) == 'Bild kann nicht gelesen werden', e
    w, _ap = make_window('trunc')
    n = len(w.state.history)
    assert w.import_paths([tr], 'vorlage', 300) == []
    assert 'Bild kann nicht gelesen werden' in w.last_toast and len(w.state.history) == n and not w.state.page()['objs']
    w.close()


# ------------------------------------------------------------ 7: neuer Text behält den Fokus
def test_new_text_focus():
    w, _ap = make_window('text')
    activate(w)
    cv = w.canvas
    w.set_tool('text')
    pump()
    p = {'x': 80, 'y': 120}
    mouse(cv, QEvent.Type.MouseMove, p, NO, NO)
    mouse(cv, QEvent.Type.MouseButtonPress, p, L, L)
    mouse(cv, QEvent.Type.MouseButtonRelease, p, L, NO)
    pump(8)
    ta = w.panel.fields.get('text')
    assert ta is not None and app.focusWidget() is ta, app.focusWidget()
    assert ta.textCursor().selectedText() == 'Text'
    QTest.keyClicks(app.focusWidget(), 'Grab')
    pump()
    ta.editingFinished.emit()
    pump()
    t = [o for o in w.state.page()['objs'] if o['type'] == 'text'][0]
    assert t['text'] == 'Grab' and w.state.tool == 'select', (t['text'], w.state.tool)
    w.close()


# ------------------------------------------------------------ 8: Exportdialog merkt sich Einstellungen
def test_export_dialog_persists():
    w, _ap = make_window('export')
    d = w.export_dialog('png')
    assert d.values()['fmt'] == 'png' and d.values()['dpi'] == 300
    d.dpi.setCurrentIndex(W.EXPORT_DPIS.index(600))
    d.vorlagen.setChecked(True)
    d.bg.setChecked(False)
    d.all_pages.setChecked(True)
    d2 = w.export_dialog('jpg')
    assert d2 is d
    assert d2.values() == {'fmt': 'jpg', 'dpi': 600, 'vorlagen': True, 'bg': False, 'all_pages': True}, d2.values()
    assert not d2.bg.isVisibleTo(d2)
    d3 = w.export_dialog('svg')
    assert d3.values()['fmt'] == 'svg' and not d3.dpi_row.isVisibleTo(d3)
    w.close()


# ------------------------------------------------------------ 9: Ablage-Hinweis
def test_drop_overlay():
    assert DROP_TEXT == 'Bild hier ablegen'
    st = M.AppState()
    st.commit()
    cv = Canvas(st)
    cv.resize(500, 400)
    cv.fit()
    a = cv.grab().toImage()
    cv._dropping = True
    b = cv.grab().toImage()
    b.save(os.path.join(OUT, 'drop.png'))
    c = b.pixelColor(250, 200)          # Mitte: getönt
    c0 = a.pixelColor(250, 200)
    assert c != c0
    edge = b.pixelColor(5, 5)          # außerhalb des 12-px-Rands unverändert
    assert edge == a.pixelColor(5, 5)
    cv._dropping = False
    cv.deleteLater()


# ------------------------------------------------------------ 10: Auswahllisten kürzen mit …
def test_combo_elide():
    cb = Combo()
    for v, t in M.FONTS:
        cb.addItem(t, v)
    cb.setFixedWidth(167)
    cb.show()
    cb.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    pump()
    full = cb.currentText()
    assert cb.toolTip() == full
    el = cb.elided_text()
    assert el != full and el.endswith('…'), el
    assert cb.fontMetrics().horizontalAdvance(el) <= cb.edit_rect_width()
    cb.setCurrentIndex(cb.count() - 1)
    assert cb.toolTip() == cb.itemText(cb.count() - 1)
    cb.grab().save(os.path.join(OUT, 'combo.png'))
    cb.close()


def main():
    tests = [test_normalize_and_autosave, test_atomic_load, test_undo_during_free_drag, test_focus_and_shortcuts,
             test_truncated_png, test_new_text_focus, test_export_dialog_persists, test_drop_overlay, test_combo_elide]
    for t in tests:
        t()
        print('ok', t.__name__)
    print('test_review_fixes: alle', len(tests), 'Tests bestanden')


if __name__ == '__main__':
    main()
