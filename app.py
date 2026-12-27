"""Flask-Einstiegspunkt für Mein TicTacToe."""

import os
import secrets
from pathlib import Path
from uuid import uuid4

from flask import Flask, flash, redirect, render_template, request, session, url_for

from computer_ai import DIFFICULTY_LABELS, choose_move
from database import (
    get_detailed_statistics,
    get_game_history,
    get_leaderboard,
    get_player_statistics,
    initialize_database,
    record_completed_game,
)
from game_logic import WIN_LENGTHS_BY_SIZE, check_game_result


def _runtime_settings(instance_path: str) -> dict[str, object]:
    """Lädt Einstellungen und verhindert unsichere Produktionsstarts."""
    app_environment = os.environ.get("APP_ENV", "development").strip().lower()
    if app_environment not in {"development", "production"}:
        raise ValueError("APP_ENV muss 'development' oder 'production' sein.")

    secret_key = os.environ.get("SECRET_KEY")
    if secret_key is not None:
        secret_key = secret_key.strip()
    if app_environment == "production" and (
        not secret_key or len(secret_key) < 32
    ):
        raise RuntimeError(
            "SECRET_KEY muss in der Produktionsumgebung mindestens 32 Zeichen lang sein."
        )

    database_path = os.environ.get("DATABASE_PATH")
    if database_path is not None:
        database_path = database_path.strip()
        if not database_path:
            raise ValueError("DATABASE_PATH darf nicht leer sein.")
    else:
        database_path = str(Path(instance_path) / "tictactoe.sqlite3")

    debug_enabled = os.environ.get("FLASK_DEBUG", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    if app_environment == "production" and debug_enabled:
        raise RuntimeError("Der Flask-Debugmodus darf in Produktion nicht aktiviert sein.")

    return {
        "SECRET_KEY": secret_key or secrets.token_hex(32),
        "DATABASE": database_path,
        "DEBUG": debug_enabled,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": app_environment == "production",
    }


app = Flask(__name__)
app.config.update(_runtime_settings(app.instance_path))
initialize_database(app.config["DATABASE"])

PLAYER_SYMBOL_OPTIONS = (
    ("X", "X"),
    ("O", "O"),
    ("★", "★"),
    ("●", "●"),
    ("▲", "▲"),
    ("■", "■"),
    ("♥", "♥"),
    ("☀", "☀"),
)
PLAYER_COLOR_OPTIONS = (
    ("red", "Rot"),
    ("blue", "Blau"),
    ("green", "Grün"),
    ("yellow", "Gelb"),
    ("purple", "Lila"),
    ("orange", "Orange"),
)
PLAYER_COLOR_VALUES = {
    "red": "#f87171",
    "blue": "#60a5fa",
    "green": "#4ade80",
    "yellow": "#facc15",
    "purple": "#c084fc",
    "orange": "#fb923c",
}


@app.get("/")
def home():
    """Zeigt die Startseite des Projekts."""
    return render_template(
        "index.html",
        symbols=PLAYER_SYMBOL_OPTIONS,
        colors=PLAYER_COLOR_OPTIONS,
    )


@app.get("/statistics")
def statistics():
    """Zeigt aggregierte und nach Spieltyp aufgeschlüsselte Ergebnisse."""
    database_path = app.config["DATABASE"]
    return render_template(
        "statistics.html",
        player_statistics=get_player_statistics(database_path),
        detailed_statistics=get_detailed_statistics(database_path),
        game_history=get_game_history(database_path),
        leaderboard=get_leaderboard(database_path),
        difficulty_labels=DIFFICULTY_LABELS,
    )


@app.post("/start")
def start_game():
    """Legt ein neues Spiel für zwei Personen an."""
    settings = _requested_board_settings()
    if settings is None:
        flash("Bitte wähle eine gültige Spielfeldgröße und Gewinnlänge.")
        return redirect(url_for("home"))
    board_size, win_length = settings
    player_settings = _requested_player_settings("Spieler 2")
    if player_settings is None:
        flash("Prüfe die Namen, unterschiedlichen Symbole und Farben beider Spieler.")
        return redirect(url_for("home"))
    players, symbols, colors, name_was_changed = player_settings
    _flash_duplicate_name(players, name_was_changed)
    session["game"] = _new_game(
        "players",
        players,
        symbols,
        colors,
        board_size=board_size,
        win_length=win_length,
    )
    return redirect(url_for("game"))


@app.post("/start/computer")
def start_computer_game():
    """Startet eine Runde gegen den Computer mit gewählter Schwierigkeit."""
    difficulty = request.form.get("difficulty", "")
    if difficulty not in DIFFICULTY_LABELS:
        flash("Bitte wähle einen gültigen Schwierigkeitsgrad.")
        return redirect(url_for("home"))

    settings = _requested_board_settings()
    if settings is None:
        flash("Bitte wähle eine gültige Spielfeldgröße und Gewinnlänge.")
        return redirect(url_for("home"))
    board_size, win_length = settings
    player_settings = _requested_player_settings("Computer")
    if player_settings is None:
        flash("Prüfe deinen Namen, unterschiedliche Symbole und Farben beider Spieler.")
        return redirect(url_for("home"))
    players, symbols, colors, name_was_changed = player_settings
    _flash_duplicate_name(players, name_was_changed)
    session["game"] = _new_game(
        "computer",
        players,
        symbols,
        colors,
        difficulty=difficulty,
        board_size=board_size,
        win_length=win_length,
    )
    return redirect(url_for("game"))


@app.get("/game")
def game():
    """Zeigt das aktuelle Spiel aus der signierten Sitzung."""
    current_game = session.get("game")
    if current_game is None:
        flash("Starte zuerst ein neues Spiel.")
        return redirect(url_for("home"))
    result = check_game_result(
        current_game["board"],
        current_game["board_size"],
        current_game["win_length"],
    )
    difficulty_label = DIFFICULTY_LABELS.get(current_game.get("difficulty"), "")
    winner_name = None
    if result.winner is not None:
        winner_name = current_game["players"][current_game["symbols"].index(result.winner)]
    return render_template(
        "game.html",
        game=current_game,
        result=result,
        difficulty_label=difficulty_label,
        winner_name=winner_name,
        player_color_values=PLAYER_COLOR_VALUES,
    )


@app.post("/move/<int:index>")
def make_move(index: int):
    """Prüft den Zug serverseitig und wechselt danach den Spieler."""
    current_game = session.get("game")
    if current_game is None:
        flash("Starte zuerst ein neues Spiel.")
        return redirect(url_for("home"))

    board = current_game["board"]
    board_size = current_game["board_size"]
    win_length = current_game["win_length"]
    result = check_game_result(board, board_size, win_length)
    if result.is_over:
        flash("Das Spiel ist bereits beendet.")
        return redirect(url_for("game"))
    if current_game["mode"] == "computer" and current_game["turn"] == 1:
        flash("Der Computer ist am Zug.")
        return redirect(url_for("game"))
    if not 0 <= index < len(board):
        flash("Dieses Feld gibt es nicht.")
        return redirect(url_for("game"))
    if board[index] is not None:
        flash("Dieses Feld ist bereits belegt.")
        return redirect(url_for("game"))

    current_game["board"][index] = current_game["symbols"][current_game["turn"]]
    current_game["last_move"] = index
    result = check_game_result(current_game["board"], board_size, win_length)
    if result.is_over:
        _record_completed_game(current_game, result)
        session["game"] = current_game
        return redirect(url_for("game"))

    if current_game["mode"] == "computer":
        current_game["turn"] = 1
        ai_board = [
            None if symbol is None else ("X" if symbol == current_game["symbols"][0] else "O")
            for symbol in board
        ]
        computer_index = choose_move(
            ai_board,
            current_game["difficulty"],
            board_size,
            win_length,
        )
        current_game["board"][computer_index] = current_game["symbols"][1]
        current_game["last_move"] = computer_index
        result = check_game_result(current_game["board"], board_size, win_length)
        if not result.is_over:
            current_game["turn"] = 0
    else:
        current_game["turn"] = 1 - current_game["turn"]

    if result.is_over:
        _record_completed_game(current_game, result)
    session["game"] = current_game
    return redirect(url_for("game"))


@app.post("/reset")
def reset_game():
    """Setzt das aktuelle Spiel zurück und startet ein neues."""
    session.pop("game", None)
    flash("Das Spiel wurde zurückgesetzt.")
    return redirect(url_for("home"))


@app.post("/restart")
def restart_game():
    """Startet eine neue Runde mit denselben Spielern und Einstellungen."""
    current_game = session.get("game")
    if current_game is None:
        flash("Starte zuerst ein neues Spiel.")
        return redirect(url_for("home"))

    session["game"] = _new_game(
        current_game["mode"],
        current_game["players"],
        current_game["symbols"],
        current_game["colors"],
        difficulty=current_game.get("difficulty"),
        board_size=current_game["board_size"],
        win_length=current_game["win_length"],
    )
    return redirect(url_for("game"))


def _requested_board_settings() -> tuple[int, int] | None:
    """Liest die Spielfeldwahl und prüft erlaubte Gewinnlängen."""
    try:
        board_size = int(request.form.get("board_size", "3"))
        win_length = int(request.form.get("win_length", "3"))
    except ValueError:
        return None

    if win_length not in WIN_LENGTHS_BY_SIZE.get(board_size, ()):
        return None
    return board_size, win_length


def _requested_player_settings(
    second_player_default: str,
) -> tuple[list[str], list[str], list[str], bool] | None:
    """Validiert Namen, unterschiedliche Symbole und erlaubte Farben."""
    players = [
        request.form.get("player1_name", "Spieler 1").strip(),
        request.form.get("player2_name", second_player_default).strip(),
    ]
    if any(not name or len(name) > 20 for name in players):
        return None

    symbols = [
        request.form.get("player1_symbol", "X"),
        request.form.get("player2_symbol", "O"),
    ]
    available_symbols = {value for value, _ in PLAYER_SYMBOL_OPTIONS}
    if any(symbol not in available_symbols for symbol in symbols) or symbols[0] == symbols[1]:
        return None

    colors = [
        request.form.get("player1_color", "blue"),
        request.form.get("player2_color", "red"),
    ]
    if any(color not in PLAYER_COLOR_VALUES for color in colors):
        return None

    unique_players = _make_names_unique(players)
    return unique_players, symbols, colors, unique_players != players


def _make_names_unique(players: list[str]) -> list[str]:
    """Ergänzt bei doppelten Namen einen eindeutigen Zähler."""
    used_names: set[str] = set()
    unique_names = []
    for player in players:
        candidate = player
        suffix_number = 2
        while candidate.casefold() in used_names:
            suffix = f" ({suffix_number})"
            candidate = f"{player[:20 - len(suffix)].rstrip()}{suffix}"
            suffix_number += 1
        unique_names.append(candidate)
        used_names.add(candidate.casefold())
    return unique_names


def _flash_duplicate_name(players: list[str], name_was_changed: bool) -> None:
    """Informiert, wenn ein doppelter Name automatisch unterscheidbar wurde."""
    if name_was_changed:
        flash(f"Der doppelte Name wurde zu „{players[1]}“ geändert.")


def _new_game(
    mode: str,
    players: list[str],
    symbols: list[str],
    colors: list[str],
    difficulty: str | None = None,
    board_size: int = 3,
    win_length: int = 3,
) -> dict:
    """Erstellt einen einheitlichen Sitzungszustand für beide Spielmodi."""
    game_state = {
        "game_id": str(uuid4()),
        "board": [None] * (board_size * board_size),
        "last_move": None,
        "players": players,
        "symbols": symbols,
        "colors": colors,
        "turn": 0,
        "mode": mode,
        "board_size": board_size,
        "win_length": win_length,
    }
    if difficulty is not None:
        game_state["difficulty"] = difficulty
    return game_state


def _record_completed_game(game_state: dict, result) -> None:
    """Schreibt den Abschluss einer Partie in SQLite."""
    winner_name = None
    if result.winner is not None:
        winner_index = game_state["symbols"].index(result.winner)
        winner_name = game_state["players"][winner_index]

    streak_updates = record_completed_game(
        app.config["DATABASE"],
        game_state["game_id"],
        game_state["mode"],
        game_state.get("difficulty"),
        game_state["board_size"],
        game_state["win_length"],
        game_state["players"],
        game_state["symbols"],
        game_state["colors"],
        winner_name,
    )
    if streak_updates is None or winner_name is None:
        return

    winner_index = game_state["players"].index(winner_name)
    if game_state["mode"] == "computer" and winner_index != 0:
        return

    winner_streak = streak_updates[winner_index]
    streak_messages = {
        3: "3 Siege hintereinander!",
        5: "5er-Siegesserie!",
        10: "10 Siege in Folge!",
    }
    if winner_streak.current_streak in streak_messages:
        flash(streak_messages[winner_streak.current_streak])
    if winner_streak.current_streak >= 3 and winner_streak.is_new_record:
        flash("Neuer persönlicher Rekord!")

    if game_state["mode"] == "computer":
        computer_streak = winner_streak.computer_current_streak
        if computer_streak in streak_messages:
            flash(f"{streak_messages[computer_streak]} Gegen den Computer!")
        difficulty_streak = winner_streak.computer_difficulty_current_streak
        if difficulty_streak in streak_messages:
            flash(
                f"{streak_messages[difficulty_streak]} "
                f"Gegen Computer auf {game_state['difficulty']}."
            )


if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])
