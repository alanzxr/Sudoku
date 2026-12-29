# Sudoku Solver

A small Sudoku solver with a Tkinter GUI and a command-line interface. Pure Python, no dependencies.

The solver fills forced moves first (a cell with only one candidate, or a digit that fits in only
one spot of a row, column or box), then guesses on the cell with the fewest candidates and
backtracks when it hits a dead end. See [Algorithm](#algorithm) for details.

## GUI

```sh
python gui.py
```

| Action | How |
| --- | --- |
| Solve one move at a time | **Step** button or `Space` |
| Solve instantly | **Solve** button or `Enter` |
| Undo solving, keep the puzzle | **Reset** button or `Esc` |
| Edit the puzzle | Click a cell and type `1`-`9`; `Backspace` or `0` clears; arrow keys move |
| Load a puzzle | Copy 81 digits (`0` or `.` = empty) and paste with `Cmd+V` / `Ctrl+V` |

Colors: **black** = given, **blue** = solved, **orange** = current guess, **red** = conflicting
digits. Small grey digits are the remaining candidates (toggle with *Show candidates*).

## Command line

```sh
python cli.py                       # solve the built-in sample
python cli.py "<81 digits>"         # puzzle as text, 0 or . for empty cells
python cli.py puzzle.txt --all      # read from a file, list every solution
```

## Algorithm

The solver is constraint propagation plus depth-first search, all in [`solver.py`](solver.py).

### 1. Board representation

- The 81 cells are flat indices `0..80` (`index = row * 9 + col`).
- The 27 **units** (9 rows, 9 columns, 9 boxes) and each cell's 20 **peers** (cells sharing a
  unit with it) are computed once at import time.
- `values[i]` holds the digit in cell `i` (`0` = empty).
- `masks[i]` holds the cell's **candidates** as a bitmask: bit `d` is set if digit `d` is still
  possible. A full mask is `0b1111111110` (bits 1-9). Filled cells have mask `0`.

Bitmasks make the common operations single integer instructions (remove a candidate, test for
one candidate, combine a unit), and copying a board for a guess is just copying two short lists.

### 2. Placing a digit

`place(cell, d)` writes the digit, clears the cell's mask, and removes bit `d` from all 20 peers.
It detects contradictions immediately instead of rescanning the board later:

- the digit was not a candidate of the cell, or
- a peer loses its last candidate.

Either case sets `consistent = False`.

### 3. Logical deduction (`apply_logic`)

Two rules repeat until a pass makes no progress or a contradiction is found:

| Rule | Meaning | How it is found |
| --- | --- | --- |
| **Naked single** | An empty cell has exactly one candidate | `mask & (mask - 1) == 0`, i.e. one bit set |
| **Hidden single** | A digit fits in only one cell of a unit | Scan the unit's masks keeping `once` (digits seen at least once) and `twice` (seen at least twice); `once & ~twice` are the hidden singles |

The same unit scan also catches a third contradiction: a digit that is missing from the unit and
has no cell left where it can go (`once | placed` does not cover all nine digits).

Each pass places every forced move it finds, rather than restarting after each one.

### 4. Search (`solutions`)

When logic gets stuck, the solver guesses:

```mermaid
flowchart TD
    A[Copy board] --> B[Apply logic]
    B --> C{Contradiction?}
    C -- yes --> D[Abandon this branch]
    C -- no --> E{All cells filled?}
    E -- yes --> F[Yield solution]
    E -- no --> G[Pick empty cell with fewest candidates]
    G --> H[For each candidate digit:<br/>copy board, place digit, recurse]
```

- **Fewest candidates first** (the "minimum remaining values" heuristic): a cell with 2 options
  splits the search in two; guessing on a cell with 6 options would split it six ways.
- Each branch works on its own copy, so backtracking is simply returning from the recursion.
- `solutions()` is a generator, so callers decide how much work to do: the GUI and CLI stop after
  2 solutions to report whether the puzzle is unique, and `cli.py --all` takes them all.

### 5. Step-by-step mode (`StepSolver`)

The GUI's **Step** button runs the same search one visible step at a time, with an explicit stack
in place of recursion. Each stack entry holds the board before a guess, the guessed cell, and the
digits not yet tried there. Each step does the first of these that applies:

1. **Solved**: stop.
2. **Deduce**: apply logic. If any cells were filled, show them.
3. **Guess**: push the current board, place the first candidate of the cell with fewest options
   (shown in orange).
4. **Backtrack**: on a contradiction, pop entries until one has untried digits, restore that
   board and try the next digit. If the stack runs out, the puzzle has no solution.

### Performance

Time to find all solutions (each puzzle below has exactly one), Python 3.12, best of 3 runs:

| Puzzle | Time |
| --- | --- |
| Built-in sample | 0.5 ms |
| Hard 17-clue puzzle | 0.4 ms |
| Arto Inkala's "world's hardest Sudoku" | 28 ms |

The worst case is still exponential (Sudoku in general is NP-complete), but propagation plus the
fewest-candidates heuristic keeps the search tree very small for real puzzles.

## Project layout

| File | Purpose |
| --- | --- |
| `solver.py` | Engine: parsing, candidate bitmasks, logic, backtracking (`solutions`, `StepSolver`) |
| `gui.py` | Tkinter interface |
| `cli.py` | Command-line interface |
| `tests/` | Unit tests: `python -m unittest discover -s tests` |
