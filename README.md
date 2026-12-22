<p align="center">
<b>English</b> ·
<a href="README.de.md">Deutsch</a> ·
<a href="README.fr.md">Français</a> ·
<a href="README.it.md">Italiano</a> ·
<a href="README.el.md">Ελληνικά</a> ·
<a href="README.tr.md">Türkçe</a> ·
<a href="README.ro.md">Română</a> ·
<a href="README.es.md">Español</a>
</p>

# PotteryDrawer

**Vector drawing program for archaeological pottery drawings and publication plates.**

Import your pencil drawings of sherds, trace them as clean vector lines, reconstruct the vessel from profile and rim diameter, arrange everything to scale on A4 plates and export them as SVG, PNG or JPG — ready for a report, a thesis or a journal.

PotteryDrawer comes in two versions with the same features and the same project format:

- **Desktop version (Python):** a standalone program with its own window (PySide6). No browser needed.
- **Browser version:** runs in any current web browser, also offline from a local folder.

**Download:** ready-to-run programs for Windows and macOS are available under [Releases](https://github.com/pemeurer/PotteryDrawer/releases/latest) — no Python installation needed.

![Plate in the standard style](docs/screenshots/01_tafel_standard.png)

## Features

**Drawing and tracing**
- Import scanned pencil drawings (PNG, JPG, TIFF). The scan resolution is read from the file, so the drawing appears at its true size (1:1) and is shown at the plate scale (default 1:3).
- Pen tool like in Illustrator or Photoshop: click for corners, drag for curves, close on the start point. Freehand, line, rectangle and ellipse tools.
- Edit existing lines at any time: continue or join lines, add or delete anchor points, bend a segment by dragging it (only that segment changes), select points with a marquee, split a line, reverse its direction. Bezier handles like in Illustrator or GIMP: a selected anchor point shows its own handles and the facing handles of its neighbours. Two tools in the toolbar set or remove points with one click on any line: *Add point* (I) and *Delete point* (U, the two neighbouring points are then connected directly).
- Snapping while editing: dragged anchor points, new pen points and the start and end of new lines snap to line ends, anchor points, intersections and lines.
- *Measure* (ruler, key M): drag for a distance, click a line for its length or perimeter. Shown at actual size (using the scale of the find) and on the plate; snaps to anchor points, intersections and lines.
- *Erase/cut* (key X): drag a frame over lines to remove the part inside (exact, also on curves); click a line to split it there (scissors); Alt+click removes a segment.
- *Transform:* multiple selection with Ctrl/⌘-click and Shift-click. Selection frame with corner handles (size or scale) and a rotation handle (Shift = 15° steps) for one or several objects. A "Transform" box with 3×3 reference point, X/Y, W/H (proportional, changes the scale), angle and buttons (rotate ±90°/±15°, flip horizontally/vertically, ±10 %). Keyboard: Ctrl+←/→ rotate, Ctrl+↑/↓ size. Also as tools in the left toolbar: move (W), rotate (D) and scale (K) – drag anywhere on the plate, around the chosen reference point; they also act on a single selected image or line.
- *Replace* an image or pencil draft with a revised version in the same place (centre, rotation and layer are kept). *Paste in place* (Ctrl+Shift+V), also onto another plate.
- Line width (default 0.5 pt), colour, dashed/dotted lines, filling of closed areas — also areas enclosed by several lines.
- Undo with Backspace or Ctrl+Z, redo with Ctrl+Y.

**Vessels and scale**
- *Reconstruct vessel:* from the drawn profile and the rim diameter, PotteryDrawer creates the central axis, the rim line and the mirrored outer contour. Uncertain diameters are shown with an interrupted rim line. A diameter in the file name (e.g. `…_dm26_…`) is taken over automatically.
- The opposite side follows changes to the profile automatically ("Mirror opposite side automatically", can be switched off, e.g. for bases). Parts of the profile beyond the axis (such as a base) are hidden.
- Drag the diameter directly on the drawing (orange diamond at the end of the rim line); the value on the right is updated.
- *Create inner side …:* a parallel curve at the wall thickness.
- *Part of the vessel profile:* outer contour and mirrored side are built from all lines marked this way; gaps are completed with dashed lines (outside, inside and on the opposite side).
- *Join into one vessel:* a rim sherd and a base sherd found later (two finds) are aligned on the common axis and merged. A pencil draft can be imported into an existing find; its centre snaps to the vessel axis.
- Drawing that starts outside the selected find begins a new find. *Detach as separate find* splits parts off.
- Every find has its own scale. Drag a corner to rescale; the label (e.g. "(M. 2:3)") and the caption adapt automatically.
- *Correct scale statement:* if a scanning or enlargement error is noticed later, the stated scale can be changed without changing the size of the drawing on the sheet.
- Photos can be calibrated with two points of known distance.
- Optional radius above or below the drawing ("r = 13 cm") and an adaptive scale bar.

**Plates**
- DIN A4 plates with frame, horizontal and vertical section dividers, section headings and automatic captions.
- If sections use different scales, each section gets its own scale line and the common caption omits the scale.
- Snapping to section centres, to the vessel axis (the inside/outside divider) and to the rim height of neighbouring drawings — switchable (key S, Alt = free while dragging).
- Boundary warnings: when a line, image or text crosses the frame or a section divider, a small warning button appears at the left of the status bar; clicking it highlights the line. It is still allowed.
- Position of "Plate N" per plate: automatic (even left/odd right or even right/odd left, valid project-wide for plates without their own setting), left or right.
- Layers tab: reorder drawings and their parts, change opacity, hide elements.
- Style presets after real publications: *Standard*, *Archäologie im Rheinland*, *Bonner Jahrbücher*, *Kölner Jahrbuch* — every setting can be adjusted individually, fonts can be changed.
- Export as SVG (vector), PNG or JPG with 150–1200 dpi; pencil drafts are left out of the export.

**CAD exchange (DXF)**
- DXF import of drawings from AutoCAD, QGIS, Illustrator and others: lines, polylines, arcs, circles, ellipses, splines, texts and blocks.
- DXF export: selected finds at actual size or the whole plate at paper size; layers for frame, finds and labels; dashed lines are kept, curves are written as splines. Images are not included in the DXF.
- DWG is a closed Autodesk format: a DWG file is recognised, with a note to save it as DXF in AutoCAD (or convert it with the free ODA File Converter).

**Languages**
- User interface in German, English, French, Italian, Greek, Turkish, Romanian and Spanish — switch with the flag at the top right.
- The language of the plate texts ("Tafel 1" / "Plate 1" / "Planche 1", "one-third natural size" …) is set separately per document.

| Snapping and Kölner Jahrbuch style | Tracing a pencil draft |
|---|---|
| ![Snapping](docs/screenshots/02_kjb_einrasten.png) | ![Tracing](docs/screenshots/03_nachzeichnen.png) |
| **Layers, Greek interface, Bonner Jahrbücher style** | **English interface, Archäologie im Rheinland style** |
| ![Layers](docs/screenshots/04_ebenen_griechisch.png) | ![AiR style](docs/screenshots/05_air_englisch.png) |

Exported plate (PNG): [docs/screenshots/06_export_tafel.png](docs/screenshots/06_export_tafel.png)

## Getting started

### Desktop version (Python)

Requirements: Python 3.10 or newer and three packages:

```bash
pip install PySide6-Essentials numpy pillow
python native/main.py
```

On Windows a double-click on `PotteryDrawer (Python) starten.bat` is enough. A project file can be passed as argument: `python native/main.py my_plates.potterydrawer.json`.

### Browser version

Open `index.html` in a current browser (Chrome, Edge, Firefox). For the automatic intermediate saving to work reliably, it is best started via the small local server:

```bash
python potterydrawer_browser.py
```

On Windows: double-click `PotteryDrawer (Browser) starten.bat`. Nothing is sent to the internet; all data stays on your computer.

## Project files

Projects are saved as `*.potterydrawer.json` (images embedded). Both versions read and write the same format, so you can switch between them at any time. Files of the earlier name *Scherbenzeichner* (`*.scherben.json`) can still be opened.

## Keyboard shortcuts (selection)

| Key | Function | Key | Function |
|---|---|---|---|
| V | Selection | A | Direct selection (points, handles) |
| P | Pen | B | Freehand |
| L / R / E | Line, rectangle, ellipse | G / T | Fill, text |
| Backspace / Ctrl+Z | Undo | Ctrl+Y | Redo |
| S | Snapping on/off | N | Start a new find |
| M | Measure | X | Erase/cut |
| W, D | Move, rotate | K | Scale (enlarge/reduce) |
| I | Add point on a line | U | Delete point |
| Ctrl+← / → | Rotate | Ctrl+↑ / ↓ | Change size |
| Ctrl+Shift+V | Paste in place | O | Show/hide pencil drafts |
| F1 | Help | | |

## For developers

```
index.html, style.css, js/   browser version
native/                      desktop version (PySide6): main.py, scherben/, tests/
i18n/                        translations (shared by both versions)
tools/gen_i18n.py            generates js/i18n.js, --check verifies all translations
```

Tests of the desktop version: `python native/tests/test_<name>.py` (some tests need sample scans that are not part of the repository). Translation check: `python tools/gen_i18n.py --check`.

## Disclaimer

PotteryDrawer is provided "as is", without warranty of any kind, express or implied, including but not limited to the warranties of merchantability, fitness for a particular purpose and non-infringement. Use is at your own risk.

- The author accepts no liability for damages of any kind, in particular for data loss, faulty exports or wrong results.
- Dimensions, scales, diameters and radii are calculated from your input (scan resolution, calibration, chosen scale). Please check them yourself before using drawings and plates in publications or reports.
- The style presets "Archäologie im Rheinland", "Bonner Jahrbücher" and "Kölner Jahrbuch" are approximations derived from published pages. PotteryDrawer is not affiliated with, authorised or endorsed by these publications or their publishers; the names are used only to describe the layout. Always follow the current author guidelines of the respective journal.
- Make regular backups of your project files.

## Licence and support

© 2026 Peter Meurer — open source software under the **GNU General Public License v3** (see [LICENSE](LICENSE)). No warranty; use at your own risk.

Did it work? [Buy me a malt beer!](https://paypal.me/PeMeurer)
