import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import _runtime_settings, app
from database import (
    get_player_statistics,
    initialize_database,
    record_completed_game,
)


class RuntimeConfigurationTests(unittest.TestCase):
    def test_production_uses_secure_cookie_and_custom_database_path(self):
        with patch.dict(
            os.environ,
            {
                "APP_ENV": "production",
                "SECRET_KEY": "test-production-secret-that-is-long-enough-1234567890",
                "DATABASE_PATH": "data/tictactoe.sqlite3",
                "FLASK_DEBUG": "0",
            },
            clear=True,
        ):
            settings = _runtime_settings("instance")

        self.assertEqual(
            settings["SECRET_KEY"],
            "test-production-secret-that-is-long-enough-1234567890",
        )
        self.assertEqual(settings["DATABASE"], "data/tictactoe.sqlite3")
        self.assertTrue(settings["SESSION_COOKIE_SECURE"])
        self.assertTrue(settings["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(settings["SESSION_COOKIE_SAMESITE"], "Lax")
        self.assertFalse(settings["DEBUG"])

    def test_production_requires_a_secret_key(self):
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "SECRET_KEY"):
                _runtime_settings("instance")

    def test_production_rejects_a_short_secret_key(self):
        with patch.dict(
            os.environ,
            {"APP_ENV": "production", "SECRET_KEY": "too-short"},
            clear=True,
        ):
            with self.assertRaisesRegex(RuntimeError, "32 Zeichen"):
                _runtime_settings("instance")

    def test_production_rejects_debug_mode(self):
        with patch.dict(
            os.environ,
            {
                "APP_ENV": "production",
                "SECRET_KEY": "test-production-secret-that-is-long-enough-1234567890",
                "FLASK_DEBUG": "1",
            },
            clear=True,
        ):
            with self.assertRaisesRegex(RuntimeError, "Debugmodus"):
                _runtime_settings("instance")

    def test_development_generates_a_key_and_only_enables_requested_debug(self):
        with patch.dict(
            os.environ,
            {"APP_ENV": "development", "FLASK_DEBUG": "true"},
            clear=True,
        ):
            settings = _runtime_settings("instance")

        self.assertTrue(settings["SECRET_KEY"])
        self.assertTrue(settings["DEBUG"])
        self.assertFalse(settings["SESSION_COOKIE_SECURE"])

    def test_empty_database_path_is_rejected(self):
        with patch.dict(
            os.environ,
            {"APP_ENV": "development", "DATABASE_PATH": "  "},
            clear=True,
        ):
            with self.assertRaisesRegex(ValueError, "DATABASE_PATH"):
                _runtime_settings("instance")


class TwoPlayerGameTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        app.config["DATABASE"] = str(Path(self.temp_dir.name) / "stats.sqlite3")
        initialize_database(app.config["DATABASE"])
        app.config["TESTING"] = True
        self.client = app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def start_game(self):
        return self.client.post("/start", follow_redirects=True)

    def test_homepage_can_start_a_new_game(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Zu zweit spielen", response.data)
        self.assertNotIn(b"Phase", response.data)
        self.assertIn(b'id="game-mode"', response.data)
        self.assertIn(b'data-mode-panel="computer"', response.data)
        self.assertIn(b'data-mode-panel="players"', response.data)
        self.assertIn(b'id="display-theme"', response.data)
        self.assertIn(b'id="animations-enabled"', response.data)
        self.assertIn(b'<option value="dark" selected>Dunkel</option>', response.data)

        game_response = self.start_game()
        self.assertEqual(game_response.status_code, 200)
        self.assertIn(b"Spieler 1 ist am Zug", game_response.data)
        self.assertEqual(game_response.data.count(b'data-index="'), 9)

    def test_restart_starts_fresh_game_with_the_same_players_and_settings(self):
        self.client.post(
            "/start",
            data={
                "player1_name": "Maya",
                "player2_name": "Max",
                "player1_symbol": "★",
                "player2_symbol": "●",
                "player1_color": "purple",
                "player2_color": "yellow",
                "board_size": "5",
                "win_length": "4",
            },
        )
        self.client.post("/move/0")

        with self.client.session_transaction() as browser_session:
            previous_game = browser_session["game"]

        response = self.client.post("/restart", follow_redirects=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Spiel neu starten", response.data)
        with self.client.session_transaction() as browser_session:
            restarted_game = browser_session["game"]
        self.assertNotEqual(restarted_game["game_id"], previous_game["game_id"])
        self.assertEqual(restarted_game["board"], [None] * 25)
        self.assertEqual(restarted_game["players"], ["Maya", "Max"])
        self.assertEqual(restarted_game["symbols"], ["★", "●"])
        self.assertEqual(restarted_game["colors"], ["purple", "yellow"])
        self.assertEqual(restarted_game["mode"], "players")
        self.assertEqual(restarted_game["board_size"], 5)
        self.assertEqual(restarted_game["win_length"], 4)

    def test_restart_preserves_computer_game_difficulty(self):
        self.client.post(
            "/start/computer",
            data={
                "difficulty": "experte",
                "player1_name": "Maya",
                "player2_name": "Bot",
                "board_size": "4",
                "win_length": "4",
            },
        )
        self.client.post("/move/0")

        with self.client.session_transaction() as browser_session:
            previous_game = browser_session["game"]

        self.client.post("/restart")

        with self.client.session_transaction() as browser_session:
            restarted_game = browser_session["game"]
        self.assertNotEqual(restarted_game["game_id"], previous_game["game_id"])
        self.assertEqual(restarted_game["board"], [None] * 16)
        self.assertEqual(restarted_game["players"], ["Maya", "Bot"])
        self.assertEqual(restarted_game["mode"], "computer")
        self.assertEqual(restarted_game["difficulty"], "experte")
        self.assertEqual(restarted_game["board_size"], 4)
        self.assertEqual(restarted_game["win_length"], 4)

    def test_valid_move_places_symbol_and_changes_turn(self):
        self.start_game()

        response = self.client.post("/move/0", follow_redirects=True)

        self.assertIn(b'data-symbol="X"', response.data)
        self.assertIn(b'class="cell occupied is-latest"', response.data)
        self.assertIn(b'id="display-theme"', response.data)
        self.assertIn(b"Spieler 2 ist am Zug", response.data)

    def test_occupied_square_does_not_change_board_or_turn(self):
        self.start_game()
        self.client.post("/move/0")

        response = self.client.post("/move/0", follow_redirects=True)

        self.assertIn(b"Dieses Feld ist bereits belegt.", response.data)
        self.assertIn(b"Spieler 2 ist am Zug", response.data)
        self.assertEqual(response.data.count(b'data-symbol="X"'), 1)

    def test_out_of_range_move_is_rejected(self):
        self.start_game()

        response = self.client.post("/move/9", follow_redirects=True)

        self.assertIn(b"Dieses Feld gibt es nicht.", response.data)
        self.assertNotIn(b'data-symbol="X"', response.data)

    def test_winner_is_announced_and_highlighted(self):
        self.start_game()
        for index in (0, 3, 1, 4, 2):
            response = self.client.post(f"/move/{index}", follow_redirects=True)

        self.assertIn(b"Spieler 1 hat gewonnen!", response.data)
        self.assertEqual(response.data.count(b'data-winning="true"'), 3)
        self.assertIn(b'data-completed-game-id="', response.data)
        self.assertEqual(response.data.count(b"disabled"), 9)

    def test_move_after_winning_game_is_rejected(self):
        self.start_game()
        for index in (0, 3, 1, 4, 2):
            self.client.post(f"/move/{index}")

        response = self.client.post("/move/5", follow_redirects=True)

        self.assertIn(b"Das Spiel ist bereits beendet.", response.data)
        self.assertIn(b"Spieler 1 hat gewonnen!", response.data)
        self.assertEqual(response.data.count(b'data-symbol="X"'), 3)
        self.assertEqual(response.data.count(b'data-symbol="O"'), 2)

    def test_player_two_can_win(self):
        self.start_game()
        for index in (0, 3, 1, 4, 8, 5):
            response = self.client.post(f"/move/{index}", follow_redirects=True)

        self.assertIn(b"Spieler 2 hat gewonnen!", response.data)
        self.assertEqual(response.data.count(b'data-winning="true"'), 3)

    def test_full_board_without_winner_is_a_draw(self):
        self.start_game()
        for index in (0, 1, 2, 4, 3, 5, 7, 6, 8):
            response = self.client.post(f"/move/{index}", follow_redirects=True)

        self.assertIn(b"Unentschieden", response.data)
        self.assertEqual(response.data.count(b"disabled"), 9)
        statistics = get_player_statistics(app.config["DATABASE"])
        self.assertEqual({row["draws"] for row in statistics}, {1})

    def test_computer_game_shows_difficulty_and_responds(self):
        response = self.client.post(
            "/start/computer",
            data={"difficulty": "schwer"},
            follow_redirects=True,
        )

        self.assertIn(b"Schwierigkeit: Schwer", response.data)
        self.assertIn(b"Computer", response.data)
        response = self.client.post("/move/0", follow_redirects=True)
        self.assertEqual(response.data.count(b'data-symbol="X"'), 1)
        self.assertEqual(response.data.count(b'data-symbol="O"'), 1)
        self.assertIn(b"Spieler 1 ist am Zug", response.data)

    def test_computer_turn_cannot_be_submitted_as_a_human_move(self):
        self.client.post("/start/computer", data={"difficulty": "leicht"})
        with self.client.session_transaction() as browser_session:
            game = browser_session["game"]
            game["board"][0] = "X"
            game["turn"] = 1
            browser_session["game"] = game

        response = self.client.post("/move/1", follow_redirects=True)

        self.assertIn(b"Der Computer ist am Zug.", response.data)
        with self.client.session_transaction() as browser_session:
            self.assertIsNone(browser_session["game"]["board"][1])

    def test_computer_takes_its_winning_move(self):
        self.client.post("/start/computer", data={"difficulty": "schwer"})
        with self.client.session_transaction() as browser_session:
            game = browser_session["game"]
            game["board"] = ["O", "O", None, "X", None, "X", None, None, None]
            browser_session["game"] = game

        response = self.client.post("/move/8", follow_redirects=True)

        self.assertIn(b"Computer hat gewonnen!", response.data)

    def test_invalid_computer_difficulty_is_rejected(self):
        response = self.client.post(
            "/start/computer",
            data={"difficulty": "unbekannt"},
            follow_redirects=True,
        )

        self.assertIn(b"Bitte w\xc3\xa4hle einen g\xc3\xbcltigen Schwierigkeitsgrad.", response.data)

    def test_five_by_five_game_can_win_with_four_in_a_row(self):
        response = self.client.post(
            "/start",
            data={"board_size": "5", "win_length": "4"},
            follow_redirects=True,
        )
        self.assertIn(b"5 mal 5 Tic-Tac-Toe-Spielfeld", response.data)
        self.assertEqual(response.data.count(b'data-index="'), 25)

        for index in (0, 5, 1, 6, 2, 7, 3):
            response = self.client.post(f"/move/{index}", follow_redirects=True)

        self.assertIn(b"Spieler 1 hat gewonnen!", response.data)
        self.assertEqual(response.data.count(b'data-winning="true"'), 4)

    def test_invalid_board_and_win_length_combination_is_rejected(self):
        response = self.client.post(
            "/start",
            data={"board_size": "4", "win_length": "3"},
            follow_redirects=True,
        )

        self.assertIn(
            b"Bitte w\xc3\xa4hle eine g\xc3\xbcltige Spielfeldgr\xc3\xb6\xc3\x9fe und Gewinnl\xc3\xa4nge.",
            response.data,
        )

    def test_computer_can_play_on_six_by_six_board(self):
        response = self.client.post(
            "/start/computer",
            data={
                "difficulty": "experte",
                "board_size": "6",
                "win_length": "4",
            },
            follow_redirects=True,
        )

        self.assertIn(b"6 mal 6 Tic-Tac-Toe-Spielfeld", response.data)
        self.assertEqual(response.data.count(b'data-index="'), 36)
        response = self.client.post("/move/0", follow_redirects=True)
        self.assertEqual(response.data.count(b'data-symbol="X"'), 1)
        self.assertEqual(response.data.count(b'data-symbol="O"'), 1)

    def test_custom_names_symbols_and_colors_are_used(self):
        response = self.client.post(
            "/start",
            data={
                "player1_name": "Maya",
                "player2_name": "Max",
                "player1_symbol": "★",
                "player2_symbol": "●",
                "player1_color": "purple",
                "player2_color": "yellow",
            },
            follow_redirects=True,
        )

        self.assertIn("Maya".encode(), response.data)
        self.assertIn("Max".encode(), response.data)
        self.assertIn("★".encode(), response.data)
        self.assertIn("●".encode(), response.data)
        self.assertIn("Spielt mit ★".encode(), response.data)
        self.assertIn(b"#c084fc", response.data)
        self.assertIn(b"#facc15", response.data)

        for index in (0, 3, 1, 4, 2):
            response = self.client.post(f"/move/{index}", follow_redirects=True)
        self.assertIn(b"Maya hat gewonnen!", response.data)

    def test_duplicate_names_are_disambiguated(self):
        response = self.client.post(
            "/start",
            data={"player1_name": "Alex", "player2_name": "alex"},
            follow_redirects=True,
        )

        self.assertIn(b"alex (2)", response.data)
        self.assertIn(b"Der doppelte Name wurde zu", response.data)

    def test_empty_name_and_duplicate_symbols_are_rejected(self):
        response = self.client.post(
            "/start",
            data={"player1_name": "", "player2_name": "Max"},
            follow_redirects=True,
        )
        self.assertIn(b"Pr\xc3\xbcfe die Namen", response.data)

        response = self.client.post(
            "/start",
            data={
                "player1_name": "Maya",
                "player2_name": "Max",
                "player1_symbol": "★",
                "player2_symbol": "★",
            },
            follow_redirects=True,
        )
        self.assertIn(b"unterschiedlichen Symbole", response.data)

    def test_computer_uses_custom_symbols(self):
        response = self.client.post(
            "/start/computer",
            data={
                "difficulty": "leicht",
                "player1_name": "Maya",
                "player2_name": "Bot",
                "player1_symbol": "★",
                "player2_symbol": "●",
            },
            follow_redirects=True,
        )
        self.assertIn("★".encode(), response.data)
        self.assertIn("●".encode(), response.data)

        response = self.client.post("/move/0", follow_redirects=True)

        self.assertIn('data-symbol="★"'.encode(), response.data)
        self.assertIn('data-symbol="●"'.encode(), response.data)
        self.assertIn(b"Maya ist am Zug", response.data)

    def test_completed_game_is_persisted_once_and_shown_in_statistics(self):
        self.client.post(
            "/start",
            data={"player1_name": "Tina", "player2_name": "Ben"},
        )
        for index in (0, 3, 1, 4, 2):
            response = self.client.post(f"/move/{index}", follow_redirects=True)
        self.assertIn(b"Tina hat gewonnen!", response.data)

        statistics = get_player_statistics(app.config["DATABASE"])
        tina = next(row for row in statistics if row["player_name"] == "Tina")
        ben = next(row for row in statistics if row["player_name"] == "Ben")
        self.assertEqual((tina["games"], tina["wins"], tina["win_rate"]), (1, 1, 100.0))
        self.assertEqual((ben["games"], ben["losses"]), (1, 1))

        self.client.post("/move/5")
        self.assertEqual(len(get_player_statistics(app.config["DATABASE"])), 2)
        page = self.client.get("/statistics")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'id="animations-enabled"', page.data)
        self.assertIn(b"Tina", page.data)
        self.assertIn(b"Aufschl\xc3\xbcsselung nach Gegner und Spiel", page.data)
        self.assertIn(b"Bestenliste", page.data)
        self.assertIn(b"Spielverlauf", page.data)
        self.assertIn(b"Tina hat gewonnen", page.data)

    def test_winning_streak_messages_appear_at_milestone(self):
        for game_id in ("earlier-1", "earlier-2"):
            record_completed_game(
                app.config["DATABASE"],
                game_id,
                "players",
                None,
                3,
                3,
                ["Maya", "Noah"],
                ["X", "O"],
                ["blue", "red"],
                "Maya",
            )
        self.client.post(
            "/start",
            data={"player1_name": "Maya", "player2_name": "Noah"},
        )

        for index in (0, 3, 1, 4, 2):
            response = self.client.post(f"/move/{index}", follow_redirects=True)

        self.assertIn(b"3 Siege hintereinander!", response.data)
        self.assertIn(b"Neuer pers\xc3\xb6nlicher Rekord!", response.data)


if __name__ == "__main__":
    unittest.main()
