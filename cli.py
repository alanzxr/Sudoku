"""Solve a Sudoku from the command line.

Examples:
    python cli.py
    python cli.py "<81 digits>"
    python cli.py puzzle.txt --all
"""

from __future__ import annotations

import argparse
import sys
import time
from itertools import islice
from pathlib import Path

from solver import SAMPLE, Board, format_grid, parse_grid, solutions


def _read_puzzle(source: str) -> str:
    if source not in ("", ".", ".."):
        path = Path(source)
        try:
            exists = path.exists()
        except OSError:
            exists = False
        if exists:
            return path.read_text(encoding="utf-8")
    if any(ch.isalpha() or ch in "/\\" for ch in source):
        raise ValueError(f"File not found: {source}")
    return source


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Solve a Sudoku puzzle.")
    parser.add_argument(
        "puzzle",
        nargs="?",
        default=SAMPLE,
        help="81 cells as text or a path to a text file ('0' or '.' = empty). Defaults to a sample.",
    )
    parser.add_argument("--all", action="store_true", help="print every solution, not just the first")
    args = parser.parse_args(argv)

    try:
        board = Board(parse_grid(_read_puzzle(args.puzzle)))
    except (OSError, ValueError) as error:
        parser.error(str(error))

    print(f"Puzzle:\n{format_grid(board.grid)}\n")
    start = time.perf_counter()
    found = solutions(board) if args.all else islice(solutions(board), 2)

    count = 0
    try:
        for count, grid in enumerate(found, start=1):
            if args.all or count == 1:
                print(f"Solution {count} ({time.perf_counter() - start:.3f}s):\n{format_grid(grid)}\n")
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130

    if count == 0:
        print("No solution exists.")
        return 1
    if args.all:
        print(f"{count} solution(s) found in {time.perf_counter() - start:.3f}s.")
    elif count > 1:
        print("Note: this puzzle has more than one solution (use --all to list them).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
