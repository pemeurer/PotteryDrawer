"""Hauptfenster: Menüs, Werkzeugleiste, Tafel-Reiter, Dialoge, Dateien, Autosave."""
from __future__ import annotations

import json
import os
import re
import shutil

from PySide6.QtCore import QByteArray, QEvent, QLibraryInfo, QRectF, QSettings, QSize, QStandardPaths, Qt, QTimer, QTranslator
from PySide6.QtGui import QAction, QActionGroup, QColor, QResizeEvent, QFont, QFontMetrics, QIcon, QKeySequence, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QButtonGroup, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QPushButton,
                               QPlainTextEdit, QScrollArea, QSizePolicy, QStyle, QStyleFactory, QTextEdit, QToolButton, QVBoxLayout,
                               QWidget)

_TYPING_WIDGETS = (QLineEdit, QAbstractSpinBox, QPlainTextEdit, QTextEdit, QComboBox)
_TYPING_SHORTCUTS_OK = ('Ctrl+O', 'Ctrl+S', 'Ctrl+Shift+S')       # wirken wie im JS auch beim Tippen

from . import APP_NAME
from . import i18n as I18N
from . import imaging as I
from . import dxf as DXF
from . import model as M
from . import render as R
from .flags import flag_icon
from .i18n import N_, amp, bare, t
from .panel import ACC, ACC_SOFT, LINE, MUTE, PANEL_BG, Check, Panel

INK_UI = '#26231f'
BG = '#f3f1ed'
def project_filter() -> str:
    return t('PotteryDrawer-Projekt') + ' (*.potterydrawer.json *.scherben.json *.json);;' + t('Alle Dateien') + ' (*)'


def image_filter() -> str:
    return t('Bilder') + ' (*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp *.gif);;' + t('Alle Dateien') + ' (*)'


IMAGE_EXT = ('.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp', '.webp', '.gif')
DEFAULT_PROJECT_NAME = 'Tafeln.potterydrawer.json'
EXPORT_DPIS = [150, 200, 300, 600, 1200]
EXPORT_FORMATS = [('svg', N_('SVG (Vektor)')), ('png', 'PNG'), ('jpg', 'JPG')]
_DEFAULT = object()
_SAFE_ID = re.compile(r'[A-Za-z0-9_-]{1,64}')

# Werkzeug-Symbole (24er-Raster, wie im Browser)
ICONS = {
    'select': '<path d="M5 3l11 9-5 1 3 6-2 1-3-6-4 3z" fill="#26231f" stroke="none"/>',
    'direct': '<path d="M5 3l11 9-5 1 3 6-2 1-3-6-4 3z"/>',
    'addpt': '<path d="M2.5 20.5C5 14 11 12 21.5 14"/><circle cx="9" cy="14.8" r="2.7" fill="#26231f" stroke="none"/><path d="M17 2.5v7M13.5 6h7"/>',
    'delpt': '<path d="M2.5 20.5C5 14 11 12 21.5 14"/><circle cx="9" cy="14.8" r="2.7" fill="#26231f" stroke="none"/><path d="M13.5 6h7"/>',
    'move': '<path d="M12 3v18M3 12h18M9.5 5.5L12 3l2.5 2.5M9.5 18.5L12 21l2.5-2.5M5.5 9.5L3 12l2.5 2.5M18.5 9.5L21 12l-2.5 2.5"/>',
    'rotate': '<path d="M19.5 12a7.5 7.5 0 1 1-2.5-5.6"/><path d="M17.5 2.5v4.3h-4.3"/><circle cx="12" cy="12" r="1.2" fill="#26231f"/>',
    'scale': '<rect x="3.5" y="12.5" width="8" height="8"/><path d="M3.5 9V3.5h17v17H15M12.5 11.5l5-5M13.5 6.5h4v4"/>',
    'pen': '<path d="M4 20l2-7 9-9 5 5-9 9z"/><path d="M13 6l5 5"/><circle cx="4.5" cy="19.5" r="1.2" fill="#26231f"/>',
    'free': '<path d="M3 17c3-8 5-9 7-4s4 4 6-2 3-5 5-3"/>',
    'line': '<path d="M4 19L20 5"/>',
    'rect': '<rect x="4" y="6" width="16" height="12"/>',
    'ellipse': '<ellipse cx="12" cy="12" rx="8.5" ry="6.5"/>',
    'fill': '<path d="M5 13l7-8 7 8-7 6z" fill="#26231f"/><path d="M20 16c1.5 2 1.5 4 0 4s-1.5-2 0-4z"/>',
    'text': '<path d="M5 6V4h14v2M12 4v16M9 20h6"/>',
    'measure': '<path d="M3 16.5L16.5 3l4.5 4.5L7 21z"/><path d="M7.5 12l2 2M10.5 9l2 2M13.5 6l2 2"/>',
    'erase': '<path d="M14.5 4.5l5 5-9 9H6l-3-3z"/><path d="M9.5 9.5l5 5M10.5 18.5H21"/>',
    'hand': '<path d="M8 12V6a1.5 1.5 0 0 1 3 0v5V4.5a1.5 1.5 0 0 1 3 0V11V6a1.5 1.5 0 0 1 3 0v8c0 4-2.5 6-6 6-3 0-4.5-1.5-6.5-5'
            'L5 12.5c-.8-1.5 1.2-2.6 2.2-1.300z"/>',
}

WINDOW_STYLE = f"""
QMainWindow, QWidget#central {{ background: {BG}; }}
QMenuBar {{ background: {PANEL_BG}; border-bottom: 1px solid {LINE}; padding: 4px 4px; }}
QMenuBar::item {{ padding: 6px 10px; border-radius: 5px; background: transparent; color: {INK_UI}; }}
QMenuBar::item:selected, QMenuBar::item:pressed {{ background: #ebe7e0; }}
QMenu {{ background: #ffffff; border: 1px solid {LINE}; padding: 5px; }}
QMenu::item {{ padding: 6px 26px 6px 12px; border-radius: 4px; color: {INK_UI}; }}
QMenu::item:selected {{ background: {ACC_SOFT}; color: {INK_UI}; }}
QMenu::item:disabled {{ color: #aaa59c; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 2px; }}
QToolTip {{ background: #ffffff; color: {INK_UI}; border: 1px solid {LINE}; padding: 3px 6px; }}
QWidget#tools {{ background: {PANEL_BG}; border-right: 1px solid {LINE}; }}
QWidget#tools QToolButton {{ border: 1px solid transparent; border-radius: 6px; background: transparent; }}
QWidget#tools QToolButton:hover {{ background: #ebe7e0; }}
QWidget#tools QToolButton:checked {{ background: {ACC_SOFT}; border-color: {ACC}; }}
QWidget#bottom {{ background: {PANEL_BG}; border-top: 1px solid {LINE}; }}
QWidget#tabsBody, QScrollArea#tabs {{ background: {PANEL_BG}; border: 0; }}
QPushButton#tab {{ border: 1px solid {LINE}; background: #ffffff; border-radius: 4px; padding: 1px 9px; color: {INK_UI}; }}
QPushButton#tab:hover {{ border-color: #b9b3a8; }}
QPushButton#tab:checked {{ background: {ACC_SOFT}; border-color: {ACC}; font-weight: 600; }}
QLabel#status {{ color: {MUTE}; font-size: 12px; }}
QWidget#quick {{ background: transparent; }}
QWidget#quick QPushButton {{ border: 1px solid {LINE}; background: #ffffff; border-radius: 5px; padding: 0 9px; color: {INK_UI}; }}
QWidget#quick QPushButton:hover {{ border-color: #b9b3a8; background: #fdfcfb; }}
QWidget#quick QPushButton:disabled {{ color: #c4c0b8; }}
QWidget#quick QPushButton#primary, QPushButton#primary {{ background: {ACC}; color: #ffffff; border: 1px solid {ACC};
    border-radius: 5px; padding: 4px 14px; }}
QWidget#quick QPushButton#primary:hover {{ background: #a44a24; }}
QWidget#quick QPushButton#toggle:checked {{ background: {ACC_SOFT}; border-color: {ACC}; color: {ACC}; }}
QPushButton#warn {{ border: 1px solid #d9480f; background: #fdf0e7; color: #b23a0a; border-radius: 4px;
    padding: 0 7px; font-size: 12px; font-family: 'Segoe UI Symbol'; }}
QPushButton#warn:hover {{ background: #fbe2d2; }}
QPushButton#credit {{ border: 0; background: transparent; color: #9a958c; font-size: 11px; padding: 0 2px; text-align: right; }}
QPushButton#credit:hover {{ color: {ACC}; text-decoration: underline; }}
QPushButton#paypal {{ border: 1px solid {LINE}; background: #ffffff; border-radius: 5px; padding: 5px 12px; color: {MUTE}; }}
QPushButton#paypal:hover {{ border-color: #b9b3a8; color: {INK_UI}; }}
QFrame#sep {{ background: {LINE}; }}
QLabel#brand {{ color: {ACC}; font-weight: 600; padding: 0 6px 0 10px; }}
QLabel#toast {{ background: rgba(30,28,25,236); color: #ffffff; padding: 8px 14px; border-radius: 6px; }}
QToolButton#lang {{ border: 1px solid {LINE}; background: #ffffff; border-radius: 5px; padding: 0 6px 0 5px; color: {INK_UI}; }}
QToolButton#lang:hover {{ border-color: #b9b3a8; background: #fdfcfb; }}
QToolButton#lang::menu-indicator {{ image: none; width: 0; }}
QMenu#langMenu {{ icon-size: 24px; }}
QMenu#langMenu::item {{ padding: 6px 26px 6px 8px; }}
"""

def _esc(s: str) -> str:
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _key(s: str) -> str:
    """Tastenname, wie Qt ihn in Menüs zeigt (folgt dem installierten qtbase-Übersetzer, sonst Ctrl/Del)."""
    return QKeySequence(s).toString(QKeySequence.SequenceFormat.NativeText)


class ToolButton(QToolButton):
    """Knopf der Werkzeugleiste: 34 px hoch, auf niedrigen Bildschirmen schmaler (bis 24 px)."""
    def sizeHint(self) -> QSize:
        return QSize(36, 34)


def help_html() -> str:
    """Kurzanleitung und Tastenkürzel in der Sprache der Oberfläche (Texte wie im Hilfe-Dialog der Browser-Fassung)."""
    items = [
        t('<b>Vorzeichnung importieren</b> – der Scan wird anhand seiner dpi in Originalgröße (1:1) erkannt und im Tafelmaßstab '
          '(Standard M. 1:3) angezeigt. Vorzeichnungen werden nicht mitexportiert.'),
        t('<b>Nachzeichnen</b> mit dem Zeichenstift (P): Klick = Eckpunkt, Klicken&amp;Ziehen = Kurve, <kbd>⌫</kbd> = letzten Punkt '
          'zurück, <kbd>Enter</kbd>/Doppelklick = fertig, Klick auf den Startpunkt = schließen. Oder Freihand (B).'),
        t('<b>Gefäß ergänzen</b>: Durchmesser eintragen – Achse, Randlinie und gespiegelte Außenkontur werden erzeugt.'),
        t('<b>Flächen füllen</b> (G): Klick in eine geschlossene Fläche.'),
        t('<b>Maßstab</b>: Fund an einer Ecke ziehen oder Maßstab rechts wählen – Beschriftung „(M. 2:3)“ und Tafelunterschrift '
          'passen sich an.'),
        t('<b>Sektoren</b>: Trennlinien auf der Tafel ziehen oder rechts unter „Sektoren“ bearbeiten.'),
        t('<b>Speichern &amp; Exportieren</b>: Projekte (*.scherben.json) sind mit der Browser-Fassung austauschbar; der Export '
          'schreibt SVG, PNG oder JPG (Tafel_N). Der Arbeitsstand wird laufend automatisch gesichert.'),
    ]

    def k(s: str) -> str:
        return '<b>' + _esc(s) + '</b>'
    rows = [
        (k('V'), t('Auswahl (Fund verschieben, skalieren)'), k('A'), t('Direktauswahl (Punkte, Griffe, Bild drehen)')),
        (k('P'), t('Zeichenstift'), k('B'), t('Freihand')),
        (k('L') + ' ' + k('R') + ' ' + k('E'), t('Linie, Rechteck, Ellipse'), k('G') + ' ' + k('T'), t('Füllen, Text')),
        (k('⌫') + ' / ' + k(_key('Ctrl+Z')), t('Rückgängig'), k(_key('Ctrl+Y')), t('Wiederholen')),
        (t('<kbd>Leertaste</kbd>+Ziehen') + ' / ' + k('H'), t('Ansicht verschieben'), _esc(t('Mausrad')) + ', ' + k('+') + ' / ' + k('−'),
         t('Zoomen')),
        (k(_key('Del')), t('Löschen'), _esc(t('Pfeiltasten')), t('0,1 mm schieben (⇧ = 1 mm)')),
        (k(t('Strg+←/→')), t('Auswahl drehen (15°, ⇧ = 1°)'), k(t('Strg+↑/↓')), t('Auswahl vergrößern/verkleinern (10 %, ⇧ = 1 %)')),
        (k('M'), t('Messen (Länge, Abstand)'), k('X'), t('Radieren/Schneiden')),
        (k('W') + ' ' + k('D'), t('Verschieben, Drehen'), k('K'), t('Skalieren (vergrößern/verkleinern)')),
        (k('I'), t('Punkt auf Linie hinzufügen'), k('U'), t('Punkt löschen (Nachbarn verbinden)')),
        (k('S'), t('Einrasten an/aus (Alt beim Ziehen = frei)'), k('F1'), t('Kurzanleitung & Tastenkürzel')),
        (k('N'), t('Neuer Fund beginnen'), k('O'), t('Vorzeichnungen ein/aus')),
        (_esc(t('Doppelklick')), t('Direktauswahl: Punkt einfügen / Ecke↔Kurve'), k('⇧'), t('45°-Raster, proportional')),
        (k(_key('Ctrl+C') + ' / X / V / D'), t('Kopieren, Ausschneiden, Einfügen, Duplizieren'), k(_key('Ctrl+A')), t('Alles auswählen')),
        (k(_key('Ctrl+0')) + ' / ' + k(_key('Ctrl+1')) + ' / ' + k('F'), t('Ganze Tafel / 100 % / Auf Auswahl zoomen'),
         k(_key('Ctrl+O') + ' / S'), t('Projekt öffnen / speichern (⇧ = speichern unter …)')),
    ]
    html = ['<h3 style="margin:0 0 8px 0">' + _esc(t('Kurzanleitung')) + '</h3>', '<ol style="margin-left:-18px">']
    html += ['<li>' + s + '</li>' for s in items]
    html.append('</ol>')
    html.append('<table cellspacing="0" cellpadding="3" style="font-size:12px; margin-top:10px">')
    for a, b, c, d in rows:
        html.append(f'<tr><td valign="top">{a}</td><td valign="top">{_esc(b)}</td><td>&nbsp;</td>'
                    f'<td valign="top">{c}</td><td valign="top">{_esc(d)}</td></tr>')
    html.append('</table>')
    out = '\n'.join(html).replace('<kbd>', '<b>').replace('</kbd>', '</b>')
    # ⇧ fehlt in Segoe UI (winzige, blasse Ersatzglyphe): aus einer Schrift, die es in normaler Größe zeichnet;
    # keine eigene Schriftgröße/Farbe, damit Zeilenhöhe und Textfarbe wie im Rest der Tabelle bleiben
    return out.replace('⇧', "<span style=\"font-family:'Cambria Math','Lucida Sans Unicode','Segoe UI'\">⇧</span>")


# ---------- Aussehen ----------
def apply_look(app: QApplication) -> None:
    """Fusion-Stil, warme helle Palette, Segoe UI, Qt-Texte in der Sprache der Oberfläche. Mehrfacher Aufruf ist unschädlich."""
    if app.property('scherbenLook'):
        return
    app.setProperty('scherbenLook', True)
    fusion = QStyleFactory.create('Fusion')
    if fusion:
        app.setStyle(fusion)
    pal = QPalette()
    ink, mute = QColor(INK_UI), QColor('#aaa59c')
    for role, col in ((QPalette.ColorRole.Window, PANEL_BG), (QPalette.ColorRole.Base, '#ffffff'),
                      (QPalette.ColorRole.AlternateBase, BG), (QPalette.ColorRole.Button, '#fbfaf8'),
                      (QPalette.ColorRole.Highlight, ACC), (QPalette.ColorRole.HighlightedText, '#ffffff'),
                      (QPalette.ColorRole.ToolTipBase, '#ffffff'), (QPalette.ColorRole.Link, ACC),
                      (QPalette.ColorRole.Light, '#ffffff'), (QPalette.ColorRole.Midlight, '#ebe7e0'),
                      (QPalette.ColorRole.Mid, '#c9c4ba'), (QPalette.ColorRole.Dark, '#b0aaa0')):
        pal.setColor(role, QColor(col))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.ToolTipText):
        pal.setColor(role, ink)
        pal.setColor(QPalette.ColorGroup.Disabled, role, mute)
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor('#a8a299'))
    app.setPalette(pal)
    f = QFont('Segoe UI')
    f.setPointSizeF(9.75)
    app.setFont(f)
    install_qt_translator(app, I18N.ui_lang())
    I18N.add_listener(_on_ui_lang)


_QT_TR: list = [None]


def install_qt_translator(app: QApplication, code: str) -> None:
    """Qt-eigene Texte (Standardknöpfe, Kontextmenüs, Tastennamen wie Strg/Ctrl) in der Sprache der Oberfläche."""
    if _QT_TR[0] is not None:
        app.removeTranslator(_QT_TR[0])
        _QT_TR[0] = None
    if code == 'en':
        return
    tr = QTranslator(app)
    if tr.load('qtbase_' + code, QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(tr)
        _QT_TR[0] = tr


def _on_ui_lang(code: str) -> None:
    app = QApplication.instance()
    if app is not None:
        install_qt_translator(app, code)


def tool_icon(name: str, size: int = 20) -> QIcon:
    """Werkzeug-Symbol aus den eingebetteten Vektorpfaden (keine Bilddateien)."""
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#26231f" stroke-width="1.5" '
           'stroke-linecap="round" stroke-linejoin="round">' + ICONS[name] + '</svg>')
    rend = QSvgRenderer(QByteArray(svg.encode('utf-8')))
    icon = QIcon()
    for k in (1, 2, 3):
        pm = QPixmap(size * k, size * k)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rend.render(p, QRectF(0, 0, size * k, size * k))
        p.end()
        pm.setDevicePixelRatio(k)
        icon.addPixmap(pm)
    return icon


# ---------- Autosave ----------
def default_autosave_path() -> str:
    base = os.environ.get('APPDATA') or QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)
    return os.path.join(base, APP_NAME, 'autosave.scherben.json')


def _write_text(path: str, text: str) -> None:
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(text)
    os.replace(tmp, path)


def write_autosave(state: M.AppState, path: str, modified: bool = True) -> None:
    """Arbeitsstand sichern. Das Dokument steht in `path`, die (großen) Bilder je einmal in `path + '.assets'`."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    adir = path + '.assets'
    os.makedirs(adir, exist_ok=True)
    inline, files = {}, []
    for aid, url in M.used_assets(state).items():
        if _SAFE_ID.fullmatch(aid):
            fn = os.path.join(adir, aid + '.txt')
            files.append(aid)
            if not os.path.exists(fn):
                _write_text(fn, url)
        else:
            inline[aid] = url
    keep = {a + '.txt' for a in files}
    for fn in os.listdir(adir):
        if fn not in keep:
            try:
                os.remove(os.path.join(adir, fn))
            except OSError:
                pass
    data = {'app': APP_NAME, 'version': 1, 'doc': state.doc, 'assets': inline,
            'autosave': {'filePath': state.file_path, 'modified': bool(modified), 'pi': state.pi, 'assetFiles': files}}
    _write_text(path, json.dumps(data, separators=(',', ':'), ensure_ascii=False))


def read_autosave(path: str) -> dict | None:
    """Gesicherten Arbeitsstand lesen: Projekt-dict mit 'assets' (+ 'autosave'-Angaben) oder None."""
    try:
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
        if not isinstance(data, dict) or not isinstance(data.get('doc'), dict) or not data['doc'].get('pages'):
            return None
        assets = dict(data.get('assets') or {})
        info = data.get('autosave') if isinstance(data.get('autosave'), dict) else {}
        for aid in info.get('assetFiles') or []:
            fn = os.path.join(path + '.assets', aid + '.txt')
            if _SAFE_ID.fullmatch(aid) and os.path.exists(fn):
                with open(fn, encoding='utf-8') as fh:
                    assets[aid] = fh.read()
        data['assets'] = assets
        data['autosave'] = info
        return data
    except (OSError, ValueError):
        return None


def delete_autosave(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass
    shutil.rmtree(path + '.assets', ignore_errors=True)


# ---------- kleine Widgets ----------
class ElideLabel(QLabel):
    """Einzeilige Beschriftung, die rechts mit … gekürzt wird."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._full = ''
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)

    def set_full_text(self, t: str) -> None:
        self._full = t
        self.setToolTip(t)
        self._elide()

    def full_text(self) -> str:
        return self._full

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()

    def _elide(self) -> None:
        self.setText(QFontMetrics(self.font()).elidedText(self._full, Qt.TextElideMode.ElideRight, max(10, self.width() - 2)))


class ExportDialog(QDialog):
    """„Tafel exportieren“ – Format, Auflösung, Vorzeichnungen, Hintergrund, alle Tafeln."""

    def __init__(self, fmt: str = 'svg', parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(10)
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(8)
        self.fmt = QComboBox()
        for v, _txt in EXPORT_FORMATS:
            self.fmt.addItem('', v)
        self.fmt.setCurrentIndex(max(0, self.fmt.findData(fmt)))
        self.fmt_label = QLabel()
        form.addRow(self.fmt_label, self.fmt)
        self.dpi = QComboBox()
        for d in EXPORT_DPIS:
            self.dpi.addItem(str(d), d)
        self.dpi.setCurrentIndex(EXPORT_DPIS.index(300))
        self.dpi_row = QWidget()
        dl = QHBoxLayout(self.dpi_row)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.addWidget(self.dpi)
        dl.addWidget(QLabel('dpi'))
        dl.addStretch(1)
        self.dpi_label = QLabel()
        form.addRow(self.dpi_label, self.dpi_row)
        lay.addLayout(form)
        self.vorlagen = Check()
        self.bg = Check()
        self.bg.setChecked(True)
        self.all_pages = Check()
        for cb in (self.vorlagen, self.bg, self.all_pages):
            lay.addWidget(cb)
        btns = QHBoxLayout()
        btns.addStretch(1)
        self.btn_cancel = cancel = QPushButton()
        self.btn_ok = ok = QPushButton()
        ok.setObjectName('primary')
        ok.setDefault(True)
        cancel.clicked.connect(self.reject)
        ok.clicked.connect(self.accept)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        lay.addSpacing(6)
        lay.addLayout(btns)
        self.fmt.currentIndexChanged.connect(self._upd)
        self.retranslate()
        self._upd()

    def retranslate(self) -> None:
        self.setWindowTitle(t('Tafel exportieren'))
        for i, (_v, txt) in enumerate(EXPORT_FORMATS):
            self.fmt.setItemText(i, t(txt))
        self.fmt_label.setText(t('Format'))
        self.dpi_label.setText(t('Auflösung'))
        self.vorlagen.setText(t('Vorzeichnungen mit exportieren'))
        self.bg.setText(t('Weißer Hintergrund'))
        self.all_pages.setText(t('Alle Tafeln (je eine Datei)'))
        self.btn_cancel.setText(t('Abbrechen'))
        self.btn_ok.setText(t('Exportieren'))
        self.adjustSize()

    def _upd(self, *_a) -> None:
        f = self.fmt.currentData()
        self.dpi_row.setVisible(f != 'svg')
        self.dpi_label.setVisible(f != 'svg')
        self.bg.setVisible(f != 'jpg')

    def set_format(self, fmt: str) -> None:
        self.fmt.setCurrentIndex(max(0, self.fmt.findData(fmt)))
        self._upd()

    def values(self) -> dict:
        return {'fmt': self.fmt.currentData(), 'dpi': int(self.dpi.currentData()), 'vorlagen': self.vorlagen.isChecked(),
                'bg': self.bg.isChecked(), 'all_pages': self.all_pages.isChecked()}


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        self.label = lb = QLabel()
        lb.setTextFormat(Qt.TextFormat.RichText)
        lb.setWordWrap(True)
        lb.setMinimumWidth(720)
        lay.addWidget(lb)
        row = QHBoxLayout()
        row.addStretch(1)
        self.btn_close = b = QPushButton()
        b.setObjectName('primary')
        b.setDefault(True)
        b.clicked.connect(self.accept)
        row.addWidget(b)
        lay.addLayout(row)
        self.retranslate()

    def retranslate(self) -> None:
        self.setWindowTitle(t('Kurzanleitung & Tastenkürzel'))
        self.label.setText(help_html())
        self.btn_close.setText(t('Schließen'))
        self.adjustSize()


CREDIT_TEXT = '© 2026 Peter Meurer · GNU GPL v3'
PAYPAL_URL = 'https://paypal.me/PeMeurer'
ABOUT_TEXTS = [                       # deutsche Quelltexte (Anzeige mit t())
    '© 2026 Peter Meurer',
    N_('OpenSource Software (GNU GPL v3)'),
    N_('Keine Gewährleistung – Nutzung auf eigene Verantwortung.'),
    N_('Dieses Programm ist freie Software: Sie können es unter den Bedingungen der GNU General Public License Version 3 (GPLv3) '
       'weitergeben und/oder verändern. Es wird in der Hoffnung bereitgestellt, dass es nützlich ist, aber OHNE JEDE GEWÄHRLEISTUNG, '
       'sogar ohne die implizite Gewährleistung der MARKTREIFE oder EIGNUNG FÜR EINEN BESTIMMTEN ZWECK. Die Nutzung erfolgt auf '
       'eigene Verantwortung. Der Autor übernimmt keine Haftung für Schäden, Datenverluste oder Fehlinterpretationen der Ergebnisse. '
       'Der vollständige Lizenztext liegt als Datei LICENSE bei.'),
    N_('Unterstützung und Weiterentwicklung sind willkommen.'),
]
PAYPAL_TEXT = N_('Es hat funktioniert? Bezahl mein Malzbier!')


def _setting_bool(key: str, default: bool) -> bool:
    try:
        v = QSettings().value(key, default)
    except Exception:
        return default
    if isinstance(v, str):
        return v.lower() not in ('0', 'false', 'no', '')
    return bool(v)


class AboutDialog(QDialog):
    """„Über PotteryDrawer / Lizenz“ (wie dlgAbout im Browser)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 16)
        lay.setSpacing(8)
        h = QLabel(APP_NAME)
        f = h.font()
        f.setPointSizeF(f.pointSizeF() * 1.35)
        f.setBold(True)
        h.setFont(f)
        lay.addWidget(h)
        self.labels = []
        for k in range(4):
            lb = QLabel()
            lb.setTextFormat(Qt.TextFormat.PlainText)
            lb.setWordWrap(True)
            if k >= 2:
                lb.setStyleSheet(f'color: {MUTE}; font-size: 12px;')
            lb.setMaximumWidth(600)
            lay.addWidget(lb)
            self.labels.append(lb)
        row = QHBoxLayout()
        self.btn_paypal = QPushButton()
        self.btn_paypal.setObjectName('paypal')
        self.btn_paypal.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_paypal.setToolTip(PAYPAL_URL)
        self.btn_paypal.clicked.connect(lambda _=False: self.open_paypal())
        self.paypal_url = PAYPAL_URL
        row.addWidget(self.btn_paypal)
        row.addStretch(1)
        b = QPushButton()
        b.setObjectName('primary')
        b.setDefault(True)
        b.clicked.connect(self.accept)
        self.btn_close = b
        row.addWidget(b)
        lay.addSpacing(6)
        lay.addLayout(row)
        self.retranslate()

    def retranslate(self) -> None:
        self.setWindowTitle(t('Über PotteryDrawer / Lizenz'))
        texts = [ABOUT_TEXTS[0], t(ABOUT_TEXTS[1]) + '\n' + t(ABOUT_TEXTS[2]), t(ABOUT_TEXTS[3]), t(ABOUT_TEXTS[4])]
        for lb, txt in zip(self.labels, texts):
            lb.setText(txt)
        self.btn_paypal.setText(t(PAYPAL_TEXT))
        self.btn_close.setText(t('Schließen'))
        self.adjustSize()

    def open_paypal(self) -> bool:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        return QDesktopServices.openUrl(QUrl(self.paypal_url))


# ---------- Hauptfenster ----------
def _alive(w) -> bool:
    """Qt-Objekt noch vorhanden (nicht gelöscht)?"""
    try:
        from shiboken6 import isValid
        return bool(isValid(w))
    except Exception:
        return w is not None


class MainWindow(QMainWindow):
    """MainWindow(state=None, autosave_path=<Standard>, canvas_factory=None).
    autosave_path=None schaltet die automatische Sicherung ab; ohne `state` wird ein gesicherter Stand geladen."""

    def __init__(self, state: M.AppState | None = None, autosave_path=_DEFAULT, canvas_factory=None, parent=None):
        super().__init__(parent)
        app = QApplication.instance()
        if app is not None:
            apply_look(app)
        self.autosave_path: str | None = default_autosave_path() if autosave_path is _DEFAULT else autosave_path
        self.last_toast = ''
        self.toast_log: list = []
        self._saved_key = None
        self._tab_sig = None
        self._closing = False
        self._first_show = True
        self._last_dir = ''
        self._retr: list = []              # Rückrufe, die die Beschriftungen in der aktuellen Sprache setzen
        self._about_dlgs: list = []

        restored = False
        fresh = state is None
        self.state = state or M.AppState()
        self.state.snap = _setting_bool('snap', True)          # wie localStorage 'pd.snap' im Browser
        try:                                                    # wie localStorage 'pd.refPt'
            rp = int(QSettings().value('refPt', 4))
        except (TypeError, ValueError):
            rp = 4
        self.state.ref_pt = rp if 0 <= rp <= 8 else 4
        if fresh and self.autosave_path:
            restored = self._load_autosave_into_state()
        if self.state.hidx < 0:
            self.state.commit()
        if not restored:
            self._mark_saved()

        if canvas_factory is None:
            from .canvas import Canvas as canvas_factory
        self.setStyleSheet(WINDOW_STYLE)
        self.setAcceptDrops(True)
        self.resize(1500, 950)

        try:
            self.canvas = canvas_factory(self.state)
            self.panel = Panel(self.state, self.canvas)
            if restored:
                self._check_doc()
        except Exception:
            if not restored:
                raise
            # beschädigte Sicherung beiseitelegen und leer beginnen
            try:
                os.replace(self.autosave_path, self.autosave_path + '.bad')
            except OSError:
                pass
            self.state = M.AppState()
            M.new_project(self.state)
            self._mark_saved()
            self.canvas = canvas_factory(self.state)
            self.panel = Panel(self.state, self.canvas)
        self._build_actions()
        self._build_menus()
        self._build_central()

        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(800)
        self._autosave_timer.timeout.connect(self.autosave_now)
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._toast.hide)

        c = self.canvas
        c.documentChanged.connect(self._sync_ui)
        c.selectionChanged.connect(self._sync_ui)
        c.toolChanged.connect(self._sync_tool)
        c.hintChanged.connect(self._hint.set_full_text)
        c.cursorMoved.connect(self._on_cursor)
        c.zoomChanged.connect(self._on_zoom)
        c.toast.connect(self.show_toast)
        if hasattr(c, 'snapChanged'):
            c.snapChanged.connect(self._on_snap)
        if hasattr(c, 'projectDropped'):                    # *.json auf die Zeichenfläche gezogen
            c.projectDropped.connect(lambda path: self._may_discard() and self.open_path(path))
        if hasattr(c, 'dxfDropped'):                        # *.dxf / *.dwg auf die Zeichenfläche gezogen
            c.dxfDropped.connect(self.import_dxf)
        self.panel.toast.connect(self.show_toast)
        self.panel.pagesChanged.connect(self._sync_tabs)
        self.state.on_change.append(self._on_state)
        self._hint.set_full_text(M.status_hint(self.state))
        self._sync_ui()
        I18N.add_listener(self._on_language)
        self.canvas.setFocus()

    # ----- Aufbau
    def _tr(self, fn) -> None:
        """fn() setzt eine Beschriftung in der aktuellen Sprache; sofort ausführen und für retranslate() merken."""
        self._retr.append(fn)
        fn()

    def _act(self, text: str, fn, shortcut=None, hint: str = '') -> QAction:
        """Menüeintrag; text ist der deutsche Quelltext (Schlüssel), hint ein angezeigtes Tastenkürzel ohne eigene Belegung."""
        a = QAction(self)
        a.setProperty('src', text)
        self._tr(lambda: a.setText(amp(t(text)) + ('\t' + t(hint) if hint else '')))
        if not hasattr(self, '_guarded_keys'):
            self._guarded_keys: list = []
        if shortcut:
            a.setShortcuts([QKeySequence(s) for s in shortcut] if isinstance(shortcut, (list, tuple)) else [QKeySequence(shortcut)])
            a.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            for k in a.shortcuts():
                if k.toString() not in _TYPING_SHORTCUTS_OK:
                    self._guarded_keys.append(k)
        a.triggered.connect(lambda _=False: fn())
        return a

    def _build_actions(self) -> None:
        A = self._act
        self.act_new = A(N_('Neues Projekt'), self.cmd_new)
        self.act_open = A(N_('Projekt öffnen…'), self.cmd_open, 'Ctrl+O')
        self.act_save = A(N_('Projekt speichern'), self.cmd_save, 'Ctrl+S')
        self.act_save_as = A(N_('Speichern unter…'), self.cmd_save_as, 'Ctrl+Shift+S')
        self.act_import_vorlage = A(N_('Vorzeichnung importieren…'), lambda: self.cmd_import('vorlage'))
        self.act_import_foto = A(N_('Foto importieren…'), lambda: self.cmd_import('foto'))
        self.act_import_dxf = A(N_('DXF/DWG importieren…'), self.cmd_import_dxf)
        self.act_export_svg = A(N_('Exportieren als SVG…'), lambda: self.cmd_export('svg'))
        self.act_export_png = A(N_('Exportieren als PNG…'), lambda: self.cmd_export('png'))
        self.act_export_jpg = A(N_('Exportieren als JPG…'), lambda: self.cmd_export('jpg'))
        self.act_export_dxf = A(N_('Exportieren als DXF (CAD)…'), self.cmd_export_dxf)
        self.act_quit = A(N_('Beenden'), self.close)
        self.act_undo = A(N_('Rückgängig'), self.cmd_undo, 'Ctrl+Z')
        self.act_redo = A(N_('Wiederholen'), self.cmd_redo, ['Ctrl+Y', 'Ctrl+Shift+Z'])
        self.act_copy = A(N_('Kopieren'), self.cmd_copy, 'Ctrl+C')
        self.act_cut = A(N_('Ausschneiden'), self.cmd_cut, 'Ctrl+X')
        self.act_paste = A(N_('Einfügen'), self.cmd_paste, 'Ctrl+V')
        self.act_paste_in_place = A(N_('An Originalposition einfügen'), self.cmd_paste_in_place, 'Ctrl+Shift+V')
        self.act_duplicate = A(N_('Duplizieren'), self.cmd_duplicate, 'Ctrl+D')
        self.act_delete = A(N_('Löschen'), self.cmd_delete)
        # Tastenname wie bei den echten Kürzeln von Qt benennen lassen (Entf/Del/Sil/Suppr …); Entf selbst behandelt
        # die Zeichenfläche
        self._tr(lambda: self.act_delete.setText(amp(t('Löschen')) + '\t' + _key('Del')))
        self.act_select_all = A(N_('Alles auswählen'), self.cmd_select_all, 'Ctrl+A')
        self.act_front = A(N_('Nach vorne'), lambda: self.cmd_order(True))
        self.act_back = A(N_('Nach hinten'), lambda: self.cmd_order(False))
        self.act_new_item = A(N_('Neuer Fund (leere Auswahl)'), self.cmd_new_item, hint='N')
        self.act_vessel = A(N_('Gefäß ergänzen (Achse & Spiegelung)…'), self.cmd_vessel)
        self.act_flip = A(N_('Horizontal spiegeln'), lambda: self.cmd_transform('flip'))
        self.act_flip_v = A(N_('Vertikal spiegeln'), lambda: self.cmd_transform('flipV'))
        self.act_rot_l = A(N_('15° nach links drehen'), lambda: self.cmd_transform('rot', -15))
        self.act_rot_r = A(N_('15° nach rechts drehen'), lambda: self.cmd_transform('rot', 15))
        self.act_fit = A(N_('Ganze Tafel'), self.cmd_fit, 'Ctrl+0')
        self.act_zoom100 = A(N_('Originalgröße (100 %)'), self.cmd_zoom_100, 'Ctrl+1')
        self.act_zoom_sel = A(N_('Auf Auswahl zoomen'), self.cmd_zoom_selection, hint='F')
        self.act_snap = A(N_('Einrasten ein/aus'), self.cmd_toggle_snap, hint='S')
        self.act_snap.setCheckable(True)
        self.act_snap.setChecked(bool(self.state.snap))
        self.act_vorlagen = A(N_('Vorzeichnungen ein/aus'), self.cmd_toggle_vorlagen, hint='O')
        self.act_help = A(N_('Kurzanleitung & Tastenkürzel'), self.cmd_help, 'F1')
        self.act_about = A(N_('Über PotteryDrawer / Lizenz'), self.cmd_about)

    def _build_menus(self) -> None:
        mb = self.menuBar()
        mb.setNativeMenuBar(False)

        self.menus: dict = {}

        def menu(title, *acts):
            m = mb.addMenu('')
            m.setProperty('src', title)
            self._tr(lambda: m.setTitle(t(title)))
            self.menus[title] = m
            for a in acts:
                if a is None:
                    m.addSeparator()
                else:
                    m.addAction(a)
            return m
        menu(N_('Datei'), self.act_new, self.act_open, self.act_save, self.act_save_as, None, self.act_import_vorlage, self.act_import_foto,
             self.act_import_dxf, None, self.act_export_svg, self.act_export_png, self.act_export_jpg, self.act_export_dxf, None,
             self.act_quit)
        menu(N_('Bearbeiten'), self.act_undo, self.act_redo, None, self.act_copy, self.act_cut, self.act_paste, self.act_paste_in_place,
             self.act_duplicate,
             self.act_delete, self.act_select_all, None, self.act_front, self.act_back)
        menu(N_('Fund||Menü'), self.act_new_item, self.act_vessel, self.act_flip, self.act_flip_v, self.act_rot_l, self.act_rot_r)
        menu(N_('Ansicht'), self.act_fit, self.act_zoom100, self.act_zoom_sel, None, self.act_snap, self.act_vorlagen)
        menu(N_('Hilfe'), self.act_help, self.act_about)

        brand = QLabel(APP_NAME)
        brand.setObjectName('brand')
        self._brand = brand
        mb.setCornerWidget(brand, Qt.Corner.TopLeftCorner)

        quick = QWidget()
        quick.setObjectName('quick')
        ql = QHBoxLayout(quick)
        ql.setContentsMargins(0, 2, 8, 2)
        ql.setSpacing(5)

        def qbtn(text, fn, tip, wide=False, primary=False, prefix=''):
            """text/tip: deutsche Quelltexte (Symbole ohne Übersetzung bei wide=False); prefix: Symbol vor dem Text."""
            b = QPushButton()
            self._tr(lambda: (b.setText(prefix + (t(text) if wide else text)), b.setToolTip(t(tip)), self._fit_quick_button(b, wide)))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(28)
            if not wide:
                b.setFixedWidth(32)
                b.setProperty('narrow', True)
                f = b.font()
                f.setPointSizeF(12)
                b.setFont(f)
            if primary:
                b.setObjectName('primary')
            b.clicked.connect(lambda _=False: fn())
            ql.addWidget(b)
            return b

        def sep():
            s = QFrame()
            s.setObjectName('sep')
            s.setFixedSize(1, 20)
            ql.addSpacing(4)
            ql.addWidget(s)
            ql.addSpacing(4)
        self.btn_undo = qbtn('↶', self.cmd_undo, N_('Rückgängig (Strg+Z oder Rücktaste)'))
        self.btn_redo = qbtn('↷', self.cmd_redo, N_('Wiederholen (Strg+Y)'))
        self.btn_snap = qbtn(N_('Einrasten'), self.cmd_toggle_snap, N_('Einrasten an Sektormitte, Trennlinie Innen/Außen (Achse) und '
                             'Nachbarzeichnungen – S; beim Ziehen Alt halten = frei'), True, prefix='⌖ ')
        self.btn_snap.setObjectName('toggle')
        self.btn_snap.setCheckable(True)
        self.btn_snap.setChecked(bool(self.state.snap))
        sep()
        self.btn_import_vorlage = qbtn(N_('Vorzeichnung'), lambda: self.cmd_import('vorlage'),
                                       N_('Gescannte Bleistiftzeichnung als Vorlage zum Nachzeichnen laden'), True, prefix='＋ ')
        self.btn_import_foto = qbtn(N_('Foto'), lambda: self.cmd_import('foto'), N_('Fundfoto auf die Tafel setzen'), True, prefix='＋ ')
        sep()
        self.btn_export = qbtn(N_('Exportieren'), lambda: self.cmd_export('svg'), N_('Tafel exportieren (SVG / PNG / JPG)'), True, True)
        ql.addSpacing(4)
        self.btn_lang = self._build_lang_button()
        ql.addWidget(self.btn_lang)
        self._quick = quick
        mb.setCornerWidget(quick, Qt.Corner.TopRightCorner)

    def _fit_quick_button(self, b: QPushButton, wide: bool) -> None:
        if wide:
            b.updateGeometry()

    # ----- Sprache der Oberfläche
    def _build_lang_button(self) -> QToolButton:
        """Sprachwahl oben rechts (wie im Browser): Flagge + Sprachkürzel, Menü mit allen Sprachen."""
        b = QToolButton()
        b.setObjectName('lang')
        b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        b.setIconSize(QSize(20, 14))
        b.setFixedHeight(28)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        m = QMenu(b)
        m.setObjectName('langMenu')
        self.lang_actions: dict = {}
        grp = QActionGroup(m)
        grp.setExclusive(True)
        for code, name in I18N.languages():
            a = QAction(flag_icon(code), name, m)
            a.setCheckable(True)
            a.setData(code)
            a.setIconVisibleInMenu(True)
            a.triggered.connect(lambda _=False, code=code: self.set_ui_language(code))
            grp.addAction(a)
            m.addAction(a)
            self.lang_actions[code] = a
        b.setMenu(m)
        self.lang_menu = m

        def upd():
            code = I18N.ui_lang()
            b.setIcon(flag_icon(code))
            b.setText(code.upper())
            b.setToolTip(t('Sprache der Benutzeroberfläche'))
            for c, a in self.lang_actions.items():
                a.setChecked(c == code)
                f = a.font()
                f.setBold(c == code)                 # aktuelle Sprache fett
                a.setFont(f)
        self._tr(upd)
        return b

    def set_ui_language(self, code: str) -> bool:
        """Sprache der Oberfläche umschalten (alle offenen Fenster folgen über I18N.add_listener)."""
        return I18N.set_ui_lang(code)

    def _on_language(self, _code: str) -> None:
        if not self._closing:
            self.retranslate()

    def retranslate(self) -> None:
        """Alle Beschriftungen neu setzen – Dokument, Auswahl, Werkzeug und Verlauf bleiben unberührt."""
        if getattr(self, '_quick_compact', False):
            self._set_quick_compact(False)          # volle Texte neu setzen lassen; _fit_menubar kürzt danach wieder
        for fn in list(self._retr):
            try:
                fn()
            except RuntimeError:
                self._retr.remove(fn)
        self._tab_sig = None
        self._sync_tabs()
        self._sync_warn()
        QTimer.singleShot(0, lambda: (not self._closing) and self._fit_tabs())   # Reiterbreite erst nach dem Neuzeichnen der Schrift stimmen
        self._toast.hide()                                                           # alte Meldung wäre noch in der vorigen Sprache
        self._sync_title()
        self._hint.set_full_text(M.status_hint(self.state))
        try:
            self.canvas.update()
        except RuntimeError:
            pass
        self.panel.retranslate()
        dlg = getattr(self, '_export_dlg', None)
        if dlg is not None and _alive(dlg):
            dlg.retranslate()
        self._about_dlgs = [d for d in self._about_dlgs if _alive(d)]
        for d in self._about_dlgs:
            d.retranslate()
        self._quick.adjustSize()
        self.menuBar().updateGeometry()
        self.menuBar().adjustSize()
        self._fit_menubar()

    def _build_central(self) -> None:
        central = QWidget()
        central.setObjectName('central')
        v = QVBoxLayout(central)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        mid = QHBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(0)

        # Werkzeugleiste
        tools = QWidget()
        tools.setObjectName('tools')
        tools.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        tools.setFixedWidth(47)
        tl = QVBoxLayout(tools)
        tl.setContentsMargins(5, 6, 5, 6)
        tl.setSpacing(3)
        self.tool_buttons: dict = {}
        self._tool_group = QButtonGroup(self)
        self._tool_group.setExclusive(True)
        for tool in M.TOOLBAR:
            if tool is None:
                tl.addSpacing(6)
                continue
            b = ToolButton()
            b.setIcon(tool_icon(tool))
            b.setIconSize(QSize(20, 20))
            b.setMinimumSize(36, 24)
            b.setMaximumSize(36, 34)
            b.setCheckable(True)
            self._tr(lambda b=b, tool=tool: b.setToolTip(t(M.TOOL_TITLES[tool])))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, tool=tool: self.set_tool(tool))
            self._tool_group.addButton(b)
            self.tool_buttons[tool] = b
            tl.addWidget(b)
        tl.addStretch(1)
        mid.addWidget(tools)

        # Zeichenfläche + Meldung
        self.stage = QWidget()
        sl = QVBoxLayout(self.stage)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(self.canvas)
        self._toast = QLabel('', self.stage)
        self._toast.setObjectName('toast')
        self._toast.setWordWrap(True)
        self._toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._toast.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._toast.hide()
        self.stage.installEventFilter(self)
        mid.addWidget(self.stage, 1)
        mid.addWidget(self.panel)
        v.addLayout(mid, 1)

        # Fußzeile: Tafel-Reiter + Status
        bottom = QWidget()
        bottom.setObjectName('bottom')
        bottom.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        bottom.setFixedHeight(31)
        bl = QHBoxLayout(bottom)
        bl.setContentsMargins(8, 1, 10, 0)
        bl.setSpacing(16)
        self._tabs_area = QScrollArea()
        self._tabs_area.setObjectName('tabs')
        self._tabs_area.setFrameShape(QFrame.Shape.NoFrame)
        self._tabs_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._tabs_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._tabs_area.setWidgetResizable(True)
        self._tabs_area.setFixedHeight(26)
        self._tabs_area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._tabs_area.viewport().setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._tabs_body = QWidget()
        self._tabs_body.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._tabs_body.setObjectName('tabsBody')
        self._tabs_lay = QHBoxLayout(self._tabs_body)
        self._tabs_lay.setContentsMargins(0, 2, 0, 2)
        self._tabs_lay.setSpacing(3)
        self._tabs_area.setWidget(self._tabs_body)
        self._tabs_area.viewport().installEventFilter(self)
        self.tab_buttons: list = []
        self.btn_add_page = None
        bl.addWidget(self._tabs_area)
        self._warn = QPushButton('')                    # Grenzwarnungen: kleiner orangener Knopf links in der Statusleiste
        self._warn.setObjectName('warn')
        self._warn.setFixedHeight(21)
        self._warn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._warn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._warn.clicked.connect(lambda _=False: self.canvas.warn_click())
        self._warn.hide()
        bl.addWidget(self._warn)
        self._hint = ElideLabel()
        self._hint.setObjectName('status')
        self._hint.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._pos = QLabel('')
        self._pos.setObjectName('status')
        self._pos.setMinimumWidth(104)
        self._pos.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._zoom = QLabel('')
        self._zoom.setObjectName('status')
        self._zoom.setMinimumWidth(46)
        self._zoom.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._credit = QPushButton(CREDIT_TEXT)
        self._credit.setObjectName('credit')
        self._credit.setFlat(True)
        self._credit.setCursor(Qt.CursorShape.PointingHandCursor)
        self._credit.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._tr(lambda: self._credit.setToolTip(t('Lizenz, Gewährleistung, Unterstützung')))
        self._credit.clicked.connect(lambda _=False: self.cmd_about())
        bl.addWidget(self._hint, 1)
        bl.addWidget(self._pos)
        bl.addWidget(self._zoom)
        bl.addWidget(self._credit)
        v.addWidget(bottom)
        self.setCentralWidget(central)

    # ----- Ereignisse
    @staticmethod
    def _typing() -> bool:
        """Fokus in einem Eingabefeld (wie INPUT/TEXTAREA/SELECT im JS)?"""
        return isinstance(QApplication.focusWidget(), _TYPING_WIDGETS)

    def event(self, ev):
        # Beim Tippen gehören Kürzel (außer Strg+O/S) dem Feld, nicht dem Menü – wie im JS.
        if ev.type() == QEvent.Type.ShortcutOverride and self._typing():
            try:
                ks = QKeySequence(ev.keyCombination())
            except Exception:
                ks = None
            if ks is not None and any(ks == k for k in getattr(self, '_guarded_keys', [])):
                ev.accept()
                return True
        return super().event(ev)

    def keyPressEvent(self, e):
        """Fensterweite Tastenkürzel (keydown auf window im JS): an die Zeichenfläche weiterreichen."""
        c = getattr(self, 'canvas', None)
        if c is not None and not self._typing():
            e.accept()
            c.keyPressEvent(e)                       # von der Zeichenfläche abgelehnte Tasten werden dort erneut abgelehnt
            if e.isAccepted():
                return
        super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        c = getattr(self, 'canvas', None)
        if c is not None and not self._typing():
            e.accept()
            c.keyReleaseEvent(e)                       # von der Zeichenfläche abgelehnte Tasten werden dort erneut abgelehnt
            if e.isAccepted():
                return
        super().keyReleaseEvent(e)

    def eventFilter(self, obj, ev):
        if obj is getattr(self, 'stage', None) and ev.type() == QEvent.Type.Resize:
            self._place_toast()
        elif ev.type() == QEvent.Type.Wheel and obj is self._tabs_area.viewport():
            sb = self._tabs_area.horizontalScrollBar()
            d = ev.angleDelta().y() or ev.angleDelta().x()
            sb.setValue(sb.value() - d // 2)
            return True
        return super().eventFilter(obj, ev)

    def showEvent(self, e):
        super().showEvent(e)
        if self._first_show:
            self._first_show = False
            QTimer.singleShot(0, self._first_fit)
            QTimer.singleShot(250, self._late_fit)

    def _first_fit(self) -> None:
        self._safe_fit()
        self._fit_view = dict(getattr(self.canvas, 'view', {}) or {})

    def _late_fit(self) -> None:
        """Zweites Einpassen nach dem Aufbau des Fensters – nur, wenn die Ansicht seither nicht verändert wurde."""
        if getattr(self, '_fit_view', None) == dict(getattr(self.canvas, 'view', {}) or {}):
            self._safe_fit()

    def _safe_fit(self) -> None:
        if not self._closing:
            try:
                self.canvas.fit()
            except RuntimeError:
                pass

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and any(u.isLocalFile() for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if not paths:
            return
        e.acceptProposedAction()
        QTimer.singleShot(0, lambda: self._handle_drop(paths))

    def _handle_drop(self, paths: list) -> None:
        if paths[0].lower().endswith(('.json', '.scherben')):
            if self._may_discard():
                self.open_path(paths[0])
            return
        for p in paths:
            if p.lower().endswith(('.dxf', '.dwg')):
                self.import_dxf(p)
        paths = [p for p in paths if not p.lower().endswith(('.dxf', '.dwg'))]
        if not paths:
            return
        box = QMessageBox(QMessageBox.Icon.Question, t('Bild importieren'),
                          t('{n} Datei(en): als Vorzeichnung zum Nachzeichnen oder als Fundfoto für die Tafel?', n=len(paths)),
                          QMessageBox.StandardButton.NoButton, self)
        box.addButton(t('Abbrechen'), QMessageBox.ButtonRole.RejectRole)
        foto = box.addButton(t('Foto'), QMessageBox.ButtonRole.ActionRole)
        vorl = box.addButton(t('Vorzeichnung'), QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(vorl)
        box.exec()
        role = 'foto' if box.clickedButton() is foto else 'vorlage' if box.clickedButton() is vorl else None
        if role:
            self.import_paths(paths, role, ask_dpi=self.prompt_dpi)

    def closeEvent(self, e):
        if self._closing:
            e.accept()
            return
        try:
            if self.canvas.is_pen_active():
                self.canvas.finish_pen()
        except RuntimeError:
            pass
        discard = False
        if self.is_modified():
            r = self.ask_unsaved()
            if r == 'cancel' or (r == 'save' and not self.cmd_save()):
                e.ignore()
                return
            discard = r == 'discard'
        self._autosave_timer.stop()
        if self.autosave_path:
            if discard:
                delete_autosave(self.autosave_path)
            else:
                self.autosave_now()
        self._closing = True
        I18N.remove_listener(self._on_language)
        self.panel.detach()
        if self._on_state in self.state.on_change:
            self.state.on_change.remove(self._on_state)
        e.accept()

    # ----- Abgleich Oberfläche <-> Zustand
    def _doc_key(self) -> str | None:
        """Aktueller Verlaufsstand ohne die Tafel-Position (zum Vergleich mit dem gespeicherten Stand)."""
        s = self.state
        if not (0 <= s.hidx < len(s.history)):
            return None
        h = s.history[s.hidx]
        return h[:h.rfind(',"pi":')]

    def is_modified(self) -> bool:
        """Ungespeicherte Änderungen gegenüber der Projektdatei (bzw. dem neuen leeren Projekt)?"""
        return self._saved_key is None or self._doc_key() != self._saved_key

    def _mark_saved(self) -> None:
        self._saved_key = self._doc_key()

    def _on_state(self, reason: str) -> None:
        if self._closing:
            return
        try:
            self.canvas.update()
            self._sync_ui()
            if reason == 'live':
                self._hint.set_full_text(M.status_hint(self.state))
        except RuntimeError:
            pass

    def _sync_ui(self, *_a) -> None:
        s = self.state
        can_u, can_r = s.can_undo(), s.can_redo()
        self.act_undo.setEnabled(can_u)
        self.btn_undo.setEnabled(can_u)
        self.act_redo.setEnabled(can_r)
        self.btn_redo.setEnabled(can_r)
        self._sync_tabs()
        self._sync_tool()
        self._sync_title()
        self._sync_warn()
        if s.dirty and self.autosave_path and not self._closing:
            self._autosave_timer.start()

    def _sync_title(self) -> None:
        s = self.state
        name = os.path.basename(s.file_path) if s.file_path else t('Unbenannt')
        self.setWindowTitle(f'{name}[*] – {APP_NAME}')
        self.setWindowModified(self.is_modified())

    def _sync_warn(self) -> None:
        """Warnknopf: „⚠︎ N“ (Textzeichen), Tooltip eine Zeile je Warnung; verborgen ohne Warnungen (updateWarnUI im JS)."""
        ws = self.state.warnings
        self._warn.setVisible(bool(ws))
        if ws:
            self._warn.setText('⚠︎ %d' % len(ws))
            self._warn.setToolTip('\n'.join(M.warn_label(self.state, w) for w in ws) + '\n'
                                  + t('Klick: betroffene Linie markieren (erlaubt bleibt es trotzdem)'))

    def _sync_tool(self, *_a) -> None:
        b = self.tool_buttons.get(self.state.tool)
        if b and not b.isChecked():
            b.setChecked(True)

    def _sync_tabs(self) -> None:
        s = self.state
        sig = (tuple(p.get('number') for p in s.doc['pages']), s.pi)
        if sig == self._tab_sig:
            return
        self._tab_sig = sig
        while self._tabs_lay.count():
            it = self._tabs_lay.takeAt(0)
            w = it.widget()
            if w:
                w.hide()
                w.deleteLater()
        self.tab_buttons = []
        for i, pg in enumerate(s.doc['pages']):
            b = QPushButton(t('Tafel {n}', n=pg.get('number')))
            b.setObjectName('tab')
            b.setCheckable(True)
            b.setChecked(i == s.pi)
            b.setFixedHeight(22)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, i=i: self.switch_page(i))
            self._tabs_lay.addWidget(b)
            self.tab_buttons.append(b)
        add = QPushButton('＋')
        add.setObjectName('tab')
        add.setToolTip(t('Neue Tafel'))
        add.setFixedHeight(22)
        add.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.clicked.connect(lambda _=False: self.add_page())
        self._tabs_lay.addWidget(add)
        self.btn_add_page = add
        self._fit_tabs()
        QTimer.singleShot(0, lambda: (not self._closing) and self._show_current_tab())

    def _fit_tabs(self) -> None:
        """Reiterleiste so breit wie nötig, höchstens 45 % der Fensterbreite (dann mit dem Mausrad rollen)."""
        for b in self.tab_buttons + ([self.btn_add_page] if self.btn_add_page else []):
            b.ensurePolished()
        self._tabs_lay.invalidate()
        need = self._tabs_lay.minimumSize().width() + 2
        self._tabs_body.setMinimumWidth(need)
        self._tabs_area.setFixedWidth(min(need, max(120, int(self.width() * 0.45))))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, 'btn_add_page', None) is not None and not self._closing:
            self._fit_tabs()
        if getattr(self, '_quick', None) is not None and not self._closing:
            self._fit_menubar()

    # ----- Menüleiste: alle fünf Menüs sichtbar halten
    _QUICK_SHORT = ('btn_snap', 'btn_import_vorlage', 'btn_import_foto')

    def _menus_width(self) -> int:
        """Platzbedarf der Menütitel (Text + QSS-Polster 2 × 10 px + Abstand) samt Rand der Menüleiste."""
        mb = self.menuBar()
        fm = mb.fontMetrics()
        sp = mb.style().pixelMetric(QStyle.PixelMetric.PM_MenuBarItemSpacing, None, mb)
        w = 8 + 2 * mb.style().pixelMetric(QStyle.PixelMetric.PM_MenuBarHMargin, None, mb)
        for a in mb.actions():
            if a.isVisible():
                w += fm.size(int(Qt.TextFlag.TextShowMnemonic), a.text()).width() + 20 + sp
        return w

    def _set_quick_compact(self, on: bool) -> None:
        """Schnellleiste kompakt: Einrasten/Vorzeichnung/Foto nur mit ihrem Symbol (Tooltip bleibt)."""
        for name in self._QUICK_SHORT:
            b = getattr(self, name)
            was = bool(b.property('compact'))
            if on and not was:
                b.setProperty('fullText', b.text())
                b.setText(b.text().split(' ', 1)[0])
                b.setFixedWidth(32)
            elif not on and was:
                if b.property('fullText'):
                    b.setText(b.property('fullText'))
                b.setMinimumWidth(0)
                b.setMaximumWidth(16777215)
            b.setProperty('compact', on)
        self._quick_compact = on

    def _fit_menubar(self) -> None:
        """Wie im Browser: Schriftzug bis 1100 px Breite ausblenden; reicht der Platz dann noch nicht für alle Menüs,
        die Schnellleiste verkürzen (sonst verschwände „Hilfe“ hinter dem »-Knopf). Bei genug Platz wieder voll."""
        mb = self.menuBar()
        self._brand.setVisible(self.width() > 1100)
        self._set_quick_compact(False)
        brand_w = self._brand.sizeHint().width() if self.width() > 1100 else 0
        need = self._menus_width() + brand_w + self._quick.sizeHint().width() + 12
        if need > self.width():
            self._set_quick_compact(True)
        self._quick.adjustSize()
        QApplication.sendEvent(mb, QResizeEvent(mb.size(), mb.size()))     # Ecken-Widgets neu anordnen

    def _show_current_tab(self) -> None:
        try:
            self._fit_tabs()
            if 0 <= self.state.pi < len(self.tab_buttons):
                self._tabs_area.ensureWidgetVisible(self.tab_buttons[self.state.pi], 30, 0)
        except RuntimeError:
            pass

    def _on_cursor(self, x: float, y: float) -> None:
        self._pos.setText(f'{M.de(x, 1)} / {M.de(y, 1)} mm')

    def _on_zoom(self, percent: float) -> None:
        self._zoom.setText(f'{int(round(percent))} %')

    def _after(self, panel_force: bool = False) -> None:
        """Nach Modelländerungen von außen: neu zeichnen, Leisten abgleichen."""
        self.canvas.refresh()
        self._sync_ui()
        self.panel.request_refresh(panel_force)
        self._hint.set_full_text(M.status_hint(self.state))

    # ----- Meldung
    def show_toast(self, msg: str, ms: int = 3200) -> None:
        """Kurze Meldung unten in der Mitte der Zeichenfläche."""
        if not msg:
            return
        self.last_toast = msg
        self.toast_log.append(msg)
        del self.toast_log[:-50]
        self._toast.setText(msg)
        self._place_toast()
        self._toast.show()
        self._toast.raise_()
        self._toast_timer.start(int(ms or 3200))

    def _place_toast(self) -> None:
        t = self._toast
        if not t.text():
            return
        maxw = max(160, int(self.stage.width() * 0.7))
        fm = QFontMetrics(t.font())
        w = min(maxw, fm.horizontalAdvance(t.text()) + 34)
        t.setFixedWidth(w)
        t.setFixedHeight(t.heightForWidth(w))
        t.move((self.stage.width() - w) // 2, self.stage.height() - t.height() - 18)

    # ----- Rückfragen (in Tests ersetzbar)
    def ask(self, title: str, text: str, buttons: list) -> str | None:
        """buttons = [(wert, text), …]; der letzte ist die Vorgabe. Liefert den Wert (None beim Schließen)."""
        box = QMessageBox(QMessageBox.Icon.Question, title, text, QMessageBox.StandardButton.NoButton, self)
        made = []
        for i, (val, label) in enumerate(buttons):
            role = QMessageBox.ButtonRole.RejectRole if not val else QMessageBox.ButtonRole.AcceptRole
            b = box.addButton(label, role)
            made.append((b, val))
            if i == len(buttons) - 1:
                box.setDefaultButton(b)
        box.exec()
        for b, val in made:
            if box.clickedButton() is b:
                return val or None
        return None

    def ask_unsaved(self) -> str:
        """'save' | 'discard' | 'cancel'."""
        name = os.path.basename(self.state.file_path) if self.state.file_path else ''
        box = QMessageBox(QMessageBox.Icon.Warning, APP_NAME, t('„{name}“ enthält ungespeicherte Änderungen.', name=name) if name
                          else t('Das Projekt enthält ungespeicherte Änderungen.'), QMessageBox.StandardButton.NoButton, self)
        box.setInformativeText(t('Sollen die Änderungen gespeichert werden?'))
        cancel = box.addButton(t('Abbrechen'), QMessageBox.ButtonRole.RejectRole)
        disc = box.addButton(t('Verwerfen'), QMessageBox.ButtonRole.DestructiveRole)
        save = box.addButton(t('Speichern'), QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(save)
        box.setEscapeButton(cancel)
        box.exec()
        return 'save' if box.clickedButton() is save else 'discard' if box.clickedButton() is disc else 'cancel'

    def _may_discard(self) -> bool:
        """Vor Neu/Öffnen: ungespeicherte Änderungen sichern lassen."""
        if not self.is_modified():
            return True
        r = self.ask_unsaved()
        return r == 'discard' or (r == 'save' and self.cmd_save())

    def prompt_dpi(self, name: str) -> float:
        text, _ok = QInputDialog.getText(self, t('Scan-Auflösung'),
                                         t('„{name}“ enthält keine Scan-Auflösung.\nMit wie viel dpi wurde gescannt? (bestimmt die Originalgröße)',
                                           name=name), QLineEdit.EchoMode.Normal, '300')
        return M.num(text, 300) or 300

    def _start_dir(self) -> str:
        if self._last_dir and os.path.isdir(self._last_dir):
            return self._last_dir
        d = QSettings().value('lastDir', '')
        if d and os.path.isdir(str(d)):
            return str(d)
        if self.state.file_path:
            return os.path.dirname(self.state.file_path)
        return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)

    def _remember_dir(self, path: str) -> None:
        d = path if os.path.isdir(path) else os.path.dirname(path)
        if d:
            self._last_dir = d
            QSettings().setValue('lastDir', d)

    # ----- Werkzeug / Tafeln
    def set_tool(self, name: str) -> None:
        self.canvas.set_tool(name)
        self._sync_tool()
        self.panel.request_refresh(False)
        self._hint.set_full_text(M.status_hint(self.state))
        self.canvas.setFocus()

    def switch_page(self, i: int) -> None:
        if self.canvas.is_pen_active():
            self.canvas.finish_pen()
        M.switch_page(self.state, i)
        self.canvas.page_changed()
        self._tab_sig = None
        self._after(True)
        self.canvas.setFocus()

    def add_page(self) -> dict:
        if self.canvas.is_pen_active():
            self.canvas.finish_pen()
        pg = M.add_page(self.state)
        self.canvas.page_changed()
        self._after(True)
        self.canvas.setFocus()
        return pg

    # ----- Projekt
    def new_project(self) -> None:
        M.new_project(self.state)
        self._mark_saved()
        self.canvas.page_changed()
        self._safe_fit()
        self._after(True)

    def _check_doc(self) -> None:
        """Dokument einmal probeweise auswerten (Sektoren, Beschriftungen); wirft bei Defekten."""
        for pg in self.state.doc['pages']:
            M.layout(pg)
            for o in pg['objs']:
                if o.get('type') == 'item':
                    M.label_text(pg, o)
                    M.item_bbox(o, True)

    def open_path(self, path: str) -> bool:
        """Projektdatei laden (ohne Rückfragen). False + Meldung, wenn es kein Projekt ist."""
        s = self.state
        old = (s.doc, s.pi, s.sel, s.history, s.hidx, s.dirty, dict(s.assets))
        try:
            with open(path, encoding='utf-8-sig') as fh:
                data = json.load(fh)
            M.load_project(s, data)
        except Exception:
            self.show_toast(t(M.NOT_A_PROJECT))
            return False
        try:
            self._check_doc()
        except Exception:
            s.doc, s.pi, s.sel, s.history, s.hidx, s.dirty, s.assets = old
            self.canvas.page_changed()
            self._after(True)
            self.show_toast(t(M.NOT_A_PROJECT))
            return False
        self.state.file_path = os.path.abspath(path)
        self._mark_saved()
        self.canvas.page_changed()
        self._safe_fit()
        self._after(True)
        self.show_toast(t('Projekt geöffnet: {name}', name=os.path.basename(path)))
        return True

    def save_to(self, path: str) -> bool:
        """Projekt nach `path` schreiben (Format wie die Browser-Fassung)."""
        try:
            if self.canvas.is_pen_active():
                self.canvas.finish_pen()
            _write_text(path, M.project_json(self.state))
        except (OSError, KeyError, TypeError, ValueError, AttributeError) as e:
            self.show_toast(t('Speichern fehlgeschlagen: {msg}', msg=str(e)), 6000)
            return False
        self.state.file_path = os.path.abspath(path)
        self._mark_saved()
        self._sync_ui()
        if self.autosave_path:
            self.autosave_now()
        self.show_toast(t('Gespeichert: {name}', name=os.path.basename(path)))
        return True

    # ----- Autosave
    def autosave_now(self) -> bool:
        """Arbeitsstand sofort sichern (sonst 0,8 s nach der letzten Änderung)."""
        if not self.autosave_path:
            return False
        timer = getattr(self, '_autosave_timer', None)
        if timer is not None:
            timer.stop()                         # jetzt gesichert – keine zweite, verspätete Sicherung
        try:
            write_autosave(self.state, self.autosave_path, self.is_modified())
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            return False
        self.state.dirty = False
        return True

    def _load_autosave_into_state(self) -> bool:
        data = read_autosave(self.autosave_path) if self.autosave_path else None
        if not data:
            return False
        try:
            M.load_project(self.state, data)
        except Exception:
            return False
        info = data.get('autosave') or {}
        fp = info.get('filePath')
        self.state.file_path = fp if fp and os.path.exists(fp) else None
        pi = info.get('pi')
        if isinstance(pi, int) and 0 <= pi < len(self.state.doc['pages']):
            self.state.pi = pi
            self.state.reset_history()
            self.state.commit()
        modified = info.get('modified', True) or not self.state.file_path
        pristine = not any(p.get('objs') for p in self.state.doc['pages']) and len(self.state.doc['pages']) == 1 and not self.state.file_path
        if modified and not pristine:
            self._saved_key = None
        else:
            self._mark_saved()
        self.state.dirty = False
        return True

    def restore_autosave(self) -> bool:
        """Gesicherten Arbeitsstand in das laufende Fenster laden."""
        if not self._load_autosave_into_state():
            return False
        self.canvas.page_changed()
        self._safe_fit()
        self._after(True)
        return True

    # ----- Bilder importieren
    def import_paths(self, paths: list, role: str, dpi_override: float | None = None, ask_dpi=None, at: dict | None = None,
                     target_item_id: str | None = None) -> list:
        """Bilddateien als Vorzeichnung ('vorlage') oder Foto ('foto') auf die aktuelle Tafel setzen.
        dpi_override: Auflösung für Vorzeichnungen ohne dpi-Angabe; ask_dpi(name) -> dpi fragt stattdessen nach.
        target_item_id: statt neuer Funde als Teile dieses Fundes einsetzen (mittig auf seinem Inhalt, Direktauswahl).
        Liefert die neuen Funde (bzw. mit Ziel die eingesetzten Bilder)."""
        if self.canvas.is_pen_active():
            self.canvas.finish_pen()
        tgt = self.state.obj_by_id(target_item_id) if target_item_id else None
        if tgt is not None and tgt.get('type') == 'item':
            return self._import_into(paths, role, tgt, dpi_override, ask_dpi)
        items, last_id, n = [], None, 0
        if at is None:
            try:
                cx, cy = self.canvas.view_center()
                at = {'x': float(cx), 'y': float(cy)}
            except Exception:
                at = None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for path in paths:
                name = os.path.basename(path)
                try:
                    info = I.import_image(path)
                    dpi = dpi_override
                    if role == 'vorlage' and not info.get('dpi_trusted') and dpi is None and ask_dpi is not None:
                        QApplication.restoreOverrideCursor()
                        try:
                            dpi = ask_dpi(name)
                        finally:
                            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                    res = I.add_image_item_ex(self.state, info, role, at, dpi, n)
                    items.append(res['item'])
                    last_id = res['item']['id']
                    n += 1
                    self.show_toast(res['message'], 3200 if res['known'] else 6000)
                except Exception as e:                      # unlesbare Datei u. Ä.
                    self.show_toast(t('„{name}“: {msg}', name=name, msg=t(str(e) or 'Bild kann nicht gelesen werden')), 6000)
        finally:
            QApplication.restoreOverrideCursor()
        if last_id:
            M.finish_import(self.state, last_id, role)
            self.canvas.set_tool(self.state.tool)
            self._after(True)
        return items

    def _import_into(self, paths: list, role: str, tgt: dict, dpi_override, ask_dpi) -> list:
        imgs = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for k, path in enumerate(paths):
                name = os.path.basename(path)
                try:
                    info = I.import_image(path)
                    dpi = dpi_override
                    if not info.get('dpi_trusted') and dpi is None and ask_dpi is not None:
                        QApplication.restoreOverrideCursor()
                        try:
                            dpi = ask_dpi(name)
                        finally:
                            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
                    aid = M.uid()
                    while aid in self.state.assets:
                        aid = M.uid()
                    self.state.assets[aid] = M.Asset(info['data_url'], info['width'], info['height'])
                    imgs.append(M.place_image_in_item(self.state, tgt, aid, info['width'], info['height'], info.get('name') or name, role,
                                                      info.get('dpi') if info.get('dpi_trusted') else None, dpi, k))
                except Exception as e:                      # unlesbare Datei u. Ä.
                    self.show_toast(t('„{name}“: {msg}', name=name, msg=t(str(e) or 'Bild kann nicht gelesen werden')), 6000)
        finally:
            QApplication.restoreOverrideCursor()
        msg = M.finish_import_into(self.state, tgt)
        self.canvas.set_tool(self.state.tool)
        self._after(True)
        self.show_toast(msg, 6000)
        return imgs

    # ----- DXF (CAD)
    def export_dxf(self, path: str) -> bool:
        """Wie exportDxf im Browser: gewählte Funde in Originalgröße, sonst die ganze Tafel im Papiermaß, nach path
        schreiben. Liefert False, wenn nichts zu exportieren war oder das Schreiben scheiterte."""
        if self.canvas.is_pen_active():
            self.canvas.finish_pen()
        r = M.dxf_export_data(self.state)
        if r['empty']:
            self.show_toast(t('Nichts zu exportieren.'))
            return False
        try:
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(DXF.build(r['data']))
        except OSError as e:
            self.show_toast(t('Export fehlgeschlagen: {msg}', msg=str(e) or type(e).__name__), 6000)
            return False
        self.show_toast(M.dxf_export_message(os.path.basename(path), r['real'], r['skipped_img']), 6000)
        return True

    def cmd_export_dxf(self) -> None:
        if self.canvas.is_pen_active():
            self.canvas.finish_pen()
        r = M.dxf_export_data(self.state)
        if r['empty']:
            self.show_toast(t('Nichts zu exportieren.'))
            return
        name = M.dxf_export_name(self.state, r['real'])
        path, _f = QFileDialog.getSaveFileName(self, bare(t('Exportieren als DXF (CAD)…')), os.path.join(self._start_dir(), name),
                                               'DXF (*.dxf)')
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += '.dxf'
        self._remember_dir(path)
        self.export_dxf(path)

    def import_dxf(self, path: str) -> dict | None:
        """Wie importDxf im Browser: DWG -> Hinweis; DXF lesen (UTF-8, sonst Windows-1252) und als neuen Fund in der
        Ansichtsmitte im Maßstab der Tafel anlegen, Texte als Textobjekte. Liefert den neuen Fund oder None."""
        name = os.path.basename(path)
        try:
            with open(path, 'rb') as f:
                data = f.read()
        except OSError as e:
            self.show_toast('„' + name + '“: ' + (str(e) or type(e).__name__), 6000)
            return None
        if M.is_dwg(data[:16], name):
            self.ask(t('DWG-Datei'), t('DWG ist ein geschlossenes Autodesk-Format, das sich nicht zuverlässig direkt lesen lässt. Bitte in '
                                       'AutoCAD „Speichern unter → DXF“ wählen (oder mit dem kostenlosen ODA File Converter umwandeln) und die '
                                       'DXF-Datei öffnen.'), [('ok', t('Verstanden'))])
            return None
        if self.canvas.is_pen_active():
            self.canvas.finish_pen()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)          # große Zeichnungen brauchen einige Sekunden
        try:
            try:
                res = DXF.parse(M.dxf_decode(data))
            except Exception as e:
                self.show_toast('„' + name + '“: ' + (str(e) or type(e).__name__), 6000)
                return None
            try:
                cx, cy = self.canvas.view_center()
                center = {'x': float(cx), 'y': float(cy)}
            except Exception:
                center = {'x': M.PAGE['w'] / 2, 'y': M.PAGE['h'] / 2}
            r = M.dxf_place(self.state, res, name, center)
            if r is None:
                self.show_toast(t('In „{name}“ wurden keine lesbaren Linien gefunden.', name=name), 6000)
                return None
            self.canvas.set_tool('select')
            self._after(True)
        finally:
            QApplication.restoreOverrideCursor()
        self.show_toast(r['message'], 8000)
        return r['item']

    def cmd_import_dxf(self) -> None:
        path, _f = QFileDialog.getOpenFileName(self, bare(t('DXF/DWG importieren…')), self._start_dir(), 'DXF / DWG (*.dxf *.dwg)')
        if path:
            self._remember_dir(path)
            self.import_dxf(path)

    # ----- Export
    def export_pages(self, fmt: str, target: str, dpi: int = 300, vorlagen: bool = False, bg: bool = True, all_pages: bool = False) -> list:
        """Aktuelle Tafel (oder alle) als 'svg' | 'png' | 'jpg' schreiben. target = Ordner (Name Tafel_<n>.<fmt>) oder,
        für eine einzelne Tafel, auch ein Dateipfad. Liefert die geschriebenen Dateien."""
        s = self.state
        fmt = fmt.lower()
        if self.canvas.is_pen_active():
            self.canvas.finish_pen()
        pages = list(s.doc['pages']) if all_pages else [s.page()]
        written: list = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for pg in pages:
                if all_pages or os.path.isdir(target):
                    base, k = R.export_name(pg), 1
                    path = os.path.join(target, f'{base}.{fmt}')
                    while path in written:
                        k += 1
                        path = os.path.join(target, f'{base}_{k}.{fmt}')
                else:
                    path = target
                try:
                    if fmt == 'svg':
                        R.export_svg(path, s, pg, vorlagen=vorlagen, bg=bg)
                    elif fmt == 'png':
                        if not R.export_png(path, s, pg, dpi=dpi, vorlagen=vorlagen, bg=bg):
                            raise RuntimeError(t('Bild zu groß'))
                    elif fmt in ('jpg', 'jpeg'):
                        if not R.export_jpg(path, s, pg, dpi=dpi, vorlagen=vorlagen):
                            raise RuntimeError(t('Bild zu groß'))
                    else:
                        raise ValueError(t('Unbekanntes Format: {fmt}', fmt=fmt))
                except Exception as e:
                    self.show_toast(t('Export fehlgeschlagen: {msg}', msg=str(e) or type(e).__name__), 6000)
                    return written
                written.append(path)
        finally:
            QApplication.restoreOverrideCursor()
        self.show_toast(t('{n} Tafeln exportiert', n=len(pages)) if len(pages) > 1 else t('Tafel {n} exportiert', n=s.page()['number']))
        return written

    # ----- Befehle (Menü, Schnellleiste, Kürzel)
    def cmd_new(self) -> None:
        if self.ask(t('Neues Projekt'), t('Alle Tafeln des aktuellen Projekts werden verworfen (vorher speichern!).'),
                    [('', t('Abbrechen')), ('ok', t('Neu beginnen'))]):
            self.new_project()

    def cmd_open(self) -> None:
        if not self._may_discard():
            return
        path, _f = QFileDialog.getOpenFileName(self, bare(t('Projekt öffnen…')), self._start_dir(), project_filter())
        if path:
            self._remember_dir(path)
            self.open_path(path)

    def cmd_save(self) -> bool:
        if self.state.file_path:
            return self.save_to(self.state.file_path)
        return self.cmd_save_as()

    def cmd_save_as(self) -> bool:
        start = self.state.file_path or os.path.join(self._start_dir(), DEFAULT_PROJECT_NAME)
        path, _f = QFileDialog.getSaveFileName(self, t('Projekt speichern'), start, project_filter())
        if not path:
            return False
        if not path.lower().endswith(('.json', '.scherben')):
            path += '.scherben.json'
        self._remember_dir(path)
        return self.save_to(path)

    def cmd_import(self, role: str) -> None:
        target = None
        it = self.state.sel_item() if role == 'vorlage' else None
        if it:                                   # Vorzeichnung in den gewählten Fund (z. B. die zugehörige Bodenscherbe)?
            w = self.ask(t('Vorzeichnung importieren'),
                         t('In den ausgewählten Fund {no} einfügen (z. B. die Skizze der zugehörigen Bodenscherbe) oder einen neuen Fund '
                           'beginnen?', no=it.get('no') or t('(ohne Nr.)')),
                         [('', t('Abbrechen')), ('neu', t('Neuer Fund')), ('fund', t('In den Fund'))])
            if not w:
                return
            if w == 'fund':
                target = it['id']
        title = bare(t('Vorzeichnung importieren…') if role == 'vorlage' else t('Foto importieren…'))
        paths, _f = QFileDialog.getOpenFileNames(self, title, self._start_dir(), image_filter())
        if paths:
            self._remember_dir(paths[0])
            self.import_paths(paths, role, ask_dpi=self.prompt_dpi, target_item_id=target)

    def export_dialog(self, fmt: str = 'svg') -> ExportDialog:
        """Ein Exportdialog je Sitzung: Auflösung/Optionen bleiben erhalten, nur das Format wird gesetzt (wie im JS)."""
        dlg = getattr(self, '_export_dlg', None)
        if dlg is None:
            dlg = self._export_dlg = ExportDialog(fmt, self)
        else:
            dlg.set_format(fmt)
        return dlg

    def cmd_export(self, fmt: str = 'svg') -> None:
        dlg = self.export_dialog(fmt)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        o = dlg.values()
        if o['all_pages']:
            target = QFileDialog.getExistingDirectory(self, t('Zielordner für die Tafeln'), self._start_dir())
        else:
            name = R.export_name(self.state.page()) + '.' + o['fmt']
            filt = {'svg': 'SVG (*.svg)', 'png': 'PNG (*.png)', 'jpg': 'JPG (*.jpg *.jpeg)'}[o['fmt']]
            target, _f = QFileDialog.getSaveFileName(self, t('Tafel exportieren'), os.path.join(self._start_dir(), name), filt)
            if target and not os.path.splitext(target)[1]:
                target += '.' + o['fmt']
        if not target:
            return
        self._remember_dir(target)
        self.export_pages(o['fmt'], target, o['dpi'], o['vorlagen'], o['bg'], o['all_pages'])

    def cmd_undo(self) -> None:
        self.canvas.undo()
        self._after(False)

    def cmd_redo(self) -> None:
        self.canvas.redo()
        self._after(False)

    def cmd_copy(self) -> None:
        M.copy_selection(self.state)

    def cmd_cut(self) -> None:
        M.cut(self.state)
        self._after(True)

    def cmd_paste(self) -> None:
        msg = M.paste_clipboard(self.state, 4)
        if msg:
            self.show_toast(msg)
        self._after(True)

    def cmd_paste_in_place(self) -> None:
        """Strg+Umschalt+V: an der Originalposition einfügen (auch auf einer anderen Tafel)."""
        msg = M.paste_clipboard(self.state, 0)
        if msg:
            self.show_toast(msg)
        self._after(True)

    def replace_image(self, item: dict, child: dict, path: str) -> str:
        """Bild child des Fundes item durch eine überarbeitete Fassung (Datei path) an gleicher Stelle ersetzen."""
        return self.panel.replace_image(item, child, path)

    def cmd_duplicate(self) -> None:
        msg = M.duplicate(self.state)
        if msg:
            self.show_toast(msg)
        self._after(True)

    def cmd_delete(self) -> None:
        M.delete_selection(self.state)
        self._after(True)

    def cmd_select_all(self) -> None:
        M.select_all(self.state)
        self.canvas.set_tool('select')
        self._after(False)

    def cmd_order(self, front: bool) -> None:
        M.order(self.state, front)
        self._after(True)

    def cmd_new_item(self) -> None:
        if self.canvas.is_pen_active():
            self.canvas.finish_pen()
        self.show_toast(M.new_item(self.state))
        self._after(False)

    def build_vessel(self, dia_cm: float | None = None) -> str:
        """Gefäß ergänzen für den ausgewählten Fund (dia_cm setzt vorher den Randdurchmesser). Liefert die Meldung."""
        it = self.state.sel_item()
        if not it:
            msg = t('Bitte zuerst einen Fund auswählen.')
            self.show_toast(msg)
            return msg
        if dia_cm is not None:
            it['dia'] = dia_cm
        try:
            msg = M.build_vessel(self.state, it)
        except ValueError as e:
            msg = str(e)
        self.show_toast(msg)
        self._after(True)
        return msg

    def cmd_vessel(self) -> None:
        it = self.state.sel_item()
        if not it:
            self.show_toast(t('Bitte zuerst einen Fund auswählen.'))
            return
        dia = None
        if not ((M.num(it.get('dia'), 0) or 0) > 0):
            text, ok = QInputDialog.getText(self, t('Gefäß ergänzen'), t('Randdurchmesser in cm:'))
            if not ok:
                return
            dia = M.num(text, 0)
        self.build_vessel(dia)

    def cmd_transform(self, kind: str, deg: float = 0) -> None:
        """Fund-Menü: spiegeln/drehen wirkt auf das gewählte Teil (Direktauswahl) oder die ganze Auswahl."""
        if not self.state.sel_objs():
            return
        if kind == 'flip':
            M.cmd_flip_h(self.state)
        elif kind == 'flipV':
            M.cmd_flip_v(self.state)
        else:
            M.cmd_rotate(self.state, deg)
        self._after(True)

    def cmd_fit(self) -> None:
        self.canvas.fit()

    def cmd_zoom_100(self) -> None:
        self.canvas.zoom_100()

    def cmd_zoom_selection(self) -> None:
        self.canvas.zoom_selection()

    def cmd_toggle_vorlagen(self) -> None:
        self.show_toast(M.toggle_vorlagen(self.state))
        self._after(True)

    def help_dialog(self) -> 'HelpDialog':
        dlg = HelpDialog(self)
        self._about_dlgs = [d for d in self._about_dlgs if _alive(d)] + [dlg]
        return dlg

    def cmd_help(self) -> None:
        self.help_dialog().exec()

    def about_dialog(self) -> 'AboutDialog':
        """Dialog „Über PotteryDrawer / Lizenz“ (nicht modal geöffnet in Tests); folgt Sprachwechseln."""
        dlg = AboutDialog(self)
        self._about_dlgs = [d for d in self._about_dlgs if _alive(d)] + [dlg]
        return dlg

    def cmd_about(self) -> None:
        self.about_dialog().exec()

    def cmd_toggle_snap(self) -> None:
        self.canvas.toggle_snap()

    def _on_snap(self, on: bool) -> None:
        """Einrasten umgeschaltet: merken (QSettings) und Knopf/Menüeintrag abgleichen."""
        try:
            QSettings().setValue('snap', bool(on))
        except Exception:
            pass
        for w in (self.btn_snap, self.act_snap):
            if w.isChecked() != bool(on):
                w.setChecked(bool(on))
        self._hint.set_full_text(M.status_hint(self.state))
