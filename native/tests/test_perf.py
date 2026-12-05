"""Zeitmessung Neuzeichnen mit großen Vorzeichnungen:  python native/tests/test_perf.py
Je 30 vollständige Neuaufbauten der Zeichenfläche (Szene + Bedienebene) im echten Hauptfenster."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from PySide6.QtWidgets import QApplication  # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
app = QApplication.instance() or QApplication(sys.argv)

from scherben import canvas as C, model as M  # noqa: E402
from scherben import mainwindow as W  # noqa: E402

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from samplepath import SCANBASE  # noqa: E402
BASE = SCANBASE
PNG = BASE + r'\1\kak_42,7_dm26_83g.png'
TIF = BASE + r'\2\Kartonkiste (2).tif'
LIMIT_MS = 40.0


def pump(n=4):
    for _ in range(n):
        app.processEvents()


def measure(cv, n=30, pan=False):
    """n Neuaufbauten; liefert (Mittel, Maximum) in ms. pan: Ansicht je Bild um 3 px verschieben."""
    ts = []
    for i in range(n):
        if pan:
            cv.view['x'] += (3 if i % 2 == 0 else -3) / cv.view['z']
        cv._scene_dirty = True
        t = time.perf_counter()
        cv.repaint()
        ts.append((time.perf_counter() - t) * 1000)
    return sum(ts) / len(ts), max(ts)


def main():
    w = W.MainWindow(autosave_path=None)
    w.resize(1500, 950)
    w.show()
    w.move(-32000, -32000)          # außerhalb des Bildschirms: echte Mausbewegungen stören die simulierten Ereignisse nicht
    pump(8)
    st, cv = w.state, w.canvas
    worst = 0.0
    for label, path in (('PNG 3088x2120, 600 dpi', PNG), ('TIFF 4208x1968, 600 dpi', TIF)):
        w.new_project() if st.page()['objs'] else None
        t = time.perf_counter()
        it = w.import_paths([path], 'vorlage')[0]
        pump()
        t_imp = time.perf_counter() - t
        cv.fit()
        t = time.perf_counter()
        cv.repaint()                                     # erstes Bild: dekodieren + Verkleinerungsstufen
        t_first = (time.perf_counter() - t) * 1000
        fit = measure(cv)
        fit_pan = measure(cv, pan=True)
        b = M.item_bbox(it)
        z = C.PX_PER_MM_100 * 4
        cv.view = {'z': z, 'x': (b['x0'] + b['x1']) / 2 - cv.width() / z / 2, 'y': (b['y0'] + b['y1']) / 2 - cv.height() / z / 2}
        cv._apply_view()
        cv.repaint()
        z400 = measure(cv)
        z400_pan = measure(cv, pan=True)
        ui = []
        for _ in range(30):
            t = time.perf_counter()
            cv.repaint()                                 # nur Bedienebene (Szene aus dem Zwischenspeicher)
            ui.append((time.perf_counter() - t) * 1000)
        print('%s: Import %.2f s, erstes Bild %.0f ms' % (label, t_imp, t_first))
        print('   ganze Tafel   : Mittel %.1f ms, max %.1f ms; beim Verschieben Mittel %.1f ms, max %.1f ms' % (fit + fit_pan))
        print('   400 %%         : Mittel %.1f ms, max %.1f ms; beim Verschieben Mittel %.1f ms, max %.1f ms' % (z400 + z400_pan))
        print('   nur Bedienebene: Mittel %.1f ms, max %.1f ms' % (sum(ui) / len(ui), max(ui)))
        worst = max(worst, fit[1], fit_pan[1], z400[1], z400_pan[1])
    w._saved_key = w._doc_key()
    w.close()
    assert worst < LIMIT_MS, 'Neuzeichnen zu langsam: %.1f ms' % worst
    print('ok  alle Neuaufbauten unter %.0f ms (langsamster %.1f ms)' % (LIMIT_MS, worst))


if __name__ == '__main__':
    main()
