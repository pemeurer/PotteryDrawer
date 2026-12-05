<p align="center">
<a href="README.md">English</a> ·
<a href="README.de.md">Deutsch</a> ·
<a href="README.fr.md">Français</a> ·
<b>Italiano</b> ·
<a href="README.el.md">Ελληνικά</a> ·
<a href="README.tr.md">Türkçe</a> ·
<a href="README.ro.md">Română</a> ·
<a href="README.es.md">Español</a>
</p>

# PotteryDrawer

**Programma di disegno vettoriale per il disegno archeologico della ceramica e per le tavole da pubblicazione.**

Importare le bozze a matita dei frammenti, ricalcarle come linee vettoriali pulite, ricostruire il vaso a partire dal profilo e dal diametro dell'orlo, disporre tutto in scala su tavole DIN A4 ed esportarle in SVG, PNG o JPG: pronte per la relazione di scavo, la tesi o la rivista.

PotteryDrawer è disponibile in due versioni, con le stesse funzioni e lo stesso formato di progetto:

- **Versione desktop (Python):** programma autonomo con una propria finestra (PySide6), senza bisogno del browser.
- **Versione browser:** funziona in qualsiasi browser aggiornato, anche offline da una cartella locale.

**Download:** programmi pronti all’uso per Windows e macOS sono disponibili in [Releases](https://github.com/pemeurer/PotteryDrawer/releases/latest), senza installare Python.

![Tavola in stile standard](docs/screenshots/01_tafel_standard.png)

## Funzioni

**Disegno e ricalco**
- Importazione di bozze a matita scansionate (PNG, JPG, TIFF). La risoluzione della scansione viene letta dal file; il disegno compare in grandezza reale (1:1) ed è mostrato nella scala della tavola (predefinita 1:3).
- Penna come in Illustrator o Photoshop: clic = angolo, trascina = curva, clic sul punto iniziale = chiudi. Inoltre mano libera, linea, rettangolo ed ellisse.
- Le linee esistenti si possono modificare in qualsiasi momento: continuarle o unirle, aggiungere o eliminare punti di ancoraggio, curvare i segmenti trascinandoli, selezionare punti con un riquadro, dividere le linee, invertirne la direzione.
- Spessore della linea (predefinito 0,5 pt), colore, linee tratteggiate/punteggiate, riempimento di aree chiuse, anche di aree racchiuse da più linee.
- Annulla con Backspace o Ctrl+Z, ripeti con Ctrl+Y.

**Vasi e scala**
- *Ricostruisci vaso:* dal profilo disegnato e dal diametro dell'orlo si ottengono l'asse centrale, la linea dell'orlo e il contorno esterno speculare. I diametri incerti sono rappresentati con una linea dell'orlo interrotta. Un diametro indicato nel nome del file (ad es. `…_dm26_…`) viene acquisito automaticamente.
- Ogni reperto ha una propria scala. Trascinando un angolo si cambia la scala; l'etichetta (ad es. «(scala 2:3)») e la didascalia della tavola si adeguano.
- *Correggi indicazione di scala:* se in seguito si scopre un errore di scansione o di ingrandimento, l'indicazione può essere corretta senza modificare le dimensioni del disegno sul foglio.
- Le foto si possono calibrare tramite due punti a distanza nota.
- A scelta, raggio sopra o sotto il disegno («r = 13 cm») e una barra di scala che si adatta automaticamente.

**Tavole**
- Tavole DIN A4 con cornice, linee divisorie orizzontali e verticali tra i settori, titoli dei settori e didascalia automatica.
- Se i settori hanno scale diverse, ciascuno riceve una propria riga di scala e la didascalia comune non indica alcuna scala.
- Aggancio al centro dei settori, all'asse del vaso (linea interno/esterno) e all'altezza dell'orlo dei disegni vicini, disattivabile (tasto S, Alt durante il trascinamento = libero).
- Scheda Livelli: riordinare i disegni e le loro parti, cambiarne l'opacità, nasconderli.
- Stili ispirati a pubblicazioni reali: *Standard*, *Archäologie im Rheinland*, *Bonner Jahrbücher*, *Kölner Jahrbuch*; ogni impostazione è regolabile singolarmente e i caratteri sono a scelta.
- Esportazione in SVG (vettoriale), PNG o JPG da 150 a 1200 dpi; le bozze a matita non vengono esportate.

**Lingue**
- Interfaccia in tedesco, inglese, francese, italiano, greco, turco, rumeno e spagnolo: si cambia con la bandierina in alto a destra.
- La lingua dei testi della tavola («Tavola 1» / «Tafel 1» / «Plate 1», «un terzo del vero» …) si imposta separatamente per ogni documento.

| Aggancio, stile Kölner Jahrbuch | Ricalco di una bozza a matita |
|---|---|
| ![Aggancio](docs/screenshots/02_kjb_einrasten.png) | ![Ricalco](docs/screenshots/03_nachzeichnen.png) |
| **Livelli, interfaccia greca, stile Bonner Jahrbücher** | **Interfaccia inglese, stile Archäologie im Rheinland** |
| ![Livelli](docs/screenshots/04_ebenen_griechisch.png) | ![Stile AiR](docs/screenshots/05_air_englisch.png) |

Tavola esportata (PNG): [docs/screenshots/06_export_tafel.png](docs/screenshots/06_export_tafel.png)

## Avvio

### Versione desktop (Python)

Requisiti: Python 3.10 o successivo e tre pacchetti:

```bash
pip install PySide6-Essentials numpy pillow
python native/main.py
```

Su Windows basta un doppio clic su `PotteryDrawer (Python) starten.bat`. È possibile passare un file di progetto come argomento: `python native/main.py le_mie_tavole.potterydrawer.json`.

### Versione browser

Aprire `index.html` in un browser aggiornato (Chrome, Edge, Firefox). Perché il salvataggio automatico funzioni in modo affidabile, è consigliabile avviarla tramite il piccolo server locale:

```bash
python potterydrawer_browser.py
```

Su Windows: doppio clic su `PotteryDrawer (Browser) starten.bat`. Nulla viene trasmesso su Internet; tutti i dati restano sul proprio computer.

## File di progetto

I progetti vengono salvati come `*.potterydrawer.json` (con le immagini incorporate). Entrambe le versioni leggono e scrivono lo stesso formato, quindi si può passare dall'una all'altra in qualsiasi momento. I file creati con il programma quando si chiamava ancora *Scherbenzeichner* (`*.scherben.json`) si possono ancora aprire.

## Scorciatoie da tastiera (selezione)

| Tasto | Funzione | Tasto | Funzione |
|---|---|---|---|
| V | Selezione | A | Selezione diretta (punti, maniglie) |
| P | Penna | B | Mano libera |
| L / R / E | Linea, rettangolo, ellisse | G / T | Riempi, testo |
| Backspace / Ctrl+Z | Annulla | Ctrl+Y | Ripeti |
| S | Aggancio on/off | N | Inizia un nuovo reperto |
| O | Mostra/nascondi bozze a matita | F1 | Aiuto |

## Per gli sviluppatori

```
index.html, style.css, js/   versione browser
native/                      versione desktop (PySide6): main.py, scherben/, tests/
i18n/                        traduzioni (condivise da entrambe le versioni)
tools/gen_i18n.py            genera js/i18n.js, --check verifica tutte le traduzioni
```

Test della versione desktop: `python native/tests/test_<name>.py` (alcuni test richiedono scansioni di esempio che non si trovano nel repository). Verifica delle traduzioni: `python tools/gen_i18n.py --check`.

## Esclusione di responsabilità

PotteryDrawer è fornito «così com’è», senza alcuna garanzia, espressa o implicita, in particolare di commerciabilità, idoneità a uno scopo specifico o non violazione di diritti di terzi. L’uso avviene a proprio rischio.

- L’autore non si assume alcuna responsabilità per danni di qualsiasi tipo, in particolare per perdite di dati, esportazioni difettose o risultati errati.
- Misure, scale, diametri e raggi sono calcolati dai dati inseriti (risoluzione della scansione, calibrazione, scala scelta). Verificateli personalmente prima di usare disegni e tavole in pubblicazioni o relazioni.
- I modelli di stile «Archäologie im Rheinland», «Bonner Jahrbücher» e «Kölner Jahrbuch» sono approssimazioni ricavate da pagine pubblicate. PotteryDrawer non è affiliato a queste pubblicazioni o ai loro editori, né da essi autorizzato o raccomandato; i nomi servono solo a descrivere l’impaginazione. Valgono sempre le norme redazionali aggiornate della rivista.
- Eseguite regolarmente un backup dei file di progetto.

## Licenza e sostegno

© 2026 Peter Meurer – software open source sotto la **GNU General Public License v3** (vedi [LICENSE](LICENSE)). Nessuna garanzia – l'uso è a proprio rischio.

Ha funzionato? [Offrimi una birra al malto!](https://paypal.me/PeMeurer)
