"""Seitenleiste (rechts): Linie & Füllung, Fund/Text/Auswahl, Tafel, Sektoren – Port von buildPanel() aus js/app.js.

Regel wie im JS: Die Leiste wird neu aufgebaut, wenn sich Tafel, Auswahl oder Werkzeug ändern oder nach
Rückgängig/Wiederholen/strukturellen Commits. Tippen in ein Feld ändert das Modell sofort (canvas.refresh()),
der Verlaufseintrag entsteht erst beim Verlassen des Feldes (canvas.commit()) – ohne Neuaufbau der Leiste.
"""
from __future__ import annotations

import unicodedata
from typing import Callable

from PySide6.QtCore import QEvent, QLocale, QMimeData, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QDrag, QPainter, QPalette, QPen
from PySide6.QtWidgets import (QAbstractButton, QApplication, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFontDialog, QFrame,
                               QHBoxLayout, QInputDialog, QLabel, QLayout, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QScrollArea, QSizePolicy, QSlider, QSpinBox, QStyle, QStyleOptionComboBox,
                               QStylePainter, QVBoxLayout, QWidget)

from . import geom as G
from . import i18n as I18N
from . import model as M
from .i18n import N_, amp, bare, t

ACC = '#b4532a'
ACC_SOFT = '#f4e2d8'
LINE = '#d9d5cd'
MUTE = '#777168'
PANEL_BG = '#faf9f7'
PANEL_WIDTH = 300
LABEL_W = 92

PANEL_STYLE = f"""
QScrollArea#panel {{ background: {PANEL_BG}; border: 0; border-left: 1px solid {LINE}; }}
QWidget#panelBody {{ background: {PANEL_BG}; }}
QFrame#section {{ border: 0; border-bottom: 1px solid {LINE}; }}
QLabel#h4 {{ color: {MUTE}; font-size: 11px; font-weight: 600; letter-spacing: 0.7px; }}
QLabel#rowLabel {{ color: #4b463f; }}
QLabel#hint, QLabel#unit, QLabel#small {{ color: {MUTE}; }}
QLabel#hint, QLabel#small {{ font-size: 12px; }}
QFrame#box {{ border: 1px solid {LINE}; border-radius: 6px; background: #ffffff; }}
QLabel#boxTitle {{ font-weight: 600; }}
QLineEdit, QPlainTextEdit {{ border: 1px solid {LINE}; border-radius: 4px; background: #ffffff; padding: 2px 5px;
    selection-background-color: {ACC}; selection-color: #ffffff; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {ACC}; }}
QLineEdit:disabled, QPlainTextEdit:disabled {{ background: #f3f1ed; color: {MUTE}; }}
QLineEdit#big {{ font-weight: 600; }}
QCheckBox {{ spacing: 6px; }}
QPushButton#btn {{ border: 1px solid {LINE}; background: #ffffff; border-radius: 5px; padding: 3px 8px; font-size: 12px; }}
QPushButton#btn:hover {{ border-color: #b9b3a8; background: #fdfcfb; }}
QPushButton#btn:pressed {{ background: {ACC_SOFT}; }}
QPushButton#chip {{ border: 1px solid {LINE}; background: #ffffff; border-radius: 4px; padding: 2px 6px; font-size: 12px; }}
QPushButton#chip:hover {{ border-color: {ACC}; }}
QPushButton#chip:checked {{ background: {ACC_SOFT}; border-color: {ACC}; }}
QPushButton#ib {{ border: 1px solid {LINE}; background: #ffffff; border-radius: 4px; padding: 0; }}
QPushButton#ib:hover {{ border-color: {ACC}; }}
QPushButton#ib:disabled {{ color: #c9c5bd; border-color: #e8e5df; }}
QWidget#ptabs {{ background: {PANEL_BG}; border-bottom: 1px solid {LINE}; }}
QPushButton#ptab {{ border: 0; border-bottom: 2px solid transparent; background: transparent; color: {MUTE};
    font-weight: 600; padding: 7px 0; }}
QPushButton#ptab:checked {{ color: {ACC}; border-bottom-color: {ACC}; }}
QFrame#layer {{ border: 1px solid transparent; border-radius: 5px; background: transparent; }}
QFrame#layer:hover {{ background: #f0ece6; }}
QFrame#layer[on="true"] {{ background: {ACC_SOFT}; border-color: {ACC}; }}
QFrame#layer[drop="true"] {{ border-top: 2px solid #1f7ae0; }}
QLabel#layerName[off="true"] {{ color: #b3aea6; text-decoration: line-through; }}
QFrame#layer[sub="true"] QLabel#layerName {{ font-size: 12px; }}
QComboBox#msel {{ font-size: 12px; }}
QFrame#refgrid {{ border: 1px solid {LINE}; border-radius: 5px; background: #ffffff; }}
QPushButton#refpt {{ border: 1px solid #aaaaaa; border-radius: 2px; background: #ffffff; padding: 0; }}
QPushButton#refpt:checked {{ background: {M.SEL_COLOR}; border-color: {M.SEL_COLOR}; }}
QLabel#xlab {{ color: #4b463f; font-size: 12px; }}
QLineEdit#xin {{ font-size: 12px; padding: 1px 4px; }}
"""
TAB_H = 34


# ---------- kleine Bausteine ----------
class FlowLayout(QLayout):
    """Umbrechende Zeile (wie flex-wrap)."""

    def __init__(self, parent=None, hgap: int = 5, vgap: int = 5):
        super().__init__(parent)
        self._items: list = []
        self._h, self._v = hgap, vgap
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return s + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do(self, rect: QRect, test: bool) -> int:
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = r.x(), r.y(), 0
        for it in self._items:
            hint = it.sizeHint()
            if x + hint.width() > r.right() + 1 and line_h > 0:
                x = r.x()
                y += line_h + self._v
                line_h = 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._h
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y() + m.bottom()


class Combo(QComboBox):
    """Auswahlliste, die das Mausrad nur mit Fokus annimmt (sonst scrollt die Leiste)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(3)        # schmal genug für Zeile + pt-Feld (lange Texte werden gekürzt, Tooltip)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.currentIndexChanged.connect(lambda i: self.setToolTip(self.itemText(i)))

    def edit_rect_width(self) -> int:
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        return self.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, opt, QStyle.SubControl.SC_ComboBoxEditField, self).width()

    def elided_text(self) -> str:
        """Angezeigter (gekürzter) Text der geschlossenen Liste."""
        return self.fontMetrics().elidedText(self.currentText(), Qt.TextElideMode.ElideRight, max(0, self.edit_rect_width() - 4))

    def paintEvent(self, e):
        if self.isEditable():
            return super().paintEvent(e)
        p = QStylePainter(self)
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        p.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, opt)
        r = self.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, opt, QStyle.SubControl.SC_ComboBoxEditField, self)
        opt.currentText = self.fontMetrics().elidedText(opt.currentText, Qt.TextElideMode.ElideRight, max(0, r.width() - 4))
        p.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, opt)
        p.end()

    def wheelEvent(self, e):
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()


class DeSpin(QDoubleSpinBox):
    """Zahlenfeld mit deutschem Dezimalkomma (Punkt wird ebenfalls angenommen)."""

    def __init__(self, lo: float, hi: float, step: float, decimals: int, value: float, parent=None):
        super().__init__(parent)
        self.setLocale(QLocale(QLocale.Language.German, QLocale.Country.Germany))
        self.setGroupSeparatorShown(False)
        self.setDecimals(decimals)
        self.setRange(lo, hi)
        self.setSingleStep(step)
        self.setValue(value)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def validate(self, text, pos):
        return super().validate(text.replace('.', ','), pos)

    def valueFromText(self, text):
        return super().valueFromText(text.replace('.', ','))

    def textFromValue(self, v):
        return M.de(v, self.decimals())

    def wheelEvent(self, e):
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()


class IntSpin(QSpinBox):
    def __init__(self, lo: int, hi: int, value: int, parent=None):
        super().__init__(parent)
        self.setRange(lo, hi)
        self.setValue(value)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def wheelEvent(self, e):
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()


class Slider(QSlider):
    def __init__(self, lo: int, hi: int, value: int, parent=None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setRange(lo, hi)
        self.setValue(value)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def wheelEvent(self, e):
        e.ignore()


def dim_label(key: str) -> str:
    """Beschriftung für 'B' (Breite) bzw. 'H' (Höhe) in der Box „Transformieren“. Die Übersetzungen sind so
    gewählt, dass sie nie mit den Koordinaten „X“/„Y“ verwechselbar sind (z. B. el Πλ/Υψ, tr Gen/Yük)."""
    return t('B') if key == 'B' else t('H')


class NumField(QLineEdit):
    """Zahlenfeld der Box „Transformieren“ (wie numIn im JS): Komma oder Punkt, ↑/↓ = Schritt (⇧ × 10),
    übernommen bei Änderung (Enter/Verlassen bzw. Pfeiltaste)."""

    def __init__(self, val: float, apply: Callable[[float], None], step: float, tip: str = '', parent=None):
        super().__init__(M.dec_ui(val, 2), parent)
        self.setObjectName('xin')
        self._val, self._apply, self._step = val, apply, step
        self._last = self.text()
        if tip:
            self.setToolTip(tip)
        self.setFixedHeight(24)
        self.setMinimumWidth(40)
        self.editingFinished.connect(self._changed)

    def _changed(self) -> None:
        if self.text() == self._last:            # wie das change-Ereignis: nur nach einer Änderung
            return
        self._last = self.text()
        v = M.num(self.text(), None)
        if v is not None and isinstance(v, (int, float)) and v == v:
            self._apply(v)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            cur = M.num(self.text(), self._val)
            cur = self._val if cur is None else cur
            d = (1 if e.key() == Qt.Key.Key_Up else -1) * self._step * (10 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1)
            self.setText(M.dec_ui(cur + d, 2))
            self._changed()
            e.accept()
            return
        super().keyPressEvent(e)


class TextArea(QPlainTextEdit):
    """Mehrzeiliges Feld; editingFinished beim Verlassen."""
    editingFinished = Signal()

    def __init__(self, text: str = '', parent=None):
        super().__init__(parent)
        self.setPlainText(text)
        self.setFixedHeight(58)
        self.setTabChangesFocus(True)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.editingFinished.emit()


class Check(QCheckBox):
    """Ankreuzfeld mit gut sichtbarem Kästchen (Akzentfarbe, wenn gesetzt). Zu langer Text bricht um (Höhe passt sich an)."""
    BOX = 15

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        sp = self.sizePolicy()
        sp.setVerticalPolicy(QSizePolicy.Policy.Minimum)
        sp.setHorizontalPolicy(QSizePolicy.Policy.Preferred)      # darf schmaler als der ganze Text werden (bricht dann um)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)

    def _text_w(self, w: int) -> int:
        return max(20, w - self.BOX - 7)

    def _wraps(self, w: int) -> bool:
        return self.fontMetrics().horizontalAdvance(self.text()) > self._text_w(w)

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(self.BOX + 7 + fm.horizontalAdvance(self.text()) + 2, max(fm.height() + 4, self.BOX + 5))

    def minimumSizeHint(self):
        fm = self.fontMetrics()
        return QSize(self.BOX + 7 + min(fm.horizontalAdvance(self.text()) + 2, 90), max(fm.height() + 4, self.BOX + 5))

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        fm = self.fontMetrics()
        one = max(fm.height() + 4, self.BOX + 5)
        if not self._wraps(w):
            return one
        r = fm.boundingRect(QRect(0, 0, self._text_w(w), 100000), int(Qt.TextFlag.TextWordWrap), self.text())
        return max(r.height() + 4, one)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.5)
        s, on = self.BOX, self.isChecked()
        wrap = self._wraps(self.width())
        y = 2 if wrap else (self.height() - s) // 2
        p.setPen(QPen(QColor(ACC if on else '#a9a399'), 1))
        p.setBrush(QColor(ACC if on else '#ffffff'))
        p.drawRoundedRect(QRectF(0.5, y + 0.5, s - 1, s - 1), 3, 3)
        if on:
            pen = QPen(QColor('#ffffff'), 1.8)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPolyline([QPointF(3.6, y + 7.8), QPointF(6.4, y + 10.6), QPointF(11.4, y + 4.6)])
        p.setPen(self.palette().color(QPalette.ColorRole.WindowText))
        flags = (Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap) if wrap else             (Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        p.drawText(QRect(s + 7, 0, self.width() - s - 7, self.height()), int(flags), self.text())
        p.end()


class WrapCheck(Check):
    """Ankreuzfeld mit schmaler Wunschbreite (verbreitert die Leiste nicht): eine Zeile, wenn der Text passt,
    sonst umbrochen (Höhe nach heightForWidth von Check)."""

    def sizeHint(self):
        w = self.width() if self.width() > 40 else 160
        return QSize(160, self.heightForWidth(w))

    def minimumSizeHint(self):
        return QSize(120, self.sizeHint().height())


class ElideLabel(QLabel):
    """Einzeilige Beschriftung, die rechts mit … gekürzt wird (voller Text als Tooltip und über full_text())."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._full = ''

    def set_full_text(self, text: str) -> None:
        self._full = text
        self.setToolTip(text)
        self._elide()

    def full_text(self) -> str:
        return self._full

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()

    def changeEvent(self, e):                   # nach dem Polieren (QSS-Schriftgröße) neu kürzen
        super().changeEvent(e)
        if e.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._elide()

    def _elide(self) -> None:
        txt = self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight, max(10, self.width() - 2))
        if txt != self.text():
            self.setText(txt)


class LayerRow(QFrame):
    """Zeile der Ebenenliste: Klick wählt aus, Ziehen sortiert um (nur innerhalb derselben Liste)."""

    def __init__(self, panel, arr: list, el: dict, parent_item: dict | None):
        super().__init__()
        self.panel, self.arr, self.el, self.parent_item = panel, arr, el, parent_item
        self._press = None
        self.setObjectName('layer')
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._press = e.position().toPoint()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._press is not None and (e.position().toPoint() - self._press).manhattanLength() >= QApplication.startDragDistance():
            self._press = None
            self.panel._layer_drag = (self.arr, self.el)
            drag = QDrag(self)
            md = QMimeData()
            md.setText(str(self.el.get('id')))
            drag.setMimeData(md)
            drag.exec(Qt.DropAction.MoveAction)
            self.panel._layer_drag = None
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._press is not None and e.button() == Qt.MouseButton.LeftButton:
            self._press = None
            self.panel.select_layer(self.el, self.parent_item)
            return
        super().mouseReleaseEvent(e)

    def _accepts(self) -> bool:
        d = self.panel._layer_drag
        return bool(d) and d[0] is self.arr and d[1] is not self.el

    def _mark(self, on: bool) -> None:
        self.setProperty('drop', on)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, e):
        if self._accepts():
            e.acceptProposedAction()
            self._mark(True)
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if self._accepts():
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragLeaveEvent(self, _e):
        self._mark(False)

    def dropEvent(self, e):
        self._mark(False)
        d = self.panel._layer_drag
        if not self._accepts():
            e.ignore()
            return
        e.acceptProposedAction()
        self.panel._layer_drag = None
        QTimer.singleShot(0, lambda: self.panel.drop_layer(d[0], d[1], self.el))


class Swatch(QAbstractButton):
    """Farbfeld. color 'none' = durchgestrichenes Feld (keine Füllung)."""

    def __init__(self, color: str, selected: bool = False, w: int = 22, h: int = 22, parent=None, custom: bool = False):
        super().__init__(parent)
        self.color = color
        self.selected = selected
        self.custom = custom
        self.setFixedSize(w + 4, h + 4)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect().adjusted(2, 2, -2, -2)
        if self.color == 'none':
            p.setBrush(QColor('#ffffff'))
        else:
            c = QColor(self.color)
            p.setBrush(c if c.isValid() else QColor(M.INK))
        p.setPen(QPen(QColor('#999999'), 1))
        p.drawRoundedRect(r, 4, 4)
        if self.color == 'none':
            p.setClipRect(r.adjusted(1, 1, -1, -1))
            p.setPen(QPen(QColor('#dd3333'), 2))
            p.drawLine(r.bottomLeft(), r.topRight())
            p.setClipping(False)
        if self.custom:                                # „eigene Farbe“: drei Punkte
            c = QColor(self.color)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#ffffff' if c.lightness() < 140 else '#26231f'))
            cy = r.center().y() + 1
            for dx in (-5, 0, 5):
                p.drawEllipse(QPointF(r.center().x() + 0.5 + dx, cy), 1.3, 1.3)
        if self.selected:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(ACC), 2))
            p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 5, 5)
        p.end()


def ui_upper(s: str, lang: str | None = None) -> str:
    """Großschreibung wie CSS text-transform:uppercase mit lang=…: Griechisch ohne Tonos/Perispomeni (Trema bleibt),
    Türkisch mit İ/I."""
    lang = lang or I18N.ui_lang()
    if lang == 'el':
        d = unicodedata.normalize('NFD', s)
        d = ''.join(ch for ch in d if ch not in ('́', '͂'))
        return unicodedata.normalize('NFC', d.upper())
    if lang == 'tr':
        return s.replace('i', 'İ').replace('ı', 'I').upper()
    return s.upper()


def _label(text: str, name: str, wrap: bool = False) -> QLabel:
    lb = QLabel(text)
    lb.setObjectName(name)
    lb.setTextFormat(Qt.TextFormat.PlainText)
    if wrap:
        lb.setWordWrap(True)
    return lb


# ---------- die Leiste ----------
class Panel(QScrollArea):
    toast = Signal(str, int)        # Meldung, Dauer in ms
    pagesChanged = Signal()         # Tafelnummern/-liste geändert (Tafel-Reiter neu aufbauen)

    def __init__(self, state: M.AppState, canvas, parent=None):
        super().__init__(parent)
        self.state = state
        self.canvas = canvas
        self.setObjectName('panel')
        self.setFixedWidth(PANEL_WIDTH)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setStyleSheet(PANEL_STYLE)
        # Klicks auf Knöpfe der Leiste sollen den Fokus nicht hierher ziehen (Tastenkürzel bleiben aktiv, wie im JS)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.viewport().setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._want_text_focus = False
        self._key = None
        self._mute = 0
        self._pending = False
        self._pending_force = False
        self._alive = True
        self.fields: dict = {}          # benannte Eingabefelder (auch für Tests)
        self.sector_rows: list = []     # je Sektor {'heading','title','height','up','down','remove'}
        self.image_rows: list = []      # je Bild {'role','opacity','width','rot','calibrate','align','remove'}
        self.layer_rows: list = []      # Ebenen: LayerRow in Listenreihenfolge (oben = vorne)
        self._layer_drag = None
        # Reiter „Eigenschaften“ / „Ebenen“ (bleiben oben stehen)
        self.tabbar = QWidget(self)
        self.tabbar.setObjectName('ptabs')
        self.tabbar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        tl = QHBoxLayout(self.tabbar)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(0)
        self.tab_buttons: dict = {}
        for key, text in (('props', N_('Eigenschaften')), ('layers', N_('Ebenen'))):
            b = QPushButton(t(text))
            b.setProperty('src', text)
            b.setObjectName('ptab')
            b.setCheckable(True)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, key=key: self.set_tab(key))
            tl.addWidget(b, 1)
            self.tab_buttons[key] = b
        self.setViewportMargins(0, TAB_H, 0, 0)
        self.tabbar.setGeometry(0, 0, PANEL_WIDTH, TAB_H)
        state.on_change.append(self._on_state)
        for sig, slot in (('selectionChanged', self._on_canvas), ('toolChanged', self._on_canvas),
                          ('documentChanged', self._on_canvas), ('textEditRequested', self.focus_text)):
            s = getattr(canvas, sig, None)
            if s is not None:
                s.connect(slot)
        self.refresh(True)

    # --- Aufbau-Steuerung
    def panel_key(self) -> str:
        s = self.state
        ch = s.sel.get('child')
        seg = s.sel.get('seg')
        return (f"{s.pi}|{','.join(s.sel['ids'])}|{ch['id'] if ch else ''}|{s.tool}|{s.tab}|{len(s.sel.get('anchors') or [])}"
                f"|{'' if seg is None else seg}")

    def retranslate(self) -> None:
        """Nach einem Wechsel der Sprache der Oberfläche: Reiter beschriften und Leiste neu aufbauen (Zustand bleibt)."""
        for b in self.tab_buttons.values():
            b.setText(t(b.property('src')))
        self.refresh(True)

    def set_tab(self, key: str) -> None:
        """Reiter wechseln: 'props' (Eigenschaften) oder 'layers' (Ebenen)."""
        self.state.tab = key if key in ('props', 'layers') else 'props'
        self.refresh(True)

    def refresh(self, force: bool = False) -> None:
        """Leiste neu aufbauen, wenn sich Tafel/Auswahl/Werkzeug geändert haben (oder force)."""
        if not self._alive:
            return
        key = self.panel_key()
        if force or key != self._key:
            self._key = key
            keep = self._focused_xf()
            self._build()
            self._restore_xf_focus(keep)

    def _focused_xf(self):
        """Schlüssel, Cursorposition und Vollauswahl des fokussierten Felds der Box „Transformieren“ (oder None).
        Beim Neuaufbau werden alle Felder ersetzt – ohne das landete der Fokus auf der Zeichenfläche, und ein
        zweites ↑/↓ würde die Auswahl verschieben statt den Wert weiter zu ändern (bzw. Tab erreichte Y nie)."""
        fw = QApplication.focusWidget()
        if fw is None:
            return None
        for k, v in self.fields.items():
            if k.startswith('xf_') and v is fw and isinstance(v, QLineEdit):
                full = v.hasSelectedText() and v.selectedText() == v.text()
                return k, v.cursorPosition(), full
        return None

    def _restore_xf_focus(self, keep) -> None:
        if not keep:
            return
        k, pos, full = keep
        f = self.fields.get(k)
        if not isinstance(f, QLineEdit):
            return
        f.setFocus(Qt.FocusReason.OtherFocusReason)
        if full:
            f.selectAll()
        else:
            f.setCursorPosition(min(pos, len(f.text())))

    def request_refresh(self, force: bool = False) -> None:
        """Wie refresh(), aber verzögert und zusammengefasst (sicher aus Signal-Handlern heraus)."""
        if self._mute or not self._alive:
            return
        self._pending_force = self._pending_force or force
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self._flush)

    def _flush(self) -> None:
        if not self._alive:
            return
        self._pending = False
        force, self._pending_force = self._pending_force, False
        try:
            self.refresh(force)
            if self._want_text_focus:
                if self.fields.get('text') is None:
                    self.refresh(True)
                self._apply_text_focus()
        except RuntimeError:
            pass

    def detach(self) -> None:
        """Vom Zustand abmelden (beim Schließen des Fensters)."""
        self._alive = False
        if self._on_state in self.state.on_change:
            self.state.on_change.remove(self._on_state)

    def _on_state(self, reason: str) -> None:
        self.request_refresh(reason in ('commit', 'undo', 'redo', 'restore', 'load'))

    def _on_canvas(self, *_a) -> None:
        self.request_refresh(False)

    def _live(self) -> None:
        self.canvas.refresh()

    def _commit(self, rebuild: bool = False) -> None:
        """Verlaufseintrag über die Zeichenfläche; rebuild=False lässt die Leiste stehen (Fokus bleibt)."""
        self._mute += 1
        try:
            self.canvas.commit()
        finally:
            self._mute -= 1
        if rebuild:
            self.request_refresh(True)

    def _to_canvas(self) -> None:
        try:
            self.canvas.setFocus()
        except (AttributeError, RuntimeError):
            pass

    # --- Rückfragen (in Tests ersetzbar)
    def prompt_text(self, title: str, label: str, default: str = '') -> str | None:
        text, ok = QInputDialog.getText(self.window(), title, label, QLineEdit.EchoMode.Normal, default)
        return text if ok else None

    def confirm(self, title: str, text: str, ok_label: str) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, title, text, QMessageBox.StandardButton.NoButton, self.window())
        box.addButton(t('Abbrechen'), QMessageBox.ButtonRole.RejectRole)
        ok = box.addButton(ok_label, QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(ok)
        box.exec()
        return box.clickedButton() is ok

    # --- Feld-Bausteine
    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.KeyPress:
            k = ev.key()
            if k == Qt.Key.Key_Escape:
                self._to_canvas()
                return True
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not isinstance(obj, QPlainTextEdit):
                QTimer.singleShot(0, self._to_canvas)
        return super().eventFilter(obj, ev)

    def _row(self, label: str, *widgets) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        if label:
            lb = _label(label, 'rowLabel')
            lb.setFixedWidth(LABEL_W)
            if lb.fontMetrics().horizontalAdvance(label) > LABEL_W:    # lange Beschriftung umbrechen statt abschneiden
                lb.setWordWrap(True)
            lay.addWidget(lb)
        for x in widgets:
            if x is None:
                continue
            if isinstance(x, str):
                lay.addWidget(_label(x, 'unit'))
            else:
                lay.addWidget(x)
        if not any(isinstance(x, (QLineEdit, QComboBox, QSlider, QDoubleSpinBox, QSpinBox)) for x in widgets):
            lay.addStretch(1)
        return w

    def _btn(self, text: str, fn: Callable, tip: str = '', name: str = 'btn') -> QPushButton:
        b = QPushButton(text)
        b.setObjectName(name)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        if name == 'btn':
            b.setFixedHeight(26)
        if tip:
            b.setToolTip(tip)
        b.clicked.connect(lambda _=False: fn())
        return b

    def _btnrow(self, *buttons) -> QWidget:
        w = QWidget()
        fl = FlowLayout(w, 5, 5)
        for b in buttons:
            if b is not None:
                fl.addWidget(b)
        sp = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        sp.setHeightForWidth(True)
        w.setSizePolicy(sp)
        return w

    def _line(self, value: str, setter: Callable[[str], None], placeholder: str = '', rebuild: bool = False,
              tip: str = '', on_live: Callable | None = None) -> QLineEdit:
        le = QLineEdit(value)
        le.setFixedHeight(26)
        if placeholder:
            le.setPlaceholderText(placeholder)
        if tip:
            le.setToolTip(tip)

        def changed(txt):
            setter(txt)
            self._live()
            if on_live:
                on_live()
        le.textChanged.connect(changed)
        le.editingFinished.connect(lambda: self._commit(rebuild))
        le.installEventFilter(self)
        return le

    def _check(self, text: str, value: bool, setter: Callable[[bool], None], rebuild: bool = False) -> QCheckBox:
        cb = Check(text)
        cb.setChecked(bool(value))
        cb.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        def tog(v):
            setter(bool(v))
            self._live()
            self._commit(rebuild)
        cb.toggled.connect(tog)
        return cb

    def _select(self, options: list, value, setter: Callable, rebuild: bool = False) -> Combo:
        cb = Combo()
        for v, text in options:
            cb.addItem(text, v)
        i = cb.findData(value)
        cb.setCurrentIndex(i if i >= 0 else 0)

        def act(i):
            setter(cb.itemData(i))
            self._live()
            self._commit(rebuild)
            self._to_canvas()
        cb.activated.connect(act)
        return cb

    def _scale_combo(self, value: str, apply: Callable[[str], None]) -> Combo:
        cb = Combo()
        opts = list(M.SCALES)
        if value and value not in opts:
            opts.append(value)
        if not value:
            cb.addItem('–', '')
        for o in opts:
            cb.addItem(t('M. {s}', s=o), o)
        cb.addItem(t('Eigener …'), '?')
        cb.setCurrentIndex(max(0, cb.findData(value)))

        def act(i):
            v = cb.itemData(i)
            if v == '?':
                v = self.prompt_text(t('Maßstab'), t('Maßstab eingeben (z. B. 1:2,5 oder 3:4):'), value)
                if not v or ':' not in v:
                    cb.setCurrentIndex(max(0, cb.findData(value)))
                    return
            if not v:
                return
            apply(M.fmt_scale(M.parse_scale(v)))
            self._commit(True)
            self._to_canvas()
        cb.activated.connect(act)
        return cb

    def _spin_bind(self, sp, setter: Callable, rebuild: bool = False, on_live: Callable | None = None):
        def changed(v):
            setter(v)
            self._live()
            if on_live:
                on_live()
        sp.valueChanged.connect(changed)
        sp.editingFinished.connect(lambda: self._commit(rebuild))
        sp.installEventFilter(self)
        sp.setFixedHeight(26)
        return sp

    def _slider_bind(self, sl: Slider, setter: Callable) -> Slider:
        def changed(v):
            setter(v)
            self._live()
            if not sl.isSliderDown():
                self._commit(False)
        sl.valueChanged.connect(changed)
        sl.sliderReleased.connect(lambda: self._commit(False))
        return sl

    def _section(self) -> tuple:
        fr = QFrame()
        fr.setObjectName('section')
        lay = QVBoxLayout(fr)
        lay.setContentsMargins(12, 9, 8, 11)
        lay.setSpacing(5)
        return fr, lay

    def _h4(self, text: str, *right) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 2)
        lay.setSpacing(5)
        lay.addWidget(_label(ui_upper(text), 'h4'))
        lay.addStretch(1)
        for r in right:
            lay.addWidget(r)
        return w

    # --- Aufbau
    def _build(self) -> None:
        sy = self.verticalScrollBar().value()
        self.fields = {}
        self.sector_rows = []
        self.image_rows = []
        self.layer_rows = []
        for k, b in self.tab_buttons.items():
            b.setChecked(self.state.tab == k)
        body = QWidget()
        body.setObjectName('panelBody')
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 0, 0, 30)
        lay.setSpacing(0)
        if self.state.tab == 'layers':
            lay.addWidget(self._build_layers())
        else:
            lay.addWidget(self._build_style())
            s = self.state
            if (s.tool == 'select' or s.tool in M.XF_TOOLS) and s.sel_objs() and not s.sel_child():
                lay.addWidget(self._build_transform(s.sel_objs()))
            lay.addWidget(self._build_selection())
            lay.addWidget(self._build_page())
            lay.addWidget(self._build_plate_style())
            lay.addWidget(self._build_sectors())
        lay.addStretch(1)
        old = self.takeWidget()
        body.setFixedWidth(max(120, self.viewport().width()))
        body.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setWidget(body)
        if old is not None:
            old.hide()
            old.deleteLater()
        self.verticalScrollBar().setValue(sy)
        QTimer.singleShot(0, lambda: self._alive and self._restore_scroll(sy))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.tabbar.setGeometry(0, 0, self.width(), TAB_H)
        w = self.widget()
        if w is not None:
            w.setFixedWidth(max(120, self.viewport().width()))

    def _restore_scroll(self, sy: int) -> None:
        try:
            self.verticalScrollBar().setValue(sy)
        except RuntimeError:
            pass

    # --- Linie & Füllung
    def set_style_value(self, key: str, value, final: bool = True) -> None:
        """Zeichenstil setzen (wirkt auch auf die ausgewählten Linien)."""
        M.set_style(self.state, key, value, False)
        self._live()
        if final:
            self._commit(True)

    def pick_color(self, key: str) -> None:
        cur = self.state.style.get(key)
        c = QColorDialog.getColor(QColor(cur if str(cur).startswith('#') else M.INK), self.window(), t('Eigene Farbe'))
        if c.isValid():
            self.set_style_value(key, c.name())

    def _build_style(self) -> QWidget:
        s = self.state
        fr, lay = self._section()
        lay.addWidget(self._h4(t('Linie & Füllung')))
        chips: list = []

        def sync_chips():
            for w, b in chips:
                b.setChecked(abs(s.style['width'] - w) < 1e-6)
        w_in = DeSpin(0.05, 10, 0.05, 2, s.style['width'])
        self._spin_bind(w_in, lambda v: M.set_style(s, 'width', max(0.05, M.r3(v)), False), False, sync_chips)
        self.fields['width'] = w_in
        lay.addWidget(self._row(t('Linienstärke'), w_in, 'pt'))
        chip_w = QWidget()
        cl = FlowLayout(chip_w, 3, 3)
        cl.setContentsMargins(LABEL_W + 6, 0, 0, 2)
        sp = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        sp.setHeightForWidth(True)
        chip_w.setSizePolicy(sp)
        for w in M.WIDTH_CHIPS:
            b = self._btn(M.de(w, 2), lambda w=w: self.set_style_value('width', w), '', 'chip')
            b.setCheckable(True)
            b.setFixedHeight(22)
            chips.append((w, b))
            cl.addWidget(b)
        sync_chips()
        self.fields['width_chips'] = [b for _, b in chips]
        lay.addWidget(chip_w)

        def swatches(key, colors):
            out = []
            for c in colors:
                sw = Swatch(c, s.style[key] == c)
                sw.setToolTip(t('keine Füllung') if c == 'none' else c)
                sw.clicked.connect(lambda _=False, c=c: self.set_style_value(key, c))
                out.append(sw)
            cur = s.style[key]
            custom = Swatch(cur if str(cur).startswith('#') else M.INK, False, 24, 22, custom=True)
            custom.setToolTip(t('Eigene Farbe'))
            custom.clicked.connect(lambda _=False: self.pick_color(key))
            box = QWidget()
            bl = QHBoxLayout(box)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.setSpacing(0)
            for sw in out:
                bl.addWidget(sw)
            bl.addSpacing(4)
            bl.addWidget(custom)
            self.fields[key + '_swatches'] = out
            return box
        lay.addWidget(self._row(t('Linienfarbe'), swatches('stroke', M.STROKE_SWATCHES)))
        lay.addWidget(self._row(t('Füllfarbe'), swatches('fill', M.FILL_SWATCHES)))
        dash = self._select([(k, t(v)) for k, v in M.DASHES], s.style['dash'], lambda v: M.set_style(s, 'dash', v, False))
        self.fields['dash'] = dash
        lay.addWidget(self._row(t('Linienart'), dash))
        sm = Slider(3, 50, int(round(s.smooth * 10)))
        sm.valueChanged.connect(lambda v: setattr(s, 'smooth', v / 10))
        self.fields['smooth'] = sm
        lay.addWidget(self._row(t('Freihand glätten'), sm))
        return fr

    # --- Auswahl: Fund / Text / mehrere / nichts
    def set_item_scale(self, text: str) -> None:
        """Maßstab des ausgewählten Fundes (bzw. aller ausgewählten Funde) setzen."""
        v = M.fmt_scale(M.parse_scale(text))
        for o in self.state.sel_objs():
            if o.get('type') == 'item':
                M.set_item_scale(o, v)
        self._commit(True)

    def build_vessel(self) -> str | None:
        """Gefäß ergänzen für den ausgewählten Fund; liefert die Meldung."""
        it = self.state.sel_item()
        if not it:
            msg = t('Bitte zuerst einen Fund auswählen.')
        else:
            try:
                msg = M.build_vessel(self.state, it)
            except ValueError as e:
                msg = str(e)
            else:
                self._commit(True)
        self.toast.emit(msg, 3200)
        return msg

    def _transform(self, kind: str, deg: float = 0) -> None:
        """Knöpfe ⇋ / ↺ 15° / ↻ 15° des Fundes (wie cmds.flipH/rotL/rotR): gewähltes Teil oder ganze Auswahl."""
        if not self.state.sel_objs():
            return
        if kind == 'flip':
            M.cmd_flip_h(self.state)
        else:
            M.cmd_rotate(self.state, deg)
        self._commit(True)

    def _ask_angle_item(self, it: dict) -> None:
        a = M.num(self.prompt_text(t('Drehung'), t('Drehen um (Grad, im Uhrzeigersinn):'), '90'), 0)
        if a:
            M.transform_item(self.state, it, 'rot', a)
            self._commit(True)

    # --- Transformieren (nur Auswahlwerkzeug, Objekte gewählt, kein Teil)
    def set_ref_pt(self, i: int) -> None:
        """Bezugspunkt 0…8 wählen (wird in den Einstellungen gemerkt, wie localStorage 'pd.refPt')."""
        self.state.ref_pt = int(i)
        try:
            from PySide6.QtCore import QSettings
            QSettings().setValue('refPt', int(i))
        except Exception:
            pass
        self.canvas.refresh()
        self.request_refresh(True)

    def _xf(self, fn: Callable[[], None]) -> None:
        """Transformation ausführen (Commit im Modell) und Zeichenfläche + Leiste abgleichen."""
        self._mute += 1
        try:
            fn()
            self.canvas.commit()
        finally:
            self._mute -= 1
        self.request_refresh(True)

    def _build_transform(self, objs: list) -> QWidget:
        s = self.state
        b = M.sel_bbox(s, objs)
        fr, lay = self._section()
        lay.addWidget(self._h4(t('Transformieren')))
        grid = QFrame()
        grid.setObjectName('refgrid')
        grid.setToolTip(t('Bezugspunkt für Position, Größe und Drehung'))
        from PySide6.QtWidgets import QGridLayout
        gl = QGridLayout(grid)
        gl.setContentsMargins(5, 5, 5, 5)
        gl.setSpacing(4)
        cur_ref = M.REF_PT_DEFAULT if s.ref_pt is None else s.ref_pt
        ref_btns = []
        for i in range(9):
            rb = QPushButton()
            rb.setObjectName('refpt')
            rb.setCheckable(True)
            rb.setChecked(i == cur_ref)
            rb.setFixedSize(14, 14)
            rb.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            rb.setCursor(Qt.CursorShape.PointingHandCursor)
            rb.clicked.connect(lambda _=False, i=i: self.set_ref_pt(i))
            gl.addWidget(rb, i // 3, i % 3)
            ref_btns.append(rb)
        grid.setFixedSize(grid.sizeHint())
        rp = M.ref_point(b, None, s)
        W, H = b['x1'] - b['x0'], b['y1'] - b['y0']
        one = objs[0] if len(objs) == 1 else None
        cur = (one.get('rot') or 0) if one else 0

        def ap_x(v):
            self._xf(lambda: M.move_sel_to(s, 'x', v, rp, objs))

        def ap_y(v):
            self._xf(lambda: M.move_sel_to(s, 'y', v, rp, objs))

        def ap_w(v):
            if v > 0 and W > 0:
                self._xf(lambda: M.scale_sel(s, v / W, rp))

        def ap_h(v):
            if v > 0 and H > 0:
                self._xf(lambda: M.scale_sel(s, v / H, rp))

        def ap_a(v):
            d = v - cur if one else v
            if d:
                self._xf(lambda: M.rotate_sel(s, d, rp))
        x_in = NumField(rp['x'], ap_x, 0.5)
        y_in = NumField(rp['y'], ap_y, 0.5)
        w_in = NumField(W, ap_w, 0.5, t('Proportional: Höhe und Maßstab ändern sich mit'))
        h_in = NumField(H, ap_h, 0.5, t('Proportional: Breite und Maßstab ändern sich mit'))
        a_in = NumField(cur, ap_a, 1, t('Drehwinkel gegenüber dem Ausgangszustand (gegen den Uhrzeigersinn negativ)') if one
                        else t('Alle ausgewählten Objekte um diesen Winkel drehen'))
        for f in (x_in, y_in, w_in, h_in, a_in):
            f.installEventFilter(self)

        def cell(label, field, unit):
            w = QWidget()
            hl = QHBoxLayout(w)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(4)
            hl.addWidget(_label(label, 'xlab'))
            hl.addWidget(field, 1)
            hl.addWidget(_label(unit, 'unit'))
            return w
        fields = QWidget()
        from PySide6.QtWidgets import QGridLayout as _QGL
        fg = _QGL(fields)
        fg.setContentsMargins(0, 0, 0, 0)
        fg.setHorizontalSpacing(8)
        fg.setVerticalSpacing(4)
        fg.addWidget(cell('X', x_in, 'mm'), 0, 0)
        fg.addWidget(cell('Y', y_in, 'mm'), 0, 1)
        fg.addWidget(cell(dim_label('B'), w_in, 'mm'), 1, 0)
        fg.addWidget(cell(dim_label('H'), h_in, 'mm'), 1, 1)
        fg.addWidget(cell(t('Winkel') if one else t('Drehen um'), a_in, '°'), 2, 0, 1, 2)
        row1 = QWidget()
        rl = QHBoxLayout(row1)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(10)
        rl.addWidget(grid, 0, Qt.AlignmentFlag.AlignTop)
        rl.addWidget(fields, 1)
        lay.addWidget(row1)
        btns = {
            'rotL90': self._btn('↺ 90°', lambda: self._xf(lambda: M.rotate_sel(s, -90)), t('90° gegen den Uhrzeigersinn')),
            'rotR90': self._btn('↻ 90°', lambda: self._xf(lambda: M.rotate_sel(s, 90)), t('90° im Uhrzeigersinn')),
            'rotL15': self._btn('↺ 15°', lambda: self._xf(lambda: M.rotate_sel(s, -15)), t('15° gegen den Uhrzeigersinn (Strg+←)')),
            'rotR15': self._btn('↻ 15°', lambda: self._xf(lambda: M.rotate_sel(s, 15)), t('15° im Uhrzeigersinn (Strg+→)')),
            'flipH': self._btn('⇋', lambda: self._xf(lambda: M.flip_sel(s, False)), t('Horizontal spiegeln')),
            'flipV': self._btn('⇵', lambda: self._xf(lambda: M.flip_sel(s, True)), t('Vertikal spiegeln')),
            'smaller': self._btn('− 10 %', lambda: self._xf(lambda: M.scale_sel(s, 1 / 1.1)), t('Verkleinern (Strg+↓)')),
            'bigger': self._btn('+ 10 %', lambda: self._xf(lambda: M.scale_sel(s, 1.1)), t('Vergrößern (Strg+↑)')),
        }
        lay.addWidget(self._btnrow(*btns.values()))
        if one and one.get('type') == 'item':
            sh = _label(t('Maßstab {s} – Größe ändern passt den Maßstab an.', s=one.get('scale')), 'hint', True)
            self.fields['xf_scale_hint'] = sh
            lay.addWidget(sh)
        usage = _label(t('Ecken ziehen = Größe · runder Griff = drehen (⇧ 15°) · Strg/⇧+Klick = Auswahl ergänzen · '
                         'Strg+←/→ drehen · Strg+↑/↓ Größe'), 'hint', True)
        # ⇧ fehlt in Segoe UI (winzige Ersatzglyphe): wie im Hilfe-Dialog aus einer Schrift, die es lesbar zeichnet
        usage.setTextFormat(Qt.TextFormat.RichText)
        usage.setText(usage.text().replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace(
            '⇧', "<span style=\"font-family:'Cambria Math','Lucida Sans Unicode','Segoe UI'\">⇧</span>"))
        self.fields['xf_usage'] = usage
        lay.addWidget(usage)
        self.fields.update({'xf_x': x_in, 'xf_y': y_in, 'xf_w': w_in, 'xf_h': h_in, 'xf_angle': a_in,
                            'xf_ref': ref_btns, 'xf_buttons': btns, 'xf_section': fr})
        return fr

    def _ask_angle(self) -> None:
        a = M.num(self.prompt_text(t('Drehung'), t('Drehen um (Grad, im Uhrzeigersinn):'), '90'), 0)
        if a:
            self._transform('rot', a)

    def _build_selection(self) -> QWidget:
        s = self.state
        it, objs, sc = s.sel_item(), s.sel_objs(), s.sel_child()
        fr, lay = self._section()
        if it:
            self._build_item(lay, it)
        elif len(objs) == 1 and objs[0].get('type') == 'text':
            self._build_text(lay, objs[0])
        elif len(objs) > 1:
            lay.addWidget(self._h4(t('{n} Objekte ausgewählt', n=len(objs))))

            def set_all(v):
                for o in objs:
                    if o.get('type') == 'item':
                        M.set_item_scale(o, v)
            cb = self._scale_combo('', set_all)
            self.fields['multi_scale'] = cb
            lay.addWidget(self._row(t('Maßstab'), cb))
            if len([o for o in objs if o.get('type') == 'item']) > 1:
                jb = self._btn(t('Zu einem Gefäß verbinden'), self.join_vessels,
                               t('Richtet die Funde an der gemeinsamen Achse aus und legt sie als ein Gefäß zusammen; Lücken im Umriss '
                                 'werden gestrichelt ergänzt'))
                self.fields['join'] = jb
                lay.addWidget(self._btnrow(jb))
        else:
            lay.addWidget(self._h4(t('Auswahl')))
            lay.addWidget(_label(t('Nichts ausgewählt. „＋ Vorzeichnung“ lädt einen Scan zum Nachzeichnen; jede neue Linie '
                                   'ohne Auswahl beginnt einen neuen Fund.'), 'hint', True))
        if sc and sc['ch'].get('t') == 'path':
            c = sc['ch']
            n_pts = len(c['pts'])
            lay.addWidget(_label(t('Linie mit {n} Punkten, geschlossen.', n=n_pts) if c.get('closed')
                                 else t('Linie mit {n} Punkten, offen.', n=n_pts), 'hint', True))

            def toggle_closed():
                c['closed'] = not c.get('closed')
                self._commit(True)

            def smooth():
                c['pts'] = G.smooth(c['pts'], bool(c.get('closed')), 75)
                self._commit(True)

            def corners():
                for p in c['pts']:
                    p['ix'] = p['iy'] = p['ox'] = p['oy'] = 0
                self._commit(True)
            b1 = self._btn(t('Öffnen') if c.get('closed') else t('Schließen'), toggle_closed)
            b2 = self._btn(t('Glätten'), smooth)
            b3 = self._btn(t('Eckig'), corners)
            self.fields['path_buttons'] = [b1, b2, b3]
            lay.addWidget(self._btnrow(b1, b2, b3))
            lay.addWidget(self._path_buttons2(sc['item'], c))
        return fr

    def _path_buttons2(self, it: dict, c: dict) -> QWidget:
        """Zweite Knopfzeile einer gewählten Linie (wie buildPanel im JS): Fortsetzen, Punkt löschen, Hier auftrennen,
        Segment löschen, Richtung umkehren. Knöpfe, deren Bedingung nicht erfüllt ist, fehlen."""
        s = self.state
        anchors = s.sel.get('anchors') or []
        out: dict = {}

        def cont():
            self.canvas.continue_path(it, c, False)
            self.request_refresh(True)

        def delete():
            self._mute += 1
            try:
                self.canvas.delete_selection()
            finally:
                self._mute -= 1
            self.request_refresh(True)

        def split():
            M.split_at(it, c, anchors[0])
            s.sel['anchors'] = []
            self._commit(True)

        def rev():
            G.reverse(c)
            s.sel['anchors'] = []
            self._commit(True)
        if not c.get('closed'):
            out['Fortsetzen'] = self._btn(t('Fortsetzen'), cont, t('Am Linienende mit dem Zeichenstift weiterzeichnen '
                                                                   '(oder mit dem Zeichenstift auf ein Linienende klicken)'))
        if anchors:
            out['Punkt löschen'] = self._btn(t('Punkt löschen'), delete, t('Gewählte Ankerpunkte entfernen (Entf)'))
        if len(anchors) == 1:
            out['Hier auftrennen'] = self._btn(t('Hier auftrennen'), split, t('Linie am gewählten Ankerpunkt in zwei Linien teilen'))
        if s.sel.get('seg') is not None:
            out['Segment löschen'] = self._btn(t('Segment löschen'), delete,
                                               t('Gewähltes Segment entfernen (Entf); eine offene Linie wird dabei geteilt'))
        out['Richtung umkehren'] = self._btn(t('Richtung umkehren'), rev)
        self.fields.pop('vpart', None)
        vp = None
        if it.get('vprof') and c.get('id') != it.get('vprof') and not c.get('gen'):
            vp = WrapCheck(t('Gehört zum Gefäßprofil'))
            vp.setChecked(c.get('id') in (it.get('vparts') or []))
            vp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            vp.setToolTip(t('Diese Linie zählt zum Profil: Außenkontur, Spiegelung und Lücken (gestrichelt ergänzt) werden automatisch '
                            'erzeugt'))

            def tog_part(v):
                M.toggle_vpart(s, it, c, bool(v))
                self._commit(True)
            vp.toggled.connect(tog_part)
            self.fields['vpart'] = vp

        def inner():
            txt = self.prompt_text(bare(t('Innenseite erzeugen …')), t('Wandstärke in mm (am Original):'), '4')
            if txt is None:
                return
            msg = M.add_inner_side(s, it, c, M.num(txt, 0) or 0)
            if msg:
                self._commit(True)
                self.toast.emit(msg, 3200)
        out['Innenseite erzeugen …'] = self._btn(t('Innenseite erzeugen …'), inner,
                                                 t('Erzeugt eine um die Wandstärke versetzte Parallelkurve (zur Achse hin, sonst rechts der '
                                                   'Laufrichtung)'))

        def detach():
            msg = M.detach_child(s, it, c)
            self._commit(True)
            self.toast.emit(msg, 3200)
        cid = c.get('id')
        if any(x is not c and not (x.get('gen') and x.get('gen') == cid) for x in it['ch']):
            out['Als eigenen Fund herauslösen'] = self._btn(t('Als eigenen Fund herauslösen'), detach,
                                                            t('Diese Linie (samt ihrer Achse und Spiegelung) wird ein eigener Fund an gleicher Stelle'))
        self.fields['path_buttons2'] = out
        row = self._btnrow(*out.values())
        if vp is None:
            return row
        # das (umbrechende) Ankreuzfeld bekommt eine eigene, volle Zeile: im Fließlayout der Knöpfe würde seine Höhe
        # vor dem ersten Anzeigen mit der Vorgabebreite berechnet und die zweite Zeile abgeschnitten
        box = QWidget()
        vl = QVBoxLayout(box)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(6)
        vl.addWidget(vp)
        vl.addWidget(row)
        return box

    def join_vessels(self) -> str | None:
        """„Zu einem Gefäß verbinden“ (joinVessels)."""
        self._mute += 1
        try:
            msg = M.join_vessels(self.state)
        finally:
            self._mute -= 1
        self.canvas.refresh()
        self.request_refresh(True)
        if msg:
            self.toast.emit(msg, 5000)
        return msg

    def _build_item(self, lay: QVBoxLayout, it: dict) -> None:
        s = self.state
        lay.addWidget(self._h4(t('Fund')))
        no = self._line(it.get('no') or '', lambda v: it.__setitem__('no', v), t('z. B. 510'))
        self.fields['no'] = no
        lay.addWidget(self._row(t('Fundnummer'), no))
        sc = self._scale_combo(it.get('scale') or '1:3',
                               lambda v: M.restate_scale(it, v) if s.keep_size else M.set_item_scale(it, v))
        self.fields['scale'] = sc
        lay.addWidget(self._row(t('Maßstab'), sc))
        rs = self._btn(t('Maßstabsangabe korrigieren …'), lambda: self.correct_scale(),
                       t('Nur die Angabe ändern, die Zeichnung bleibt gleich groß'))
        self.fields['restate'] = rs
        lay.addWidget(self._row('', rs))
        ks = WrapCheck(t('Größe auf dem Blatt beibehalten (nur Maßstabsangabe ändern)'))
        ks.setChecked(bool(s.keep_size))
        ks.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        ks.setToolTip(t('Aus: Die Zeichnung wird auf dem Blatt größer/kleiner, die Originalmaße bleiben. An: Die Zeichnung bleibt '
                        'auf dem Blatt unverändert und gilt künftig als der gewählte Maßstab (die Originalmaße werden umgerechnet).'))
        ks.toggled.connect(lambda v: setattr(s, 'keep_size', bool(v)))
        self.fields['keep_size'] = ks
        lay.addWidget(ks)
        show = self._select([('auto', t('wenn abweichend')), ('always', t('immer')), ('never', t('nie'))], it.get('showScale') or 'auto',
                            lambda v: it.__setitem__('showScale', v))
        self.fields['show_scale'] = show
        lay.addWidget(self._row(t('M. anzeigen'), show))
        bl = M.item_bbox_local(it, True)
        if bl:
            k = M.isc(it)
            w, h = bl['x1'] - bl['x0'], bl['y1'] - bl['y0']
            hint = _label(t('Originalgröße {w} × {h} mm · auf der Tafel {pw} × {ph} mm',
                            w=M.de(w, 0), h=M.de(h, 0), pw=M.de(w * k, 1), ph=M.de(h * k, 1)), 'hint', True)
            self.fields['size_hint'] = hint
            lay.addWidget(hint)
        lab = it.get('label')
        reset = None
        if lab and (lab.get('dx') or lab.get('dy')):
            def reset_label():
                it['label'] = None
                self._commit(True)
            reset = self._btn(t('Nr. zurücksetzen'), reset_label)
        lay.addWidget(self._btnrow(self._btn('⇋ ' + t('Spiegeln'), lambda: self._transform('flip')),
                                   self._btn('↺ 15°', lambda: self._transform('rot', -15)),
                                   self._btn('↻ 15°', lambda: self._transform('rot', 15)),
                                   self._btn(t('Winkel …'), lambda: self._ask_angle_item(it)), reset))
        lay.addSpacing(7)
        lay.addWidget(self._h4(t('Gefäß ergänzen')))
        dia = self._line(M.de(it['dia'], 1) if it.get('dia') is not None else '', lambda v: it.__setitem__('dia', M.num(v, None)),
                         t('z. B. 26'))
        self.fields['dia'] = dia
        lay.addWidget(self._row(t('Rand-Ø'), dia, 'cm'))
        c1 = self._check(t('Ø unsicher (Linie unterbrochen)'), it.get('diaUnsure'), lambda v: it.__setitem__('diaUnsure', v))
        c2 = self._check(t('Profil steht rechts'), it.get('profRight'), lambda v: it.__setitem__('profRight', v))
        c4 = self._check(t('Gegenseite automatisch spiegeln'), it.get('mirrorLive') is not False,
                         lambda v: it.__setitem__('mirrorLive', v))
        c4.setToolTip(t('Änderungen am Profil werden auf die gespiegelte Seite übertragen. Ausschalten, um die Gegenseite '
                        '(z. B. einen Boden) unabhängig zu bearbeiten.'))
        self.fields['mirror_live'] = c4
        c3 = self._check(t('Radius auf der Tafel angeben'), it.get('showRadius') is not False, lambda v: it.__setitem__('showRadius', v))
        c3.setToolTip(t('Nur sichtbar, wenn unter „Stil & Beschriftung“ eine Radius-Angabe gewählt ist'))
        self.fields['dia_unsure'], self.fields['prof_right'], self.fields['show_radius'] = c1, c2, c3
        lay.addWidget(self._row('', c1))
        lay.addWidget(self._row('', c2))
        lay.addWidget(self._row('', c4))
        lay.addWidget(self._row('', c3))
        vb = self._btn(amp(t('Achse & Spiegelung erzeugen')), self.build_vessel,
                       t('Erzeugt Mittelachse, Randlinie und die gespiegelte Außenkontur aus dem gezeichneten Profil'))
        self.fields['vessel'] = vb
        lay.addWidget(self._btnrow(vb))
        for c in [c for c in it['ch'] if c.get('t') == 'img']:
            lay.addWidget(self._build_image_box(it, c))

    def _build_image_box(self, it: dict, c: dict) -> QWidget:
        s = self.state
        box = QFrame()
        box.setObjectName('box')
        bl = QVBoxLayout(box)
        bl.setContentsMargins(8, 6, 8, 7)
        bl.setSpacing(4)
        name = c.get('name') or ''
        bl.addWidget(_label((t('Vorzeichnung') if c.get('role') == 'vorlage' else t('Foto')) + (' · ' + name[:22] if name else ''), 'boxTitle'))

        def set_role(v):
            c['role'] = v
            if v == 'foto':
                c['opacity'] = 1
        role = self._select([('vorlage', t('Vorzeichnung (nicht exportieren)')), ('foto', t('Foto (wird exportiert)'))], c.get('role'),
                            set_role, True)
        op = c.get('opacity')
        opacity = self._slider_bind(Slider(2, 20, int(round((1 if op is None else op) * 20))), lambda v: c.__setitem__('opacity', v / 20))

        def set_w(v):
            w = M.num(v, 0)
            if w and w > 0:
                M.set_image_width(c, w)
        width = self._line(M.de(c['w'], 1), set_w)
        rot = self._spin_bind(DeSpin(-3600, 3600, 0.5, 1, c.get('rot') or 0), lambda v: c.__setitem__('rot', M.r3(v)))

        def calibrate():
            self.canvas.start_calibration(it['id'])
            self.toast.emit(t('Zwei Punkte anklicken, deren Abstand am Original bekannt ist (z. B. Maßstabsleiste).'), 6000)

        def align():
            s.sel['child'] = {'item': it['id'], 'id': c['id']}
            s.sel['anchors'] = []
            self.canvas.set_tool('direct')
            self.canvas.refresh()
            self.request_refresh(False)

        def remove():
            if c in it['ch']:
                it['ch'].remove(c)
            self._commit(True)
        b1 = self._btn(t('Kalibrieren …'), calibrate, t('Maßstab über eine bekannte Strecke festlegen'))
        b2 = self._btn(t('Ausrichten (A)'), align, t('Bild innerhalb des Fundes verschieben, drehen, skalieren'))
        b_rep = self._btn(t('Ersetzen …'), lambda: self.pick_replacement(it, c),
                          t('Überarbeitete Fassung laden – Position, Drehung und Ebene bleiben erhalten'))
        b3 = self._btn(t('Entfernen'), remove)
        for lb, ws in ((t('Verwendung'), (role,)), (t('Deckkraft'), (opacity,)), (t('Breite (Orig.)'), (width, 'mm')), (t('Drehung'), (rot, '°'))):
            r = self._row(lb, *ws)
            lab = r.findChild(QLabel)
            lab.setFixedWidth(78)
            lab.setWordWrap(lab.fontMetrics().horizontalAdvance(lb) > 78)
            bl.addWidget(r)
        bl.addWidget(self._btnrow(b1, b2, b_rep, b3))
        self.image_rows.append({'role': role, 'opacity': opacity, 'width': width, 'rot': rot, 'calibrate': b1, 'align': b2,
                                'replace': b_rep, 'remove': b3})
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(0, 4, 0, 0)
        wl.addWidget(box)
        return wrap

    def pick_replacement(self, it: dict, c: dict) -> None:
        """Knopf „Ersetzen …“: Datei wählen, dann replace_image()."""
        from PySide6.QtWidgets import QFileDialog
        win = self.window()
        start = win._start_dir() if hasattr(win, '_start_dir') else ''
        try:
            from .mainwindow import image_filter
            filt = image_filter()
        except Exception:
            filt = ''
        path, _f = QFileDialog.getOpenFileName(win, bare(t('Ersetzen …')), start, filt)
        if path:
            if hasattr(win, '_remember_dir'):
                win._remember_dir(path)
            self.replace_image(it, c, path)

    def replace_image(self, it: dict, c: dict, path: str) -> str:
        """Bild c des Fundes it durch die Datei path ersetzen (Mitte, Drehung, Spiegelung, Deckkraft, Rolle und Ebene
        bleiben; ein Verlaufsschritt). Liefert die Meldung (auch als Toast)."""
        import os
        from . import imaging as IM
        name = os.path.basename(path)
        try:
            info = IM.import_image(path)
        except Exception as err:
            msg = '„' + name + '“: ' + t(str(err) or 'Bild kann nicht gelesen werden')
            self.toast.emit(msg, 6000)
            return msg
        self._mute += 1
        try:
            msg = M.replace_image(self.state, it, c, info)
            self.canvas.commit()
        finally:
            self._mute -= 1
        self.request_refresh(True)
        self.toast.emit(msg, 5000)
        return msg

    def _build_text(self, lay: QVBoxLayout, to: dict) -> None:
        lay.addWidget(self._h4(t('Text')))
        ta = TextArea(to.get('text') or '')

        def changed():
            to['text'] = ta.toPlainText()
            self._live()
        ta.textChanged.connect(changed)
        ta.editingFinished.connect(lambda: self._commit(False))
        ta.installEventFilter(self)
        self.fields['text'] = ta
        lay.addWidget(ta)
        size = self._spin_bind(DeSpin(3, 72, 0.5, 1, to.get('size') or 7), lambda v: to.__setitem__('size', max(2, M.r3(v))))
        self.fields['text_size'] = size
        lay.addWidget(self._row(t('Größe'), size, 'pt'))
        fonts = [('', t('wie Tafel'))] + [(css, t(name)) for name, css in M.FONTS]
        if to.get('font') and all(css != to['font'] for _, css in M.FONTS):
            fonts.append((to['font'], to['font']))
        font = self._select(fonts, to.get('font') or '', lambda v: to.__setitem__('font', v or None))
        self.fields['text_font'] = font
        lay.addWidget(self._row(t('Schrift'), font))
        align = self._select([('start', t('links')), ('middle', t('zentriert')), ('end', t('rechts'))], to.get('align') or 'start',
                             lambda v: to.__setitem__('align', v))
        self.fields['text_align'] = align
        lay.addWidget(self._row(t('Ausrichtung'), align))
        b = self._check(t('fett'), to.get('bold'), lambda v: to.__setitem__('bold', v))
        i = self._check(t('kursiv'), to.get('italic'), lambda v: to.__setitem__('italic', v))
        self.fields['text_bold'], self.fields['text_italic'] = b, i
        lay.addWidget(self._row('', b, i))

    def focus_text(self) -> None:
        """Textfeld des ausgewählten Textes fokussieren (nach Anlegen/Doppelklick) – erst nach einem anstehenden Neuaufbau."""
        self._want_text_focus = True
        if self._pending:
            return                                  # _flush baut erst neu auf und fokussiert dann
        self.refresh(False)
        if self.fields.get('text') is None:
            self.refresh(True)
        self._apply_text_focus()

    def _apply_text_focus(self) -> None:
        if not self._want_text_focus:
            return
        self._want_text_focus = False
        ta = self.fields.get('text')
        if ta is not None:
            self.ensureWidgetVisible(ta)
            ta.setFocus(Qt.FocusReason.OtherFocusReason)
            ta.selectAll()

    # --- Tafel
    def set_page_scale(self, text: str) -> None:
        """Standard-Maßstab der Tafel; Funde mit dem alten Standard (ohne Foto) folgen."""
        M.set_page_scale(self.state.page(), M.fmt_scale(M.parse_scale(text)))
        self._commit(True)

    def set_doc_font(self, css: str) -> None:
        self.state.doc['font'] = css
        self._commit(True)

    def duplicate_page(self) -> None:
        if self.canvas.is_pen_active():
            self.canvas.finish_pen()
        M.duplicate_page(self.state)
        self.canvas.page_changed()
        self._commit(True)
        self.pagesChanged.emit()

    def delete_page(self, confirm: bool = True) -> bool:
        s = self.state
        if len(s.doc['pages']) < 2:
            self.toast.emit(t('Die letzte Tafel kann nicht gelöscht werden.'), 3200)
            return False
        if confirm and not self.confirm(t('Tafel löschen'), t('Tafel {n} mit allen Funden löschen?', n=s.page()['number']), t('Löschen')):
            return False
        if self.canvas.is_pen_active():
            self.canvas.finish_pen()
        err = M.delete_page(s)
        if err:
            self.toast.emit(err, 3200)
            return False
        self.canvas.page_changed()
        self._commit(True)
        self.pagesChanged.emit()
        return True

    def _pick_font(self, cb: Combo) -> None:
        s = self.state
        try:
            from .render import resolve_font
            start = resolve_font(s.doc.get('font') or '', 10)
        except Exception:
            start = self.font()
        res = QFontDialog.getFont(start, self.window(), bare(t('Andere Schrift …')))
        ok, font = (res if isinstance(res[0], bool) else (res[1], res[0]))
        if not ok:
            cb.setCurrentIndex(max(0, cb.findData(s.doc.get('font'))))
            return
        self.set_doc_font(M.set_doc_font_custom(font.family()))

    def _build_page(self) -> QWidget:
        s = self.state
        pg = s.page()
        fr, lay = self._section()
        dup = self._btn(t('Duplizieren'), self.duplicate_page)
        dele = self._btn(t('Löschen'), self.delete_page)
        self.fields['page_duplicate'], self.fields['page_delete'] = dup, dele
        lay.addWidget(self._h4(t('Tafel'), dup, dele))

        number = IntSpin(1, 99999, int(max(1, min(99999, M.num(pg.get('number'), 1) or 1))))
        self._spin_bind(number, lambda v: pg.__setitem__('number', max(1, int(v))), False, self.pagesChanged.emit)
        self.fields['page_number'] = number
        lay.addWidget(self._row(t('Tafelnummer'), number))
        def set_side(v, pg=pg):
            if v in ('left', 'right'):
                pg['headerSide'] = v
                return
            pg.pop('headerSide', None)                 # Automatik gilt für alle Tafeln ohne eigene Einstellung
            if v == 'autoR':
                s.doc['headerAuto'] = 'evenRight'
            else:
                s.doc.pop('headerAuto', None)
            self.toast.emit(t('Gilt für alle Tafeln ohne eigene Einstellung.'), 3200)
        hs = pg.get('headerSide')
        side_val = hs if hs in ('left', 'right') else ('autoR' if s.doc.get('headerAuto') == 'evenRight' else 'auto')
        side = self._select([('auto', t('automatisch (gerade links, ungerade rechts)')), ('autoR', t('automatisch (gerade rechts, ungerade links)')),
                             ('left', t('links')), ('right', t('rechts'))], side_val, set_side)
        self.fields['page_header_side'] = side
        lay.addWidget(self._row(t('„Tafel N“ steht'), side))
        title = self._line(pg.get('title') or '', lambda v: pg.__setitem__('title', v), t('z. B. FS 1'))
        self.fields['page_title'] = title
        lay.addWidget(self._row(t('Bezeichnung'), title))
        psc = self._scale_combo(pg.get('scale') or '1:3', lambda v: M.set_page_scale(pg, v))
        self.fields['page_scale'] = psc
        lay.addWidget(self._row(t('Standard-M.'), psc))

        auto = self._check(t('automatisch'), pg.get('captionAuto'), lambda v: M.set_caption_auto(pg, v), True)
        self.fields['caption_auto'] = auto
        lay.addWidget(self._row(t('Unterschrift'), auto))
        cap = TextArea(M.caption_text(pg))
        cap.setEnabled(not pg.get('captionAuto'))

        def cap_changed():
            pg['caption'] = cap.toPlainText()
            self._live()
        cap.textChanged.connect(cap_changed)
        cap.editingFinished.connect(lambda: self._commit(False))
        cap.installEventFilter(self)
        self.fields['caption'] = cap
        lay.addWidget(cap)
        frame = WrapCheck(t('Rahmen und Trennlinien zeichnen'))
        frame.setChecked(bool(pg.get('showFrame')))
        frame.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        def frame_tog(v):
            pg['showFrame'] = bool(v)
            self._live()
            self._commit(False)
        frame.toggled.connect(frame_tog)
        self.fields['show_frame'] = frame
        lay.addWidget(self._row(t('Rahmen'), frame))
        return fr

    def _doc_font_combo(self) -> Combo:
        s = self.state
        cur = s.doc.get('font') or M.FONTS[0][1]
        fc = Combo()
        for name, css in M.FONTS:
            fc.addItem(t(name), css)
        if all(css != cur for _, css in M.FONTS):
            fc.addItem(cur, cur)
        fc.addItem(t('Andere Schrift …'), '?')
        fc.setCurrentIndex(max(0, fc.findData(cur)))

        def font_act(i):
            v = fc.itemData(i)
            if v == '?':
                self._pick_font(fc)
            else:
                self.set_doc_font(v)
            self._to_canvas()
        fc.activated.connect(font_act)
        self.fields['doc_font'] = fc
        return fc

    # --- Stil & Beschriftung (gilt für alle Tafeln)
    def set_plate_style(self, key: str, value, rebuild: bool = True) -> None:
        """Eine Stileinstellung setzen (setSt) und eintragen."""
        M.set_style_key(self.state.doc, key, value)
        self._live()
        self._sync_caption()
        self._commit(rebuild)

    def apply_preset(self, key: str) -> str:
        msg = M.apply_preset(self.state, key)
        self.canvas.refresh()
        self.toast.emit(msg, 3200)
        self.request_refresh(True)
        return msg

    def _sync_caption(self) -> None:
        cap = self.fields.get('caption')
        pg = self.state.page()
        if cap is not None and pg.get('captionAuto'):
            try:
                cap.blockSignals(True)
                cap.setPlainText(M.caption_text(pg))
            except RuntimeError:
                pass
            finally:
                try:
                    cap.blockSignals(False)
                except RuntimeError:
                    pass

    def _build_plate_style(self) -> QWidget:
        s = self.state
        stv = M.ST(s)
        fr, lay = self._section()
        lay.addWidget(self._h4(t('Stil & Beschriftung')))
        pre = self._select([(k, t(v['name'])) for k, v in M.STYLES.items()], stv.get('preset') or 'standard', lambda v: None)
        try:
            pre.activated.disconnect()
        except (RuntimeError, TypeError):
            pass
        pre.activated.connect(lambda i: (self.apply_preset(pre.itemData(i)), self._to_canvas()))
        self.fields['preset'] = pre
        lay.addWidget(self._row(t('Vorlage'), pre))
        lang = self._select(I18N.languages(), M.plate_lang(s), lambda v: M.set_style_key(s.doc, 'lang', v), True)
        self.fields['plate_lang'] = lang
        lay.addWidget(self._row(t('Sprache der Tafel'), lang))

        def chk(label, key, tip=''):
            cb = self._check(label, bool(stv.get(key)), lambda v, key=key: M.set_style_key(s.doc, key, v), True)
            if tip:
                cb.setToolTip(tip)
            self.fields['st_' + key] = cb
            return cb
        box = QWidget()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(2)
        for label, key in ((t('Rahmen'), 'frame'), (t('waagrechte Trennlinien'), 'hlines'), (t('senkrechte Trennlinien'), 'vlines'),
                           (t('Sektorüberschriften'), 'titles')):
            bl.addWidget(chk(label, key))
        r = self._row(t('Linien'), box)
        rl = r.findChild(QLabel)
        rl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        r.layout().setAlignment(rl, Qt.AlignmentFlag.AlignTop)     # nur die Beschriftung oben; die Felder behalten ihre volle Höhe
        lay.addWidget(r)
        hdr = self._select([('tafel', t('„Tafel N“ fett')), ('running', t('Kolumnentitel + Tafel N')), ('none', t('keine'))],
                           stv.get('header'), lambda v: M.set_style_key(s.doc, 'header', v), True)
        self.fields['st_header'] = hdr
        lay.addWidget(self._row(t('Kopfzeile'), hdr))
        if stv.get('header') == 'running':
            rt = self._line(stv.get('runTitle') or '', lambda v: M.set_style_key(s.doc, 'runTitle', v),
                            t('z. B. Die Helenenkapelle von Vilvenich'))
            self.fields['st_runTitle'] = rt
            lay.addWidget(self._row(t('Kolumnentitel'), rt))

        def pt_in(key, d):
            sp = DeSpin(3, 24, 0.5, 1, M.num(stv.get(key), d) or d)
            sp.setFixedWidth(52)
            self._spin_bind(sp, lambda v, key=key: M.set_style_key(s.doc, key, max(3, M.r3(v))), False, self._sync_caption)
            self.fields['st_' + key] = sp
            return sp
        lp = self._select([('below', t('unter der Mitte')), ('belowright', t('unten rechts')), ('right', t('rechts am Fuß'))],
                          stv.get('labelPos'), lambda v: M.set_style_key(s.doc, 'labelPos', v))
        self.fields['st_labelPos'] = lp
        lay.addWidget(self._row(t('Fundnummer'), lp, pt_in('labelSize', 7), 'pt'))
        rd = self._select([('off', t('nicht angeben')), ('above', t('mittig über der Zeichnung')), ('below', t('mittig unter der Zeichnung'))],
                          stv.get('radius'), lambda v: M.set_style_key(s.doc, 'radius', v))
        self.fields['st_radius'] = rd
        lay.addWidget(self._row(t('Radius'), rd, pt_in('radiusSize', 6), 'pt'))
        sbw = WrapCheck(t('Maßstabsleiste mittig unten (passt sich dem Maßstab an)'))
        sbw.setChecked(bool(stv.get('scaleBar')))
        sbw.setToolTip(t('Zeichnet eine Leiste mit runder Länge in cm; bei verschiedenen Maßstäben je Sektor eine eigene. Die '
                         'Maßstabsangabe in der Unterschrift entfällt dann.'))
        sbw.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        def sb_tog(v):
            M.set_style_key(s.doc, 'scaleBar', bool(v))
            self._live()
            self._commit(True)
        sbw.toggled.connect(sb_tog)
        self.fields['st_scaleBar'] = sbw
        lay.addWidget(sbw)
        lay.addWidget(self._row(t('Schrift Nr.'), self._doc_font_combo()))
        copts = [(css, t(name)) for name, css in M.FONTS] + [(css, t(name)) for css, name in M.CAP_FONTS]
        if all(o[0] != stv.get('capFont') for o in copts):
            copts.append((stv.get('capFont'), stv.get('capFont')))
        cf = self._select(copts, stv.get('capFont'), lambda v: M.set_style_key(s.doc, 'capFont', v))
        self.fields['st_capFont'] = cf
        lay.addWidget(self._row(t('Schrift Unters.'), cf, pt_in('capSize', 10), 'pt'))
        ca = self._select([('middle', t('zentriert')), ('start', t('linksbündig'))], stv.get('capAlign'),
                          lambda v: M.set_style_key(s.doc, 'capAlign', v))
        self.fields['st_capAlign'] = ca
        lay.addWidget(self._row(t('Unterschrift'), ca))
        lay.addWidget(_label(t('Die Bezeichnung der Tafel geht in die automatische Unterschrift ein (BJB: „Tafel 1  …, ein Drittel '
                               'natürlicher Größe.“ · KJB: „Abb. 1. … M 1 : 3.“). Nicht installierte Schriften werden durch '
                               'ähnliche ersetzt.'), 'hint', True))
        lay.addWidget(_label(t('Die Sprache der Tafel gilt für Kopfzeile, automatische Unterschriften und Maßstabsangaben; sie ist '
                               'unabhängig von der Sprache der Oberfläche.'), 'hint', True))
        return fr

    # --- Maßstabsangabe korrigieren
    def correct_scale(self, v: str | None = None) -> bool:
        """Wahren Maßstab erfragen (oder v) und nur die Angabe ändern – die Zeichnung bleibt auf dem Blatt gleich groß."""
        it = self.state.sel_item()
        if not it:
            return False
        if v is None:
            v = self.prompt_text(bare(t('Maßstabsangabe korrigieren …')),
                                 t('Welcher Maßstab stimmt für diese Zeichnung wirklich?\n(Die Zeichnung bleibt auf dem Blatt gleich groß; '
                                   'nur die Angabe und die Originalmaße ändern sich – z. B. nach einem Scan- oder Vergrößerungsfehler.)'),
                                 it.get('scale') or '')
        if not v or ':' not in v:
            return False
        M.restate_scale(it, v)
        self._commit(True)
        self.toast.emit(t('Maßstabsangabe auf {s} korrigiert – Größe auf dem Blatt unverändert.', {'s': it['scale']}), 3200)
        return True

    # --- Sektoren
    def add_sector(self) -> bool:
        err = M.add_sector(self.state.page())
        if err:
            self.toast.emit(err, 3200)
            return False
        self._commit(True)
        return True

    def move_sector(self, i: int, up: bool) -> None:
        """Sektor i samt Inhalt nach oben/unten tauschen."""
        pg = self.state.page()
        j = i - 1 if up else i
        if 0 <= j < len(pg['sectors']) - 1:
            M.swap_sectors(pg, j)
            self._commit(True)

    def remove_sector(self, i: int) -> bool:
        if not M.remove_sector(self.state.page(), i):
            return False
        self._commit(True)
        return True

    def set_sector_height(self, i: int, mm: float) -> None:
        M.set_sector_height(self.state.page(), i, mm, True)
        self._commit(True)

    def _build_sectors(self) -> QWidget:
        pg = self.state.page()
        fr, lay = self._section()
        add = self._btn('＋ ' + t('Sektor'), self.add_sector)
        self.fields['sector_add'] = add
        lay.addWidget(self._h4(t('Sektoren'), add))
        L = M.layout(pg)
        n = len(pg['sectors'])
        for i, sec in enumerate(pg['sectors']):
            last = i == n - 1
            hh = L[i]['y1'] - L[i]['y0']
            box = QFrame()
            box.setObjectName('box')
            bl = QVBoxLayout(box)
            bl.setContentsMargins(6, 6, 6, 6)
            bl.setSpacing(4)
            r1 = QHBoxLayout()
            r1.setSpacing(4)
            heading = self._line(sec.get('heading') or '', lambda v, sec=sec: sec.__setitem__('heading', v), t('Überschrift'),
                                 tip=t('Große Überschrift, z. B. FS 1 (leer lassen = keine)'))
            heading.setObjectName('big')
            heading.setFixedWidth(78)
            title = self._line(sec.get('title') or '', lambda v, sec=sec: sec.__setitem__('title', v), t('Titel, z. B. Profil 83, Nr. 31'))
            r1.addWidget(heading)
            r1.addWidget(title, 1)
            bl.addLayout(r1)
            r2 = QHBoxLayout()
            r2.setSpacing(4)
            h_in = QLineEdit(M.de(hh, 1))
            h_in.setFixedSize(56, 24)
            h_in.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            h_in.setEnabled(not last)
            h_in.setToolTip(t('Der letzte Sektor füllt den Rest') if last else t('Höhe in mm'))
            h_in.installEventFilter(self)

            def h_done(i=i, h_in=h_in, hh=hh, orig=M.de(hh, 1)):
                if h_in.text().strip() != orig and h_in.isEnabled():
                    h_in.setEnabled(False)          # Leiste wird gleich neu aufgebaut
                    self.set_sector_height(i, M.num(h_in.text(), hh))
            h_in.editingFinished.connect(h_done)
            up = self._btn('↑', lambda i=i: self.move_sector(i, True), t('Sektor samt Inhalt nach oben'), 'ib')
            down = self._btn('↓', lambda i=i: self.move_sector(i, False), t('Sektor samt Inhalt nach unten'), 'ib')
            rem = self._btn('✕', lambda i=i: self.remove_sector(i), t('Sektor entfernen (Inhalt bleibt auf der Tafel)'), 'ib')
            up.setEnabled(i > 0)
            down.setEnabled(not last)
            rem.setEnabled(n >= 2)
            for b in (up, down, rem):
                b.setFixedSize(24, 24)
            cell = M.sector_cell(pg, sec)
            msel = Combo()
            msel.setObjectName('msel')
            msel.addItem(t('M. auto ({s})', s=str(cell['scale'] if cell else pg.get('scale'))), '')
            for x in M.SCALES:
                msel.addItem(t('M. {s}', s=x), x)
            msel.setCurrentIndex(max(0, msel.findData(sec.get('scale') or '')))
            msel.setFixedHeight(24)
            msel.setToolTip(t('Maßstab dieses Sektors. Automatisch = häufigster Maßstab der Funde darin; eine feste Wahl stellt die '
                              'Funde des Sektors um. Haben die Sektoren verschiedene Maßstäbe, bekommt jeder seine eigene '
                              'Maßstabszeile und die gemeinsame Unterschrift nennt keinen Maßstab mehr.'))
            msel.activated.connect(lambda k, sec=sec, msel=msel: self.set_sector_scale(sec, msel.itemData(k)))
            r2.addWidget(_label(t('Höhe'), 'small'))
            r2.addWidget(h_in)
            r2.addWidget(_label('mm', 'small'))
            r2.addStretch(1)
            for b in (up, down, rem):
                r2.addWidget(b)
            bl.addLayout(r2)
            r2b = QHBoxLayout()               # schmaler als im Browser: Maßstab in eigener Zeile
            r2b.setSpacing(4)
            r2b.addWidget(_label(t('Maßstab'), 'small'))
            r2b.addWidget(msel, 1)
            bl.addLayout(r2b)
            splits = []
            for sp in sorted(sec.get('v') or [], key=lambda a: a['x']):
                r3 = QHBoxLayout()
                r3.setSpacing(4)
                sh = self._line(sp.get('heading') or '', lambda v, sp=sp: sp.__setitem__('heading', v), t('Überschr.'),
                                tip=t('Große Überschrift der Spalte (leer = keine)'))
                sh.setObjectName('big')
                sh.setFixedWidth(62)
                st_ = self._line(sp.get('title') or '', lambda v, sp=sp: sp.__setitem__('title', v), t('Titel der Spalte'))
                x_in = QLineEdit(M.de(sp['x'], 1))
                x_in.setFixedSize(48, 24)
                x_in.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                x_in.setToolTip(t('Abstand der senkrechten Trennlinie vom linken Rahmen in mm'))
                x_in.installEventFilter(self)

                def x_done(i=i, sp=sp, x_in=x_in, orig=M.de(sp['x'], 1)):
                    if x_in.text().strip() != orig and x_in.isEnabled():
                        x_in.setEnabled(False)
                        self.set_split_x(i, sp, M.num(x_in.text(), sp['x']))
                x_in.editingFinished.connect(x_done)
                xr = self._btn('✕', lambda sec=sec, sp=sp: self.remove_split(sec, sp), t('Senkrechte Trennlinie entfernen'), 'ib')
                xr.setFixedSize(24, 24)
                r3.addWidget(_label('┃', 'small'))
                r3.addWidget(sh)
                r3.addWidget(st_, 1)
                r3.addWidget(x_in)
                r3.addWidget(xr)
                bl.addLayout(r3)
                splits.append({'split': sp, 'heading': sh, 'title': st_, 'x': x_in, 'remove': xr})
            asp = self._btn('┃ ' + t('Senkrechte Trennlinie'), lambda sec=sec: self.add_split(sec),
                            t('Teilt die breiteste Spalte dieses Sektors in der Mitte; die Linie lässt sich danach auf der Tafel '
                              'verschieben'), 'chip')
            asp.setFixedHeight(22)
            r4 = QHBoxLayout()
            r4.addWidget(asp)
            r4.addStretch(1)
            bl.addLayout(r4)
            lay.addWidget(box)
            self.sector_rows.append({'heading': heading, 'title': title, 'height': h_in, 'up': up, 'down': down, 'remove': rem,
                                     'scale': msel, 'splits': splits, 'add_split': asp})
        lay.addWidget(_label(t('Waagrechte und senkrechte Trennlinien lassen sich direkt auf der Tafel ziehen; die Funde dahinter '
                               'wandern mit (Alt = Funde bleiben stehen).'), 'hint', True))
        return fr

    def set_sector_scale(self, sec: dict, v: str) -> None:
        """Maßstab eines Sektors: '' = automatisch, sonst fest (Funde der Zelle mit dem alten Maßstab folgen)."""
        M.set_sector_scale(self.state.page(), sec, v or '')
        self._commit(True)
        self._to_canvas()

    def add_split(self, sec: dict) -> bool:
        err = M.add_split(sec)
        if err:
            self.toast.emit(err, 3200)
            return False
        self._commit(True)
        return True

    def remove_split(self, sec: dict, sp: dict) -> None:
        M.remove_split(sec, sp)
        self._commit(True)

    def set_split_x(self, i: int, sp: dict, mm: float) -> None:
        M.set_split_x(self.state.page(), i, sp, mm, True)
        self._commit(True)

    # --- Ebenen
    def select_layer(self, el: dict, parent_item: dict | None) -> None:
        """Ebene anklicken: Objekt bzw. Teil auswählen (Werkzeug wie im JS umschalten)."""
        st = self.state
        if parent_item is not None:
            st.sel = {'ids': [parent_item['id']], 'child': {'item': parent_item['id'], 'id': el['id']}, 'anchors': [], 'seg': None}
            want = 'direct'
        else:
            st.sel = {'ids': [el['id']], 'child': None, 'anchors': [], 'seg': None}
            want = 'select'
        if st.tool not in ('select', 'direct') + (() if parent_item is not None and el.get('gen') else M.XF_TOOLS):
            if hasattr(self.canvas, 'set_tool'):
                self.canvas.set_tool(want)
            else:
                M.set_tool(st, want)
        try:
            self.canvas.refresh()
        except (AttributeError, RuntimeError):
            pass
        self.refresh(True)

    def toggle_layer_hidden(self, el: dict) -> None:
        el['hidden'] = not el.get('hidden')
        self._commit(True)

    def toggle_layer_open(self, el: dict, is_open: bool) -> None:
        self.state.open[el['id']] = not is_open
        self.refresh(True)

    def layer_order(self, how) -> bool:
        """'front', 1, -1, 'back' für die gewählte Ebene. False (mit Meldung), wenn keine gewählt ist."""
        tg = M.layer_target(self.state)
        if not tg:
            self.toast.emit(t('Zuerst eine Ebene anklicken.'), 3200)
            return False
        M.move_in(tg['arr'], tg['el'], how)
        self._commit(True)
        return True

    def drop_layer(self, arr: list, dragged: dict, target: dict) -> bool:
        if not M.layer_drop(arr, dragged, target):
            return False
        self._commit(True)
        return True

    def set_layer_opacity(self, v: float, final: bool = True) -> None:
        tg = M.layer_target(self.state)
        if not tg:
            return
        tg['el']['opacity'] = v
        lb = self.fields.get('layer_opacity_text')
        if lb is not None:
            lb.setText(str(int(G.js_round(v * 100))) + ' %')
        self._live()
        if final:
            self._commit(False)

    def _build_layers(self) -> QWidget:
        st = self.state
        pg = st.page()
        fr, lay = self._section()
        lay.addWidget(self._h4(t('Ebenen – oben liegt vorne')))
        bts = [self._btn(sym + ' ' + t(txt), lambda how=how: self.layer_order(how)) for sym, txt, how in
               (('⤒', N_('ganz vorne'), 'front'), ('▲', N_('vor'), 1), ('▼', N_('zurück'), -1), ('⤓', N_('ganz hinten'), 'back'))]
        self.fields['layer_buttons'] = bts
        lay.addWidget(self._btnrow(*bts))
        tg = M.layer_target(st)
        o0 = tg['el'].get('opacity') if tg and tg['el'].get('opacity') is not None else 1
        sl = Slider(0, 20, int(G.js_round(o0 * 20)))
        sl.setEnabled(bool(tg))
        tx = _label(str(int(G.js_round(o0 * 100))) + ' %' if tg else '–', 'unit')
        tx.setMinimumWidth(38)
        self.fields['layer_opacity'] = sl
        self.fields['layer_opacity_text'] = tx
        sl.valueChanged.connect(lambda v: self.set_layer_opacity(v / 20, not sl.isSliderDown()))
        sl.sliderReleased.connect(lambda: self._commit(False))
        lay.addWidget(self._row(t('Deckkraft'), sl, tx))

        def line(arr, el, parent):
            on = bool(st.sel.get('child') and st.sel['child']['id'] == el['id']) if parent else (el['id'] in st.sel['ids'] and not st.sel.get('child'))
            is_open = (not parent and el.get('type') == 'item' and
                       (st.open[el['id']] if st.open.get(el['id']) is not None else el['id'] in st.sel['ids']))
            r = LayerRow(self, arr, el, parent)
            r.setProperty('on', on)
            r.setProperty('sub', bool(parent))
            rl = QHBoxLayout(r)
            rl.setContentsMargins(22 + 4 if parent else 4, 2, 4, 2)
            rl.setSpacing(5)
            eye = self._btn('○' if el.get('hidden') else '●', lambda el=el: self.toggle_layer_hidden(el),
                            t('Sichtbar / ausgeblendet (ausgeblendete Ebenen werden nicht exportiert)'), 'ib')
            eye.setFixedSize(22, 22)
            rl.addWidget(eye)
            exp = None
            if not parent and el.get('type') == 'item':
                exp = self._btn('▾' if is_open else '▸', lambda el=el, o=is_open: self.toggle_layer_open(el, o),
                                t('Teile dieses Fundes zeigen'), 'ib')
                exp.setFixedSize(22, 22)
                rl.addWidget(exp)
            else:
                rl.addSpacing(22)
            nm = ElideLabel()
            nm.setObjectName('layerName')
            nm.setProperty('off', bool(el.get('hidden')))
            nm.setTextFormat(Qt.TextFormat.PlainText)
            nm.setMinimumWidth(10)
            nm.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            nm.set_full_text(M.layer_name(el))
            rl.addWidget(nm, 1)
            op = el.get('opacity')
            if op is not None and op < 1:
                rl.addWidget(_label(str(int(G.js_round(op * 100))) + ' %', 'small'))
            r.eye, r.expand, r.name_label = eye, exp, nm
            lay.addWidget(r)
            self.layer_rows.append(r)
            if is_open:
                for c in reversed(el['ch']):
                    line(el['ch'], c, el)
        for o in reversed(pg['objs']):
            line(pg['objs'], o, None)
        if not pg['objs']:
            lay.addWidget(_label(t('Noch keine Elemente auf dieser Tafel.'), 'hint', True))
        lay.addWidget(_label(t('Ebene anklicken = auswählen; mit der Maus ziehen = umsortieren. ▸ zeigt die Teile eines Fundes '
                               '(Linien, Füllflächen, Fotos, Vorzeichnungen), die sich innerhalb des Fundes ebenso ordnen lassen. '
                               'Die Deckkraft gilt auch im Export.'), 'hint', True))
        return fr
