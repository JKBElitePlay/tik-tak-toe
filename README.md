# Mein TicTacToe

Eine responsive Tic-Tac-Toe-Webanwendung mit Flask, HTML, CSS, JavaScript und SQLite.
Sie bietet lokale Partien gegen den Computer oder eine zweite Person, vier KI-Stufen,
Spielfeldgrößen von 3×3 bis 6×6, Spielerstatistiken, Bestenliste und einen Spielverlauf
mit den letzten 50 abgeschlossenen Partien. Spielmodus, Spielernamen und Spieleinstellungen
werden im Browser gespeichert; abgeschlossene Runden lassen sich mit denselben Einstellungen
neu starten.

## Voraussetzungen

- Python 3.10 oder neuer
- Windows PowerShell (die Befehle unten verwenden die Windows-virtuelle Umgebung)

## Lokal starten

Im Projektordner eine virtuelle Umgebung erstellen und die Abhängigkeiten installieren:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Die Entwicklungsseite mit Flask starten:

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --debug
```

Anschließend `http://127.0.0.1:5000` im Browser öffnen. Die SQLite-Datenbank wird
standardmäßig unter `instance\tictactoe.sqlite3` angelegt. Für einen anderen Speicherort
kann `DATABASE_PATH` gesetzt werden.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

## Windows-EXE erstellen

PyInstaller installieren und die ausführbare Datei bauen:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_exe.py
```

Die Datei liegt danach unter `dist\MeinTicTacToe.exe`. Beim Start öffnet sie das Spiel
im Standardbrowser. Datenbank und geheimer Sitzungsschlüssel werden getrennt vom Programm
unter `%LOCALAPPDATA%\MeinTicTacToe` gespeichert.

Ein sauberes Quellcode-Archiv für die Weitergabe oder einen GitHub-Release erstellen:

```powershell
.\.venv\Scripts\python.exe build_source_archive.py
```

Das Archiv liegt unter `dist\MeinTicTacToe-Quellcode.zip` und enthält keine lokale
SQLite-Datenbank oder virtuelle Python-Umgebung.

## Produktionsbetrieb

Für den Produktionsstart muss ein dauerhaftes `SECRET_KEY` gesetzt sein. Einmalig einen
Schlüssel erzeugen:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Einen Schlüssel mit mindestens 32 Zeichen außerhalb des Quellcodes sicher speichern und
als Umgebungsvariable bereitstellen. Nicht bei jedem Start einen neuen Schlüssel erzeugen: signierte
Browsersitzungen wären sonst ungültig.

```powershell
$env:APP_ENV = "production"
$env:SECRET_KEY = "<dein dauerhaft gespeicherter Schlüssel>"
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:8000 wsgi:app
```

Der Produktionsmodus startet nicht mit Flask-Debugger und verlangt einen mindestens
32 Zeichen langen `SECRET_KEY`.
Sitzungscookies werden dort nur über HTTPS gesendet. Waitress stellt selbst kein HTTPS
bereit; für eine öffentliche Veröffentlichung muss ein HTTPS-Reverse-Proxy davorstehen.
Die SQLite-Datei benötigt einen dauerhaften, beschreibbaren Speicherort. Diese Anwendung
ist für eine einzelne Serverinstanz mit SQLite ausgelegt.

Vor einer öffentlichen Veröffentlichung außerdem die passende Open-Source-Lizenz wählen
und die Datenschutzanforderungen für gespeicherte Spielernamen prüfen.
