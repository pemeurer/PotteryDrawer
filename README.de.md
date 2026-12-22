<p align="center">
<a href="README.md">English</a> ·
<b>Deutsch</b> ·
<a href="README.fr.md">Français</a> ·
<a href="README.it.md">Italiano</a> ·
<a href="README.el.md">Ελληνικά</a> ·
<a href="README.tr.md">Türkçe</a> ·
<a href="README.ro.md">Română</a> ·
<a href="README.es.md">Español</a>
</p>

# PotteryDrawer

**Vektor-Zeichenprogramm für archäologische Keramikzeichnungen und Publikationstafeln.**

Bleistift-Vorzeichnungen von Scherben importieren, als saubere Vektorlinien nachzeichnen, das Gefäß aus Profil und Randdurchmesser ergänzen, alles maßstäblich auf DIN-A4-Tafeln anordnen und als SVG, PNG oder JPG exportieren – fertig für Grabungsbericht, Abschlussarbeit oder Zeitschrift.

PotteryDrawer gibt es in zwei Fassungen mit denselben Funktionen und demselben Projektformat:

- **Desktop-Fassung (Python):** eigenständiges Programm mit eigenem Fenster (PySide6), kein Browser nötig.
- **Browser-Fassung:** läuft in jedem aktuellen Browser, auch offline aus einem lokalen Ordner.

**Download:** Fertige Programme für Windows und macOS gibt es unter [Releases](https://github.com/pemeurer/PotteryDrawer/releases/latest) – ohne Python-Installation.

![Tafel im Standardstil](docs/screenshots/01_tafel_standard.png)

## Funktionen

**Zeichnen und Nachzeichnen**
- Gescannte Bleistift-Vorzeichnungen importieren (PNG, JPG, TIFF). Die Scan-Auflösung wird aus der Datei gelesen; die Zeichnung erscheint in Originalgröße (1:1) und wird im Tafelmaßstab dargestellt (Standard M. 1:3).
- Zeichenstift wie in Illustrator oder Photoshop: Klick = Ecke, Ziehen = Kurve, Klick auf den Startpunkt schließt. Dazu Freihand, Linie, Rechteck und Ellipse.
- Bestehende Linien jederzeit bearbeiten: fortsetzen oder verbinden, Ankerpunkte hinzufügen oder löschen, Segmente durch Ziehen biegen (nur das gezogene Segment ändert sich), Punkte per Rahmen wählen, Linien auftrennen, Richtung umkehren. Bézier-Griffe wie in Illustrator oder GIMP: Ein gewählter Ankerpunkt zeigt seine eigenen Griffe und die zugewandten Griffe der Nachbarpunkte. Zwei Werkzeuge in der Leiste setzen oder löschen Punkte mit einem Klick auf eine beliebige Linie: *Punkt hinzufügen* (I) und *Punkt löschen* (U; die beiden Nachbarpunkte werden dann direkt verbunden).
- Einrasten beim Bearbeiten: Gezogene Ankerpunkte, neue Stiftpunkte sowie Anfang und Ende neuer Linien rasten an Linienenden, Ankerpunkten, Schnittpunkten und Linien ein.
- *Messen* (Lineal, Taste M): Ziehen = Abstand, Klick auf eine Linie = ihre Länge bzw. ihr Umfang. Angezeigt in Originalgröße (nach dem Maßstab des Fundes) und auf der Tafel; rastet an Ankerpunkten, Schnittpunkten und Linien ein.
- *Radieren/Schneiden* (Taste X): Rahmen über Linien ziehen = den Teil darin entfernen (genau, auch bei Kurven); Klick auf eine Linie = dort teilen (Schere); Alt+Klick = Segment entfernen.
- *Transformieren:* Mehrfachauswahl mit Strg/⌘- und Umschalt-Klick. Auswahlrahmen mit Eckgriffen (Größe bzw. Maßstab) und Drehgriff (Umschalt = 15°-Schritte) für ein oder mehrere Objekte. Feld „Transformieren“ mit 3×3-Bezugspunkt, X/Y, B/H (proportional, ändert den Maßstab), Winkel und Knöpfen (drehen ±90°/±15°, horizontal/vertikal spiegeln, ±10 %). Tastatur: Strg+←/→ drehen, Strg+↑/↓ Größe. Auch als Werkzeuge in der linken Leiste: Verschieben (W), Drehen (D) und Skalieren (K) – irgendwo auf der Tafel ziehen, um den gewählten Bezugspunkt; sie wirken auch auf ein einzelnes gewähltes Bild oder eine Linie.
- Bild oder Vorzeichnung *ersetzen:* Eine überarbeitete Fassung kommt an dieselbe Stelle (Mitte, Drehung und Ebene bleiben erhalten). *An Originalposition einfügen* (Strg+Umschalt+V), auch auf einer anderen Tafel.
- Liniendicke (Standard 0,5 pt), Farbe, gestrichelte/gepunktete Linien, Füllen geschlossener Flächen – auch von Flächen, die mehrere Linien umschließen.
- Rückgängig mit der Rücktaste oder Strg+Z, Wiederholen mit Strg+Y.

**Gefäße und Maßstab**
- *Gefäß ergänzen:* Aus gezeichnetem Profil und Randdurchmesser entstehen Mittelachse, Randlinie und gespiegelte Außenkontur. Unsichere Durchmesser werden mit unterbrochener Randlinie dargestellt. Ein Durchmesser im Dateinamen (z. B. `…_dm26_…`) wird automatisch übernommen.
- Die Gegenseite folgt Änderungen am Profil automatisch („Gegenseite automatisch spiegeln“, abschaltbar, z. B. für Böden). Teile des Profils jenseits der Achse (etwa ein Boden) werden ausgeblendet.
- Durchmesser direkt in der Zeichnung ziehen (orange Raute am Ende der Randlinie); der Wert rechts wird mitgeführt.
- *Innenseite erzeugen …:* Parallelkurve im Abstand der Wandstärke.
- *Gehört zum Gefäßprofil:* Außenkontur und Spiegelung entstehen aus allen so markierten Linien; Lücken werden gestrichelt ergänzt (außen, innen und auf der Gegenseite).
- *Zu einem Gefäß verbinden:* Eine Randscherbe und eine später gefundene Bodenscherbe (zwei Funde) werden an der gemeinsamen Achse ausgerichtet und zusammengeführt. Eine Vorzeichnung lässt sich in einen bestehenden Fund importieren; ihre Mitte rastet an der Gefäßachse ein.
- Wer außerhalb des gewählten Fundes zu zeichnen beginnt, beginnt einen neuen Fund. *Als eigenen Fund herauslösen* trennt Teile ab.
- Jeder Fund hat einen eigenen Maßstab. Eckgriff ziehen = Maßstab ändern; Beschriftung (z. B. „(M. 2:3)“) und Tafelunterschrift passen sich an.
- *Maßstabsangabe korrigieren:* Fällt später ein Scan- oder Vergrößerungsfehler auf, lässt sich die Angabe ändern, ohne die Größe der Zeichnung auf dem Blatt zu verändern.
- Fotos lassen sich über zwei Punkte mit bekanntem Abstand kalibrieren.
- Wahlweise Radius über oder unter der Zeichnung („r = 13 cm“) und eine sich anpassende Maßstabsleiste.

**Tafeln**
- DIN-A4-Tafeln mit Rahmen, waagrechten und senkrechten Sektortrennlinien, Sektorüberschriften und automatischer Bildunterschrift.
- Haben Sektoren verschiedene Maßstäbe, bekommt jeder eine eigene Maßstabszeile, und die gemeinsame Unterschrift nennt keinen Maßstab.
- Einrasten an Sektormitten, an der Gefäßachse (Trennlinie Innen/Außen) und an der Randhöhe benachbarter Zeichnungen – abschaltbar (Taste S, Alt beim Ziehen = frei).
- Grenzwarnungen: Kreuzt eine Linie, ein Bild oder ein Text den Rahmen oder eine Sektortrennlinie, erscheint links in der Statusleiste ein kleiner Warnknopf; ein Klick hebt die Linie hervor. Erlaubt bleibt es trotzdem.
- Position von „Tafel N“ je Tafel: automatisch (gerade links/ungerade rechts oder gerade rechts/ungerade links, projektweit gültig für Tafeln ohne eigene Einstellung), links oder rechts.
- Ebenen-Reiter: Zeichnungen und ihre Teile umsortieren, Deckkraft ändern, ausblenden.
- Stilvorlagen nach realen Publikationen: *Standard*, *Archäologie im Rheinland*, *Bonner Jahrbücher*, *Kölner Jahrbuch* – jede Einstellung einzeln anpassbar, Schriftarten wählbar.
- Export als SVG (Vektor), PNG oder JPG mit 150–1200 dpi; Vorzeichnungen werden nicht mitexportiert.

**Austausch mit CAD (DXF)**
- DXF-Import für Zeichnungen aus AutoCAD, QGIS, Illustrator u. a.: Linien, Polylinien, Bögen, Kreise, Ellipsen, Splines, Texte und Blöcke.
- DXF-Export: ausgewählte Funde in Originalgröße oder die ganze Tafel im Papiermaß; Ebenen für Rahmen, Funde und Beschriftung; gestrichelte Linien bleiben erhalten, Kurven werden als Splines geschrieben. Bilder sind im DXF nicht enthalten.
- DWG ist ein geschlossenes Autodesk-Format: Eine DWG-Datei wird erkannt, mit dem Hinweis, sie in AutoCAD als DXF zu speichern (oder mit dem kostenlosen ODA File Converter umzuwandeln).

**Sprachen**
- Oberfläche auf Deutsch, Englisch, Französisch, Italienisch, Griechisch, Türkisch, Rumänisch und Spanisch – Umschalten über die Flagge oben rechts.
- Die Sprache der Tafeltexte („Tafel 1“ / „Plate 1“ / „Planche 1“, „ein Drittel natürlicher Größe“ …) wird je Dokument eigens eingestellt.

| Einrasten, Stil Kölner Jahrbuch | Nachzeichnen einer Vorzeichnung |
|---|---|
| ![Einrasten](docs/screenshots/02_kjb_einrasten.png) | ![Nachzeichnen](docs/screenshots/03_nachzeichnen.png) |
| **Ebenen, griechische Oberfläche, Stil Bonner Jahrbücher** | **Englische Oberfläche, Stil Archäologie im Rheinland** |
| ![Ebenen](docs/screenshots/04_ebenen_griechisch.png) | ![Stil AiR](docs/screenshots/05_air_englisch.png) |

Exportierte Tafel (PNG): [docs/screenshots/06_export_tafel.png](docs/screenshots/06_export_tafel.png)

## Start

### Desktop-Fassung (Python)

Voraussetzungen: Python 3.10 oder neuer und drei Pakete:

```bash
pip install PySide6-Essentials numpy pillow
python native/main.py
```

Unter Windows genügt ein Doppelklick auf `PotteryDrawer (Python) starten.bat`. Eine Projektdatei kann als Argument übergeben werden: `python native/main.py meine_tafeln.potterydrawer.json`.

### Browser-Fassung

`index.html` in einem aktuellen Browser öffnen (Chrome, Edge, Firefox). Damit die automatische Zwischenspeicherung zuverlässig funktioniert, am besten über den kleinen lokalen Server starten:

```bash
python potterydrawer_browser.py
```

Unter Windows: Doppelklick auf `PotteryDrawer (Browser) starten.bat`. Es wird nichts ins Internet übertragen; alle Daten bleiben auf dem eigenen Rechner.

## Projektdateien

Projekte werden als `*.potterydrawer.json` gespeichert (Bilder eingebettet). Beide Fassungen lesen und schreiben dasselbe Format, man kann also jederzeit wechseln. Dateien des früheren Namens *Scherbenzeichner* (`*.scherben.json`) lassen sich weiterhin öffnen.

## Tastenkürzel (Auswahl)

| Taste | Funktion | Taste | Funktion |
|---|---|---|---|
| V | Auswahl | A | Direktauswahl (Punkte, Griffe) |
| P | Zeichenstift | B | Freihand |
| L / R / E | Linie, Rechteck, Ellipse | G / T | Füllen, Text |
| Rücktaste / Strg+Z | Rückgängig | Strg+Y | Wiederholen |
| S | Einrasten an/aus | N | Neuen Fund beginnen |
| M | Messen | X | Radieren/Schneiden |
| W, D | Verschieben, Drehen | K | Skalieren (vergrößern/verkleinern) |
| I | Punkt auf Linie hinzufügen | U | Punkt löschen |
| Strg+← / → | Drehen | Strg+↑ / ↓ | Größe ändern |
| Strg+Umschalt+V | An Originalposition einfügen | O | Vorzeichnungen ein/aus |
| F1 | Hilfe | | |

## Für Entwickler

```
index.html, style.css, js/   Browser-Fassung
native/                      Desktop-Fassung (PySide6): main.py, scherben/, tests/
i18n/                        Übersetzungen (von beiden Fassungen gemeinsam genutzt)
tools/gen_i18n.py            erzeugt js/i18n.js, --check prüft alle Übersetzungen
```

Tests der Desktop-Fassung: `python native/tests/test_<name>.py` (einige Tests brauchen Beispielscans, die nicht im Repository liegen). Übersetzungsprüfung: `python tools/gen_i18n.py --check`.

## Haftungsausschluss

PotteryDrawer wird ohne jede Gewährleistung bereitgestellt, weder ausdrücklich noch stillschweigend, insbesondere ohne Gewähr für Marktreife, Eignung für einen bestimmten Zweck oder Freiheit von Rechten Dritter. Die Nutzung erfolgt auf eigene Verantwortung.

- Der Autor übernimmt keine Haftung für Schäden jeglicher Art, insbesondere nicht für Datenverluste, fehlerhafte Exporte oder falsche Ergebnisse.
- Maße, Maßstäbe, Durchmesser und Radien werden aus den eigenen Angaben berechnet (Scan-Auflösung, Kalibrierung, gewählter Maßstab). Bitte vor der Verwendung von Zeichnungen und Tafeln in Publikationen oder Berichten selbst überprüfen.
- Die Stilvorlagen „Archäologie im Rheinland“, „Bonner Jahrbücher“ und „Kölner Jahrbuch“ sind aus veröffentlichten Seiten abgeleitete Annäherungen. PotteryDrawer steht in keiner Verbindung zu diesen Publikationen oder ihren Herausgebern und wird von ihnen weder autorisiert noch empfohlen; die Namen dienen nur zur Beschreibung des Layouts. Maßgeblich sind stets die aktuellen Autorenrichtlinien der jeweiligen Zeitschrift.
- Projektdateien bitte regelmäßig sichern.

## Lizenz und Unterstützung

© 2026 Peter Meurer – OpenSource-Software unter der **GNU General Public License v3** (siehe [LICENSE](LICENSE)). Keine Gewährleistung – Nutzung auf eigene Verantwortung.

Es hat funktioniert? [Bezahl mein Malzbier!](https://paypal.me/PeMeurer)
