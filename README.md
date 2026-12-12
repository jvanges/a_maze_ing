*This project has been created as part of the 42 curriculum by jvan-ges.*

# A-Maze-ing

## Description

A-Maze-ing is a Python 3.10+ maze generator and interactive terminal viewer.
It reads a `KEY=VALUE` configuration file, generates a reproducible maze, and
writes its hexadecimal walls, entry, exit, and shortest path to an output file.
The renderer shows the walls, the closed **42** pattern, the entry (`E`), the
exit (`X`), and the shortest path (`*`).

Two modes are supported:

- **Perfect**: a spanning tree with exactly one path between any two open
  cells.
- **Non-perfect (default)**: a connected, braided Pac-Man-style board with at
  least two independent routes, no 3x3 open area, and at most two dead-ends.

The implementation has no runtime dependency outside the Python standard
library. The reusable generator is distributed independently as `mazegen`.

## Instructions

### Installation

A virtual environment is recommended:

```sh
python3 -m venv .venv
. .venv/bin/activate
make install
```

`make install` installs the development tools and the local package in
editable mode. No installation is needed to run the application directly from
this directory.

### Run

```sh
python3 a_maze_ing.py config.txt
# or
make run
```

Use another configuration with `make run CONFIG=my_config.txt`. During an
interactive terminal session, the following commands are available:

| Key | Action |
| --- | --- |
| `r` | Generate a new random maze and save it |
| `p` | Show or hide the shortest path |
| `c` | Cycle through six wall colours |
| `q` | Quit |

In a non-interactive session, the maze is rendered once without colours. Set
`DISPLAY=False` to write the output file without rendering it. `make debug`
runs the application through `pdb`.

### Quality checks and tests

```sh
make test
make lint
make lint-strict
make clean
```

The unit tests cover reproducibility, wall coherence, connectivity, cycles,
shortest paths, small mazes, the 42 pattern, configuration errors, file output,
and the command-line interface.

## Configuration file

There is one `KEY=VALUE` pair per line. Blank lines and lines whose first
non-whitespace character is `#` are ignored. Keys are case-insensitive; the
uppercase form below is recommended. Duplicate and unknown keys are rejected
with a line-specific error.

| Key | Required | Default | Meaning |
| --- | --- | --- | --- |
| `WIDTH` | yes | — | Positive number of columns |
| `HEIGHT` | yes | — | Positive number of rows |
| `ENTRY` | yes | — | Entry coordinates `x,y`, zero-based |
| `EXIT` | yes | — | Different, in-bounds exit coordinates |
| `OUTPUT_FILE` | yes | — | Destination text file |
| `PERFECT` | yes | — | `True` for a perfect maze |
| `SEED` | no | random | Integer used for reproducible generation |
| `ALGORITHM` | no | `backtracker` | `backtracker` or `prim` |
| `DISPLAY` | no | `True` | Enable terminal rendering |
| `COLOR` | no | `cyan` | Initial wall colour |

Accepted boolean values are `True`/`False`, `yes`/`no`, `on`/`off`, and `1`/`0`.
The available colours are `cyan`, `blue`, `green`, `yellow`, `magenta`, and
`white`. The total maze size is limited to 1,000,000 cells to reject
unreasonable allocations cleanly.

Example:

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

The output contains one uppercase hexadecimal digit per cell. Bits 0, 1, 2,
and 3 encode closed north, east, south, and west walls respectively. Rows are
followed by an empty line, the entry `x,y`, the exit `x,y`, and the shortest
path using `N`, `E`, `S`, and `W`. Every line ends in `\n`.

## Generation algorithm and technical choices

The grid starts with all four walls closed. The 42 pattern consists of fully
closed cells and is placed as close to the centre as possible. Placement
avoids the entry, exit, corners, and centre where required, and checks that it
does not disconnect the remaining cells. Alternative positions are tried if a
placement prevents a playable non-perfect board. If the grid or its protected
cells cannot accommodate any valid pattern, a console warning explains the
omission; the warning remains visible in the interactive renderer.

The base maze is a randomized spanning tree over all non-pattern cells:

- **Recursive backtracker** (implemented iteratively) performs a randomized
  depth-first search and backtracks with an explicit stack. It produces long,
  winding corridors, which makes it the default for a classic maze feel.
- **Randomized Prim** randomly selects an edge from the frontier of the growing
  tree. It produces a different corridor distribution with shorter branches.

The backtracker was selected as the default because its implementation is
small, iterative (so Python's recursion limit is irrelevant), linear in the
number of cells, and naturally produces the requested winding perfect mazes.
Prim is included as a generation-algorithm bonus.

In non-perfect mode, a braiding pass opens walls at dead-ends and then adds
further loops. Every candidate opening is rejected if it would create a fully
open 3x3 block. The generator checks connectivity, reciprocal wall encoding,
closed outer borders, at least two independent entry-to-exit routes, and a
cycle rank of at least two. Up to two recesses caused by the closed 42 glyph
may remain; boards without the pattern can be completely dead-end-free.

A breadth-first search computes a shortest path. The two-route check uses two
unit-capacity augmenting-path searches, ensuring that the routes do not share
an edge rather than merely counting unrelated loops elsewhere on the board.

## Reusable module

All generation, solving, validation, and serialization logic lives in the
standalone `mazegen.py` module. Its module docstring contains a quick-start
example, and the package has no dependency on the viewer or configuration
parser.

Build the wheel from the repository sources:

```sh
. .venv/bin/activate
make build
python3 -m pip install ./mazegen-1.0.0-py3-none-any.whl
```

Then use it in another project:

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
grid = maze.generate()             # grid[y][x]: integer wall mask, 0..15
solution = maze.shortest_path()    # e.g. "EESSE..."
coordinates = maze.path_cells()    # [(0, 0), (1, 0), ...]
maze.write("maze.txt")

# Optional inspection:
print(maze.pattern_cells)           # fully closed cells forming 42
print(maze.dead_ends, maze.cycle_count)
maze.validate()                     # raises MazeError on an invalid structure
```

Call `generate()` again on the same instance to reproduce its original grid.
Create an instance without `seed`, or with a different seed, for a new maze.
`MazeError` reports invalid parameters, impossible boards, and invalid access
before generation.

The generator is released under the MIT license in `LICENSE.md`, which
explicitly permits reuse, modification, and distribution in later projects.

## Team and project management

This is a solo project: **jvan-ges** is responsible for design, algorithms,
terminal rendering, packaging, documentation, and tests.

The anticipated plan was: (1) define the wall model and configuration parser,
(2) implement and validate a perfect generator, (3) add braiding and shortest
paths, (4) build the interactive renderer, and (5) package and document the
reusable module. During development, pattern placement became a larger part of
the work than expected: small grids and border placements required explicit
connectivity checks and a warning-based fallback. Validation was therefore
added alongside generation rather than postponed until the end.

Randomized multi-seed tests and direct ASCII inspection worked well for
catching asymmetric walls and disconnected pattern recesses. The main area for
improvement would be a graphical renderer and generation animation. Git, Make,
`unittest`, `flake8`, `mypy`, `build`, and Python virtual environments are the
project tools.

## Resources

- [Wikipedia — Maze generation algorithms](https://en.wikipedia.org/wiki/Maze_generation_algorithm):
  spanning trees, randomized depth-first search, and randomized Prim.
- [Wikipedia — Maze solving algorithms](https://en.wikipedia.org/wiki/Maze_solving_algorithm):
  shortest-path search and maze properties.
- [Python documentation](https://docs.python.org/3/): `random`, `collections`,
  `pathlib`, type hints, and `unittest`.
- [PEP 257](https://peps.python.org/pep-0257/) and
  [PEP 8](https://peps.python.org/pep-0008/): docstrings and Python style.
- [setuptools documentation](https://setuptools.pypa.io/en/latest/userguide/pyproject_config.html):
  declarative single-module packaging.

AI assistance was used to draft and review the project structure, algorithmic
validation helpers, terminal renderer, unit-test cases, packaging metadata,
and this documentation. The generated code and tests were executed locally;
small-grid pattern placement and braided-board invariants were specifically
checked and adjusted during development.
