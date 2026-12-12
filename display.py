"""Rendu ASCII coloré et interactions du terminal."""

from config import MazeConfig, WALL_COLOURS
from mazegen import EAST, NORTH, SOUTH, WEST, Cell, MazeError, MazeGenerator

ANSI_COLOURS = {
    "cyan": "\033[36m",
    "blue": "\033[34m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "magenta": "\033[35m",
    "white": "\033[37m",
}
RESET = "\033[0m"


def _is_pattern_wall(
    cell: Cell, other: Cell, pattern: frozenset[Cell]
) -> bool:
    """Indique si un mur touche une cellule du motif."""
    return cell in pattern or other in pattern


def _raw_canvas(
    maze: MazeGenerator, show_path: bool
) -> tuple[list[list[str]], list[list[str]]]:
    """Construit les caractères et leurs catégories de couleur."""
    rows = maze.height * 2 + 1
    columns = maze.width * 4 + 1
    chars = [[" " for _ in range(columns)] for _ in range(rows)]
    kinds = [["" for _ in range(columns)] for _ in range(rows)]
    pattern = maze.pattern_cells
    grid = maze.grid

    def paint(y: int, x: int, char: str, kind: str) -> None:
        """Place un caractère dans les deux calques du canevas."""
        chars[y][x] = char
        kinds[y][x] = kind

    for y in range(rows):
        for x in range(0, columns, 4):
            paint(y, x, "+", "wall")
    for y in range(maze.height):
        for x in range(maze.width):
            value = grid[y][x]
            cell = (x, y)
            if value & NORTH:
                kind = (
                    "pattern"
                    if _is_pattern_wall(cell, (x, y - 1), pattern)
                    else "wall"
                )
                for offset in range(1, 4):
                    paint(y * 2, x * 4 + offset, "-", kind)
            if value & WEST:
                kind = (
                    "pattern"
                    if _is_pattern_wall(cell, (x - 1, y), pattern)
                    else "wall"
                )
                paint(y * 2 + 1, x * 4, "|", kind)
            if y == maze.height - 1 and value & SOUTH:
                kind = "pattern" if cell in pattern else "wall"
                for offset in range(1, 4):
                    paint(y * 2 + 2, x * 4 + offset, "-", kind)
            if x == maze.width - 1 and value & EAST:
                kind = "pattern" if cell in pattern else "wall"
                paint(y * 2 + 1, x * 4 + 4, "|", kind)
    for cell, label in maze.pattern_labels.items():
        x, y = cell
        paint(y * 2 + 1, x * 4 + 2, label, "pattern")
    if show_path:
        path = maze.path_cells()
        for cell in path:
            x, y = cell
            paint(y * 2 + 1, x * 4 + 2, "*", "path")
        for source, target in zip(path, path[1:]):
            sx, sy = source
            tx, ty = target
            middle_y = sy + ty + 1
            middle_x = (sx + tx) * 2 + 2
            paint(middle_y, middle_x, "*", "path")
    for cell, label, kind in (
        (maze.entry, "E", "entry"),
        (maze.exit, "X", "exit"),
    ):
        x, y = cell
        paint(y * 2 + 1, x * 4 + 2, label, kind)
    return chars, kinds


def _coloured_line(
    chars: list[str], kinds: list[str], wall_colour: str
) -> str:
    """Applique les couleurs ANSI à une ligne par segments contigus."""
    colours = {
        "wall": ANSI_COLOURS[wall_colour],
        "pattern": ANSI_COLOURS["magenta"],
        "path": ANSI_COLOURS["yellow"],
        "entry": ANSI_COLOURS["green"],
        "exit": "\033[31m",
    }
    result: list[str] = []
    current_kind = ""
    for char, kind in zip(chars, kinds):
        if kind != current_kind:
            if current_kind:
                result.append(RESET)
            if kind:
                result.append(colours[kind])
            current_kind = kind
        result.append(char)
    if current_kind:
        result.append(RESET)
    return "".join(result)


def render_maze(
    maze: MazeGenerator,
    show_path: bool = True,
    wall_colour: str = "cyan",
    colour: bool = True,
) -> str:
    """Renvoie le labyrinthe sous forme de lignes ASCII."""
    if wall_colour not in ANSI_COLOURS:
        wall_colour = "cyan"
    chars, kinds = _raw_canvas(maze, show_path)
    lines = []
    for char_row, kind_row in zip(chars, kinds):
        if colour:
            lines.append(_coloured_line(char_row, kind_row, wall_colour))
        else:
            lines.append("".join(char_row).rstrip())
    return "\n".join(lines)


class TerminalDisplay:
    """Anime la boucle interactive de régénération et d'affichage."""

    def __init__(self, config: MazeConfig) -> None:
        """Mémorise la configuration et l'état initial de l'affichage."""
        self.config = config
        self.show_path = True
        self.colour_index = (
            WALL_COLOURS.index(config.color)
            if config.color in WALL_COLOURS
            else 0
        )
        self.message = ""

    def _regenerate(self) -> MazeGenerator:
        """Tire une nouvelle graine et reconstruit le labyrinthe."""
        maze = MazeGenerator(
            self.config.width,
            self.config.height,
            self.config.entry,
            self.config.exit,
            perfect=self.config.perfect,
            algorithm=self.config.algorithm,
        )
        maze.generate()
        maze.write(self.config.output_file)
        return maze

    def _summary(self, maze: MazeGenerator) -> str:
        """Décrit le mode et les mesures du labyrinthe courant."""
        mode = "parfait" if maze.perfect else "tressé"
        return (
            f"Mode : {mode} | Algorithme : {maze.algorithm} | "
            f"Graine : {maze.seed}\n"
            f"Culs-de-sac : {len(maze.dead_ends)} | "
            f"Boucles : {maze.cycle_count}\n"
            f"Fichier de sortie : {self.config.output_file}"
        )

    def run(self, maze: MazeGenerator) -> None:
        """Affiche le labyrinthe et traite les commandes jusqu'à ``q``."""
        self.message = "\n".join(
            f"Avertissement : {warning}" for warning in maze.warnings
        )
        while True:
            wall_colour = WALL_COLOURS[self.colour_index]
            print("\033[2J\033[H", end="")
            print(render_maze(maze, self.show_path, wall_colour))
            print(self._summary(maze))
            if self.message:
                print(self.message)
                self.message = ""
            print("[r] régénérer  [p] chemin  [c] couleur  [q] quitter")
            try:
                choice = input("Choix : ").strip().lower()
            except EOFError:
                print()
                return
            if choice == "q":
                return
            if choice == "p":
                self.show_path = not self.show_path
            elif choice == "c":
                self.colour_index = (self.colour_index + 1) % len(WALL_COLOURS)
            elif choice == "r":
                try:
                    maze = self._regenerate()
                    messages = [
                        "Un nouveau labyrinthe a été généré et enregistré."
                    ]
                    messages.extend(
                        f"Avertissement : {warning}"
                        for warning in maze.warnings
                    )
                    self.message = "\n".join(messages)
                except (MazeError, OSError) as error:
                    self.message = f"Échec de la régénération : {error}"
            else:
                self.message = "Commande inconnue ; utilisez r, p, c ou q."
