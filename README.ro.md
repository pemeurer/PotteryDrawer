<p align="center">
<a href="README.md">English</a> ·
<a href="README.de.md">Deutsch</a> ·
<a href="README.fr.md">Français</a> ·
<a href="README.it.md">Italiano</a> ·
<a href="README.el.md">Ελληνικά</a> ·
<a href="README.tr.md">Türkçe</a> ·
<b>Română</b> ·
<a href="README.es.md">Español</a>
</p>

# PotteryDrawer

**Program de desen vectorial pentru desene arheologice de ceramică și planșe de publicație.**

Importați schițele în creion ale fragmentelor ceramice, trasați-le ca linii vectoriale curate, reconstituiți vasul din profil și diametrul buzei, așezați totul la scară pe planșe DIN A4 și exportați-le ca SVG, PNG sau JPG – gata pentru raportul de săpătură, lucrarea de licență sau de doctorat ori pentru revistă.

PotteryDrawer există în două versiuni, cu aceleași funcții și același format de proiect:

- **Versiunea desktop (Python):** program de sine stătător, cu fereastră proprie (PySide6); nu este nevoie de browser.
- **Versiunea pentru browser:** rulează în orice browser actual, chiar și offline, dintr-un folder local.

**Descărcare:** programe gata de utilizare pentru Windows și macOS găsiți la [Releases](https://github.com/pemeurer/PotteryDrawer/releases/latest) – fără instalarea Python.

![Planșă în stilul standard](docs/screenshots/01_tafel_standard.png)

## Funcții

**Desenare și trasare**
- Importul schițelor în creion scanate (PNG, JPG, TIFF). Rezoluția de scanare este citită din fișier; desenul apare la mărimea reală (1:1) și este afișat la scara planșei (implicit sc. 1:3).
- Stilou ca în Illustrator sau Photoshop: clic = colț, tragere = curbă, clic pe punctul de start = închidere. În plus: desen liber, linie, dreptunghi și elipsă.
- Liniile existente pot fi editate oricând: continuare sau unire, adăugarea ori ștergerea punctelor de ancorare, curbarea segmentelor prin tragere (se modifică doar segmentul tras), selectarea punctelor cu un chenar, împărțirea liniilor, inversarea direcției. Mânere Bézier ca în Illustrator sau GIMP: un punct de ancorare selectat își arată propriile mânere și mânerele punctelor vecine orientate spre el. Două unelte din bară adaugă sau șterg puncte cu un clic pe orice linie: *Adaugă punct* (I) și *Șterge punct* (U; cele două puncte vecine sunt apoi unite direct).
- Fixare la editare: punctele de ancorare trase, punctele noi ale stiloului, precum și începutul și sfârșitul liniilor noi se fixează pe capete de linii, puncte de ancorare, intersecții și linii.
- *Măsurare* (riglă, tasta M): tragere = distanță, clic pe o linie = lungimea, respectiv perimetrul ei. Afișare în mărime reală (după scara piesei) și pe planșă; fixare pe puncte de ancorare, intersecții și linii.
- *Radieră/foarfecă* (tasta X): trageți un cadru peste linii = elimină partea din interior (exact, inclusiv la curbe); clic pe o linie = o desparte acolo (foarfecă); Alt+clic = elimină segmentul.
- *Transformare:* selecție multiplă cu Ctrl/⌘+clic și Shift+clic. Cadru de selecție cu mânere în colțuri (mărime, respectiv scară) și mâner de rotire (Shift = pași de 15°) pentru unul sau mai multe obiecte. Câmpul „Transformare” cu punct de referință 3×3, X/Y, L/Î (proporțional, modifică scara), unghi și butoane (rotire ±90°/±15°, oglindire orizontală/verticală, ±10 %). Tastatură: Ctrl+←/→ rotire, Ctrl+↑/↓ mărime. Și ca instrumente în bara din stânga: mută (W), rotește (D) și scalează (K) – trageți oriunde pe planșă, în jurul punctului de referință ales; acționează și asupra unei singure imagini sau linii selectate.
- *Înlocuirea* imaginii sau a schiței: o versiune revizuită este așezată în același loc (centrul, rotirea și stratul se păstrează). *Lipire în poziția originală* (Ctrl+Shift+V), inclusiv pe o altă planșă.
- Grosimea liniei (implicit 0,5 pt), culoare, linii întrerupte/punctate, umplerea suprafețelor închise – inclusiv a suprafețelor delimitate de mai multe linii.
- Anulare cu Backspace sau Ctrl+Z, refacere cu Ctrl+Y.

**Vase și scară**
- *Reconstituie vasul:* din profilul desenat și diametrul buzei rezultă axa centrală, linia buzei și conturul exterior oglindit. Diametrele nesigure sunt redate cu linia buzei întreruptă. Un diametru din numele fișierului (de ex. `…_dm26_…`) este preluat automat.
- Partea opusă urmează automat modificările profilului („Oglindește automat partea opusă”; se poate dezactiva, de ex. pentru funduri). Părțile profilului aflate dincolo de axă (de pildă un fund) sunt ascunse.
- Diametrul poate fi tras direct în desen (romb portocaliu la capătul liniei buzei); valoarea din dreapta se actualizează odată cu el.
- *Creează fața interioară …:* curbă paralelă la distanța grosimii peretelui.
- *Aparține profilului vasului:* conturul exterior și partea oglindită rezultă din toate liniile marcate astfel; lacunele sunt completate cu linie întreruptă (în exterior, în interior și pe partea opusă).
- *Unește într-un singur vas:* un fragment de buză și un fragment de fund găsit ulterior (două piese) sunt aliniate pe axa comună și reunite. O schiță poate fi importată într-o piesă existentă; centrul ei se fixează pe axa vasului.
- Cine începe să deseneze în afara piesei selectate începe o piesă nouă. *Separă ca piesă separată* desparte părți din ea.
- Fiecare piesă are propria scară. Trageți de un colț pentru a schimba scara; inscripția (de ex. „(sc. 2:3)”) și legenda planșei se adaptează automat.
- *Corectează indicația de scară:* dacă mai târziu se observă o eroare de scanare sau de mărire, indicația poate fi modificată fără a schimba mărimea desenului pe foaie.
- Fotografiile pot fi calibrate cu ajutorul a două puncte aflate la o distanță cunoscută.
- Opțional, raza deasupra sau dedesubtul desenului („r = 13 cm”) și o bară de scară care se adaptează.

**Planșe**
- Planșe DIN A4 cu chenar, linii de separare orizontale și verticale între sectoare, titluri de sector și legendă automată.
- Dacă sectoarele au scări diferite, fiecare primește propriul rând de scară, iar legenda comună nu mai menționează scara.
- Fixare pe centrele sectoarelor, pe axa vasului (linia de separare interior/exterior) și pe înălțimea buzei desenelor vecine – poate fi dezactivată (tasta S; Alt apăsat la tragere = liber).
- Avertismente de limită: dacă o linie, o imagine sau un text traversează chenarul sau o linie de separare între sectoare, în stânga barei de stare apare un mic buton de avertizare; un clic evidențiază linia. Situația rămâne totuși permisă.
- Poziția „Planșa N” pentru fiecare planșă: automat (pare la stânga/impare la dreapta sau pare la dreapta/impare la stânga, valabil în tot proiectul pentru planșele fără setare proprie), la stânga sau la dreapta.
- Fila Straturi: reordonarea desenelor și a părților lor, modificarea opacității, ascunderea elementelor.
- Stiluri prestabilite după publicații reale: *Standard*, *Archäologie im Rheinland*, *Bonner Jahrbücher*, *Kölner Jahrbuch* – fiecare setare poate fi ajustată individual, iar fonturile pot fi alese.
- Export ca SVG (vectorial), PNG sau JPG la 150–1200 dpi; schițele nu sunt incluse în export.

**Schimb de date cu CAD (DXF)**
- Import DXF pentru desene din AutoCAD, QGIS, Illustrator etc.: linii, polilinii, arce, cercuri, elipse, spline, texte și blocuri.
- Export DXF: piesele selectate în mărime reală sau întreaga planșă la dimensiunea hârtiei; straturi pentru chenar, piese și inscripții; liniile întrerupte se păstrează, curbele sunt scrise ca spline. Imaginile nu sunt incluse în DXF.
- DWG este un format închis Autodesk: un fișier DWG este recunoscut, cu indicația de a-l salva în AutoCAD ca DXF (sau de a-l converti cu ODA File Converter, gratuit).

**Limbi**
- Interfață în germană, engleză, franceză, italiană, greacă, turcă, română și spaniolă – comutare prin steagul din dreapta sus.
- Limba textelor de pe planșă („Tafel 1” / „Plate 1” / „Planșa 1”, „o treime din mărimea naturală” …) se setează separat pentru fiecare document.

| Fixare, stil Kölner Jahrbuch | Trasarea unei schițe |
|---|---|
| ![Fixare](docs/screenshots/02_kjb_einrasten.png) | ![Trasare](docs/screenshots/03_nachzeichnen.png) |
| **Straturi, interfață în greacă, stil Bonner Jahrbücher** | **Interfață în engleză, stil Archäologie im Rheinland** |
| ![Straturi](docs/screenshots/04_ebenen_griechisch.png) | ![Stil AiR](docs/screenshots/05_air_englisch.png) |

Planșă exportată (PNG): [docs/screenshots/06_export_tafel.png](docs/screenshots/06_export_tafel.png)

## Primii pași

### Versiunea desktop (Python)

Cerințe: Python 3.10 sau mai nou și trei pachete:

```bash
pip install PySide6-Essentials numpy pillow
python native/main.py
```

Pe Windows este suficient un dublu clic pe `PotteryDrawer (Python) starten.bat`. Un fișier de proiect poate fi transmis ca argument: `python native/main.py my_plates.potterydrawer.json`.

### Versiunea pentru browser

Deschideți `index.html` într-un browser actual (Chrome, Edge, Firefox). Pentru ca salvarea automată intermediară să funcționeze fiabil, se recomandă să porniți programul prin micul server local:

```bash
python potterydrawer_browser.py
```

Pe Windows: dublu clic pe `PotteryDrawer (Browser) starten.bat`. Nimic nu este trimis pe internet; toate datele rămân pe calculatorul dumneavoastră.

## Fișiere de proiect

Proiectele sunt salvate ca `*.potterydrawer.json` (cu imaginile încorporate). Ambele versiuni citesc și scriu același format, așa că puteți trece oricând de la una la alta. Fișierele create sub numele anterior *Scherbenzeichner* (`*.scherben.json`) pot fi deschise în continuare.

## Comenzi rapide de la tastatură (selecție)

| Tastă | Funcție | Tastă | Funcție |
|---|---|---|---|
| V | Selecție | A | Selecție directă (puncte, mânere) |
| P | Stilou | B | Desen liber |
| L / R / E | Linie, dreptunghi, elipsă | G / T | Umplere, text |
| Backspace / Ctrl+Z | Anulează | Ctrl+Y | Refă |
| S | Fixare pornită/oprită | N | Începe o piesă nouă |
| M | Măsurare | X | Radieră/foarfecă |
| W, D | Mută, rotește | K | Scalează (mărește/micșorează) |
| I | Adaugă punct pe o linie | U | Șterge punct |
| Ctrl+← / → | Rotire | Ctrl+↑ / ↓ | Modificare mărime |
| Ctrl+Shift+V | Lipire în poziția originală | O | Schițe afișate/ascunse |
| F1 | Ajutor | | |

## Pentru dezvoltatori

```
index.html, style.css, js/   versiunea pentru browser
native/                      versiunea desktop (PySide6): main.py, scherben/, tests/
i18n/                        traduceri (folosite în comun de ambele versiuni)
tools/gen_i18n.py            generează js/i18n.js, --check verifică toate traducerile
```

Testele versiunii desktop: `python native/tests/test_<name>.py` (unele teste necesită scanări de exemplu care nu fac parte din repository). Verificarea traducerilor: `python tools/gen_i18n.py --check`.

## Declinarea răspunderii

PotteryDrawer este oferit „ca atare”, fără nicio garanție, expresă sau implicită, în special privind vandabilitatea, adecvarea pentru un anumit scop sau neîncălcarea drepturilor terților. Utilizarea se face pe propria răspundere.

- Autorul nu își asumă nicio răspundere pentru daune de orice fel, în special pentru pierderi de date, exporturi defecte sau rezultate greșite.
- Dimensiunile, scările, diametrele și razele sunt calculate pe baza datelor introduse de dumneavoastră (rezoluția scanării, calibrarea, scara aleasă). Vă rugăm să le verificați personal înainte de a folosi desenele și planșele în publicații sau rapoarte.
- Șabloanele de stil „Archäologie im Rheinland”, „Bonner Jahrbücher” și „Kölner Jahrbuch” sunt aproximări realizate după pagini publicate. PotteryDrawer nu este afiliat acestor publicații sau editorilor lor și nu este autorizat sau recomandat de aceștia; numele sunt folosite doar pentru a descrie macheta. Sunt determinante întotdeauna normele actuale pentru autori ale revistei respective.
- Faceți periodic copii de siguranță ale fișierelor de proiect.

## Licență și sprijin

© 2026 Peter Meurer – software open source sub licența **GNU General Public License v3** (vezi [LICENSE](LICENSE)). Fără nicio garanție; utilizarea se face pe propria răspundere.

A funcționat? [Faceți-mi cinste cu o bere de malț!](https://paypal.me/PeMeurer)
