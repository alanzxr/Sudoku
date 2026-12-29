"""Solve a Sudoku from the command line.

Examples:
    python cli.py
    python cli.py "060030780800009050005000104009004810501080960006700400008000070000000500100400000"
    python cli.py puzzle.txt --all
"""

import argparse
import time
from itertools import islice
from pathlib import Path

from solver import SAMPLE, Board, format_grid, parse_grid, solutions


def main() -> None:
    parser = argparse.ArgumentParser(description="Solve a Sudoku puzzle.")
    parser.add_argument(
        "puzzle",
        nargs="?",
        default=SAMPLE,
        help="81 cells as text or a path to a text file ('0' or '.' = empty). Defaults to a sample.",
    )
    parser.add_argument("--all", action="store_true", help="print every solution, not just the first")
    args = parser.parse_args()

    text = Path(args.puzzle).read_text() if Path(args.puzzle).is_file() else args.puzzle
    try:
        board = Board(parse_grid(text))
    except ValueError as error:
        parser.error(str(error))

    print(f"Puzzle:\n{format_grid(board.grid)}\n")
    start = time.perf_counter()
    found = solutions(board) if args.all else islice(solutions(board), 2)

    count = 0
    for count, grid in enumerate(found, start=1):
        if args.all or count == 1:
            print(f"Solution {count} ({time.perf_counter() - start:.3f}s):\n{format_grid(grid)}\n")

    if count == 0:
        print("No solution exists.")
    elif args.all:
        print(f"{count} solution(s) found in {time.perf_counter() - start:.3f}s.")
    elif count > 1:
        print("Note: this puzzle has more than one solution (use --all to list them).")


if __name__ == "__main__":
    main()
