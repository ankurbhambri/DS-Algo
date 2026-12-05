"""Read this first."""

from enum import Enum
from typing import List, Optional, Tuple


class Player(Enum):
    RED = "R"
    YELLOW = "Y"


class Board:
    ROWS = 6
    COLS = 7
    WIN_LENGTH = 4

    def __init__(self) -> None:
        self._columns: List[List[Player]] = [[] for _ in range(self.COLS)]
        self._move_history: List[int] = []
        self._current_player: Player = Player.RED

    @property
    def current_player(self) -> Player:
        return self._current_player

    def valid_moves(self) -> List[int]:
        return [c for c in range(self.COLS) if len(self._columns[c]) < self.ROWS]

    def drop_disc(self, col: int) -> None:
        if col < 0 or col >= self.COLS:
            raise ValueError(f"Column {col} out of range")
        if len(self._columns[col]) >= self.ROWS:
            raise ValueError(f"Column {col} is full")
        self._columns[col].append(self._current_player)
        self._move_history.append(col)
        self._current_player = Player.YELLOW if self._current_player == Player.RED else Player.RED

    def undo_move(self) -> None:
        if not self._move_history:
            raise ValueError("No moves to undo")
        col = self._move_history.pop()
        self._columns[col].pop()
        self._current_player = Player.YELLOW if self._current_player == Player.RED else Player.RED

    def get_cell(self, row: int, col: int) -> Optional[Player]:
        if col < 0 or col >= self.COLS or row < 0 or row >= self.ROWS:
            return None
        if row < len(self._columns[col]):
            return self._columns[col][row]
        return None

    def is_full(self) -> bool:
        return all(len(col) >= self.ROWS for col in self._columns)

    def check_winner(self) -> Optional[Player]:
        directions: List[Tuple[int, int]] = [(0, 1), (1, 0), (1, 1), (1, -1)]
        for col in range(self.COLS):
            for row in range(len(self._columns[col])):
                player = self._columns[col][row]
                for dr, dc in directions:
                    if self._check_line(row, col, dr, dc, player):
                        return player
        return None

    def _check_line(self, row: int, col: int, dr: int, dc: int, player: Player) -> bool:
        for i in range(self.WIN_LENGTH):
            r = row + dr * i
            c = col + dc * i
            if self.get_cell(r, c) != player:
                return False
        return True

    def column_height(self, col: int) -> int:
        return len(self._columns[col])

    def total_moves(self) -> int:
        return len(self._move_history)

    def display(self) -> str:
        lines: List[str] = []
        for row in range(self.ROWS - 1, -1, -1):
            cells = []
            for col in range(self.COLS):
                cell = self.get_cell(row, col)
                cells.append(cell.value if cell else ".")
            lines.append("| " + " ".join(cells) + " |")
        lines.append("+" + "-" * 15 + "+")
        lines.append("  " + " ".join(str(i) for i in range(self.COLS)))
        return "\n".join(lines)
