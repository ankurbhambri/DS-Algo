"""Tests for Solver."""

import time
import unittest
from typing import Optional

from board import Board, Player
from solver import Solver
from positions import (
    get_one_move_win,
    get_block_opponent,
    get_forced_win,
    get_phase3_positions,
)


PHASE3_TIME_LIMIT_S = 2.0


class SolverTest(unittest.TestCase):

    def _play_move(self, board: Board, col: int) -> Optional[Player]:
        board.drop_disc(col)
        return board.check_winner()

    def test_returns_a_valid_opening_move(self) -> None:
        board = Board()
        move = Solver(board).find_best_move()
        self.assertIsNotNone(move)
        self.assertIn(move, board.valid_moves())

    def test_immediate_win(self) -> None:
        board, _ = get_one_move_win()
        move = Solver(board).find_best_move()
        assert isinstance(move, int), f"expected an integer move, got {move!r}"
        winner = self._play_move(board, move)
        self.assertEqual(winner, Player.RED)

    def test_block_opponent(self) -> None:
        board, expected_col = get_block_opponent()
        move = Solver(board).find_best_move()
        self.assertEqual(move, expected_col, f"expected column {expected_col}, got {move}")

    def test_forced_win(self) -> None:
        board, expected_col = get_forced_win()
        move = Solver(board).find_best_move()
        self.assertEqual(move, expected_col, f"expected column {expected_col}, got {move}")

    def test_forced_win_depth_3(self) -> None:
        _, board, winning_cols = get_phase3_positions()[0]
        start = time.time()
        move = Solver(board).find_best_move()
        elapsed = time.time() - start
        self.assertIn(move, winning_cols, f"got {move}, expected one of {winning_cols}")
        self.assertLess(elapsed, PHASE3_TIME_LIMIT_S, f"took {elapsed:.2f}s, need under {PHASE3_TIME_LIMIT_S:.2f}s")

    def test_forced_win_depth_5(self) -> None:
        _, board, winning_cols = get_phase3_positions()[1]
        start = time.time()
        move = Solver(board).find_best_move()
        elapsed = time.time() - start
        self.assertIn(move, winning_cols, f"got {move}, expected one of {winning_cols}")
        self.assertLess(elapsed, PHASE3_TIME_LIMIT_S, f"took {elapsed:.2f}s, need under {PHASE3_TIME_LIMIT_S:.2f}s")

    def test_forced_win_depth_7(self) -> None:
        _, board, winning_cols = get_phase3_positions()[2]
        start = time.time()
        move = Solver(board).find_best_move()
        elapsed = time.time() - start
        self.assertIn(move, winning_cols, f"got {move}, expected one of {winning_cols}")
        self.assertLess(elapsed, PHASE3_TIME_LIMIT_S, f"took {elapsed:.2f}s, need under {PHASE3_TIME_LIMIT_S:.2f}s")

    def test_forced_win_depth_9(self) -> None:
        _, board, winning_cols = get_phase3_positions()[3]
        start = time.time()
        move = Solver(board).find_best_move()
        elapsed = time.time() - start
        self.assertIn(move, winning_cols, f"got {move}, expected one of {winning_cols}")
        self.assertLess(elapsed, PHASE3_TIME_LIMIT_S, f"took {elapsed:.2f}s, need under {PHASE3_TIME_LIMIT_S:.2f}s")


if __name__ == "__main__":
    unittest.main()
