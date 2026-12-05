"""Position von „Tafel N“: projektweite Automatik (gerade links/rechts) und Einzeleinstellung je Tafel."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from PySide6.QtCore import QCoreApplication  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

QCoreApplication.setOrganizationName('PotteryDrawerTest')
QCoreApplication.setApplicationName('PotteryDrawerTest')
app = QApplication.instance() or QApplication(sys.argv)

from scherben import model as M, render as R  # noqa: E402
from scherben.mainwindow import MainWindow  # noqa: E402


def side_of(st, i):
    """'left' oder 'right' für Tafel i laut SVG-Ausgabe."""
    pg = st.doc['pages'][i]
    svg = R.build_svg(st, pg, False, True)
    k = svg.index('>Tafel %d<' % pg['number'])
    tag = svg[svg.rfind('<text', 0, k):k]
    return 'left' if 'x="15"' in tag else 'right'


def choose(w, i, value):
    w.state.pi = i
    w.panel.refresh(True)
    cb = w.panel.fields['page_header_side']
    cb.setCurrentIndex(cb.findData(value))
    cb.activated.emit(cb.currentIndex())


def main():
    w = MainWindow()
    st = w.state
    st.doc['pages'] = [M.new_page(1), M.new_page(2), M.new_page(3)]
    st.commit()
    sides = lambda: [side_of(st, i) for i in range(3)]
    assert sides() == ['right', 'left', 'right'], sides()          # Standard: gerade links, ungerade rechts

    choose(w, 2, 'left')                                            # Tafel 3 individuell links
    assert sides() == ['right', 'left', 'left'], sides()

    choose(w, 0, 'autoR')                                           # projektweit: gerade rechts, ungerade links
    assert st.doc.get('headerAuto') == 'evenRight'
    assert sides() == ['left', 'right', 'left'], sides()            # Tafel 3 bleibt individuell links
    w.state.pi = 1; w.panel.refresh(True)
    assert w.panel.fields['page_header_side'].currentData() == 'autoR'
    w.state.pi = 2; w.panel.refresh(True)
    assert w.panel.fields['page_header_side'].currentData() == 'left'

    choose(w, 2, 'right')                                           # Einzeleinstellung ändern
    assert sides() == ['left', 'right', 'right'], sides()

    choose(w, 1, 'auto')                                            # zurück zur Standard-Automatik
    assert 'headerAuto' not in st.doc
    assert sides() == ['right', 'left', 'right'], sides()          # Tafel 3 behält „rechts“

    st.undo()                                                       # Rückgängig stellt die Automatik wieder her
    assert st.doc.get('headerAuto') == 'evenRight' and sides() == ['left', 'right', 'right'], sides()

    data = M.project_dict(st)                                       # Projektdatei behält die Einstellung
    st2 = M.AppState(); M.load_project(st2, data)
    assert st2.doc.get('headerAuto') == 'evenRight'
    bad = M.project_dict(st); bad['doc']['headerAuto'] = 42
    st3 = M.AppState(); M.load_project(st3, bad)
    assert 'headerAuto' not in st3.doc
    w._closing = True
    print('test_tafelseite: ALLE TESTS BESTANDEN')


if __name__ == '__main__':
    main()
