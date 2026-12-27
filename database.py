"""SQLite-Zugriff für gespeicherte Tic-Tac-Toe-Ergebnisse."""

from datetime import datetime, timezone
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


@dataclass(frozen=True)
class StreakUpdate:
    """Neue Serienwerte für einen Spieler nach einer gespeicherten Partie."""

    player_name: str
    current_streak: int
    longest_streak: int
    computer_current_streak: int
    computer_longest_streak: int
    computer_difficulty_current_streak: int
    computer_difficulty_longest_streak: int
    is_new_record: bool


def _connect(database_path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(database_path: str) -> None:
    """Erstellt Tabellen und Indizes, falls sie noch nicht existieren."""
    Path(database_path).parent.mkdir(parents=True, exist_ok=True)
    connection = _connect(database_path)
    try:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS games (
                game_id TEXT PRIMARY KEY,
                mode TEXT NOT NULL CHECK (mode IN ('players', 'computer')),
                difficulty TEXT,
                board_size INTEGER NOT NULL CHECK (board_size BETWEEN 3 AND 6),
                win_length INTEGER NOT NULL,
                winner_name TEXT,
                completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK (
                    (board_size = 3 AND win_length = 3) OR
                    (board_size = 4 AND win_length = 4) OR
                    (board_size = 5 AND win_length IN (4, 5)) OR
                    (board_size = 6 AND win_length IN (4, 5, 6))
                )
            );

            CREATE TABLE IF NOT EXISTS game_participants (
                game_id TEXT NOT NULL REFERENCES games(game_id) ON DELETE CASCADE,
                player_name TEXT NOT NULL,
                opponent_name TEXT NOT NULL,
                symbol TEXT NOT NULL,
                color TEXT NOT NULL,
                outcome TEXT NOT NULL CHECK (outcome IN ('win', 'loss', 'draw')),
                player_type TEXT NOT NULL CHECK (player_type IN ('human', 'computer', 'unknown')),
                PRIMARY KEY (game_id, player_name)
            );

            CREATE INDEX IF NOT EXISTS game_participants_name_idx
                ON game_participants (player_name);

            CREATE TABLE IF NOT EXISTS player_streaks (
                player_name TEXT PRIMARY KEY,
                current_streak INTEGER NOT NULL DEFAULT 0,
                longest_streak INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS computer_streaks (
                player_name TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                current_streak INTEGER NOT NULL DEFAULT 0,
                longest_streak INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (player_name, difficulty)
            );

            CREATE TABLE IF NOT EXISTS schema_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        participant_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(game_participants)")
        }
        if "player_type" not in participant_columns:
            connection.execute(
                """
                ALTER TABLE game_participants
                ADD COLUMN player_type TEXT NOT NULL DEFAULT 'unknown'
                """
            )
        connection.commit()
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            streaks_migrated = connection.execute(
                "SELECT 1 FROM schema_metadata WHERE key = 'streaks_backfilled'"
            ).fetchone()
            if streaks_migrated is None:
                previous_games = connection.execute(
                    """
                    SELECT
                        participant.player_name,
                        participant.outcome,
                        participant.player_type,
                        game.mode,
                        game.difficulty
                    FROM game_participants AS participant
                    JOIN games AS game ON game.game_id = participant.game_id
                    ORDER BY game.completed_at, game.game_id, participant.player_name
                    """
                ).fetchall()
                for row in previous_games:
                    _advance_player_streak(
                        connection,
                        row["player_name"],
                        row["outcome"],
                    )
                    if (
                        row["mode"] == "computer"
                        and row["player_type"] == "human"
                        and row["difficulty"] is not None
                    ):
                        _advance_computer_streak(
                            connection,
                            row["player_name"],
                            "all",
                            row["outcome"],
                        )
                        _advance_computer_streak(
                            connection,
                            row["player_name"],
                            row["difficulty"],
                            row["outcome"],
                        )
                connection.execute(
                    "INSERT INTO schema_metadata (key, value) VALUES (?, ?)",
                    ("streaks_backfilled", "1"),
                )
    finally:
        connection.close()


def record_completed_game(
    database_path: str,
    game_id: str,
    mode: str,
    difficulty: str | None,
    board_size: int,
    win_length: int,
    players: Sequence[str],
    symbols: Sequence[str],
    colors: Sequence[str],
    winner_name: str | None,
) -> list[StreakUpdate] | None:
    """Speichert beide Spielergebnisse genau einmal pro Spiel-ID."""
    if mode not in ("players", "computer"):
        raise ValueError(f"Unbekannter Spielmodus: {mode}")
    if mode == "computer" and difficulty is None:
        raise ValueError("Für Computerpartien muss eine Schwierigkeit gespeichert sein.")
    if not (len(players) == len(symbols) == len(colors) == 2):
        raise ValueError("Ein Spiel muss genau zwei vollständig konfigurierte Spieler haben.")
    if winner_name is not None and winner_name not in players:
        raise ValueError("Der Gewinner muss einer der Spielteilnehmer sein.")
    completed_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")

    connection = _connect(database_path)
    try:
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                INSERT INTO games (
                    game_id, mode, difficulty, board_size, win_length, winner_name,
                    completed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(game_id) DO NOTHING
                """,
                (
                    game_id,
                    mode,
                    difficulty,
                    board_size,
                    win_length,
                    winner_name,
                    completed_at,
                ),
            )
            if cursor.rowcount == 0:
                return None

            participants = []
            for index, player_name in enumerate(players):
                if winner_name is None:
                    outcome = "draw"
                elif player_name == winner_name:
                    outcome = "win"
                else:
                    outcome = "loss"
                participants.append(
                    (
                        game_id,
                        player_name,
                        players[1 - index],
                        symbols[index],
                        colors[index],
                        outcome,
                        "computer" if mode == "computer" and index == 1 else "human",
                    )
                )

            connection.executemany(
                """
                INSERT INTO game_participants (
                    game_id, player_name, opponent_name, symbol, color, outcome, player_type
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                participants,
            )

            streak_updates = []
            for index, player_name in enumerate(players):
                current_streak, longest_streak, is_new_record = _advance_player_streak(
                    connection,
                    player_name,
                    participants[index][5],
                )
                computer_current_streak, computer_longest_streak = _read_computer_streak(
                    connection, player_name, "all"
                )
                difficulty_current_streak = 0
                difficulty_longest_streak = 0
                if mode == "computer" and index == 0:
                    (
                        computer_current_streak,
                        computer_longest_streak,
                    ) = _advance_computer_streak(
                        connection,
                        player_name,
                        "all",
                        participants[index][5],
                    )
                    (
                        difficulty_current_streak,
                        difficulty_longest_streak,
                    ) = _advance_computer_streak(
                        connection,
                        player_name,
                        difficulty,
                        participants[index][5],
                    )
                streak_updates.append(
                    StreakUpdate(
                        player_name=player_name,
                        current_streak=current_streak,
                        longest_streak=longest_streak,
                        computer_current_streak=computer_current_streak,
                        computer_longest_streak=computer_longest_streak,
                        computer_difficulty_current_streak=difficulty_current_streak,
                        computer_difficulty_longest_streak=difficulty_longest_streak,
                        is_new_record=is_new_record,
                    )
                )
            return streak_updates
    finally:
        connection.close()


def get_player_statistics(database_path: str) -> list[dict[str, object]]:
    """Liefert zusammengefasste Statistiken nach Spielernamen."""
    connection = _connect(database_path)
    try:
        rows = connection.execute(
            """
            SELECT
                participant.player_name,
                COUNT(*) AS games,
                SUM(CASE WHEN participant.outcome = 'win' THEN 1 ELSE 0 END) AS wins,
                SUM(CASE WHEN participant.outcome = 'loss' THEN 1 ELSE 0 END) AS losses,
                SUM(CASE WHEN participant.outcome = 'draw' THEN 1 ELSE 0 END) AS draws,
                ROUND(
                    100.0 * SUM(CASE WHEN participant.outcome = 'win' THEN 1 ELSE 0 END)
                    / COUNT(*),
                    1
                ) AS win_rate,
                COALESCE(overall_streak.current_streak, 0) AS current_streak,
                COALESCE(overall_streak.longest_streak, 0) AS longest_streak,
                COALESCE(computer_streak.current_streak, 0) AS computer_current_streak,
                COALESCE(computer_streak.longest_streak, 0) AS computer_longest_streak
            FROM game_participants AS participant
            LEFT JOIN player_streaks AS overall_streak
                ON overall_streak.player_name = participant.player_name
            LEFT JOIN computer_streaks AS computer_streak
                ON computer_streak.player_name = participant.player_name
                AND computer_streak.difficulty = 'all'
            WHERE participant.player_type != 'computer'
            GROUP BY
                participant.player_name,
                overall_streak.current_streak,
                overall_streak.longest_streak,
                computer_streak.current_streak,
                computer_streak.longest_streak
            ORDER BY wins DESC, games DESC, participant.player_name COLLATE NOCASE
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def get_detailed_statistics(database_path: str) -> list[dict[str, object]]:
    """Liefert Statistiken gruppiert nach Gegner, Modus und Spielfeld."""
    connection = _connect(database_path)
    try:
        rows = connection.execute(
            """
            SELECT
                participant.player_name,
                participant.opponent_name,
                game.mode,
                game.difficulty,
                game.board_size,
                game.win_length,
                COUNT(*) AS games,
                SUM(CASE WHEN participant.outcome = 'win' THEN 1 ELSE 0 END) AS wins,
                SUM(CASE WHEN participant.outcome = 'loss' THEN 1 ELSE 0 END) AS losses,
                SUM(CASE WHEN participant.outcome = 'draw' THEN 1 ELSE 0 END) AS draws,
                COALESCE(
                    MAX(CASE WHEN game.mode = 'computer'
                        THEN streak.current_streak ELSE overall.current_streak END),
                    0
                ) AS current_streak,
                COALESCE(
                    MAX(CASE WHEN game.mode = 'computer'
                        THEN streak.longest_streak ELSE overall.longest_streak END),
                    0
                ) AS longest_streak
            FROM game_participants AS participant
            JOIN games AS game ON game.game_id = participant.game_id
            LEFT JOIN player_streaks AS overall
                ON overall.player_name = participant.player_name
            LEFT JOIN computer_streaks AS streak
                ON streak.player_name = participant.player_name
                AND streak.difficulty = game.difficulty
            WHERE participant.player_type != 'computer'
            GROUP BY
                participant.player_name,
                participant.opponent_name,
                game.mode,
                game.difficulty,
                game.board_size,
                game.win_length
            ORDER BY participant.player_name COLLATE NOCASE, games DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def get_leaderboard(database_path: str, limit: int = 10) -> list[dict[str, object]]:
    """Liefert eine Bestenliste menschlicher Spieler nach Siegen und Siegquote."""
    connection = _connect(database_path)
    try:
        rows = connection.execute(
            """
            SELECT
                participant.player_name,
                COUNT(*) AS games,
                SUM(CASE WHEN participant.outcome = 'win' THEN 1 ELSE 0 END) AS wins,
                ROUND(
                    100.0 * SUM(CASE WHEN participant.outcome = 'win' THEN 1 ELSE 0 END)
                    / COUNT(*),
                    1
                ) AS win_rate,
                COALESCE(MAX(streak.current_streak), 0) AS current_streak,
                COALESCE(MAX(streak.longest_streak), 0) AS longest_streak
            FROM game_participants AS participant
            LEFT JOIN player_streaks AS streak
                ON streak.player_name = participant.player_name
            WHERE participant.player_type != 'computer'
            GROUP BY participant.player_name
            ORDER BY wins DESC, win_rate DESC, longest_streak DESC,
                participant.player_name COLLATE NOCASE
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def get_game_history(
    database_path: str, limit: int = 50
) -> list[dict[str, object]]:
    """Liefert die letzten abgeschlossenen Partien in zeitlicher Reihenfolge."""
    if limit < 1:
        raise ValueError("Das Verlaufslimit muss mindestens 1 betragen.")

    connection = _connect(database_path)
    try:
        rows = connection.execute(
            """
            SELECT
                game.game_id,
                game.completed_at,
                game.mode,
                game.difficulty,
                game.board_size,
                game.win_length,
                game.winner_name,
                (
                    SELECT group_concat(sorted.player_name, ' · ')
                    FROM (
                        SELECT player_name
                        FROM game_participants
                        WHERE game_id = game.game_id
                        ORDER BY player_type = 'computer', player_name COLLATE NOCASE
                    ) AS sorted
                ) AS players
            FROM games AS game
            ORDER BY game.completed_at DESC, game.game_id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def _advance_player_streak(
    connection: sqlite3.Connection, player_name: str, outcome: str
) -> tuple[int, int, bool]:
    row = connection.execute(
        "SELECT current_streak, longest_streak FROM player_streaks WHERE player_name = ?",
        (player_name,),
    ).fetchone()
    previous_longest = row["longest_streak"] if row is not None else 0
    current_streak = (row["current_streak"] if row is not None else 0) + 1
    if outcome != "win":
        current_streak = 0
    longest_streak = max(previous_longest, current_streak)
    connection.execute(
        """
        INSERT INTO player_streaks (player_name, current_streak, longest_streak)
        VALUES (?, ?, ?)
        ON CONFLICT(player_name) DO UPDATE SET
            current_streak = excluded.current_streak,
            longest_streak = excluded.longest_streak
        """,
        (player_name, current_streak, longest_streak),
    )
    return current_streak, longest_streak, current_streak > previous_longest


def _advance_computer_streak(
    connection: sqlite3.Connection,
    player_name: str,
    difficulty: str,
    outcome: str,
) -> tuple[int, int]:
    row = connection.execute(
        """
        SELECT current_streak, longest_streak FROM computer_streaks
        WHERE player_name = ? AND difficulty = ?
        """,
        (player_name, difficulty),
    ).fetchone()
    current_streak = (row["current_streak"] if row is not None else 0) + 1
    longest_streak = row["longest_streak"] if row is not None else 0
    if outcome != "win":
        current_streak = 0
    longest_streak = max(longest_streak, current_streak)
    connection.execute(
        """
        INSERT INTO computer_streaks (
            player_name, difficulty, current_streak, longest_streak
        )
        VALUES (?, ?, ?, ?)
        ON CONFLICT(player_name, difficulty) DO UPDATE SET
            current_streak = excluded.current_streak,
            longest_streak = excluded.longest_streak
        """,
        (player_name, difficulty, current_streak, longest_streak),
    )
    return current_streak, longest_streak


def _read_computer_streak(
    connection: sqlite3.Connection, player_name: str, difficulty: str
) -> tuple[int, int]:
    row = connection.execute(
        """
        SELECT current_streak, longest_streak FROM computer_streaks
        WHERE player_name = ? AND difficulty = ?
        """,
        (player_name, difficulty),
    ).fetchone()
    if row is None:
        return 0, 0
    return row["current_streak"], row["longest_streak"]
