*This project has been created as part of the 42 curriculum by jvan-ges.*

# A-Maze-ing

## Description

A-Maze-ing est un générateur de labyrinthes en Python 3.10 ou supérieur,
accompagné d'un visualiseur interactif dans le terminal. Le programme lit un
fichier de configuration `KEY=VALUE`, génère un labyrinthe reproductible et
écrit ses murs en hexadécimal, son entrée, sa sortie et son plus court chemin
dans un fichier de sortie. L'affichage représente les murs, le motif fermé
**42**, l'entrée (`E`), la sortie (`X`) et le plus court chemin (`*`).

Deux modes sont disponibles :

- **Parfait** : un arbre couvrant offrant exactement un chemin entre deux
  cellules ouvertes.
- **Non parfait** (par défaut) : un plateau connecté et tressé de type Pac-Man,
  avec au moins deux chemins indépendants, aucune zone ouverte de 3x3 et au
  maximum deux culs-de-sac.

L'implémentation n'utilise que la bibliothèque standard de Python lors de son
exécution. Le générateur réutilisable est aussi distribué séparément sous le
nom `mazegen`.

## Instructions

### Installation

L'utilisation d'un environnement virtuel est recommandée :

```sh
python3 -m venv .venv
. .venv/bin/activate
make install
```

La commande `make install` installe les outils de développement et le paquet
local en mode modifiable. Aucune installation n'est nécessaire pour exécuter
directement l'application depuis ce répertoire.

### Exécution

```sh
python3 a_maze_ing.py config.txt
# ou
make run
```

Pour utiliser une autre configuration : `make run CONFIG=ma_config.txt`.
Pendant une session interactive, les commandes suivantes sont disponibles :

| Touche | Action |
| --- | --- |
| `r` | Générer un nouveau labyrinthe aléatoire et l'enregistrer |
| `p` | Afficher ou masquer le plus court chemin |
| `c` | Parcourir les six couleurs de murs |
| `q` | Quitter |

Dans une session non interactive, le labyrinthe est affiché une seule fois,
sans couleurs. `DISPLAY=False` permet d'écrire le fichier de sortie sans
affichage. La commande `make debug` exécute l'application avec `pdb`.

### Vérifications et tests

```sh
make test
make lint
make lint-strict
make clean
```

Les tests unitaires couvrent la reproductibilité, la cohérence des murs, la
connectivité, les cycles, les plus courts chemins, les petits labyrinthes, le
motif 42, les erreurs de configuration, les fichiers de sortie et l'interface
de la ligne de commande.

## Fichier de configuration

Le fichier contient une paire `KEY=VALUE` par ligne. Les lignes vides et celles
dont le premier caractère non blanc est `#` sont ignorées. Les clés ne sont pas
sensibles à la casse, mais la forme majuscule ci-dessous est recommandée. Les
clés inconnues ou en double sont refusées avec une erreur indiquant leur ligne.

| Clé | Obligatoire | Défaut | Signification |
| --- | --- | --- | --- |
| `WIDTH` | oui | — | Nombre positif de colonnes |
| `HEIGHT` | oui | — | Nombre positif de lignes |
| `ENTRY` | oui | — | Coordonnées `x,y` de l'entrée, à partir de zéro |
| `EXIT` | oui | — | Coordonnées différentes et valides de la sortie |
| `OUTPUT_FILE` | oui | — | Fichier texte de destination |
| `PERFECT` | oui | — | `True` pour un labyrinthe parfait |
| `SEED` | non | aléatoire | Entier assurant la reproductibilité |
| `ALGORITHM` | non | `backtracker` | `backtracker` ou `prim` |
| `DISPLAY` | non | `True` | Activer l'affichage dans le terminal |
| `COLOR` | non | `cyan` | Couleur initiale des murs |

Les valeurs booléennes acceptées sont `True`/`False`, `yes`/`no`, `on`/`off`
et `1`/`0`. Les couleurs disponibles sont `cyan`, `blue`, `green`, `yellow`,
`magenta` et `white`. La taille totale est limitée à 1 000 000 de cellules afin
de refuser proprement les allocations déraisonnables.

Exemple :

```ini
WIDTH=20
HEIGHT=15
ENTRY=0,0
EXIT=19,14
OUTPUT_FILE=maze.txt
PERFECT=False
SEED=42
ALGORITHM=backtracker
DISPLAY=True
COLOR=cyan
```

Le fichier de sortie contient un chiffre hexadécimal majuscule par cellule. Les
bits 0, 1, 2 et 3 représentent respectivement les murs fermés nord, est, sud et
ouest. Les lignes de la grille sont suivies d'une ligne vide, de l'entrée
`x,y`, de la sortie `x,y` et du plus court chemin exprimé avec `N`, `E`, `S`
et `W`. Chaque ligne se termine par `\n`.

## Algorithme de génération et choix techniques

La grille commence avec ses quatre murs fermés dans chaque cellule. Le motif 42
est constitué de cellules entièrement fermées et placé aussi près que possible
du centre. Son placement évite l'entrée, la sortie, les coins et le centre
lorsque nécessaire, tout en vérifiant qu'il ne déconnecte pas les autres
cellules. D'autres positions sont essayées si un placement empêche d'obtenir un
plateau non parfait jouable. Si la grille ou ses cellules protégées ne
permettent aucun placement valide, un avertissement explique l'omission. Cet
avertissement reste visible dans l'affichage interactif.

Le labyrinthe initial est un arbre couvrant aléatoire sur toutes les cellules
ne faisant pas partie du motif :

- **Recursive backtracker**, implémenté de façon itérative, effectue un parcours
  en profondeur aléatoire avec une pile explicite pour les retours en arrière.
  Il produit de longs corridors sinueux, adaptés à un labyrinthe classique.
- **Prim randomisé** choisit aléatoirement une arête à la frontière de l'arbre
  en croissance. Il produit une distribution différente, avec des branches plus
  courtes.

Le backtracker est l'algorithme par défaut, car son implémentation est compacte,
itérative, linéaire en nombre de cellules et indépendante de la limite de
récursion de Python. Prim est proposé comme algorithme supplémentaire.

En mode non parfait, une passe de tressage ouvre les murs des culs-de-sac puis
ajoute des boucles. Toute ouverture créant un bloc 3x3 entièrement ouvert est
refusée. Le générateur vérifie la connectivité, la réciprocité des murs, les
bordures fermées, au moins deux chemins indépendants entre l'entrée et la
sortie, ainsi qu'un nombre de cycles indépendants d'au moins deux. Deux
renfoncements provoqués par le motif 42 peuvent subsister ; les plateaux sans
motif peuvent être entièrement dépourvus de culs-de-sac.

Un parcours en largeur calcule un plus court chemin. La vérification des deux
chemins utilise deux recherches de chemins augmentants de capacité unitaire.
Elle garantit ainsi qu'ils ne partagent aucune arête, au lieu de simplement
compter des boucles sans rapport ailleurs sur le plateau.

## Module réutilisable

Toute la logique de génération, de résolution, de validation et de
sérialisation se trouve dans le module autonome `mazegen.py`. Sa docstring
contient un exemple de démarrage rapide. Le paquet ne dépend ni du visualiseur
ni de l'analyseur de configuration.

Construire le paquet wheel depuis les sources du dépôt :

```sh
. .venv/bin/activate
make build
python3 -m pip install ./mazegen-1.0.0-py3-none-any.whl
```

Exemple d'utilisation dans un autre projet :

```python
from mazegen import MazeGenerator

maze = MazeGenerator(
    width=30,
    height=20,
    entry=(0, 0),
    exit=(29, 19),
    perfect=True,
    seed=1234,
    algorithm="backtracker",
)
grid = maze.generate()             # grid[y][x] : masque de murs, de 0 à 15
solution = maze.shortest_path()    # par exemple « EESSE... »
coordinates = maze.path_cells()    # [(0, 0), (1, 0), ...]
maze.write("maze.txt")

# Inspection facultative :
print(maze.pattern_cells)           # cellules fermées formant le motif 42
print(maze.dead_ends, maze.cycle_count)
maze.validate()                     # lève MazeError si la structure est invalide
```

Un nouvel appel à `generate()` sur la même instance reproduit sa grille
initiale. Pour obtenir un autre labyrinthe, créer une instance sans `seed` ou
avec une graine différente. `MazeError` signale les paramètres invalides, les
plateaux impossibles et les accès effectués avant la génération.

Le générateur est publié sous licence MIT dans `LICENSE.md`. Cette licence
autorise explicitement sa réutilisation, sa modification et sa distribution
dans des projets ultérieurs.

## Équipe et gestion du projet

Le projet est réalisé en solo : **jvan-ges** est responsable de la conception,
des algorithmes, de l'affichage terminal, du paquet, de la documentation et des
tests.

La planification initiale comprenait : (1) définir le modèle des murs et le
lecteur de configuration, (2) implémenter et valider le générateur parfait,
(3) ajouter le tressage et les plus courts chemins, (4) construire l'affichage
interactif, puis (5) créer et documenter le module réutilisable. Le placement
du motif a finalement demandé davantage de travail que prévu : les petites
grilles et les placements près des bords ont nécessité des vérifications de
connectivité et plusieurs emplacements de repli. La validation a donc été
développée en parallèle de la génération plutôt qu'à la fin du projet.

Les tests aléatoires avec de nombreuses graines et l'inspection directe du
rendu ASCII ont permis de repérer les murs asymétriques et les renfoncements
déconnectés. Les principales améliorations possibles seraient un affichage
graphique et une animation de la génération. Les outils utilisés sont Git,
Make, `unittest`, `flake8`, `mypy`, `build` et les environnements virtuels
Python.

## Ressources

- [Wikipédia — algorithmes de génération de labyrinthes](https://en.wikipedia.org/wiki/Maze_generation_algorithm) :
  arbres couvrants, parcours en profondeur aléatoire et algorithme de Prim.
- [Wikipédia — algorithmes de résolution de labyrinthes](https://en.wikipedia.org/wiki/Maze_solving_algorithm) :
  recherche de plus courts chemins et propriétés des labyrinthes.
- [Documentation Python](https://docs.python.org/fr/3/) : `random`,
  `collections`, `pathlib`, annotations de types et `unittest`.
- [PEP 257](https://peps.python.org/pep-0257/) et
  [PEP 8](https://peps.python.org/pep-0008/) : docstrings et style Python.
- [Documentation setuptools](https://setuptools.pypa.io/en/latest/userguide/pyproject_config.html) :
  création déclarative d'un paquet composé d'un seul module.

L'assistance de l'IA a servi à préparer et relire la structure du projet, les
validations algorithmiques, l'affichage terminal, les tests unitaires, les
métadonnées du paquet et cette documentation. Le code et les tests ont été
exécutés localement. Le placement du motif sur les petites grilles et les
propriétés des plateaux tressés ont fait l'objet de vérifications et
d'ajustements spécifiques pendant le développement.
