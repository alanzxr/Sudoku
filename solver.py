"""Sudoku engine: candidate tracking, logical deduction and backtracking search.

Cells are stored internally as flat indices 0..80 (index = row * 9 + col), and each cell's
candidates as a bitmask where bit d is set if digit d is still possible. The public API uses
(row, col) tuples and plain digit lists.
"""

from __future__ import annotations

from typing import Iterator, List, Tuple

Cell = Tuple[int, int]
Grid = List[List[int]]

DIGITS = range(1, 10)
ALL_DIGITS = sum(1 << d for d in DIGITS)  # 0b1111111110

ROWS = [[r * 9 + c for c in range(9)] for r in range(9)]
COLS = [[r * 9 + c for r in range(9)] for c in range(9)]
BOXES = [
    [(br + r) * 9 + bc + c for r in range(3) for c in range(3)]
    for br in range(0, 9, 3)
    for bc in range(0, 9, 3)
]
UNITS = ROWS + COLS + BOXES
PEERS = [tuple({p for unit in UNITS if i in unit for p in unit} - {i}) for i in range(81)]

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


def digits_in(mask: int) -> List[int]:
    return [d for d in DIGITS if mask >> d & 1]


def count_digits(mask: int) -> int:
    return bin(mask).count("1")


def parse_grid(text: str) -> Grid:
    """Parse 81 cells from text. Digits 1-9 are givens; '0' or '.' mark empty cells.

    Any other characters (whitespace, separators) are ignored.
    """
    cells = [0 if ch == "." else int(ch) for ch in text if ch.isdigit() or ch == "."]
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


def cell_name(cell: Cell) -> str:
    r, c = cell
    return f"R{r + 1}C{c + 1}"


def find_conflicts(grid: Grid) -> set:
    """Return the (row, col) cells whose digit is repeated within a row, column or box."""
    conflicts = set()
    for unit in UNITS:
        seen = {}
        for i in unit:
            value = grid[i // 9][i % 9]
            if value:
                seen.setdefault(value, []).append(divmod(i, 9))
        for cells in seen.values():
            if len(cells) > 1:
                conflicts.update(cells)
    return conflicts


class Board:
    """Cell values plus the remaining candidate digits of every empty cell."""

    def __init__(self, grid: Grid):
        if find_conflicts(grid):
            raise ValueError("The puzzle has repeated digits in a row, column or box.")
        self.values = [0] * 81
        self.masks = [ALL_DIGITS] * 81
        self.consistent = True  # becomes False as soon as a contradiction is detected
        for i in range(81):
            if grid[i // 9][i % 9]:
                self._place(i, grid[i // 9][i % 9])

    @property
    def grid(self) -> Grid:
        return [self.values[r * 9:(r + 1) * 9] for r in range(9)]

    def copy(self) -> Board:
        clone = Board.__new__(Board)
        clone.values = self.values[:]
        clone.masks = self.masks[:]
        clone.consistent = self.consistent
        return clone

    def candidates(self, cell: Cell) -> List[int]:
        r, c = cell
        return digits_in(self.masks[r * 9 + c])

    def place(self, cell: Cell, digit: int) -> None:
        r, c = cell
        self._place(r * 9 + c, digit)

    def _place(self, i: int, digit: int) -> None:
        """Fill cell i and remove the digit from its peers' candidates."""
        bit = 1 << digit
        if not self.masks[i] & bit:
            self.consistent = False  # digit was already ruled out here
        self.values[i] = digit
        self.masks[i] = 0
        for p in PEERS[i]:
            if self.masks[p] & bit:
                self.masks[p] ^= bit
                if not self.masks[p]:
                    self.consistent = False  # an empty cell has no candidates left

    def is_solved(self) -> bool:
        return self.consistent and 0 not in self.values

    def is_contradiction(self) -> bool:
        return not self.consistent

    def apply_logic(self) -> int:
        """Fill forced moves until stuck or contradictory. Returns the number of cells filled.

        Naked single: an empty cell with only one candidate.
        Hidden single: a digit that fits in only one cell of a row, column or box.
        """
        filled = 0
        progress = True
        while progress and self.consistent:
            progress = False
            for i, mask in enumerate(self.masks):
                if mask and not mask & (mask - 1):  # exactly one bit set
                    self._place(i, mask.bit_length() - 1)
                    filled += 1
                    progress = True
            for unit in UNITS:
                once = twice = placed = 0
                for i in unit:
                    twice |= once & self.masks[i]
                    once |= self.masks[i]
                    placed |= 1 << self.values[i]
                if (once | placed) & ALL_DIGITS != ALL_DIGITS:
                    self.consistent = False  # some missing digit fits nowhere in this unit
                    return filled
                for digit in digits_in(once & ~twice):
                    spots = [i for i in unit if self.masks[i] >> digit & 1]
                    if not spots:
                        self.consistent = False  # two digits were forced into the same cell
                        return filled
                    self._place(spots[0], digit)
                    filled += 1
                    progress = True
        return filled

    def best_guess_cell(self) -> Cell:
        """The empty cell with the fewest candidates (smallest branching factor)."""
        i = min((i for i in range(81) if not self.values[i]), key=lambda i: count_digits(self.masks[i]))
        return divmod(i, 9)


def solutions(board: Board) -> Iterator[Grid]:
    """Yield every solution of the board (depth-first, logic applied at each node)."""
    board = board.copy()
    board.apply_logic()
    if board.is_contradiction():
        return
    if board.is_solved():
        yield board.grid
        return
    cell = board.best_guess_cell()
    for digit in board.candidates(cell):
        branch = board.copy()
        branch.place(cell, digit)
        yield from solutions(branch)


class StepSolver:
    """Solve a board one visible step at a time: deduce, guess, or backtrack."""

    def __init__(self, board: Board):
        self.board = board
        # Each entry: (board before the guess, guessed cell, digits not yet tried there).
        self._stack: List[Tuple[Board, Cell, List[int]]] = []

    @property
    def guessed_cells(self) -> List[Cell]:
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
                return f"Deduced {filled} cell{'s' if filled > 1 else ''} by logic."
            if not board.is_contradiction():
                cell = board.best_guess_cell()
                return self._guess(board.copy(), cell, board.candidates(cell))
        return self._backtrack()

    def _guess(self, before: Board, cell: Cell, digits: List[int]) -> str:
        digit, *untried = digits
        self._stack.append((before, cell, untried))
        self.board.place(cell, digit)
        return f"Guessed {digit} at {cell_name(cell)}."

    def _backtrack(self) -> str:
        while self._stack:
            before, cell, untried = self._stack.pop()
            if untried:
                self.board = before.copy()
                return "Dead end, backtracking. " + self._guess(before, cell, untried)
        return "No solution exists."
