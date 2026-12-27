from datetime import datetime, timezone
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from database import (
    get_detailed_statistics,
    get_game_history,
    get_player_statistics,
    initialize_database,
    record_completed_game,
)


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = str(Path(self.temp_dir.name) / "stats.sqlite3")
        initialize_database(self.database_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_recording_is_idempotent_and_queries_are_grouped(self):
        game_args = (
            self.database_path,
            "game-123",
            "computer",
            "schwer",
            5,
            4,
            ["O'Connor", "Computer"],
            ["★", "●"],
            ["purple", "orange"],
            "O'Connor",
        )

        first_recording = record_completed_game(*game_args)
        self.assertIsNotNone(first_recording)
        self.assertIsNone(record_completed_game(*game_args))

        summary = get_player_statistics(self.database_path)
        winner = next(row for row in summary if row["player_name"] == "O'Connor")
        self.assertEqual((winner["games"], winner["wins"], winner["losses"]), (1, 1, 0))
        self.assertEqual(
            (winner["current_streak"], winner["longest_streak"]),
            (1, 1),
        )
        self.assertEqual(
            (winner["computer_current_streak"], winner["computer_longest_streak"]),
            (1, 1),
        )

        details = get_detailed_statistics(self.database_path)
        self.assertEqual(len(details), 1)
        winner_detail = next(row for row in details if row["player_name"] == "O'Connor")
        self.assertEqual(
            (
                winner_detail["opponent_name"],
                winner_detail["mode"],
                winner_detail["difficulty"],
                winner_detail["board_size"],
                winner_detail["win_length"],
            ),
            ("Computer", "computer", "schwer", 5, 4),
        )

    def test_loss_resets_current_streak_but_preserves_records_by_difficulty(self):
        games = (
            ("game-1", "leicht", "Alice"),
            ("game-2", "leicht", "Alice"),
            ("game-3", "schwer", "Alice"),
            ("game-4", "leicht", "Computer"),
        )
        for game_id, difficulty, winner in games:
            record_completed_game(
                self.database_path,
                game_id,
                "computer",
                difficulty,
                3,
                3,
                ["Alice", "Computer"],
                ["X", "O"],
                ["blue", "red"],
                winner,
            )

        alice = get_player_statistics(self.database_path)[0]
        self.assertEqual((alice["current_streak"], alice["longest_streak"]), (0, 3))
        self.assertEqual(
            (alice["computer_current_streak"], alice["computer_longest_streak"]),
            (0, 3),
        )

        details = get_detailed_statistics(self.database_path)
        easy = next(row for row in details if row["difficulty"] == "leicht")
        hard = next(row for row in details if row["difficulty"] == "schwer")
        self.assertEqual((easy["current_streak"], easy["longest_streak"]), (0, 2))
        self.assertEqual((hard["current_streak"], hard["longest_streak"]), (1, 1))

    def test_draw_ends_overall_winning_streak(self):
        for game_id, winner in (("win", "Maya"), ("draw", None)):
            record_completed_game(
                self.database_path,
                game_id,
                "players",
                None,
                3,
                3,
                ["Maya", "Noah"],
                ["X", "O"],
                ["blue", "red"],
                winner,
            )

        maya = next(
            row for row in get_player_statistics(self.database_path)
            if row["player_name"] == "Maya"
        )
        self.assertEqual((maya["current_streak"], maya["longest_streak"]), (0, 1))

    def test_game_history_is_newest_first_and_has_game_details(self):
        earlier = datetime(2026, 12, 27, 10, 0, 0, tzinfo=timezone.utc)
        later = datetime(2026, 12, 27, 10, 0, 0, 123456, tzinfo=timezone.utc)
        with patch("database.datetime") as mocked_datetime:
            mocked_datetime.now.side_effect = [earlier, later]
            record_completed_game(
                self.database_path,
                "z-earlier",
                "computer",
                "schwer",
                3,
                3,
                ["Zoe", "Computer"],
                ["X", "O"],
                ["blue", "red"],
                "Zoe",
            )
            record_completed_game(
                self.database_path,
                "a-later",
                "players",
                None,
                4,
                4,
                ["Zoe", "Maya"],
                ["X", "O"],
                ["blue", "red"],
                None,
            )

        history = get_game_history(self.database_path)
        self.assertEqual([row["game_id"] for row in history], ["a-later", "z-earlier"])
        self.assertEqual(history[0]["players"], "Maya · Zoe")
        self.assertEqual(history[0]["mode"], "players")
        self.assertIsNone(history[0]["winner_name"])
        self.assertEqual(history[1]["players"], "Zoe · Computer")
        self.assertEqual(history[1]["winner_name"], "Zoe")
        self.assertEqual(len(get_game_history(self.database_path, limit=1)), 1)
        with self.assertRaisesRegex(ValueError, "mindestens 1"):
            get_game_history(self.database_path, limit=0)

    def test_phase_seven_database_is_migrated_without_losing_stats(self):
        legacy_path = str(Path(self.temp_dir.name) / "legacy.sqlite3")
        connection = sqlite3.connect(legacy_path)
        try:
            connection.executescript(
                """
                CREATE TABLE games (
                    game_id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL,
                    difficulty TEXT,
                    board_size INTEGER NOT NULL,
                    win_length INTEGER NOT NULL,
                    winner_name TEXT,
                    completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE game_participants (
                    game_id TEXT NOT NULL REFERENCES games(game_id),
                    player_name TEXT NOT NULL,
                    opponent_name TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    color TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    PRIMARY KEY (game_id, player_name)
                );
                INSERT INTO games (game_id, mode, board_size, win_length, winner_name)
                VALUES ('legacy-game', 'players', 3, 3, 'Maya');
                INSERT INTO game_participants
                    (game_id, player_name, opponent_name, symbol, color, outcome)
                VALUES ('legacy-game', 'Maya', 'Noah', 'X', 'blue', 'win');
                """
            )
        finally:
            connection.close()

        initialize_database(legacy_path)
        initialize_database(legacy_path)
        maya = get_player_statistics(legacy_path)[0]

        self.assertEqual(
            (maya["player_name"], maya["wins"], maya["current_streak"]),
            ("Maya", 1, 1),
        )
        migrated_connection = sqlite3.connect(legacy_path)
        try:
            player_type = migrated_connection.execute(
                "SELECT player_type FROM game_participants WHERE game_id = ?",
                ("legacy-game",),
            ).fetchone()[0]
        finally:
            migrated_connection.close()
        self.assertEqual(player_type, "unknown")


if __name__ == "__main__":
    unittest.main()
