"""Tests for Board."""

import unittest

from board import Board, Player


class BoardTest(unittest.TestCase):

    def test_drop_disc_and_get_cell(self) -> None:
        board = Board()
        board.drop_disc(3)
        self.assertEqual(board.get_cell(0, 3), Player.RED)
        self.assertIsNone(board.get_cell(1, 3))

    def test_alternating_players(self) -> None:
        board = Board()
        self.assertEqual(board.current_player, Player.RED)
        board.drop_disc(0)
        self.assertEqual(board.current_player, Player.YELLOW)
        board.drop_disc(0)
        self.assertEqual(board.current_player, Player.RED)

    def test_column_stacking(self) -> None:
        board = Board()
        board.drop_disc(2)
        board.drop_disc(2)
        board.drop_disc(2)
        self.assertEqual(board.get_cell(0, 2), Player.RED)
        self.assertEqual(board.get_cell(1, 2), Player.YELLOW)
        self.assertEqual(board.get_cell(2, 2), Player.RED)

    def test_full_column_raises(self) -> None:
        board = Board()
        for _ in range(Board.ROWS):
            board.drop_disc(0)
        with self.assertRaises(ValueError):
            board.drop_disc(0)

    def test_valid_moves_excludes_full(self) -> None:
        board = Board()
        for _ in range(Board.ROWS):
            board.drop_disc(0)
        moves = board.valid_moves()
        self.assertNotIn(0, moves)
        self.assertEqual(len(moves), Board.COLS - 1)

    def test_horizontal_win(self) -> None:
        board = Board()
        for col in [0, 0, 1, 1, 2, 2, 3]:
            board.drop_disc(col)
        self.assertEqual(board.check_winner(), Player.RED)

    def test_vertical_win(self) -> None:
        board = Board()
        for col in [0, 1, 0, 1, 0, 1, 0]:
            board.drop_disc(col)
        self.assertEqual(board.check_winner(), Player.RED)

    def test_diagonal_backslash_win(self) -> None:
        board = Board()
        board.drop_disc(0)
        board.drop_disc(1)
        board.drop_disc(1)
        board.drop_disc(2)
        board.drop_disc(2)
        board.drop_disc(3)
        board.drop_disc(2)
        board.drop_disc(3)
        board.drop_disc(3)
        board.drop_disc(6)
        board.drop_disc(3)
        self.assertEqual(board.check_winner(), Player.RED)

    def test_no_winner_yet(self) -> None:
        board = Board()
        board.drop_disc(0)
        board.drop_disc(1)
        self.assertIsNone(board.check_winner())

    def test_total_moves(self) -> None:
        board = Board()
        board.drop_disc(0)
        board.drop_disc(3)
        board.drop_disc(6)
        self.assertEqual(board.total_moves(), 3)

    def test_is_full(self) -> None:
        board = Board()
        self.assertFalse(board.is_full())

    def test_diagonal_slash_win(self) -> None:
        board = Board()
        for col in [3, 2, 2, 1, 1, 0, 1, 0, 0, 6, 0]:
            board.drop_disc(col)
        self.assertEqual(board.check_winner(), Player.RED)

    def test_undo_restores_state(self) -> None:
        board = Board()
        board.drop_disc(3)
        board.drop_disc(3)
        board.drop_disc(3)
        board.undo_move()
        self.assertEqual(board.column_height(3), 2)
        self.assertEqual(board.get_cell(0, 3), Player.RED)
        self.assertEqual(board.get_cell(1, 3), Player.YELLOW)
        self.assertIsNone(board.get_cell(2, 3))
        self.assertEqual(board.current_player, Player.RED)


if __name__ == "__main__":
    unittest.main()
