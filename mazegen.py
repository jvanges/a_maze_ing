"""Générateur de labyrinthes réutilisable, sans dépendance externe.

Le module constitue à lui seul le paquet ``mazegen``. Exemple minimal :

    from mazegen import MazeGenerator

    maze = MazeGenerator(20, 15, (0, 0), (19, 14), seed=42)
    grid = maze.generate()
    print(maze.shortest_path())
    maze.write("maze.txt")

``grid[y][x]`` contient un entier dont les bits 0 à 3 représentent les murs
nord, est, sud et ouest. Les propriétés ``pattern_cells``, ``dead_ends`` et
``cycle_count`` permettent d'inspecter le résultat. Les algorithmes disponibles
sont ``backtracker`` (par défaut) et ``prim``. Une même graine produit toujours
le même labyrinthe.
"""

from collections import deque
from pathlib import Path
import random
from typing import TypeAlias

Cell: TypeAlias = tuple[int, int]
Grid: TypeAlias = list[list[int]]

NORTH = 1
EAST = 2
SOUTH = 4
WEST = 8
DIRECTIONS = (
    (0, -1, NORTH, "N"),
    (1, 0, EAST, "E"),
    (0, 1, SOUTH, "S"),
    (-1, 0, WEST, "W"),
)
OPPOSITE_WALL = {NORTH: SOUTH, EAST: WEST, SOUTH: NORTH, WEST: EAST}
PATTERN_ROWS = (
    "#...#..###.",
    "#...#.....#",
    "#####..###.",
    "....#.#....",
    "....#.#####",
)
PATTERN_WIDTH = 11
PATTERN_HEIGHT = 5
MAX_CELLS = 1_000_000


class MazeError(Exception):
    """Erreur de paramétrage ou de génération d'un labyrinthe."""


class MazeGenerator:
    """Génère, résout et exporte un labyrinthe orthogonal.

    Arguments:
        width: Nombre de cellules en largeur.
        height: Nombre de cellules en hauteur.
        entry: Coordonnées ``(x, y)`` de l'entrée.
        exit: Coordonnées ``(x, y)`` de la sortie.
        perfect: ``True`` pour un arbre couvrant, ``False`` pour un plateau
            tressé comportant plusieurs boucles.
        seed: Graine aléatoire reproductible ; une graine est tirée si absente.
        algorithm: ``backtracker`` ou ``prim``.
    """

    def __init__(
        self,
        width: int,
        height: int,
        entry: Cell,
        exit: Cell,
        perfect: bool = False,
        seed: int | None = None,
        algorithm: str = "backtracker",
    ) -> None:
        """Valide les paramètres et initialise un générateur vide."""
        if not isinstance(width, int) or not isinstance(height, int):
            raise MazeError("Les dimensions doivent être des entiers.")
        if width < 1 or height < 1:
            raise MazeError("Les dimensions doivent être positives.")
        if width * height > MAX_CELLS:
            raise MazeError(
                f"Le labyrinthe ne peut pas dépasser {MAX_CELLS} cellules."
            )
        self.width = width
        self.height = height
        self.entry = entry
        self.exit = exit
        self._validate_cell(entry, "L'entrée")
        self._validate_cell(exit, "La sortie")
        if entry == exit:
            raise MazeError("L'entrée et la sortie doivent être différentes.")
        if algorithm not in {"backtracker", "prim"}:
            raise MazeError(
                "L'algorithme doit être 'backtracker' ou 'prim'."
            )
        if not perfect and (width < 2 or height < 2 or width * height < 6):
            raise MazeError(
                "Un labyrinthe non parfait nécessite au moins une grille 2x3."
            )
        self.perfect = perfect
        self.algorithm = algorithm
        self.seed = seed
        if self.seed is None:
            self.seed = random.SystemRandom().randrange(2**64)
        self._grid: Grid = []
        self._pattern_cells: set[Cell] = set()
        self._pattern_labels: dict[Cell, str] = {}
        self.warnings: list[str] = []
        self._rng = random.Random(self.seed)
        self._pattern_candidates: list[tuple[int, int]] = []
        self._pattern_candidate_index = 0
        self._pattern_protected: set[Cell] = set()

    def _validate_cell(self, cell: Cell, name: str) -> None:
        """Vérifie qu'une coordonnée appartient au plateau."""
        x, y = cell
        if not 0 <= x < self.width or not 0 <= y < self.height:
            raise MazeError(
                f"{name} {cell} est en dehors des limites du labyrinthe."
            )

    @property
    def grid(self) -> Grid:
        """Renvoie une copie de la matrice de murs générée."""
        self._ensure_generated()
        return [row[:] for row in self._grid]

    def _ensure_generated(self) -> None:
        """Impose la génération avant de consulter la structure."""
        if not self._grid:
            raise MazeError(
                "Appelez generate() avant d'accéder au labyrinthe."
            )

    @property
    def pattern_cells(self) -> frozenset[Cell]:
        """Renvoie les cellules fermées formant le motif « 42 »."""
        return frozenset(self._pattern_cells)

    @property
    def pattern_labels(self) -> dict[Cell, str]:
        """Renvoie le caractère à afficher pour chaque cellule du motif."""
        return self._pattern_labels.copy()

    def generate(self) -> Grid:
        """Génère le labyrinthe et renvoie une copie de sa grille validée."""
        self._rng = random.Random(self.seed)
        self.warnings = []
        self._reset_grid()
        self._prepare_pattern()
        self._place_next_pattern()
        if self.perfect:
            self._grow_tree()
        else:
            while self._pattern_cells:
                try:
                    self._generate_braided()
                    break
                except MazeError:
                    self._reset_grid()
                    self._place_next_pattern()
            if not self._pattern_cells:
                self._generate_braided()
        self.validate()
        return self.grid

    def _reset_grid(self) -> None:
        """Réinitialise tous les murs avant une nouvelle tentative."""
        self._grid = [
            [15 for _ in range(self.width)] for _ in range(self.height)
        ]
        self._pattern_cells = set()
        self._pattern_labels = {}

    def _prepare_pattern(self) -> None:
        """Classe les emplacements du motif par distance au centre."""
        self._pattern_candidates = []
        self._pattern_candidate_index = 0
        if self.width < PATTERN_WIDTH or self.height < PATTERN_HEIGHT:
            self.warnings.append(
                "Labyrinthe trop petit pour le motif '42' : "
                "celui-ci a été omis."
            )
            return
        self._pattern_protected = {self.entry, self.exit}
        if not self.perfect:
            self._pattern_protected.update(
                {
                    (0, 0),
                    (self.width - 1, 0),
                    (0, self.height - 1),
                    (self.width - 1, self.height - 1),
                    (self.width // 2, self.height // 2),
                }
            )
        ranked: list[tuple[int, int, int]] = []
        for y in range(self.height - PATTERN_HEIGHT + 1):
            for x in range(self.width - PATTERN_WIDTH + 1):
                dx = 2 * (x + PATTERN_WIDTH // 2) - (self.width - 1)
                dy = 2 * (y + PATTERN_HEIGHT // 2) - (self.height - 1)
                ranked.append((dx * dx + dy * dy, x, y))
        ranked.sort()
        self._pattern_candidates = [
            (x, y)
            for _, x, y in ranked
            if self._cells_for_pattern(x, y).isdisjoint(
                self._pattern_protected
            )
        ]

    def _place_next_pattern(self) -> None:
        """Essaie l'emplacement suivant jusqu'à préserver la connexité."""
        self._pattern_cells = set()
        self._pattern_labels = {}
        while self._pattern_candidate_index < len(self._pattern_candidates):
            index = self._pattern_candidate_index
            self._pattern_candidate_index += 1
            left, top = self._pattern_candidates[index]
            cells = self._cells_for_pattern(left, top)
            if self._pattern_keeps_connected(cells):
                self._install_pattern(left, top, cells)
                return
        if not self.warnings:
            self.warnings.append(
                "Aucun emplacement valide pour le motif '42' : "
                "celui-ci a été omis."
            )

    def _cells_for_pattern(self, left: int, top: int) -> set[Cell]:
        """Calcule les cellules pleines du motif à une position donnée."""
        return {
            (left + x, top + y)
            for y, row in enumerate(PATTERN_ROWS)
            for x, value in enumerate(row)
            if value == "#"
        }

    def _pattern_keeps_connected(self, pattern: set[Cell]) -> bool:
        """Vérifie que le motif ne sépare aucune cellule ouverte du reste."""
        open_cells = {
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if (x, y) not in pattern
        }
        if not open_cells:
            return False
        reached = {self.entry}
        queue = deque([self.entry])
        while queue:
            x, y = queue.popleft()
            for dx, dy, _, _ in DIRECTIONS:
                neighbour = (x + dx, y + dy)
                if neighbour in open_cells and neighbour not in reached:
                    reached.add(neighbour)
                    queue.append(neighbour)
        return reached == open_cells

    def _install_pattern(
        self, left: int, top: int, cells: set[Cell]
    ) -> None:
        """Ferme toutes les cellules du motif et mémorise leurs étiquettes."""
        self._pattern_cells = cells
        for x, y in cells:
            self._pattern_labels[(x, y)] = "4" if x - left < 5 else "2"
        for x, y in cells:
            for dx, dy, wall, _ in DIRECTIONS:
                neighbour = (x + dx, y + dy)
                if neighbour not in cells and self._inside(*neighbour):
                    nx, ny = neighbour
                    self._grid[ny][nx] |= OPPOSITE_WALL[wall]

    def _inside(self, x: int, y: int) -> bool:
        """Indique si les coordonnées sont dans les limites du plateau."""
        return 0 <= x < self.width and 0 <= y < self.height

    def _grow_tree(self) -> None:
        """Construit un arbre couvrant avec l'algorithme sélectionné."""
        if self.algorithm == "prim":
            self._grow_prim()
        else:
            self._grow_backtracker()

    def _grow_backtracker(self) -> None:
        """Explore en profondeur avec une pile et retour arrière itératif."""
        visited = {self.entry}
        stack = [self.entry]
        while stack:
            x, y = stack[-1]
            choices = []
            for dx, dy, wall, _ in DIRECTIONS:
                neighbour = (x + dx, y + dy)
                if (
                    self._inside(*neighbour)
                    and neighbour not in self._pattern_cells
                    and neighbour not in visited
                ):
                    choices.append((neighbour, wall))
            if not choices:
                stack.pop()
                continue
            (nx, ny), wall = self._rng.choice(choices)
            self._open_wall((x, y), (nx, ny), wall)
            visited.add((nx, ny))
            stack.append((nx, ny))

    def _grow_prim(self) -> None:
        """Fait croître un arbre en tirant une arête de sa frontière."""
        visited = {self.entry}
        frontier: list[tuple[Cell, Cell, int]] = []
        self._add_frontier(self.entry, visited, frontier)
        while frontier:
            index = self._rng.randrange(len(frontier))
            selected = frontier[index]
            frontier[index] = frontier[-1]
            frontier.pop()
            source, target, wall = selected
            if target in visited:
                continue
            self._open_wall(source, target, wall)
            visited.add(target)
            self._add_frontier(target, visited, frontier)

    def _add_frontier(
        self,
        cell: Cell,
        visited: set[Cell],
        frontier: list[tuple[Cell, Cell, int]],
    ) -> None:
        """Ajoute les arêtes sortantes d'une cellule à la frontière de Prim."""
        x, y = cell
        for dx, dy, wall, _ in DIRECTIONS:
            neighbour = (x + dx, y + dy)
            if (
                self._inside(*neighbour)
                and neighbour not in self._pattern_cells
                and neighbour not in visited
            ):
                frontier.append((cell, neighbour, wall))

    def _generate_braided(self) -> None:
        """Tresse plusieurs arbres et conserve le meilleur plateau obtenu."""
        base = [row[:] for row in self._grid]
        best: Grid | None = None
        best_dead_ends = self.width * self.height + 1
        for _ in range(12):
            self._grid = [row[:] for row in base]
            self._grow_tree()
            self._braid()
            dead_ends = len(self.dead_ends)
            if dead_ends < best_dead_ends:
                best = [row[:] for row in self._grid]
                best_dead_ends = dead_ends
            if (
                dead_ends <= 2
                and self.cycle_count >= 2
                and self._has_two_routes()
            ):
                break
        if best is None:
            raise MazeError("Le labyrinthe non parfait n'a pas pu être créé.")
        self._grid = best
        if self.cycle_count < 2 or not self._has_two_routes():
            raise MazeError(
                "Ces paramètres ne permettent pas deux chemins indépendants."
            )
        if best_dead_ends > 2:
            raise MazeError(
                "Impossible de limiter les culs-de-sac sur ce plateau."
            )

    def _braid(self) -> None:
        """Supprime les culs-de-sac puis ajoute des boucles sans zone 3x3."""
        pending = list(self.dead_ends)
        self._rng.shuffle(pending)
        while pending:
            cell = pending.pop()
            if len(self._open_neighbours(cell)) != 1:
                continue
            choices = [
                edge
                for edge in self._closed_edges(cell, dead_end_only=True)
                if self._can_open(edge[0], edge[1])
            ]
            if choices:
                source, target, wall = self._rng.choice(choices)
                self._open_wall(source, target, wall)
        remaining: list[tuple[Cell, Cell, int]] = []
        for y in range(self.height):
            for x in range(self.width):
                remaining.extend(self._closed_edges((x, y)))
        self._rng.shuffle(remaining)
        for source, target, wall in remaining:
            if self._can_open(source, target):
                self._open_wall(source, target, wall)

    def _closed_edges(
        self, cell: Cell, dead_end_only: bool = False
    ) -> list[tuple[Cell, Cell, int]]:
        """Liste les murs internes ouvrables, sans doublon par défaut."""
        x, y = cell
        if cell in self._pattern_cells:
            return []
        edges = []
        for dx, dy, wall, _ in DIRECTIONS:
            target = (x + dx, y + dy)
            if not self._inside(*target) or target in self._pattern_cells:
                continue
            if not dead_end_only and wall not in {EAST, SOUTH}:
                continue
            if self._grid[y][x] & wall:
                edges.append((cell, target, wall))
        return edges

    def _can_open(self, source: Cell, target: Cell) -> bool:
        """Vérifie qu'ouvrir une arête ne crée pas une zone ouverte 3x3."""
        min_x = min(source[0], target[0])
        max_x = max(source[0], target[0])
        min_y = min(source[1], target[1])
        max_y = max(source[1], target[1])
        for top in range(max(0, min_y - 2), min(self.height - 3, max_y) + 1):
            for left in range(
                max(0, min_x - 2), min(self.width - 3, max_x) + 1
            ):
                if self._block_open_after(left, top, source, target):
                    return False
        return True

    def _block_open_after(
        self, left: int, top: int, source: Cell, target: Cell
    ) -> bool:
        """Teste les douze passages internes d'un bloc de trois par trois."""
        for y in range(top, top + 3):
            for x in range(left, left + 3):
                cell = (x, y)
                for dx, dy, wall, _ in DIRECTIONS[:2]:
                    neighbour = (x + dx, y + dy)
                    if not (
                        left <= neighbour[0] < left + 3
                        and top <= neighbour[1] < top + 3
                    ):
                        continue
                    proposed = {cell, neighbour} == {source, target}
                    if not proposed and self._grid[y][x] & wall:
                        return False
        return True

    def _open_wall(self, source: Cell, target: Cell, wall: int) -> None:
        """Ouvre le même mur dans les deux cellules voisines."""
        sx, sy = source
        tx, ty = target
        self._grid[sy][sx] &= ~wall
        self._grid[ty][tx] &= ~OPPOSITE_WALL[wall]

    def _open_neighbours(self, cell: Cell) -> list[Cell]:
        """Renvoie les voisins accessibles depuis une cellule."""
        x, y = cell
        neighbours = []
        for dx, dy, wall, _ in DIRECTIONS:
            target = (x + dx, y + dy)
            if not self._grid[y][x] & wall and self._inside(*target):
                neighbours.append(target)
        return neighbours

    @property
    def dead_ends(self) -> tuple[Cell, ...]:
        """Renvoie les cellules ouvertes ne possédant qu'un seul passage."""
        self._ensure_generated()
        return tuple(
            sorted(
                (x, y)
                for y in range(self.height)
                for x in range(self.width)
                if (x, y) not in self._pattern_cells
                and len(self._open_neighbours((x, y))) == 1
            )
        )

    @property
    def cycle_count(self) -> int:
        """Renvoie le nombre de cycles indépendants du graphe connexe."""
        self._ensure_generated()
        vertices = self.width * self.height - len(self._pattern_cells)
        edges = 0
        for y in range(self.height):
            for x in range(self.width):
                if (x, y) in self._pattern_cells:
                    continue
                for dx, dy, wall, _ in DIRECTIONS[:2]:
                    if not self._grid[y][x] & wall and self._inside(
                        x + dx, y + dy
                    ):
                        edges += 1
        return edges - vertices + 1

    def _has_two_routes(self) -> bool:
        """Recherche deux chemins entrée-sortie sans arête commune."""
        capacity: dict[Cell, dict[Cell, int]] = {}
        for y in range(self.height):
            for x in range(self.width):
                cell = (x, y)
                if cell in self._pattern_cells:
                    continue
                capacity[cell] = {}
        for cell, neighbours in capacity.items():
            for neighbour in self._open_neighbours(cell):
                neighbours[neighbour] = 1
        flow = 0
        while flow < 2:
            parent: dict[Cell, Cell | None] = {self.entry: None}
            queue = deque([self.entry])
            while queue and self.exit not in parent:
                current = queue.popleft()
                for neighbour, remaining in capacity[current].items():
                    if remaining > 0 and neighbour not in parent:
                        parent[neighbour] = current
                        queue.append(neighbour)
            if self.exit not in parent:
                return False
            current = self.exit
            while current != self.entry:
                previous = parent[current]
                if previous is None:
                    return False
                capacity[previous][current] -= 1
                capacity[current][previous] = (
                    capacity[current].get(previous, 0) + 1
                )
                current = previous
            flow += 1
        return True

    def _find_path(self, start: Cell, goal: Cell) -> list[Cell]:
        """Calcule un plus court chemin en largeur d'abord."""
        self._ensure_generated()
        self._validate_cell(start, "Le départ")
        self._validate_cell(goal, "L'arrivée")
        if start in self._pattern_cells or goal in self._pattern_cells:
            raise MazeError(
                "Une extrémité du chemin ne peut pas être "
                "une cellule du motif."
            )
        parent: dict[Cell, Cell | None] = {start: None}
        queue = deque([start])
        while queue and goal not in parent:
            current = queue.popleft()
            for neighbour in self._open_neighbours(current):
                if neighbour not in parent:
                    parent[neighbour] = current
                    queue.append(neighbour)
        if goal not in parent:
            raise MazeError("Aucun chemin ne relie les cellules demandées.")
        path = []
        cursor: Cell | None = goal
        while cursor is not None:
            path.append(cursor)
            cursor = parent[cursor]
        path.reverse()
        return path

    def path_cells(
        self, start: Cell | None = None, goal: Cell | None = None
    ) -> list[Cell]:
        """Renvoie les coordonnées d'un plus court chemin."""
        return self._find_path(start or self.entry, goal or self.exit)

    def shortest_path(
        self, start: Cell | None = None, goal: Cell | None = None
    ) -> str:
        """Renvoie un plus court chemin avec ``N``, ``E``, ``S``, ``W``."""
        path = self._find_path(start or self.entry, goal or self.exit)
        letters = {(dx, dy): letter for dx, dy, _, letter in DIRECTIONS}
        return "".join(
            letters[(target[0] - source[0], target[1] - source[1])]
            for source, target in zip(path, path[1:])
        )

    def to_output(self) -> str:
        """Sérialise la grille et la solution au format du sujet."""
        self._ensure_generated()
        rows = [
            "".join(format(value, "X") for value in row)
            for row in self._grid
        ]
        entry = f"{self.entry[0]},{self.entry[1]}"
        exit_text = f"{self.exit[0]},{self.exit[1]}"
        return "\n".join(
            rows + ["", entry, exit_text, self.shortest_path()]
        ) + "\n"

    def write(self, filename: str | Path) -> None:
        """Écrit le labyrinthe dans un fichier texte encodé en UTF-8."""
        with Path(filename).open(
            "w", encoding="utf-8", newline="\n"
        ) as stream:
            stream.write(self.to_output())

    def validate(self) -> None:
        """Vérifie la cohérence et toutes les propriétés du mode demandé."""
        if len(self._grid) != self.height:
            raise MazeError("Hauteur de grille invalide.")
        for y, row in enumerate(self._grid):
            if len(row) != self.width:
                raise MazeError("Largeur de grille invalide.")
            for x, value in enumerate(row):
                if not isinstance(value, int) or not 0 <= value <= 15:
                    raise MazeError(f"Valeur de mur invalide en {(x, y)}.")
                if y == 0 and not value & NORTH:
                    raise MazeError("La bordure nord doit être fermée.")
                if y == self.height - 1 and not value & SOUTH:
                    raise MazeError("La bordure sud doit être fermée.")
                if x == 0 and not value & WEST:
                    raise MazeError("La bordure ouest doit être fermée.")
                if x == self.width - 1 and not value & EAST:
                    raise MazeError("La bordure est doit être fermée.")
                for dx, dy, wall, _ in DIRECTIONS[:2]:
                    if not self._inside(x + dx, y + dy):
                        continue
                    other = self._grid[y + dy][x + dx]
                    if bool(value & wall) != bool(
                        other & OPPOSITE_WALL[wall]
                    ):
                        raise MazeError(
                            "Les murs de deux cellules voisines divergent."
                        )
        for cell in self._pattern_cells:
            x, y = cell
            if self._grid[y][x] != 15:
                raise MazeError(
                    "Chaque cellule du motif '42' doit être "
                    "entièrement fermée."
                )
        open_cells = {
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if (x, y) not in self._pattern_cells
        }
        if not open_cells:
            raise MazeError(
                "Le labyrinthe ne contient aucune cellule ouverte."
            )
        reached = set(self._walk(next(iter(open_cells))))
        if reached != open_cells:
            raise MazeError(
                "Toutes les cellules ouvertes doivent être reliées."
            )
        self._find_path(self.entry, self.exit)
        self._validate_open_areas()
        cycles = self.cycle_count
        if self.perfect and cycles != 0:
            raise MazeError(
                "Un labyrinthe parfait ne peut contenir de boucle."
            )
        if not self.perfect:
            if cycles < 2 or not self._has_two_routes():
                raise MazeError("Deux chemins indépendants sont nécessaires.")
            if len(self.dead_ends) > 2:
                raise MazeError("Le plateau contient trop de culs-de-sac.")

    def _walk(self, start: Cell) -> set[Cell]:
        """Parcourt toutes les cellules accessibles depuis ``start``."""
        reached = {start}
        queue = deque([start])
        while queue:
            current = queue.popleft()
            for neighbour in self._open_neighbours(current):
                if neighbour not in reached:
                    reached.add(neighbour)
                    queue.append(neighbour)
        return reached

    def _validate_open_areas(self) -> None:
        """Refuse tout bloc 3x3 dont les douze passages sont ouverts."""
        for top in range(self.height - 2):
            for left in range(self.width - 2):
                fully_open = True
                for y in range(top, top + 3):
                    for x in range(left, left + 3):
                        for dx, dy, wall, _ in DIRECTIONS[:2]:
                            if not self._inside(x + dx, y + dy):
                                continue
                            if x + dx >= left + 3 or y + dy >= top + 3:
                                continue
                            if self._grid[y][x] & wall:
                                fully_open = False
                if fully_open:
                    raise MazeError(
                        "Les zones ouvertes ne peuvent pas "
                        "dépasser 2 cellules."
                    )
