"""Runs your Solver. It's useful to see how Solver is called."""

from board import Board
from solver import Solver
from positions import get_one_move_win


def banner(legend: str) -> None:
    border = "#" * (len(legend) + 8)
    print(border)
    print(f"#   {legend}   #")
    print(border)


def main() -> None:
    banner("BEGIN CODE OUTPUT")

    board, expected_col = get_one_move_win()
    print(f"  Current player: {board.current_player.value}")
    print(f"  Expected winning column: {expected_col}")
    print()
    print(board.display())
    print()

    solver = Solver(board)
    best_move = solver.find_best_move()
    print(f"  Solver chose column: {best_move}")

    if best_move is not None:
        board.drop_disc(best_move)
        winner = board.check_winner()
        print(f"  Winner after move: {winner.value if winner else 'None'}")
        print()
        print(board.display())

    banner("END CODE OUTPUT")


if __name__ == "__main__":
    main()
