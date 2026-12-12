#!/usr/bin/env python3
"""Point d'entrée du projet A-Maze-ing."""

import argparse
from pathlib import Path
import sys
from typing import Sequence

from config import ConfigError, MazeConfig, load_config
from display import TerminalDisplay, render_maze
from mazegen import MazeError, MazeGenerator


def create_maze(config: MazeConfig) -> MazeGenerator:
    """Instancie et génère un labyrinthe depuis sa configuration."""
    maze = MazeGenerator(
        config.width,
        config.height,
        config.entry,
        config.exit,
        perfect=config.perfect,
        seed=config.seed,
        algorithm=config.algorithm,
    )
    maze.generate()
    return maze


def _parser() -> argparse.ArgumentParser:
    """Construit l'interface de la ligne de commande."""
    parser = argparse.ArgumentParser(
        description=(
            "Génère et affiche un labyrinthe depuis un fichier de "
            "configuration."
        ),
        add_help=False,
    )
    parser._positionals.title = "Arguments positionnels"
    parser._optionals.title = "Options"
    parser.add_argument(
        "-h",
        "--help",
        action="help",
        help="afficher ce message d'aide et quitter",
    )
    parser.add_argument(
        "config", help="chemin du fichier de configuration KEY=VALUE"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Exécute l'application et convertit les erreurs en messages clairs."""
    args = _parser().parse_args(argv)
    try:
        config = load_config(args.config)
        if Path(args.config).resolve() == Path(config.output_file).resolve():
            raise ConfigError(
                "OUTPUT_FILE ne peut pas écraser le fichier de configuration."
            )
        maze = create_maze(config)
        maze.write(config.output_file)
        for warning in maze.warnings:
            print(f"Avertissement : {warning}", file=sys.stderr)
        if config.display:
            if sys.stdin.isatty() and sys.stdout.isatty():
                TerminalDisplay(config).run(maze)
            else:
                print(render_maze(maze, show_path=True, colour=False))
                print(
                    f"\nLabyrinthe écrit dans {config.output_file} "
                    f"(graine {maze.seed})."
                )
        else:
            print(
                f"Labyrinthe écrit dans {config.output_file} "
                f"(graine {maze.seed})."
            )
        return 0
    except (
        ConfigError,
        MazeError,
        OSError,
        RuntimeError,
        UnicodeError,
    ) as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterruption.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
