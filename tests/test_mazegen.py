"""Tests structurels et fonctionnels du générateur réutilisable."""

from collections import deque
from pathlib import Path
import tempfile
import unittest

from mazegen import Cell, MazeError, MazeGenerator


def neighbours(maze: MazeGenerator, cell: Cell) -> list[Cell]:
    """Calcule les voisins sans utiliser les méthodes privées du générateur."""
    x, y = cell
    grid = maze.grid
    result = []
    for dx, dy, bit, opposite in (
        (0, -1, 1, 4),
        (1, 0, 2, 8),
        (0, 1, 4, 1),
        (-1, 0, 8, 2),
    ):
        nx, ny = x + dx, y + dy
        if not 0 <= nx < maze.width or not 0 <= ny < maze.height:
            continue
        if not grid[y][x] & bit:
            assert not grid[ny][nx] & opposite
            result.append((nx, ny))
    return result


class MazeGeneratorTest(unittest.TestCase):
    """Vérifie les invariantes des deux modes et des deux algorithmes."""

    def make_maze(
        self,
        perfect: bool,
        algorithm: str = "backtracker",
        seed: int = 42,
    ) -> MazeGenerator:
        """Construit le plateau de référence des tests."""
        maze = MazeGenerator(
            20,
            15,
            (0, 0),
            (19, 14),
            perfect=perfect,
            algorithm=algorithm,
            seed=seed,
        )
        maze.generate()
        return maze

    def test_same_seed_reproduces_all_output(self) -> None:
        """La graine détermine toute la sortie, pas seulement la grille."""
        first = self.make_maze(False)
        second = self.make_maze(False)
        self.assertEqual(first.to_output(), second.to_output())
        self.assertEqual(first.seed, second.seed)

    def test_grid_access_returns_a_copy(self) -> None:
        """Une mutation extérieure ne modifie pas la structure interne."""
        maze = self.make_maze(True)
        original = maze.to_output()
        grid = maze.grid
        grid[0][0] = 0
        self.assertEqual(maze.to_output(), original)

    def test_perfect_backtracker_over_many_seeds(self) -> None:
        """Le mode parfait reste un arbre pour de nombreuses graines."""
        for seed in range(10):
            maze = self.make_maze(True, seed=seed)
            maze.validate()
            self.assertEqual(maze.cycle_count, 0)

    def test_perfect_prim(self) -> None:
        """Prim fournit aussi un arbre couvrant reproductible."""
        maze = self.make_maze(True, algorithm="prim", seed=7)
        maze.validate()
        self.assertEqual(maze.cycle_count, 0)

    def test_braided_boards_have_loops_and_few_dead_ends(self) -> None:
        """Le mode Pac-Man conserve plusieurs boucles indépendantes."""
        for algorithm in ("backtracker", "prim"):
            for seed in range(5):
                maze = self.make_maze(False, algorithm, seed)
                maze.validate()
                self.assertGreaterEqual(maze.cycle_count, 2)
                self.assertLessEqual(len(maze.dead_ends), 2)

    def test_walls_are_symmetric_and_borders_closed(self) -> None:
        """Chaque mur partagé a la même valeur dans les deux cellules."""
        maze = self.make_maze(False)
        grid = maze.grid
        for y, row in enumerate(grid):
            for x, value in enumerate(row):
                if y == 0:
                    self.assertTrue(value & 1)
                if y == maze.height - 1:
                    self.assertTrue(value & 4)
                if x == 0:
                    self.assertTrue(value & 8)
                if x == maze.width - 1:
                    self.assertTrue(value & 2)
                if x + 1 < maze.width:
                    self.assertEqual(bool(value & 2), bool(grid[y][x + 1] & 8))
                if y + 1 < maze.height:
                    self.assertEqual(bool(value & 4), bool(grid[y + 1][x] & 1))

    def test_all_open_cells_are_reachable(self) -> None:
        """Seules les cellules fermes du motif sont exclues du parcours."""
        maze = self.make_maze(False)
        reached = {maze.entry}
        queue = deque([maze.entry])
        while queue:
            current = queue.popleft()
            for target in neighbours(maze, current):
                if target not in reached:
                    reached.add(target)
                    queue.append(target)
        expected = {
            (x, y)
            for y in range(maze.height)
            for x in range(maze.width)
            if (x, y) not in maze.pattern_cells
        }
        self.assertEqual(reached, expected)

    def test_shortest_path_is_valid_and_minimal(self) -> None:
        """Le chemin exporté suit les passages et a la distance BFS."""
        maze = self.make_maze(True)
        path = maze.path_cells()
        self.assertEqual(path[0], maze.entry)
        self.assertEqual(path[-1], maze.exit)
        self.assertEqual(len(path) - 1, len(maze.shortest_path()))
        for source, target in zip(path, path[1:]):
            self.assertIn(target, neighbours(maze, source))
        distance = {maze.entry: 0}
        queue = deque([maze.entry])
        while queue:
            current = queue.popleft()
            for target in neighbours(maze, current):
                if target not in distance:
                    distance[target] = distance[current] + 1
                    queue.append(target)
        self.assertEqual(len(path) - 1, distance[maze.exit])

    def test_pattern_cells_are_fully_closed_and_labelled(self) -> None:
        """Le motif visible est bien composé de cellules fermées."""
        maze = self.make_maze(True)
        grid = maze.grid
        self.assertTrue(maze.pattern_cells)
        for cell in maze.pattern_cells:
            x, y = cell
            self.assertEqual(grid[y][x], 15)
            self.assertIn(maze.pattern_labels[cell], {"4", "2"})

    def test_small_maze_omits_pattern_with_warning(self) -> None:
        """Un petit plateau valide signale l'absence du motif."""
        maze = MazeGenerator(5, 4, (0, 0), (4, 3), perfect=True, seed=1)
        maze.generate()
        self.assertFalse(maze.pattern_cells)
        self.assertTrue(maze.warnings)
        self.assertIn("trop petit", maze.warnings[0])

    def test_tiny_braided_maze(self) -> None:
        """Deux par trois suffit à créer deux cycles sans motif."""
        maze = MazeGenerator(2, 3, (0, 0), (1, 2), seed=3)
        maze.generate()
        self.assertEqual(maze.cycle_count, 2)
        self.assertFalse(maze.dead_ends)

    def test_output_format_and_file(self) -> None:
        """Le fichier respecte les lignes et le saut de ligne final."""
        maze = self.make_maze(True)
        lines = maze.to_output().splitlines()
        self.assertEqual(len(lines), maze.height + 4)
        self.assertEqual(lines[maze.height], "")
        self.assertEqual(lines[maze.height + 1], "0,0")
        self.assertEqual(lines[maze.height + 2], "19,14")
        self.assertEqual(lines[-1], maze.shortest_path())
        self.assertTrue(maze.to_output().endswith("\n"))
        for row in lines[: maze.height]:
            self.assertEqual(len(row), maze.width)
            self.assertTrue(all(char in "0123456789ABCDEF" for char in row))
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "maze.txt"
            maze.write(target)
            self.assertEqual(
                target.read_text(encoding="utf-8"), maze.to_output()
            )

    def test_invalid_parameters_are_rejected(self) -> None:
        """Les paramètres impossibles produisent des erreurs explicites."""
        with self.assertRaises(MazeError):
            MazeGenerator(0, 4, (0, 0), (1, 1))
        with self.assertRaises(MazeError):
            MazeGenerator(4, 4, (0, 0), (0, 0))
        with self.assertRaises(MazeError):
            MazeGenerator(4, 4, (-1, 0), (3, 3))
        with self.assertRaises(MazeError):
            MazeGenerator(4, 4, (0, 0), (3, 3), algorithm="unknown")
        with self.assertRaises(MazeError):
            MazeGenerator(2, 2, (0, 0), (1, 1), perfect=False)

    def test_access_before_generation_is_rejected(self) -> None:
        """Tous les accès prématurés produisent une erreur cohérente."""
        maze = MazeGenerator(3, 3, (0, 0), (2, 2), perfect=True)
        for operation in (
            maze.shortest_path,
            maze.path_cells,
            maze.to_output,
        ):
            with self.subTest(operation=operation.__name__):
                with self.assertRaises(MazeError):
                    operation()
        for property_name in ("grid", "dead_ends", "cycle_count"):
            with self.subTest(property_name=property_name):
                with self.assertRaises(MazeError):
                    getattr(maze, property_name)

    def test_another_pattern_position_is_tried_before_omission(self) -> None:
        """Un premier placement injouable ne supprime pas le motif."""
        maze = MazeGenerator(
            20, 17, (14, 6), (4, 8), perfect=False, seed=85
        )
        maze.generate()
        self.assertTrue(maze.pattern_cells)
        self.assertFalse(maze.warnings)


if __name__ == "__main__":
    unittest.main()
