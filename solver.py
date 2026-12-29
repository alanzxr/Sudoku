"""Sudoku engine: candidate tracking, logical deduction and backtracking search.

Cells are stored internally as flat indices 0..80 (index = row * 9 + col), and each cell's
candidates as a bitmask where bit d is set if digit d is still possible. The public API uses
(row, col) tuples and plain digit lists.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

Cell = tuple[int, int]
Grid = list[list[int]]

DIGITS = range(1, 10)
ALL_DIGITS = sum(1 << d for d in DIGITS)  # 0b1111111110

ROWS = tuple(tuple(r * 9 + c for c in range(9)) for r in range(9))
COLS = tuple(tuple(r * 9 + c for r in range(9)) for c in range(9))
BOXES = tuple(
    tuple((br + r) * 9 + bc + c for r in range(3) for c in range(3))
    for br in range(0, 9, 3)
    for bc in range(0, 9, 3)
)
UNITS = ROWS + COLS + BOXES
PEERS = tuple(tuple({p for unit in UNITS if i in unit for p in unit} - {i}) for i in range(81))

SAMPLE = (
    "060030780"
    "800009050"
    "005000104"
    "009004810"
    "501080960"
    "006700400"
    "008000070"
    "000000500"
    "100400000"
)


def digits_in(mask: int) -> list[int]:
    return [d for d in DIGITS if mask >> d & 1]


_SEPARATORS = frozenset("|-+_,")


def parse_grid(text: str) -> Grid:
    """Parse 81 cells from text. Digits 1-9 are givens; '0' or '.' mark empty cells."""
    cells: list[int] = []
    for ch in text:
        if "0" <= ch <= "9":
            cells.append(int(ch))
        elif ch == ".":
            cells.append(0)
        elif not (ch.isspace() or ch in _SEPARATORS):
            raise ValueError(f"Unexpected character {ch!r} in puzzle.")
    if len(cells) != 81:
        raise ValueError(f"A Sudoku needs 81 cells, found {len(cells)}.")
    return [cells[r * 9:(r + 1) * 9] for r in range(9)]


def format_grid(grid: Grid) -> str:
    """Render a grid as text with box separators and '.' for empty cells."""
    lines = []
    for r, row in enumerate(grid):
        if r in (3, 6):
            lines.append("------+-------+------")
        cells = [str(v) if v else "." for v in row]
        lines.append(" | ".join(" ".join(cells[i:i + 3]) for i in (0, 3, 6)))
    return "\n".join(lines)


def find_conflicts(grid: Grid) -> set[Cell]:
    """Return the (row, col) cells whose digit is repeated within a row, column or box."""
    conflicts: set[Cell] = set()
    for unit in UNITS:
        seen: dict[int, list[Cell]] = {}
        for i in unit:
            r, c = divmod(i, 9)
            if value := grid[r][c]:
                seen.setdefault(value, []).append((r, c))
        for cells in seen.values():
            if len(cells) > 1:
                conflicts.update(cells)
    return conflicts


class Board:
    """Cell values plus the remaining candidate digits of every empty cell."""

    def __init__(self, grid: Grid):
        if len(grid) != 9 or any(len(row) != 9 for row in grid):
            raise ValueError("Grid must be 9x9.")
        if any(not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 9 for row in grid for v in row):
            raise ValueError("Grid values must be integers from 0 to 9.")
        if find_conflicts(grid):
            raise ValueError("The puzzle has repeated digits in a row, column or box.")
        self.values = [0] * 81
        self.masks = [ALL_DIGITS] * 81
        self.consistent = True  # becomes False as soon as a contradiction is detected
        for i in range(81):
            value = grid[i // 9][i % 9]
            if value:
                self._place(i, value)

    @property
    def grid(self) -> Grid:
        return [self.values[r * 9:(r + 1) * 9] for r in range(9)]

    def copy(self) -> Board:
        clone = Board.__new__(Board)
        clone.values = self.values[:]
        clone.masks = self.masks[:]
        clone.consistent = self.consistent
        return clone

    def candidates(self, cell: Cell) -> list[int]:
        r, c = cell
        return digits_in(self.masks[r * 9 + c])

    def place(self, cell: Cell, digit: int) -> None:
        r, c = cell
        self._place(r * 9 + c, digit)

    def _place(self, i: int, digit: int) -> None:
        """Fill cell i and remove the digit from its peers' candidates."""
        bit = 1 << digit
        if not self.masks[i] & bit:
            self.consistent = False
        self.values[i] = digit
        self.masks[i] = 0
        for p in PEERS[i]:
            if self.masks[p] & bit:
                self.masks[p] ^= bit
                if not self.masks[p]:
                    self.consistent = False

    def is_solved(self) -> bool:
        return self.consistent and 0 not in self.values

    def is_contradiction(self) -> bool:
        return not self.consistent

    def apply_logic(self) -> int:
        """Fill forced moves (naked and hidden singles) until stuck or contradictory."""
        filled = 0
        progress = True
        while progress and self.consistent:
            progress = False
            for i, mask in enumerate(self.masks):
                if mask and not mask & (mask - 1):  # naked single
                    self._place(i, mask.bit_length() - 1)
                    filled += 1
                    if not self.consistent:
                        return filled
                    progress = True
            for unit in UNITS:
                once = twice = placed = 0
                for i in unit:
                    m = self.masks[i]
                    twice |= once & m
                    once |= m
                    placed |= 1 << self.values[i]
                if (once | placed) & ALL_DIGITS != ALL_DIGITS:
                    self.consistent = False
                    return filled
                for digit in digits_in(once & ~twice):  # hidden single
                    spot = next((i for i in unit if self.masks[i] >> digit & 1), None)
                    if spot is None:
                        self.consistent = False
                        return filled
                    self._place(spot, digit)
                    filled += 1
                    if not self.consistent:
                        return filled
                    progress = True
        return filled

    def best_guess_cell(self) -> Cell:
        """Return the empty cell with the fewest candidates."""
        i = min((i for i in range(81) if not self.values[i]), key=lambda idx: self.masks[idx].bit_count())
        return divmod(i, 9)


def solutions(board: Board, *, stop: Callable[[], bool] | None = None) -> Iterator[Grid]:
    """Yield every solution of the board (depth-first search with logic propagation)."""
    def search(state: Board) -> Iterator[Grid]:
        if stop and stop():
            return
        state.apply_logic()
        if state.is_contradiction():
            return
        if state.is_solved():
            yield state.grid
            return
        cell = state.best_guess_cell()
        for digit in state.candidates(cell):
            if stop and stop():
                return
            branch = state.copy()
            branch.place(cell, digit)
            yield from search(branch)

    return search(board.copy())


class StepSolver:
    """Solve a board one visible step at a time: deduce, guess, or backtrack."""

    def __init__(self, board: Board):
        self._initial = board.copy()
        self.board = board.copy()
        self._stack: list[tuple[Board, Cell, list[int]]] = []

    @property
    def guessed_cells(self) -> list[Cell]:
        return [cell for _, cell, _ in self._stack]

    def step(self) -> str:
        """Advance the search by one step and describe what happened."""
        board = self.board
        if board.is_solved():
            return "Solved!"
        if not board.is_contradiction():
            filled = board.apply_logic()
            if board.is_solved():
                return "Solved!"
            if filled:
                suffix = " — dead end reached." if board.is_contradiction() else "."
                return f"Deduced {filled} cell{'s' if filled > 1 else ''} by logic{suffix}"
            if not board.is_contradiction():
                cell = board.best_guess_cell()
                return self._guess(board.copy(), cell, board.candidates(cell))
        return self._backtrack()

    def _guess(self, before: Board, cell: Cell, digits: list[int]) -> str:
        digit, *untried = digits
        self._stack.append((before, cell, untried))
        self.board.place(cell, digit)
        return f"Guessed {digit} at R{cell[0] + 1}C{cell[1] + 1}."

    def _backtrack(self) -> str:
        while self._stack:
            before, cell, untried = self._stack.pop()
            if untried:
                self.board = before.copy()
                return "Dead end, backtracking. " + self._guess(before, cell, untried)
        self.board = self._initial.copy()
        self.board.consistent = False
        return "No solution exists."
