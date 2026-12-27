"""Spiellogik für die unterstützten Tic-Tac-Toe-Spielfeldgrößen."""

from dataclasses import dataclass
from typing import Iterator, Sequence

Symbol = str
Board = Sequence[Symbol | None]

WIN_LENGTHS_BY_SIZE = {
    3: (3,),
    4: (4,),
    5: (4, 5),
    6: (4, 5, 6),
}


@dataclass(frozen=True)
class GameResult:
    """Ergebnis der Auswertung eines Spielstands."""

    winner: Symbol | None = None
    winning_line: tuple[int, ...] | None = None
    is_draw: bool = False

    @property
    def is_over(self) -> bool:
        """Gibt an, ob ein Sieg oder ein Unentschieden erreicht wurde."""
        return self.winner is not None or self.is_draw


def get_winning_lines(board_size: int, win_length: int) -> Iterator[tuple[int, ...]]:
    """Liefert alle waagerechten, senkrechten und diagonalen Gewinnlinien."""
    for row in range(board_size):
        for column in range(board_size):
            for row_step, column_step in ((0, 1), (1, 0), (1, 1), (1, -1)):
                end_row = row + (win_length - 1) * row_step
                end_column = column + (win_length - 1) * column_step
                if not (0 <= end_row < board_size and 0 <= end_column < board_size):
                    continue
                yield tuple(
                    (row + offset * row_step) * board_size
                    + column
                    + offset * column_step
                    for offset in range(win_length)
                )


def check_game_result(
    board: Board, board_size: int = 3, win_length: int = 3
) -> GameResult:
    """Findet eine Gewinnreihe oder erkennt ein volles Spielfeld."""
    valid_lengths = WIN_LENGTHS_BY_SIZE.get(board_size)
    if valid_lengths is None or win_length not in valid_lengths:
        raise ValueError("Diese Kombination aus Spielfeld und Gewinnlänge wird nicht unterstützt.")
    if len(board) != board_size * board_size:
        raise ValueError(f"Das {board_size}x{board_size}-Spielfeld hat eine falsche Feldanzahl.")

    for line in get_winning_lines(board_size, win_length):
        symbol = board[line[0]]
        if symbol is not None and all(board[index] == symbol for index in line[1:]):
            return GameResult(winner=symbol, winning_line=line)

    return GameResult(is_draw=all(symbol is not None for symbol in board))
