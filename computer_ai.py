"""Computergegner für das klassische 3x3-Tic-Tac-Toe."""

import random
from functools import lru_cache
from math import inf
from typing import Sequence

from game_logic import GameResult, Symbol, check_game_result, get_winning_lines

DIFFICULTY_LABELS = {
    "leicht": "Leicht",
    "mittel": "Mittel",
    "schwer": "Schwer",
    "experte": "Experte",
}

_COMPUTER_SYMBOL: Symbol = "O"
_HUMAN_SYMBOL: Symbol = "X"
_EXPERT_MOVE_ORDER = (4, 0, 2, 6, 8, 1, 3, 5, 7)
_LARGE_BOARD_WIN_SCORE = 100_000


def choose_move(
    board: Sequence[Symbol | None],
    difficulty: str,
    board_size: int = 3,
    win_length: int = 3,
) -> int:
    """Wählt einen freien Zug passend zum Schwierigkeitsgrad."""
    if difficulty not in DIFFICULTY_LABELS:
        raise ValueError(f"Unbekannter Schwierigkeitsgrad: {difficulty}")
    if check_game_result(board, board_size, win_length).is_over:
        raise ValueError("Der Computer kann in einem beendeten Spiel nicht ziehen.")

    available = [index for index, cell in enumerate(board) if cell is None]
    if difficulty == "leicht":
        return random.choice(available)
    if difficulty == "mittel":
        return _choose_medium_move(board, available, board_size, win_length)
    if board_size > 3:
        depth = 1 if difficulty == "schwer" else 2
        candidate_limit = 5 if difficulty == "schwer" else 6
        return _choose_large_board_move(
            board,
            available,
            board_size,
            win_length,
            depth,
            candidate_limit,
        )
    if difficulty == "schwer":
        return _choose_minimax_move(board, available)
    return _choose_expert_move(board, available)


def _choose_medium_move(
    board: Sequence[Symbol | None],
    available: list[int],
    board_size: int,
    win_length: int,
) -> int:
    """Gewinnt oder blockiert meistens, macht aber gelegentlich einen Fehler."""
    if random.random() < 0.25:
        return random.choice(available)

    for symbol in (_COMPUTER_SYMBOL, _HUMAN_SYMBOL):
        winning_move = _find_winning_move(board, symbol, board_size, win_length)
        if winning_move is not None:
            return winning_move
    return random.choice(available)


def _find_winning_move(
    board: Sequence[Symbol | None],
    symbol: Symbol,
    board_size: int,
    win_length: int,
) -> int | None:
    for index, cell in enumerate(board):
        if cell is not None:
            continue
        candidate = list(board)
        candidate[index] = symbol
        if check_game_result(candidate, board_size, win_length).winner == symbol:
            return index
    return None


def _choose_large_board_move(
    board: Sequence[Symbol | None],
    available: list[int],
    board_size: int,
    win_length: int,
    depth: int,
    candidate_limit: int,
) -> int:
    """Uses tactical checks and a bounded search on larger boards."""
    for symbol in (_COMPUTER_SYMBOL, _HUMAN_SYMBOL):
        tactical_move = _find_winning_move(board, symbol, board_size, win_length)
        if tactical_move is not None:
            return tactical_move

    best_move = available[0]
    best_score = -inf
    for index in _large_board_candidates(
        board, _COMPUTER_SYMBOL, board_size, win_length, candidate_limit
    ):
        candidate = list(board)
        candidate[index] = _COMPUTER_SYMBOL
        score = _large_board_search(
            tuple(candidate),
            _HUMAN_SYMBOL,
            depth,
            board_size,
            win_length,
            candidate_limit,
            -inf,
            inf,
        )
        if score > best_score:
            best_score = score
            best_move = index
    return best_move


def _large_board_search(
    board: tuple[Symbol | None, ...],
    current_symbol: Symbol,
    depth: int,
    board_size: int,
    win_length: int,
    candidate_limit: int,
    alpha: float,
    beta: float,
) -> float:
    result = check_game_result(board, board_size, win_length)
    if result.winner == _COMPUTER_SYMBOL:
        return _LARGE_BOARD_WIN_SCORE + depth
    if result.winner == _HUMAN_SYMBOL:
        return -_LARGE_BOARD_WIN_SCORE - depth
    if result.is_draw:
        return 0
    if depth == 0:
        return _evaluate_large_board(board, board_size, win_length)

    candidates = _large_board_candidates(
        board, current_symbol, board_size, win_length, candidate_limit
    )
    if current_symbol == _COMPUTER_SYMBOL:
        best_score = -inf
        for index in candidates:
            next_board = list(board)
            next_board[index] = current_symbol
            best_score = max(
                best_score,
                _large_board_search(
                    tuple(next_board),
                    _HUMAN_SYMBOL,
                    depth - 1,
                    board_size,
                    win_length,
                    candidate_limit,
                    alpha,
                    beta,
                ),
            )
            alpha = max(alpha, best_score)
            if alpha >= beta:
                break
        return best_score

    best_score = inf
    for index in candidates:
        next_board = list(board)
        next_board[index] = current_symbol
        best_score = min(
            best_score,
            _large_board_search(
                tuple(next_board),
                _COMPUTER_SYMBOL,
                depth - 1,
                board_size,
                win_length,
                candidate_limit,
                alpha,
                beta,
            ),
        )
        beta = min(beta, best_score)
        if alpha >= beta:
            break
    return best_score


def _large_board_candidates(
    board: Sequence[Symbol | None],
    symbol: Symbol,
    board_size: int,
    win_length: int,
    limit: int,
) -> list[int]:
    occupied = [
        (index // board_size, index % board_size)
        for index, cell in enumerate(board)
        if cell is not None
    ]
    if not occupied:
        return [(board_size // 2) * board_size + board_size // 2]

    nearby: set[int] = set()
    radius = min(win_length, 2)
    for row, column in occupied:
        for row_offset in range(-radius, radius + 1):
            for column_offset in range(-radius, radius + 1):
                next_row = row + row_offset
                next_column = column + column_offset
                if 0 <= next_row < board_size and 0 <= next_column < board_size:
                    index = next_row * board_size + next_column
                    if board[index] is None:
                        nearby.add(index)

    candidates = nearby or {
        index for index, cell in enumerate(board) if cell is None
    }
    scored_candidates = []
    for index in candidates:
        candidate = list(board)
        candidate[index] = symbol
        scored_candidates.append(
            (_evaluate_large_board(candidate, board_size, win_length), index)
        )

    return [
        index
        for _, index in sorted(
            scored_candidates,
            reverse=symbol == _COMPUTER_SYMBOL,
        )[:limit]
    ]


def _evaluate_large_board(
    board: Sequence[Symbol | None], board_size: int, win_length: int
) -> int:
    score = 0
    for line in get_winning_lines(board_size, win_length):
        computer_count = sum(board[index] == _COMPUTER_SYMBOL for index in line)
        human_count = sum(board[index] == _HUMAN_SYMBOL for index in line)
        if computer_count and human_count:
            continue
        if computer_count:
            score += 4**computer_count
        elif human_count:
            score -= 4**human_count
    return score


def _choose_minimax_move(board: Sequence[Symbol | None], available: list[int]) -> int:
    best_move = available[0]
    best_score = -inf
    for index in available:
        candidate = list(board)
        candidate[index] = _COMPUTER_SYMBOL
        score = _minimax_score(tuple(candidate), _HUMAN_SYMBOL)
        if score > best_score:
            best_score = score
            best_move = index
    return best_move


@lru_cache(maxsize=None)
def _minimax_score(board: tuple[Symbol | None, ...], current_symbol: Symbol) -> int:
    result: GameResult = check_game_result(board)
    moves_played = sum(cell is not None for cell in board)
    if result.winner == _COMPUTER_SYMBOL:
        return 10 - moves_played
    if result.winner == _HUMAN_SYMBOL:
        return moves_played - 10
    if result.is_draw:
        return 0

    scores = []
    for index, cell in enumerate(board):
        if cell is None:
            candidate = list(board)
            candidate[index] = current_symbol
            next_symbol: Symbol = (
                _HUMAN_SYMBOL if current_symbol == _COMPUTER_SYMBOL else _COMPUTER_SYMBOL
            )
            scores.append(_minimax_score(tuple(candidate), next_symbol))

    return max(scores) if current_symbol == _COMPUTER_SYMBOL else min(scores)


def _choose_expert_move(board: Sequence[Symbol | None], available: list[int]) -> int:
    best_move = available[0]
    best_score = -inf
    for index in _ordered_moves(board):
        if index not in available:
            continue
        candidate = list(board)
        candidate[index] = _COMPUTER_SYMBOL
        score = _minimax_alpha_beta(
            tuple(candidate),
            _HUMAN_SYMBOL,
            depth=1,
            alpha=-inf,
            beta=inf,
        )
        if score > best_score:
            best_score = score
            best_move = index
    return best_move


def _ordered_moves(board: Sequence[Symbol | None]) -> list[int]:
    return [index for index in _EXPERT_MOVE_ORDER if board[index] is None]


def _minimax_alpha_beta(
    board: tuple[Symbol | None, ...],
    current_symbol: Symbol,
    depth: int,
    alpha: float,
    beta: float,
) -> float:
    result = check_game_result(board)
    if result.winner == _COMPUTER_SYMBOL:
        return 10 - depth
    if result.winner == _HUMAN_SYMBOL:
        return depth - 10
    if result.is_draw:
        return 0

    if current_symbol == _COMPUTER_SYMBOL:
        best_score = -inf
        for index in _ordered_moves(board):
            candidate = list(board)
            candidate[index] = current_symbol
            best_score = max(
                best_score,
                _minimax_alpha_beta(
                    tuple(candidate),
                    _HUMAN_SYMBOL,
                    depth + 1,
                    alpha,
                    beta,
                ),
            )
            alpha = max(alpha, best_score)
            if beta <= alpha:
                break
        return best_score

    best_score = inf
    for index in _ordered_moves(board):
        candidate = list(board)
        candidate[index] = current_symbol
        best_score = min(
            best_score,
            _minimax_alpha_beta(
                tuple(candidate),
                _COMPUTER_SYMBOL,
                depth + 1,
                alpha,
                beta,
            ),
        )
        beta = min(beta, best_score)
        if beta <= alpha:
            break
    return best_score
