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
        description="Generate and display a maze from a configuration file."
    )
    parser.add_argument("config", help="path to the KEY=VALUE configuration")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Exécute l'application et convertit les erreurs en messages clairs."""
    args = _parser().parse_args(argv)
    try:
        config = load_config(args.config)
        if Path(args.config).resolve() == Path(config.output_file).resolve():
            raise ConfigError(
                "OUTPUT_FILE cannot overwrite the configuration."
            )
        maze = create_maze(config)
        maze.write(config.output_file)
        for warning in maze.warnings:
            print(f"Warning: {warning}", file=sys.stderr)
        if config.display:
            if sys.stdin.isatty() and sys.stdout.isatty():
                TerminalDisplay(config).run(maze)
            else:
                print(render_maze(maze, show_path=True, colour=False))
                print(
                    f"\nMaze written to {config.output_file} "
                    f"(seed {maze.seed})."
                )
        else:
            print(f"Maze written to {config.output_file} (seed {maze.seed}).")
        return 0
    except (
        ConfigError,
        MazeError,
        OSError,
        RuntimeError,
        UnicodeError,
    ) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
