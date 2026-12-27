import unittest

from game_logic import (
    WIN_LENGTHS_BY_SIZE,
    check_game_result,
    get_winning_lines,
)


class GameResultTests(unittest.TestCase):
    def test_all_rows_columns_and_diagonals_are_winning_lines(self):
        for line in get_winning_lines(3, 3):
            with self.subTest(line=line):
                board = [None] * 9
                for index in line:
                    board[index] = "X"

                result = check_game_result(board)

                self.assertEqual(result.winner, "X")
                self.assertEqual(result.winning_line, line)
                self.assertTrue(result.is_over)

    def test_horizontal_vertical_and_diagonal_wins_on_large_board(self):
        size = 6
        win_length = 4
        expected_lines = (
            (13, 14, 15, 16),
            (9, 15, 21, 27),
            (1, 8, 15, 22),
            (4, 9, 14, 19),
        )
        for line in expected_lines:
            with self.subTest(line=line):
                board = [None] * (size * size)
                for index in line:
                    board[index] = "O"

                result = check_game_result(board, size, win_length)

                self.assertEqual(result.winner, "O")
                self.assertEqual(result.winning_line, line)

    def test_each_board_size_accepts_only_its_supported_win_lengths(self):
        for size, win_lengths in WIN_LENGTHS_BY_SIZE.items():
            for win_length in win_lengths:
                board = [None] * (size * size)
                line = next(get_winning_lines(size, win_length))
                for index in line:
                    board[index] = "X"

                self.assertEqual(check_game_result(board, size, win_length).winner, "X")

    def test_shorter_than_required_run_does_not_win(self):
        board = [None] * 36
        board[12:16] = ["X"] * 4

        result = check_game_result(board, board_size=6, win_length=5)

        self.assertIsNone(result.winner)
        self.assertFalse(result.is_over)

    def test_full_board_without_a_line_is_a_draw(self):
        board = ["X", "O", "X", "X", "O", "O", "O", "X", "X"]

        result = check_game_result(board)

        self.assertIsNone(result.winner)
        self.assertTrue(result.is_draw)
        self.assertTrue(result.is_over)

    def test_full_four_by_four_board_without_a_line_is_a_draw(self):
        board = [
            "X", "O", "X", "O",
            "O", "X", "O", "X",
            "X", "O", "O", "X",
            "X", "O", "X", "O",
        ]

        result = check_game_result(board, board_size=4, win_length=4)

        self.assertIsNone(result.winner)
        self.assertTrue(result.is_draw)

    def test_open_board_is_not_over(self):
        result = check_game_result(["X", "O", None, None, "X", None, "O", None, None])

        self.assertIsNone(result.winner)
        self.assertFalse(result.is_draw)
        self.assertFalse(result.is_over)

    def test_board_must_have_correct_number_of_cells(self):
        with self.assertRaises(ValueError):
            check_game_result([None] * 8)

    def test_unsupported_size_and_win_length_are_rejected(self):
        with self.assertRaises(ValueError):
            check_game_result([None] * 16, board_size=4, win_length=3)
        with self.assertRaises(ValueError):
            check_game_result([None] * 49, board_size=7, win_length=4)


if __name__ == "__main__":
    unittest.main()
