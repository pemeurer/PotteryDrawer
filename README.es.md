<p align="center">
<a href="README.md">English</a> ·
<a href="README.de.md">Deutsch</a> ·
<a href="README.fr.md">Français</a> ·
<a href="README.it.md">Italiano</a> ·
<a href="README.el.md">Ελληνικά</a> ·
<a href="README.tr.md">Türkçe</a> ·
<a href="README.ro.md">Română</a> ·
<b>Español</b>
</p>

# PotteryDrawer

**Programa de dibujo vectorial para dibujos arqueológicos de cerámica y láminas de publicación.**

Importe los bocetos a lápiz de sus fragmentos cerámicos, cálquelos como líneas vectoriales limpias, reconstruya la vasija a partir del perfil y del diámetro del borde, disponga todo a escala en láminas DIN A4 y expórtelas como SVG, PNG o JPG: listas para la memoria de excavación, el trabajo de fin de grado o máster, la tesis o la revista.

PotteryDrawer existe en dos versiones con las mismas funciones y el mismo formato de proyecto:

- **Versión de escritorio (Python):** programa independiente con ventana propia (PySide6); no necesita navegador.
- **Versión de navegador:** funciona en cualquier navegador actual, también sin conexión desde una carpeta local.

**Descarga:** en [Releases](https://github.com/pemeurer/PotteryDrawer/releases/latest) hay programas listos para usar para Windows y macOS, sin necesidad de instalar Python.

![Lámina en el estilo estándar](docs/screenshots/01_tafel_standard.png)

## Funciones

**Dibujar y calcar**
- Importación de bocetos a lápiz escaneados (PNG, JPG, TIFF). La resolución del escaneo se lee del archivo; el dibujo aparece a tamaño real (1:1) y se muestra a la escala de la lámina (por defecto esc. 1:3).
- Pluma como en Illustrator o Photoshop: clic = esquina, arrastrar = curva, clic en el punto inicial = cerrar. Además, mano alzada, línea, rectángulo y elipse.
- Edición de líneas existentes en cualquier momento: continuarlas o unirlas, añadir o eliminar puntos de anclaje, curvar segmentos arrastrándolos (solo cambia el segmento arrastrado), seleccionar puntos con un marco, dividir líneas, invertir su dirección. Manejadores Bézier como en Illustrator o GIMP: un punto de anclaje seleccionado muestra sus propios manejadores y los manejadores contiguos de los puntos vecinos. Dos herramientas de la barra añaden o eliminan puntos con un clic en cualquier línea: *Añadir punto* (I) y *Eliminar punto* (U; los dos puntos vecinos se unen entonces directamente).
- Ajuste durante la edición: los puntos de anclaje arrastrados, los nuevos puntos de la pluma y el inicio y el final de las líneas nuevas se ajustan a extremos de línea, puntos de anclaje, intersecciones y líneas.
- *Medir* (regla, tecla M): arrastrar = distancia; clic en una línea = su longitud o su perímetro. Se indica a tamaño real (según la escala de la pieza) y en la lámina; se ajusta a puntos de anclaje, intersecciones y líneas.
- *Borrar/cortar* (tecla X): arrastrar un recuadro sobre líneas = eliminar la parte interior (con precisión, también en curvas); clic en una línea = dividirla en ese punto (tijeras); Alt+clic = eliminar el tramo.
- *Transformar:* selección múltiple con Ctrl/⌘+clic y Mayús+clic. Marco de selección con tiradores de esquina (tamaño o escala) y tirador de giro (Mayús = pasos de 15°) para uno o varios objetos. Campo «Transformar» con punto de referencia de 3×3, X/Y, An/Al (proporcional, cambia la escala), ángulo y botones (girar ±90°/±15°, reflejar horizontal/verticalmente, ±10 %). Teclado: Ctrl+←/→ girar, Ctrl+↑/↓ tamaño. También como herramientas en la barra izquierda: mover (W), girar (D) y escalar (K) – arrastrar en cualquier lugar de la lámina, alrededor del punto de referencia elegido; también actúan sobre una sola imagen o línea seleccionada.
- *Reemplazar* una imagen o un boceto: una versión revisada ocupa el mismo lugar (se conservan el centro, el giro y la capa). *Pegar en el mismo sitio* (Ctrl+Mayús+V), también en otra lámina.
- Grosor de línea (por defecto 0,5 pt), color, líneas discontinuas o punteadas, relleno de superficies cerradas, incluso de superficies delimitadas por varias líneas.
- Deshacer con la tecla Retroceso o Ctrl+Z, rehacer con Ctrl+Y.

**Vasijas y escala**
- *Reconstruir vasija:* a partir del perfil dibujado y del diámetro del borde se generan el eje central, la línea del borde y el contorno exterior simétrico. Los diámetros inciertos se representan con una línea de borde interrumpida. Un diámetro en el nombre del archivo (p. ej. `…_dm26_…`) se adopta automáticamente.
- El lado opuesto sigue automáticamente los cambios del perfil («Reflejar automáticamente el lado opuesto», desactivable, p. ej. para fondos). Las partes del perfil situadas más allá del eje (por ejemplo, un fondo) se ocultan.
- Arrastrar el diámetro directamente en el dibujo (rombo naranja al final de la línea del borde); el valor de la derecha se actualiza a la vez.
- *Crear el lado interior …:* curva paralela a la distancia del grosor de la pared.
- *Pertenece al perfil de la vasija:* el contorno exterior y el reflejo se generan a partir de todas las líneas así marcadas; los huecos se completan con líneas discontinuas (por fuera, por dentro y en el lado opuesto).
- *Unir en una sola vasija:* un fragmento de borde y un fragmento de fondo hallado más tarde (dos piezas) se alinean en el eje común y se fusionan. Un boceto puede importarse en una pieza existente; su centro se ajusta al eje de la vasija.
- Quien empieza a dibujar fuera de la pieza seleccionada comienza una pieza nueva. *Separar como pieza propia* desprende partes.
- Cada pieza tiene su propia escala. Arrastrar un tirador de esquina = cambiar la escala; el rótulo (p. ej. «(esc. 2:3)») y el pie de lámina se adaptan automáticamente.
- *Corregir indicación de escala:* si más tarde se detecta un error de escaneo o de ampliación, la indicación puede modificarse sin cambiar el tamaño del dibujo en la hoja.
- Las fotos pueden calibrarse mediante dos puntos de distancia conocida.
- Opcionalmente, radio encima o debajo del dibujo («r = 13 cm») y una barra de escala que se adapta.

**Láminas**
- Láminas DIN A4 con marco, líneas divisorias de sector horizontales y verticales, títulos de sector y pie de lámina automático.
- Si los sectores tienen escalas distintas, cada uno recibe su propia línea de escala y el pie común no indica ninguna escala.
- Ajuste a los centros de los sectores, al eje de la vasija (línea divisoria interior/exterior) y a la altura del borde de los dibujos vecinos; desactivable (tecla S, Alt al arrastrar = libre).
- Avisos de límite: si una línea, una imagen o un texto cruza el marco o una línea divisoria de sector, aparece a la izquierda de la barra de estado un pequeño botón de aviso; un clic resalta la línea. Aun así, sigue estando permitido.
- Posición de «Lámina N» en cada lámina: automática (pares a la izquierda/impares a la derecha o pares a la derecha/impares a la izquierda, válida para todo el proyecto en las láminas sin ajuste propio), a la izquierda o a la derecha.
- Pestaña Capas: reordenar los dibujos y sus partes, cambiar la opacidad, ocultar elementos.
- Plantillas de estilo basadas en publicaciones reales: *Estándar*, *Archäologie im Rheinland*, *Bonner Jahrbücher*, *Kölner Jahrbuch*; cada ajuste puede modificarse por separado y las fuentes son seleccionables.
- Exportación como SVG (vectorial), PNG o JPG con 150–1200 dpi; los bocetos no se exportan.

**Intercambio con CAD (DXF)**
- Importación DXF de dibujos de AutoCAD, QGIS, Illustrator, etc.: líneas, polilíneas, arcos, círculos, elipses, splines, textos y bloques.
- Exportación DXF: las piezas seleccionadas a tamaño real o la lámina completa a tamaño de papel; capas para el marco, las piezas y los rótulos; las líneas discontinuas se conservan y las curvas se escriben como splines. Las imágenes no se incluyen en el DXF.
- DWG es un formato cerrado de Autodesk: un archivo DWG se reconoce y se muestra la indicación de guardarlo en AutoCAD como DXF (o de convertirlo con el ODA File Converter gratuito).

**Idiomas**
- Interfaz en alemán, inglés, francés, italiano, griego, turco, rumano y español; se cambia con la bandera de arriba a la derecha.
- El idioma de los textos de la lámina («Lámina 1» / «Tafel 1» / «Plate 1», «un tercio del tamaño natural» …) se configura por separado para cada documento.

| Ajuste, estilo Kölner Jahrbuch | Calcado de un boceto |
|---|---|
| ![Ajuste](docs/screenshots/02_kjb_einrasten.png) | ![Calcado](docs/screenshots/03_nachzeichnen.png) |
| **Capas, interfaz en griego, estilo Bonner Jahrbücher** | **Interfaz en inglés, estilo Archäologie im Rheinland** |
| ![Capas](docs/screenshots/04_ebenen_griechisch.png) | ![Estilo AiR](docs/screenshots/05_air_englisch.png) |

Lámina exportada (PNG): [docs/screenshots/06_export_tafel.png](docs/screenshots/06_export_tafel.png)

## Primeros pasos

### Versión de escritorio (Python)

Requisitos: Python 3.10 o posterior y tres paquetes:

```bash
pip install PySide6-Essentials numpy pillow
python native/main.py
```

En Windows basta con hacer doble clic en `PotteryDrawer (Python) starten.bat`. Se puede pasar un archivo de proyecto como argumento: `python native/main.py mis_laminas.potterydrawer.json`.

### Versión de navegador

Abra `index.html` en un navegador actual (Chrome, Edge, Firefox). Para que el guardado automático intermedio funcione de forma fiable, lo mejor es iniciarlo a través del pequeño servidor local:

```bash
python potterydrawer_browser.py
```

En Windows: doble clic en `PotteryDrawer (Browser) starten.bat`. No se envía nada a internet; todos los datos permanecen en su propio ordenador.

## Archivos de proyecto

Los proyectos se guardan como `*.potterydrawer.json` (con las imágenes incrustadas). Ambas versiones leen y escriben el mismo formato, de modo que se puede cambiar de una a otra en cualquier momento. Los archivos del nombre anterior *Scherbenzeichner* (`*.scherben.json`) se pueden seguir abriendo.

## Atajos de teclado (selección)

| Tecla | Función | Tecla | Función |
|---|---|---|---|
| V | Selección | A | Selección directa (puntos, manejadores) |
| P | Pluma | B | Mano alzada |
| L / R / E | Línea, rectángulo, elipse | G / T | Rellenar, texto |
| Retroceso / Ctrl+Z | Deshacer | Ctrl+Y | Rehacer |
| S | Activar/desactivar ajuste | N | Empezar una pieza nueva |
| M | Medir | X | Borrar/cortar |
| W, D | Mover, girar | K | Escalar (ampliar/reducir) |
| I | Añadir punto en una línea | U | Eliminar punto |
| Ctrl+← / → | Girar | Ctrl+↑ / ↓ | Cambiar el tamaño |
| Ctrl+Mayús+V | Pegar en el mismo sitio | O | Mostrar/ocultar bocetos |
| F1 | Ayuda | | |

## Para desarrolladores

```
index.html, style.css, js/   versión de navegador
native/                      versión de escritorio (PySide6): main.py, scherben/, tests/
i18n/                        traducciones (compartidas por ambas versiones)
tools/gen_i18n.py            genera js/i18n.js, --check comprueba todas las traducciones
```

Pruebas de la versión de escritorio: `python native/tests/test_<name>.py` (algunas pruebas necesitan escaneos de ejemplo que no forman parte del repositorio). Comprobación de las traducciones: `python tools/gen_i18n.py --check`.

## Exención de responsabilidad

PotteryDrawer se ofrece «tal cual», sin garantía de ningún tipo, expresa o implícita, en particular de comerciabilidad, idoneidad para un fin determinado o no infracción de derechos de terceros. El uso es bajo su propia responsabilidad.

- El autor no asume ninguna responsabilidad por daños de ningún tipo, en particular por pérdida de datos, exportaciones defectuosas o resultados erróneos.
- Las medidas, escalas, diámetros y radios se calculan a partir de sus datos (resolución del escaneo, calibración, escala elegida). Compruébelos usted mismo antes de usar dibujos y láminas en publicaciones o informes.
- Las plantillas de estilo «Archäologie im Rheinland», «Bonner Jahrbücher» y «Kölner Jahrbuch» son aproximaciones basadas en páginas publicadas. PotteryDrawer no está vinculado a estas publicaciones ni a sus editores, ni ha sido autorizado o recomendado por ellos; los nombres se usan solo para describir la maquetación. Rigen siempre las normas de autor vigentes de la revista correspondiente.
- Haga copias de seguridad periódicas de sus archivos de proyecto.

## Licencia y apoyo

© 2026 Peter Meurer – software de código abierto bajo la **GNU General Public License v3** (véase [LICENSE](LICENSE)). Sin garantía: uso bajo su propia responsabilidad.

¿Le ha funcionado? [¡Invíteme a una cerveza sin alcohol!](https://paypal.me/PeMeurer)
