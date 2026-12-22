<p align="center">
<a href="README.md">English</a> ·
<a href="README.de.md">Deutsch</a> ·
<b>Français</b> ·
<a href="README.it.md">Italiano</a> ·
<a href="README.el.md">Ελληνικά</a> ·
<a href="README.tr.md">Türkçe</a> ·
<a href="README.ro.md">Română</a> ·
<a href="README.es.md">Español</a>
</p>

# PotteryDrawer

**Logiciel de dessin vectoriel pour les dessins archéologiques de céramique et les planches de publication.**

Importer des esquisses de tessons au crayon, les décalquer en traits vectoriels nets, restituer le vase à partir du profil et du diamètre à l'ouverture, disposer le tout à l'échelle sur des planches DIN A4 et l'exporter en SVG, PNG ou JPG – prêt pour un rapport de fouille, un mémoire ou une revue.

PotteryDrawer existe en deux versions, avec les mêmes fonctions et le même format de projet :

- **Version de bureau (Python) :** logiciel autonome avec sa propre fenêtre (PySide6), sans navigateur.
- **Version navigateur :** fonctionne dans tout navigateur récent, y compris hors ligne depuis un dossier local.

**Téléchargement :** des programmes prêts à l’emploi pour Windows et macOS sont disponibles sous [Releases](https://github.com/pemeurer/PotteryDrawer/releases/latest) – sans installation de Python.

![Planche dans le style standard](docs/screenshots/01_tafel_standard.png)

## Fonctions

**Dessiner et décalquer**
- Importer des esquisses au crayon numérisées (PNG, JPG, TIFF). La résolution de numérisation est lue dans le fichier ; le dessin apparaît en grandeur réelle (1:1) et s'affiche à l'échelle de la planche (par défaut éch. 1:3).
- Plume comme dans Illustrator ou Photoshop : clic = angle, glisser = courbe, un clic sur le point de départ ferme la ligne. S'y ajoutent les outils main levée, ligne, rectangle et ellipse.
- Modifier à tout moment les lignes existantes : les prolonger ou les relier, ajouter ou supprimer des points d'ancrage, courber un segment en le faisant glisser (seul le segment déplacé est modifié), sélectionner des points avec un cadre, scinder une ligne, inverser son sens. Poignées de Bézier comme dans Illustrator ou GIMP : un point d'ancrage sélectionné affiche ses propres poignées ainsi que les poignées des points voisins tournées vers lui. Deux outils de la barre ajoutent ou suppriment des points d'un clic sur n'importe quelle ligne : *Ajouter un point* (I) et *Supprimer un point* (U ; les deux points voisins sont alors reliés directement).
- Magnétisme pendant la modification : les points d'ancrage déplacés, les nouveaux points de la plume ainsi que le début et la fin des nouvelles lignes s'accrochent aux extrémités de lignes, aux points d'ancrage, aux intersections et aux lignes.
- *Mesurer* (règle, touche M) : glisser = distance, clic sur une ligne = sa longueur ou son périmètre. Valeurs affichées en grandeur réelle (d'après l'échelle de l'objet) et sur la planche ; magnétisme sur les points d'ancrage, les intersections et les lignes.
- *Gomme/ciseaux* (touche X) : tracer un cadre sur des lignes = supprimer la partie qu'il contient (avec précision, y compris sur les courbes) ; clic sur une ligne = la couper à cet endroit (ciseaux) ; Alt+clic = supprimer un segment.
- *Transformer :* sélection multiple par Ctrl/⌘+clic et Maj+clic. Cadre de sélection avec poignées d'angle (taille ou échelle) et poignée de rotation (Maj = pas de 15°) pour un ou plusieurs objets. Champ « Transformer » avec point de référence 3×3, X/Y, L/H (proportionnel, modifie l'échelle), angle et boutons (pivoter de ±90°/±15°, retourner horizontalement/verticalement, ±10 %). Clavier : Ctrl+←/→ pour pivoter, Ctrl+↑/↓ pour la taille. Aussi comme outils dans la barre de gauche : déplacer (W), faire pivoter (D) et mettre à l'échelle (K) – glisser n'importe où sur la planche, autour du point de référence choisi ; ils agissent aussi sur une seule image ou ligne sélectionnée.
- *Remplacer* une image ou une esquisse : une version retravaillée prend exactement la même place (centre, rotation et calque sont conservés). *Coller sur place* (Ctrl+Maj+V), y compris sur une autre planche.
- Épaisseur du trait (par défaut 0,5 pt), couleur, traits tiretés/pointillés, remplissage des surfaces fermées – y compris des surfaces délimitées par plusieurs lignes.
- Annuler avec Retour arrière ou Ctrl+Z, rétablir avec Ctrl+Y.

**Vases et échelle**
- *Restituer le vase :* à partir du profil dessiné et du diamètre à l'ouverture, PotteryDrawer génère l'axe central, la ligne du bord et le contour extérieur symétrique. Les diamètres incertains sont représentés par une ligne du bord interrompue. Un diamètre figurant dans le nom du fichier (p. ex. `…_dm26_…`) est repris automatiquement.
- Le côté opposé suit automatiquement les modifications du profil (« Symétrie automatique du côté opposé », désactivable, p. ex. pour les fonds). Les parties du profil situées au-delà de l'axe (un fond, par exemple) sont masquées.
- Faire glisser le diamètre directement dans le dessin (losange orange à l'extrémité de la ligne du bord) ; la valeur affichée à droite est mise à jour en conséquence.
- *Créer la face interne … :* courbe parallèle à une distance égale à l'épaisseur de la paroi.
- *Fait partie du profil du vase :* le contour extérieur et la symétrie sont générés à partir de toutes les lignes ainsi marquées ; les lacunes sont complétées en tireté (à l'extérieur, à l'intérieur et sur le côté opposé).
- *Réunir en un seul vase :* un tesson de bord et un tesson de fond trouvé plus tard (deux objets) sont alignés sur l'axe commun et réunis. Une esquisse peut être importée dans un objet existant ; son centre s'accroche à l'axe du vase.
- Commencer à dessiner en dehors de l'objet sélectionné crée un nouvel objet. *Détacher comme objet distinct* sépare des éléments.
- Chaque objet a sa propre échelle. Faire glisser un coin = changer l'échelle ; l'étiquette (p. ex. « (éch. 2:3) ») et la légende de la planche s'adaptent.
- *Corriger l'indication d'échelle :* si l'on remarque après coup une erreur de numérisation ou d'agrandissement, l'indication peut être modifiée sans changer la taille du dessin sur la feuille.
- Les photos peuvent être étalonnées à l'aide de deux points dont la distance est connue.
- Au choix, rayon au-dessus ou au-dessous du dessin (« r = 13 cm ») et barre d'échelle qui s'adapte.

**Planches**
- Planches DIN A4 avec cadre, lignes de séparation horizontales et verticales entre les zones, titres des zones et légende automatique.
- Si les zones ont des échelles différentes, chacune reçoit sa propre ligne d'échelle et la légende commune n'indique pas d'échelle.
- Magnétisme sur le centre des zones, sur l'axe du vase (ligne intérieur/extérieur) et sur la hauteur du bord des dessins voisins – désactivable (touche S, Alt en faisant glisser = libre).
- Avertissements de limite : lorsqu'une ligne, une image ou un texte franchit le cadre ou une ligne de séparation entre zones, un petit bouton d'avertissement apparaît à gauche dans la barre d'état ; un clic met la ligne en évidence. Cela reste néanmoins autorisé.
- Position de « Planche N » pour chaque planche : automatique (paires à gauche/impaires à droite ou paires à droite/impaires à gauche, valable pour tout le projet pour les planches sans réglage propre), à gauche ou à droite.
- Onglet Calques : réordonner les dessins et leurs éléments, modifier l'opacité, masquer des éléments.
- Styles prédéfinis d'après des publications réelles : *Standard*, *Archäologie im Rheinland*, *Bonner Jahrbücher*, *Kölner Jahrbuch* – chaque réglage peut être ajusté individuellement, les polices sont au choix.
- Export en SVG (vectoriel), PNG ou JPG de 150 à 1200 dpi ; les esquisses ne sont pas exportées.

**Échange avec la CAO (DXF)**
- Import DXF de dessins provenant d'AutoCAD, QGIS, Illustrator, etc. : lignes, polylignes, arcs, cercles, ellipses, splines, textes et blocs.
- Export DXF : objets sélectionnés en grandeur réelle ou planche entière à la taille du papier ; calques distincts pour le cadre, les objets et les légendes ; les traits tiretés sont conservés, les courbes sont écrites sous forme de splines. Les images ne sont pas incluses dans le DXF.
- Le DWG est un format fermé d'Autodesk : un fichier DWG est reconnu, avec l'indication de l'enregistrer en DXF dans AutoCAD (ou de le convertir avec l'outil gratuit ODA File Converter).

**Langues**
- Interface en allemand, anglais, français, italien, grec, turc, roumain et espagnol – changement de langue par le drapeau en haut à droite.
- La langue des textes de la planche (« Tafel 1 » / « Plate 1 » / « Planche 1 », « au tiers de la grandeur nature » …) se règle séparément pour chaque document.

| Magnétisme, style Kölner Jahrbuch | Décalquer une esquisse |
|---|---|
| ![Magnétisme](docs/screenshots/02_kjb_einrasten.png) | ![Décalquer](docs/screenshots/03_nachzeichnen.png) |
| **Calques, interface en grec, style Bonner Jahrbücher** | **Interface en anglais, style Archäologie im Rheinland** |
| ![Calques](docs/screenshots/04_ebenen_griechisch.png) | ![Style AiR](docs/screenshots/05_air_englisch.png) |

Planche exportée (PNG) : [docs/screenshots/06_export_tafel.png](docs/screenshots/06_export_tafel.png)

## Démarrage

### Version de bureau (Python)

Prérequis : Python 3.10 ou plus récent et trois paquets :

```bash
pip install PySide6-Essentials numpy pillow
python native/main.py
```

Sous Windows, un double-clic sur `PotteryDrawer (Python) starten.bat` suffit. Un fichier de projet peut être passé en argument : `python native/main.py mes_planches.potterydrawer.json`.

### Version navigateur

Ouvrir `index.html` dans un navigateur récent (Chrome, Edge, Firefox). Pour que la sauvegarde automatique fonctionne de manière fiable, le mieux est de passer par le petit serveur local :

```bash
python potterydrawer_browser.py
```

Sous Windows : double-clic sur `PotteryDrawer (Browser) starten.bat`. Rien n'est envoyé sur Internet ; toutes les données restent sur votre ordinateur.

## Fichiers de projet

Les projets sont enregistrés au format `*.potterydrawer.json` (images incorporées). Les deux versions lisent et écrivent le même format ; on peut donc passer de l'une à l'autre à tout moment. Les fichiers de l'ancien nom *Scherbenzeichner* (`*.scherben.json`) peuvent toujours être ouverts.

## Raccourcis clavier (sélection)

| Touche | Fonction | Touche | Fonction |
|---|---|---|---|
| V | Sélection | A | Sélection directe (points, poignées) |
| P | Plume | B | Main levée |
| L / R / E | Ligne, rectangle, ellipse | G / T | Remplir, texte |
| Retour arrière / Ctrl+Z | Annuler | Ctrl+Y | Rétablir |
| S | Activer/désactiver le magnétisme | N | Commencer un nouvel objet |
| M | Mesurer | X | Gomme/ciseaux |
| W, D | Déplacer, faire pivoter | K | Mettre à l'échelle (agrandir/réduire) |
| I | Ajouter un point sur une ligne | U | Supprimer un point |
| Ctrl+← / → | Pivoter | Ctrl+↑ / ↓ | Modifier la taille |
| Ctrl+Maj+V | Coller sur place | O | Afficher/masquer les esquisses |
| F1 | Aide | | |

## Pour les développeurs

```
index.html, style.css, js/   version navigateur
native/                      version de bureau (PySide6) : main.py, scherben/, tests/
i18n/                        traductions (communes aux deux versions)
tools/gen_i18n.py            génère js/i18n.js, --check vérifie toutes les traductions
```

Tests de la version de bureau : `python native/tests/test_<name>.py` (certains tests nécessitent des numérisations d'exemple qui ne font pas partie du dépôt). Vérification des traductions : `python tools/gen_i18n.py --check`.

## Clause de non-responsabilité

PotteryDrawer est fourni « tel quel », sans aucune garantie, expresse ou implicite, notamment de qualité marchande, d’adéquation à un usage particulier ou d’absence de contrefaçon. L’utilisation se fait à vos propres risques.

- L’auteur décline toute responsabilité pour les dommages de toute nature, en particulier les pertes de données, les exports défectueux ou les résultats erronés.
- Les dimensions, échelles, diamètres et rayons sont calculés à partir de vos données (résolution du scan, calibrage, échelle choisie). Vérifiez-les vous-même avant d’utiliser dessins et planches dans des publications ou des rapports.
- Les modèles de style « Archäologie im Rheinland », « Bonner Jahrbücher » et « Kölner Jahrbuch » sont des approximations tirées de pages publiées. PotteryDrawer n’est ni affilié à ces publications ou à leurs éditeurs, ni autorisé ou recommandé par eux ; les noms servent uniquement à décrire la mise en page. Suivez toujours les consignes aux auteurs en vigueur de la revue concernée.
- Sauvegardez régulièrement vos fichiers de projet.

## Licence et soutien

© 2026 Peter Meurer – logiciel libre sous licence **GNU General Public License v3** (voir [LICENSE](LICENSE)). Aucune garantie – utilisation à vos propres risques.

Ça a marché ? [Offrez-moi une bière de malt !](https://paypal.me/PeMeurer)
