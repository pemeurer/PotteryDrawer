"""Dokumentmodell, App-Zustand, Verlauf und Befehle (Port aus js/app.js, ohne Qt).

Einheiten: Dokument in mm (DIN A4 hoch). Fund-Geometrie in Original-mm (1:1), dargestellt im Fundmaßstab.
Linienstärken in pt auf dem Papier. Alle Dokumentdaten sind JSON-kompatible dicts mit den JS-Schlüsseln.
"""
from __future__ import annotations

import copy
import json
import math
import random
import re
from contextlib import contextmanager
from typing import Callable

from . import geom as G
from . import i18n as I18N
from .i18n import N_
from .geom import js_round, js_str

# ---------- Konstanten ----------
PT = 25.4 / 72                                          # mm je Punkt
PAGE = {'w': 210, 'h': 297}
FRAME = {'x': 15, 'y': 25, 'w': 180, 'h': 239}          # aus den Vorlage-Tafeln gemessen
MINH = 8
INK = '#1a1a1a'
SEL_COLOR = '#1f7ae0'
SZ = {'label': 7, 'title': 10, 'heading': 14, 'caption': 10, 'tafel': 8}   # pt
FONTS = [
    (N_('Helvetica / Arial (wie Vorlage)'), "'Helvetica Neue', Helvetica, Arial, sans-serif"),
    ('Arial', 'Arial, sans-serif'), ('Arial Narrow', "'Arial Narrow', Arial, sans-serif"),
    ('Calibri', 'Calibri, sans-serif'), ('Segoe UI', "'Segoe UI', sans-serif"), ('Verdana', 'Verdana, sans-serif'),
    ('Times New Roman', "'Times New Roman', serif"), ('Cambria', 'Cambria, serif'), ('Georgia', 'Georgia, serif'),
    ('Garamond', 'Garamond, serif'), ('Courier New', "'Courier New', monospace"),
]
SCALES = ['1:1', '2:3', '1:2', '1:3', '1:4', '1:5', '1:10', '2:1']
GARAMOND = "'Adobe Garamond Pro', 'EB Garamond', Garamond, 'Times New Roman', serif"
ROTIS = "'Rotis Sans Serif', 'Rotis Sans Serif Std', 'Segoe UI', 'Myriad Pro', Arial, sans-serif"
# Stilvorlagen, aus den Beispielseiten abgeleitet (Maße in pt bzw. mm auf dem Papier) – wie STYLES in js/app.js
STYLES = {
    'standard': {'name': N_('Standard (Grabungstafeln, Helvetica)'), 'font': FONTS[0][1], 'capFont': FONTS[0][1], 'frame': True,
                 'hlines': True, 'vlines': True, 'titles': True, 'header': 'tafel', 'headerSize': 8, 'labelPos': 'below',
                 'labelSize': 7, 'capSize': 10, 'capAlign': 'middle', 'capMode': 'standard', 'lineWidth': 0.5, 'ink': '#1a1a1a',
                 'radius': 'off', 'radiusSize': 6, 'scaleBar': False},
    'air': {'name': 'Archäologie im Rheinland', 'font': ROTIS, 'capFont': ROTIS, 'frame': False, 'hlines': False, 'vlines': False,
            'titles': False, 'header': 'none', 'headerSize': 8, 'labelPos': 'right', 'labelSize': 8, 'capSize': 8, 'capAlign': 'start',
            'capMode': 'air', 'lineWidth': 0.35, 'ink': '#333333', 'radius': 'off', 'radiusSize': 6, 'scaleBar': True},
    'bjb': {'name': 'Bonner Jahrbücher', 'font': "'Frutiger', 'Myriad Pro', 'Segoe UI', Arial, sans-serif", 'capFont': GARAMOND,
            'frame': False, 'hlines': True, 'vlines': True, 'titles': False, 'header': 'running', 'headerSize': 10,
            'labelPos': 'belowright', 'labelSize': 8, 'capSize': 9.5, 'capAlign': 'start', 'capMode': 'bjb', 'lineWidth': 0.35,
            'ink': '#1a1a1a', 'radius': 'off', 'radiusSize': 6, 'scaleBar': False},
    'kjb': {'name': 'Kölner Jahrbuch', 'font': "Arial, 'Helvetica Neue', Helvetica, sans-serif", 'capFont': GARAMOND, 'frame': False,
            'hlines': False, 'vlines': False, 'titles': False, 'header': 'running', 'headerSize': 10, 'labelPos': 'right',
            'labelSize': 9, 'capSize': 9.5, 'capAlign': 'middle', 'capMode': 'kjb', 'lineWidth': 0.3, 'ink': '#1a1a1a',
            'radius': 'above', 'radiusSize': 6, 'scaleBar': False},
}
CAP_FONTS = [(GARAMOND, N_('Garamond (Bonner/Kölner Jb.)')), (ROTIS, N_('Rotis Sans (Arch. im Rheinland)'))]
WORDS = {'1:1': 'natürliche Größe', '2:1': 'doppelte natürliche Größe', '1:2': 'halbe natürliche Größe',
         '2:3': 'zwei Drittel natürlicher Größe', '1:3': 'ein Drittel natürlicher Größe', '3:4': 'drei Viertel natürlicher Größe',
         '1:4': 'ein Viertel natürlicher Größe', '1:5': 'ein Fünftel natürlicher Größe', '1:6': 'ein Sechstel natürlicher Größe',
         '1:10': 'ein Zehntel natürlicher Größe'}
SNAP_PX = 7                     # Fangweite in Bildschirmpixeln
GUIDE_COLOR = '#e0218a'
WIDTH_CHIPS = [0.25, 0.35, 0.5, 0.75, 1, 1.5]
STROKE_SWATCHES = [INK, '#000000', '#6e6e6e', '#c0392b']
FILL_SWATCHES = ['none', INK, '#8c8c8c', '#d0d0d0', '#ffffff']
DASHES = [('solid', N_('durchgezogen')), ('dashed', N_('gestrichelt (ergänzt)')), ('dotted', N_('gepunktet'))]   # Anzeige mit t()
TOOLS = ['select', 'direct', 'addpt', 'delpt', 'move', 'rotate', 'scale', 'pen', 'free', 'line', 'rect', 'ellipse', 'fill', 'text', 'measure', 'erase', 'hand']
XF_TOOLS = ('move', 'rotate', 'scale')         # Verschieben, Drehen, Skalieren (XF im JS)
PT_TOOLS = ('addpt', 'delpt')                  # Punkt hinzufügen/löschen
TOOLBAR = ['select', 'direct', 'addpt', 'delpt', None, 'move', 'rotate', 'scale', None, 'pen', 'free', 'line', 'rect', 'ellipse', None, 'fill', 'text', 'measure', 'erase', None, 'hand']
KEYTOOLS = {'v': 'select', 'a': 'direct', 'p': 'pen', 'b': 'free', 'l': 'line', 'r': 'rect', 'e': 'ellipse', 'g': 'fill', 't': 'text', 'h': 'hand',
            'm': 'measure', 'x': 'erase', 'w': 'move', 'd': 'rotate', 'k': 'scale', 'i': 'addpt', 'u': 'delpt'}
# Deutsche Quelltexte; angezeigt werden sie mit I18N.t() in der Sprache der Oberfläche
TOOL_TITLES = {
    'select': N_('Auswahl (V)'), 'direct': N_('Direktauswahl – Punkte bearbeiten (A)'), 'pen': N_('Zeichenstift – Linien nachfahren (P)'),
    'addpt': N_('Punkt hinzufügen – Zwischenpunkt auf einer Linie setzen (I)'), 'delpt': N_('Punkt löschen – Nachbarpunkte direkt verbinden (U)'),
    'move': N_('Verschieben (W)'), 'rotate': N_('Drehen (D)'), 'scale': N_('Skalieren – vergrößern/verkleinern (K)'),
    'free': N_('Freihand (B)'), 'line': N_('Linie (L)'), 'rect': N_('Rechteck (R)'), 'ellipse': N_('Ellipse / Kreis (E)'),
    'fill': N_('Fläche füllen (G)'), 'text': N_('Text (T)'), 'measure': N_('Messen – Länge von Linien und Abständen (M)'),
    'erase': N_('Radieren/Schneiden – Linienstücke entfernen, Linien teilen (X)'),
    'hand': N_('Ansicht verschieben (H oder Leertaste)'),
}
HINTS = {
    'select': N_('Auswahl: Fund ziehen (rastet ein; Alt = frei, S = Einrasten aus) · Ecke ziehen = Maßstab ändern · Trennlinie ziehen = Sektor ändern'),
    'direct': N_('Direktauswahl: Punkte/Griffe ziehen · Segment ziehen = biegen, anklicken = wählen · Rahmen = Punkte wählen · Alt+Punkt = Griffe neu · Doppelklick = Punkt einfügen / Ecke↔Kurve · Entf = löschen'),
    'move': N_('Verschieben: Objekt ziehen – oder irgendwo ziehen, um die Auswahl zu verschieben (Alt = ohne Einrasten) · ⇧/Strg+Klick = Auswahl ergänzen'),
    'rotate': N_('Drehen: irgendwo ziehen dreht die Auswahl um den Bezugspunkt (⇧ = 15°-Schritte) · Klick = anderes Objekt wählen'),
    'scale': N_('Skalieren: vom Bezugspunkt weg ziehen = vergrößern, darauf zu = verkleinern · Ecke ziehen = Gegenecke bleibt stehen · Klick = anderes Objekt wählen'),
    'addpt': N_('Punkt hinzufügen: auf eine Linie klicken = neuer Zwischenpunkt, gleich weiterziehen = verschieben (Alt = ohne Einrasten)'),
    'delpt': N_('Punkt löschen: auf einen Punkt klicken – die beiden Nachbarpunkte werden direkt verbunden'),
    'erase': N_('Radieren: Rahmen über Linien ziehen = Teil darin entfernen · Klick auf eine Linie = dort teilen (Schere) · Alt+Klick = Segment entfernen'),
    'measure': N_('Messen: Linie anklicken = ihre Länge · Ziehen = Abstand · rastet an Punkten, Schnittpunkten und Linien ein (Alt = frei, ⇧ = 45°)'),
    'pen': N_('Zeichenstift: Klick = Ecke · Ziehen = Kurve · ⌫ = letzter Punkt · Enter/Doppelklick = fertig · Startpunkt = schließen · Linienende = fortsetzen/verbinden · auf Linie = Punkt +, auf Punkt = Punkt −'),
    'free': N_('Freihand: mit gedrückter Maustaste nachfahren'), 'line': N_('Linie ziehen (⇧ = 45°)'), 'rect': N_('Rechteck ziehen (⇧ = Quadrat)'),
    'ellipse': N_('Ellipse ziehen (⇧ = Kreis)'), 'fill': N_('Füllen: in eine geschlossene Fläche klicken'),
    'text': N_('Text: an die gewünschte Stelle klicken'), 'hand': N_('Ansicht verschieben'),
}
CALIB_HINT = N_('Kalibrieren: zwei Punkte mit bekanntem Abstand anklicken (Esc = abbrechen)')
HIST_MAX = 300

# Text-Messung wird von render.py eingesetzt: provider(text_obj: dict, doc_font: str) -> bbox dict | None
text_bbox_provider: Callable[[dict, str], dict | None] | None = None


# ---------- Hilfen ----------
_B36 = '0123456789abcdefghijklmnopqrstuvwxyz'


def uid() -> str:
    """Zufällige ID aus 7 Zeichen [0-9a-z] (wie Math.random().toString(36).slice(2, 9))."""
    return ''.join(random.choice(_B36) for _ in range(7))


def esc(s) -> str:
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


_PF = re.compile(r'^\s*([+-]?(?:Infinity|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?))')


def js_parse_float(s) -> float:
    """parseFloat aus JavaScript (führender Zahlteil, sonst NaN)."""
    m = _PF.match(str(s))
    if not m:
        return math.nan
    t = m.group(1)
    if 'Infinity' in t:
        return -math.inf if t.startswith('-') else math.inf
    return float(t)


def _js_string(v) -> str:
    if v is None:
        return 'null'
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return js_str(v)
    return str(v)


def num(v, d=None):
    """Zahl aus Text mit deutschem Komma ('2,5' -> 2.5); sonst d (erstes Komma wird ersetzt wie im JS)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v if math.isfinite(v) else d
    n = js_parse_float(_js_string(v).replace(',', '.', 1))
    return n if math.isfinite(n) else d


def de(n: float, dig: int) -> str:
    """Zahl mit dig Nachkommastellen (gerundet, ohne Nullen) und deutschem Komma: de(2.5,1) -> '2,5'."""
    p = math.pow(10, dig)
    return js_str(js_round(n * p) / p).replace('.', ',', 1)


def r3(n: float) -> float:
    return js_round(n * 1000) / 1000


def clone(o):
    return copy.deepcopy(o)


_SC = re.compile(r'([\d.]+)\s*:\s*([\d.]+)')


def parse_scale(s) -> float:
    """'1:3' -> 0.333…; '1:2,5' -> 0.4; ungültig -> 1/3."""
    txt = (_js_string(s) if s else '').replace(',', '.')
    m = _SC.search(txt)
    if not m:
        return 1 / 3
    a, b = js_parse_float(m.group(1)), js_parse_float(m.group(2))
    try:
        v = a / b
    except ZeroDivisionError:
        return 1 / 3
    return v if math.isfinite(v) and v > 0 else 1 / 3


def fmt_scale(v: float) -> str:
    for s in SCALES:
        if abs(parse_scale(s) / v - 1) < 0.004:
            return s
    for a, b in [(3, 4), (3, 2), (1, 6), (1, 8), (1, 20), (3, 1), (4, 1), (5, 1)]:
        if abs(a / b / v - 1) < 0.004:
            return f'{a}:{b}'
    return '1:' + de(1 / v, 2) if v < 1 else de(v, 2) + ':1'


# ---------- Modell ----------
def new_page(n: int, lang: str | None = 'de') -> dict:
    """Neue Tafel; Vorgabetexte in der Sprache der Tafel."""
    fs = I18N.tp(lang, 'FS {n}', {'n': 1})
    return {'id': uid(), 'number': n, 'title': fs, 'scale': '1:3', 'captionAuto': True, 'caption': '', 'showFrame': True,
            'sectors': [{'id': uid(), 'heading': fs, 'title': I18N.tp(lang, 'Profil {p}, Nr. {n}', {'p': 1, 'n': 1}), 'h': 60}],
            'objs': []}


def new_doc() -> dict:
    """Neues Dokument: Tafelsprache = aktuelle Sprache der Oberfläche."""
    lang = I18N.ui_lang()
    return {'app': 'PotteryDrawer', 'version': 1, 'font': FONTS[0][1], 'style': {'preset': 'standard', 'lang': lang},
            'pages': [new_page(1, lang)]}


# ---------- Dokument-Bezug für Tafeltexte (S.doc im JS) ----------
_DOC_STACK: list = []
_ACTIVE_DOC: list = [None]


def cur_doc() -> dict | None:
    """Dokument, dessen Stil gerade gilt: innerstes doc_scope, sonst das zuletzt einem AppState zugewiesene."""
    return _DOC_STACK[-1] if _DOC_STACK else _ACTIVE_DOC[0]


@contextmanager
def doc_scope(doc: dict | None):
    """Für die Dauer eines Zeichen-/Exportvorgangs: Stil und Tafelsprache aus doc."""
    _DOC_STACK.append(doc)
    try:
        yield
    finally:
        _DOC_STACK.pop()


def _doc_of(src=None) -> dict | None:
    if src is None:
        return cur_doc()
    if isinstance(src, AppState):
        return src.doc
    if isinstance(src, dict) and 'pages' in src:
        return src
    return cur_doc()


def ST(src=None) -> dict:
    """Wirksamer Stil: Vorlage (doc.style.preset) mit den Einstellungen aus doc.style überschrieben."""
    d = (_doc_of(src) or {}).get('style')
    d = d if isinstance(d, dict) else None
    out = dict(STYLES.get((d or {}).get('preset') or 'standard') or STYLES['standard'])
    if d:
        out.update(d)
    return out


def plate_lang(src=None) -> str:
    d = (_doc_of(src) or {}).get('style')
    return (d.get('lang') if isinstance(d, dict) else None) or 'de'


def tp(s: str, params: dict | None = None, src=None) -> str:
    """Tafeltext in der Sprache der Tafel."""
    return I18N.tp(plate_lang(src), s, params)


def dec_p(s, src=None) -> str:
    """Dezimaltrenner auf der Tafel (Englisch: Punkt)."""
    return str(s).replace(',', '.', 1) if plate_lang(src) == 'en' else str(s)


def scale_fmt(sc: str, approx=False, src=None) -> str:
    a = tp('ca.', src=src) + ' ' if approx else ''
    if ST(src).get('capMode') == 'kjb':
        return tp('M {s}', {'s': (a + str(sc)).replace(':', ' : ', 1)}, src)
    return tp('M. {s}', {'s': a + str(sc)}, src)


def cap1(s: str, src=None) -> str:
    """Erster Buchstabe groß (Türkisch: i -> İ; Griechisch behält den Akzent wie toUpperCase im JS)."""
    if not s:
        return s
    c = s[0]
    if plate_lang(src) == 'tr' and c in 'iı':
        u = 'İ' if c == 'i' else 'I'
    else:
        u = c.upper()
    return u + s[1:]


def set_style_key(doc: dict, k: str, v) -> None:
    """Eine Stileinstellung setzen (setSt im JS). Kein Commit."""
    pre = ST(doc).get('preset') or 'standard'
    st = {'preset': pre}
    st.update(doc.get('style') if isinstance(doc.get('style'), dict) else {})
    st[k] = v
    doc['style'] = st


def empty_sel() -> dict:
    return {'ids': [], 'child': None, 'anchors': [], 'seg': None}


class Asset:
    """Bild-Asset. width/height = Pixelgröße (0 bis render.ensure_image/imaging sie füllt). cache: frei (QImage)."""

    def __init__(self, data_url: str, width: int = 0, height: int = 0):
        self.data_url = data_url
        self.width = width
        self.height = height
        self.cache = None

    def __repr__(self):
        return f'Asset({self.width}x{self.height}, {len(self.data_url)} B)'


def obj_by_id(page: dict, oid) -> dict | None:
    for o in page['objs']:
        if o['id'] == oid:
            return o
    return None


def child_by_id(item: dict, cid) -> dict | None:
    for c in item.get('ch', []):
        if c['id'] == cid:
            return c
    return None


class AppState:
    """Gesamter Programmzustand (entspricht S + assets + hist im JS)."""

    @property
    def doc(self) -> dict:
        return self._doc

    @doc.setter
    def doc(self, d: dict) -> None:
        self._doc = d
        _ACTIVE_DOC[0] = d                  # Tafeltexte ohne ausdrücklichen Bezug beziehen sich auf dieses Dokument

    def activate(self) -> None:
        """Dieses Dokument wieder zum aktiven machen (mehrere Zustände im selben Prozess)."""
        _ACTIVE_DOC[0] = self._doc

    def __init__(self, doc: dict | None = None):
        self.doc = doc or new_doc()
        self.pi: int = 0
        self.tool: str = 'select'
        self.sel: dict = empty_sel()
        self.style: dict = {'stroke': INK, 'width': 0.5, 'fill': 'none', 'dash': 'solid'}
        self.show_vorlagen: bool = True
        self.smooth: float = 1.5
        self.assets: dict[str, Asset] = {}
        self.history: list[str] = []
        self.hidx: int = -1
        self.clip: dict | None = None
        self.file_path: str | None = None
        self.dirty: bool = False
        # vorübergehende Werkzeugzustände (Zeichenfläche): pen = {'item','path','t','lp'}, calib = {'item','p1','p2'}
        self.pen: dict | None = None
        self.free: dict | None = None
        self.calib: dict | None = None
        # Messen (nur Anzeige, nicht im Dokument/Verlauf): {'a','b','scale'} = Abstand, {'item','path'} = Länge einer Linie
        self.measure: dict | None = None
        self.msnap: dict | None = None          # Einrastpunkt unter dem Zeiger {'p','kind','d'}
        self.tab: str = 'props'                 # Seitenleiste: 'props' (Eigenschaften) oder 'layers' (Ebenen)
        self.open: dict = {}                    # Ebenen: aufgeklappte Funde {id: bool}
        self.keep_size: bool = False            # Fund-Maßstab: Größe auf dem Blatt beibehalten
        self.snap: bool = True                  # Einrasten beim Ziehen (S); die Oberfläche merkt es sich in QSettings
        self.ref_pt: int = 4                    # Bezugspunkt fürs Transformieren (0…8, 4 = Mitte); in QSettings gemerkt
        self.guides: list | None = None         # Hilfslinien beim Einrasten [{'x' oder 'y', 'a', 'b'}]
        self.drag_hint: str | None = None       # Statushinweis des laufenden Ziehens (S.dragHint im JS)
        self.warnings: list = []                # Grenzwarnungen der aktuellen Tafel [{'id','ch'?,'kind','no'}]
        self.warn_idx: int = 0                  # nächster Eintrag beim Durchklicken der Warnungen
        self.pending_toast: str | None = None   # Hinweis aus dem Modell (z. B. finish_pen), den die Zeichenfläche zeigt
        self.on_change: list[Callable[[str], None]] = []
        check_boundaries(self)

    # --- Zugriff
    def page(self) -> dict:
        return self.doc['pages'][self.pi]

    def obj_by_id(self, oid) -> dict | None:
        return obj_by_id(self.page(), oid)

    def sel_objs(self) -> list:
        return [o for o in (self.obj_by_id(i) for i in self.sel['ids']) if o]

    def sel_item(self) -> dict | None:
        o = self.sel_objs()
        return o[0] if len(o) == 1 and o[0].get('type') == 'item' else None

    def sel_child(self) -> dict | None:
        """{'item': item, 'ch': child} oder None."""
        sc = self.sel.get('child')
        if not sc:
            return None
        it = self.obj_by_id(sc['item'])
        if not it:
            return None
        c = child_by_id(it, sc['id'])
        return {'item': it, 'ch': c} if c else None

    def select(self, ids: list, child: dict | None = None, anchors: list | None = None) -> None:
        self.sel = {'ids': list(ids), 'child': child, 'anchors': list(anchors or []), 'seg': None}

    # --- Benachrichtigung
    def notify(self, reason: str) -> None:
        """reason: 'commit', 'commit-light' (Panel muss nicht neu aufgebaut werden), 'undo', 'redo', 'restore', 'load', 'live'."""
        si_invalidate()
        for cb in list(self.on_change):
            cb(reason)

    # --- Verlauf
    def cleanup(self) -> None:
        for pg in self.doc['pages']:
            keep = []
            for o in pg['objs']:
                if o.get('type') != 'item':
                    keep.append(o)
                    continue
                o['ch'] = [c for c in o['ch'] if c.get('t') != 'path' or len(c['pts']) >= 2]
                if o['ch']:
                    keep.append(o)
            pg['objs'] = keep
        self.sel['ids'] = [i for i in self.sel['ids'] if self.obj_by_id(i)]
        if self.sel.get('child') and not self.sel_child():
            self.sel['child'] = None
            self.sel['anchors'] = []
            self.sel['seg'] = None

    def snapshot(self) -> str:
        return json.dumps({'doc': self.doc, 'pi': self.pi}, separators=(',', ':'), ensure_ascii=False)

    def commit(self, no_panel: bool = False) -> bool:
        """Aufräumen, Schnappschuss in den Verlauf (max. 300), Listener rufen. Liefert True bei Änderung."""
        self.cleanup()
        sync_vessels(self)
        check_boundaries(self)
        snap = self.snapshot()
        changed = False
        if self.hidx < 0 or self.history[self.hidx] != snap:
            self.history = self.history[:self.hidx + 1]
            self.history.append(snap)
            if len(self.history) > HIST_MAX:
                self.history.pop(0)
            self.hidx = len(self.history) - 1
            self.dirty = True
            changed = True
        self.notify('commit-light' if no_panel else 'commit')
        return changed

    def restore(self) -> None:
        s = json.loads(self.history[self.hidx])
        self.doc = s['doc']
        self.pi = min(s['pi'], len(self.doc['pages']) - 1)
        self.pen = None
        self.free = None
        self.sel['ids'] = [i for i in self.sel['ids'] if self.obj_by_id(i)]
        if self.sel.get('child') and not self.sel_child():
            self.sel['child'] = None
        self.sel['anchors'] = []
        self.sel['seg'] = None
        self.dirty = True
        check_boundaries(self)

    def undo(self) -> None:
        if self.pen:
            pen_back(self)
            self.notify('live')
            return
        if self.hidx > 0:
            self.hidx -= 1
            self.restore()
            self.notify('undo')

    def redo(self) -> None:
        if self.hidx < len(self.history) - 1:
            self.hidx += 1
            self.restore()
            self.notify('redo')

    def can_undo(self) -> bool:
        return self.hidx > 0 or bool(self.pen)

    def can_redo(self) -> bool:
        return self.hidx < len(self.history) - 1

    def reset_history(self) -> None:
        self.history = []
        self.hidx = -1


# ---------- Geometrie von Funden ----------
def isc(item: dict) -> float:
    return parse_scale(item.get('scale'))


def to_local(item: dict, p: dict) -> dict:
    s = isc(item)
    return {'x': (p['x'] - item['x']) / s, 'y': (p['y'] - item['y']) / s}


def to_page(item: dict, p: dict) -> dict:
    s = isc(item)
    return {'x': item['x'] + p['x'] * s, 'y': item['y'] + p['y'] * s}


def img_corners(c: dict) -> list:
    """Ecken eines Bildteils (lokal, gedreht um seine Mitte): oben-links, oben-rechts, unten-rechts, unten-links."""
    cx = c['x'] + c['w'] / 2
    cy = c['y'] + c['h'] / 2
    a = (c.get('rot') or 0) * math.pi / 180
    co, si = math.cos(a), math.sin(a)
    out = []
    for kx, ky in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        dx = kx * c['w'] / 2
        dy = ky * c['h'] / 2
        out.append({'x': cx + dx * co - dy * si, 'y': cy + dx * si + dy * co})
    return out


def child_bbox(c: dict) -> dict:
    return G.poly_bbox(img_corners(c) if c.get('t') == 'img' else G.flatten(c))


def is_vorlage(c: dict) -> bool:
    return c.get('t') == 'img' and c.get('role') == 'vorlage'


def item_bbox_local(item: dict, content_only: bool = False) -> dict | None:
    bb = None
    found = False
    for c in item.get('ch', []):
        if c.get('t') == 'path' and not c['pts']:
            continue
        if content_only and is_vorlage(c):
            continue
        bb = G.union_bbox(bb, child_bbox(c))
        found = True
    if not found and content_only:
        return item_bbox_local(item, False)
    return bb


def item_bbox(item: dict, content_only: bool = False) -> dict:
    b = item_bbox_local(item, content_only)
    s = isc(item)
    if not b:
        return {'x0': item['x'], 'y0': item['y'], 'x1': item['x'], 'y1': item['y']}
    return {'x0': item['x'] + b['x0'] * s, 'y0': item['y'] + b['y0'] * s, 'x1': item['x'] + b['x1'] * s, 'y1': item['y'] + b['y1'] * s}


def _doc_font(state) -> str:
    if isinstance(state, AppState):
        return state.doc.get('font') or FONTS[0][1]
    if isinstance(state, dict) and 'pages' in state:
        return state.get('font') or FONTS[0][1]
    return FONTS[0][1]


def _approx_text_bbox(t: dict) -> dict:
    """Grobe Ersatz-BBox ohne Schriftmetrik."""
    lines = str(t.get('text') or '').split('\n')
    fs = (t.get('size') or 7) * PT
    w = max(len(l) for l in lines) * fs * 0.55
    x = t['x']
    al = t.get('align') or 'start'
    x0 = x - w / 2 if al == 'middle' else (x - w if al == 'end' else x)
    return {'x0': x0, 'y0': t['y'] - fs * 0.8, 'x1': x0 + w, 'y1': t['y'] + fs * 0.25 + fs * 1.2 * (len(lines) - 1)}


def text_bbox(state, t: dict) -> dict:
    """BBox eines Textobjekts (Seiten-mm) über text_bbox_provider, sonst JS-Ersatzbox {x, y-3, x+10, y}."""
    b = text_bbox_provider(t, _doc_font(state)) if text_bbox_provider else None
    if not b:
        b = {'x0': t['x'], 'y0': t['y'] - 3, 'x1': t['x'] + 10, 'y1': t['y']}
    r = t.get('rot')
    if not r or not isinstance(r, (int, float)) or isinstance(r, bool):
        return b
    a = r * math.pi / 180                     # gedrehter Text: Hülle der gedrehten Ecken (Drehung um x/y)
    co, si = math.cos(a), math.sin(a)
    ox, oy = t['x'], t['y']
    return G.poly_bbox([{'x': ox + (qx - ox) * co - (qy - oy) * si, 'y': oy + (qx - ox) * si + (qy - oy) * co}
                        for qx, qy in ((b['x0'], b['y0']), (b['x1'], b['y0']), (b['x1'], b['y1']), (b['x0'], b['y1']))])


def obj_bbox(state, o: dict) -> dict:
    if o.get('type') == 'item':
        return item_bbox(o, False)
    return text_bbox(state, o)


def _page_scale_of(src) -> str:
    if isinstance(src, AppState):
        return src.page()['scale']
    if isinstance(src, dict):
        return src.get('scale')
    return src


def _ref_scale_of(src, item: dict) -> str:
    """Bezugsmaßstab für die Beschriftung: Maßstab der Sektorzelle (refScale) bzw. ein gegebener Maßstabstext."""
    if isinstance(src, AppState):
        return ref_scale(src.page(), item)
    if isinstance(src, dict) and 'sectors' in src and 'objs' in src:
        return ref_scale(src, item)
    return _page_scale_of(src)


def label_text(src, item: dict) -> str:
    """Beschriftung eines Fundes. src = AppState (aktuelle Tafel), Tafel-dict oder Bezugsmaßstab-Text."""
    ss = item.get('showScale')
    show = ss == 'always' or (ss != 'never' and abs(isc(item) / parse_scale(_ref_scale_of(src, item)) - 1) > 0.004)
    t = str(item.get('no') or '').strip()
    if show:
        t += (' ' if t else '') + '(' + scale_fmt(item.get('scale'), item.get('approx'), src if isinstance(src, AppState) else None) + ')'
    return t


def shows_radius(item: dict, src=None) -> bool:
    dia = item.get('dia')
    return (ST(src).get('radius') != 'off' and isinstance(dia, (int, float)) and not isinstance(dia, bool) and dia > 0
            and item.get('showRadius') is not False)


def label_pos(item: dict, src=None) -> dict:
    """Grundlinienpunkt der Beschriftung und Ausrichtung 'a' (start/middle/end) je nach Stil (labelPos)."""
    b = item_bbox(item, True)
    l = item.get('label') or {'dx': 0, 'dy': 0}
    dx, dy = (l.get('dx') or 0), (l.get('dy') or 0)
    st = ST(src)
    extra = 2.8 if st.get('radius') == 'below' and shows_radius(item, src) else 0
    if st.get('labelPos') == 'right':
        return {'x': b['x1'] + 1.6 + dx, 'y': b['y1'] + dy, 'a': 'start'}
    if st.get('labelPos') == 'belowright':
        return {'x': b['x1'] + dx, 'y': b['y1'] + 3.6 + extra + dy, 'a': 'end'}
    return {'x': (b['x0'] + b['x1']) / 2 + dx, 'y': b['y1'] + 3.6 + extra + dy, 'a': 'middle'}


def label_obj(src, item: dict) -> dict | None:
    """Beschriftung als Text-Objekt-dict (für Messung/Darstellung) oder None, wenn leer."""
    t = label_text(src, item)
    if not t:
        return None
    ds = src if isinstance(src, AppState) else None
    p = label_pos(item, ds)
    return {'id': item['id'] + ':label', 'type': 'text', 'x': p['x'], 'y': p['y'], 'text': t, 'size': ST(ds).get('labelSize'),
            'bold': False, 'italic': False, 'align': p['a'], 'font': None, 'color': INK}


def vessel_refs(item: dict) -> dict:
    """Achse (Innen/Außen-Trennlinie) und Randhöhe eines ergänzten Gefäßes in Seiten-mm: {'axis', 'rim'} (None = keine)."""
    ax = rim = None
    seen = False          # die Achse ist die erste senkrechte, nicht gestrichelte erzeugte Linie (vesselCore setzt sie
    for c in item.get('ch', []):          # vor alle Konturen); ist sie ausgeblendet, gibt es keine Achse
        if c.get('t') != 'path' or not c.get('gen') or len(c.get('pts') or []) != 2:
            continue
        a, b = c['pts'][0], c['pts'][1]
        if abs(a['x'] - b['x']) < 1e-6:
            if not seen and c.get('dash') != 'dashed':
                seen = True
                if not c.get('hidden'):
                    ax = to_page(item, a)['x']
        elif c.get('hidden'):
            continue
        elif abs(a['y'] - b['y']) < 1e-6 and rim is None:
            rim = to_page(item, a)['y']
    return {'axis': ax, 'rim': rim}


def radius_pos(item: dict, src=None) -> dict:
    b = item_bbox(item, True)
    v = vessel_refs(item)
    x = v['axis'] if v['axis'] is not None else (b['x0'] + b['x1']) / 2
    return {'x': x, 'y': b['y1'] + 2.6} if ST(src).get('radius') == 'below' else {'x': x, 'y': b['y0'] - 1.2}


def radius_text(item: dict, src=None) -> str:
    """'r = 13 cm' (Ø unsicher: 'r = ca. 13 cm') in der Sprache der Tafel."""
    return tp('r = {r} cm', {'r': (tp('ca.', src=src) + ' ' if item.get('diaUnsure') else '') + dec_p(de(item['dia'] / 2, 2), src)}, src)


def radius_obj(item: dict, src=None) -> dict | None:
    """Radius-Angabe als Text-Objekt-dict oder None."""
    if not shows_radius(item, src):
        return None
    p = radius_pos(item, src)
    return {'id': item['id'] + ':radius', 'type': 'text', 'x': p['x'], 'y': p['y'], 'text': radius_text(item, src),
            'size': ST(src).get('radiusSize') or 6, 'bold': False, 'italic': False, 'align': 'middle', 'font': None, 'color': INK}


def label_bbox(state, item: dict) -> dict | None:
    """BBox der Beschriftung (Seiten-mm) oder None."""
    lo = label_obj(state, item)
    if not lo:
        return None
    if text_bbox_provider:
        b = text_bbox_provider(lo, _doc_font(state))
        if b:
            return b
    return _approx_text_bbox(lo)


def caption_text(pg: dict) -> str:
    if not pg.get('captionAuto'):
        return pg.get('caption') or ''
    info = si(pg)
    st = ST()
    t = pg.get('title') or ''
    sc = '' if (not info['uniform'] or st.get('scaleBar') or (not info['all'] and st.get('capMode') != 'standard')) \
        else scale_phrase(info['all'], info['R'])
    n = _js_string(pg.get('number'))
    cm = st.get('capMode')
    if cm == 'bjb':
        return tp('Tafel {n}', {'n': pg.get('number')}) + '  ' + ((t + (', ' + sc if sc else '.')) if t else (cap1(sc) if sc else ''))
    if cm == 'kjb':
        return tp('Abb. {n}.', {'n': pg.get('number')}) + ' ' + ((t + (' ' if sc else '.')) if t else '') + sc
    if cm == 'air':
        return n + ' ' + ((t + ('. ' if sc else '')) if t else '') + sc
    return ((t + ('. ' if sc else '.')) if t else '') + sc       # Maßstäbe je Sektor verschieden -> Angabe steht in den Sektoren


def layout(pg: dict) -> list:
    """Sektorlage: [{'s': sector, 'y0', 'y1'}]; der letzte Sektor füllt den Rest des Rahmens."""
    y = FRAME['y']
    end = FRAME['y'] + FRAME['h']
    n = len(pg['sectors'])
    out = []
    for i, s in enumerate(pg['sectors']):
        hh = end - y if i == n - 1 else max(MINH, min(s['h'], end - y - MINH * (n - 1 - i)))
        out.append({'s': s, 'y0': y, 'y1': y + hh})
        y += hh
    return out


def anchor_y(o: dict) -> float:
    if o.get('type') == 'item':
        b = item_bbox(o, True)
        return (b['y0'] + b['y1']) / 2
    return o['y']


def anchor_x(o: dict) -> float:
    if o.get('type') == 'item':
        b = item_bbox(o, True)
        return (b['x0'] + b['x1']) / 2
    return o['x']


# ---------- Spalten (senkrechte Trennlinien) ----------
MINW = 10


def cols(s: dict) -> list:
    """Spalten eines Sektors. s['v'] = [{id, x (mm ab Rahmen links), heading, title}] ->
    [{'x0','x1','split','heading','title'}] (erste Spalte: split None, Text des Sektors)."""
    v = sorted(s.get('v') or [], key=lambda a: a['x'])
    out = [{'x0': FRAME['x'], 'split': None, 'heading': s.get('heading'), 'title': s.get('title')}]
    for c in v:
        out[-1]['x1'] = FRAME['x'] + c['x']
        out.append({'x0': FRAME['x'] + c['x'], 'split': c, 'heading': c.get('heading'), 'title': c.get('title')})
    out[-1]['x1'] = FRAME['x'] + FRAME['w']
    return out


def set_split_x(pg: dict, li: int, split: dict, new_x: float, move_objs: bool = True) -> None:
    """Senkrechte Trennlinie split in Sektor li auf new_x (mm ab Rahmen links) setzen; Objekte der Spalte rechts
    davon wandern mit (move_objs). Kein Commit."""
    L = layout(pg)[li]
    cs = cols(L['s'])
    k = next((k for k in range(1, len(cs)) if cs[k]['split'] is split), len(cs))
    if k >= len(cs):
        return
    lo = cs[k - 1]['x0'] - FRAME['x'] + MINW
    hi = cs[k]['x1'] - FRAME['x'] - MINW
    new_x = max(lo, min(hi, new_x))
    d = new_x - split['x']
    if not d or lo > hi:
        return
    if move_objs:
        for o in pg['objs']:
            y, x = anchor_y(o), anchor_x(o)
            if L['y0'] <= y < L['y1'] and cs[k]['x0'] <= x < cs[k]['x1']:
                o['x'] += d
    split['x'] = new_x


def add_split(s: dict) -> str | None:
    """Teilt die breiteste Spalte des Sektors in der Mitte. Liefert Fehlermeldung oder None. Kein Commit."""
    cs = cols(s)
    w = cs[0]
    for c in cs:
        if c['x1'] - c['x0'] > w['x1'] - w['x0']:
            w = c
    if w['x1'] - w['x0'] < 2 * MINW:
        return I18N.t('Kein Platz mehr für eine weitere Spalte.')
    s.setdefault('v', []).append({'id': uid(), 'x': (w['x0'] + w['x1']) / 2 - FRAME['x'], 'heading': '', 'title': ''})
    return None


def remove_split(s: dict, sp: dict) -> None:
    if sp in (s.get('v') or []):
        s['v'].remove(sp)


# ---------- Maßstab je Sektor/Spalte ----------
_SI_GEN = [0]
_SI_CACHE: dict = {'key': None, 'val': None}
_SI_FROZEN: list = []


def si_invalidate() -> None:
    """Zwischenspeicher der Sektor-Maßstäbe verwerfen (bei jeder Modelländerung)."""
    _SI_GEN[0] += 1


def _si_sig(pg: dict) -> tuple:
    its = tuple((o.get('id'), o.get('x'), o.get('y'), o.get('scale'), bool(o.get('hidden')), len(o.get('ch') or []))
                for o in pg.get('objs', []) if o.get('type') == 'item')
    secs = tuple((s.get('id'), s.get('h'), s.get('scale'), tuple((v.get('id'), v.get('x'), v.get('scale')) for v in s.get('v') or []))
                 for s in pg.get('sectors', []))
    return (pg.get('scale'), its, secs)


def scale_phrase(items: list, ref: str) -> str:
    dev = any(abs(isc(o) / parse_scale(ref) - 1) > 0.004 for o in items)
    cm = ST().get('capMode')
    unless = ', ' + tp('soweit nicht anders angegeben') if dev else ''
    if cm == 'bjb':
        return (tp(WORDS[ref]) if ref in WORDS else tp('M. {s}', {'s': ref})) + unless + '.'
    if cm == 'kjb':
        return scale_fmt(ref) + unless + '.'
    return tp('Funde soweit nicht anders angegeben M. {s}.', {'s': ref}) if dev else tp('Funde M. {s}.', {'s': ref})


def _si_compute(pg: dict) -> dict:
    cs, by_id, all_ = [], {}, []
    for l in layout(pg):
        for c in cols(l['s']):
            cs.append({'x0': c['x0'], 'x1': c['x1'], 'y0': l['y0'], 'y1': l['y1'], 'ref': c['split'] or l['s'], 'items': []})
    for o in pg.get('objs', []):
        if o.get('type') != 'item' or o.get('hidden'):
            continue
        b = item_bbox(o, True)
        x, y = (b['x0'] + b['x1']) / 2, (b['y0'] + b['y1']) / 2
        best, bd = None, math.inf
        for c in cs:
            d = math.hypot(max(c['x0'] - x, 0, x - c['x1']), max(c['y0'] - y, 0, y - c['y1']))
            if d < bd:
                bd, best = d, c
        best['items'].append(o)
        all_.append(o)
    uniq: dict = {}
    for c in cs:
        cnt: dict = {}
        top = None
        for o in c['items']:
            cnt[o.get('scale')] = cnt.get(o.get('scale'), 0) + 1
        for k in cnt:
            if top is None or cnt[k] > cnt[top] or (cnt[k] == cnt[top] and k == pg.get('scale')):
                top = k
        c['scale'] = c['ref'].get('scale') or top or pg.get('scale')
        for o in c['items']:
            by_id[o['id']] = c['scale']
        if c['items']:
            uniq[c['scale']] = 1
    u = list(uniq)
    return {'pg': pg, 'cells': cs, 'byId': by_id, 'all': all_, 'uniform': len(u) <= 1, 'R': u[0] if u else pg.get('scale')}


def si(pg: dict) -> dict:
    """Sektorzellen mit Maßstab: {'cells': [{x0,x1,y0,y1,ref,items,scale}], 'byId', 'all', 'uniform', 'R'}.
    Jeder sichtbare Fund gehört zur nächstgelegenen Zelle; Zellmaßstab fest (ref['scale']) oder häufigster Fundmaßstab."""
    for fpg, val in reversed(_SI_FROZEN):
        if fpg is pg:
            return val
    key = (id(pg), _SI_GEN[0], _si_sig(pg))
    if _SI_CACHE['key'] != key or _SI_CACHE['val']['pg'] is not pg:
        _SI_CACHE['val'] = _si_compute(pg)
        _SI_CACHE['key'] = key
    return _SI_CACHE['val']


@contextmanager
def si_scope(pg: dict):
    """Für die Dauer eines Zeichen-/Exportvorgangs: Sektor-Maßstäbe einmal frisch berechnen und festhalten."""
    _SI_FROZEN.append((pg, _si_compute(pg)))
    try:
        yield
    finally:
        _SI_FROZEN.pop()


def ref_scale(pg: dict, item: dict) -> str:
    return si(pg)['byId'].get(item.get('id')) or pg.get('scale')


def sector_cell(pg: dict, sec: dict) -> dict | None:
    """Erste Zelle (Grundspalte) des Sektors."""
    return next((c for c in si(pg)['cells'] if c['ref'] is sec), None)


def set_sector_scale(pg: dict, sec: dict, v: str) -> None:
    """Maßstab eines Sektors fest setzen (Funde der Zelle mit dem alten Maßstab, ohne Foto, folgen) oder mit ''
    auf automatisch stellen. Kein Commit."""
    cell = sector_cell(pg, sec)
    old = cell['scale'] if cell else None
    if v:
        sec['scale'] = v
        for o in (cell['items'] if cell else []):
            if o.get('scale') == old and not any(c.get('t') == 'img' and c.get('role') == 'foto' for c in o['ch']):
                set_item_scale(o, v)
    else:
        sec.pop('scale', None)
    si_invalidate()


def set_sector_height(pg: dict, i: int, new_h: float, move_objs: bool = True) -> None:
    """Höhe von Sektor i ändern (nicht der letzte); Objekte darunter wandern mit (move_objs). Kein Commit."""
    L = layout(pg)
    n = len(pg['sectors'])
    if i >= n - 1:
        return
    cur = L[i]['y1'] - L[i]['y0']
    max_h = FRAME['y'] + FRAME['h'] - L[i]['y0'] - MINH * (n - 1 - i)
    new_h = max(MINH, min(new_h, max_h))
    d = new_h - cur
    for k in range(i + 1, n - 1):
        pg['sectors'][k]['h'] = L[k]['y1'] - L[k]['y0']
    pg['sectors'][i]['h'] = new_h
    if move_objs and d:
        for o in pg['objs']:
            if anchor_y(o) >= L[i]['y1']:
                o['y'] += d


def swap_sectors(pg: dict, i: int) -> None:
    """Tauscht Sektor i mit i+1, Inhalt wandert mit. Kein Commit (Aufrufer: state.commit())."""
    L = layout(pg)
    hA = L[i]['y1'] - L[i]['y0']
    hB = L[i + 1]['y1'] - L[i + 1]['y0']
    a0, a1, b1 = L[i]['y0'], L[i]['y1'], L[i + 1]['y1']
    for o in pg['objs']:
        y = anchor_y(o)
        if a0 <= y < a1:
            o['y'] += hB
        elif a1 <= y < b1:
            o['y'] -= hA
    A, B = pg['sectors'][i], pg['sectors'][i + 1]
    A['h'] = hA
    B['h'] = hB
    pg['sectors'][i] = B
    pg['sectors'][i + 1] = A


def add_sector(pg: dict) -> str | None:
    """Neuen Sektor anhängen (halbiert den letzten). Liefert Fehlermeldung oder None. Kein Commit."""
    L = layout(pg)
    last = L[-1]
    hh = last['y1'] - last['y0']
    if hh < MINH * 2:
        return I18N.t('Kein Platz mehr – erst einen Sektor verkleinern.')
    pg['sectors'][-1]['h'] = max(MINH, hh / 2)
    pg['sectors'].append({'id': uid(), 'heading': '', 'title': tp('Profil …'), 'h': 40})
    return None


def remove_sector(pg: dict, i: int) -> bool:
    """Sektor i entfernen (Inhalt bleibt), Nachbar übernimmt die Höhe. False wenn nur einer da ist. Kein Commit."""
    if len(pg['sectors']) < 2:
        return False
    LL = layout(pg)
    hx = LL[i]['y1'] - LL[i]['y0']
    nb = i - 1 if i > 0 else 1
    if nb < len(pg['sectors']) - 1:
        pg['sectors'][nb]['h'] = LL[nb]['y1'] - LL[nb]['y0'] + hx
    pg['sectors'].pop(i)
    return True


def set_page_scale(pg: dict, v: str) -> None:
    """Standard-Maßstab der Tafel setzen; Funde mit dem alten Maßstab (ohne Foto) folgen. Kein Commit."""
    old = pg['scale']
    pg['scale'] = v
    for o in pg['objs']:
        if o.get('type') == 'item' and o.get('scale') == old and not any(c.get('t') == 'img' and c.get('role') == 'foto' for c in o['ch']):
            set_item_scale(o, v)


def set_caption_auto(pg: dict, v: bool) -> None:
    """Automatische Unterschrift ein/aus; beim Ausschalten wird der Auto-Text übernommen. Kein Commit."""
    pg['captionAuto'] = bool(v)
    if not v:
        pg['caption'] = caption_text(dict(pg, captionAuto=True))


def set_doc_font_custom(name: str) -> str:
    """'Frutiger' -> "'Frutiger', sans-serif" (wie 'Andere Schrift …')."""
    return "'" + re.sub(r'[\'"]', '', name) + "', sans-serif"


# ---------- Einrasten ----------
def obj_refs(state, o: dict) -> dict:
    """Fangpunkte eines Objekts: bbox, xs (links, Mitte, rechts, Achse), ys (oben, Mitte, unten, Randhöhe)."""
    b = item_bbox(o, True) if o.get('type') == 'item' else obj_bbox(state, o)
    v = vessel_refs(o) if o.get('type') == 'item' else {'axis': None, 'rim': None}
    xs = [b['x0'], (b['x0'] + b['x1']) / 2, b['x1']]
    ys = [b['y0'], (b['y0'] + b['y1']) / 2, b['y1']]
    if v['axis'] is not None:
        xs.append(v['axis'])
    if v['rim'] is not None:
        ys.append(v['rim'])
    return {'b': b, 'xs': xs, 'ys': ys, 'ax': v['axis'], 'rim': v['rim']}


def snap_prep(state, objs: list) -> dict:
    """Vor dem Verschieben: gemeinsame bbox und Fangpunkte der bewegten Objekte."""
    if not objs:
        return {'objs': [], 'b': None, 'xs': [], 'ys': [], 'ax': None, 'rim': None}
    mb = None
    for o in objs:
        mb = G.union_bbox(mb, obj_refs(state, o)['b'])
    if len(objs) == 1:
        R = obj_refs(state, objs[0])
    else:
        R = {'xs': [mb['x0'], (mb['x0'] + mb['x1']) / 2, mb['x1']], 'ys': [mb['y0'], (mb['y0'] + mb['y1']) / 2, mb['y1']]}
    one = len(objs) == 1
    return {'objs': objs, 'b': mb, 'xs': R['xs'], 'ys': R['ys'], 'ax': R.get('ax') if one else None, 'rim': R.get('rim') if one else None}


def snap_move(state, SM: dict, d: dict, px: float) -> dict:
    """Verschiebung d ({'x','y'} in mm) an Sektor-/Spaltenmitten und Fangpunkte anderer Objekte (7 Bildschirm-px)
    einrasten; setzt state.guides. Liefert das (veränderte) d."""
    pg = state.page()
    t = SNAP_PX * px
    mb = SM['b']
    if mb is None:
        state.guides = None
        return d
    cx =(mb['x0'] + mb['x1']) / 2 + d['x']
    cy = (mb['y0'] + mb['y1']) / 2 + d['y']
    tx, ty = [], []
    for l in layout(pg):
        for c in cols(l['s']):
            if c['x0'] <= cx <= c['x1'] and l['y0'] <= cy <= l['y1']:
                tx.append({'v': (c['x0'] + c['x1']) / 2, 'a': l['y0'], 'b': l['y1'], 'ax': True})
                ty.append({'v': (l['y0'] + l['y1']) / 2, 'a': c['x0'], 'b': c['x1']})
    moving = [id(o) for o in SM['objs']]
    for o in pg['objs']:
        if id(o) in moving or o.get('hidden'):
            continue
        R = obj_refs(state, o)
        for v in R['xs']:
            tx.append({'v': v, 'a': min(R['b']['y0'], mb['y0'] + d['y']), 'b': max(R['b']['y1'], mb['y1'] + d['y']), 'ax': v == R['ax']})
        for v in R['ys']:
            ty.append({'v': v, 'a': min(R['b']['x0'], mb['x0'] + d['x']), 'b': max(R['b']['x1'], mb['x1'] + d['x']), 'rim': v == R['rim']})

    def best(ms, ts, dd):
        r = None
        for m in ms:
            for T in ts:
                e = T['v'] - (m + dd)
                if abs(e) <= t and (r is None or abs(e) < abs(r['e'])):
                    r = {'e': e, 'T': T}
        return r
    # Achse (Innen/Außen-Trennlinie) und Randhöhe haben Vorrang vor Kanten und Mitten
    bx = best([SM['ax']], [T for T in tx if T.get('ax')], d['x']) if SM.get('ax') is not None else None
    by = best([SM['rim']], [T for T in ty if T.get('rim')], d['y']) if SM.get('rim') is not None else None
    if not bx:
        bx = best(SM['xs'], tx, d['x'])
    if not by:
        by = best(SM['ys'], ty, d['y'])
    g = []
    if bx:
        d['x'] += bx['e']
        g.append({'x': bx['T']['v'], 'a': bx['T']['a'], 'b': bx['T']['b']})
    if by:
        d['y'] += by['e']
        g.append({'y': by['T']['v'], 'a': by['T']['a'], 'b': by['T']['b']})
    state.guides = g
    return d


def snap1(state, v: float, lst: list, axis: str, a: float, b: float, px: float) -> float:
    """Einen Wert (Trennlinie) an das nächste Ziel aus lst einrasten (7 Bildschirm-px); setzt state.guides."""
    t = SNAP_PX * px
    r = None
    for c in lst:
        if abs(c - v) <= t and (r is None or abs(c - v) < abs(r - v)):
            r = c
    if r is None:
        state.guides = None
        return v
    state.guides = [{axis: r, 'a': a, 'b': b}]
    return r


def items_in(pg: dict, x0: float, x1: float, y0: float, y1: float) -> list:
    return [o for o in pg['objs'] if not o.get('hidden') and x0 <= anchor_x(o) < x1 and y0 <= anchor_y(o) < y1]


def snap_targets_h(state, pg: dict, idx: int) -> list:
    """Ziele der waagrechten Trennlinie unter Sektor idx: Mitte der beiden Sektoren, gleichmäßige Teilung, Inhalt + 3 mm."""
    L = layout(pg)
    n = len(L)
    out = [L[idx]['y0'] + (L[idx + 1]['y1'] - L[idx]['y0']) / 2, FRAME['y'] + FRAME['h'] * (idx + 1) / n]
    bot = None
    lp = ST(state).get('labelPos')
    for o in items_in(pg, -1e9, 1e9, L[idx]['y0'], L[idx]['y1']):
        b = obj_bbox(state, o)
        y = b['y1'] + (4.5 if o.get('type') == 'item' and label_text(pg, o) and lp != 'right' else 0)
        if bot is None or y > bot:
            bot = y
    if bot is not None:
        out.append(bot + 3)
    return out


def snap_targets_v(state, pg: dict, li: int, split: dict) -> list:
    """Ziele einer senkrechten Trennlinie: Tafelmitte, Mitte der Nachbarspalten, Viertel/Drittel, Inhalt links + 4 mm."""
    l = layout(pg)[li]
    cs = cols(l['s'])
    out = [FRAME['x'] + FRAME['w'] / 2]
    k = next((k for k in range(1, len(cs)) if cs[k]['split'] is split), len(cs))
    if k >= len(cs):
        return out
    out.append((cs[k - 1]['x0'] + cs[k]['x1']) / 2)
    for j in range(1, 4):
        out.append(FRAME['x'] + FRAME['w'] * j / 4)
        out.append(FRAME['x'] + FRAME['w'] * j / 3)
    right = None
    for o in items_in(pg, cs[k - 1]['x0'], cs[k - 1]['x1'], l['y0'], l['y1']):
        b = obj_bbox(state, o)
        if right is None or b['x1'] > right:
            right = b['x1']
    if right is not None:
        out.append(right + 4)
    return out


def toggle_snap(state: AppState) -> str:
    state.snap = not state.snap
    return I18N.t('Einrasten an (beim Ziehen Alt halten = frei)') if state.snap else I18N.t('Einrasten aus (beim Ziehen Alt halten = frei)')


# ---------- Stilvorlagen ----------
def apply_preset(state: AppState, k: str) -> str:
    """Stilvorlage übernehmen (applyPreset): Stil ersetzen (Kolumnentitel und Tafelsprache bleiben), Schrift der Tafel,
    Linien mit der alten Vorgabe-Stärke/-Farbe umstellen, Zeichenstil. Commit. Liefert die Meldung."""
    old = ST(state)
    P = STYLES[k]
    st0 = state.doc.get('style') if isinstance(state.doc.get('style'), dict) else {}
    rt = st0.get('runTitle') or ''
    lang = plate_lang(state)
    ns = clone(P)
    ns.update({'preset': k, 'runTitle': rt, 'lang': lang})
    del ns['name']
    state.doc['style'] = ns
    state.doc['font'] = P['font']
    for pg in state.doc['pages']:
        for o in pg['objs']:
            if o.get('type') != 'item':
                continue
            for c in o['ch']:
                if c.get('t') != 'path' or c.get('stroke') == 'none':
                    continue
                if abs((c.get('width') or 0.5) - old['lineWidth']) < 1e-6:
                    c['width'] = P['lineWidth']
                if c.get('stroke') == old['ink']:
                    c['stroke'] = P['ink']
    state.style['width'] = P['lineWidth']
    state.style['stroke'] = P['ink']
    msg = I18N.t('Stil „{name}“ übernommen – Linien {w} pt.', {'name': I18N.t(P['name']), 'w': de(P['lineWidth'], 2)})
    state.commit()
    return msg


# ---------- Treffer ----------
def in_box(p: dict, b: dict | None, pad: float) -> bool:
    return bool(b) and b['x1'] - b['x0'] > 0 and b['x0'] - pad <= p['x'] <= b['x1'] + pad and b['y0'] - pad <= p['y'] <= b['y1'] + pad


def near(a: dict, b: dict, tol_px: float, px: float) -> bool:
    """px = mm je Bildschirmpixel (1/zoom)."""
    return math.hypot(a['x'] - b['x'], a['y'] - b['y']) <= (tol_px or 6) * px


def snap45(frm: dict, p: dict) -> dict:
    dx = p['x'] - frm['x']
    dy = p['y'] - frm['y']
    a = js_round(math.atan2(dy, dx) / (math.pi / 4)) * (math.pi / 4)
    l = math.hypot(dx, dy)
    return {'x': frm['x'] + math.cos(a) * l, 'y': frm['y'] + math.sin(a) * l}


def hit_child(state: AppState, item: dict, p: dict, px: float, tol_px: float = 5) -> dict | None:
    """Oberstes getroffenes Teil eines Fundes (p in Seiten-mm); ausgeblendete Funde/Teile zählen nicht."""
    if item.get('hidden'):
        return None
    l = to_local(item, p)
    s = isc(item)
    tol = (tol_px or 5) * px / s
    for c in reversed(item['ch']):
        if c.get('hidden'):
            continue
        if c.get('t') == 'path':
            if not c['pts']:
                continue
            if G.nearest(c, l)['dist'] <= tol + (c.get('width') or 0.5) * PT / s / 2:
                return c
            if c.get('fill') and c['fill'] != 'none' and G.point_in_poly(l, G.flatten(c)):
                return c
        else:
            if c.get('role') == 'vorlage' and not state.show_vorlagen:
                continue
            if G.point_in_poly(l, img_corners(c)):
                return c
    return None


def hit_object(state: AppState, p: dict, px: float, no_vorlage: bool = False) -> dict | None:
    """Oberstes getroffenes Objekt der Tafel; Linien/Fotos und Beschriftungen haben Vorrang vor Vorzeichnungen."""
    objs = state.page()['objs']
    for pss in range(1 if no_vorlage else 2):
        for o in reversed(objs):
            if o.get('type') == 'item':
                c = hit_child(state, o, p, px)
                if c and (pss == 1 or not is_vorlage(c)):
                    return o
                if pss == 0 and not o.get('hidden') and in_box(p, label_bbox(state, o), 0.6):
                    return o
            elif pss == 0 and not o.get('hidden') and in_box(p, text_bbox(state, o), 0.8):
                return o
    return None


def on_label(state: AppState, o: dict, p: dict, px: float) -> bool:
    """Klick auf die Beschriftung (und nicht auf eine Linie)?"""
    return o.get('type') == 'item' and in_box(p, label_bbox(state, o), 0.6) and not hit_child(state, o, p, px)


def rot_handle(item: dict, c: dict, px: float) -> dict:
    """Drehgriff eines Bildteils: {'base': Seitenpunkt, 'p': Seitenpunkt}."""
    cs = img_corners(c)
    top = {'x': (cs[0]['x'] + cs[1]['x']) / 2, 'y': (cs[0]['y'] + cs[1]['y']) / 2}
    cen = {'x': c['x'] + c['w'] / 2, 'y': c['y'] + c['h'] / 2}
    dx = top['x'] - cen['x']
    dy = top['y'] - cen['y']
    l = math.hypot(dx, dy) or 1
    off = 22 * px / isc(item)
    return {'base': to_page(item, top), 'p': to_page(item, {'x': top['x'] + dx / l * off, 'y': top['y'] + dy / l * off})}


def status_hint(state: AppState) -> str:
    it = state.sel_item()
    h = I18N.t(CALIB_HINT if state.calib else HINTS.get(state.tool, ''))
    if it and state.tool in ('pen', 'free', 'line', 'rect', 'ellipse'):
        h = I18N.t('Zeichnet in Fund {no} · N = neuer Fund', {'no': it.get('no') or I18N.t('(ohne Nr.)')}) + '  |  ' + h
    if state.tool == 'measure' and state.measure:
        h = measure_text(state, True)
    if state.drag_hint:                         # Hinweis des laufenden Ziehens hat Vorrang (S.dragHint im JS)
        h = state.drag_hint
    return h


# ---------- Grenzwarnungen ----------
WARN_KIND = {'frame': N_('kreuzt den Rahmen'), 'divider': N_('kreuzt eine Trennlinie'),
             'vsplit': N_('kreuzt eine senkrechte Trennlinie')}


def boundary_segs(state, pg: dict) -> list:
    """Rahmenkanten, waagrechte Sektor-Trennlinien und senkrechte Trennlinien der Tafel als Strecken
    [x0, y0, x1, y1, kind] – nur wenn die Tafel den Rahmen zeigt und der Stil die Linien zeichnet (boundarySegs im JS)."""
    st, segs = ST(state), []
    if not pg.get('showFrame'):
        return segs
    F = FRAME
    x1, y1 = F['x'] + F['w'], F['y'] + F['h']
    if st.get('frame'):
        segs += [[F['x'], F['y'], x1, F['y'], 'frame'], [x1, F['y'], x1, y1, 'frame'],
                 [x1, y1, F['x'], y1, 'frame'], [F['x'], y1, F['x'], F['y'], 'frame']]
    for i, l in enumerate(layout(pg)):
        if i > 0 and st.get('hlines'):
            segs.append([F['x'], l['y0'], x1, l['y0'], 'divider'])
        for c in cols(l['s']):
            if c['split'] and st.get('vlines'):
                segs.append([c['x0'], l['y0'], c['x0'], l['y1'], 'vsplit'])
    return segs


def poly_crosses(poly: list, sg: list, closed: bool) -> bool:
    """Kreuzt der Linienzug (Seiten-mm) die Strecke sg (polyCrosses im JS)? Kanten, deren BBox die Strecke
    (großzügig um 1e-6 mm erweitert; seg_x toleriert nur ~1e-9 relativ) nicht berührt, werden ohne seg_x
    übersprungen – das ändert das Ergebnis nie, spart aber den teuren Schnittpunkttest."""
    A, B = {'x': sg[0], 'y': sg[1]}, {'x': sg[2], 'y': sg[3]}
    e = 1e-6
    sx0, sx1 = min(sg[0], sg[2]) - e, max(sg[0], sg[2]) + e
    sy0, sy1 = min(sg[1], sg[3]) - e, max(sg[1], sg[3]) + e
    n = len(poly)
    for i in range(n if closed else n - 1):
        p = poly[i]
        q = poly[(i + 1) % n]
        px, py, qx, qy = p['x'], p['y'], q['x'], q['y']
        if ((px < sx0 and qx < sx0) or (px > sx1 and qx > sx1)
                or (py < sy0 and qy < sy0) or (py > sy1 and qy > sy1)):
            continue
        if seg_x(p, q, A, B):
            return True
    return False


def child_hull_bbox(c: dict) -> dict | None:
    """Konservative BBox eines Teils (lokal) OHNE Abflachen: Bilder über ihre gedrehten Ecken, Pfade über das
    Kontrollpolygon (Anker- und Griffpunkte) – die Bezierkurve liegt stets in dessen konvexer Hülle, die BBox des
    Kontrollpolygons ist also eine Obermenge der echten Kurven-BBox. O(Punkte) statt O(Punkte·Schritte)."""
    if c.get('t') == 'img':
        return G.poly_bbox(img_corners(c))
    pts = c.get('pts') or []
    if not pts:
        return None
    x0 = y0 = math.inf
    x1 = y1 = -math.inf
    for p in pts:
        px, py = p['x'], p['y']
        for qx, qy in ((px, py), (px + (p.get('ox') or 0), py + (p.get('oy') or 0)),
                       (px + (p.get('ix') or 0), py + (p.get('iy') or 0))):
            if qx < x0:
                x0 = qx
            if qx > x1:
                x1 = qx
            if qy < y0:
                y0 = qy
            if qy > y1:
                y1 = qy
    return {'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1}


def _hull_bbox_page(o: dict, hb: dict) -> dict:
    s = isc(o)
    return {'x0': o['x'] + hb['x0'] * s, 'y0': o['y'] + hb['y0'] * s,
            'x1': o['x'] + hb['x1'] * s, 'y1': o['y'] + hb['y1'] * s}


def _seg_overlaps(sg: list, b: dict) -> bool:
    return (min(sg[0], sg[2]) <= b['x1'] and max(sg[0], sg[2]) >= b['x0']
            and min(sg[1], sg[3]) <= b['y1'] and max(sg[1], sg[3]) >= b['y0'])


def check_boundaries(state: AppState) -> None:
    """Füllt state.warnings mit {'id', 'ch'?, 'kind', 'no'} für sichtbare Objekte der aktuellen Tafel, die eine
    Sektorgrenze, senkrechte Trennlinie oder den Rahmen kreuzen (checkBoundaries im JS). Erlaubt bleibt es trotzdem.
    Der BBox-Vorfilter nutzt für Funde die Kontrollpolygon-Hülle (child_hull_bbox) statt abgeflachter Kurven: sie ist
    eine Obermenge der echten BBox, kann also nur Kandidaten HINZUFÜGEN – der exakte Kreuzungstest (poly_crosses auf
    der bei 8 abgeflachten Kurve, identisch zum JS) entscheidet; die Warnliste bleibt byte-gleich zum JS, nur der
    Vorfilter ist billig (Budget ~15 ms je commit, siehe test_warnungen.test_check_boundaries_budget)."""
    pg = state.page()
    segs = boundary_segs(state, pg)
    out: list = []
    state.warnings = out
    state.warn_idx = 0
    if not segs:
        return
    for o in pg['objs']:
        if o.get('hidden'):
            continue
        if o.get('type') == 'item':
            hulls = [child_hull_bbox(c) for c in o['ch']]
            bb = None
            for hb in hulls:
                bb = G.union_bbox(bb, hb)
            b = _hull_bbox_page(o, bb) if bb else {'x0': o['x'], 'y0': o['y'], 'x1': o['x'], 'y1': o['y']}
        else:
            b = obj_bbox(state, o)
        near_segs = [sg for sg in segs if _seg_overlaps(sg, b)]
        if not near_segs:
            continue
        if o.get('type') == 'item':
            s = isc(o)                              # einmal je Fund statt je Punkt (to_page ruft sonst parse_scale)
            ox, oy = o['x'], o['y']
            for ci, c in enumerate(o['ch']):
                if c.get('hidden'):
                    continue
                hb = hulls[ci]
                if hb is None:
                    continue
                cb = _hull_bbox_page(o, hb)
                child_segs = [sg for sg in near_segs if _seg_overlaps(sg, cb)]
                if not child_segs:
                    continue
                if c.get('t') == 'img':
                    pts8 = img_corners(c)
                elif c.get('t') == 'path' and len(c.get('pts') or []) > 1:
                    pts8 = G.flatten(c, 8)
                else:
                    continue
                poly = [{'x': ox + q['x'] * s, 'y': oy + q['y'] * s} for q in pts8]   # = to_page(o, q)
                kinds: dict = {}
                for sg in child_segs:
                    if sg[4] not in kinds and poly_crosses(poly, sg, c.get('t') == 'img' or bool(c.get('closed'))):
                        kinds[sg[4]] = 1
                        out.append({'id': o['id'], 'ch': c['id'], 'kind': sg[4], 'no': o.get('no')})
        else:
            kinds2: dict = {}
            poly = [{'x': b['x0'], 'y': b['y0']}, {'x': b['x1'], 'y': b['y0']},
                    {'x': b['x1'], 'y': b['y1']}, {'x': b['x0'], 'y': b['y1']}]
            for sg in near_segs:
                if sg[4] not in kinds2 and poly_crosses(poly, sg, True):
                    kinds2[sg[4]] = 1
                    out.append({'id': o['id'], 'kind': sg[4], 'no': None})


def warn_label(state: AppState, w: dict) -> str:
    """Eine Zeile je Warnung: „Fund 3 kreuzt den Rahmen“ bzw. „Text kreuzt eine Trennlinie“ (warnLabel im JS)."""
    o = state.obj_by_id(w['id'])
    name = I18N.t('Text') if o and o.get('type') == 'text' \
        else I18N.t('Fund {no}', {'no': (o.get('no') if o else None) or I18N.t('(ohne Nr.)')})
    return name + ' ' + I18N.t(WARN_KIND[w['kind']])


# ---------- Messen (Lineal) ----------
def dec_ui(n: float, dig: int) -> str:
    """Zahl für die Oberfläche: deutsches Komma, bei englischer Oberfläche Punkt (decUI im JS)."""
    v = de(n, dig)
    return v.replace(',', '.', 1) if I18N.ui_lang() == 'en' else v


def seg_x(a: dict, b: dict, c: dict, d: dict) -> dict | None:
    """Schnittpunkt zweier Strecken oder None."""
    rx, ry = b['x'] - a['x'], b['y'] - a['y']
    qx, qy = d['x'] - c['x'], d['y'] - c['y']
    den = rx * qy - ry * qx
    if abs(den) < 1e-12:
        return None
    u = ((c['x'] - a['x']) * qy - (c['y'] - a['y']) * qx) / den
    v = ((c['x'] - a['x']) * ry - (c['y'] - a['y']) * rx) / den
    if -1e-9 <= u <= 1 + 1e-9 and -1e-9 <= v <= 1 + 1e-9:
        return {'x': a['x'] + u * rx, 'y': a['y'] + u * ry}
    return None


def measure_snap(state: AppState, p: dict, px: float, alt: bool = False, excl: dict | None = None) -> dict:
    """Messpunkt einrasten: Ankerpunkt > Schnittpunkt > auf Linie (Fundlinien, Rahmen, Trennlinien).
    excl = {'c': Linie, 'i': Index}: der bewegte Punkt wird ausgenommen, die bewegte Linie liefert nur ihre übrigen
    Punkte (keine Segmente). Liefert {'p', 'kind' ('point'|'cross'|'line'|None), 'd'}."""
    if not state.snap or alt:
        return {'p': p, 'kind': None}
    tol = SNAP_PX * px
    segs: list = []
    pt = None
    pg = state.page()

    def add_seg(a, b):
        if G.dist_seg(p, a, b) <= tol * 4:
            segs.append((a, b))
    for o in pg['objs']:
        if o.get('type') != 'item' or o.get('hidden'):
            continue
        bb = item_bbox(o, False)
        if p['x'] < bb['x0'] - tol * 4 or p['x'] > bb['x1'] + tol * 4 or p['y'] < bb['y0'] - tol * 4 or p['y'] > bb['y1'] + tol * 4:
            continue
        for c in o['ch']:
            if c.get('t') != 'path' or c.get('hidden') or len(c['pts']) < 1:
                continue
            ex = excl is not None and excl.get('c') is c
            for ai, a in enumerate(c['pts']):
                if ex and excl.get('i') == ai:
                    continue
                A = to_page(o, a)
                d = math.hypot(A['x'] - p['x'], A['y'] - p['y'])
                if d <= tol and (not pt or d < pt['d']):
                    pt = {'p': A, 'kind': 'point', 'd': d}
            if ex:                                      # die bewegte Linie selbst liefert nur ihre übrigen Punkte
                continue
            poly = [to_page(o, q) for q in G.flatten(c, 16)]
            for i in range(len(poly) - 1):
                add_seg(poly[i], poly[i + 1])
    if pg.get('showFrame'):
        st, F = ST(state), FRAME
        x1, y1 = F['x'] + F['w'], F['y'] + F['h']
        if st.get('frame'):
            for L in ((F['x'], F['y'], x1, F['y']), (x1, F['y'], x1, y1), (x1, y1, F['x'], y1), (F['x'], y1, F['x'], F['y'])):
                add_seg({'x': L[0], 'y': L[1]}, {'x': L[2], 'y': L[3]})
        for i, l in enumerate(layout(pg)):
            if i > 0 and st.get('hlines'):
                add_seg({'x': F['x'], 'y': l['y0']}, {'x': x1, 'y': l['y0']})
            for c in cols(l['s']):
                if c['split'] and st.get('vlines'):
                    add_seg({'x': c['x0'], 'y': l['y0']}, {'x': c['x0'], 'y': l['y1']})
    if pt:
        return pt
    cr = None
    n = len(segs)
    for i in range(n):
        si_, sie = segs[i]
        for j in range(i + 1, n):
            sj, sje = segs[j]
            if sie is sj or si_ is sje:                 # Nachbarstücke derselben Linie
                continue
            X = seg_x(si_, sie, sj, sje)
            if X:
                d = math.hypot(X['x'] - p['x'], X['y'] - p['y'])
                if d <= tol and (not cr or d < cr['d']):
                    cr = {'p': X, 'kind': 'cross', 'd': d}
    if cr:
        return cr
    ln = None
    for a, b in segs:
        dx, dy = b['x'] - a['x'], b['y'] - a['y']
        l2 = dx * dx + dy * dy
        u = max(0, min(1, ((p['x'] - a['x']) * dx + (p['y'] - a['y']) * dy) / l2)) if l2 else 0
        Q = {'x': a['x'] + u * dx, 'y': a['y'] + u * dy}
        d = math.hypot(Q['x'] - p['x'], Q['y'] - p['y'])
        if d <= tol and (not ln or d < ln['d']):
            ln = {'p': Q, 'kind': 'line', 'd': d}
    return ln or {'p': p, 'kind': None}


def measure_scale_at(state: AppState, p: dict) -> str:
    """Maßstab des Fundes an dieser Stelle, sonst Standardmaßstab der Tafel."""
    objs = state.page()['objs']
    for o in reversed(objs):
        if o.get('type') == 'item' and not o.get('hidden'):
            b = item_bbox(o, False)
            if b['x0'] <= p['x'] <= b['x1'] and b['y0'] <= p['y'] <= b['y1']:
                return o['scale']
    return state.page()['scale']


def measure_text(state: AppState, full: bool) -> str:
    m = state.measure
    if not m:
        return ''
    if m.get('path'):
        it, c = m['item'], m['path']
        poly = G.flatten(c, 32)
        L = 0.0
        for i in range(len(poly) - 1):
            L += math.hypot(poly[i + 1]['x'] - poly[i]['x'], poly[i + 1]['y'] - poly[i]['y'])
        pr = {'real': dec_ui(L, 1), 's': it['scale'], 'paper': dec_ui(L * isc(it), 1)}
        return I18N.t('Umfang: {real} mm am Original (M. {s}) · {paper} mm auf der Tafel' if c.get('closed')
                      else 'Linie: {real} mm am Original (M. {s}) · {paper} mm auf der Tafel', pr)
    a, b = m['a'], m['b']
    d = math.hypot(b['x'] - a['x'], b['y'] - a['y'])
    sc = m['scale']
    ang = math.atan2(-(float(b['y']) - a['y']), b['x'] - a['x']) * 180 / math.pi     # float: -0 wie im JS (±180°)
    if not full:
        return dec_ui(d / parse_scale(sc), 1) + ' mm'
    return I18N.t('{real} mm am Original (M. {s}) · {paper} mm auf der Tafel · {deg}°',
                  {'real': dec_ui(d / parse_scale(sc), 1), 's': sc, 'paper': dec_ui(d, 1), 'deg': dec_ui(ang, 1)})


def measure_hit(state: AppState, p: dict, px: float) -> dict | None:
    """Klick mit dem Messwerkzeug: oberste Linie unter dem Zeiger als {'item','path'}, sonst None."""
    for o in reversed(state.page()['objs']):
        if o.get('type') == 'item':
            c = hit_child(state, o, p, px)
            if c and c.get('t') == 'path':
                return {'item': o, 'path': c}
    return None


# ---------- Aktiver Fund / neue Pfade ----------
def active_item(state: AppState, p: dict) -> dict:
    """Ausgewählter Fund oder neuer leerer Fund bei p (wird ausgewählt). Wer mehr als 5 mm außerhalb des gewählten
    Fundes zu zeichnen beginnt, beginnt einen neuen Fund. Kein Commit."""
    it = state.sel_item()
    if it:
        bb, mg = item_bbox(it, False), 5
        if bb['x0'] - mg <= p['x'] <= bb['x1'] + mg and bb['y0'] - mg <= p['y'] <= bb['y1'] + mg:
            return it
    it = {'id': uid(), 'type': 'item', 'x': p['x'], 'y': p['y'], 'scale': state.page()['scale'], 'no': '', 'showScale': 'auto', 'ch': []}
    state.page()['objs'].append(it)
    state.sel = {'ids': [it['id']], 'child': None, 'anchors': [], 'seg': None}
    return it


def new_path(state: AppState, pts: list, closed: bool = False) -> dict:
    st = state.style
    return {'id': uid(), 't': 'path', 'pts': pts, 'closed': bool(closed), 'stroke': st['stroke'], 'width': st['width'], 'fill': st['fill'], 'dash': st['dash']}


def new_text(state: AppState, p: dict) -> dict:
    """Textobjekt bei p anlegen, auswählen, Werkzeug 'select', Commit (wie Text-Werkzeug)."""
    t = {'id': uid(), 'type': 'text', 'x': p['x'], 'y': p['y'], 'text': tp('Text', src=state), 'size': SZ['label'], 'bold': False, 'italic': False, 'align': 'start', 'font': None}
    state.page()['objs'].append(t)
    state.sel = {'ids': [t['id']], 'child': None, 'anchors': [], 'seg': None}
    set_tool(state, 'select')
    state.commit()
    return t


# ---------- Befehle für Funde ----------
def set_item_scale(it: dict, s: str) -> None:
    """Maßstab ändern, Inhaltsmitte bleibt stehen. Kein Commit."""
    b = item_bbox_local(it, True)
    s0 = isc(it)
    c = {'x': (b['x0'] + b['x1']) / 2, 'y': (b['y0'] + b['y1']) / 2} if b else {'x': 0, 'y': 0}
    P = {'x': it['x'] + c['x'] * s0, 'y': it['y'] + c['y'] * s0}
    it['scale'] = fmt_scale(parse_scale(s))
    sc = isc(it)
    it['x'] = P['x'] - c['x'] * sc
    it['y'] = P['y'] - c['y'] * sc


def restate_scale(it: dict, s: str) -> None:
    """Zeichnung bleibt auf dem Blatt gleich groß, gilt aber als anderer Maßstab (Originalmaße umgerechnet). Kein Commit."""
    f = isc(it) / parse_scale(s)
    for c in it['ch']:
        if c.get('t') == 'img':
            c['x'] *= f
            c['y'] *= f
            c['w'] *= f
            c['h'] *= f
        else:
            G.map_path(c, lambda x, y: {'x': x * f, 'y': y * f})
    if it.get('dia'):
        it['dia'] = js_round(it['dia'] * f * 100) / 100
    it['scale'] = fmt_scale(parse_scale(s))
    it['approx'] = False


# ---------- Ebenen ----------
def layer_name(o: dict) -> str:
    if o.get('type') == 'text':
        return I18N.t('Text „{text}“', {'text': str(o.get('text') if o.get('text') is not None else '').split('\n')[0][:18]})
    if o.get('type') == 'item':
        return I18N.t('Fund {no}', {'no': o.get('no') or I18N.t('(ohne Nr.)')})
    if o.get('t') == 'img':
        return (I18N.t('Vorzeichnung') if o.get('role') == 'vorlage' else I18N.t('Foto')) + (' · ' + o['name'][:16] if o.get('name') else '')
    if o.get('gen'):
        return I18N.t('Hilfslinie (ergänzt)')
    if o.get('stroke') == 'none':
        return I18N.t('Füllfläche')
    return ((I18N.t('Umriss') if o.get('closed') else I18N.t('Linie')) + (', ' + I18N.t('gefüllt') if o.get('fill') and o['fill'] != 'none' else '') +
            ' · ' + I18N.t('{n} Pkt.', {'n': len(o.get('pts') or [])}))


def move_in(arr: list, el, how) -> None:
    """how: 'front' (ans Ende = ganz vorne), 'back' (an den Anfang) oder ganzzahliger Schritt (+1 = vor, -1 = zurück)."""
    try:
        i = next(k for k, x in enumerate(arr) if x is el)
    except StopIteration:
        return
    arr.pop(i)
    j = len(arr) if how == 'front' else 0 if how == 'back' else max(0, min(len(arr), i + how))
    arr.insert(j, el)


def layer_target(state: AppState) -> dict | None:
    """{'arr', 'el'}: gewähltes Teil im Fund oder einzelnes gewähltes Objekt der Tafel."""
    sc = state.sel_child()
    if sc:
        return {'arr': sc['item']['ch'], 'el': sc['ch']}
    o = state.sel_objs()
    return {'arr': state.page()['objs'], 'el': o[0]} if len(o) == 1 else None


def layer_drop(arr: list, dragged, target) -> bool:
    """Ziehen & Ablegen in der Ebenenliste (wie drop im JS): dragged an die Stelle von target. True bei Änderung."""
    if dragged is target:
        return False
    ids = [id(x) for x in arr]
    if id(dragged) not in ids or id(target) not in ids:
        return False
    to = ids.index(id(target))
    arr.pop(ids.index(id(dragged)))
    arr.insert(to, dragged)
    return True


def transform_item(state: AppState, it: dict, kind: str, deg: float = 0) -> None:
    """kind 'flip' (horizontal spiegeln) oder 'rot' (deg im Uhrzeigersinn). Wirkt nur auf das gewählte Teil,
    wenn eines dieses Fundes ausgewählt ist. Commit."""
    sc = state.sel_child()
    lst = [sc['ch']] if sc and sc['item'] is it else list(it['ch'])
    bb = None
    for c in lst:
        bb = G.union_bbox(bb, child_bbox(c))
    if not bb:
        return
    cx = (bb['x0'] + bb['x1']) / 2
    cy = (bb['y0'] + bb['y1']) / 2
    if kind == 'rot' and not (sc and sc['item'] is it):          # ganzer Fund
        rotate_obj(it, deg, to_page(it, {'x': cx, 'y': cy}))
        return state.commit()
    a = (deg or 0) * math.pi / 180
    co, si = math.cos(a), math.sin(a)
    if kind == 'flip':
        f = lambda x, y: {'x': 2 * cx - x, 'y': y}  # noqa: E731
    else:
        f = lambda x, y: {'x': cx + (x - cx) * co - (y - cy) * si, 'y': cy + (x - cx) * si + (y - cy) * co}  # noqa: E731
    for c in lst:
        if c.get('t') == 'path':
            G.map_path(c, f)
            continue
        n = f(c['x'] + c['w'] / 2, c['y'] + c['h'] / 2)
        c['x'] = n['x'] - c['w'] / 2
        c['y'] = n['y'] - c['h'] / 2
        if kind == 'flip':
            c['flip'] = not c.get('flip')
            c['rot'] = -(c.get('rot') or 0)
        else:
            c['rot'] = (c.get('rot') or 0) + deg
    prof = child_by_id(it, it['vprof']) if it.get('vprof') else None
    if kind == 'flip' and prof is not None and any(c is prof for c in lst):
        it['profRight'] = not it.get('profRight')                 # sync_vessels baut korrekt neu auf
    state.commit()


# ---------- Transformieren: Auswahl drehen, skalieren, spiegeln, verschieben (wie js/app.js) ----------
REF_PT_DEFAULT = 4                      # Bezugspunkt 0…8 (3 × 3, zeilenweise); 4 = Mitte


def norm_deg(d: float) -> float:
    """Winkel auf (-180, 180] bringen, auf 3 Stellen gerundet (normDeg im JS)."""
    d = math.fmod(math.fmod(d, 360) + 360, 360)
    if d > 180:
        d -= 360
    return js_round(d * 1000) / 1000


def sel_bbox(state: AppState, objs: list | None = None) -> dict | None:
    """Gemeinsame Hülle der (ausgewählten) Objekte in Seiten-mm oder None."""
    b = None
    for o in (state.sel_objs() if objs is None else objs):
        b = G.union_bbox(b, obj_bbox(state, o))
    return b


def ref_point(b: dict, idx: int | None = None, state: AppState | None = None) -> dict:
    """Bezugspunkt idx (0…8) der Hülle b; ohne idx der eingestellte Bezugspunkt (state.ref_pt, Std. Mitte)."""
    if idx is None:
        idx = getattr(state, 'ref_pt', None) if state is not None else None
        idx = REF_PT_DEFAULT if idx is None else idx
    return {'x': b['x0'] + (b['x1'] - b['x0']) * (idx % 3) / 2, 'y': b['y0'] + (b['y1'] - b['y0']) * (idx // 3) / 2}


def rotate_obj(o: dict, deg: float, pv: dict) -> None:
    """Objekt um den Seitenpunkt pv drehen (deg im Uhrzeigersinn). Funde: Teile in Fundkoordinaten, Bilder drehen ihre
    Mitte und erhalten den Winkel zusätzlich; item.rot = Gesamtwinkel. Texte: Position und text.rot. Kein Commit."""
    a = deg * math.pi / 180
    co, si = math.cos(a), math.sin(a)
    if o.get('type') == 'item':
        lp = to_local(o, pv)

        def f(x, y):
            return {'x': lp['x'] + (x - lp['x']) * co - (y - lp['y']) * si, 'y': lp['y'] + (x - lp['x']) * si + (y - lp['y']) * co}
        for c in o['ch']:
            if c.get('t') == 'path':
                G.map_path(c, f)
                cx = c.get('clipX')
                if cx:                      # Schnittkante an der Achse dreht mit
                    q = f(cx['x'], cx.get('y') or 0)
                    c['clipX'] = {'x': q['x'], 'y': q['y'], 'rot': norm_deg((cx.get('rot') or 0) + deg), 'side': cx.get('side')}
                continue
            n = f(c['x'] + c['w'] / 2, c['y'] + c['h'] / 2)
            c['x'] = n['x'] - c['w'] / 2
            c['y'] = n['y'] - c['h'] / 2
            c['rot'] = norm_deg((c.get('rot') or 0) + deg)
        o['rot'] = norm_deg((o.get('rot') or 0) + deg)
        if o.get('vprof'):
            # Gedrehtes Gefäß: Neuaufbau würde Achse/Rand wieder senkrecht/waagerecht setzen -> Spiegelung aus,
            # Signatur auffrischen, damit sync_vessels nichts umbaut
            o['mirrorLive'] = False
            prof = child_by_id(o, o['vprof'])
            if prof:
                o['vsig'] = vessel_sig(o, prof)
    else:
        dx, dy = o['x'] - pv['x'], o['y'] - pv['y']
        o['x'] = pv['x'] + dx * co - dy * si
        o['y'] = pv['y'] + dx * si + dy * co
        o['rot'] = norm_deg((o.get('rot') or 0) + deg)


def scale_obj(o: dict, f: float, pv: dict) -> None:
    """Objekt um pv mit Faktor f skalieren: Funde über ihren Maßstab (Beschriftungsversatz mit), Texte über die
    Schriftgröße. Kein Commit."""
    o['x'] = pv['x'] + (o['x'] - pv['x']) * f
    o['y'] = pv['y'] + (o['y'] - pv['y']) * f
    if o.get('type') == 'item':
        o['scale'] = fmt_scale(isc(o) * f)
        lb = o.get('label')
        if lb:
            lb['dx'] = (lb.get('dx') or 0) * f
            lb['dy'] = (lb.get('dy') or 0) * f
    else:
        o['size'] = max(1, js_round((o.get('size') or 7) * f * 100) / 100)


def flip_obj(o: dict, vert: bool, pv: dict) -> None:
    """Objekt an der senkrechten (vert=False) bzw. waagerechten Achse durch pv spiegeln. Kein Commit."""
    if o.get('type') == 'item':
        lp = to_local(o, pv)
        if vert:
            def f(x, y):
                return {'x': x, 'y': 2 * lp['y'] - y}
        else:
            def f(x, y):
                return {'x': 2 * lp['x'] - x, 'y': y}
        for c in o['ch']:
            if c.get('t') == 'path':
                G.map_path(c, f)
                cx = c.get('clipX')
                if cx:
                    q, sd = f(cx['x'], cx.get('y') or 0), cx.get('side')
                    c['clipX'] = {'x': q['x'], 'y': q['y'], 'rot': norm_deg(-(cx.get('rot') or 0)),
                                  'side': sd if vert else 'left' if sd == 'right' else 'right'}
                continue
            n = f(c['x'] + c['w'] / 2, c['y'] + c['h'] / 2)
            c['x'] = n['x'] - c['w'] / 2
            c['y'] = n['y'] - c['h'] / 2
            c['flip'] = not c.get('flip')
            c['rot'] = norm_deg(180 - (c.get('rot') or 0) if vert else -(c.get('rot') or 0))
        o['rot'] = norm_deg(180 - (o.get('rot') or 0) if vert else -(o.get('rot') or 0))
        if o.get('vprof'):
            if vert:
                # Kopfüber: Neuaufbau würde den Rand wieder oben ansetzen -> Spiegelung aus, Signatur auffrischen
                o['mirrorLive'] = False
                prof = child_by_id(o, o['vprof'])
                if prof:
                    o['vsig'] = vessel_sig(o, prof)
            else:
                # Profil zeigt jetzt zur anderen Seite: sync_vessels baut mit dem neuen profRight korrekt neu auf
                o['profRight'] = not o.get('profRight')
    elif vert:
        o['y'] = 2 * pv['y'] - o['y']
    else:
        o['x'] = 2 * pv['x'] - o['x']


def rotate_sel(state: AppState, deg: float, pv: dict | None = None) -> bool:
    """Auswahl um pv (Std. Bezugspunkt) drehen. Commit. False, wenn nichts ausgewählt ist."""
    so = state.sel_objs()
    b = sel_bbox(state, so)
    if not b:
        return False
    pv = pv or ref_point(b, None, state)
    for o in so:
        rotate_obj(o, deg, pv)
    state.commit()
    return True


def scale_sel(state: AppState, f: float, pv: dict | None = None) -> bool:
    so = state.sel_objs()
    b = sel_bbox(state, so)
    if not b or not (f > 0):
        return False
    pv = pv or ref_point(b, None, state)
    for o in so:
        scale_obj(o, f, pv)
    state.commit()
    return True


def flip_sel(state: AppState, vert: bool) -> bool:
    """Auswahl um die Mitte ihrer Hülle spiegeln. Commit."""
    so = state.sel_objs()
    b = sel_bbox(state, so)
    if not b:
        return False
    pv = ref_point(b, 4)
    for o in so:
        flip_obj(o, vert, pv)
    state.commit()
    return True


def move_sel_to(state: AppState, axis: str, v: float, rp: dict, objs: list | None = None) -> None:
    """Felder X/Y: Auswahl so verschieben, dass der Bezugspunkt rp auf v liegt. Commit."""
    for o in (state.sel_objs() if objs is None else objs):
        o[axis] += v - rp[axis]
    state.commit()


NEED_OBJ = N_('Bitte zuerst ein Objekt anklicken.')


def rotate_child(it: dict, c: dict, deg: float, pv: dict) -> None:
    """Einzelnes Teil um den Seitenpunkt pv drehen (rotateChild im JS). Kein Commit."""
    a, lp = deg * math.pi / 180, to_local(it, pv)
    co, si = math.cos(a), math.sin(a)

    def f(x, y):
        return {'x': lp['x'] + (x - lp['x']) * co - (y - lp['y']) * si, 'y': lp['y'] + (x - lp['x']) * si + (y - lp['y']) * co}
    if c.get('t') == 'path':
        return G.map_path(c, f)
    n = f(c['x'] + c['w'] / 2, c['y'] + c['h'] / 2)
    c['x'], c['y'] = n['x'] - c['w'] / 2, n['y'] - c['h'] / 2
    c['rot'] = norm_deg((c.get('rot') or 0) + deg)


def scale_child(it: dict, c: dict, k: float, pv: dict) -> None:
    """Einzelnes Teil um den Seitenpunkt pv skalieren (scaleChild im JS). Kein Commit."""
    lp = to_local(it, pv)

    def f(x, y):
        return {'x': lp['x'] + (x - lp['x']) * k, 'y': lp['y'] + (y - lp['y']) * k}
    if c.get('t') == 'path':
        return G.map_path(c, f)
    n = f(c['x'], c['y'])
    c['x'], c['y'] = n['x'], n['y']
    c['w'] *= k
    c['h'] *= k


def xf_target(state: AppState) -> dict | None:
    """Worauf Verschieben/Drehen/Skalieren wirken: gewähltes Teil (Bild, Linie), sonst alle ausgewählten Objekte
    (xfTarget im JS): {'sc', 'it', 'list', 'pv', 'rot'(deg, pv), 'scale'(f, pv)}."""
    sc, so = state.sel_child(), state.sel_objs()
    if sc and not sc['ch'].get('gen'):
        it, c = sc['item'], sc['ch']
        cb = child_bbox(c)
        return {'sc': sc, 'it': None, 'list': [c],
                'pv': to_page(it, {'x': (cb['x0'] + cb['x1']) / 2, 'y': (cb['y0'] + cb['y1']) / 2}),
                'rot': lambda deg, pv: rotate_child(it, c, deg, pv), 'scale': lambda f, pv: scale_child(it, c, f, pv)}
    if not so:
        return None

    def rot(deg, pv):
        for o in so:
            rotate_obj(o, deg, pv)

    def scale(f, pv):
        for o in so:
            scale_obj(o, f, pv)
    return {'sc': None, 'it': state.sel_item(), 'list': so, 'pv': ref_point(sel_bbox(state, so), None, state), 'rot': rot, 'scale': scale}


def snapshot_objs(objs: list) -> list:
    return [clone(o) for o in objs]


def restore_snap(objs: list, snap: list) -> None:
    """Objekte an Ort und Stelle auf den Schnappschuss zurücksetzen (Identität der dicts bleibt)."""
    for o, s in zip(objs, snap):
        o.clear()
        o.update(clone(s))


def rot_handle_sel(b: dict, px: float) -> dict:
    """Drehgriff über der (gepolsterten) Auswahlhülle b."""
    return {'x': (b['x0'] + b['x1']) / 2, 'y': b['y0'] - 1.5 * px - 22 * px}


def handle_set(state: AppState, c: dict) -> list:
    """Sichtbare Bézier-Griffe wie in Illustrator: eigener Punkt beidseitig plus die zugewandten Nachbargriffe
    (voriger Punkt: Ausgangsgriff, nächster Punkt: Eingangsgriff; geschlossene Pfade laufen um). handleSet im JS.
    Liefert [{'i', 'ix', 'ox'}]."""
    n = len(c.get('pts') or [])
    m: dict = {}
    for i in state.sel.get('anchors') or []:
        if not 0 <= i < n:
            continue
        e = m.setdefault(i, {})
        e['ix'] = True
        e['ox'] = True
        pv = (i - 1 + n) % n if c.get('closed') else i - 1
        nx = (i + 1) % n if c.get('closed') else i + 1
        if pv >= 0 and pv != i:
            m.setdefault(pv, {})['ox'] = True
        if nx < n and nx != i:
            m.setdefault(nx, {})['ix'] = True
    return [{'i': k, 'ix': bool(v.get('ix')), 'ox': bool(v.get('ox'))} for k, v in sorted(m.items())]


def dia_handle(item: dict) -> dict | None:
    """Äußeres Ende der Randlinie eines ergänzten Gefäßes (Seitenkoordinaten) samt lokaler Achsenlage
    (diaHandle im JS): {'x', 'y', 'axL'} oder None."""
    if item.get('rot') and item.get('mirrorLive') is False:     # gedreht/gestürzt: Neuaufbau würde das Gefäß zerstören
        return None
    v = vessel_refs(item)
    if v['axis'] is None or v['rim'] is None or not (num(item.get('dia'), 0) > 0):
        return None
    r = item['dia'] * 5 * isc(item)
    x = v['axis'] - r if item.get('profRight') else v['axis'] + r
    return {'x': x, 'y': v['rim'], 'axL': to_local(item, {'x': v['axis'], 'y': v['rim']})['x']}


def cmd_flip_h(state: AppState) -> None:
    """Menü/Knopf „Horizontal spiegeln“: gewähltes Teil (Direktauswahl) oder ganze Auswahl. Commit."""
    sc = state.sel_child()
    if sc:
        transform_item(state, sc['item'], 'flip')
    else:
        flip_sel(state, False)


def cmd_flip_v(state: AppState) -> None:
    flip_sel(state, True)


def cmd_rotate(state: AppState, deg: float) -> None:
    """Menü/Knopf „15° drehen“: gewähltes Teil oder ganze Auswahl. Commit."""
    sc = state.sel_child()
    if sc:
        transform_item(state, sc['item'], 'rot', deg)
    else:
        rotate_sel(state, deg)


def replace_image(state: AppState, it: dict, c: dict, info: dict) -> str:
    """Überarbeitete Fassung an gleicher Stelle (replaceImage im JS): info = imaging.import_image-Ergebnis. Mitte,
    Drehung, Spiegelung, Deckkraft, Rolle und Ebene bleiben; Größe aus der dpi (>= 150), sonst gleiche Breite mit
    dem neuen Seitenverhältnis. Commit (ein Verlaufsschritt). Liefert die Meldung."""
    aid = uid()
    while aid in state.assets:
        aid = uid()
    state.assets[aid] = Asset(info['data_url'], info['width'], info['height'])
    cx, cy = c['x'] + c['w'] / 2, c['y'] + c['h'] / 2
    dpi = info.get('dpi') if info.get('dpi_trusted') else None
    w = info['width'] / dpi * 25.4 if dpi else c['w']
    hh = w * info['height'] / info['width']
    name = info.get('name') or ''
    c['asset'] = aid
    c['w'] = w
    c['h'] = hh
    c['x'] = cx - w / 2
    c['y'] = cy - hh / 2
    c['name'] = name
    state.commit()
    return I18N.t('„{name}“ ersetzt das Bild an gleicher Stelle ({w} × {h} mm).', {'name': name, 'w': dec_ui(w, 0), 'h': dec_ui(hh, 0)})


def js_json(v) -> str:
    """JSON.stringify aus JavaScript (Zahlen wie String(number), keine Leerzeichen, null für None/NaN)."""
    if v is None:
        return 'null'
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return js_str(v) if math.isfinite(v) else 'null'
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, dict):
        return '{' + ','.join(json.dumps(str(k), ensure_ascii=False) + ':' + js_json(x) for k, x in v.items()) + '}'
    if isinstance(v, (list, tuple)):
        return '[' + ','.join(js_json(x) for x in v) + ']'
    return json.dumps(v, ensure_ascii=False)


def vessel_parts(it: dict, prof: dict) -> list:
    """Profilteile eines Gefäßes (vesselParts): das Hauptprofil plus alle als „Gehört zum Gefäßprofil“ markierten,
    nicht erzeugten Linien (it.vparts) mit mindestens zwei Punkten."""
    out = [prof]
    for cid in it.get('vparts') or []:
        c = child_by_id(it, cid)
        if c and c is not prof and c.get('t') == 'path' and not c.get('gen') and len(c.get('pts') or []) >= 2:
            out.append(c)
    return out


def vessel_sig(it: dict, prof: dict) -> str:
    """Signatur von Profil(teilen) + Ø-Optionen (vesselSig im JS, gespeichert als item.vsig – austauschbar)."""
    parts = vessel_parts(it, prof)
    base = [prof['pts'], prof.get('closed'), it.get('dia'), it.get('diaUnsure'), it.get('profRight')]
    if len(parts) > 1:
        base.append([[c.get('id'), c['pts'], c.get('closed')] for c in parts[1:]])
    return js_json(base)


def vessel_profile(state: AppState, it: dict) -> dict | None:
    """Profil für „Gefäß ergänzen“: gewählte (nicht erzeugte) Linie – außer einem Profilteil –, sonst item.vprof,
    sonst die höchste Linie."""
    sc = state.sel_child()
    prof = sc['ch'] if sc and sc['item'] is it and sc['ch'].get('t') == 'path' and not sc['ch'].get('gen') else None
    if prof and it.get('vprof') and prof.get('id') in (it.get('vparts') or []):      # ein Teil ist nicht das Hauptprofil
        prof = child_by_id(it, it['vprof']) or prof
    if not prof and it.get('vprof'):
        prof = child_by_id(it, it['vprof'])
    if not prof:
        best_h = None
        for c in it['ch']:
            if c.get('t') != 'path' or c.get('gen') or c.get('stroke') == 'none':
                continue
            b = child_bbox(c)
            hh = b['y1'] - b['y0']
            if prof is None or hh > best_h:
                prof = c
                best_h = hh
    return prof


def vessel_core(state: AppState, it: dict, prof: dict | None) -> bool:
    """Achse, Randlinie und gespiegelte Außenkontur aus allen Profilteilen erzeugen (vesselCore, ohne Verlauf). Die Linien
    tragen gen = Profil-ID und stehen direkt hinter dem Profil. Lücken zwischen den Teilen (z. B. Rand- und Bodenscherbe)
    werden außen, innen und auf der Gegenseite gestrichelt ergänzt; ragt ein Teil über die Achse (z. B. ein Boden),
    bekommt es clipX. Liefert False ohne Profil/Ø."""
    dia = num(it.get('dia'), 0)
    if not (dia > 0) or not prof or len(prof['pts']) < 2:
        return False
    pid = prof.get('id')
    keep = [c for c in it['ch'] if not (c.get('gen') and (c.get('gen') is True or c.get('gen') == pid))]
    at = next((k + 1 for k, c in enumerate(keep) if c is prof), 0)
    s = isc(it)
    right = bool(it.get('profRight'))
    parts = vessel_parts(it, prof)
    polys = []
    for c in parts:
        pl = G.flatten(c, 24)
        polys.append(pl + [pl[0]] if c.get('closed') else pl)
    top = polys[0][0]
    bb = None
    for pl in polys:
        bb = G.union_bbox(bb, G.poly_bbox(pl))
        for q in pl:
            if q['y'] < top['y'] - 1e-6 or (abs(q['y'] - top['y']) < 1e-6 and (q['x'] > top['x'] if right else q['x'] < top['x'])):
                top = q          # Außenkante der Randlippe: links beim Links-, rechts beim Rechtsprofil
    r = dia * 5
    ax = top['x'] - r if right else top['x'] + r

    def mir(x):
        return 2 * ax - x

    rows = []          # je Höhe: äußerste und innerste Kante über alle Teile, oder None in einer Lücke
    y = top['y']
    while y <= bb['y1'] + 1e-6:
        ext = inn = None
        for pl in polys:
            for i in range(len(pl) - 1):
                a, b = pl[i], pl[i + 1]
                if (a['y'] <= y <= b['y']) or (b['y'] <= y <= a['y']):
                    flat = abs(b['y'] - a['y']) < 1e-9
                    if flat:
                        x = max(a['x'], b['x']) if right else min(a['x'], b['x'])
                    else:
                        x = a['x'] + (y - a['y']) / (b['y'] - a['y']) * (b['x'] - a['x'])
                    if ext is None or (x > ext if right else x < ext):
                        ext = x
                    xi = (min(a['x'], b['x']) if right else max(a['x'], b['x'])) if flat else x
                    if inn is None or (xi < inn if right else xi > inn):
                        inn = xi
        rows.append(None if ext is None else {'y': y, 'ext': ext, 'inn': inn})
        y += 0.2
    runs, cur = [], None
    for rw in rows:
        if not rw:
            cur = None
            continue
        if cur is None:
            cur = []
            runs.append(cur)
        cur.append(rw)
    gen = []

    def add(pts, dashed=False):
        p = new_path(state, pts, False)
        p['gen'] = pid
        p['fill'] = 'none'
        p['dash'] = 'dashed' if dashed else 'solid'
        p['stroke'] = prof.get('stroke') or INK
        p['width'] = prof.get('width') or state.style.get('width')
        gen.append(p)

    gap = min(r * 0.14, 14) if it.get('diaUnsure') else 0
    drop = 1.6 / s
    sgn = lambda v: (v > 0) - (v < 0)  # noqa: E731
    if gap:
        add([G.pt(top['x'], top['y']), G.pt(ax - sgn(ax - top['x']) * gap, top['y'])])
        add([G.pt(ax + sgn(ax - top['x']) * gap, top['y']), G.pt(mir(top['x']), top['y'])])
    else:
        add([G.pt(top['x'], top['y']), G.pt(mir(top['x']), top['y'])])
    add([G.pt(ax, top['y'] + (drop if gap else 0)), G.pt(ax, bb['y1'] + drop)])
    for k, run in enumerate(runs):
        env = [{'x': mir(rw['ext']), 'y': rw['y']} for rw in run]
        if len(env) > 2:
            add(G.smooth(G.rdp(env, 0.06), False, 40))
        if k + 1 < len(runs):          # Lücke bis zum nächsten Teil: gestrichelt ergänzen
            A, B = run[-1], runs[k + 1][0]
            add([G.pt(mir(A['ext']), A['y']), G.pt(mir(B['ext']), B['y'])], True)          # Gegenseite (Außenansicht)
            add([G.pt(A['ext'], A['y']), G.pt(B['ext'], B['y'])], True)                    # Schnitt außen
            if abs(A['inn'] - A['ext']) > 1e-6 or abs(B['inn'] - B['ext']) > 1e-6:
                add([G.pt(A['inn'], A['y']), G.pt(B['inn'], B['y'])], True)                # Schnitt innen
    # was von einem Profilteil über die Achse hinausragt (z. B. ein Boden), wird ausgeblendet;
    # Linien, die kein Profilteil (mehr) sind, verlieren eine alte Ausblendung
    for c in it['ch']:
        if c.get('t') == 'path' and not c.get('gen') and not any(c is p for p in parts):
            c.pop('clipX', None)
    for c, pl in zip(parts, polys):
        pb = G.poly_bbox(pl)
        if (pb['x0'] < ax) if right else (pb['x1'] > ax):
            c['clipX'] = {'x': ax, 'side': 'right' if right else 'left'}
        else:
            c.pop('clipX', None)
    it['ch'] = keep[:at] + gen + keep[at:]
    it['vprof'] = pid
    it['vsig'] = vessel_sig(it, prof)
    return True


def toggle_vpart(state: AppState, it: dict, c: dict, on: bool) -> None:
    """„Gehört zum Gefäßprofil“: Linie in it.vparts aufnehmen/entfernen; ohne Live-Spiegelung direkt neu aufbauen.
    Kein Commit."""
    cid = c.get('id')
    vp = it['vparts'] = [i for i in (it.get('vparts') or []) if i != cid]
    if on:
        vp.append(cid)
    if it.get('mirrorLive') is False:
        pr = child_by_id(it, it.get('vprof'))
        if pr:
            vessel_core(state, it, pr)


JOIN_NEED_AXIS = N_('Bitte zuerst beim oberen Fund „Achse & Spiegelung erzeugen“.')
JOIN_DONE = N_('Zu einem Gefäß verbunden – Lücken im Umriss sind gestrichelt ergänzt.')


def join_vessels(state: AppState) -> str | None:
    """Mehrere Funde (z. B. Rand- und Bodenscherbe) an der gemeinsamen Achse zu einem Gefäß zusammenlegen (joinVessels).
    Hauptfund = der oberste gewählte Fund mit Achse und Ø; die übrigen werden an dessen Achse ausgerichtet, ihre Linien
    und Bilder übernommen (Linien als Profilteile) und die Funde entfernt. Commit. Liefert die Meldung (None bei < 2)."""
    so = [o for o in state.sel_objs() if o.get('type') == 'item']
    if len(so) < 2:
        return None
    cand = [o for o in so if o.get('vprof') and num(o.get('dia'), 0) > 0]
    cand.sort(key=lambda o: item_bbox(o, True)['y0'])
    if not cand:
        return I18N.t(JOIN_NEED_AXIS)
    prim = cand[0]
    p_ax = vessel_refs(prim)['axis']
    for o in so:
        if o is prim:
            continue
        o_ax = vessel_refs(o)['axis']
        shift = p_ax - o_ax if o_ax is not None and p_ax is not None else 0
        f = isc(o) / isc(prim)
        for c in o['ch']:
            if c.get('gen'):
                continue
            nc = clone(c)
            nc['id'] = uid()
            nc.pop('clipX', None)
            if nc.get('t') == 'path':
                def mp(x, y, o=o, shift=shift):
                    P0 = to_page(o, {'x': x, 'y': y})
                    return to_local(prim, {'x': P0['x'] + shift, 'y': P0['y']})
                G.map_path(nc, mp)
            elif nc.get('t') == 'img':
                P0 = to_page(o, {'x': nc['x'], 'y': nc['y']})
                Q0 = to_local(prim, {'x': P0['x'] + shift, 'y': P0['y']})
                nc['x'], nc['y'] = Q0['x'], Q0['y']
                nc['w'] *= f
                nc['h'] *= f
            prim['ch'].append(nc)
            if nc.get('t') == 'path' and nc.get('stroke') != 'none':
                if not prim.get('vparts'):
                    prim['vparts'] = []
                prim['vparts'].append(nc['id'])
        objs = state.page()['objs']
        del objs[next(k for k, x in enumerate(objs) if x is o)]
    state.sel = {'ids': [prim['id']], 'child': None, 'anchors': [], 'seg': None}
    if prim.get('mirrorLive') is False:
        pr = child_by_id(prim, prim.get('vprof'))
        if pr:
            vessel_core(state, prim, pr)
    state.commit()
    return I18N.t(JOIN_DONE)


def offset_path(state: AppState, it: dict, c: dict, d: float) -> dict:
    """Parallelkurve (offsetPath): Linie um d mm (Originalmaß) versetzen – zur Gefäßachse hin, sonst rechts der
    Laufrichtung. Übernimmt Strich, Stärke und Strichart, ohne Füllung. Liefert den neuen Pfad (nicht eingefügt)."""
    poly = G.flatten(c, 24)
    v = vessel_refs(it)
    ax_l = None
    if v['axis'] is not None:
        ax_l = to_local(it, {'x': v['axis'], 'y': v['rim'] if v['rim'] is not None else 0})['x']
    n = len(poly)
    out = []
    for i in range(n):
        p0, p1 = poly[max(0, i - 1)], poly[min(n - 1, i + 1)]
        dx, dy = p1['x'] - p0['x'], p1['y'] - p0['y']
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L * d, dx / L * d          # rechte Normale (y nach unten)
        a = {'x': poly[i]['x'] + nx, 'y': poly[i]['y'] + ny}
        b = {'x': poly[i]['x'] - nx, 'y': poly[i]['y'] - ny}
        out.append(a if ax_l is None else (a if abs(a['x'] - ax_l) < abs(b['x'] - ax_l) else b))
    np_ = new_path(state, G.smooth(G.rdp(out, max(0.03, d * 0.02)), bool(c.get('closed')), 60), c.get('closed'))
    np_['stroke'] = c.get('stroke')
    np_['width'] = c.get('width')
    np_['dash'] = c.get('dash')
    np_['fill'] = 'none'
    return np_


INNER_DONE = N_('Innenseite als Parallelkurve erzeugt – mit der Direktauswahl nachbearbeiten.')


def add_inner_side(state: AppState, it: dict, c: dict, d: float) -> str | None:
    """„Innenseite erzeugen …“: Parallelkurve direkt hinter der Linie einfügen und wählen. Commit. None bei d <= 0."""
    if not (d > 0):
        return None
    np_ = offset_path(state, it, c, d)
    idx = next(k for k, x in enumerate(it['ch']) if x is c)
    it['ch'].insert(idx + 1, np_)
    state.sel['child'] = {'item': it['id'], 'id': np_['id']}
    state.commit()
    return I18N.t(INNER_DONE)


def build_vessel(state: AppState, it: dict) -> str:
    """Gefäß ergänzen: Mittelachse, Randlinie und gespiegelte Außenkontur aus Profil + Durchmesser (cm).
    Liefert die Erfolgsmeldung, wirft ValueError(deutsche Meldung) bei fehlendem Ø oder Profil. Commit."""
    dia = num(it.get('dia'), 0)
    if not (dia > 0):
        raise ValueError(I18N.t('Bitte zuerst den Randdurchmesser (cm) eintragen.'))
    prof = vessel_profile(state, it)
    if not prof:
        raise ValueError(I18N.t('Bitte zuerst das Profil (Schnitt) zeichnen.'))
    vessel_core(state, it, prof)
    it['label'] = {'dx': 0, 'dy': 0}
    msg = I18N.t('Gefäß ergänzt (Ø {d} cm). Die neuen Linien lassen sich mit der Direktauswahl nachbearbeiten.', {'d': de(dia, 1)})
    state.commit()
    return msg


def sync_vessels(state: AppState) -> None:
    """Gegenseite automatisch nachführen, wenn sich Profil, Ø oder Optionen geändert haben (syncVessels, in commit())."""
    for pg in state.doc['pages']:
        for it in pg['objs']:
            if it.get('type') != 'item' or not it.get('vprof') or it.get('mirrorLive') is False:
                continue
            prof = child_by_id(it, it['vprof'])
            if not prof:
                vp = it['vprof']
                it['ch'] = [c for c in it['ch'] if c.get('gen') != vp]
                for c in it['ch']:
                    c.pop('clipX', None)
                it.pop('vprof', None)
                it.pop('vsig', None)
                continue
            if it.get('vsig') != vessel_sig(it, prof):
                vessel_core(state, it, prof)


DETACH_MSG = N_('Als eigener Fund herausgelöst – lässt sich jetzt einzeln greifen, verschieben und spiegeln.')


def detach_child(state: AppState, it: dict, c: dict) -> str:
    """Linie (samt ihrer erzeugten Linien) als eigenen Fund an gleicher Stelle herauslösen (detachChild). Der neue Fund
    wird ausgewählt. Kein Commit. Liefert die Meldung."""
    n = {'id': uid(), 'type': 'item', 'x': it['x'], 'y': it['y'], 'scale': it['scale'], 'no': '', 'showScale': 'auto', 'ch': []}
    cid = c.get('id')
    moving = [c] + [x for x in it['ch'] if x.get('gen') and x.get('gen') == cid]
    it['ch'] = [x for x in it['ch'] if not any(x is m for m in moving)]
    if it.get('vparts'):
        it['vparts'] = [i for i in it['vparts'] if i != cid]
    n['ch'] = moving
    if it.get('vprof') == cid:
        n['vprof'] = it['vprof']
        for k in ('vsig', 'dia', 'diaUnsure', 'profRight'):          # wie im JS: undefined wird nicht gespeichert
            if k in it:
                n[k] = it[k]
        it.pop('vprof', None)
        it.pop('vsig', None)
        for x in it['ch']:          # ohne Profil gibt es keine Achse mehr: übrige Teile nicht mehr ausblenden
            x.pop('clipX', None)
    else:
        c.pop('clipX', None)
    objs = state.page()['objs']
    objs.insert(objs.index(it) + 1, n)
    state.sel = {'ids': [n['id']], 'child': None, 'anchors': [], 'seg': None}
    return I18N.t(DETACH_MSG)


def calibrate_item(item: dict, a: dict, b: dict, real_mm: float) -> bool:
    """Kalibrieren: a, b = lokale Punkte (Fund-mm), real_mm = wahre Länge. Skaliert alle Teile um a. Kein Commit."""
    d = math.hypot(b['x'] - a['x'], b['y'] - a['y'])
    if not (real_mm and real_mm > 0 and d > 0):
        return False
    f = real_mm / d
    for ch in item['ch']:
        if ch.get('t') == 'img':
            cx = a['x'] + (ch['x'] + ch['w'] / 2 - a['x']) * f
            cy = a['y'] + (ch['y'] + ch['h'] / 2 - a['y']) * f
            ch['w'] *= f
            ch['h'] *= f
            ch['x'] = cx - ch['w'] / 2
            ch['y'] = cy - ch['h'] / 2
        else:
            G.map_path(ch, lambda x, y: {'x': a['x'] + (x - a['x']) * f, 'y': a['y'] + (y - a['y']) * f})
    item['approx'] = False
    return True


def calib_message(item: dict) -> str:
    return I18N.t('Kalibriert – der Fund ist jetzt maßstäblich (M. {s}).', {'s': item['scale']})


def set_image_width(c: dict, w: float) -> None:
    """Bildbreite (Original-mm) setzen, Mitte bleibt. Kein Commit."""
    if w > 0:
        f = w / c['w']
        cx = c['x'] + c['w'] / 2
        cy = c['y'] + c['h'] / 2
        c['w'] = w
        c['h'] *= f
        c['x'] = cx - c['w'] / 2
        c['y'] = cy - c['h'] / 2


def toggle_corner(path: dict, i: int) -> None:
    """Ecke <-> Kurve an Punkt i (Direktauswahl-Doppelklick). Kein Commit."""
    c = path
    n = len(c['pts'])
    a = c['pts'][i]
    if a.get('ix') or a.get('iy') or a.get('ox') or a.get('oy'):
        a['ix'] = a['iy'] = a['ox'] = a['oy'] = 0
        return
    if c.get('closed'):
        A, B = c['pts'][(i - 1 + n) % n], c['pts'][(i + 1) % n]
    else:
        A = c['pts'][i - 1] if i > 0 else None
        B = c['pts'][i + 1] if i + 1 < n else None
    if A and B:
        tx = B['x'] - A['x']
        ty = B['y'] - A['y']
        tl = math.hypot(tx, ty) or 1
        la = math.hypot(a['x'] - A['x'], a['y'] - A['y']) / 3
        lb = math.hypot(B['x'] - a['x'], B['y'] - a['y']) / 3
        a['ix'] = -tx / tl * la
        a['iy'] = -ty / tl * la
        a['ox'] = tx / tl * lb
        a['oy'] = ty / tl * lb


# ---------- Stil ----------
def style_targets(state: AppState) -> list:
    sc = state.sel_child()
    if sc:
        return [sc['ch']] if sc['ch'].get('t') == 'path' else []
    out = []
    for o in state.sel_objs():
        if o.get('type') == 'item':
            out.extend(c for c in o['ch'] if c.get('t') == 'path')
    return out


def set_style(state: AppState, key: str, value, final: bool = False) -> None:
    """Zeichenstil setzen und auf ausgewählte Pfade anwenden. final -> commit(), sonst notify('live')."""
    state.style[key] = value
    for c in style_targets(state):
        if c.get('stroke') == 'none' and key != 'fill':
            continue
        if key == 'fill' and not c.get('closed') and value != 'none':
            continue
        c[key] = value
    if final:
        state.commit()
    else:
        state.notify('live')


def style_from_path(state: AppState, c: dict) -> None:
    """Stil übernehmen, wenn in der Direktauswahl ein Pfad gewählt wird."""
    state.style = {'stroke': c.get('stroke'), 'width': c.get('width'), 'fill': c.get('fill') or 'none', 'dash': c.get('dash') or 'solid'}


# ---------- Pfade nachträglich bearbeiten (wie Photoshop/Illustrator) ----------
PEN_HINT = {'close': N_('Klick: Linie schließen'), 'join': N_('Klick: mit dieser Linie verbinden'),
            'continue': N_('Klick: diese Linie fortsetzen'), 'remove': N_('Klick: Ankerpunkt löschen'),
            'add': N_('Klick: Ankerpunkt hinzufügen')}
PEN_MARK = {'close': '○', 'join': '⊃', 'continue': '↗', 'remove': '−', 'add': '+'}
CONTINUE_MSG = N_('Linie wird fortgesetzt – weiterklicken; Enter = fertig')


def editable_path(c) -> bool:
    return bool(c) and c.get('t') == 'path' and not c.get('hidden') and len(c.get('pts') or []) >= 1


def hit_anchor_idx(it: dict, c: dict, p: dict, px: float, tol: float = 6) -> int:
    """Index des getroffenen Ankerpunkts (oberster zuerst) oder -1."""
    for i in range(len(c['pts']) - 1, -1, -1):
        if near(p, to_page(it, c['pts'][i]), tol or 6, px):
            return i
    return -1


def hit_segment(it: dict, c: dict, p: dict, px: float) -> dict | None:
    """Getroffenes Segment {'seg','t'} (6 Bildschirm-px) oder None."""
    if len(c['pts']) < 2:
        return None
    nr = G.nearest(c, to_local(it, p))
    if nr['seg'] < 0 or nr['dist'] > 6 * px / isc(it):
        return None
    tt = nr['t'] - math.floor(nr['t'])
    if nr['t'] >= 1:
        tt = 1
    return {'seg': nr['seg'], 't': tt}


def find_endpoint(state: AppState, p: dict, px: float, except_=None) -> dict | None:
    """Offenes Linienende unter dem Zeiger (oberste zuerst): {'item','ch','end'} mit end 'end' oder 'start'."""
    objs = state.page()['objs']
    for it in reversed(objs):
        if it.get('type') != 'item' or it.get('hidden'):
            continue
        for c in reversed(it['ch']):
            if not editable_path(c) or c.get('closed') or len(c['pts']) < 2 or c is except_:
                continue
            if near(p, to_page(it, c['pts'][-1]), 7, px):
                return {'item': it, 'ch': c, 'end': 'end'}
            if near(p, to_page(it, c['pts'][0]), 7, px):
                return {'item': it, 'ch': c, 'end': 'start'}
    return None


def is_smooth(a: dict) -> bool:
    ix, iy, ox, oy = a.get('ix') or 0, a.get('iy') or 0, a.get('ox') or 0, a.get('oy') or 0
    return bool((ix or iy) and (ox or oy)
                and abs(ix * oy - iy * ox) < 1e-3 * math.hypot(ix, iy) * math.hypot(ox, oy) + 1e-9
                and ix * ox + iy * oy < 0)


def bend_weights(t: float) -> tuple:
    """Bernstein-Gewichte (b1, b2, den) zum Biegen eines Segments an Parameter t (auf 0,15…0,85 begrenzt)."""
    tt = max(0.15, min(0.85, t))
    b1, b2 = 3 * (1 - tt) * (1 - tt) * tt, 3 * (1 - tt) * tt * tt
    return b1, b2, b1 * b1 + b2 * b2


def bend_segment(s0: dict, s1: dict, o0: tuple, i1: tuple, dx: float, dy: float, b1: float, b2: float, den: float) -> None:
    """Segment s0->s1 so biegen, dass der gezogene Kurvenpunkt um (dx, dy) (lokale mm) folgt; o0/i1 = Griffe beim
    Drücken. Nur dieses Segment ändert sich, die Griffe der Nachbarsegmente bleiben (wie tools.direct.down im JS)."""
    s0['ox'] = o0[0] + dx * b1 / den
    s0['oy'] = o0[1] + dy * b1 / den
    s1['ix'] = i1[0] + dx * b2 / den
    s1['iy'] = i1[1] + dy * b2 / den


def pen_hover(state: AppState, p: dict, px: float) -> dict | None:
    """Was ein Klick mit dem Zeichenstift hier bewirken würde (penHover): kind close/join/continue/remove/add."""
    if state.pen:
        it = state.obj_by_id(state.pen['item'])
        path = child_by_id(it, state.pen['path']) if it else None
        if not path:
            return None
        if len(path['pts']) >= 2 and near(p, to_page(it, path['pts'][0]), 7, px):
            return {'kind': 'close'}
        ep = find_endpoint(state, p, px, path)
        return dict(ep, kind='join') if ep else None
    e = find_endpoint(state, p, px, None)
    if e:
        return dict(e, kind='continue')
    si, sc = state.sel_item(), state.sel_child()
    lst = []
    if sc and sc['ch'].get('t') == 'path':
        lst = [(sc['item'], sc['ch'])]
    elif si:
        lst = [(si, c) for c in si['ch'] if editable_path(c) and not c.get('gen')]
    for it, c in lst:
        ai = hit_anchor_idx(it, c, p, px)
        if ai >= 0:
            return {'kind': 'remove', 'item': it, 'ch': c, 'i': ai}
        hs = hit_segment(it, c, p, px)
        if hs:
            return {'kind': 'add', 'item': it, 'ch': c, 'seg': hs['seg'], 't': hs['t']}
    return None


def join_paths(it: dict, path: dict, hv: dict) -> None:
    """Gezeichneten Pfad mit dem Linienende hv (aus find_endpoint) verbinden; der andere Pfad wird entfernt."""
    other, oit = hv['ch'], hv['item']
    f = isc(oit) / isc(it)
    if hv['end'] == 'end':
        G.reverse(other)
    add = []
    for q in other['pts']:
        P = to_local(it, to_page(oit, q))
        add.append({'x': P['x'], 'y': P['y'], 'ix': (q.get('ix') or 0) * f, 'iy': (q.get('iy') or 0) * f,
                    'ox': (q.get('ox') or 0) * f, 'oy': (q.get('oy') or 0) * f})
    if add and path['pts']:
        last = path['pts'][-1]
        if math.hypot(last['x'] - add[0]['x'], last['y'] - add[0]['y']) < 1e-6:
            last['ox'], last['oy'] = add[0]['ox'], add[0]['oy']
            add.pop(0)
    path['pts'] = path['pts'] + add
    if other in oit['ch']:
        oit['ch'].remove(other)


PT_HINT = {'add': N_('Klick: Ankerpunkt hinzufügen'), 'remove': N_('Klick: Ankerpunkt löschen'),
           'anchor': N_('Hier ist schon ein Punkt – ziehen verschiebt ihn'),
           'line': N_('Auf einen Punkt der Linie klicken, um ihn zu löschen')}
LINE_GONE_MSG = N_('Linie entfernt – es blieb nur ein Punkt übrig.')


def remove_anchor(c: dict, i: int) -> None:
    """Ankerpunkt i entfernen und die beiden Nachbarn direkt verbinden (removeAnchor). Bei einem glatten Punkt werden die
    zugewandten Griffe der Nachbarn verlängert (Umkehrung von G.insert_point), damit die Kurve ihre Form möglichst behält."""
    pts = c['pts']
    n, a, closed = len(pts), pts[i], c.get('closed')
    A = pts[(i - 1) % n] if closed or i > 0 else None
    B = pts[(i + 1) % n] if closed or i < n - 1 else None
    if A is not None and B is not None and A is not B and is_smooth(a):
        li, lo = math.hypot(a['ix'], a['iy']), math.hypot(a['ox'], a['oy'])
        t = max(0.1, min(0.9, li / (li + lo)))
        A['ox'] = (A.get('ox') or 0) / t
        A['oy'] = (A.get('oy') or 0) / t
        B['ix'] = (B.get('ix') or 0) / (1 - t)
        B['iy'] = (B.get('iy') or 0) / (1 - t)
    pts.pop(i)
    if closed and len(pts) == 2 and not any(q.get(k) for q in pts for k in ('ix', 'iy', 'ox', 'oy')):
        c['closed'] = False                     # keine Fläche mehr


def pt_hit(state: AppState, p: dict, px: float, delete: bool) -> dict | None:
    """Werkzeuge „Punkt hinzufügen/löschen“: Was liegt unter dem Zeiger (ptHit)? Die gewählte Linie hat Vorrang, dann die
    oberste. kind: add (neuer Punkt in seg bei t), anchor (vorhandener Punkt i), remove (Punkt i löschen), line (Linie ohne
    Punkt), gen (automatische Gegenseite; ch = Profil)."""
    sc = state.sel_child()
    lst, gens = [], []

    def put(it, c):
        if not editable_path(c) or len(c['pts']) < 2:
            return
        s = isc(it)
        l = to_local(it, p)
        tol = 7 * px / s + (c.get('width') or 0.5) * PT / s / 2
        xs, ys = [], []
        for q in c['pts']:                      # Hülle aus Punkten und Griffen: schneller Ausschluss
            x, y = q['x'], q['y']
            xs += (x, x + (q.get('ix') or 0), x + (q.get('ox') or 0))
            ys += (y, y + (q.get('iy') or 0), y + (q.get('oy') or 0))
        if l['x'] < min(xs) - tol or l['x'] > max(xs) + tol or l['y'] < min(ys) - tol or l['y'] > max(ys) + tol:
            return
        live = (c.get('gen') and it.get('vprof') == c['gen'] and it.get('mirrorLive') is not False
                and child_by_id(it, c['gen']))
        (gens if live else lst).append((it, c, l))

    if sc and sc['ch'].get('t') == 'path' and not sc['item'].get('hidden'):
        put(sc['item'], sc['ch'])
    for o in reversed(state.page()['objs']):
        if o.get('type') == 'item' and not o.get('hidden'):
            for c in reversed(o['ch']):
                if not sc or c is not sc['ch']:
                    put(o, c)

    def anchor(h, tol):                         # nächster Ankerpunkt in Reichweite oder -1
        bi, bd = -1, tol * px / isc(h[0])
        for i, q in enumerate(h[1]['pts']):
            d = math.hypot(q['x'] - h[2]['x'], q['y'] - h[2]['y'])
            if d <= bd:
                bi, bd = i, d
        return bi

    def line(h):
        nr, s = G.nearest(h[1], h[2]), isc(h[0])
        return nr if nr['seg'] >= 0 and nr['dist'] <= 6 * px / s + (h[1].get('width') or 0.5) * PT / s / 2 else None

    if delete:
        for h in lst:
            ai = anchor(h, 7)
            if ai >= 0:
                return {'kind': 'remove', 'item': h[0], 'ch': h[1], 'i': ai}
    for h in lst:
        nr = line(h)
        if not nr:
            continue
        best = {'kind': 'line', 'item': h[0], 'ch': h[1]}
        if delete:
            return best
        i, pts = anchor(h, 6), h[1]['pts']
        if i < 0:
            for j in (nr['seg'], (nr['seg'] + 1) % len(pts)):
                if math.hypot(pts[j]['x'] - nr['x'], pts[j]['y'] - nr['y']) < px / isc(h[0]):
                    i = j
        if i >= 0:
            best.update(kind='anchor', i=i)
        else:
            best.update(kind='add', seg=nr['seg'], t=nr['t'], x=nr['x'], y=nr['y'])
        return best
    for h in gens:
        if line(h):
            return {'kind': 'gen', 'item': h[0], 'ch': child_by_id(h[0], h[1]['gen'])}
    return None


def delete_segment(it: dict, c: dict, seg: int) -> None:
    """Segment entfernen: geschlossene Linie wird dort geöffnet, offene in zwei Linien geteilt (deleteSegment)."""
    if c.get('closed'):
        c['pts'] = c['pts'][seg + 1:] + c['pts'][:seg + 1]
        c['closed'] = False
        return
    a, b = c['pts'][:seg + 1], c['pts'][seg + 1:]
    c['pts'] = a
    if len(b) >= 2:
        np_ = clone(c)
        np_['id'] = uid()
        np_['pts'] = b
        it['ch'].insert(it['ch'].index(c) + 1, np_)


def split_at(it: dict, c: dict, i: int) -> None:
    """Linie am Ankerpunkt i auftrennen (splitAt): geschlossen -> offen ab i, offen -> zwei Linien."""
    n = len(c['pts'])
    if not 0 <= i < n:
        return
    dup = clone(c['pts'][i])
    if c.get('closed'):
        c['pts'] = c['pts'][i:] + c['pts'][:i]
        dup['ix'] = dup['iy'] = 0
        c['pts'][0]['ix'] = c['pts'][0]['iy'] = 0
        dup['ox'] = dup['oy'] = 0
        c['pts'].append(dup)
        c['closed'] = False
        return
    if i <= 0 or i >= n - 1:
        return
    np_ = clone(c)
    np_['id'] = uid()
    np_['pts'] = [dup] + clone(c['pts'][i + 1:])
    np_['pts'][0]['ix'] = np_['pts'][0]['iy'] = 0
    c['pts'] = c['pts'][:i + 1]
    c['pts'][i]['ox'] = c['pts'][i]['oy'] = 0
    it['ch'].insert(it['ch'].index(c) + 1, np_)


# ---------- Radieren / Schneiden ----------
ERASE_NONE = N_('Im Rahmen liegt keine Linie.')
ERASE_MIRROR_OFF = N_('Automatische Spiegelung für diesen Fund ausgeschaltet, damit die radierte Gegenseite erhalten bleibt.')
SPLIT_MSG = N_('Linie geteilt.')


def split_by_removed(c: dict, removed: list) -> list:
    """removed[i]: Segment i entfernen; liefert die verbleibenden Linienstücke (splitByRemoved). Das erste Stück
    behält die ID, clipX entfällt."""
    n = len(c['pts'])
    seg_n = n if c.get('closed') else n - 1
    if not any(removed):
        return [c]
    if all(removed):
        return []
    if c.get('closed'):
        s0 = (removed.index(True) + 1) % seg_n
        order = [(s0 + i) % seg_n for i in range(seg_n)]
    else:
        order = list(range(seg_n))
    runs, cur = [], None
    for si in order:
        if removed[si]:
            cur = None
            continue
        if cur is None:
            cur = [clone(c['pts'][si])]
            runs.append(cur)
        cur.append(clone(c['pts'][(si + 1) % n]))
    out = []
    for k, r in enumerate(runs):
        r[0]['ix'] = r[0]['iy'] = 0
        r[-1]['ox'] = r[-1]['oy'] = 0
        np_ = clone(c)
        np_['pts'] = r
        np_['closed'] = False
        if k:
            np_['id'] = uid()
        np_.pop('clipX', None)
        out.append(np_)
    return out


def erase_rect(state: AppState, m: dict) -> tuple:
    """Radieren: alle Linienstücke im Rahmen m (Seiten-mm) entfernen (eraseRect). Linien werden an den Rahmenkanten
    geteilt (Bisektion auf der Bézierkurve). Kein Commit. Liefert (Anzahl getroffener Linien, Meldung oder None)."""
    touched = 0
    mirror_off = []
    for it in state.page()['objs']:
        if it.get('type') != 'item' or it.get('hidden'):
            continue
        s = isc(it)
        r = {'x0': (m['x0'] - it['x']) / s, 'y0': (m['y0'] - it['y']) / s, 'x1': (m['x1'] - it['x']) / s, 'y1': (m['y1'] - it['y']) / s}

        def in_r(q, r=r):
            return r['x0'] <= q['x'] <= r['x1'] and r['y0'] <= q['y'] <= r['y1']
        out = []
        for c in it['ch']:
            if c.get('t') != 'path' or c.get('hidden') or len(c['pts']) < 2:
                out.append(c)
                continue
            bb = child_bbox(c)
            if bb['x1'] < r['x0'] or bb['x0'] > r['x1'] or bb['y1'] < r['y0'] or bb['y0'] > r['y1']:
                out.append(c)
                continue
            w = clone(c)
            i = guard = 0
            while i < (len(w['pts']) if w.get('closed') else len(w['pts']) - 1) and guard < 400:     # an den Rahmenkanten teilen
                sg = G.segments(w)[i]
                _fl = [G.bez(sg, k / 16) for k in range(17)]
                ln = sum(math.hypot(_fl[k + 1]['x'] - _fl[k]['x'], _fl[k + 1]['y'] - _fl[k]['y']) for k in range(16))
                N = min(4000, max(48, math.ceil(ln / max(1e-3, 0.25 * min(r['x1'] - r['x0'], r['y1'] - r['y0'])))))
                prev = in_r(G.bez(sg, 0))
                cut = None
                for k in range(1, N + 1):
                    tk = k / N
                    cur = in_r(G.bez(sg, tk))
                    if cur != prev:
                        lo, hi = (k - 1) / N, tk
                        for _ in range(14):
                            md = (lo + hi) / 2
                            if in_r(G.bez(sg, md)) == prev:
                                lo = md
                            else:
                                hi = md
                        cc = (lo + hi) / 2
                        if 1e-4 < cc < 1 - 1e-4:
                            cut = cc
                            break
                        # Schnitt zu nah am Ankerpunkt: verwerfen und weitersuchen statt abzubrechen
                    prev = cur
                if cut is not None:
                    G.insert_point(w, i, cut)
                i += 1
                guard += 1
            removed = [in_r(G.bez(sg, 0.5)) for sg in G.segments(w)]
            if not any(removed):
                out.append(c)
                continue
            touched += 1
            if c.get('gen') and it.get('mirrorLive') is not False and it.get('vprof'):
                mirror_off.append(it)
            out.extend(split_by_removed(w, removed))
        it['ch'] = out
    for it in mirror_off:
        it['mirrorLive'] = False
    return touched, (I18N.t(ERASE_MIRROR_OFF) if mirror_off else None)


def erase_click(state: AppState, p: dict, px: float, alt: bool = False) -> str | None:
    """Klick mit dem Radierer: Linie unter dem Zeiger dort teilen (Schere; nahe einem Ankerpunkt an diesem), Alt =
    Segment entfernen. Kein Commit. Liefert None ohne Treffer, '' nach Alt+Klick, sonst die Meldung."""
    hit = None
    for o in reversed(state.page()['objs']):
        if o.get('type') == 'item' and not o.get('hidden'):
            c = hit_child(state, o, p, px)
            if c and c.get('t') == 'path':
                hit = (o, c)
                break
    if not hit:
        return None
    it, c = hit
    nr = G.nearest(c, to_local(it, p))
    if nr['seg'] < 0:
        return None
    if alt:
        delete_segment(it, c, nr['seg'])
        return ''
    tt = nr['t'] - math.floor(nr['t'])
    a0 = c['pts'][nr['seg']]
    b0 = c['pts'][(nr['seg'] + 1) % len(c['pts'])]
    chord = math.hypot(b0['x'] - a0['x'], b0['y'] - a0['y']) or 1.0
    d_a = math.hypot(nr['x'] - a0['x'], nr['y'] - a0['y'])
    d_b = math.hypot(nr['x'] - b0['x'], nr['y'] - b0['y'])
    if d_a < 0.02 * chord or d_b < 0.02 * chord:          # nahe am Ankerpunkt: dort teilen (Abstand statt t-Wert)
        idx = nr['seg'] if d_a <= d_b else (nr['seg'] + 1) % len(c['pts'])
        if not c.get('closed') and idx in (0, len(c['pts']) - 1):
            return None                                 # am offenen Linienende gibt es nichts zu teilen
    else:
        idx = G.insert_point(c, nr['seg'], tt)
    split_at(it, c, idx)
    return I18N.t(SPLIT_MSG)


def continue_path(state: AppState, it: dict, c: dict, at_start: bool) -> str:
    """Offene Linie mit dem Zeichenstift weiterzeichnen (continuePath). Liefert die Meldung (Toast)."""
    if at_start:
        G.reverse(c)
    state.pen = {'item': it['id'], 'path': c['id'], 't': 0, 'lp': None}
    state.sel = {'ids': [it['id']], 'child': None, 'anchors': [], 'seg': None}
    if state.tool != 'pen':
        state.tool = 'pen'
        state.calib = None
    return I18N.t(CONTINUE_MSG)


# ---------- Befehle ----------
def delete_selection(state: AppState) -> None:
    """Entf: gewähltes Segment / gewählte Ankerpunkte (Direktauswahl), gewähltes Teil oder gewählte Objekte löschen. Commit."""
    sc = state.sel_child()
    if (sc and state.tool == 'direct' and sc['ch'].get('t') == 'path' and state.sel.get('seg') is not None
            and not state.sel['anchors']):
        if 0 <= state.sel['seg'] < len(G.segments(sc['ch'])):
            delete_segment(sc['item'], sc['ch'], state.sel['seg'])
        state.sel['seg'] = None
    elif sc and (state.tool == 'direct' or state.tool in PT_TOOLS) and sc['ch'].get('t') == 'path' and state.sel['anchors']:
        for i in sorted(state.sel['anchors'], reverse=True):
            if 0 <= i < len(sc['ch']['pts']):
                remove_anchor(sc['ch'], i)
        state.sel['anchors'] = []
    elif sc:
        sc['item']['ch'].remove(sc['ch'])
        state.sel['child'] = None
    else:
        pg = state.page()
        pg['objs'] = [o for o in pg['objs'] if o['id'] not in state.sel['ids']]
        state.sel['ids'] = []
    state.commit()


def re_id(o: dict) -> dict:
    o['id'] = uid()
    if o.get('ch'):
        mp = {}
        for c in o['ch']:
            ni = uid()
            mp[c['id']] = ni
            c['id'] = ni
        for c in o['ch']:          # Verweise der Spiegelung mitnehmen (wie reId im JS)
            if c.get('gen') and c['gen'] in mp:
                c['gen'] = mp[c['gen']]
        if o.get('vprof'):
            o['vprof'] = mp.get(o['vprof'], o['vprof'])
        if o.get('vparts'):
            o['vparts'] = [mp.get(i, i) for i in o['vparts']]
    return o


def copy_selection(state: AppState) -> None:
    sc = state.sel_child()
    state.clip = {'child': clone(sc['ch'])} if sc else {'objs': clone(state.sel_objs())}


def paste_clipboard(state: AppState, off: float = 4) -> str | None:
    """Einfügen (Objekte um off mm versetzt). Liefert ggf. Hinweistext. Commit."""
    if not state.clip:
        return None
    if state.clip.get('child'):
        it = state.sel_item()
        if not it:
            return I18N.t('Zum Einfügen einen Fund auswählen.')
        c = re_id(clone(state.clip['child']))
        it['ch'].append(c)
        state.sel['child'] = {'item': it['id'], 'id': c['id']}
    else:
        ids = []
        for o in clone(state.clip['objs']):
            re_id(o)
            o['x'] += off
            o['y'] += off
            state.page()['objs'].append(o)
            ids.append(o['id'])
        state.sel = {'ids': ids, 'child': None, 'anchors': [], 'seg': None}
    state.commit()
    return None


def duplicate(state: AppState) -> str | None:
    copy_selection(state)
    return paste_clipboard(state, 4)


def cut(state: AppState) -> None:
    copy_selection(state)
    delete_selection(state)


def order(state: AppState, front: bool) -> None:
    """Nach vorne / nach hinten (Teil im Fund oder Objekte auf der Tafel). Commit."""
    sc = state.sel_child()
    arr = sc['item']['ch'] if sc else state.page()['objs']
    pick = [sc['ch']] if sc else state.sel_objs()
    for x in pick:
        arr.remove(x)
        if front:
            arr.append(x)
        else:
            arr.insert(0, x)
    state.commit()


def select_all(state: AppState) -> None:
    state.sel = {'ids': [o['id'] for o in state.page()['objs']], 'child': None, 'anchors': [], 'seg': None}
    if state.tool not in XF_TOOLS:
        set_tool(state, 'select')


def set_tool(state: AppState, t: str) -> None:
    """Werkzeug wechseln (offener Zeichenstift-Pfad wird abgeschlossen, Kalibrieren abgebrochen)."""
    if state.pen and t != 'pen':
        finish_pen(state)
    state.tool = t
    state.calib = None
    state.measure = None
    state.msnap = None
    if t in XF_TOOLS:                           # gewähltes Bild/Linie bleibt gewählt
        state.sel['anchors'] = []
        state.sel['seg'] = None
        sc = state.sel_child()
        if sc and sc['ch'].get('gen'):
            state.sel['child'] = None
    elif t in PT_TOOLS:                         # gewählte Linie bleibt gewählt
        state.sel['anchors'] = []
        state.sel['seg'] = None
        sc = state.sel_child()
        if sc and sc['ch'].get('t') != 'path':
            state.sel['child'] = None
    elif t not in ('direct', 'select'):
        state.sel['child'] = None
        state.sel['anchors'] = []
        state.sel['seg'] = None


def new_item(state: AppState) -> str:
    """Neuer Fund: Auswahl leeren. Liefert Hinweistext."""
    if state.pen:
        finish_pen(state)
    state.sel = empty_sel()
    return I18N.t('Die nächste Linie beginnt einen neuen Fund.')


def pen_back(state: AppState) -> None:
    """Letzten Zeichenstift-Punkt entfernen (⌫ während des Zeichnens)."""
    if not state.pen:
        return
    it = state.obj_by_id(state.pen['item'])
    path = child_by_id(it, state.pen['path']) if it else None
    if path and path['pts']:
        path['pts'].pop()
    if not path or not path['pts']:
        if it and path:
            it['ch'].remove(path)
        state.pen = None
        state.cleanup()


PEN_VESSEL_HINT = N_('Neue Linie im Gefäß: Soll sie mitgespiegelt werden, rechts „Gehört zum Gefäßprofil“ anhaken.')


def finish_pen(state: AppState) -> str | None:
    """Zeichenstift-Pfad abschließen, Fund auswählen, Commit. Liefert den Hinweis (finishPen), wenn eine neue Linie in
    ein Gefäß mit Achse gezeichnet wurde, sonst None."""
    if not state.pen:
        return None
    it = state.obj_by_id(state.pen['item'])
    pid = state.pen.get('path')
    state.pen = None
    if it:
        state.sel = {'ids': [it['id']], 'child': None, 'anchors': [], 'seg': None}
    state.commit()
    if it and it.get('vprof') and pid != it.get('vprof'):
        np2 = child_by_id(it, pid)
        if np2 and not np2.get('gen'):
            state.pending_toast = I18N.t(PEN_VESSEL_HINT)
            return state.pending_toast
    return None


def toggle_vorlagen(state: AppState) -> str:
    state.show_vorlagen = not state.show_vorlagen
    return I18N.t('Vorzeichnungen sichtbar') if state.show_vorlagen else I18N.t('Vorzeichnungen ausgeblendet')


# ---------- Tafeln ----------
def _max_number(state: AppState) -> int:
    return max(int(num(p.get('number'), 0) or 0) for p in state.doc['pages'])


def add_page(state: AppState) -> dict:
    """Neue Tafel (Nummer max+1, übernimmt Bezeichnung und Maßstab der aktuellen), wird aktiv. Commit."""
    cur = state.page()
    np_ = new_page(_max_number(state) + 1, plate_lang(state))
    np_['title'] = cur['title']
    np_['scale'] = cur['scale']
    np_['sectors'][0]['heading'] = cur['title']
    state.doc['pages'].append(np_)
    state.pi = len(state.doc['pages']) - 1
    state.sel = empty_sel()
    state.commit()
    return np_


def duplicate_page(state: AppState) -> dict:
    """Aktuelle Tafel duplizieren (neue IDs), Kopie hinter der aktuellen einfügen und aktivieren. Commit."""
    pg = state.page()
    c = clone(pg)
    c['id'] = uid()
    c['number'] = _max_number(state) + 1
    for o in c['objs']:
        re_id(o)
    for s in c['sectors']:
        s['id'] = uid()
    state.doc['pages'].insert(state.pi + 1, c)
    state.pi += 1
    state.sel = empty_sel()
    state.commit()
    return c


def delete_page(state: AppState) -> str | None:
    """Aktuelle Tafel löschen (Rückfrage macht der Aufrufer). Fehlermeldung bei letzter Tafel, sonst None. Commit."""
    if len(state.doc['pages']) < 2:
        return I18N.t('Die letzte Tafel kann nicht gelöscht werden.')
    state.doc['pages'].pop(state.pi)
    state.pi = max(0, state.pi - 1)
    state.sel = empty_sel()
    state.commit()
    return None


def switch_page(state: AppState, i: int) -> None:
    """Tafel i aktivieren (kein Verlaufseintrag). notify('restore')."""
    if state.pen:
        finish_pen(state)
    state.pi = max(0, min(i, len(state.doc['pages']) - 1))
    state.sel = empty_sel()
    check_boundaries(state)
    state.notify('restore')


# ---------- Füllen ----------
def _poly_area(poly: list) -> float:
    a = 0.0
    n = len(poly)
    for q in range(n):
        u, v = poly[q], poly[(q + 1) % n]
        a += u['x'] * v['y'] - v['x'] * u['y']
    return abs(a) / 2


def flood_setup(item: dict) -> dict | None:
    """Rasterparameter für die Flutfüllung eines Fundes:
    {'x0','y0' (lokale mm der Rasterecke), 'res' (px je lokalem mm), 'W','H' (px), 's' (Fundmaßstab)} oder None.
    Wandraster: Transform (res,0,0,res,-x0*res,-y0*res); jeden Pfad mit stroke != 'none' mit Breite
    max(width*PT/s, 2.2/res) lokal-mm, runden Enden/Ecken, schwarz zeichnen; Wand = Alpha > 60."""
    s = isc(item)
    b = item_bbox_local(item, True)
    if not b:
        return None
    pad = 2 / s
    x0 = b['x0'] - pad
    y0 = b['y0'] - pad
    w = b['x1'] - b['x0'] + 2 * pad
    hh = b['y1'] - b['y0'] + 2 * pad
    res = min(40 * s, 2600 / max(w, hh))
    return {'x0': x0, 'y0': y0, 'res': res, 'W': math.ceil(w * res), 'H': math.ceil(hh * res), 's': s}


def flood_wall_paths(item: dict, setup: dict) -> list:
    """[(path_child, linienbreite_lokal_mm)] für das Wandraster."""
    out = []
    for c in item['ch']:
        if c.get('t') != 'path' or not c.get('stroke') or c['stroke'] == 'none':
            continue
        out.append((c, max((c.get('width') or 0.5) * PT / setup['s'], 2.2 / setup['res'])))
    return out


def flood_finish(item: dict, setup: dict, wall, p: dict, color: str) -> dict | None:
    """Aus Wandraster (numpy uint8 (H, W), 1 = Linie) und Klickpunkt p (Seiten-mm) die Füllfläche bauen:
    {'path': neuer Pfad, 'index': Einfügeposition in item['ch'], 'area': Fläche in Tafel-mm²} oder None."""
    import numpy as np
    x0, y0, res, s = setup['x0'], setup['y0'], setup['res'], setup['s']
    l = to_local(item, p)
    mask = G.flood(wall, math.floor((l['x'] - x0) * res), math.floor((l['y'] - y0) * res))
    if mask is None:
        return None
    n = int(np.count_nonzero(mask))
    mask = G.dilate(G.dilate(mask))
    poly = G.rdp(G.trace(mask), 0.7)
    if len(poly) < 3:
        return None
    path = {'id': uid(), 't': 'path', 'closed': True, 'stroke': 'none', 'width': 0, 'fill': color, 'dash': 'solid',
            'pts': [G.pt(x0 + q['x'] / res, y0 + q['y'] / res) for q in poly]}
    idx = 0
    for k, c in enumerate(item['ch']):
        if c.get('t') == 'img' or (c.get('stroke') == 'none' and c.get('fill') != 'none'):
            idx = k + 1
    return {'path': path, 'index': idx, 'area': n / res / res * s * s}


FILL_FAIL = N_('Hier ist keine geschlossene Fläche. Lücken in der Umrisslinie schließen (Direktauswahl) und noch einmal klicken.')


def fill_at(state: AppState, p: dict, region_fn: Callable[[dict, dict, str], dict | None]) -> str | None:
    """Füll-Werkzeug bei p (Seiten-mm). region_fn(item, p, color) -> flood_finish-Ergebnis oder None
    (render.flood_region). Commit bei Erfolg; liefert sonst die Fehlermeldung."""
    color = state.style['fill'] if state.style['fill'] != 'none' else '#1a1a1a'
    objs = state.page()['objs']
    best = None
    for o in reversed(objs):
        if o.get('type') != 'item':
            continue
        l = to_local(o, p)
        for c in o['ch']:
            if c.get('t') != 'path' or not c.get('closed'):
                continue
            poly = G.flatten(c)
            if not G.point_in_poly(l, poly):
                continue
            area = _poly_area(poly) * isc(o) * isc(o)
            if not best or area < best['area']:
                best = {'c': c, 'area': area}
    si = state.sel_item()
    cand = [si] if si else []
    for o in reversed(objs):
        if o.get('type') == 'item' and o not in cand:
            cand.append(o)
    for it in cand:
        b2 = item_bbox(it, True)
        if p['x'] < b2['x0'] or p['x'] > b2['x1'] or p['y'] < b2['y0'] or p['y'] > b2['y1']:
            continue
        reg = region_fn(it, p, color)
        if reg and (not best or reg['area'] < best['area'] * 0.8):
            it['ch'].insert(reg['index'], reg['path'])
            state.sel = {'ids': [it['id']], 'child': None, 'anchors': [], 'seg': None}
            state.commit()
            return None
        if reg or best:
            break
    if best:
        best['c']['fill'] = color
        state.commit()
        return None
    return I18N.t(FILL_FAIL)


# ---------- Bildimport (Platzierung) ----------
def place_image(state: AppState, asset_id: str, px_w: int, px_h: int, name: str, role: str,
                dpi: float | None = None, asked_dpi: float | None = None, center: dict | None = None, n: int = 0) -> dict:
    """Bild als neuen Fund auf die aktuelle Tafel setzen (wie importFiles). dpi = Datei-Auflösung (zählt ab 150),
    asked_dpi = vom Nutzer erfragte dpi (nur Vorzeichnung ohne dpi; Std. 300). center = Seitenpunkt (Ansichtsmitte),
    n = laufende Nummer (versetzt um n*5 mm). Kein Commit (danach finish_import).
    Liefert {'item', 'known', 'w_real', 'h_real', 'message'}."""
    pg = state.page()
    s = parse_scale(pg['scale'])
    known = bool(dpi and dpi >= 150)
    if known:
        w_real = px_w / dpi * 25.4
    elif role == 'vorlage':
        d = asked_dpi if asked_dpi and asked_dpi > 0 else 300
        w_real = px_w / d * 25.4
        known = True
    else:
        w_real = 55 / s
    h_real = w_real * px_h / px_w
    c = center or {'x': PAGE['w'] / 2, 'y': PAGE['h'] / 2}
    c = {'x': max(FRAME['x'] + 5, min(FRAME['x'] + FRAME['w'] - 5, c['x'])) + n * 5,
         'y': max(FRAME['y'] + 5, min(FRAME['y'] + FRAME['h'] - 5, c['y'])) + n * 5}
    item = {'id': uid(), 'type': 'item', 'x': c['x'] - w_real * s / 2, 'y': c['y'] - h_real * s / 2, 'scale': pg['scale'], 'no': '',
            'showScale': 'auto', 'approx': (not known) and role == 'foto',
            'ch': [{'id': uid(), 't': 'img', 'asset': asset_id, 'x': 0, 'y': 0, 'w': w_real, 'h': h_real, 'rot': 0, 'opacity': 1, 'role': role, 'name': name}]}
    m = re.search(r'dm\s*(\d+(?:[.,]\d+)?)', name or '', re.I)
    if m:
        item['dia'] = num(m.group(1), None)
    pg['objs'].append(item)
    if not known:
        msg = I18N.t('Foto ohne Maßangabe: bitte rechts „Kalibrieren“ nutzen, damit der Maßstab stimmt.')
    else:
        msg = I18N.t('„{name}“ importiert – Originalgröße {w} × {h} mm, dargestellt M. {s}',
                     {'name': name, 'w': de(w_real, 0), 'h': de(h_real, 0), 's': pg['scale']})
    return {'item': item, 'known': known, 'w_real': w_real, 'h_real': h_real, 'message': msg}


def place_image_in_item(state: AppState, item: dict, asset_id: str, px_w: int, px_h: int, name: str, role: str,
                        dpi: float | None = None, asked_dpi: float | None = None, k: int = 0) -> dict:
    """Bild als Teil eines vorhandenen Fundes einsetzen (importFiles mit Ziel): Originalgröße aus dpi (ab 150), sonst aus
    asked_dpi (Std. 300); mittig auf dem Inhalt des Fundes (+k*4 mm). Wählt das Bild. Kein Commit. Liefert das Bild."""
    if dpi and dpi >= 150:
        w = px_w / dpi * 25.4
    else:
        d = asked_dpi if asked_dpi and asked_dpi > 0 else 300
        w = px_w / d * 25.4
    h = w * px_h / px_w
    bl = item_bbox_local(item, True) or {'x0': 0, 'y0': 0, 'x1': 0, 'y1': 0}
    img = {'id': uid(), 't': 'img', 'asset': asset_id, 'x': (bl['x0'] + bl['x1']) / 2 - w / 2 + k * 4,
           'y': (bl['y0'] + bl['y1']) / 2 - h / 2 + k * 4, 'w': w, 'h': h, 'rot': 0, 'opacity': 1, 'role': role, 'name': name}
    item['ch'].append(img)
    state.sel = {'ids': [item['id']], 'child': {'item': item['id'], 'id': img['id']}, 'anchors': [], 'seg': None}
    return img


IMPORT_INTO_DONE = N_('In Fund {no} eingefügt – mit der Direktauswahl verschieben; die Mitte rastet an der Gefäßachse ein.')


def finish_import_into(state: AppState, item: dict) -> str:
    """Nach dem Einfügen in einen Fund: Direktauswahl, Vorlagen sichtbar, Commit. Liefert die Meldung."""
    set_tool(state, 'direct')
    state.show_vorlagen = True
    state.commit()
    return I18N.t(IMPORT_INTO_DONE, {'no': item.get('no') or I18N.t('(ohne Nr.)')})


def finish_import(state: AppState, last_id: str | None, role: str) -> None:
    """Nach dem Import: letzten Fund wählen; Vorzeichnung -> Vorlagen sichtbar + Zeichenstift, sonst Auswahl. Commit."""
    if not last_id:
        return
    state.sel = {'ids': [last_id], 'child': None, 'anchors': [], 'seg': None}
    if role == 'vorlage':
        state.show_vorlagen = True
        set_tool(state, 'pen')
    else:
        set_tool(state, 'select')
    state.commit()


# ---------- DXF-Austausch (CAD) ----------
def page_path(it: dict, c: dict) -> dict:
    """Pfad in Papierkoordinaten (mm auf der Tafel) – pagePath im JS."""
    w = clone(c)
    G.map_path(w, lambda x, y: to_page(it, {'x': x, 'y': y}))
    return w


def dxf_export_data(state: AppState) -> dict:
    """Daten für dxf.build wie exportDxf im JS: gewählte Funde in Originalgröße (1 Einheit = 1 mm am Original, Lage
    zueinander wie auf der Tafel, Ebene „Fund <Nr.>“), sonst die ganze Tafel im Papiermaß (Rahmen, Funde,
    Beschriftung, Texte). Liefert {'data', 'real', 'skipped_img', 'empty'}."""
    pg = state.page()
    so = [o for o in state.sel_objs() if o.get('type') == 'item']
    real = len(so) > 0
    paths, texts = [], []
    skipped = 0

    def add_path(c, pts, layer):
        paths.append({'pts': pts, 'closed': bool(c.get('closed')), 'layer': layer,
                      'dashed': c.get('dash') in ('dashed', 'dotted'), 'width_pt': c.get('width') or 0.5})
    if real:
        for it in so:
            sc = isc(it)
            ox, oy = it['x'] / sc, it['y'] / sc
            layer = 'Fund ' + _js_string(it.get('no') or it.get('id'))
            for c in it['ch']:
                if c.get('hidden'):
                    continue
                if c.get('t') == 'img':
                    skipped += 1
                    continue
                if c.get('t') != 'path' or len(c.get('pts') or []) < 2:
                    continue
                add_path(c, [{'x': q['x'] + ox, 'y': q['y'] + oy, 'ix': q.get('ix'), 'iy': q.get('iy'), 'ox': q.get('ox'),
                              'oy': q.get('oy')} for q in c['pts']], layer)
    else:
        st = ST(state)
        F = FRAME
        for sg in boundary_segs(state, pg):
            add_path({'closed': False}, [G.pt(sg[0], sg[1]), G.pt(sg[2], sg[3])], 'Rahmen')
        for o in pg['objs']:
            if o.get('hidden'):
                continue
            if o.get('type') == 'text':
                texts.append({'x': o['x'], 'y': o['y'], 'text': _js_string(o.get('text') or ''), 'size_mm': (o.get('size') or 7) * PT,
                              'rot_deg': o.get('rot') or 0, 'layer': 'Text'})
                continue
            layer = 'Fund ' + _js_string(o.get('no') or o.get('id'))
            for c in o.get('ch') or []:
                if c.get('hidden'):
                    continue
                if c.get('t') == 'img':
                    skipped += 1
                    continue
                if c.get('t') != 'path' or len(c.get('pts') or []) < 2:
                    continue
                add_path(c, page_path(o, c)['pts'], layer)
            lt = label_text(state, o)
            if lt:
                lp = label_pos(o, state)
                texts.append({'x': lp['x'], 'y': lp['y'], 'text': lt, 'size_mm': st['labelSize'] * PT, 'rot_deg': 0, 'layer': 'Beschriftung'})
        cap = caption_text(pg)
        if cap:
            texts.append({'x': F['x'], 'y': F['y'] + F['h'] + 6.6, 'text': cap.replace('\n', ' '), 'size_mm': st['capSize'] * PT,
                          'rot_deg': 0, 'layer': 'Beschriftung'})
    return {'data': {'units': 'mm', 'paths': paths, 'texts': texts}, 'real': real, 'skipped_img': skipped,
            'empty': not paths and not texts}


def dxf_export_name(state: AppState, real: bool) -> str:
    """Vorgeschlagener Dateiname: <Funde|Tafel>_<n>.dxf (übersetzt wie im Browser)."""
    return (I18N.t('Funde') if real else I18N.t('Tafel')) + '_' + _js_string(state.page().get('number')) + '.dxf'


def dxf_export_message(name: str, real: bool, skipped_img: int) -> str:
    msg = (I18N.t('DXF exportiert (ausgewählte Funde in Originalgröße): {name}', {'name': name}) if real
           else I18N.t('DXF exportiert (Tafel im Papiermaß): {name}', {'name': name}))
    return msg + (' ' + I18N.t('Bilder sind im DXF nicht enthalten.') if skipped_img else '')


def dxf_place(state: AppState, res: dict, name: str, center: dict) -> dict | None:
    """Gelesene DXF-Zeichnung (dxf.parse) als neuen Fund im Maßstab der Tafel um center (Seitenpunkt) anlegen, Texte als
    Textobjekte; Auswahl, Werkzeug „Auswahl“, Commit (importDxf). Liefert {'item', 'message'} oder None ohne Inhalt."""
    if not res.get('paths') and not res.get('texts'):
        return None
    pg = state.page()
    sc = pg['scale']
    s = parse_scale(sc)
    bb = None
    for p in res['paths']:
        bb = G.union_bbox(bb, G.poly_bbox(G.flatten({'pts': p['pts'], 'closed': p.get('closed')}, 8)))
    for q in res['texts']:
        bb = G.union_bbox(bb, {'x0': q['x'], 'y0': q['y'], 'x1': q['x'], 'y1': q['y']})
    it = {'id': uid(), 'type': 'item', 'x': center['x'] - ((bb['x0'] + bb['x1']) / 2) * s,
          'y': center['y'] - ((bb['y0'] + bb['y1']) / 2) * s, 'scale': sc, 'no': '', 'showScale': 'auto', 'ch': []}
    for p in res['paths']:
        np_ = new_path(state, [{'x': q['x'], 'y': q['y'], 'ix': q.get('ix') or 0, 'iy': q.get('iy') or 0, 'ox': q.get('ox') or 0,
                                'oy': q.get('oy') or 0} for q in p['pts']], p.get('closed'))
        np_['fill'] = 'none'
        if p.get('layer'):
            np_['layer'] = p['layer']
        it['ch'].append(np_)
    pg['objs'].append(it)
    for q in res['texts']:
        pg['objs'].append({'id': uid(), 'type': 'text', 'x': it['x'] + q['x'] * s, 'y': it['y'] + q['y'] * s, 'text': q['text'],
                           'size': max(2, G.js_round(q['size_mm'] * s / PT * 10) / 10), 'rot': q.get('rot_deg') or 0,
                           'bold': False, 'italic': False, 'align': 'start', 'font': None})
    state.sel = {'ids': [it['id']], 'child': None, 'anchors': [], 'seg': None}
    set_tool(state, 'select')
    state.commit()
    msg = I18N.t('„{name}“: {n} Linien und {k} Texte importiert (Originalmaß, dargestellt M. {s}).',
                 {'name': name, 'n': len(res['paths']), 'k': len(res['texts']), 's': sc})
    if res.get('skipped'):
        cnt: dict = {}
        for k in res['skipped']:
            cnt[k] = cnt.get(k, 0) + 1
        msg += ' ' + I18N.t('Übersprungen: {list}', {'list': ', '.join(k + (' ×' + str(v) if v > 1 else '') for k, v in cnt.items())})
    return {'item': it, 'message': msg}


def dxf_decode(data: bytes) -> str:
    """DXF-Bytes wie im Browser lesen: UTF-8 (BOM entfernt, Fehler -> U+FFFD), bei $DWGCODEPAGE ANSI_1252 oder
    Ersatzzeichen als Windows-1252 (nicht belegte Bytes wie im WHATWG-Decoder als Steuerzeichen)."""
    text = data.decode('utf-8', errors='replace')
    if text.startswith('\ufeff'):
        text = text[1:]
    ver = re.search(r'\$ACADVER\s*\r?\n\s*1\s*\r?\n\s*(AC\d{4})', text[:4000])          # ab AC1021 (R2007) ist DXF immer UTF-8
    if '\ufffd' in text or (re.search(r'\$DWGCODEPAGE[\s\S]{0,40}ANSI_1252', text[:4000]) and not (ver and ver.group(1) >= 'AC1021')):
        if data.startswith(b'\xef\xbb\xbf'):
            data = data[3:]
        text = ''.join(data[i:i + 1].decode('cp1252', errors='strict') if data[i] not in (0x81, 0x8D, 0x8F, 0x90, 0x9D) else chr(data[i])
                       for i in range(len(data))) if any(b in data for b in (b'\x81', b'\x8d', b'\x8f', b'\x90', b'\x9d')) \
            else data.decode('cp1252')
    return text


def is_dwg(head: bytes, name: str) -> bool:
    """Binäre DWG-Datei (Kennung AC10dd am Anfang) oder Endung .dwg."""
    return bool(re.match(r'AC10\d\d', head[:16].decode('latin1'))) or name.lower().endswith('.dwg')


# ---------- Projektdateien ----------
def used_assets(state: AppState) -> dict:
    u = {}
    for pg in state.doc['pages']:
        for o in pg['objs']:
            if o.get('type') == 'item':
                for c in o['ch']:
                    if c.get('t') == 'img' and c.get('asset') in state.assets:
                        u[c['asset']] = state.assets[c['asset']].data_url
    return u


def project_dict(state: AppState) -> dict:
    return {'app': 'PotteryDrawer', 'version': 1, 'doc': state.doc, 'assets': used_assets(state)}


def project_json(state: AppState) -> str:
    return json.dumps(project_dict(state), separators=(',', ':'), ensure_ascii=False)


NOT_A_PROJECT = N_('Diese Datei ist kein PotteryDrawer-Projekt.')   # Anzeige mit I18N.t()


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _norm_path(c: dict) -> bool:
    pts = c.get('pts')
    if not isinstance(pts, list) or not all(isinstance(q, dict) and _is_num(q.get('x')) and _is_num(q.get('y')) for q in pts):
        return False
    for q in pts:
        for k in ('ix', 'iy', 'ox', 'oy'):
            if k in q and q[k] is not None and not _is_num(q[k]):
                del q[k]
    if not isinstance(c.get('width'), (int, float)) or isinstance(c.get('width'), bool):
        c['width'] = 0.5
    return True


def _norm_img(c: dict) -> bool:
    if not isinstance(c.get('asset'), str):
        return False
    if not (_is_num(c.get('w')) and _is_num(c.get('h')) and c['w'] > 0 and c['h'] > 0):
        return False
    for k in ('x', 'y', 'rot'):
        if not _is_num(c.get(k)):
            c[k] = 0
    if not _is_num(c.get('opacity')):
        c['opacity'] = 1
    return True


STYLE_ENUMS = {'labelPos': ('below', 'belowright', 'right'), 'radius': ('off', 'above', 'below'),
               'capAlign': ('start', 'middle'), 'capMode': ('standard', 'air', 'bjb', 'kjb'),
               'header': ('tafel', 'running', 'none')}


def _norm_style(st: dict) -> None:
    """Werte von doc.style prüfen: falsche Typen/unbekannte Werte entfernen, damit ST() auf die Vorgaben der Stilvorlage
    zurückfällt (der Browser rechnet mit "8" oder null weiter; hier würden sie jede Anzeige abbrechen)."""
    for k in ('headerSize', 'labelSize', 'capSize', 'radiusSize'):
        if k in st:
            v = num(st[k], None) if st[k] is not None and not isinstance(st[k], (bool, list, dict)) else None
            if v is None:
                del st[k]
            else:
                st[k] = max(3.0, float(v))
    if 'lineWidth' in st:
        v = num(st['lineWidth'], None) if st['lineWidth'] is not None and not isinstance(st['lineWidth'], (bool, list, dict)) else None
        if v is None or v <= 0:
            del st['lineWidth']
        else:
            st['lineWidth'] = float(v)
    if 'preset' in st and (not isinstance(st['preset'], str) or st['preset'] not in STYLES):
        del st['preset']
    for k, allowed in STYLE_ENUMS.items():
        if k in st and (not isinstance(st[k], str) or st[k] not in allowed):
            del st[k]
    for k in ('frame', 'hlines', 'vlines', 'titles', 'scaleBar'):
        if k in st and not isinstance(st[k], bool):
            del st[k]
    for k in ('lang', 'runTitle', 'capFont', 'font', 'ink'):
        if k in st and not isinstance(st[k], str):
            del st[k]


def normalize_doc(doc: dict) -> dict:
    """Dokument prüfen und ergänzen (fehlende Schlüssel aus new_page, ungültige Objekte verwerfen). Ändert doc an Ort
    und Stelle; wirft ValueError(NOT_A_PROJECT), wenn es keine Tafelliste gibt."""
    if not isinstance(doc, dict) or not isinstance(doc.get('pages'), list) or not doc['pages']:
        raise ValueError(NOT_A_PROJECT)
    if not isinstance(doc.get('font'), str) and doc.get('font') is not None:
        doc['font'] = FONTS[0][1]
    if 'style' in doc and not isinstance(doc['style'], dict):
        del doc['style']
    if doc.get('headerAuto') not in (None, 'evenRight'):
        del doc['headerAuto']
    if isinstance(doc.get('style'), dict):
        _norm_style(doc['style'])
    for i, pg in enumerate(doc['pages']):
        if not isinstance(pg, dict):
            raise ValueError(NOT_A_PROJECT)
        d = new_page(i + 1)
        for k in ('id', 'number', 'captionAuto', 'caption', 'showFrame'):
            pg.setdefault(k, d[k])
        n = num(pg['number'], None) if not isinstance(pg['number'], (bool, list, dict)) and pg['number'] is not None else None
        pg['number'] = max(1, int(js_round(n))) if n is not None else i + 1
        for k in ('title', 'scale'):
            if not isinstance(pg.get(k), str):
                pg[k] = d[k]
        if not isinstance(pg.get('caption'), str):
            pg['caption'] = str(pg['caption'] or '')
        secs = pg.get('sectors')
        if not isinstance(secs, list) or not secs or not all(isinstance(x, dict) for x in secs):
            pg['sectors'] = d['sectors']
        for sec in pg['sectors']:
            sec.setdefault('id', uid())
            for k in ('heading', 'title'):
                if not isinstance(sec.get(k), str):
                    sec[k] = '' if sec.get(k) is None else str(sec[k])
            if not _is_num(sec.get('h')):
                sec['h'] = 60
            if 'v' in sec:
                vs = sec['v'] if isinstance(sec['v'], list) else []
                vs = [c for c in vs if isinstance(c, dict) and _is_num(c.get('x'))]
                for c in vs:
                    c.setdefault('id', uid())
                    for k in ('heading', 'title'):
                        if not isinstance(c.get(k), str):
                            c[k] = '' if c.get(k) is None else str(c[k])
                if vs:
                    sec['v'] = vs
                else:
                    del sec['v']
            if 'scale' in sec and not (isinstance(sec['scale'], str) and sec['scale']):
                del sec['scale']
        objs = pg.get('objs')
        if not isinstance(objs, list):
            objs = []
        keep = []
        for o in objs:
            if not isinstance(o, dict) or o.get('type') not in ('item', 'text') or not (_is_num(o.get('x')) and _is_num(o.get('y'))):
                continue
            o.setdefault('id', uid())
            if 'rot' in o and not _is_num(o['rot']):
                del o['rot']
            if o['type'] == 'item':
                if not isinstance(o.get('ch'), list):
                    continue
                ch = []
                for c in o['ch']:
                    if not isinstance(c, dict):
                        continue
                    c.setdefault('id', uid())
                    if c.get('t') == 'path' and not _norm_path(c):
                        continue
                    if c.get('t') == 'img' and not _norm_img(c):
                        continue
                    if c.get('t') not in ('path', 'img'):
                        continue
                    ch.append(c)
                o['ch'] = ch
                o['no'] = '' if o.get('no') is None else str(o['no'])
                if not isinstance(o.get('scale'), str) or not o['scale']:
                    o['scale'] = '1:3'
                if 'dia' in o and o['dia'] is not None:
                    o['dia'] = num(o['dia'], None)
                lb = o.get('label')
                if lb is not None and not (isinstance(lb, dict) and all(_is_num(lb.get(k, 0)) for k in ('dx', 'dy'))):
                    o['label'] = None
            else:
                o['text'] = '' if o.get('text') is None else str(o['text'])
                if not _is_num(o.get('size')):
                    o['size'] = SZ['label']
            keep.append(o)
        pg['objs'] = keep
    return doc


def load_project(state: AppState, data: dict) -> None:
    """Projekt-dict laden ({doc, assets}). Neue Assets als Asset(data_url, 0, 0) – render.ensure_image/imaging füllt
    width/height. Setzt Auswahl/Verlauf zurück, commit() (Verlaufsanfang), danach notify('load').
    Atomar: wirft ValueError(NOT_A_PROJECT) bei ungültigen Daten, der bisherige Zustand bleibt dann unverändert."""
    if not isinstance(data, dict) or not isinstance(data.get('doc'), dict) or not isinstance(data['doc'].get('pages'), list) or not data['doc']['pages']:
        raise ValueError(NOT_A_PROJECT)
    try:
        doc = normalize_doc(copy.deepcopy(data['doc']))
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(NOT_A_PROJECT) from e
    assets = data.get('assets') or {}
    if not isinstance(assets, dict):
        assets = {}
    old = (state.doc, state.pi, state.sel, state.pen, state.free, state.calib, state.history, state.hidx, state.dirty)
    old_style = dict(state.style)
    added = []
    listeners, state.on_change = state.on_change, []
    try:
        for aid, du in assets.items():
            if aid not in state.assets and isinstance(du, str):
                state.assets[aid] = Asset(du, 0, 0)
                added.append(aid)
        state.doc = doc
        st_ = ST(state)
        state.style['width'] = st_['lineWidth']
        state.style['stroke'] = st_['ink']
        state.pi = 0
        state.sel = empty_sel()
        state.pen = None
        state.free = None
        state.calib = None
        state.reset_history()
        state.commit()
    except Exception as e:
        (state.doc, state.pi, state.sel, state.pen, state.free, state.calib, state.history, state.hidx, state.dirty) = old
        state.style = old_style
        for aid in added:
            state.assets.pop(aid, None)
        raise ValueError(NOT_A_PROJECT) from e
    finally:
        state.on_change = listeners
    state.notify('commit')
    state.notify('load')


def new_project(state: AppState) -> None:
    """Neues leeres Projekt (Rückfrage macht der Aufrufer)."""
    state.file_path = None
    load_project(state, {'doc': new_doc(), 'assets': {}})
