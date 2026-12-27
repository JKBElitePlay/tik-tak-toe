"""Startet Mein TicTacToe lokal als Windows-Desktopanwendung."""

import os
import secrets
import webbrowser
from pathlib import Path

from waitress import create_server


def _configure_user_data() -> None:
    local_app_data = os.environ.get("LOCALAPPDATA")
    data_root = (
        Path(local_app_data)
        if local_app_data
        else Path.home() / "AppData" / "Local"
    ) / "MeinTicTacToe"
    data_root.mkdir(parents=True, exist_ok=True)

    secret_path = data_root / "secret_key"
    if not secret_path.exists():
        secret_path.write_text(secrets.token_hex(32), encoding="ascii")
    secret_key = secret_path.read_text(encoding="ascii").strip()
    if len(secret_key) < 32:
        raise RuntimeError(f"Der lokale Schlüssel ist ungültig: {secret_path}")

    os.environ["APP_ENV"] = "development"
    os.environ["FLASK_DEBUG"] = "0"
    os.environ["SECRET_KEY"] = secret_key
    os.environ["DATABASE_PATH"] = str(data_root / "tictactoe.sqlite3")


def main() -> None:
    _configure_user_data()
    from app import app

    server = create_server(app, host="127.0.0.1", port=0)
    address = f"http://127.0.0.1:{server.effective_port}/"
    if not webbrowser.open(address):
        print(f"Öffne diese Adresse im Browser: {address}")
    print("Mein TicTacToe läuft lokal. Schließe dieses Fenster zum Beenden.")
    try:
        server.run()
    except KeyboardInterrupt:
        print("Mein TicTacToe wurde beendet.")
    finally:
        server.close()


if __name__ == "__main__":
    main()
