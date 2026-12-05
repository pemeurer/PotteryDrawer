"""Ordner der Beispielscans für die Tests (nur lesen; nicht Teil des Repositorys).

Pfade kommen aus der Umgebungsvariablen POTTERYDRAWER_SAMPLES (Ordner mit Unterordnern 1-4 voller Scans)
bzw. POTTERYDRAWER_SAMPLE_JPG (ein 200-dpi-JPEG) oder aus der nicht versionierten Datei samplepath_local.txt
neben dieser Datei (Zeile 1: Scan-Ordner, weitere Zeilen: Ausweichordner, Zeile mit 'jpg=' : JPEG).
Fehlen die Scans, überspringen die betroffenen Tests ihre Prüfungen.
"""
import os

_here = os.path.dirname(os.path.abspath(__file__))
_cands, _jpg = [], os.environ.get('POTTERYDRAWER_SAMPLE_JPG', '')
if os.environ.get('POTTERYDRAWER_SAMPLES'):
    _cands.append(os.environ['POTTERYDRAWER_SAMPLES'])
try:
    with open(os.path.join(_here, 'samplepath_local.txt'), encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line.startswith('jpg='):
                _jpg = _jpg or line[4:]
            elif line and not line.startswith('#'):
                _cands.append(line)
except OSError:
    pass
_cands.append(os.path.join(_here, 'samples'))
SCANBASE = next((p for p in _cands if os.path.isdir(p)), _cands[0])
SAMPLE_JPG = _jpg or os.path.join(_here, 'samples', 'sample_200dpi.jpg')
