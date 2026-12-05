"""Tests für scherben.imaging:  python native/tests/test_imaging.py"""
import io
import os
import tempfile
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from PIL import Image  # noqa: E402

from scherben import imaging as I, model as M  # noqa: E402

SCRATCH = os.path.join(tempfile.gettempdir(), 'potterydrawer_test')
os.makedirs(SCRATCH, exist_ok=True)

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from samplepath import SCANBASE  # noqa: E402
PNG = SCANBASE + r'\1\kak_42,7_dm26_83g.png'
TIF = SCANBASE + r'\2\Kartonkiste (2).tif'
from samplepath import SAMPLE_JPG as JPG  # noqa: E402


def test_data_url():
    b = bytes(range(256)) * 3
    du = I.data_url_from_bytes(b, 'image/png')
    assert du.startswith('data:image/png;base64,')
    assert I.bytes_from_data_url(du) == b
    assert I.mime_from_data_url(du) == 'image/png'
    assert I.bytes_from_data_url('data:text/plain,a%20b') == b'a b'
    print('data url ok')


def test_dia():
    assert I.dia_from_name('kak_42,7_dm26_83g.png') == 26
    assert I.dia_from_name('x_DM 12,5.jpg') == 12.5
    assert I.dia_from_name('Kartonkiste (2).tif') is None
    print('dia ok')


def test_png():
    if not os.path.exists(PNG):
        print('SKIP png (Datei fehlt)')
        return
    info = I.import_image(PNG)
    assert info['mime'] == 'image/png' and not info['converted']
    with open(PNG, 'rb') as f:
        assert I.bytes_from_data_url(info['data_url']) == f.read()      # Original-Bytes
    assert (info['width'], info['height']) == (3088, 2120), (info['width'], info['height'])
    assert abs(info['dpi'] - 600) < 0.01 and info['dpi_trusted'], info['dpi']
    assert info['dia'] == 26 and info['name'] == 'kak_42,7_dm26_83g.png'
    print('png ok', info['width'], info['height'], info['dpi'])


def test_tif():
    if not os.path.exists(TIF):
        print('SKIP tif (Datei fehlt)')
        return
    t = time.time()
    info = I.import_image(TIF)
    dt = time.time() - t
    assert dt < 5, dt
    assert info['converted'] and info['mime'] == 'image/png'
    assert info['dpi'] == 600 and info['dpi_trusted']
    assert (info['width'], info['height']) == (4208, 1968)
    im = Image.open(io.BytesIO(I.bytes_from_data_url(info['data_url'])))
    assert im.format == 'PNG' and im.size == (4208, 1968)
    assert abs(im.info['dpi'][0] - 600) < 0.1                     # pHYs mitgeschrieben
    print('tif ok %.2f s, %d KB' % (dt, len(info['data_url']) // 1024))


def test_jpg():
    if os.path.exists(JPG):
        info = I.import_image(JPG)
        assert info['mime'] == 'image/jpeg' and not info['converted']
        assert abs(info['dpi'] - 200) < 0.5, info['dpi']
        assert info['width'] > 500 and info['height'] > 500
        print('real jpg ok', info['width'], info['height'], info['dpi'])
    else:
        print('SKIP real jpg (Laufwerk F: nicht vorhanden) – synthetische JPEGs:')
    # JFIF 200 dpi
    p = os.path.join(SCRATCH, 'jfif200.jpg')
    Image.new('RGB', (400, 300), 'white').save(p, 'JPEG', dpi=(200, 200))
    info = I.import_image(p)
    assert info['dpi'] == 200 and info['dpi_trusted'] and (info['width'], info['height']) == (400, 300)
    # JFIF in cm
    p2 = os.path.join(SCRATCH, 'jfif_cm.jpg')
    Image.new('RGB', (40, 30)).save(p2, 'JPEG')
    raw = bytearray(open(p2, 'rb').read())
    k = raw.find(b'JFIF\x00')
    raw[k + 7] = 2
    raw[k + 8:k + 12] = (100).to_bytes(2, 'big') + (100).to_bytes(2, 'big')
    open(p2, 'wb').write(raw)
    info = I.import_image(p2)
    assert abs(info['dpi'] - 254) < 1e-9, info['dpi']
    # EXIF hat Vorrang vor JFIF
    p3 = os.path.join(SCRATCH, 'exif.jpg')
    ex = Image.Exif()
    ex[282] = 300.0
    ex[283] = 300.0
    ex[296] = 2
    Image.new('RGB', (40, 30)).save(p3, 'JPEG', dpi=(72, 72), exif=ex)
    info = I.import_image(p3)
    assert info['dpi'] == 300, info['dpi']
    # 72 dpi -> roh geliefert, aber nicht vertrauenswürdig
    p4 = os.path.join(SCRATCH, 'jfif72.jpg')
    Image.new('RGB', (40, 30)).save(p4, 'JPEG', dpi=(72, 72))
    info = I.import_image(p4)
    assert info['dpi'] == 72 and not info['dpi_trusted']
    print('synthetic jpg ok')


def test_other_formats():
    p = os.path.join(SCRATCH, 'cmyk.tif')
    Image.new('CMYK', (50, 20), (0, 0, 0, 0)).save(p, 'TIFF', dpi=(300, 300))
    info = I.import_image(p)
    assert info['converted'] and info['dpi'] == 300 and info['width'] == 50
    p = os.path.join(SCRATCH, 'la.tif')
    Image.new('LA', (10, 10)).save(p, 'TIFF')
    info = I.import_image(p)
    assert info['dpi'] is None and not info['dpi_trusted']
    im = Image.open(io.BytesIO(I.bytes_from_data_url(info['data_url'])))
    assert im.mode == 'RGBA'
    p = os.path.join(SCRATCH, 'pal.tif')
    Image.new('P', (10, 10)).save(p, 'TIFF', dpi=(600, 600))
    info = I.import_image(p)
    im = Image.open(io.BytesIO(I.bytes_from_data_url(info['data_url'])))
    assert im.mode == 'P' and info['dpi'] == 600
    p = os.path.join(SCRATCH, 'x.gif')
    Image.new('P', (12, 8)).save(p, 'GIF')
    info = I.import_image(p)
    assert info['mime'] == 'image/png' and info['dpi'] is None
    print('other formats ok')


def test_add_image_item():
    st = M.AppState()
    st.commit()
    info = {'data_url': I.data_url_from_bytes(b'x', 'image/png'), 'width': 3088, 'height': 2120, 'dpi': 600.0,
            'dpi_trusted': True, 'name': 'kak_42,7_dm26_83g.png', 'dia': 26}
    it = I.add_image_item(st, info, 'vorlage', {'x': 100, 'y': 120})
    c = it['ch'][0]
    assert abs(c['w'] - 3088 / 600 * 25.4) < 1e-9 and abs(c['h'] - 2120 / 600 * 25.4) < 1e-9
    assert c['role'] == 'vorlage' and c['opacity'] == 1 and it['dia'] == 26 and it['approx'] is False
    assert abs(it['x'] + c['w'] / 3 / 2 - 100) < 1e-9 and abs(it['y'] + c['h'] / 3 / 2 - 120) < 1e-9
    assert st.sel['ids'] == [it['id']] and c['asset'] in st.assets and st.assets[c['asset']].width == 3088
    assert len(st.history) == 1                                                   # kein Commit
    # Foto ohne dpi: 55 mm auf dem Papier, approx; außerhalb des Rahmens -> geklemmt
    info2 = dict(info, dpi=None, dpi_trusted=False, name='foto.jpg', dia=None)
    it2 = I.add_image_item(st, info2, 'foto', {'x': 0, 'y': 0})
    c2 = it2['ch'][0]
    assert abs(c2['w'] / 3 - 55) < 1e-9 and it2['approx'] is True and 'dia' not in it2
    assert abs(it2['x'] + 55 / 2 - 20) < 1e-9 and abs(it2['y'] + c2['h'] / 3 / 2 - 30) < 1e-9
    # Vorzeichnung ohne dpi: dpi_override
    it3 = I.add_image_item(st, info2, 'vorlage', None, dpi_override=400)
    assert abs(it3['ch'][0]['w'] - 3088 / 400 * 25.4) < 1e-9 and it3['approx'] is False
    it4 = I.add_image_item(st, info2, 'vorlage', None)
    assert abs(it4['ch'][0]['w'] - 3088 / 300 * 25.4) < 1e-9
    print('add_image_item ok')


if __name__ == '__main__':
    test_data_url()
    test_dia()
    test_png()
    test_tif()
    test_jpg()
    test_other_formats()
    test_add_image_item()
    print('ALL IMAGING TESTS PASSED')
