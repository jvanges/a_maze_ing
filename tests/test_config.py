"""Tests du parseur de configuration et du point d'entrée."""

from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from a_maze_ing import main
from config import ConfigError, MazeConfig, load_config
from display import TerminalDisplay, render_maze
from mazegen import MazeGenerator


BASE_CONFIG = """WIDTH=12
HEIGHT=8
ENTRY=0,0
EXIT=11,7
OUTPUT_FILE={output}
PERFECT=True
SEED=123
DISPLAY=False
"""


class ConfigTest(unittest.TestCase):
    """Vérifie les valeurs par défaut et les erreurs de saisie."""

    def write_config(self, directory: str, text: str) -> Path:
        """Écrit une configuration temporaire et renvoie son chemin."""
        path = Path(directory) / "config.txt"
        path.write_text(text, encoding="utf-8")
        return path

    def test_load_complete_config(self) -> None:
        """Toutes les clés documentées sont converties au bon type."""
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(
                directory,
                BASE_CONFIG.format(output="result.txt")
                + "ALGORITHM=prim\nCOLOR=green\n",
            )
            config = load_config(path)
            self.assertEqual(config.width, 12)
            self.assertEqual(config.height, 8)
            self.assertEqual(config.entry, (0, 0))
            self.assertEqual(config.exit, (11, 7))
            self.assertTrue(config.perfect)
            self.assertEqual(config.seed, 123)
            self.assertEqual(config.algorithm, "prim")
            self.assertFalse(config.display)
            self.assertEqual(config.color, "green")

    def test_comments_blank_lines_and_defaults(self) -> None:
        """Les commentaires sont ignorés et les options ont leurs défauts."""
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(
                directory,
                "  # comment\n\nwidth=8\nheight=6\nentry=0,0\n"
                "exit=7,5\noutput_file=maze.txt\nperfect=False\n",
            )
            config = load_config(path)
            self.assertFalse(config.perfect)
            self.assertIsNone(config.seed)
            self.assertEqual(config.algorithm, "backtracker")
            self.assertTrue(config.display)

    def test_invalid_configurations(self) -> None:
        """Chaque erreur de syntaxe ou de domaine est interceptée."""
        base = BASE_CONFIG.format(output="maze.txt")
        invalid = (
            "WIDTH=8\nHEIGHT=6\nENTRY=0,0\nEXIT=7,5\n",
            base + "UNKNOWN=value\n",
            base + "WIDTH=9\n",
            base.replace("WIDTH=12", "WIDTH=x"),
            base.replace("ENTRY=0,0", "ENTRY=0"),
            base.replace("ENTRY=0,0", "ENTRY=8,8"),
            base.replace("EXIT=11,7", "EXIT=0,0"),
            base.replace("PERFECT=True", "PERFECT=maybe"),
            base.replace("SEED=123", "SEED=abc"),
            base.replace("DISPLAY=False", "DISPLAY=perhaps"),
            base.replace("WIDTH=12", "WIDTH=-1"),
            base + "COLOR=rouge\n",
            "WIDTH=8\nHEIGHT=6\nENTRY=0,0\nEXIT=7,5\nOUTPUT_FILE=maze.txt\n"
            "ALGORITHM=random\n",
        )
        with tempfile.TemporaryDirectory() as directory:
            for index, text in enumerate(invalid):
                with self.subTest(index=index):
                    path = self.write_config(directory, text)
                    with self.assertRaises(ConfigError):
                        load_config(path)

    def test_main_writes_file_without_display(self) -> None:
        """Le programme principal produit le fichier demandé sans erreur."""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.txt"
            path = self.write_config(
                directory, BASE_CONFIG.format(output=str(output))
            )
            stdout = io.StringIO()
            stderr = io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = main([str(path)])
            self.assertEqual(status, 0, stderr.getvalue())
            self.assertTrue(output.exists())
            self.assertIn("Labyrinthe écrit", stdout.getvalue())

    def test_main_reports_invalid_file(self) -> None:
        """Un fichier inexistant renvoie un échec sans traceback."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = main(["does-not-exist.txt"])
        self.assertEqual(status, 1)
        self.assertIn("Erreur :", stderr.getvalue())

    def test_main_handles_symlink_loops(self) -> None:
        """Une boucle de liens symboliques ne produit pas de traceback."""
        with tempfile.TemporaryDirectory() as directory:
            loop = Path(directory) / "loop"
            loop.symlink_to("loop")
            output = loop / "maze.txt"
            path = self.write_config(
                directory, BASE_CONFIG.format(output=str(output))
            )
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                status = main([str(path)])
            self.assertEqual(status, 1)
            self.assertIn("Erreur :", stderr.getvalue())


class DisplayTest(unittest.TestCase):
    """Vérifie les informations présentes dans le rendu terminal."""

    def test_ascii_render_contains_landmarks(self) -> None:
        """Entrée, sortie, motif, murs et chemin sont visibles."""
        maze = MazeGenerator(20, 15, (0, 0), (19, 14), seed=42)
        maze.generate()
        rendered = render_maze(maze, show_path=True, colour=False)
        for expected in ("E", "X", "4", "2", "*", "+", "|"):
            self.assertIn(expected, rendered)
        without_path = render_maze(maze, show_path=False, colour=False)
        self.assertNotIn("*", without_path)

    def test_interactive_display_keeps_pattern_warnings(self) -> None:
        """L'effacement de l'écran ne masque pas les avertissements."""
        with tempfile.TemporaryDirectory() as directory:
            config = MazeConfig(
                width=5,
                height=4,
                entry=(0, 0),
                exit=(4, 3),
                output_file=str(Path(directory) / "maze.txt"),
                perfect=True,
                seed=1,
            )
            maze = MazeGenerator(5, 4, (0, 0), (4, 3), perfect=True, seed=1)
            maze.generate()
            output = io.StringIO()
            with patch("builtins.input", side_effect=["r", "q"]):
                with redirect_stdout(output):
                    TerminalDisplay(config).run(maze)
            rendered = output.getvalue()
            self.assertIn("Avertissement : Labyrinthe trop petit", rendered)
            self.assertIn("nouveau labyrinthe a été généré", rendered)


if __name__ == "__main__":
    unittest.main()
