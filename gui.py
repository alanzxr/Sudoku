"""Tkinter front-end for the Sudoku solver.

Run with:  python gui.py
"""

from __future__ import annotations

import threading
import tkinter as tk
from functools import partial
from itertools import islice
from tkinter import ttk

from solver import (
    SAMPLE,
    Board,
    Cell,
    Grid,
    StepSolver,
    find_conflicts,
    parse_grid,
    solutions,
)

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
    "ok": "#16a34a",
    "hint": "#71717a",
}

# Shortcut modifier masks by Tk windowing system (keeps NumLock working on Windows and X11).
MOD_MASKS = {
    "aqua": 0x0004 | 0x0008 | 0x0010,  # Control | Command | Option
    "win32": 0x0004 | 0x20000,         # Control | Alt (0x0008 is NumLock on Windows)
}

CELLS = [(r, c) for r in range(9) for c in range(9)]
HINT = "Click a cell and type 1-9 to edit, Backspace to clear, arrows to move.  Paste an 81-digit puzzle."


def same_house(a: Cell, b: Cell) -> bool:
    """True if two cells share a row, column or box."""
    return a[0] == b[0] or a[1] == b[1] or (a[0] // 3, a[1] // 3) == (b[0] // 3, b[1] // 3)


class SudokuApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.givens: Grid = parse_grid(SAMPLE)
        self.solver: StepSolver | None = None
        self.selected: Cell | None = None
        self._cancel: threading.Event | None = None
        self.show_candidates = tk.BooleanVar(value=True)
        self.status = tk.StringVar()
        self._mod_mask = MOD_MASKS.get(
            str(root.tk.call("tk", "windowingsystem")), 0x0004 | 0x0008  # Control | Alt on X11
        )

        root.title("Sudoku Solver")
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self._on_close)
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

        self.status_label = ttk.Label(
            frame, textvariable=self.status, font=("Helvetica", 13), wraplength=SIDE
        )
        self.status_label.pack(anchor=tk.W, pady=(14, 2))
        ttk.Label(
            frame, text=HINT, foreground=COLORS["hint"], font=("Helvetica", 11), wraplength=SIDE
        ).pack(anchor=tk.W)

    def _bind_keys(self) -> None:
        self.root.bind("<Key>", self._on_key)
        self.root.bind("<space>", lambda _: self.step())
        self.root.bind("<Return>", lambda _: self.solve())
        self.root.bind("<KP_Enter>", lambda _: self.solve())
        self.root.bind("<Escape>", lambda _: self.reset())
        self.root.bind("<<Paste>>", lambda _: self.paste())
        for key, (dr, dc) in {"Up": (-1, 0), "Down": (1, 0), "Left": (0, -1), "Right": (0, 1)}.items():
            self.root.bind(f"<{key}>", partial(self._move_selection, dr, dc))

    # ----- actions ----------------------------------------------------------------

    def step(self) -> None:
        self._cancel_solve()
        if self.solver is None:
            board = self._start_board()
            if board is None:
                return
            self.solver = StepSolver(board)
        message = self.solver.step()
        board = self.solver.board
        tone = "ok" if board.is_solved() else "error" if board.is_contradiction() else "info"
        self._set_status(message, tone)
        self.redraw()

    def solve(self) -> None:
        self._cancel_solve()
        board = self._start_board()
        if board is None:
            return
        cancel = threading.Event()
        found: list[Grid] | None = None
        self._cancel = cancel

        def worker() -> None:
            nonlocal found
            res = list(islice(solutions(board, stop=cancel.is_set), 2))
            if not cancel.is_set():
                found = res

        def poll() -> None:
            if self._cancel is not cancel:
                return
            if thread.is_alive():
                self.root.after(30, poll)
                return
            self._cancel = None
            if found is None:
                return
            if not found:
                self.solver = None
                self._set_status("No solution exists.", "error")
            else:
                self.solver = StepSolver(Board(found[0]))
                msg = "Solved, but this puzzle has more than one solution." if len(found) > 1 else "Solved!"
                self._set_status(msg, "ok")
            self.redraw()

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        thread.join(0.02)
        if thread.is_alive():
            self._set_status("Solving... (press Esc to cancel)")
        poll()

    def reset(self) -> None:
        msg = "Solve cancelled." if self._cancel is not None else "Reset to the original puzzle."
        self._after_edit(msg)

    def load(self, grid: Grid) -> None:
        self.givens = [row[:] for row in grid]
        self.selected = None
        msg = "Puzzle loaded." if any(map(any, self.givens)) else "Grid cleared. Type in a puzzle."
        self._after_edit(msg)

    def paste(self) -> None:
        try:
            self.load(parse_grid(self.root.clipboard_get()))
        except (tk.TclError, ValueError) as error:
            self._set_status(f"Could not paste a puzzle: {error}", "error")

    def edit(self, cell: Cell, digit: int) -> None:
        r, c = cell
        if self._cancel is None and self.solver is None and self.givens[r][c] == digit:
            return
        self.givens[r][c] = digit
        self._after_edit("Puzzle edited.")

    def _after_edit(self, message: str) -> None:
        self._cancel_solve()
        self.solver = None
        if find_conflicts(self.givens):
            self._set_status("Repeated digit in a row, column or box (shown in red).", "error")
        else:
            self._set_status(message)
        self.redraw()

    # ----- helpers ----------------------------------------------------------------

    def _cancel_solve(self) -> None:
        if self._cancel is not None:
            self._cancel.set()
            self._cancel = None

    def _on_close(self) -> None:
        self._cancel_solve()
        self.root.destroy()

    def _start_board(self) -> Board | None:
        try:
            return Board(self.givens)
        except ValueError as error:
            self._set_status(str(error), "error")
            return None

    def _set_status(self, text: str, tone: str = "info") -> None:
        self.status.set(text)
        fg = COLORS["ok"] if tone == "ok" else COLORS["conflict"] if tone == "error" else ""
        self.status_label.configure(foreground=fg)

    def _on_click(self, event: tk.Event[tk.Misc]) -> None:
        r, c = (event.y - PAD) // CELL, (event.x - PAD) // CELL
        self.selected = (r, c) if 0 <= r < 9 and 0 <= c < 9 else None
        self.redraw()

    def _move_selection(self, dr: int, dc: int, _event: tk.Event[tk.Misc] | None = None) -> None:
        if self.selected is None:
            self.selected = (0, 0)
        else:
            r, c = self.selected
            self.selected = ((r + dr) % 9, (c + dc) % 9)
        self.redraw()

    def _on_key(self, event: tk.Event[tk.Misc]) -> None:
        if self.selected is None or (isinstance(event.state, int) and event.state & self._mod_mask):
            return
        if event.char and event.char in "123456789":
            self.edit(self.selected, int(event.char))
        elif event.char in ("0", ".") or event.keysym in ("BackSpace", "Delete", "period", "KP_Decimal"):
            self.edit(self.selected, 0)

    # ----- drawing ----------------------------------------------------------------

    def redraw(self) -> None:
        conflicts = set() if self.solver else find_conflicts(self.givens)
        board: Board | None = self.solver.board if self.solver else (None if conflicts else Board(self.givens))
        grid = board.grid if board else self.givens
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
            if (r, c) == self.selected and (r, c) in conflicts:
                self.canvas.create_rectangle(
                    x + 2, y + 2, x + CELL - 2, y + CELL - 2, outline=COLORS["conflict"], width=2
                )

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
            color, width = (COLORS["box_line"], 3) if i % 3 == 0 else (COLORS["thin_line"], 1)
            self.canvas.create_line(PAD, offset, SIDE - PAD, offset, fill=color, width=width)
            self.canvas.create_line(offset, PAD, offset, SIDE - PAD, fill=color, width=width)


def main() -> None:
    root = tk.Tk()
    SudokuApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
