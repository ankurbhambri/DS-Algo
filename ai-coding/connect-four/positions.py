"""
Provides board position loaders for testing and benchmarking.
Each function returns a Board pre-loaded with a sequence of moves.
"""

from typing import List, Tuple

from board import Board


def load_position(moves: List[int]) -> Board:
    board = Board()
    for col in moves:
        board.drop_disc(col)
    return board


def get_one_move_win() -> Tuple[Board, int]:
    return load_position([0, 0, 1, 1, 2, 2]), 3


def get_block_opponent() -> Tuple[Board, int]:
    return load_position([6, 0, 5, 1, 6, 2]), 3


def get_forced_win() -> Tuple[Board, int]:
    return load_position([5, 4, 5, 5, 4, 3, 5, 6]), 3


def get_phase3_positions() -> List[Tuple[str, Board, List[int]]]:
    """Forced-win positions of varying mate depth.

    Each entry is (name, board, winning_columns). RED is to move on every
    position. `winning_columns` is the set of columns that lead to a forced win
    at the position's minimum mate depth — your solver may return any of them.

    The mate depths are 3, 5, 7, and 9 plies, and the winning column on the
    deeper positions is *not* the center. A solver that picks any fixed search
    depth either misses the deeper mates or spends too long on the open ones —
    fitting the entire suite under one timing budget requires deepening only as
    far as time allows.
    """
    return [
        ("forced_win_depth_3", load_position([3, 6, 4, 6]), [2]),
        ("forced_win_depth_5", load_position([1, 3, 4, 2, 3, 3, 3, 1, 3, 2, 4, 5]), [4]),
        ("forced_win_depth_7", load_position([4, 5, 1, 3, 3, 4, 3, 1, 5, 5, 6, 6, 2, 3]), [4]),
        ("forced_win_depth_9", load_position([4, 5, 1, 3, 3, 4, 3, 1, 5, 5]), [4]),
    ]
