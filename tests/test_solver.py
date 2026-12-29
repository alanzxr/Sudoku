import unittest
from itertools import islice

from solver import (
    SAMPLE,
    UNITS,
    Board,
    StepSolver,
    find_conflicts,
    format_grid,
    parse_grid,
    solutions,
)


HARD = "800000000003600000070090200050007000000045700000100030001000068008500010090000400"


def is_valid_solution(grid, puzzle):
    givens_kept = all(not p or p == g for prow, grow in zip(puzzle, grid) for p, g in zip(prow, grow))
    units_complete = all(sorted(grid[i // 9][i % 9] for i in unit) == list(range(1, 10)) for unit in UNITS)
    return givens_kept and units_complete


class ParsingTests(unittest.TestCase):
    def test_round_trip(self):
        grid = parse_grid(SAMPLE)
        self.assertEqual(parse_grid(format_grid(grid)), grid)

    def test_dots_and_whitespace(self):
        self.assertEqual(parse_grid(". " * 81), [[0] * 9 for _ in range(9)])

    def test_wrong_length(self):
        with self.assertRaises(ValueError):
            parse_grid("123")

    def test_conflicts(self):
        grid = parse_grid(SAMPLE)
        grid[0][0] = 6  # duplicates the 6 at R1C2
        self.assertEqual(find_conflicts(grid), {(0, 0), (0, 1)})
        with self.assertRaises(ValueError):
            Board(grid)


class SolverTests(unittest.TestCase):
    def test_sample_is_solved(self):
        puzzle = parse_grid(SAMPLE)
        solution = next(solutions(Board(puzzle)))
        self.assertTrue(is_valid_solution(solution, puzzle))

    def test_hard_puzzle_is_unique(self):
        puzzle = parse_grid(HARD)
        found = list(solutions(Board(puzzle)))
        self.assertEqual(len(found), 1)
        self.assertTrue(is_valid_solution(found[0], puzzle))

    def test_empty_grid_has_many_solutions(self):
        empty = Board([[0] * 9 for _ in range(9)])
        self.assertEqual(len(list(islice(solutions(empty), 2))), 2)

    def test_unsolvable(self):
        # Row 1 needs a 9 at R1C9, but column 9 already has one.
        grid = parse_grid("12345678." + "0" * 72)
        grid[8][8] = 9
        self.assertEqual(list(solutions(Board(grid))), [])

    def test_step_solver_finds_solution(self):
        puzzle = parse_grid(HARD)
        stepper = StepSolver(Board(puzzle))
        for _ in range(10_000):
            if stepper.step() == "Solved!":
                break
        self.assertTrue(is_valid_solution(stepper.board.grid, puzzle))

    def test_step_solver_reports_no_solution(self):
        grid = parse_grid("12345678." + "0" * 72)
        grid[8][8] = 9
        stepper = StepSolver(Board(grid))
        messages = [stepper.step() for _ in range(5)]
        self.assertIn("No solution exists.", messages)


if __name__ == "__main__":
    unittest.main()
