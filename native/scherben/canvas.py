"""Zeichenfläche von PotteryDrawer: Anzeige, Ansicht, Treffer, alle Werkzeuge, Zeiger- und Tastaturereignisse.
Port der Abschnitte „Anzeige“ bis „Kalibrieren“ sowie der Tastatursteuerung aus js/app.js."""
from __future__ import annotations

import math
import os
import time
from contextlib import contextmanager

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QInputDialog, QMessageBox, QWidget

from . import geom as G
from . import imaging as I
from . import model as M
from . import render as R
from .i18n import N_, bare, t

DROP_TEXT = N_('Bild hier ablegen')          # deutsche Quelltexte, Anzeige mit t()

STAGE_COLOR = '#8d8a84'
GRIP_COLOR = '#b4532a'
CALIB_COLOR = '#e0331f'
PEN_START_FILL = '#ffd9c7'
MEASURE_COLOR = '#d9480f'
PX_PER_MM_100 = 96 / 25.4            # 100 % = Originalgröße bei 96 dpi
ZOOM_MIN, ZOOM_MAX = 0.4, 120.0
TOAST_MS = 3200
DBL_MS = 350                         # Zeichenstift: zweiter Klick innerhalb dieser Zeit = fertig
CURSORS = {'select': Qt.CursorShape.ArrowCursor, 'direct': Qt.CursorShape.ArrowCursor,
           'move': Qt.CursorShape.SizeAllCursor, 'scale': Qt.CursorShape.SizeFDiagCursor,
           'hand': Qt.CursorShape.OpenHandCursor, 'text': Qt.CursorShape.IBeamCursor}
DRAW_TOOLS = ('pen', 'free', 'line', 'rect', 'ellipse')
ROLE_TITLE = N_('Bild importieren')
ROLE_TEXT = N_('{n} Datei(en): als Vorzeichnung zum Nachzeichnen oder als Fundfoto für die Tafel?')
DPI_TEXT = N_('„{name}“ enthält keine Scan-Auflösung.\nMit wie viel dpi wurde gescannt? (bestimmt die Originalgröße)')
CALIB_TEXT = N_('Wie lang ist diese Strecke am Original? (in mm)')
MIRROR_SELECT_MSG = N_('Die Gegenseite folgt dem Profil automatisch – das Profil ist ausgewählt (abschaltbar mit „Gegenseite automatisch spiegeln“).')
CALIB_START = N_('Zwei Punkte anklicken, deren Abstand am Original bekannt ist (z. B. Maßstabsleiste).')


class _Ev:
    """Kleine Hülle um ein Mausereignis (Bildschirmposition in Widget-px, Umschalt/Alt/Strg bzw. Cmd)."""
    __slots__ = ('sx', 'sy', 'shift', 'alt', 'ctrl')

    def __init__(self, sx: float, sy: float, shift: bool = False, alt: bool = False, ctrl: bool = False):
        self.sx, self.sy, self.shift, self.alt, self.ctrl = sx, sy, shift, alt, ctrl


def _hyp(a: dict, b: dict) -> float:
    return math.hypot(a['x'] - b['x'], a['y'] - b['y'])


class Canvas(QWidget):
    selectionChanged = Signal()
    documentChanged = Signal()
    hintChanged = Signal(str)
    cursorMoved = Signal(float, float)
    zoomChanged = Signal(float)
    toolChanged = Signal(str)
    toast = Signal(str, int)
    textEditRequested = Signal()
    projectDropped = Signal(str)
    dxfDropped = Signal(str)
    snapChanged = Signal(bool)

    def __init__(self, state: M.AppState, parent=None):
        super().__init__(parent)
        self.state = state
        self.view = {'x': -20.0, 'y': -10.0, 'z': 3.0}       # wie JS: z = px je mm
        self.drag: dict | None = None                        # {'move','up','pan'}
        self.cursor_pt: dict | None = None                   # Mausposition in Seiten-mm
        self.space = False
        self.marquee: dict | None = None
        self._dbl_pending = False
        self._fitted = False
        self._dropping = False
        self._pen_hint: str | None = None                    # Zeichenstift: was ein Klick hier bewirkt (PEN_HINT)
        self._depth = 0
        self._doc_flag = False
        self._after: list = []
        self._ext_pending = False
        self._scene: QImage | None = None
        self._scene_key = None
        self._scene_dirty = True
        self._last_sel = None
        self._last_tool = state.tool
        self._last_hint = None
        self._last_zoom = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setMinimumSize(120, 120)
        self._apply_cursor()
        state.on_change.append(self._on_state)

    # ------------------------------------------------------------------ Verwaltung / Signale
    @contextmanager
    def _op(self, scene: bool = True):
        """Klammert eine eigene Aktion; am Ende werden Anzeige und Signale abgeglichen."""
        self._depth += 1
        try:
            yield
        finally:
            self._depth -= 1
            if self._depth == 0:
                self._sync(scene)

    def _on_state(self, reason: str) -> None:
        self._scene_dirty = True
        self.update()
        if self._depth > 0:
            self._doc_flag = True
        elif not self._ext_pending:               # Änderung von außen: Werkzeug/Hinweis später abgleichen
            self._ext_pending = True
            QTimer.singleShot(0, self._sync_ext)

    def _sync_ext(self) -> None:
        self._ext_pending = False
        if self._depth == 0:
            self._sync(True, doc=False)

    def _sel_key(self):
        s = self.state.sel
        ch = s.get('child')
        return (self.state.pi, tuple(s['ids']), (ch['item'], ch['id']) if ch else None, len(s.get('anchors') or []),
                s.get('seg'))

    def _sync(self, scene: bool = True, doc: bool = True) -> None:
        st = self.state
        if scene:
            self._scene_dirty = True
        self.update()
        if st.tool != self._last_tool:
            self._last_tool = st.tool
            self._pen_hint = None
            self._apply_cursor()
            self.toolChanged.emit(st.tool)
        key = self._sel_key()
        if key != self._last_sel:
            self._last_sel = key
            self.selectionChanged.emit()
        if st.tool != 'pen' and st.tool not in M.PT_TOOLS:
            self._pen_hint = None
        hint = self._pen_hint or M.status_hint(st)
        if hint != self._last_hint:
            self._last_hint = hint
            self.hintChanged.emit(hint)
        if doc and self._doc_flag:
            self._doc_flag = False
            self.documentChanged.emit()
        if getattr(st, 'pending_toast', None):           # Hinweis aus dem Modell (finishPen: neue Linie im Gefäß)
            msg, st.pending_toast = st.pending_toast, None
            self._toast(msg, 6000)
        while self._after:
            self._after.pop(0)()

    def _toast(self, msg: str, ms: int = TOAST_MS) -> None:
        if msg:
            self.toast.emit(msg, int(ms))

    def _apply_cursor(self) -> None:
        if self.drag and self.drag.get('pan'):
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif self.space:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.setCursor(CURSORS.get(self.state.tool, Qt.CursorShape.CrossCursor))

    # ------------------------------------------------------------------ öffentliche Schnittstelle
    def tool(self) -> str:
        return self.state.tool

    def set_tool(self, name: str) -> None:
        if name not in M.TOOLS:
            return
        with self._op():
            M.set_tool(self.state, name)
            self.marquee = None

    def refresh(self) -> None:
        """Neu zeichnen nach Änderungen am Modell von außen."""
        self._sync(True, doc=False)

    def commit(self, no_panel: bool = False) -> None:
        with self._op():
            self.state.commit(no_panel)
            self._doc_flag = True

    def _cancel_drag(self) -> None:
        """Laufendes Ziehen abbrechen (vor Rückgängig/Wiederholen: die Closures zeigen sonst auf das alte Dokument)."""
        was_pan = bool(self.drag and self.drag.get('pan'))
        self.drag = None
        self.marquee = None
        self.state.drag_hint = None
        self.state.guides = None
        if was_pan:
            self._apply_cursor()

    def undo(self) -> None:
        self._cancel_drag()
        with self._op():
            self.state.undo()
            if self.state.pen:                      # Punkt zurückgenommen: nächster Klick ist kein Doppelklick
                self.state.pen['lp'] = None
            self._doc_flag = True

    def redo(self) -> None:
        self._cancel_drag()
        with self._op():
            self.state.redo()
            self._doc_flag = True

    def finish_pen(self) -> None:
        with self._op():
            M.finish_pen(self.state)

    def is_pen_active(self) -> bool:
        return bool(self.state.pen)

    def start_calibration(self, item_id: str) -> None:
        with self._op(False):
            self.state.calib = {'item': item_id}
            self._toast(t(CALIB_START), 6000)

    def page_changed(self) -> None:
        """Nach einem Tafelwechsel: Werkzeugzustände verwerfen, neu zeichnen."""
        self._drop_transient()
        self._sync(True, doc=False)

    def view_center(self) -> tuple:
        v = self.view
        return (v['x'] + self.width() / 2 / v['z'], v['y'] + self.height() / 2 / v['z'])

    def px(self) -> float:
        """Seiten-mm je Bildschirmpixel."""
        return 1 / self.view['z']

    def ev_pt(self, sx: float, sy: float) -> dict:
        v = self.view
        return {'x': v['x'] + sx / v['z'], 'y': v['y'] + sy / v['z']}

    def to_screen(self, p: dict) -> QPointF:
        v = self.view
        return QPointF((p['x'] - v['x']) * v['z'], (p['y'] - v['y']) * v['z'])

    # --- Ansicht
    def _apply_view(self) -> None:
        self.update()
        pct = float(G.js_round(self.view['z'] / PX_PER_MM_100 * 100))
        if pct != self._last_zoom:
            self._last_zoom = pct
            self.zoomChanged.emit(pct)

    def fit(self) -> None:
        w, h = self.width(), self.height()
        if not w or not h:
            return
        z = min(w / (M.PAGE['w'] + 16), h / (M.PAGE['h'] + 16))
        self.view = {'z': z, 'x': -(w / z - M.PAGE['w']) / 2, 'y': -(h / z - M.PAGE['h']) / 2}
        self._fitted = True
        self._apply_view()

    def zoom_to(self, b: dict) -> None:
        w, h = max(b['x1'] - b['x0'], 5), max(b['y1'] - b['y0'], 5)
        z = min(self.width() / (w * 1.3), self.height() / (h * 1.3), 60)
        self.view = {'z': z, 'x': (b['x0'] + b['x1']) / 2 - self.width() / z / 2,
                     'y': (b['y0'] + b['y1']) / 2 - self.height() / z / 2}
        self._fitted = True
        self._apply_view()

    def zoom_at(self, f: float, sx: float, sy: float) -> None:
        v = self.view
        z = max(ZOOM_MIN, min(ZOOM_MAX, v['z'] * f))
        mx, my = v['x'] + sx / v['z'], v['y'] + sy / v['z']
        self.view = {'z': z, 'x': mx - sx / z, 'y': my - sy / z}
        self._apply_view()

    def zoom_by(self, factor: float) -> None:
        self.zoom_at(factor, self.width() / 2, self.height() / 2)

    def zoom_100(self) -> None:
        self.zoom_by(PX_PER_MM_100 / self.view['z'])

    def zoom_selection(self) -> None:
        b = None
        for o in self.state.sel_objs():
            b = G.union_bbox(b, M.obj_bbox(self.state, o))
        if b:
            self.zoom_to(b)
        else:
            self.fit()

    # --- Bildimport (Menü und Drag & Drop)
    def import_files(self, paths: list, role: str, at: dict | None = None) -> None:
        """Bilddateien als Vorzeichnung/Foto importieren (wie importFiles). at = Seitenpunkt, sonst Ansichtsmitte."""
        st = self.state
        if at is None:
            cx, cy = self.view_center()
            at = {'x': cx, 'y': cy}
        n, last_id = 0, None
        with self._op():
            for path in paths:
                name = os.path.basename(path)
                try:
                    info = I.import_image(path)
                    dpi = None
                    if role == 'vorlage' and not info.get('dpi_trusted'):
                        dpi = self._ask_dpi(info.get('name') or name)
                    r = I.add_image_item_ex(st, info, role, at, dpi, n)
                    last_id = r['item']['id']
                    n += 1
                    self._toast(r['message'], TOAST_MS if r['known'] else 6000)
                except Exception as err:                       # unlesbare Datei
                    self._toast(t('„{name}“: {msg}', name=name, msg=t(str(err) or 'Bild kann nicht gelesen werden')), 6000)
            if last_id:
                M.finish_import(st, last_id, role)
                self._doc_flag = True

    def _ask_dpi(self, name: str) -> float:
        text, _ok = QInputDialog.getText(self, t(ROLE_TITLE), t(DPI_TEXT, name=name), text='300')
        return M.num(text, 300) if _ok else 300

    def _ask_role(self, n: int) -> str | None:
        box = QMessageBox(self)
        box.setWindowTitle(t(ROLE_TITLE))
        box.setText(t(ROLE_TEXT, n=n))
        box.addButton(t('Abbrechen'), QMessageBox.ButtonRole.RejectRole)
        b_foto = box.addButton(t('Foto'), QMessageBox.ButtonRole.ActionRole)
        b_vorl = box.addButton(t('Vorzeichnung'), QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(b_vorl)
        box.exec()
        cb = box.clickedButton()
        return 'vorlage' if cb is b_vorl else 'foto' if cb is b_foto else None

    def _ask_calib_length(self, default: str) -> str | None:
        text, ok = QInputDialog.getText(self, bare(t('Kalibrieren …')), t(CALIB_TEXT), text=default)
        return text if ok else None

    # ------------------------------------------------------------------ Zeichnen
    def paintEvent(self, _e) -> None:
        self._ensure_scene()
        p = QPainter(self)
        p.drawImage(QPointF(0, 0), self._scene)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._paint_ui(p)
        if self._dropping:                          # wie #drop im Browser
            r = QRectF(self.rect()).adjusted(12, 12, -12, -12)
            p.setBrush(QColor(180, 83, 42, 89))     # rgba(180,83,42,.35)
            p.setPen(QPen(QColor(255, 255, 255), 3, Qt.PenStyle.DashLine))
            p.drawRoundedRect(r.adjusted(1.5, 1.5, -1.5, -1.5), 12, 12)
            f = QFont(self.font())
            f.setPixelSize(22)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, t(DROP_TEXT))
        p.end()

    def _ensure_scene(self) -> None:
        """Tafel + Objekte in ein Zwischenbild; wird nur bei Modell- oder Ansichtsänderung erneuert."""
        v = self.view
        dpr = self.devicePixelRatioF()
        w, h = max(1, math.ceil(self.width() * dpr)), max(1, math.ceil(self.height() * dpr))
        key = (v['x'], v['y'], v['z'], w, h, dpr)
        if self._scene is not None and not self._scene_dirty and key == self._scene_key:
            return
        if self._scene is None or self._scene.width() != w or self._scene.height() != h:
            self._scene = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        self._scene.setDevicePixelRatio(dpr)
        self._scene.fill(QColor(STAGE_COLOR))
        p = QPainter(self._scene)
        p.translate(-v['x'] * v['z'], -v['y'] * v['z'])
        p.scale(v['z'], v['z'])
        R.paint_page(p, self.state, shadow=True)
        p.end()
        self._scene_key = key
        self._scene_dirty = False

    def _paint_ui(self, p: QPainter) -> None:
        """Bedienelemente in bildschirmfesten Größen (wie renderUI)."""
        st, v, z = self.state, self.view, self.view['z']
        sel = QColor(M.SEL_COLOR)
        white = QColor('#ffffff')
        S = self.to_screen
        line_pen = QPen(sel, 1)

        def rect(b, dash=None, opacity=1.0):
            pen = QPen(sel, 1)
            if dash:
                pen.setDashPattern(dash)
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            p.setOpacity(opacity)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            a, c = S({'x': b['x0'], 'y': b['y0']}), S({'x': b['x1'], 'y': b['y1']})
            p.drawRect(QRectF(a, c))
            p.setOpacity(1.0)

        def sq(pt: QPointF, fill=white):
            p.setPen(line_pen)
            p.setBrush(QColor(fill))
            p.drawRect(QRectF(pt.x() - 3.5, pt.y() - 3.5, 7, 7))

        def handle(a: QPointF, b: QPointF, r: float):
            p.setPen(line_pen)
            p.drawLine(a, b)
            p.setBrush(white)
            p.drawEllipse(b, r, r)

        pg = st.page()
        # Sektor-Griffe (in mm, wie im JS)
        if st.tool == 'select':
            p.save()
            p.translate(-v['x'] * z, -v['y'] * z)
            p.scale(z, z)
            p.setOpacity(0.85)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(GRIP_COLOR))
            fx0, fx1 = M.FRAME['x'] - 1, M.FRAME['x'] + M.FRAME['w'] + 1
            for i, l in enumerate(M.layout(pg)):
                if i == 0:
                    continue
                y = l['y0']
                p.drawPolygon(QPolygonF([QPointF(fx0, y), QPointF(fx0 - 3, y - 1.8), QPointF(fx0 - 3, y + 1.8)]))
                p.drawPolygon(QPolygonF([QPointF(fx1, y), QPointF(fx1 + 3, y - 1.8), QPointF(fx1 + 3, y + 1.8)]))
            for l in M.layout(pg):                  # senkrechte Trennlinien: Dreiecke oben und unten
                for c in M.cols(l['s']):
                    if c['split'] is None:
                        continue
                    x, ya, yb = c['x0'], l['y0'] + 0.2, l['y1'] - 0.2
                    p.drawPolygon(QPolygonF([QPointF(x, ya), QPointF(x - 1.8, ya + 3), QPointF(x + 1.8, ya + 3)]))
                    p.drawPolygon(QPolygonF([QPointF(x, yb), QPointF(x - 1.8, yb - 3), QPointF(x + 1.8, yb - 3)]))
            p.restore()
        ch = st.sel_child()
        drawing = st.tool != 'select' and st.tool not in M.XF_TOOLS
        for o in st.sel_objs():
            b = M.obj_bbox(st, o)
            pad = 1.5 / z
            b = {'x0': b['x0'] - pad, 'y0': b['y0'] - pad, 'x1': b['x1'] + pad, 'y1': b['y1'] + pad}
            if drawing or ch:
                rect(b, [3, 3], 0.6)
            else:
                rect(b)
        so = st.sel_objs()
        if (st.tool == 'select' or st.tool in M.XF_TOOLS) and not ch and so:      # Auswahlrahmen: Eckgriffe, Drehgriff, Bezugspunkt
            gb = M.sel_bbox(st, so)
            gp = 1.5 / z
            G2 = {'x0': gb['x0'] - gp, 'y0': gb['y0'] - gp, 'x1': gb['x1'] + gp, 'y1': gb['y1'] + gp}
            if len(so) > 1:
                rect(G2)
            corners = ((G2['x0'], G2['y0']), (G2['x1'], G2['y0']), (G2['x1'], G2['y1']), (G2['x0'], G2['y1']))
            for cx, cy in corners if st.tool in ('select', 'scale') else ():
                sq(S({'x': cx, 'y': cy}))
            if st.tool in ('select', 'rotate'):
                RH = M.rot_handle_sel(G2, self.px())
                rh = S(RH)
                handle(S({'x': RH['x'], 'y': G2['y0']}), rh, 4.5)
                arc = QPainterPath()
                arc.arcMoveTo(QRectF(rh.x() - 2.6, rh.y() - 2.6, 5.2, 5.2), 200)
                arc.arcTo(QRectF(rh.x() - 2.6, rh.y() - 2.6, 5.2, 5.2), 200, -290)
                p.setPen(QPen(sel, 0.9))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(arc)
            if st.tool == 'select':
                rp = S(M.ref_point(gb, None, st))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(sel)
                p.setOpacity(0.7)
                p.drawEllipse(rp, 2.2, 2.2)
                p.setOpacity(1.0)
            one = so[0] if len(so) == 1 else None
            if st.tool == 'select' and one and one.get('type') == 'item' and one.get('vprof') and not st.sel.get('child'):
                dhh = M.dia_handle(one)
                if dhh:                             # Durchmesser-Griff: orangene Raute mit Links-rechts-Pfeil
                    D, k6, oc = S(dhh), 5.0, QColor(MEASURE_COLOR)
                    p.setPen(QPen(oc, 1.2))
                    p.setBrush(white)
                    p.drawPolygon(QPolygonF([QPointF(D.x(), D.y() - k6), QPointF(D.x() + k6, D.y()),
                                             QPointF(D.x(), D.y() + k6), QPointF(D.x() - k6, D.y())]))
                    p.setPen(QPen(oc, 1))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawLine(QPointF(D.x() - 2.2, D.y()), QPointF(D.x() + 2.2, D.y()))
                    for sgn in (-1, 1):
                        p.drawLine(QPointF(D.x() + sgn * 1, D.y() - 1.2), QPointF(D.x() + sgn * 2.2, D.y()))
                        p.drawLine(QPointF(D.x() + sgn * 2.2, D.y()), QPointF(D.x() + sgn * 1, D.y() + 1.2))
        if ch:
            it, c = ch['item'], ch['ch']
            if c.get('t') == 'path':
                sr = R.item_transform_scale(it)
                tr = QTransform()
                tr.translate((it['x'] - v['x']) * z, (it['y'] - v['y']) * z)
                tr.scale(sr * z, sr * z)
                p.setPen(line_pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(tr.map(R.path_to_qpath(c)))
                seg = st.sel.get('seg')
                if st.tool == 'direct' and seg is not None:          # gewähltes Segment hervorheben
                    sgs = G.segments(c)
                    if 0 <= seg < len(sgs):
                        A0, A1, A2, A3 = (S(M.to_page(it, q)) for q in sgs[seg])
                        qp = QPainterPath(A0)
                        qp.cubicTo(A1, A2, A3)
                        p.setPen(QPen(sel, 3))
                        p.setBrush(Qt.BrushStyle.NoBrush)
                        p.drawPath(qp)
                if st.tool == 'direct' or st.tool in M.PT_TOOLS:
                    HSd = {h['i']: h for h in M.handle_set(st, c)} if st.tool == 'direct' else {}      # eigene und zugewandte Nachbargriffe
                    for i, a in enumerate(c['pts']):
                        P = S(M.to_page(it, a))
                        on = i in st.sel['anchors']
                        hh = HSd.get(i)
                        if hh:
                            for kx, ky, show in (('ix', 'iy', hh['ix']), ('ox', 'oy', hh['ox'])):
                                hx, hy = a.get(kx) or 0, a.get(ky) or 0
                                if not show or (not hx and not hy):
                                    continue
                                handle(P, S(M.to_page(it, {'x': a['x'] + hx, 'y': a['y'] + hy})), 3)
                        sq(P, sel if on else white)
            else:
                cs = [S(M.to_page(it, q)) for q in M.img_corners(c)]
                p.setPen(line_pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPolygon(QPolygonF(cs))
                if st.tool == 'direct':
                    for q in cs:
                        sq(q)
                    rh = M.rot_handle(it, c, self.px())
                    handle(S(rh['base']), S(rh['p']), 4)
        if st.tool in ('rotate', 'scale'):              # Bezugspunkt der Drehung/Skalierung
            xt = M.xf_target(st)
            if xt:
                C = S((self.drag or {}).get('pv') or xt['pv'])      # während des Ziehens steht er fest
                p.setPen(QPen(sel, 1.2))
                p.setBrush(QColor(255, 255, 255, 178))
                p.drawEllipse(C, 4.0, 4.0)
                p.drawLine(QPointF(C.x() - 7, C.y()), QPointF(C.x() + 7, C.y()))
                p.drawLine(QPointF(C.x(), C.y() - 7), QPointF(C.x(), C.y() + 7))
        if st.pen:
            pit = st.obj_by_id(st.pen['item'])
            pp = M.child_by_id(pit, st.pen['path']) if pit else None
            if pp:
                for i, a in enumerate(pp['pts']):
                    sq(S(M.to_page(pit, a)), PEN_START_FILL if i == 0 else white)
                last = pp['pts'][-1] if pp['pts'] else None
                if last:
                    ox, oy = last.get('ox') or 0, last.get('oy') or 0
                    A = S(M.to_page(pit, last))
                    O = S(M.to_page(pit, {'x': last['x'] + ox, 'y': last['y'] + oy}))
                    if self.cursor_pt and not self.drag:
                        cu = S(self.cursor_pt)
                        qp = QPainterPath(A)
                        qp.cubicTo(O, cu, cu)
                        pen = QPen(sel, 1)
                        pen.setDashPattern([3, 2])
                        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                        p.setPen(pen)
                        p.setBrush(Qt.BrushStyle.NoBrush)
                        p.drawPath(qp)
                    if ox or oy:
                        Ih = S(M.to_page(pit, {'x': last['x'] + (last.get('ix') or 0), 'y': last['y'] + (last.get('iy') or 0)}))
                        handle(Ih, O, 3)
        if st.tool == 'pen' and self.cursor_pt and not self.drag:      # Zeichenstift: Hinweiszeichen am Zeiger
            hv = M.pen_hover(st, self.cursor_pt, self.px())
            if hv:
                f = QFont('Segoe UI')
                f.setPixelSize(13)
                f.setBold(True)
                p.setFont(f)
                p.setPen(sel)
                cu = S(self.cursor_pt)
                p.drawText(QPointF(cu.x() + 9, cu.y() + 16), M.PEN_MARK[hv['kind']])
        if st.tool in M.PT_TOOLS and self.cursor_pt and not self.drag:      # Linie unter dem Zeiger mit ihren Punkten
            ph = M.pt_hit(st, self.cursor_pt, self.px(), st.tool == 'delpt')
            if ph and ph['kind'] != 'gen':
                hit, hch, kind = ph['item'], ph['ch'], ph['kind']
                if not ch or ch['ch'] is not hch:
                    hs = R.item_transform_scale(hit)
                    tr = QTransform()
                    tr.translate((hit['x'] - v['x']) * z, (hit['y'] - v['y']) * z)
                    tr.scale(hs * z, hs * z)
                    p.setPen(line_pen)
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPath(tr.map(R.path_to_qpath(hch)))
                    for a in hch['pts']:
                        sq(S(M.to_page(hit, a)), white)
                if kind == 'add':
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(sel)
                    p.drawEllipse(S(M.to_page(hit, ph)), 3.5, 3.5)
                elif kind == 'remove':
                    C = S(M.to_page(hit, hch['pts'][ph['i']]))
                    p.setPen(QPen(QColor(CALIB_COLOR), 1.5))
                    p.setBrush(QColor(224, 51, 31, 64))
                    p.drawRect(QRectF(C.x() - 5, C.y() - 5, 10, 10))
                if kind in M.PEN_MARK:
                    f = QFont('Segoe UI')
                    f.setPixelSize(13)
                    f.setBold(True)
                    p.setFont(f)
                    p.setPen(sel)
                    cu = S(self.cursor_pt)
                    p.drawText(QPointF(cu.x() + 9, cu.y() + 16), M.PEN_MARK[kind])
        if st.free and st.free.get('pts'):
            pen = QPen(R.qcolor(st.style.get('stroke')), max(1.0, (st.style.get('width') or 0) * M.PT * z))
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline(QPolygonF([S(q) for q in st.free['pts']]))
        if st.guides:                               # Hilfslinien beim Einrasten
            pen = QPen(QColor(M.GUIDE_COLOR), 1)
            pen.setDashPattern([4, 2])
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            p.setPen(pen)
            for g in st.guides:
                if g.get('x') is not None:
                    p.drawLine(S({'x': g['x'], 'y': g['a'] - 3}), S({'x': g['x'], 'y': g['b'] + 3}))
                else:
                    p.drawLine(S({'x': g['a'] - 3, 'y': g['y']}), S({'x': g['b'] + 3, 'y': g['y']}))
        if self.marquee:
            if self.marquee.get('erase'):           # Radierer: roter gestrichelter Rahmen
                pen = QPen(QColor(CALIB_COLOR), 1)
                pen.setDashPattern([3, 2])
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                p.setPen(pen)
                p.setBrush(QColor(224, 51, 31, 20))     # rgba(224,51,31,.08)
                mq = self.marquee
                p.drawRect(QRectF(S({'x': mq['x0'], 'y': mq['y0']}), S({'x': mq['x1'], 'y': mq['y1']})))
            else:
                rect(self.marquee, [3, 2])
        self._paint_msnap(p)
        if st.tool == 'measure':
            self._paint_measure(p)
        cal = st.calib
        if cal and cal.get('p1'):
            c2 = cal.get('p2') or self.cursor_pt or cal['p1']
            p.setPen(QPen(QColor(CALIB_COLOR), 1.5))
            p.drawLine(S(cal['p1']), S(c2))

    def _paint_msnap(self, p: QPainter) -> None:
        """Einrastmarke in jedem Werkzeug (Punkt = Quadrat, Schnittpunkt = X, Linie = Kreis), wie renderUI im JS."""
        ms = self.state.msnap
        if not ms:
            return
        mc = QColor(MEASURE_COLOR)
        sp, k5 = self.to_screen(ms['p']), 5.0
        p.setPen(QPen(mc, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if ms['kind'] == 'point':
            p.drawRect(QRectF(sp.x() - k5, sp.y() - k5, 2 * k5, 2 * k5))
        elif ms['kind'] == 'cross':
            p.drawLine(QPointF(sp.x() - k5, sp.y() - k5), QPointF(sp.x() + k5, sp.y() + k5))
            p.drawLine(QPointF(sp.x() - k5, sp.y() + k5), QPointF(sp.x() + k5, sp.y() - k5))
        else:
            p.drawEllipse(sp, 4.0, 4.0)

    def _paint_measure(self, p: QPainter) -> None:
        """Messen: Einrastmarke (Punkt = Quadrat, Schnittpunkt = X, Linie = Kreis), Messstrecke mit Endstrichen und
        Beschriftung bzw. hervorgehobene gemessene Linie (wie renderUI im JS, Größen in Bildschirm-px)."""
        st, S, z = self.state, self.to_screen, self.view['z']
        mc = QColor(MEASURE_COLOR)
        m = st.measure
        if m and m.get('path'):
            it = m['item']
            sr = R.item_transform_scale(it)
            tr = QTransform()
            tr.translate((it['x'] - self.view['x']) * z, (it['y'] - self.view['y']) * z)
            tr.scale(sr * z, sr * z)
            p.setOpacity(0.8)
            p.setPen(QPen(mc, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(tr.map(R.path_to_qpath(m['path'])))
            p.setOpacity(1.0)
        elif m and (m['a']['x'] != m['b']['x'] or m['a']['y'] != m['b']['y']):
            A, B = S(m['a']), S(m['b'])
            dx, dy = B.x() - A.x(), B.y() - A.y()
            dl = math.hypot(dx, dy) or 1
            nx, ny = -dy / dl * 4, dx / dl * 4
            p.setPen(QPen(mc, 1.5))
            p.drawLine(A, B)
            p.drawLine(QPointF(A.x() - nx, A.y() - ny), QPointF(A.x() + nx, A.y() + ny))
            p.drawLine(QPointF(B.x() - nx, B.y() - ny), QPointF(B.x() + nx, B.y() + ny))
            lab = M.measure_text(st, False)
            fs = 12.0
            f = QFont('Segoe UI')
            f.setPixelSize(int(fs))
            p.setFont(f)
            tw = max(len(lab) * fs * 0.56, p.fontMetrics().horizontalAdvance(lab)) + 6
            mx, my = (A.x() + B.x()) / 2 + nx * 2.5, (A.y() + B.y()) / 2 + ny * 2.5
            p.setOpacity(0.95)
            p.setPen(QPen(mc, 1))
            p.setBrush(QColor('#ffffff'))
            p.drawRoundedRect(QRectF(mx - tw / 2, my - fs * 0.85, tw, fs * 1.25), 3, 3)
            p.setOpacity(1.0)
            p.setPen(mc)
            p.drawText(QRectF(mx - tw / 2, my - fs * 0.85, tw, fs * 1.25), Qt.AlignmentFlag.AlignCenter, lab)

    # ------------------------------------------------------------------ Ziehen
    def _start_drag(self, move, up, pan: bool = False, ui: bool = False) -> None:
        """ui=True: Ziehen ändert nur Bedienelemente (Messen) – das Zwischenbild der Tafel bleibt."""
        self.drag = {'move': move, 'up': up, 'pan': pan, 'ui': ui}
        if pan:
            self._apply_cursor()

    def _end_drag(self, p: dict, ev: _Ev) -> None:
        if not self.drag:
            return
        d, self.drag = self.drag, None
        self.state.drag_hint = None
        with self._op():
            d['up'](p, ev)
        if d.get('pan'):
            self._apply_cursor()

    def _drop_transient(self) -> None:
        self.state.guides = None
        self.drag = None
        self.marquee = None
        self.state.drag_hint = None
        self._dbl_pending = False
        self.state.free = None
        self.state.calib = None
        self.state.measure = None
        self.state.msnap = None
        self._apply_cursor()

    def _pan_drag(self, ev: _Ev) -> None:
        sx, sy, vx, vy = ev.sx, ev.sy, self.view['x'], self.view['y']

        def move(_q, e):
            self.view['x'] = vx - (e.sx - sx) / self.view['z']
            self.view['y'] = vy - (e.sy - sy) / self.view['z']
            self._apply_view()
        self._start_drag(move, lambda _q, _e: None, pan=True)

    # ------------------------------------------------------------------ Werkzeuge
    def _tool_down(self, p: dict, e: _Ev) -> None:
        getattr(self, '_down_' + self.state.tool)(p, e)

    def _tool_dbl(self, p: dict, e: _Ev) -> None:
        f = getattr(self, '_dbl_' + self.state.tool, None)
        if f:
            with self._op():
                f(p, e)

    def _down_hand(self, _p, e):
        self._pan_drag(e)

    # --- Verschieben, Drehen, Skalieren (Griffe der Auswahl und eigene Werkzeuge)
    def _drag_rotate(self, p, pv, tg, click=None):
        """Auswahl um pv drehen; click(ev): Klick ohne Ziehen (dragRotate im JS)."""
        snap, d = M.snapshot_objs(tg['list']), {'moved': False}
        a0 = math.atan2(p['y'] - pv['y'], p['x'] - pv['x'])

        def move(q, ev):
            if click and not d['moved'] and M.near(q, p, 3, self.px()):
                return
            d['moved'] = True
            deg = (math.atan2(q['y'] - pv['y'], q['x'] - pv['x']) - a0) * 180 / math.pi
            deg = M.norm_deg(G.js_round(deg / 15) * 15 if ev.shift else G.js_round(deg * 10) / 10)
            M.restore_snap(tg['list'], snap)
            if deg:
                tg['rot'](deg, pv)
            self.state.drag_hint = t('Drehen um {deg}°  (⇧ = 15°-Schritte)', deg=M.dec_ui(deg, 1))
        self._start_drag(move, lambda _q, ev: self.commit() if d['moved'] else click(ev) if click else None)
        self.drag['pv'] = pv

    def _drag_scale(self, p, pv, tg, f_of, click=None):
        """Auswahl um pv mit Faktor f_of(q) skalieren; ein einzelner Fund rastet auf übliche Maßstäbe ein (dragScale im JS)."""
        snap, it, d = M.snapshot_objs(tg['list']), tg['it'], {'moved': False}
        s0 = M.isc(it) if it else 1

        def move(q, ev):
            if click and not d['moved'] and M.near(q, p, 3, self.px()):
                return
            d['moved'] = True
            f = max(0.01, f_of(q))
            if it and not ev.alt:
                sc = s0 * f
                for k in M.SCALES:
                    val = M.parse_scale(k)
                    if abs(sc / val - 1) < 0.035:
                        sc = val
                f = sc / s0
            M.restore_snap(tg['list'], snap)
            tg['scale'](f, pv)
            if it:
                it['scale'] = M.fmt_scale(s0 * f)
                self.state.drag_hint = t('Maßstab {s}  (Alt = ohne Einrasten)', s=it['scale'])
            else:
                self.state.drag_hint = t('Größe {p} %', p=M.dec_ui(f * 100, 1))
        self._start_drag(move, lambda _q, ev: self.commit() if d['moved'] else click(ev) if click else None)
        self.drag['pv'] = pv

    def _drag_objs(self, p):
        """Ausgewählte Objekte verschieben, mit Einrasten (dragObjs im JS)."""
        st, d = self.state, {'moved': False}
        objs = st.sel_objs()
        if not objs:                                # ⇧-Klick hat das einzige gewählte Objekt abgewählt: nichts ziehen
            self.update()
            return
        orig = [(x, x['x'], x['y']) for x in objs]
        SM = M.snap_prep(st, objs)

        def move(q, ev):
            if not d['moved'] and not M.near(q, p, 3, self.px()):
                d['moved'] = True
            if not d['moved']:
                return
            dd = {'x': q['x'] - p['x'], 'y': q['y'] - p['y']}
            if st.snap and not ev.alt:
                dd = M.snap_move(st, SM, dd, self.px())
            else:
                st.guides = None
            for x, x0, y0 in orig:
                x['x'] = x0 + dd['x']
                x['y'] = y0 + dd['y']

        def up(_q, _e):
            st.guides = None
            if d['moved']:
                self.commit()
        self._start_drag(move, up)

    def _drag_child(self, fit_, fch, p):
        """Einzelnes Teil verschieben; Bilder rasten an der Gefäßachse ein (dragChild im JS)."""
        st, d = self.state, {'last': p, 'moved': False}

        def move_child(q, ev):
            if not d['moved'] and not M.near(q, p, 3, self.px()):
                d['moved'] = True
            if not d['moved']:
                return
            s = M.isc(fit_)
            dx, dy = (q['x'] - d['last']['x']) / s, (q['y'] - d['last']['y']) / s
            d['last'] = q
            if fch.get('t') == 'img':
                fch['x'] += dx
                fch['y'] += dy
                st.guides = None
                if st.snap and not (ev is not None and ev.alt):     # Bildmitte rastet an der Gefäßachse ein (Alt = frei)
                    vv = M.vessel_refs(fit_)
                    if vv['axis'] is not None:
                        cx_p = M.to_page(fit_, {'x': fch['x'] + fch['w'] / 2, 'y': 0})['x']
                        err = vv['axis'] - cx_p
                        if abs(err) <= 7 * self.px():
                            fch['x'] += err / s
                            b_i = M.item_bbox(fit_, False)
                            st.guides = [{'x': vv['axis'], 'a': b_i['y0'], 'b': b_i['y1']}]
            else:
                for a in fch['pts']:
                    a['x'] += dx
                    a['y'] += dy

        def up_child(_q, _ev):
            st.guides = None
            if d['moved']:
                self.commit(True)
        self._start_drag(move_child, up_child)

    def _xf_click(self, p, e):
        """Klick ohne Ziehen: Objekt wählen, mit ⇧/Strg zur Auswahl hinzufügen bzw. abwählen (xfClick im JS)."""
        st = self.state
        o = M.hit_object(st, p, self.px())
        if not o:
            return
        ids = list(st.sel['ids'])
        if e.shift or e.ctrl:
            if o['id'] in ids:
                ids.remove(o['id'])
            else:
                ids.append(o['id'])
        elif o['id'] in ids:
            return
        else:
            ids = [o['id']]
        st.sel = {'ids': ids, 'child': None, 'anchors': [], 'seg': None}

    def _xf_grab(self, p):
        """Ziel der Werkzeuge; ohne Auswahl das Objekt unter dem Zeiger (xfGrab im JS)."""
        st = self.state
        fresh = not st.sel_objs()
        if fresh:
            o = M.hit_object(st, p, self.px())
            if o:
                st.sel = {'ids': [o['id']], 'child': None, 'anchors': [], 'seg': None}
        tg = M.xf_target(st)
        if not tg:
            self._toast(t(M.NEED_OBJ))
            return None
        # eben erst gewählt: ⇧-Klick wählt nicht gleich wieder ab
        tg['click'] = lambda ev: None if fresh else self._xf_click(p, ev)
        return tg

    def _down_move(self, p, e):
        if e.shift or e.ctrl:
            return self._xf_click(p, e)
        self._xf_click(p, e)                        # ein anderes Objekt gegriffen: dieses verschieben; ins Leere: die Auswahl
        tg = self._xf_grab(p)
        if not tg:
            return
        if tg['sc']:
            self._drag_child(tg['sc']['item'], tg['sc']['ch'], p)
        else:
            self._drag_objs(p)

    def _down_rotate(self, p, _e):
        tg = self._xf_grab(p)
        if tg:
            self._drag_rotate(p, tg['pv'], tg, tg['click'])

    def _down_scale(self, p, _e):
        tg = self._xf_grab(p)
        if not tg:
            return
        click = tg['click']
        if not tg['sc']:                            # Ecke gegriffen: die gegenüberliegende bleibt stehen
            b, pd = M.sel_bbox(self.state, tg['list']), 1.5 * self.px()
            for cx, cy, ox, oy in ((b['x0'] - pd, b['y0'] - pd, 'x1', 'y1'), (b['x1'] + pd, b['y0'] - pd, 'x0', 'y1'),
                                   (b['x1'] + pd, b['y1'] + pd, 'x0', 'y0'), (b['x0'] - pd, b['y1'] + pd, 'x1', 'y0')):
                if M.near(p, {'x': cx, 'y': cy}, 8, self.px()):
                    opp = {'x': b[ox], 'y': b[oy]}
                    d0 = math.hypot(cx - opp['x'], cy - opp['y']) or 1
                    return self._drag_scale(p, opp, tg, lambda q: _hyp(q, opp) / d0, click)
        # sonst vom Bezugspunkt weg = größer, darauf zu = kleiner
        pv = tg['pv']
        r0 = _hyp(p, pv)
        base = max(r0, 40 * self.px())
        self._drag_scale(p, pv, tg, lambda q: 1 + (_hyp(q, pv) - r0) / base, click)

    # --- Auswahl
    def _down_select(self, p, e):
        st, px = self.state, self.px()
        pg, it = st.page(), st.sel_item()
        # 0) Durchmesser-Ziehgriff am äußeren Ende der Randlinie eines ergänzten Gefäßes
        if it and it.get('vprof') and M.num(it.get('dia'), 0) > 0 and not st.sel.get('child'):
            dh = M.dia_handle(it)
            if dh and M.near(p, dh, 8, px):
                prof0 = M.child_by_id(it, it['vprof'])

                def move_dia(q, ev):
                    nd = abs(M.to_local(it, q)['x'] - dh['axL']) / 5      # lokaler Radius in mm -> Ø in cm (r = Ø·5)
                    nd = G.js_round(nd * 10) / 10 if ev.shift else G.js_round(nd * 2) / 2
                    if nd >= 0.5 and abs(nd - it['dia']) > 1e-9:
                        it['dia'] = nd
                        if prof0:
                            M.vessel_core(st, it, prof0)
                    st.drag_hint = t('Rand-Ø {d} cm  (⇧ = 1-mm-Schritte; Wert rechts unter „Gefäß ergänzen“)',
                                     d=M.dec_ui(it['dia'], 1))
                return self._start_drag(move_dia, lambda _q, _e: self.commit())
        # 1) Auswahlrahmen: Drehgriff und Eckgriffe (Größe) – für ein oder mehrere Objekte
        so = st.sel_objs()
        if so and not st.sel.get('child'):
            gb0 = M.sel_bbox(st, so)
            pd = 1.5 * px
            b = {'x0': gb0['x0'] - pd, 'y0': gb0['y0'] - pd, 'x1': gb0['x1'] + pd, 'y1': gb0['y1'] + pd}
            if M.near(p, M.rot_handle_sel(b, px), 8, px):
                return self._drag_rotate(p, M.ref_point(gb0, 4), M.xf_target(st))
            cs = ((b['x0'], b['y0'], gb0['x1'], gb0['y1']), (b['x1'], b['y0'], gb0['x0'], gb0['y1']),
                  (b['x1'], b['y1'], gb0['x0'], gb0['y0']), (b['x0'], b['y1'], gb0['x1'], gb0['y0']))
            for c in cs:
                if M.near(p, {'x': c[0], 'y': c[1]}, 8, px):
                    opp = {'x': c[2], 'y': c[3]}
                    d0 = math.hypot(c[0] - opp['x'], c[1] - opp['y']) or 1
                    return self._drag_scale(p, opp, M.xf_target(st), lambda q: _hyp(q, opp) / d0)
        # 2a) senkrechte Trennlinien
        LV = M.layout(pg)
        for li, lv in enumerate(LV):
            if not lv['y0'] < p['y'] < lv['y1']:
                continue
            cv = M.cols(lv['s'])
            for ci in range(1, len(cv)):
                if abs(p['x'] - cv[ci]['x0']) < 4 * px and not M.hit_object(st, p, px, True):
                    sp = cv[ci]['split']
                    tg, L0 = M.snap_targets_v(st, pg, li, sp), lv

                    def move_v(q, ev, li=li, sp=sp, tg=tg, L0=L0):
                        x = M.snap1(st, q['x'], tg, 'x', L0['y0'], L0['y1'], self.px()) if st.snap else q['x']
                        M.set_split_x(pg, li, sp, x - M.FRAME['x'], not ev.alt)
                    return self._start_drag(move_v, self._up_guides)
        # 2) Sektor-Trennlinien
        L = M.layout(pg)
        for k in range(1, len(L)):
            if (abs(p['y'] - L[k]['y0']) < 4 * px and M.FRAME['x'] - 6 < p['x'] < M.FRAME['x'] + M.FRAME['w'] + 6
                    and not M.hit_object(st, p, px, True)):
                idx, top = k - 1, L[k - 1]['y0']
                tgh = M.snap_targets_h(st, pg, idx)

                def move_h(q, ev):
                    y = (M.snap1(st, q['y'], tgh, 'y', M.FRAME['x'], M.FRAME['x'] + M.FRAME['w'], self.px())
                         if st.snap else q['y'])
                    M.set_sector_height(pg, idx, y - top, not ev.alt)
                return self._start_drag(move_h, self._up_guides)
        # 3) Objekt / Beschriftung
        o = M.hit_object(st, p, px)
        if o:
            on_label = M.on_label(st, o, p, px)
            ids = st.sel['ids']
            if e.shift or e.ctrl:                   # ⇧/Strg+Klick: zur Auswahl hinzufügen bzw. abwählen (ohne Ziehen)
                if o['id'] in ids:
                    ids.remove(o['id'])
                    st.sel['child'] = None
                    self.update()
                    return
                ids.append(o['id'])
            elif o['id'] not in ids:
                st.sel['ids'] = [o['id']]
            st.sel['child'] = None
            st.sel['anchors'] = []
            d = {'last': p, 'moved': False}
            if on_label:
                if not o.get('label'):
                    o['label'] = {'dx': 0, 'dy': 0}

                def move_label(q, _ev):
                    o['label']['dx'] += q['x'] - d['last']['x']
                    o['label']['dy'] += q['y'] - d['last']['y']
                    d['last'] = q
                    d['moved'] = True
                return self._start_drag(move_label, lambda _q, _e: self.commit() if d['moved'] else None)

            return self._drag_objs(p)
        # 4) Rahmenauswahl (⇧/Strg = ergänzen)
        if not e.shift and not e.ctrl:
            st.sel = M.empty_sel()

        def move_marquee(q, _ev):
            self.marquee = {'x0': min(p['x'], q['x']), 'y0': min(p['y'], q['y']),
                            'x1': max(p['x'], q['x']), 'y1': max(p['y'], q['y'])}

        def up_marquee(_q, _ev):
            m, self.marquee = self.marquee, None
            u = self.px()
            if m and (m['x1'] - m['x0'] > 2 * u or m['y1'] - m['y0'] > 2 * u):
                for x in st.page()['objs']:
                    if x.get('hidden'):
                        continue
                    b = M.item_bbox(x, True) if x.get('type') == 'item' else M.obj_bbox(st, x)
                    if (b['x0'] >= m['x0'] and b['x1'] <= m['x1'] and b['y0'] >= m['y0'] and b['y1'] <= m['y1']
                            and x['id'] not in st.sel['ids']):
                        st.sel['ids'].append(x['id'])
        self._start_drag(move_marquee, up_marquee)

    def _up_guides(self, _q=None, _e=None) -> None:
        self.state.guides = None
        self.commit()

    def toggle_snap(self) -> str:
        """Einrasten ein/aus (S); meldet den neuen Zustand über snapChanged."""
        msg = M.toggle_snap(self.state)
        self._toast(msg)
        self.snapChanged.emit(bool(self.state.snap))
        self.update()
        return msg

    def warn_click(self) -> None:
        """Klick auf den Warnknopf: die Warnungen der Reihe nach anwählen (Objekt samt betroffenem Teil), bei Bedarf
        Auswahlwerkzeug und Ansicht nachführen (warnClick im JS). Kreuzen bleibt erlaubt."""
        st = self.state
        if not st.warnings:
            return
        with self._op(False):
            n = len(st.warnings)
            w = st.warnings[st.warn_idx % n]
            st.warn_idx += 1
            o = st.obj_by_id(w['id'])
            if not o:
                M.check_boundaries(st)
                return
            child = {'item': w['id'], 'id': w['ch']} if o.get('type') == 'item' and w.get('ch') else None
            st.sel = {'ids': [w['id']], 'child': child, 'anchors': [], 'seg': None}
            wc = st.sel_child()
            if st.tool not in ('select', 'direct') + (() if wc and wc['ch'].get('gen') else M.XF_TOOLS):
                M.set_tool(st, 'select')
            b = M.obj_bbox(st, o)
            v = self.view
            if (b['x1'] < v['x'] or b['y1'] < v['y'] or b['x0'] > v['x'] + self.width() / v['z']
                    or b['y0'] > v['y'] + self.height() / v['z']):
                self.zoom_to(b)
            self._toast(M.warn_label(st, w) + ('  (%d/%d)' % ((st.warn_idx - 1) % n + 1, n) if n > 1 else ''))

    def delete_selection(self) -> None:
        """Entf: Segment, Ankerpunkte, Teil oder Objekte löschen (wie delSel)."""
        with self._op():
            M.delete_selection(self.state)

    def continue_path(self, item: dict, ch: dict, at_start: bool = False) -> None:
        """Offene Linie mit dem Zeichenstift weiterzeichnen (Knopf „Fortsetzen“ und Klick auf ein Linienende)."""
        with self._op(False):
            self._toast(M.continue_path(self.state, item, ch, at_start))

    def _dbl_select(self, p, _e):
        st, px = self.state, self.px()
        o = M.hit_object(st, p, px)
        if o and o.get('type') == 'item':
            c = M.hit_child(st, o, p, px)
            if c:
                st.sel = {'ids': [o['id']], 'child': {'item': o['id'], 'id': c['id']}, 'anchors': [], 'seg': None}
                M.set_tool(st, 'direct')
        elif o:
            self._after.append(self.textEditRequested.emit)

    # --- Direktauswahl
    def _down_direct(self, p, e):
        st, px = self.state, self.px()
        sc = st.sel_child()
        d = {'last': p, 'moved': False}

        def done(no_panel):
            return lambda _q, _e: self.commit(no_panel) if d['moved'] else None

        if sc and sc['ch'].get('t') == 'path':
            it, c = sc['item'], sc['ch']
            for hs in M.handle_set(st, c):                                  # Griffe (eigene und zugewandte der Nachbarn)
                ai = hs['i']
                if not 0 <= ai < len(c['pts']):
                    continue
                a = c['pts'][ai]
                for kx, ky, qx, qy, show in (('ix', 'iy', 'ox', 'oy', hs['ix']), ('ox', 'oy', 'ix', 'iy', hs['ox'])):
                    if not show:
                        continue
                    hk = (a.get(kx) or 0, a.get(ky) or 0)
                    hq = (a.get(qx) or 0, a.get(qy) or 0)
                    if (hk[0] or hk[1]) and M.near(p, M.to_page(it, {'x': a['x'] + hk[0], 'y': a['y'] + hk[1]}), 6, px):
                        smooth = bool(hq[0] or hq[1]) and abs(hk[0] * hq[1] - hk[1] * hq[0]) < 1e-3 * math.hypot(*hk) * math.hypot(*hq) + 1e-9

                        def move_handle(q, ev, a=a, kx=kx, ky=ky, qx=qx, qy=qy, smooth=smooth):
                            l = M.to_local(it, q)
                            a[kx] = l['x'] - a['x']
                            a[ky] = l['y'] - a['y']
                            d['moved'] = True
                            if smooth and not ev.alt:
                                ol = math.hypot(a.get(qx) or 0, a.get(qy) or 0)
                                nl = math.hypot(a[kx], a[ky]) or 1
                                a[qx] = -a[kx] / nl * ol
                                a[qy] = -a[ky] / nl * ol
                        return self._start_drag(move_handle, done(True))
            for i, a in enumerate(c['pts']):                                # Ankerpunkte
                if M.near(p, M.to_page(it, a), 6, px):
                    if e.alt:                       # Alt: Griffe neu herausziehen (Klick ohne Ziehen = Ecke)
                        st.sel['anchors'] = [i]
                        st.sel['seg'] = None

                        def move_alt(q, _ev, a=a):
                            if not d['moved'] and M.near(q, p, 3, self.px()):
                                return
                            d['moved'] = True
                            l = M.to_local(it, q)
                            a['ox'], a['oy'] = l['x'] - a['x'], l['y'] - a['y']
                            a['ix'], a['iy'] = -a['ox'], -a['oy']

                        def up_alt(_q, _ev, a=a):
                            if not d['moved']:
                                a['ix'] = a['iy'] = a['ox'] = a['oy'] = 0
                            self.commit(True)
                        return self._start_drag(move_alt, up_alt)
                    st.sel['seg'] = None
                    anchors = st.sel['anchors']
                    if e.shift:
                        if i in anchors:
                            anchors.remove(i)
                        else:
                            anchors.append(i)
                    elif i not in anchors:
                        st.sel['anchors'] = [i]

                    # absolut von den Startpositionen aus; der angeklickte Punkt rastet an Punkten, Schnittpunkten und
                    # Linien ein (Alt = frei); die bewegte Linie liefert nur ihre übrigen Punkte
                    a0x, a0y = a['x'], a['y']
                    starts = [(j, c['pts'][j]['x'], c['pts'][j]['y']) for j in st.sel['anchors'] if 0 <= j < len(c['pts'])]

                    def move_anchor(q, ev, ci=i):
                        if not d['moved'] and M.near(q, p, 2, self.px()):
                            return
                        d['moved'] = True
                        sn = M.measure_snap(st, q, self.px(), ev.alt, {'c': c, 'i': ci})
                        st.msnap = sn if sn['kind'] else None
                        L = M.to_local(it, sn['p'])
                        dx, dy = L['x'] - a0x, L['y'] - a0y
                        for j, x0, y0 in starts:
                            c['pts'][j]['x'] = x0 + dx
                            c['pts'][j]['y'] = y0 + dy
                        d['last'] = q

                    def up_anchor(_q, _ev):
                        st.msnap = None
                        if d['moved']:
                            self.commit(True)
                    return self._start_drag(move_anchor, up_anchor)
        if sc and sc['ch'].get('t') == 'path' and not e.alt and not e.shift:   # Segment ziehen = biegen, Klick = wählen
            hs = M.hit_segment(sc['item'], sc['ch'], p, px)
            if hs:
                cc, sit = sc['ch'], sc['item']
                nn = len(cc['pts'])
                s0, s1 = cc['pts'][hs['seg']], cc['pts'][(hs['seg'] + 1) % nn]
                b1, b2, den = M.bend_weights(hs['t'])
                o0 = (s0.get('ox') or 0, s0.get('oy') or 0)
                i1 = (s1.get('ix') or 0, s1.get('iy') or 0)          # nur dieses Segment ändert sich, die Nachbarn bleiben

                def move_bend(q, _ev):
                    if not d['moved'] and M.near(q, p, 3, self.px()):
                        return
                    d['moved'] = True
                    M.bend_segment(s0, s1, o0, i1, (q['x'] - p['x']) / M.isc(sit), (q['y'] - p['y']) / M.isc(sit), b1, b2, den)

                def up_bend(_q, _ev):
                    if not d['moved']:
                        st.sel['seg'] = hs['seg']
                        st.sel['anchors'] = []
                    else:
                        self.commit(True)
                return self._start_drag(move_bend, up_bend)
        if sc and sc['ch'].get('t') == 'img':
            im, iit = sc['ch'], sc['item']
            cen = {'x': im['x'] + im['w'] / 2, 'y': im['y'] + im['h'] / 2}
            if M.near(p, M.rot_handle(iit, im, px)['p'], 8, px):
                l0 = M.to_local(iit, p)
                a0, r0 = math.atan2(l0['y'] - cen['y'], l0['x'] - cen['x']), im.get('rot') or 0

                def move_rot(q, ev):
                    l = M.to_local(iit, q)
                    r = r0 + (math.atan2(l['y'] - cen['y'], l['x'] - cen['x']) - a0) * 180 / math.pi
                    im['rot'] = G.js_round(r / 15) * 15 if ev.shift else G.js_round(r * 10) / 10
                    d['moved'] = True
                return self._start_drag(move_rot, done(False))
            for cn in M.img_corners(im):
                if M.near(p, M.to_page(iit, cn), 7, px):
                    d0 = _hyp(cn, cen) or 1
                    w0, h0 = im['w'], im['h']

                    def move_size(q, _ev):
                        l = M.to_local(iit, q)
                        f = max(0.02, _hyp(l, cen) / d0)
                        im['w'], im['h'] = w0 * f, h0 * f
                        im['x'], im['y'] = cen['x'] - im['w'] / 2, cen['y'] - im['h'] / 2
                        d['moved'] = True
                    return self._start_drag(move_size, done(False))
        # Teil auswählen und verschieben
        objs = st.page()['objs']
        found = None
        for pss in range(2):
            for o in reversed(objs):
                if o.get('type') == 'item':
                    hc = M.hit_child(st, o, p, px)
                    if hc and (pss == 1 or not M.is_vorlage(hc)):
                        found = {'item': o, 'ch': hc}
                        break
            if found:
                break
        if not found and sc and sc['ch'].get('t') == 'path':          # Rahmen aufziehen = Ankerpunkte wählen
            pc, pit, add = sc['ch'], sc['item'], e.shift

            def move_mq(q, _ev):
                self.marquee = {'x0': min(p['x'], q['x']), 'y0': min(p['y'], q['y']),
                                'x1': max(p['x'], q['x']), 'y1': max(p['y'], q['y'])}

            def up_mq(_q, _ev):
                m, self.marquee = self.marquee, None
                u = self.px()
                if not m or (m['x1'] - m['x0'] < 2 * u and m['y1'] - m['y0'] < 2 * u):
                    st.sel['child'] = None
                    st.sel['anchors'] = []
                    st.sel['seg'] = None
                    hh = M.hit_object(st, p, u)
                    st.sel['ids'] = [hh['id']] if hh else []
                    return
                sel_ = list(st.sel['anchors']) if add else []
                for i, a in enumerate(pc['pts']):
                    P = M.to_page(pit, a)
                    if m['x0'] <= P['x'] <= m['x1'] and m['y0'] <= P['y'] <= m['y1'] and i not in sel_:
                        sel_.append(i)
                st.sel['anchors'] = sel_
                st.sel['seg'] = None
            return self._start_drag(move_mq, up_mq)
        if not found:
            st.sel['child'] = None
            st.sel['anchors'] = []
            ho = M.hit_object(st, p, px)
            st.sel['ids'] = [ho['id']] if ho else []
            return
        fit_, fch = found['item'], found['ch']
        if (fch.get('gen') and fit_.get('vprof') == fch['gen'] and fit_.get('mirrorLive') is not False
                and M.child_by_id(fit_, fch['gen'])):             # Gegenseite folgt dem Profil: Profil wählen
            fch = M.child_by_id(fit_, fch['gen'])
            self._toast(t(MIRROR_SELECT_MSG), 5000)
        if not sc or sc['ch'] is not fch:
            st.sel = {'ids': [fit_['id']], 'child': {'item': fit_['id'], 'id': fch['id']}, 'anchors': [], 'seg': None}
            if fch.get('t') == 'path':
                M.style_from_path(st, fch)
        elif not e.shift:
            st.sel['anchors'] = []

        self._drag_child(fit_, fch, p)

    def _dbl_direct(self, p, _e):
        st, px = self.state, self.px()
        sc = st.sel_child()
        if not sc or sc['ch'].get('t') != 'path':
            return
        c, it = sc['ch'], sc['item']
        for i, a in enumerate(c['pts']):
            if M.near(p, M.to_page(it, a), 6, px):
                M.toggle_corner(c, i)
                st.sel['anchors'] = [i]
                return self.commit(True)
        nr = G.nearest(c, M.to_local(it, p))
        if nr['dist'] <= 6 * px / M.isc(it):
            st.sel['anchors'] = [G.insert_point(c, nr['seg'], (nr['t'] - math.floor(nr['t'])) or nr['t'])]
            self.commit(True)

    # --- Punkt hinzufügen / löschen
    def _pt_pick(self, hv) -> bool:
        """Linie zu hv wählen (ptPick); False: nichts getroffen bzw. automatische Gegenseite (Profil gewählt)."""
        st = self.state
        if not hv:
            st.sel = M.empty_sel()
            return False
        st.sel = {'ids': [hv['item']['id']], 'child': {'item': hv['item']['id'], 'id': hv['ch']['id']}, 'anchors': [], 'seg': None}
        M.style_from_path(st, hv['ch'])
        if hv['kind'] == 'gen':
            self._toast(t(MIRROR_SELECT_MSG), 5000)
        return hv['kind'] != 'gen'

    def _down_addpt(self, p, _e):
        st = self.state
        hv = M.pt_hit(st, p, self.px(), False)
        if not self._pt_pick(hv):
            return
        it, c, new = hv['item'], hv['ch'], hv['kind'] == 'add'
        i = G.insert_point(c, hv['seg'], hv['t']) if new else hv['i']
        a, d = c['pts'][i], {'moved': False}
        st.sel['anchors'] = [i]

        def move(q, ev):                            # gleich weiterziehen verschiebt den Punkt
            if not d['moved'] and M.near(q, p, 3, self.px()):
                return
            d['moved'] = True
            sn = M.measure_snap(st, q, self.px(), ev.alt, {'c': c, 'i': i})
            st.msnap = sn if sn['kind'] else None
            l = M.to_local(it, sn['p'])
            a['x'], a['y'] = l['x'], l['y']

        def up(_q, _ev):
            st.msnap = None
            if new or d['moved']:
                self.commit()
        self._start_drag(move, up)

    def _down_delpt(self, p, _e):
        hv = M.pt_hit(self.state, p, self.px(), True)
        if not self._pt_pick(hv) or hv['kind'] != 'remove':
            return
        M.remove_anchor(hv['ch'], hv['i'])
        if len(hv['ch']['pts']) < 2:
            self._toast(t(M.LINE_GONE_MSG))
        self.commit()

    # --- Zeichenstift
    def _down_pen(self, p, e):
        st, px = self.state, self.px()
        now = time.perf_counter() * 1000
        pen = st.pen
        if pen and pen.get('lp') and now - pen.get('t', 0) < DBL_MS and M.near(p, pen['lp'], 5, px):
            M.pen_back(st)
            self._doc_flag = True
            return M.finish_pen(st)
        hv = M.pen_hover(st, p, px)
        if not pen and hv:
            kind = hv['kind']
            if kind == 'continue':                  # offenes Linienende: diese Linie fortsetzen
                self._toast(M.continue_path(st, hv['item'], hv['ch'], hv['end'] == 'start'))
                return
            if kind == 'remove':                    # auf Ankerpunkt der gewählten Linie: Punkt löschen
                M.remove_anchor(hv['ch'], hv['i'])
                st.sel = {'ids': [hv['item']['id']], 'child': {'item': hv['item']['id'], 'id': hv['ch']['id']},
                          'anchors': [], 'seg': None}
                return self.commit()
            if kind == 'add':                       # auf der gewählten Linie: Punkt einfügen
                ni = G.insert_point(hv['ch'], hv['seg'], hv['t'])
                st.sel = {'ids': [hv['item']['id']], 'child': {'item': hv['item']['id'], 'id': hv['ch']['id']},
                          'anchors': [ni], 'seg': None}
                return self.commit()
        it = path = None
        if pen:
            it = st.obj_by_id(pen['item'])
            path = M.child_by_id(it, pen['path']) if it else None
        if path and hv and hv['kind'] == 'join':    # Linienende einer anderen Linie: verbinden
            M.join_paths(it, path, hv)
            self._doc_flag = True
            return M.finish_pen(st)
        if path and path['pts'] and M.near(p, M.to_page(it, path['pts'][-1]), 6, px):
            # letzter Punkt: Klick = Ecke, Ziehen = nur ausgehender Griff
            la, mv = path['pts'][-1], {'v': False}
            st.pen['t'] = now
            st.pen['lp'] = p

            def move_last(q, _ev):
                if not mv['v'] and M.near(q, p, 3, self.px()):
                    return
                mv['v'] = True
                m = M.to_local(it, q)
                la['ox'], la['oy'] = m['x'] - la['x'], m['y'] - la['y']

            def up_last(_q, _ev):
                if not mv['v']:
                    la['ox'] = la['oy'] = 0
            return self._start_drag(move_last, up_last)
        if not path:
            it = M.active_item(st, p)
            path = M.new_path(st, [])
            it['ch'].append(path)
            st.pen = {'item': it['id'], 'path': path['id']}
        if len(path['pts']) >= 2 and M.near(p, M.to_page(it, path['pts'][0]), 7, px):
            path['closed'] = True
            return M.finish_pen(st)
        if e.shift and path['pts']:
            p = M.snap45(M.to_page(it, path['pts'][-1]), p)
        else:                                   # neue Punkte rasten ein (Alt = frei)
            p = M.measure_snap(st, p, px, e.alt, {'c': path, 'i': -1})['p']
        l = M.to_local(it, p)
        a = G.pt(l['x'], l['y'])
        path['pts'].append(a)
        st.pen['t'] = now
        st.pen['lp'] = p

        def move(q, _ev):
            if M.near(q, p, 3, self.px()):
                a['ix'] = a['iy'] = a['ox'] = a['oy'] = 0
                return
            m = M.to_local(it, q)
            a['ox'], a['oy'] = m['x'] - a['x'], m['y'] - a['y']
            a['ix'], a['iy'] = -a['ox'], -a['oy']

        def up(_q, _ev):
            self._doc_flag = True                # Rückgängig-Knopf aktualisieren (updateButtons)
        self._start_drag(move, up)

    # --- Freihand
    def _down_free(self, p, _e):
        st = self.state
        it = M.active_item(st, p)
        st.free = {'pts': [p]}

        def move(q, _ev):
            if not st.free:
                return
            l = st.free['pts'][-1]
            if _hyp(q, l) > 0.6 * self.px():
                st.free['pts'].append(q)

        def up(_q, _ev):
            raw = st.free['pts'] if st.free else []
            st.free = None
            if len(raw) < 3:
                st.cleanup()
                return
            px = self.px()
            closed = len(raw) > 12 and M.near(raw[0], raw[-1], 9, px)
            simp = G.rdp(raw, st.smooth * px)
            if closed:
                simp.pop()
            it['ch'].append(M.new_path(st, G.smooth([M.to_local(it, q) for q in simp], closed, 65), closed))
            self.commit()
        self._start_drag(move, up)

    # --- Linie / Rechteck / Ellipse
    def _shape_down(self, p, make, is_line: bool, e=None):
        st = self.state
        if is_line:                             # Linie: Anfang rastet ein (Alt = frei, wie im JS)
            p = M.measure_snap(st, p, self.px(), bool(e and e.alt))['p']
        it = M.active_item(st, p)
        path = M.new_path(st, [], False)
        a = M.to_local(it, p)
        it['ch'].append(path)

        def move(q, ev):
            tq = q
            if is_line and not ev.shift:        # Ende rastet ein (Alt = frei)
                sn = M.measure_snap(st, q, self.px(), ev.alt, {'c': path, 'i': -1})
                st.msnap = sn if sn['kind'] else None
                tq = sn['p']
            make(path, a, M.to_local(it, M.snap45(p, q) if ev.shift and is_line else tq), ev.shift)

        def up(q, _ev):
            st.msnap = None
            if M.near(q, p, 3, self.px()) and path in it['ch']:
                it['ch'].remove(path)
            self.commit()
        self._start_drag(move, up)

    @staticmethod
    def _mk_line(path, a, b, _sq):
        path['pts'] = [G.pt(a['x'], a['y']), G.pt(b['x'], b['y'])]

    @staticmethod
    def _mk_rect(path, a, b, sq):
        if sq:
            d = max(abs(b['x'] - a['x']), abs(b['y'] - a['y']))
            b = {'x': a['x'] + d * math.copysign(1, (b['x'] - a['x']) or 1),
                 'y': a['y'] + d * math.copysign(1, (b['y'] - a['y']) or 1)}
        path['pts'] = [G.pt(a['x'], a['y']), G.pt(b['x'], a['y']), G.pt(b['x'], b['y']), G.pt(a['x'], b['y'])]
        path['closed'] = True

    @staticmethod
    def _mk_ellipse(path, a, b, sq):
        rx, ry = abs(b['x'] - a['x']) / 2, abs(b['y'] - a['y']) / 2
        if sq:
            rx = ry = max(rx, ry)
            b = {'x': a['x'] + 2 * rx * math.copysign(1, (b['x'] - a['x']) or 1),
                 'y': a['y'] + 2 * ry * math.copysign(1, (b['y'] - a['y']) or 1)}
        path['pts'] = G.ellipse_pts((a['x'] + b['x']) / 2, (a['y'] + b['y']) / 2, rx, ry)
        path['closed'] = True

    def _down_line(self, p, e):
        self._shape_down(p, self._mk_line, True, e)

    def _down_rect(self, p, _e):
        self._shape_down(p, self._mk_rect, False)

    def _down_ellipse(self, p, _e):
        self._shape_down(p, self._mk_ellipse, False)

    # --- Radieren / Schneiden
    def _down_erase(self, p, e):
        st = self.state
        d = {'moved': False}

        def move(q, _ev):
            if not d['moved'] and not M.near(q, p, 3, self.px()):
                d['moved'] = True
            if d['moved']:
                self.marquee = {'x0': min(p['x'], q['x']), 'y0': min(p['y'], q['y']),
                                'x1': max(p['x'], q['x']), 'y1': max(p['y'], q['y']), 'erase': True}

        def up(_q, _ev):
            m, self.marquee = self.marquee, None
            if d['moved'] and m:
                n, msg = M.erase_rect(st, m)
                if msg:
                    self._toast(msg, 5000)
                if n:
                    self.commit()
                else:
                    self._toast(t(M.ERASE_NONE))
                return
            # Klick: Linie hier teilen (Schere), Alt = Segment entfernen
            res = M.erase_click(st, p, self.px(), e.alt)
            if res is None:
                return
            self.commit()
            if res:
                self._toast(res)
        self._start_drag(move, up)

    # --- Text / Füllen
    def _down_text(self, p, _e):
        M.new_text(self.state, p)
        self._after.append(self.textEditRequested.emit)

    def _down_fill(self, p, _e):
        msg, _changed = R.fill_at(self.state, p)
        if msg:
            self._toast(msg)

    # --- Messen (vorübergehende Anzeige: nicht im Dokument, nicht im Verlauf)
    def _down_measure(self, p, e):
        st = self.state
        s0 = M.measure_snap(st, p, self.px(), e.alt)
        a = s0['p']
        st.measure = {'a': a, 'b': a, 'scale': M.measure_scale_at(st, a)}
        d = {'moved': False}

        def move(q, ev):
            if not d['moved'] and not M.near(q, p, 3, self.px()):
                d['moved'] = True
            if not d['moved'] or not st.measure:
                return
            m = M.measure_snap(st, q, self.px(), ev.alt)
            b = m['p']
            if ev.shift:
                b = M.snap45(a, b)
            st.measure['b'] = b
            st.msnap = m if m['kind'] else None

        def up(_q, _ev):
            if not d['moved']:                      # Klick: Länge der Linie unter dem Zeiger
                st.measure = M.measure_hit(st, p, self.px())
            st.msnap = None
        self._start_drag(move, up, ui=True)

    # --- Kalibrieren
    def _calib_click(self, p: dict) -> None:
        st = self.state
        c = st.calib
        it = st.obj_by_id(c.get('item'))
        if not it:
            st.calib = None
            return
        if not c.get('p1'):
            c['p1'] = p
            return
        c['p2'] = p
        self.repaint()
        a, b = M.to_local(it, c['p1']), M.to_local(it, p)
        d = _hyp(a, b)
        st.calib = None
        real = M.num(self._ask_calib_length(M.de(d, 1)), 0)
        if real and real > 0 and d > 0 and M.calibrate_item(it, a, b, real):
            self._toast(M.calib_message(it))
            self.commit()

    # ------------------------------------------------------------------ Zeiger-Ereignisse
    def _ev(self, e) -> _Ev:
        pos, mods = e.position(), e.modifiers()
        return _Ev(pos.x(), pos.y(), bool(mods & Qt.KeyboardModifier.ShiftModifier), bool(mods & Qt.KeyboardModifier.AltModifier),
                   bool(mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier)))

    def _press(self, e) -> None:
        ev = self._ev(e)
        p = self.ev_pt(ev.sx, ev.sy)
        self.cursor_pt = p
        btn = e.button()
        if (btn in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton) or self.space
                or self.state.tool == 'hand'):
            self._pan_drag(ev)
            return
        if btn != Qt.MouseButton.LeftButton:
            return
        with self._op():
            if self.state.calib:
                self._calib_click(p)
            else:
                self._tool_down(p, ev)

    def mousePressEvent(self, e) -> None:
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self._dbl_pending = False
        self._press(e)
        e.accept()

    def mouseDoubleClickEvent(self, e) -> None:
        """Qt liefert den zweiten Klick als Doppelklick: erst wie pointerdown behandeln, dbl nach dem Loslassen."""
        self._press(e)
        self._dbl_pending = e.button() == Qt.MouseButton.LeftButton and not self.space
        e.accept()

    def mouseMoveEvent(self, e) -> None:
        ev = self._ev(e)
        p = self.ev_pt(ev.sx, ev.sy)
        self.cursor_pt = p
        self.cursorMoved.emit(p['x'], p['y'])
        if self.drag:
            pan = self.drag.get('pan') or self.drag.get('ui')
            with self._op(not pan):
                self.drag['move'](p, ev)
        elif self.state.tool == 'measure':            # Messen: Einrastpunkt unter dem Zeiger zeigen
            ms = M.measure_snap(self.state, p, self.px(), ev.alt)
            self.state.msnap = ms if ms['kind'] else None
            self.update()
        elif self.state.tool in ('pen', 'line'):      # Einrastmarke; Zeichenstift: Hinweis, was ein Klick bewirkt
            st = self.state
            excl = None
            if st.pen:
                pit = st.obj_by_id(st.pen['item'])
                excl = {'c': M.child_by_id(pit, st.pen['path']) if pit else None, 'i': -1}
            ps0 = M.measure_snap(st, p, self.px(), ev.alt, excl)
            hv = M.pen_hover(st, p, self.px())
            st.msnap = ps0 if ps0['kind'] and not hv else None
            ph = t(M.PEN_HINT[hv['kind']]) if hv and st.tool == 'pen' and not st.calib else None
            if ph != self._pen_hint:
                self._pen_hint = ph
                self._sync(False, doc=False)
            else:
                self.update()
        elif self.state.tool in M.PT_TOOLS and not self.state.calib:      # Hinweis, was ein Klick bewirkt
            hv = M.pt_hit(self.state, p, self.px(), self.state.tool == 'delpt')
            ph = t(M.PT_HINT[hv['kind']]) if hv and hv['kind'] in M.PT_HINT else None
            if ph != self._pen_hint:
                self._pen_hint = ph
                self._sync(False, doc=False)
            else:
                self.update()
        elif self.state.pen or self.state.calib:
            self.update()
        e.accept()

    def mouseReleaseEvent(self, e) -> None:
        ev = self._ev(e)
        p = self.ev_pt(ev.sx, ev.sy)
        self._end_drag(p, ev)
        if self._dbl_pending:
            self._dbl_pending = False
            if e.button() == Qt.MouseButton.LeftButton and not self.state.calib:
                self._tool_dbl(p, ev)
        e.accept()

    def contextMenuEvent(self, e) -> None:
        e.accept()

    def wheelEvent(self, e) -> None:
        ad = e.angleDelta()
        dy, dx = -ad.y() * 100 / 120, -ad.x() * 100 / 120      # wie deltaY/deltaX im Browser
        if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.view['x'] += (dy or dx) / self.view['z']
            self._apply_view()
        else:
            pos = e.position()
            self.zoom_at(math.pow(1.0016, -dy), pos.x(), pos.y())
        e.accept()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._apply_view()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        if not self._fitted:
            self.fit()

    # ------------------------------------------------------------------ Tastatur
    def keyPressEvent(self, e) -> None:
        mods = e.modifiers()
        key, st = e.key(), self.state
        K = Qt.Key
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        if mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier):
            if key in (K.Key_Left, K.Key_Right, K.Key_Up, K.Key_Down) and st.sel_objs() and not st.sel_child():
                return self.transform_key(key, shift)
            return e.ignore()                       # übrige Strg-Kürzel gehören dem Hauptfenster
        if key == K.Key_Backspace:
            return self.undo()
        if key == K.Key_Delete:
            with self._op():
                M.delete_selection(st)
            return
        if key in (K.Key_Return, K.Key_Enter):
            if st.pen:
                self.finish_pen()
            return
        if key == K.Key_Escape:
            if st.measure:                          # Messung verwerfen (nur Anzeige)
                with self._op(False):
                    st.measure = None
                    st.msnap = None
                return
            with self._op():
                if st.calib:
                    st.calib = None
                elif st.pen:
                    M.finish_pen(st)
                else:
                    st.sel = M.empty_sel()
            return
        if key == K.Key_Space:
            if not self.space and not e.isAutoRepeat():
                self.space = True
                self._apply_cursor()
            return
        if key in (K.Key_Left, K.Key_Right, K.Key_Up, K.Key_Down):
            return self._nudge(key, 1 if shift else 0.1)
        if mods & Qt.KeyboardModifier.AltModifier:
            return e.ignore()                       # Alt+Buchstabe = Menü
        text = (e.text() or '').lower()
        if not text and K.Key_A <= key <= K.Key_Z:
            text = chr(ord('a') + key - K.Key_A)
        if text in ('+', '=') or key in (K.Key_Plus, K.Key_Equal):
            return self.zoom_by(1.25)
        if text == '-' or key == K.Key_Minus:
            return self.zoom_by(0.8)
        if text == 'n':
            with self._op():
                self._toast(M.new_item(st))
            return
        if text == 'o':
            with self._op():
                self._toast(M.toggle_vorlagen(st))
                self._last_sel = None               # Panel neu aufbauen lassen
            return
        if text == 'f':
            return self.zoom_selection()
        if text == 's':
            self.toggle_snap()
            return
        if text in M.KEYTOOLS:
            return self.set_tool(M.KEYTOOLS[text])
        e.ignore()

    def keyReleaseEvent(self, e) -> None:
        if e.key() == Qt.Key.Key_Space and not e.isAutoRepeat():
            self.space = False
            self._apply_cursor()
            return
        e.ignore()

    def focusOutEvent(self, e) -> None:
        if self.space:
            self.space = False
            self._apply_cursor()
        super().focusOutEvent(e)

    def transform_key(self, key, shift: bool = False) -> None:
        """Strg+←/→: Auswahl um ∓15° drehen (⇧ 1°); Strg+↑/↓: vergrößern/verkleinern um 10 % (⇧ 1 %)."""
        K = Qt.Key
        with self._op():
            if key in (K.Key_Left, K.Key_Right):
                M.rotate_sel(self.state, (-1 if key == K.Key_Left else 1) * (1 if shift else 15))
            else:
                M.scale_sel(self.state, (1.01 if shift else 1.1) if key == K.Key_Up else (1 / 1.01 if shift else 1 / 1.1))
            self._doc_flag = True

    def _nudge(self, key, d: float) -> None:
        K = Qt.Key
        dx = -d if key == K.Key_Left else d if key == K.Key_Right else 0
        dy = -d if key == K.Key_Up else d if key == K.Key_Down else 0
        st = self.state
        sc = st.sel_child()
        if sc and (st.tool == 'direct' or st.tool in M.PT_TOOLS or (st.tool in M.XF_TOOLS and not sc['ch'].get('gen'))):
            s, c = M.isc(sc['item']), sc['ch']
            if c.get('t') == 'img':
                c['x'] += dx / s
                c['y'] += dy / s
            else:
                pts = c['pts']
                sel = [pts[i] for i in st.sel['anchors'] if 0 <= i < len(pts)] if st.sel['anchors'] else pts
                for a in sel:
                    a['x'] += dx / s
                    a['y'] += dy / s
        else:
            for o in st.sel_objs():
                o['x'] += dx
                o['y'] += dy
        self.commit(st.tool == 'direct')            # Leiste (Transformieren: X/Y) neu aufbauen, außer bei der Direktauswahl

    # ------------------------------------------------------------------ Drag & Drop
    @staticmethod
    def _drop_paths(e) -> list:
        md = e.mimeData()
        if not md or not md.hasUrls():
            return []
        return [u.toLocalFile() for u in md.urls() if u.isLocalFile() and u.toLocalFile()]

    def dragEnterEvent(self, e) -> None:
        if self._drop_paths(e):
            self._dropping = True
            self.update()
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e) -> None:
        if self._dropping:
            e.acceptProposedAction()

    def dragLeaveEvent(self, _e) -> None:
        self._dropping = False
        self.update()

    def dropEvent(self, e) -> None:
        self._dropping = False
        self.update()
        files = self._drop_paths(e)
        if not files:
            return e.ignore()
        pos = e.position()
        at = self.ev_pt(pos.x(), pos.y())
        e.acceptProposedAction()
        QTimer.singleShot(0, lambda: self.handle_drop(files, at))      # Dialoge erst nach dem Drop öffnen

    def handle_drop(self, files: list, at: dict | None = None) -> None:
        """Abgelegte Dateien: *.json -> projectDropped, *.dxf/*.dwg -> dxfDropped, sonst Rolle erfragen und Bilder importieren."""
        if not files:
            return
        if files[0].lower().endswith('.json'):
            self.projectDropped.emit(files[0])
            return
        cad = [f for f in files if f.lower().endswith(('.dxf', '.dwg'))]          # CAD-Zeichnungen (wie importDxf im Browser)
        imgs = [f for f in files if not f.lower().endswith(('.dxf', '.dwg'))]
        for f in cad:
            self.dxfDropped.emit(f)
        if not imgs:
            return
        role = self._ask_role(len(imgs))
        if role:
            self.import_files(imgs, role, at)
