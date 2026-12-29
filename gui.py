"""Tkinter front-end for the Sudoku solver.

Run with:  python gui.py
"""

import os

os.environ.setdefault("TK_USE_INPUT_METHODS", "0")  # avoids Tk input-method glitches on macOS

import tkinter as tk
from itertools import islice
from tkinter import ttk

from solver import SAMPLE, Board, StepSolver, find_conflicts, parse_grid, solutions

CELL = 56
PAD = 3  # keeps the outer border fully visible
SIDE = 9 * CELL + 2 * PAD

COLORS = {
    "background": "#ffffff",
    "thin_line": "#c4c9d1",
    "box_line": "#2b2f36",
    "given": "#1f2328",
    "solved": "#2563eb",
    "guess": "#d97706",
    "candidate": "#8b929c",
    "selected": "#c7dcff",
    "same_digit": "#dbe7fb",
    "peer": "#f1f4f8",
    "conflict": "#dc2626",
    "conflict_bg": "#fde2e2",
    "ok": "#15803d",
    "info": "#374151",
    "hint": "#6b7280",
}

CELLS = [(r, c) for r in range(9) for c in range(9)]


def same_house(a, b) -> bool:
    """True if two cells share a row, column or box."""
    return a[0] == b[0] or a[1] == b[1] or (a[0] // 3, a[1] // 3) == (b[0] // 3, b[1] // 3)


HINT = "Click a cell and type 1-9 to edit, Backspace to clear, arrows to move.  Paste an 81-digit puzzle."


class SudokuApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.givens = parse_grid(SAMPLE)
        self.solver = None  # StepSolver while a solve is in progress
        self.selected = None
        self.show_candidates = tk.BooleanVar(value=True)
        self.status = tk.StringVar()

        root.title("Sudoku Solver")
        root.resizable(False, False)
        self._build_layout()
        self._bind_keys()
        self._set_status("Press Step to solve one move at a time, or Solve to finish instantly.")
        self.redraw()

    # ----- layout -----------------------------------------------------------------

    def _build_layout(self) -> None:
        frame = ttk.Frame(self.root, padding=16)
        frame.pack()

        self.canvas = tk.Canvas(
            frame, width=SIDE, height=SIDE, bg=COLORS["background"], highlightthickness=0
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_click)

        solve_row = ttk.Frame(frame)
        solve_row.pack(fill=tk.X, pady=(14, 4))
        for text, command in (
            ("Step  (Space)", self.step),
            ("Solve  (Enter)", self.solve),
            ("Reset  (Esc)", self.reset),
        ):
            ttk.Button(solve_row, text=text, command=command, takefocus=False).pack(
                side=tk.LEFT, expand=True, fill=tk.X, padx=2
            )

        puzzle_row = ttk.Frame(frame)
        puzzle_row.pack(fill=tk.X)
        for text, command in (
            ("Sample puzzle", lambda: self.load(parse_grid(SAMPLE))),
            ("Clear grid", lambda: self.load([[0] * 9 for _ in range(9)])),
        ):
            ttk.Button(puzzle_row, text=text, command=command, takefocus=False).pack(
                side=tk.LEFT, expand=True, fill=tk.X, padx=2
            )
        ttk.Checkbutton(
            puzzle_row,
            text="Show candidates",
            variable=self.show_candidates,
            command=self.redraw,
            takefocus=False,
        ).pack(side=tk.LEFT, padx=(10, 2))

        self.status_label = ttk.Label(frame, textvariable=self.status, font=("Helvetica", 13))
        self.status_label.pack(anchor=tk.W, pady=(14, 2))
        ttk.Label(
            frame, text=HINT, foreground=COLORS["hint"], font=("Helvetica", 11), wraplength=SIDE
        ).pack(anchor=tk.W)

    def _bind_keys(self) -> None:
        self.root.bind("<Key>", self._on_key)
        self.root.bind("<space>", lambda _: self.step())
        self.root.bind("<Return>", lambda _: self.solve())
        self.root.bind("<Escape>", lambda _: self.reset())
        self.root.bind("<<Paste>>", lambda _: self.paste())
        for key, (dr, dc) in {"Up": (-1, 0), "Down": (1, 0), "Left": (0, -1), "Right": (0, 1)}.items():
            self.root.bind(f"<{key}>", lambda _, dr=dr, dc=dc: self._move_selection(dr, dc))

    # ----- actions ----------------------------------------------------------------

    def step(self) -> None:
        if self.solver is None:
            board = self._start_board()
            if board is None:
                return
            self.solver = StepSolver(board)
        message = self.solver.step()
        tone = "ok" if message == "Solved!" else "error" if message.startswith("No") else "info"
        self._set_status(message, tone)
        self.redraw()

    def solve(self) -> None:
        board = self._start_board()
        if board is None:
            return
        found = list(islice(solutions(board), 2))
        if not found:
            self._set_status("No solution exists.", "error")
            return
        self.solver = StepSolver(Board(found[0]))
        if len(found) > 1:
            self._set_status("Solved, but this puzzle has more than one solution.", "ok")
        else:
            self._set_status("Solved!", "ok")
        self.redraw()

    def reset(self) -> None:
        self.solver = None
        self._set_status("Reset to the original puzzle.")
        self.redraw()

    def load(self, grid) -> None:
        self.givens = grid
        self.solver = None
        self.selected = None
        self._set_status("Puzzle loaded." if any(map(any, grid)) else "Grid cleared. Type in a puzzle.")
        self.redraw()

    def paste(self) -> None:
        try:
            self.load(parse_grid(self.root.clipboard_get()))
        except (tk.TclError, ValueError) as error:
            self._set_status(f"Could not paste a puzzle: {error}", "error")

    def edit(self, cell, digit: int) -> None:
        r, c = cell
        self.givens[r][c] = digit
        self.solver = None  # editing the puzzle restarts the solve
        if find_conflicts(self.givens):
            self._set_status("Repeated digit in a row, column or box (shown in red).", "error")
        else:
            self._set_status("Puzzle edited.")
        self.redraw()

    # ----- helpers ----------------------------------------------------------------

    def _start_board(self):
        """Board built from the givens, or None (with an error message) if they conflict."""
        try:
            return Board(self.givens)
        except ValueError as error:
            self._set_status(str(error), "error")
            return None

    def _current_board(self):
        if self.solver:
            return self.solver.board
        try:
            return Board(self.givens)
        except ValueError:
            return None

    def _set_status(self, text: str, tone: str = "info") -> None:
        self.status.set(text)
        self.status_label.configure(foreground=COLORS["conflict" if tone == "error" else tone])

    def _on_click(self, event) -> None:
        r, c = (event.y - PAD) // CELL, (event.x - PAD) // CELL
        self.selected = (r, c) if 0 <= r < 9 and 0 <= c < 9 else None
        self.redraw()

    def _move_selection(self, dr: int, dc: int) -> None:
        if self.selected is None:
            self.selected = (0, 0)
        else:
            r, c = self.selected
            self.selected = ((r + dr) % 9, (c + dc) % 9)
        self.redraw()

    def _on_key(self, event) -> None:
        if self.selected is None:
            return
        if event.char and event.char in "123456789":
            self.edit(self.selected, int(event.char))
        elif event.char == "0" or event.keysym in ("BackSpace", "Delete", "period"):
            self.edit(self.selected, 0)

    # ----- drawing ----------------------------------------------------------------

    def redraw(self) -> None:
        board = self._current_board()
        grid = board.grid if board else self.givens
        conflicts = find_conflicts(self.givens)
        guesses = set(self.solver.guessed_cells) if self.solver else set()
        selected_digit = grid[self.selected[0]][self.selected[1]] if self.selected else 0

        self.canvas.delete("all")
        for r, c in CELLS:
            x, y = PAD + c * CELL, PAD + r * CELL
            value = grid[r][c]

            if (r, c) in conflicts:
                fill = COLORS["conflict_bg"]
            elif (r, c) == self.selected:
                fill = COLORS["selected"]
            elif value and value == selected_digit:
                fill = COLORS["same_digit"]
            elif self.selected and same_house((r, c), self.selected):
                fill = COLORS["peer"]
            else:
                fill = COLORS["background"]
            self.canvas.create_rectangle(x, y, x + CELL, y + CELL, fill=fill, width=0)

            if value:
                if (r, c) in conflicts:
                    color = COLORS["conflict"]
                elif self.givens[r][c]:
                    color = COLORS["given"]
                else:
                    color = COLORS["guess" if (r, c) in guesses else "solved"]
                weight = "bold" if self.givens[r][c] else "normal"
                self.canvas.create_text(
                    x + CELL / 2, y + CELL / 2, text=value, fill=color, font=("Helvetica", 24, weight)
                )
            elif board and self.show_candidates.get():
                for digit in board.candidates((r, c)):
                    sub_r, sub_c = divmod(digit - 1, 3)
                    self.canvas.create_text(
                        x + (sub_c + 0.5) * CELL / 3,
                        y + (sub_r + 0.5) * CELL / 3,
                        text=digit,
                        fill=COLORS["candidate"],
                        font=("Helvetica", 10),
                    )

        for i in range(10):
            offset = PAD + i * CELL
            is_box = i % 3 == 0
            color, width = (COLORS["box_line"], 3) if is_box else (COLORS["thin_line"], 1)
            self.canvas.create_line(PAD, offset, SIDE - PAD, offset, fill=color, width=width)
            self.canvas.create_line(offset, PAD, offset, SIDE - PAD, fill=color, width=width)


def main() -> None:
    root = tk.Tk()
    SudokuApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
