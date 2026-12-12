"""Lecture et validation du fichier de configuration d'A-Maze-ing."""

from dataclasses import dataclass
from pathlib import Path

from mazegen import Cell, MazeError, MazeGenerator


class ConfigError(ValueError):
    """Erreur de syntaxe ou de valeur dans la configuration."""


@dataclass(frozen=True)
class MazeConfig:
    """Paramètres validés nécessaires à l'application."""

    width: int
    height: int
    entry: Cell
    exit: Cell
    output_file: str
    perfect: bool = False
    seed: int | None = None
    algorithm: str = "backtracker"
    display: bool = True
    color: str = "cyan"


REQUIRED_KEYS = {
    "WIDTH",
    "HEIGHT",
    "ENTRY",
    "EXIT",
    "OUTPUT_FILE",
    "PERFECT",
}
OPTIONAL_KEYS = {"SEED", "ALGORITHM", "DISPLAY", "COLOR"}
ALLOWED_KEYS = REQUIRED_KEYS | OPTIONAL_KEYS
WALL_COLOURS = ("cyan", "blue", "green", "yellow", "magenta", "white")


def _integer(value: str, key: str, line: int) -> int:
    """Convertit un entier en signalant sa clé et sa ligne."""
    try:
        return int(value, 10)
    except ValueError as error:
        raise ConfigError(
            f"Ligne {line} : {key} doit être un entier, "
            f"valeur reçue {value!r}."
        ) from error


def _boolean(value: str, key: str, line: int) -> bool:
    """Convertit les représentations textuelles usuelles d'un booléen."""
    normalized = value.strip().lower()
    if normalized in {"true", "yes", "on", "1"}:
        return True
    if normalized in {"false", "no", "off", "0"}:
        return False
    raise ConfigError(f"Ligne {line} : {key} doit valoir True ou False.")


def _coordinates(value: str, key: str, line: int) -> Cell:
    """Analyse une paire de coordonnées ``x,y``."""
    parts = value.split(",")
    if len(parts) != 2 or not all(part.strip() for part in parts):
        raise ConfigError(
            f"Ligne {line} : {key} doit respecter le format x,y."
        )
    return (
        _integer(parts[0].strip(), key, line),
        _integer(parts[1].strip(), key, line),
    )


def load_config(filename: str | Path) -> MazeConfig:
    """Charge un fichier ``KEY=VALUE`` et valide tous ses paramètres."""
    values: dict[str, tuple[str, int]] = {}
    with Path(filename).open("r", encoding="utf-8") as stream:
        for number, raw_line in enumerate(stream, start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                raise ConfigError(f"Ligne {number} : KEY=VALUE attendu.")
            key, value = line.split("=", 1)
            key = key.strip().upper()
            value = value.strip()
            if key not in ALLOWED_KEYS:
                raise ConfigError(f"Ligne {number} : clé inconnue {key!r}.")
            if key in values:
                raise ConfigError(f"Ligne {number} : clé {key} en double.")
            values[key] = (value, number)
    missing = sorted(REQUIRED_KEYS - values.keys())
    if missing:
        raise ConfigError(
            f"Clés obligatoires manquantes : {', '.join(missing)}."
        )

    def get(key: str, default: str = "") -> tuple[str, int]:
        """Renvoie une valeur et son numéro de ligne."""
        return values.get(key, (default, 0))

    width_value, width_line = get("WIDTH")
    width = _integer(width_value, "WIDTH", width_line)
    height_value, height_line = get("HEIGHT")
    height = _integer(height_value, "HEIGHT", height_line)
    entry_value, entry_line = get("ENTRY")
    entry = _coordinates(entry_value, "ENTRY", entry_line)
    exit_value, exit_line = get("EXIT")
    exit_cell = _coordinates(exit_value, "EXIT", exit_line)
    output_file = get("OUTPUT_FILE")[0]
    if not output_file or "\x00" in output_file:
        raise ConfigError(
            "OUTPUT_FILE doit contenir un nom de fichier valide et non vide."
        )
    perfect_value, perfect_line = get("PERFECT", "False")
    perfect = _boolean(perfect_value, "PERFECT", perfect_line)
    seed_text, seed_line = get("SEED")
    seed = None
    if seed_text:
        seed = _integer(seed_text, "SEED", seed_line)
    algorithm = get("ALGORITHM", "backtracker")[0].lower()
    if algorithm not in {"backtracker", "prim"}:
        raise ConfigError("ALGORITHM doit valoir 'backtracker' ou 'prim'.")
    display_value, display_line = get("DISPLAY", "True")
    display = _boolean(display_value, "DISPLAY", display_line)
    color = get("COLOR", "cyan")[0].lower()
    if color not in WALL_COLOURS:
        choices = ", ".join(WALL_COLOURS)
        raise ConfigError(f"COLOR doit être l'une de ces valeurs : {choices}.")
    try:
        MazeGenerator(
            width,
            height,
            entry,
            exit_cell,
            perfect=perfect,
            seed=seed,
            algorithm=algorithm,
        )
    except MazeError as error:
        raise ConfigError(str(error)) from error
    return MazeConfig(
        width=width,
        height=height,
        entry=entry,
        exit=exit_cell,
        output_file=output_file,
        perfect=perfect,
        seed=seed,
        algorithm=algorithm,
        display=display,
        color=color,
    )
