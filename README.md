# Sudoku Solver

A small Sudoku solver with a Tkinter GUI and a command-line interface. Pure Python 3.10+, no dependencies.

## GUI

```sh
python gui.py
```

| Action | How |
| --- | --- |
| Solve one step | **Step** or `Space` |
| Solve instantly | **Solve** or `Enter` |
| Reset to givens | **Reset** or `Esc` |
| Edit cells | Click a cell and type `1`-`9`; `Backspace`, `Delete`, `0`, or `.` clears; arrow keys move |
| Paste puzzle | Copy 81 digits (`0` or `.` = empty) and press `Cmd+V` / `Ctrl+V` |

Colors: **black** = given, **blue** = solved, **orange** = current guess, **red** = conflicting digits, small grey digits = remaining candidates.

## CLI

```sh
python cli.py                       # solve the built-in sample
python cli.py "<81 digits>"         # puzzle as text (0 or . = empty)
python cli.py puzzle.txt --all      # read from a file, list every solution
```

Exits with `0` when solved, `1` when unsolvable, `2` on invalid input, and `130` on `Ctrl+C`.

## How it works

[`solver.py`](solver.py) tracks each cell's candidates as a 9-bit mask, repeatedly fills forced moves (naked singles and hidden singles), and backtracks depth-first on the empty cell with the fewest remaining candidates. `solutions()` is a generator (GUI and CLI stop after 2 solutions to detect uniqueness); `StepSolver` runs the same search with an explicit stack for step-by-step display.
