"""Bildimport über Pillow (PNG/JPG/TIFF …), dpi-Erkennung wie js/imgmeta.js, Data-URL-Hilfen. Ohne Qt."""
from __future__ import annotations

import base64
import io
import os
import re

from PIL import Image, UnidentifiedImageError

from . import model as M

Image.MAX_IMAGE_PIXELS = None

UNREADABLE = 'Bild kann nicht gelesen werden'
DPI_MIN = 150          # darunter gilt die Auflösung als unbekannt (wie JS: dpi.dpiX >= 150)

_MIME = {'PNG': 'image/png', 'JPEG': 'image/jpeg'}


# ---------- Data-URLs ----------
def data_url_from_bytes(b: bytes, mime: str) -> str:
    return 'data:' + mime + ';base64,' + base64.b64encode(b).decode('ascii')


_DU = re.compile(r'^data:([^;,]+)?((?:;[^;,]*)*?),(.*)$', re.S)


def bytes_from_data_url(s: str) -> bytes:
    """Bytes aus einer Data-URL (base64 oder prozentkodiert). ValueError bei ungültiger URL."""
    m = _DU.match(s or '')
    if not m:
        raise ValueError('keine Data-URL')
    if ';base64' in (m.group(2) or ''):
        return base64.b64decode(m.group(3))
    from urllib.parse import unquote_to_bytes
    return unquote_to_bytes(m.group(3))


def mime_from_data_url(s: str) -> str:
    m = _DU.match(s or '')
    return (m.group(1) or '') if m else ''


# ---------- dpi ----------
def _valid(v) -> bool:
    return isinstance(v, (int, float)) and v == v and 1 < v <= 20000


def _ratio(v):
    try:
        if isinstance(v, tuple):
            return v[0] / v[1] if v[1] else None
        return float(v)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _tiff_dpi(tags) -> tuple | None:
    """tags: Mapping mit 282/283/296 (TIFF-IFD oder EXIF-IFD0). Wie readTiff in imgmeta.js."""
    xr = _ratio(tags.get(282)) if tags.get(282) is not None else None
    yr = _ratio(tags.get(283)) if tags.get(283) is not None else None
    if xr is None and yr is None:
        return None
    if xr is None:
        xr = yr
    if yr is None:
        yr = xr
    unit = tags.get(296, 2)
    try:
        unit = int(unit)
    except (TypeError, ValueError):
        return None
    if unit == 2:
        f = 1
    elif unit == 3:
        f = 2.54
    else:
        return None
    x, y = xr * f, yr * f
    return (x, y) if _valid(x) and _valid(y) else None


def read_dpi(im: Image.Image) -> tuple | None:
    """(dpiX, dpiY) aus den Metadaten (PNG pHYs, JPEG EXIF vor JFIF, TIFF-Tags) oder None."""
    fmt = im.format
    try:
        if fmt == 'PNG':
            d = im.info.get('dpi')
            if d and _valid(d[0]) and _valid(d[1]):
                return (float(d[0]), float(d[1]))
            return None
        if fmt == 'JPEG':
            try:
                ex = im.getexif()
                r = _tiff_dpi(ex) if ex else None
            except Exception:
                r = None
            if r:
                return r
            u = im.info.get('jfif_unit')
            dens = im.info.get('jfif_density')
            if dens and u in (1, 2):
                f = 1 if u == 1 else 2.54
                x, y = dens[0] * f, dens[1] * f
                return (x, y) if _valid(x) and _valid(y) else None
            return None
        if fmt == 'TIFF':
            return _tiff_dpi(im.tag_v2)
    except Exception:
        return None
    return None


def dia_from_name(name: str) -> float | None:
    """'kak_42,7_dm26_83g.png' -> 26.0 (Randdurchmesser in cm, wie im JS)."""
    m = re.search(r'dm\s*(\d+(?:[.,]\d+)?)', name or '', re.I)
    return M.num(m.group(1), None) if m else None


# ---------- Import ----------
def _to_png_mode(im: Image.Image) -> Image.Image:
    mode = im.mode
    if mode in ('1', 'L', 'RGB', 'RGBA'):
        return im
    if mode == 'P':
        return im.convert('RGBA') if 'transparency' in im.info else im
    if mode in ('LA', 'PA', 'RGBa', 'La'):
        return im.convert('RGBA')
    if mode in ('I;16', 'I;16B', 'I;16L', 'I;16N', 'I', 'F'):
        import numpy as np
        a = np.asarray(im, dtype=np.float64)
        lo, hi = float(a.min()), float(a.max())
        if mode.startswith('I;16'):
            lo, hi = 0.0, 65535.0
        a = (a - lo) / ((hi - lo) or 1) * 255
        return Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8), 'L')
    return im.convert('RGB')          # CMYK, YCbCr, LAB, HSV …


def import_image(path: str) -> dict:
    """Bilddatei lesen. Liefert {'data_url','width','height','dpi' (float|None, roh),'dpi_trusted' (dpi >= 150),
    'name','dia' (cm aus 'dm26' im Dateinamen|None),'mime','converted' (bool)}.
    PNG/JPEG behalten ihre Original-Bytes; alles andere (TIFF …) wird nach PNG gewandelt (mit pHYs-dpi).
    Wirft OSError/ValueError, wenn die Datei kein lesbares Bild ist."""
    with open(path, 'rb') as fh:
        raw = fh.read()
    name = os.path.basename(path)
    try:
        im = Image.open(io.BytesIO(raw))
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as e:
        raise ValueError(UNREADABLE) from e
    dpi = read_dpi(im)
    fmt = im.format
    w, h = im.size
    converted = False
    if fmt in _MIME:
        mime = _MIME[fmt]
        data = raw
        o = None
        if fmt == 'JPEG':
            try:
                o = im.getexif().get(274)
            except Exception:
                o = None
        try:
            im.load()                       # Pixel einmal dekodieren: abgeschnittene/defekte Dateien ablehnen (wie loadImg im JS)
        except Exception as e:
            raise ValueError(UNREADABLE) from e
        if fmt == 'JPEG':
            if o in (5, 6, 7, 8):          # Browser drehen nach EXIF-Ausrichtung
                w, h = h, w
    else:
        try:
            im.seek(0)
        except EOFError:
            pass
        try:
            im.load()
        except Exception as e:
            raise ValueError(UNREADABLE) from e
        out = _to_png_mode(im)
        buf = io.BytesIO()
        kw = {'compress_level': 6}
        if dpi:
            kw['dpi'] = dpi
        out.save(buf, 'PNG', **kw)
        data = buf.getvalue()
        mime = 'image/png'
        w, h = out.size
        converted = True
    d = dpi[0] if dpi else None
    return {'data_url': data_url_from_bytes(data, mime), 'width': int(w), 'height': int(h), 'dpi': d,
            'dpi_trusted': bool(d and d >= DPI_MIN), 'name': name, 'dia': dia_from_name(name), 'mime': mime,
            'converted': converted}


def add_image_item_ex(state: M.AppState, info: dict, role: str, at_page_point: dict | None = None,
                      dpi_override: float | None = None, n: int = 0) -> dict:
    """Wie add_image_item, liefert aber das volle model.place_image-Ergebnis
    {'item','known','w_real','h_real','message'} plus 'asset_id'."""
    aid = M.uid()
    while aid in state.assets:
        aid = M.uid()
    state.assets[aid] = M.Asset(info['data_url'], info['width'], info['height'])
    r = M.place_image(state, aid, info['width'], info['height'], info.get('name') or '', role,
                      dpi=info.get('dpi'), asked_dpi=dpi_override, center=at_page_point, n=n)
    state.sel = {'ids': [r['item']['id']], 'child': None, 'anchors': [], 'seg': None}
    r['asset_id'] = aid
    return r


def add_image_item(state: M.AppState, info: dict, role: str, at_page_point: dict | None = None,
                   dpi_override: float | None = None, n: int = 0) -> dict:
    """Bild (import_image-Ergebnis) als neuen Fund auf die aktuelle Tafel setzen (wie importFiles):
    Asset registrieren, Originalgröße aus dpi (>=150), sonst Vorzeichnung mit dpi_override (Std. 300) bzw.
    Foto 55 mm auf dem Papier + approx; Mitte = at_page_point (in den Rahmen geklemmt, +n*5 mm).
    Fund wird angehängt und ausgewählt. Kein Commit (danach model.finish_import)."""
    return add_image_item_ex(state, info, role, at_page_point, dpi_override, n)['item']
