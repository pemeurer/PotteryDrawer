"""Darstellung mit QPainter (Bildschirm und Rasterexport), SVG-Export, Textmaße, Flutfüllung.

Der QPainter muss so eingerichtet sein, dass 1 Einheit = 1 mm auf der Tafel ist. Text wird immer als
Vektorpfad (QPainterPath.addText mit einer Referenzschrift von 1000 px) gezeichnet und mit denselben
Schriftmetriken gemessen – scharf bei jedem Zoom und unabhängig von Bildschirm-dpi.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

import numpy as np
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontDatabase, QFontMetricsF, QGuiApplication, QImage,
                           QImageReader, QPainter, QPainterPath, QPen, QPolygonF, QTransform)

from . import geom as G
from . import model as M
from .imaging import bytes_from_data_url

PT = M.PT
PAGE = M.PAGE
FRAME = M.FRAME
INK = M.INK
SZ = M.SZ
REF_PX = 1000            # Referenz-Schriftgröße (px = Pfadeinheiten) für Pfade und Metriken
LINE_H = 1.2             # Zeilenabstand mehrzeiliger Texte (× Schriftgröße)
GENERIC = {'sans-serif': 'Arial', 'serif': 'Times New Roman', 'monospace': 'Courier New',
           'cursive': 'Comic Sans MS', 'fantasy': 'Impact', 'system-ui': 'Segoe UI'}
FALLBACK_FAMILY = 'Arial'


# ---------- Zahlen wie im JS ----------
def _n(v) -> str:
    """r3 + JS-Zahlformat (für SVG-Attribute)."""
    return G.js_str(M.r3(v))


def _s(v) -> str:
    """JS String(v) für Zahlen/Text."""
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return G.js_str(v)
    return '' if v is None else str(v)


def qcolor(c, default: str = INK) -> QColor:
    """CSS-Farbtext -> QColor (ungültig -> default)."""
    q = QColor(str(c)) if c else QColor()
    return q if q.isValid() else QColor(default)


# ---------- Schriften ----------
_families_lc: dict | None = None


def _installed() -> dict:
    global _families_lc
    if _families_lc is None:
        fams = {f.lower(): f for f in QFontDatabase.families()} if QGuiApplication.instance() else {}
        if not fams:
            return {}
        _families_lc = fams
    return _families_lc


def parse_families(css: str) -> list:
    """"'Helvetica Neue', Helvetica, Arial, sans-serif" -> ['Helvetica Neue', 'Helvetica', 'Arial', 'sans-serif']."""
    out = []
    for part in str(css or '').split(','):
        n = part.strip().strip('"\'').strip()
        if n:
            out.append(n)
    return out


@lru_cache(maxsize=256)
def resolve_families(css: str) -> tuple:
    """Alle installierten Familien einer CSS-font-family-Liste in ihrer Reihenfolge (generische Namen -> Arial/
    Times New Roman/Courier New), zuletzt FALLBACK_FAMILY. Fehlen der ersten Schrift Zeichen (z. B. Griechisch),
    nimmt Qt sie wie der Browser aus der nächsten Familie der Liste."""
    inst = _installed()
    out = []
    for n in parse_families(css):
        f = inst.get((GENERIC.get(n.lower()) or n).lower())
        if f and f not in out:
            out.append(f)
    fb = inst.get(FALLBACK_FAMILY.lower(), FALLBACK_FAMILY)
    if fb not in out:
        out.append(fb)
    return tuple(out)


def resolve_family(css: str) -> str:
    """Erste installierte Familie aus einer CSS-font-family-Liste (für Anzeige und Dialoge)."""
    return resolve_families(css)[0]


def _families_font(families) -> QFont:
    fams = [families] if isinstance(families, str) else list(families)
    f = QFont(fams[0])
    f.setFamilies(fams)
    return f


def resolve_font(css_family: str, size_pt: float = 10, bold: bool = False, italic: bool = False) -> QFont:
    """QFont (Punktgröße size_pt, für UI-Zwecke). Zum Zeichnen in mm-Koordinaten draw_text/text_path benutzen."""
    f = _families_font(resolve_families(css_family or M.FONTS[0][1]))
    f.setPointSizeF(max(0.1, float(size_pt)))
    f.setBold(bool(bold))
    f.setItalic(bool(italic))
    f.setKerning(True)
    return f


@lru_cache(maxsize=128)
def _ref_font(family, bold: bool, italic: bool) -> QFont:
    """family: Familienname oder Tupel von Familien (resolve_families)."""
    f = _families_font(family)
    f.setPixelSize(REF_PX)
    f.setBold(bold)
    f.setItalic(italic)
    f.setKerning(True)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    f.setStyleStrategy(QFont.StyleStrategy.PreferOutline)
    return f


@lru_cache(maxsize=128)
def _ref_metrics(family: str, bold: bool, italic: bool) -> tuple:
    m = QFontMetricsF(_ref_font(family, bold, italic))
    return m.ascent(), m.descent()


@lru_cache(maxsize=8192)
def _line_geom(family: str, bold: bool, italic: bool, text: str) -> tuple:
    """(QPainterPath der Zeile bei REF_PX, Grundlinie y=0, x ab 0; Vorschubbreite in REF_PX)."""
    f = _ref_font(family, bold, italic)
    path = QPainterPath()
    if text:
        path.addText(0, 0, f, text)
    adv = QFontMetricsF(f).horizontalAdvance(text) if text else 0.0
    return path, adv


def _font_args(o: dict, doc_font: str) -> tuple:
    return resolve_families(o.get('font') or doc_font or M.FONTS[0][1]), bool(o.get('bold')), bool(o.get('italic'))


def _lines(text) -> list:
    return str(text if text is not None else '').split('\n')


def _layout_lines(o: dict, doc_font: str) -> list:
    """[(path_ref, k, x_left, y_baseline, width_mm)] je Zeile; k = mm je Referenzeinheit."""
    fam, b, i = _font_args(o, doc_font)
    fs = (o.get('size') or 7) * PT
    k = fs / REF_PX
    al = o.get('align') or 'start'
    lines = _lines(o.get('text'))
    multi = len(lines) > 1
    out = []
    for n, line in enumerate(lines):
        if multi and not line:
            line = ' '                      # wie <tspan> mit ' ' im JS
        path, adv = _line_geom(fam, b, i, line)
        w = adv * k
        x = o['x'] - (w / 2 if al == 'middle' else (w if al == 'end' else 0))
        out.append((path, k, x, o['y'] + n * fs * LINE_H, w))
    return out


def text_rect_doc(o: dict, doc_font: str) -> QRectF:
    """Text-Box (Seiten-mm) wie SVG getBBox: Vorschubbreite × (Oberlänge+Unterlänge) je Zeile, vereinigt."""
    fam, b, i = _font_args(o, doc_font)
    asc, desc = _ref_metrics(fam, b, i)
    r = None
    for _path, k, x, y, w in _layout_lines(o, doc_font):
        lr = QRectF(x, y - asc * k, w, (asc + desc) * k)
        r = lr if r is None else r.united(lr)
    return r if r is not None else QRectF(o['x'], o['y'], 0, 0)


def _doc_font_of(state) -> str:
    return (state.doc.get('font') if state is not None else None) or M.FONTS[0][1]


def text_rect(state, obj: dict) -> QRectF:
    """Box eines Textobjekts in Seiten-mm."""
    return text_rect_doc(obj, _doc_font_of(state))


def label_rect(state, item: dict, page: dict | None = None) -> QRectF | None:
    """Box der Fundbeschriftung in Seiten-mm oder None (keine Beschriftung). page: Tafel (Std.: aktuelle)."""
    lo = M.label_obj(page if page is not None else state, item)
    if not lo:
        return None
    return text_rect_doc(lo, _doc_font_of(state))


def rect_to_bbox(r: QRectF) -> dict:
    return {'x0': r.left(), 'y0': r.top(), 'x1': r.right(), 'y1': r.bottom()}


def _bbox_provider(t: dict, doc_font: str) -> dict | None:
    if QGuiApplication.instance() is None:
        return None
    return rect_to_bbox(text_rect_doc(t, doc_font))


def install_text_metrics() -> None:
    """Setzt model.text_bbox_provider (geschieht beim Import automatisch)."""
    M.text_bbox_provider = _bbox_provider


install_text_metrics()


def text_path(o: dict, doc_font: str) -> QPainterPath:
    """Gesamter Text als Pfad in Seiten-mm (z. B. für Treffertests oder Umrisse)."""
    out = QPainterPath()
    for path, k, x, y, _w in _layout_lines(o, doc_font):
        out.addPath(QTransform(k, 0, 0, k, x, y).map(path))
    rot = _text_rot(o)
    if rot:
        tr = QTransform()
        tr.translate(o['x'], o['y'])
        tr.rotate(rot)
        tr.translate(-o['x'], -o['y'])
        out = tr.map(out)
    return out


def draw_text_obj(p: QPainter, o: dict, doc_font: str) -> None:
    """Textobjekt (oder Beschriftung als Text-dict) zeichnen."""
    brush = QBrush(qcolor(o.get('color') or INK))
    rot = _text_rot(o)
    if rot:                                     # wie transform="rotate(r x y)" im SVG
        p.save()
        p.translate(M.r3(o['x']), M.r3(o['y']))
        p.rotate(M.r3(rot))
        p.translate(-M.r3(o['x']), -M.r3(o['y']))
    for path, k, x, y, _w in _layout_lines(o, doc_font):
        if path.isEmpty():
            continue
        p.save()
        p.translate(x, y)
        p.scale(k, k)
        p.fillPath(path, brush)
        p.restore()
    if rot:
        p.restore()


def _text_rot(o: dict) -> float:
    r = o.get('rot')
    return r if isinstance(r, (int, float)) and not isinstance(r, bool) and r else 0


def draw_text(p: QPainter, x: float, y: float, text: str, size_pt: float, font_css: str,
              bold: bool = False, italic: bool = False, align: str = 'start', color: str = INK) -> None:
    draw_text_obj(p, {'x': x, 'y': y, 'text': text, 'size': size_pt, 'bold': bold, 'italic': italic,
                      'align': align, 'font': font_css, 'color': color}, font_css)


# ---------- Bilder ----------
def ensure_image(asset: M.Asset) -> QImage:
    """Data-URL einmal dekodieren (QImage, ARGB32_Premultiplied), in asset.cache ablegen, width/height füllen."""
    img = asset.cache
    if isinstance(img, QImage) and not img.isNull():
        return img
    img = QImage()
    try:
        raw = bytes_from_data_url(asset.data_url)
    except Exception:
        raw = b''
    if raw:
        try:
            QImageReader.setAllocationLimit(0)
        except Exception:
            pass
        ba = QByteArray(raw)
        buf = QBuffer(ba)
        buf.open(QIODevice.OpenModeFlag.ReadOnly)
        rd = QImageReader(buf)
        rd.setAutoTransform(True)
        img = rd.read()
        buf.close()
        if img.isNull():                      # Ersatz: Pillow
            try:
                import io
                from PIL import Image
                Image.MAX_IMAGE_PIXELS = None
                pim = Image.open(io.BytesIO(raw)).convert('RGBA')
                data = pim.tobytes('raw', 'RGBA')
                img = QImage(data, pim.width, pim.height, pim.width * 4, QImage.Format.Format_RGBA8888).copy()
            except Exception:
                img = QImage()
    if not img.isNull() and img.format() != QImage.Format.Format_ARGB32_Premultiplied:
        img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    asset.cache = img
    asset.mips = []
    if not img.isNull():
        asset.width, asset.height = img.width(), img.height()
    return img


def image_for_width(asset: M.Asset, dev_w: float) -> QImage:
    """Bild in passender Auflösung (halbierte Stufen, gecacht) für dev_w Gerätepixel Breite."""
    img = ensure_image(asset)
    if img.isNull() or dev_w <= 0:
        return img
    mips = getattr(asset, 'mips', None)
    if mips is None:
        mips = asset.mips = []
    cur = img
    lvl = 0
    while cur.width() / 2 >= dev_w and cur.width() > 64 and cur.height() > 64:
        if lvl >= len(mips):
            mips.append(cur.scaled(max(1, cur.width() // 2), max(1, cur.height() // 2),
                                   Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation))
        cur = mips[lvl]
        lvl += 1
    return cur


def _dev_scale(p: QPainter) -> float:
    t = p.worldTransform()
    return math.sqrt(abs(t.determinant())) or 1.0


def draw_image_child(p: QPainter, state, c: dict, export: bool) -> None:
    """Bildteil in lokalen Fund-mm zeichnen (Drehung um die Mitte, Spiegelung, Deckkraft; Vorzeichnung am
    Bildschirm multiplizierend)."""
    asset = state.assets.get(c.get('asset'))
    if not asset:
        return
    w, h = float(c.get('w') or 0), float(c.get('h') or 0)
    if w <= 0 or h <= 0:
        return
    p.save()
    cx, cy = c['x'] + w / 2, c['y'] + h / 2
    if c.get('rot'):
        p.translate(cx, cy)
        p.rotate(c['rot'])
        p.translate(-cx, -cy)
    if c.get('flip'):
        p.translate(cx, 0)
        p.scale(-1, 1)
        p.translate(-cx, 0)
    op = c.get('opacity')
    if op is not None and op < 1:
        p.setOpacity(p.opacity() * max(0.0, float(op)))
    if not export and c.get('role') == 'vorlage':
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
    img = image_for_width(asset, w * _dev_scale(p))
    if not img.isNull():
        p.drawImage(QRectF(c['x'], c['y'], w, h), img, QRectF(0, 0, img.width(), img.height()))
    p.restore()


# ---------- Pfade ----------
def path_to_qpath(c: dict) -> QPainterPath:
    """Pfad-Kind -> QPainterPath (lokale mm, Füllregel gerade/ungerade)."""
    qp = QPainterPath()
    qp.setFillRule(Qt.FillRule.OddEvenFill)
    pts = c.get('pts') or []
    if not pts:
        return qp
    qp.moveTo(pts[0]['x'], pts[0]['y'])
    for a, c1, c2, b in G.segments(c):
        if a['x'] == c1['x'] and a['y'] == c1['y'] and c2['x'] == b['x'] and c2['y'] == b['y']:
            qp.lineTo(b['x'], b['y'])
        else:
            qp.cubicTo(c1['x'], c1['y'], c2['x'], c2['y'], b['x'], b['y'])
    if c.get('closed'):
        qp.closeSubpath()
    return qp


def stroke_pen(c: dict, s: float) -> QPen | None:
    """Stift für ein Pfad-Kind im Fundmaßstab s (Breite in lokalen mm = width_pt*PT/s), None ohne Kontur."""
    st = c.get('stroke')
    if not st or st == 'none':
        return None
    w = M.r3((c.get('width') or 0.5) * PT / s)
    if w <= 0:
        w = 1e-4
    pen = QPen(qcolor(st))
    pen.setWidthF(w)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    dash = c.get('dash')
    pen.setCapStyle(Qt.PenCapStyle.RoundCap if dash == 'dotted' else Qt.PenCapStyle.FlatCap)
    if dash == 'dashed':
        pen.setDashPattern([max(M.r3(1.3 / s), 1e-4) / w, max(M.r3(0.9 / s), 1e-4) / w])
    elif dash == 'dotted':
        pen.setDashPattern([max(M.r3(0.01 / s), 1e-4) / w, max(M.r3(0.7 / s), 1e-4) / w])
    return pen


CLIP_BIG = 100000


def clip_rect(c: dict) -> QRectF | None:
    """clipX eines Profils (über die Symmetrieachse hinausragender Teil wird ausgeblendet) als Rechteck in lokalen mm."""
    cx = c.get('clipX')
    if not isinstance(cx, dict) or not isinstance(cx.get('x'), (int, float)):
        return None
    X, B = M.r3(cx['x']), CLIP_BIG
    if cx.get('side') == 'right':
        return QRectF(X, -B, B, 2 * B)
    return QRectF(-B, -B, X + B, 2 * B)


def draw_path_child(p: QPainter, c: dict, s: float) -> None:
    if not c.get('pts'):
        return
    qp = path_to_qpath(c)
    cr = clip_rect(c)
    if cr is not None:
        p.save()
        cx = c['clipX']
        if cx.get('rot'):           # mitgedrehte Schnittkante (gedrehtes Gefäß)
            tr = QTransform()
            tr.translate(cx['x'], cx.get('y') or 0)
            tr.rotate(cx['rot'])
            tr.translate(-cx['x'], -(cx.get('y') or 0))
            pp = QPainterPath()
            pp.addPolygon(tr.map(QPolygonF(cr)))
            p.setClipPath(pp, Qt.ClipOperation.IntersectClip)
        else:
            p.setClipRect(cr, Qt.ClipOperation.IntersectClip)
    fill = c.get('fill')
    if fill and fill != 'none':
        p.fillPath(qp, QBrush(qcolor(fill)))
    pen = stroke_pen(c, s)
    if pen:
        p.strokePath(qp, pen)
    if cr is not None:
        p.restore()


# ---------- Tafel ----------
def _hints(p: QPainter) -> None:
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)


def _frame_pen(w: float | None = None) -> QPen:
    pen = QPen(QColor(INK))
    pen.setWidthF(M.r3(0.4 * PT) if w is None else w)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    return pen


def measure(state, s: str, size_pt: float, font: str | None = None) -> float:
    """Breite eines Textes in mm (wie measure() im JS: Vorschubbreite, normale Strichstärke)."""
    fam = resolve_families(font or _doc_font_of(state))
    _path, adv = _line_geom(fam, False, False, s)
    return adv * size_pt * PT / REF_PX


def wrap_lines(state, s: str, max_w: float, size_pt: float, font: str | None = None) -> list:
    """Absätze an Leerzeichen so umbrechen, dass jede Zeile höchstens max_w mm breit ist (wrapText im JS)."""
    lines = []
    for para in str(s).split('\n'):
        cur = ''
        for w in re.split(r' +', para):
            t = cur + ' ' + w if cur else w
            if cur and measure(state, t, size_pt, font) > max_w:
                lines.append(cur)
                cur = w
            else:
                cur = t
        lines.append(cur)
    return lines


def _t(x, y, s, size, align='start', bold=False, font=None, explicit=False) -> tuple:
    """Text-Baustein: ('text', x, y, text, pt, Ausrichtung start/middle/end, fett, CSS-Schrift oder None = Tafelschrift,
    text-anchor auch bei 'start' ausschreiben)."""
    return ('text', x, y, s, size, align, bold, font, explicit)


def scale_bar_ops(state, cx: float, y: float, sc: str) -> list:
    """Maßstabsleiste: runde Länge (cm), die auf dem Papier etwa 32 mm lang ist (scaleBarMarkup im JS)."""
    s = M.parse_scale(sc)
    st = M.ST(state)
    best = None
    for cm in (1, 2, 3, 4, 5, 10, 20, 25, 50, 100):
        ln = cm * 10 * s
        d = abs(ln - 32)
        if 12 <= ln <= 70 and (best is None or d < best['d']):
            best = {'cm': cm, 'len': ln, 'd': d}
    if best is None:
        best = {'cm': 1, 'len': 10 * s}
    x0, x1, tk = cx - best['len'] / 2, cx + best['len'] / 2, 1.1
    polys = [[(x0, y - tk), (x0, y), (x1, y), (x1, y - tk)], [(cx, y), (cx, y - tk * 0.7)]]
    d = ('M' + _n(x0) + ' ' + _n(y - tk) + 'V' + _n(y) + 'H' + _n(x1) + 'V' + _n(y - tk) + 'M' + _n(cx) + ' ' + _n(y) + 'V' +
         _n(y - tk * 0.7))
    return [('path', d, polys, M.r3(0.4 * PT)),
            _t(x0, y - tk - 0.9, '0', st['labelSize'], 'middle'),
            _t(x1, y - tk - 0.9, M.tp('{n} cm', {'n': M.dec_p(M.de(best['cm'], 1), state)}, state), st['labelSize'], 'middle')]


def page_ops(state, pg: dict, bg: bool = True) -> list:
    """Bausteine der Tafel (Hintergrund, Kopfzeile, Sektortitel, Linien, Maßstabsangaben/-leisten, Unterschrift) –
    gemeinsame Grundlage für Bildschirm, Rasterexport und SVG (pageMarkup im JS)."""
    ops = []
    st = M.ST(state)
    if bg is not False:
        ops.append(('bg',))
    num = pg.get('number')
    try:                                    # wie num % 2 im JS: keine Zahl (NaN) -> rechts
        nf = float(num if num is not None else 0)
        even = math.isfinite(nf) and int(nf) % 2 == 0
        odd = math.isfinite(nf) and abs(int(nf) % 2) == 1
        left = odd if (state.doc or {}).get('headerAuto') == 'evenRight' else even      # projektweite Automatik
    except (TypeError, ValueError):
        left = False
    side = pg.get('headerSide')             # vom Nutzer festgelegt: 'left' / 'right', sonst automatisch
    if side in ('left', 'right'):
        left = side == 'left'
    ox, oa = (FRAME['x'], 'start') if left else (FRAME['x'] + FRAME['w'], 'end')
    if st.get('header') == 'tafel':
        ops.append(_t(ox, 17.6, M.tp('Tafel {n}', {'n': num}, state), st.get('headerSize') or SZ['tafel'], oa, True))
    elif st.get('header') == 'running':
        if st.get('runTitle'):
            ops.append(_t(PAGE['w'] / 2, 17.6, st['runTitle'], st.get('headerSize'), 'middle', False, st.get('capFont')))
        ops.append(_t(ox, 17.6, M.tp('Tafel {n}', {'n': num}, state), st.get('headerSize'), oa, False, st.get('capFont')))
    fr = pg.get('showFrame')
    for i, l in enumerate(M.layout(pg)):
        for c in M.cols(l['s']):
            y = l['y0']
            if st.get('titles'):
                if c.get('heading'):
                    ops.append(_t(c['x0'] + 2.6, y + 6.6, c['heading'], SZ['heading']))
                    y += 5.2
                if c.get('title'):
                    ops.append(_t(c['x0'] + 2.6, y + 5.2, c['title'], SZ['title']))
            if c['split'] is not None and fr and st.get('vlines'):
                ops.append(('line', c['x0'], l['y0'], c['x0'], l['y1']))
        if i > 0 and fr and st.get('hlines'):
            ops.append(('line', FRAME['x'], l['y0'], FRAME['x'] + FRAME['w'], l['y0']))
    if fr and st.get('frame'):
        ops.append(('rect', FRAME['x'], FRAME['y'], FRAME['w'], FRAME['h']))
    info = M.si(pg)
    if not info['uniform']:
        for c in info['cells']:
            if not c['items']:
                continue
            if st.get('scaleBar'):
                ops += scale_bar_ops(state, (c['x0'] + c['x1']) / 2, c['y1'] - 3, c['scale'])
            else:
                ph = M.scale_phrase(c['items'], c['scale'])
                ops.append(_t((c['x0'] + c['x1']) / 2, c['y1'] - 2.4, M.cap1(ph, state) if st.get('capMode') == 'bjb' else ph,
                              SZ['tafel'], 'middle'))
    elif st.get('scaleBar') and info['all']:
        ops += scale_bar_ops(state, PAGE['w'] / 2, FRAME['y'] + FRAME['h'] - 3, info['R'])
    cap = M.caption_text(pg)
    if cap:
        al = st.get('capAlign')
        x = PAGE['w'] / 2 if al == 'middle' else FRAME['x']
        size = st.get('capSize')
        lh = size * PT * 1.25
        for k, line in enumerate(wrap_lines(state, cap, FRAME['w'], size, st.get('capFont'))):
            ops.append(_t(x, FRAME['y'] + FRAME['h'] + 6.6 + k * lh, line, size, al if al in ('middle', 'end') else 'start',
                          False, st.get('capFont')))
    return ops


def label_ops(state, pg: dict, item: dict) -> list:
    """Fundnummer (mit Maßstab) und Radius-Angabe eines Fundes (labelMarkup im JS)."""
    ops = []
    st = M.ST(state)
    t = M.label_text(pg, item)
    if t:
        p = M.label_pos(item, state)
        ops.append(_t(p['x'], p['y'], t, st.get('labelSize'), p['a'], explicit=True))
    if M.shows_radius(item, state):
        r = M.radius_pos(item, state)
        ops.append(_t(r['x'], r['y'], M.radius_text(item, state), st.get('radiusSize') or 6, 'middle'))
    return ops


def paint_ops(p: QPainter, state, ops: list) -> None:
    font = _doc_font_of(state)
    for op in ops:
        k = op[0]
        if k == 'bg':
            p.fillRect(QRectF(0, 0, PAGE['w'], PAGE['h']), QColor('#ffffff'))
        elif k == 'text':
            _k, x, y, s, size, al, bold, f, _e = op
            draw_text(p, x, y, s, size, f or font, bold=bold, align=al)
        elif k == 'line':
            p.setPen(_frame_pen())
            p.drawLine(QPointF(op[1], op[2]), QPointF(op[3], op[4]))
        elif k == 'rect':
            p.setPen(_frame_pen())
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(op[1], op[2], op[3], op[4]))
        elif k == 'path':
            p.setPen(_frame_pen(op[3]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for poly in op[2]:
                p.drawPolyline(QPolygonF([QPointF(a, b) for a, b in poly]))


def ops_markup(state, ops: list) -> str:
    m = ''
    lw = _n(0.4 * PT)
    for op in ops:
        k = op[0]
        if k == 'bg':
            m += '<rect x="0" y="0" width="' + _s(PAGE['w']) + '" height="' + _s(PAGE['h']) + '" fill="#fff"/>'
        elif k == 'text':
            _k, x, y, s, size, al, bold, f, ex = op
            m += _text_el(state, x, y, s, size, (' font-weight="bold"' if bold else '') +
                          (' text-anchor="' + al + '"' if al and (ex or al != 'start') else ''), f)
        elif k == 'line':
            m += ('<line x1="' + _n(op[1]) + '" x2="' + _n(op[3]) + '" y1="' + _n(op[2]) + '" y2="' + _n(op[4]) +
                  '" stroke="' + INK + '" stroke-width="' + lw + '"/>')
        elif k == 'rect':
            m += ('<rect x="' + _n(op[1]) + '" y="' + _n(op[2]) + '" width="' + _n(op[3]) + '" height="' + _n(op[4]) +
                  '" fill="none" stroke="' + INK + '" stroke-width="' + lw + '"/>')
        elif k == 'path':
            m += '<path d="' + op[1] + '" fill="none" stroke="' + INK + '" stroke-width="' + _s(op[3]) + '"/>'
    return m


def paint_page_background(p: QPainter, state, page: dict, bg: bool = True, shadow: bool = False) -> None:
    """Weiße Seite, Kopfzeile, Sektorüberschriften/-titel, Trennlinien und Rahmen, Maßstabsangaben, Unterschrift."""
    _hints(p)
    if shadow:
        p.fillRect(QRectF(0.6, 0.6, PAGE['w'], PAGE['h']), QColor(0, 0, 0, 64))
    with M.doc_scope(state.doc if state is not None else None):
        paint_ops(p, state, page_ops(state, page, bg))


def item_transform_scale(item: dict) -> float:
    """Maßstab wie im SVG-transform (auf 6 Stellen gerundet)."""
    return M.r3(M.isc(item) * 1000) / 1000


def paint_item(p: QPainter, state, page: dict, item: dict, vorlagen: bool, export: bool, label: bool = True) -> None:
    """Ein Fund: Teile in Reihenfolge (Bilder, Pfade) im Fundmaßstab, danach die Beschriftung."""
    if item.get('hidden'):
        return
    s = M.isc(item)
    sr = item_transform_scale(item)
    p.save()
    _apply_opacity(p, item)
    p.save()
    p.translate(item['x'], item['y'])
    p.scale(sr, sr)
    for c in item.get('ch', []):
        if c.get('hidden'):
            continue
        if c.get('t') == 'img':
            if c.get('role') != 'vorlage' or vorlagen:
                draw_image_child(p, state, c, export)
        else:
            p.save()
            _apply_opacity(p, c)
            draw_path_child(p, c, s)
            p.restore()
    p.restore()
    if label:
        with M.doc_scope(state.doc if state is not None else None):
            paint_ops(p, state, label_ops(state, page, item))
    p.restore()


def _apply_opacity(p: QPainter, o: dict) -> None:
    """Deckkraft eines Objekts/Teils (opacity < 1) auf den Painter multiplizieren (wie op() im JS)."""
    op = o.get('opacity')
    if isinstance(op, (int, float)) and not isinstance(op, bool) and op < 1:
        p.setOpacity(p.opacity() * max(0.0, float(op)))


def paint_objects(p: QPainter, state, page: dict, vorlagen: bool, export: bool) -> None:
    """Alle Objekte der Tafel (Funde mit Beschriftung, Textobjekte) in Dokumentreihenfolge."""
    _hints(p)
    font = _doc_font_of(state)
    for o in page.get('objs', []):
        if o.get('hidden'):
            continue
        if o.get('type') == 'item':
            paint_item(p, state, page, o, vorlagen, export)
        else:
            p.save()
            _apply_opacity(p, o)
            draw_text_obj(p, o, font)
            p.restore()


def paint_page(p: QPainter, state, page: dict | None = None, vorlagen: bool | None = None, export: bool = False,
               bg: bool = True, shadow: bool = False) -> None:
    """Hintergrund + Objekte. page Std. aktuelle Tafel, vorlagen Std. state.show_vorlagen."""
    page = page if page is not None else state.page()
    vorlagen = state.show_vorlagen if vorlagen is None else vorlagen
    with M.doc_scope(state.doc), M.si_scope(page):
        paint_page_background(p, state, page, bg=bg, shadow=shadow)
        paint_objects(p, state, page, vorlagen, export)


# ---------- SVG ----------
def _font_attr(state, f) -> str:
    return ' font-family="' + M.esc(f or _doc_font_of(state)) + '"'


def _text_el(state, x, y, s, size_pt, extra='', font=None) -> str:
    return ('<text x="' + _n(x) + '" y="' + _n(y) + '" font-size="' + _n(size_pt * PT) + '"' + _font_attr(state, font) +
            ' fill="' + INK + '"' + (extra or '') + ' xml:space="preserve">' + M.esc(s) + '</text>')


def page_markup(state, pg: dict, bg: bool = True) -> str:
    with M.doc_scope(state.doc if state is not None else None):
        return ops_markup(state, page_ops(state, pg, bg))


def path_markup(c: dict, s: float) -> str:
    if not c.get('pts'):
        return ''
    w = (c.get('width') or 0.5) * PT / s
    fill = c.get('fill')
    a = ' d="' + G.path_d(c) + '" fill="' + (fill if fill and fill != 'none' else 'none') + '" fill-rule="evenodd"'
    st = c.get('stroke')
    if st and st != 'none':
        a += (' stroke="' + str(st) + '" stroke-width="' + _n(w) + '" stroke-linejoin="round" stroke-linecap="' +
              ('round' if c.get('dash') == 'dotted' else 'butt') + '"')
        if c.get('dash') == 'dashed':
            a += ' stroke-dasharray="' + _n(1.3 / s) + ' ' + _n(0.9 / s) + '"'
        if c.get('dash') == 'dotted':
            a += ' stroke-dasharray="' + _n(0.01 / s) + ' ' + _n(0.7 / s) + '"'
    else:
        a += ' stroke="none"'
    cx = c.get('clipX')
    if cx:                  # über die Symmetrieachse hinausragender Teil (z. B. Boden) wird ausgeblendet
        cid = 'cx' + _s(c.get('id', 'undefined'))
        X, BIG = M.r3(cx['x']), CLIP_BIG
        right = cx.get('side') == 'right'
        return ('<clipPath id="' + cid + '"><rect x="' + _s(X if right else -BIG) + '" y="' + _s(-BIG) + '" width="' +
                _s(BIG if right else X + BIG) + '" height="' + _s(2 * BIG) + '"' +
                (' transform="rotate(' + _n(cx['rot']) + ' ' + _s(X) + ' ' + _s(M.r3(cx.get('y') or 0)) + ')"' if cx.get('rot') else '') +
                '/></clipPath><path' + a + op_attr(c) +
                ' clip-path="url(#' + cid + ')"/>')
    return '<path' + a + op_attr(c) + '/>'


def op_attr(c: dict) -> str:
    """' opacity="…"' bei Deckkraft < 1 (op() im JS)."""
    op = c.get('opacity')
    return ' opacity="' + _s(op) + '"' if isinstance(op, (int, float)) and not isinstance(op, bool) and op < 1 else ''


def img_markup(state, c: dict, exp: bool = True) -> str:
    asset = state.assets.get(c.get('asset'))
    if not asset:
        return ''
    cx = M.r3(c['x'] + c['w'] / 2)
    cy = M.r3(c['y'] + c['h'] / 2)
    tr = ''
    if c.get('rot'):
        tr += 'rotate(' + _n(c['rot']) + ' ' + _s(cx) + ' ' + _s(cy) + ')'
    if c.get('flip'):
        tr += ' translate(' + _s(cx) + ' 0) scale(-1 1) translate(' + _s(-cx) + ' 0)'
    op = c.get('opacity')
    return ('<image href="' + asset.data_url + '" x="' + _n(c['x']) + '" y="' + _n(c['y']) + '" width="' + _n(c['w']) +
            '" height="' + _n(c['h']) + '" preserveAspectRatio="none"' +
            (' opacity="' + _s(op) + '"' if op is not None and op < 1 else '') +
            (' style="mix-blend-mode:multiply"' if not exp and c.get('role') == 'vorlage' else '') +
            (' transform="' + tr.strip() + '"' if tr else '') + '/>')


def geo_markup(state, item: dict, exp: bool, with_vorlagen: bool) -> str:
    s = M.isc(item)
    m = ''
    for c in item.get('ch', []):
        if c.get('hidden'):
            continue
        if c.get('t') == 'img':
            if c.get('role') != 'vorlage' or with_vorlagen:
                m += img_markup(state, c, exp)
        else:
            m += path_markup(c, s)
    return m


def geo_transform(item: dict) -> str:
    return 'translate(' + _n(item['x']) + ' ' + _n(item['y']) + ') scale(' + _s(item_transform_scale(item)) + ')'


def label_markup(state, pg: dict, item: dict) -> str:
    with M.doc_scope(state.doc if state is not None else None):
        return ops_markup(state, label_ops(state, pg, item))


def text_markup(state, o: dict) -> str:
    lines = _lines(o.get('text'))
    fs = (o.get('size') or 7) * PT
    al = o.get('align')
    a = (' x="' + _n(o['x']) + '" y="' + _n(o['y']) + '" font-size="' + _n(fs) + '"' + _font_attr(state, o.get('font')) +
         ' fill="' + str(o.get('color') or INK) + '"' + (' font-weight="bold"' if o.get('bold') else '') +
         (' font-style="italic"' if o.get('italic') else '') + (' text-anchor="' + al + '"' if al and al != 'start' else '') +
         op_attr(o) + (' transform="rotate(' + _n(o['rot']) + ' ' + _n(o['x']) + ' ' + _n(o['y']) + ')"' if _text_rot(o) else '') +
         ' xml:space="preserve"')
    if len(lines) == 1:
        return '<text' + a + '>' + M.esc(lines[0]) + '</text>'
    return ('<text' + a + '>' + ''.join('<tspan x="' + _n(o['x']) + '" dy="' + (_n(fs * LINE_H) if i else '0') + '">' +
                                        M.esc(l or ' ') + '</tspan>' for i, l in enumerate(lines)) + '</text>')


def build_svg(state, page: dict | None = None, vorlagen: bool = True, bg: bool = True) -> str:
    """SVG-Text der Tafel wie buildSVG im JS (210 × 297 mm, Bilder als Data-URL eingebettet)."""
    pg = page if page is not None else state.page()
    m = '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">\n'
    with M.doc_scope(state.doc), M.si_scope(pg):
        m += '<g id="tafel">' + page_markup(state, pg, bg) + '</g>\n'
        for o in pg.get('objs', []):
            if o.get('hidden'):
                continue
            if o.get('type') == 'item':
                m += ('<g id="fund-' + M.esc(o.get('no') or o['id']) + '"' + op_attr(o) + '><g transform="' + geo_transform(o) + '">' +
                      geo_markup(state, o, True, vorlagen) + '</g>' + label_markup(state, pg, o) + '</g>\n')
            else:
                m += text_markup(state, o) + '\n'
    return m + '</svg>\n'


# ---------- Rasterexport ----------
def page_pixel_size(dpi: float) -> tuple:
    return int(G.js_round(PAGE['w'] / 25.4 * dpi)), int(G.js_round(PAGE['h'] / 25.4 * dpi))


def render_image(state, page: dict | None = None, dpi: int = 300, vorlagen: bool = True, bg: bool = True) -> QImage:
    """Tafel als QImage (A4 bei dpi, geglättet, dpi im Bild gesetzt); bg=False -> transparenter Grund."""
    pg = page if page is not None else state.page()
    W, H = page_pixel_size(dpi)
    img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor('#ffffff') if bg else QColor(0, 0, 0, 0))
    dpm = int(round(dpi / 0.0254))
    img.setDotsPerMeterX(dpm)
    img.setDotsPerMeterY(dpm)
    p = QPainter(img)
    _hints(p)
    p.scale(W / PAGE['w'], H / PAGE['h'])
    paint_page(p, state, pg, vorlagen=vorlagen, export=True, bg=bg)
    p.end()
    return img


def export_name(page: dict) -> str:
    """Dateiname ohne Endung wie im JS: 'Tafel_3'."""
    from .i18n import t
    return t('Tafel') + '_' + _s(page.get('number'))


def export_svg(path: str, state, page: dict | None = None, vorlagen: bool = True, bg: bool = True) -> None:
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(build_svg(state, page, vorlagen, bg))


def export_png(path: str, state, page: dict | None = None, dpi: int = 300, vorlagen: bool = True, bg: bool = True) -> bool:
    return render_image(state, page, dpi, vorlagen, bg).save(path, 'PNG')


def export_jpg(path: str, state, page: dict | None = None, dpi: int = 300, vorlagen: bool = True, quality: int = 95) -> bool:
    img = render_image(state, page, dpi, vorlagen, True).convertToFormat(QImage.Format.Format_RGB32)
    return img.save(path, 'JPG', quality)


# ---------- Flutfüllung ----------
def _alpha(img: QImage) -> np.ndarray:
    """Alphakanal (H, W) uint8 eines ARGB32(_Premultiplied)-Bildes."""
    W, H = img.width(), img.height()
    bpl = img.bytesPerLine()
    a = np.frombuffer(img.constBits(), dtype=np.uint8, count=bpl * H).reshape(H, bpl)
    return a[:, :W * 4].reshape(H, W, 4)[:, :, 3].copy()


def flood_wall(item: dict, setup: dict) -> np.ndarray:
    """Wandraster (H, W) uint8 (1 = Linie) der Konturen eines Fundes wie im JS-Canvas."""
    W, H = setup['W'], setup['H']
    img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    res, x0, y0 = setup['res'], setup['x0'], setup['y0']
    p.setTransform(QTransform(res, 0, 0, res, -x0 * res, -y0 * res))
    for c, lw in M.flood_wall_paths(item, setup):
        pen = QPen(QColor('#000000'))
        pen.setWidthF(lw)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.strokePath(path_to_qpath(c), pen)
    p.end()
    return (_alpha(img) > 60).astype(np.uint8)


def flood_region(state, item: dict, page_point: dict, color: str) -> dict | None:
    """Port von floodRegion: {'path': neuer Füllpfad, 'index': Einfügeposition, 'area': Tafel-mm²} oder None."""
    setup = M.flood_setup(item)
    if not setup or setup['W'] <= 0 or setup['H'] <= 0:
        return None
    wall = flood_wall(item, setup)
    return M.flood_finish(item, setup, wall, page_point, color)


def fill_at(state, page_point: dict) -> tuple:
    """Füll-Werkzeug (tools.fill.down): (meldung|None, geändert: bool). Commit bei Erfolg."""
    msg = M.fill_at(state, page_point, lambda it, p, col: flood_region(state, it, p, col))
    return msg, msg is None
