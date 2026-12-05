"""Flaggen der Oberflächensprachen, mit QPainter gezeichnet (keine Bilddateien, keine Emojis).

flag_icon(code) -> QIcon  (de, en, fr, it, el, tr, ro, es; unbekannt = graues Feld)
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

W, H = 30, 20                     # logische Größe (3:2)
_cache: dict = {}


def _hstripes(p: QPainter, colors: list, weights: list | None = None) -> None:
    weights = weights or [1] * len(colors)
    tot, y = float(sum(weights)), 0.0
    for c, w in zip(colors, weights):
        h = H * w / tot
        p.fillRect(QRectF(0, y, W, h + 0.02), QColor(c))
        y += h


def _vstripes(p: QPainter, colors: list) -> None:
    w = W / len(colors)
    for i, c in enumerate(colors):
        p.fillRect(QRectF(i * w, 0, w + 0.02, H), QColor(c))


def _uk(p: QPainter) -> None:
    """Union Jack, vereinfacht (Diagonalen nicht versetzt)."""
    p.fillRect(QRectF(0, 0, W, H), QColor('#012169'))
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    for col, wd in (('#ffffff', H * 0.2), ('#C8102E', H * 0.07)):
        pen = QPen(QColor(col), wd)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(pen)
        p.drawLine(QPointF(-1, -1 * H / W), QPointF(W + 1, H + H / W))
        p.drawLine(QPointF(-1, H + H / W), QPointF(W + 1, -1 * H / W))
    p.setPen(Qt.PenStyle.NoPen)
    cw = H / 3
    p.fillRect(QRectF(0, (H - cw) / 2, W, cw), QColor('#ffffff'))
    p.fillRect(QRectF((W - cw) / 2, 0, cw, H), QColor('#ffffff'))
    rw = H / 5
    p.fillRect(QRectF(0, (H - rw) / 2, W, rw), QColor('#C8102E'))
    p.fillRect(QRectF((W - rw) / 2, 0, rw, H), QColor('#C8102E'))


def _gr(p: QPainter) -> None:
    blue, white = '#0D5EAF', '#ffffff'
    _hstripes(p, [blue, white] * 4 + [blue])
    s = H * 5 / 9
    p.fillRect(QRectF(0, 0, s, s), QColor(blue))
    k = H / 9
    p.fillRect(QRectF(0, (s - k) / 2, s, k), QColor(white))
    p.fillRect(QRectF((s - k) / 2, 0, k, s), QColor(white))


def _star(cx: float, cy: float, r: float, rot: float) -> QPolygonF:
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.382
        a = rot + i * math.pi / 5
        pts.append(QPointF(cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return QPolygonF(pts)


def _tr(p: QPainter) -> None:
    """Türkei: Halbmond und Stern nach den amtlichen Verhältnissen (G = Flaggenhöhe)."""
    G = H
    p.fillRect(QRectF(0, 0, W, H), QColor('#E30A17'))
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    cy = G / 2
    outer = QPainterPath()
    outer.addEllipse(QPointF(G * 0.5, cy), G * 0.25, G * 0.25)
    inner = QPainterPath()
    inner.addEllipse(QPointF(G * 0.5625, cy), G * 0.2, G * 0.2)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor('#ffffff'))
    p.drawPath(outer.subtracted(inner))
    p.drawPolygon(_star(G * 0.5625 + G * 0.2 + G / 6 - G * 0.04, cy, G * 0.125, math.pi))


def _es(p: QPainter) -> None:
    _hstripes(p, ['#AA151B', '#F1BF00', '#AA151B'], [1, 2, 1])


PAINTERS = {
    'de': lambda p: _hstripes(p, ['#000000', '#DD0000', '#FFCE00']),
    'en': _uk,
    'fr': lambda p: _vstripes(p, ['#0055A4', '#ffffff', '#EF4135']),
    'it': lambda p: _vstripes(p, ['#009246', '#ffffff', '#CE2B37']),
    'el': _gr,
    'tr': _tr,
    'ro': lambda p: _vstripes(p, ['#002B7F', '#FCD116', '#CE1126']),
    'es': _es,
}


def flag_pixmap(code: str, scale: float = 1.0) -> QPixmap:
    """Flagge als Pixmap (logisch 30×20, mit Gerätepixelverhältnis scale) mit feinem grauem Rand."""
    pm = QPixmap(int(round(W * scale)), int(round(H * scale)))
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.scale(scale, scale)
    fn = PAINTERS.get(code)
    if fn is None:
        p.fillRect(QRectF(0, 0, W, H), QColor('#d9d5cd'))
    else:
        fn(p)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    p.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(QColor(0, 0, 0, 70), 0)
    p.setPen(pen)
    p.drawRect(QRectF(0, 0, W - 1 / scale, H - 1 / scale))
    p.end()
    pm.setDevicePixelRatio(scale)
    return pm


def flag_icon(code: str) -> QIcon:
    if code not in _cache:
        icon = QIcon()
        for k in (1, 1.5, 2, 3):
            icon.addPixmap(flag_pixmap(code, k))
        _cache[code] = icon
    return _cache[code]
