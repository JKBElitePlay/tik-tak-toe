import unittest
from unittest.mock import patch
from typing import Literal

from computer_ai import choose_move
from game_logic import check_game_result


class ComputerAITests(unittest.TestCase):
    def test_easy_computer_chooses_an_empty_square(self):
        board = ["X", None, "O", None, None, None, None, None, None]

        move = choose_move(board, "leicht")

        self.assertIsNone(board[move])

    def test_medium_computer_takes_a_winning_move(self):
        board = ["O", "O", None, "X", "X", None, None, None, None]
        with patch("computer_ai.random.random", return_value=0.99):
            move = choose_move(board, "mittel")

        self.assertEqual(move, 2)

    def test_medium_computer_blocks_a_human_win(self):
        board = ["X", "X", None, None, "O", None, None, None, None]
        with patch("computer_ai.random.random", return_value=0.99):
            move = choose_move(board, "mittel")

        self.assertEqual(move, 2)

    def test_expert_computer_takes_a_winning_move(self):
        board = ["O", "O", None, "X", "X", None, None, None, None]

        self.assertEqual(choose_move(board, "experte"), 2)

    def test_strong_computers_never_lose_against_any_human_reply(self):
        for difficulty in ("schwer", "experte"):
            with self.subTest(difficulty=difficulty):
                self.assertTrue(self._human_cannot_force_a_win([None] * 9, True, difficulty))

    def test_unknown_difficulty_is_rejected(self):
        with self.assertRaises(ValueError):
            choose_move([None] * 9, "unbekannt")

    def test_strong_computers_block_large_board_wins(self):
        board = [None] * 25
        board[0:3] = ["X"] * 3
        board[6] = "O"

        for difficulty in ("mittel", "schwer", "experte"):
            with self.subTest(difficulty=difficulty):
                if difficulty == "mittel":
                    with patch("computer_ai.random.random", return_value=0.99):
                        move = choose_move(board, difficulty, 5, 4)
                else:
                    move = choose_move(board, difficulty, 5, 4)
                self.assertEqual(move, 3)

    def test_expert_chooses_a_legal_move_on_six_by_six_board(self):
        board = [None] * 36

        move = choose_move(board, "experte", 6, 4)

        self.assertIn(move, range(36))
        self.assertIsNone(board[move])

    def _human_cannot_force_a_win(
        self,
        board: list[Literal["X", "O"] | None],
        human_turn: bool,
        difficulty: str,
    ) -> bool:
        result = check_game_result(board)
        if result.is_over:
            return result.winner != "X"

        if human_turn:
            for index, cell in enumerate(board):
                if cell is None:
                    next_board = list(board)
                    next_board[index] = "X"
                    if not self._human_cannot_force_a_win(
                        next_board, False, difficulty
                    ):
                        return False
            return True

        next_board = list(board)
        next_board[choose_move(board, difficulty)] = "O"
        return self._human_cannot_force_a_win(next_board, True, difficulty)


if __name__ == "__main__":
    unittest.main()
