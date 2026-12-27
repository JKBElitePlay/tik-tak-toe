"""Erstellt ein Quellcode-Archiv ohne lokale Daten oder Build-Dateien."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


PROJECT_ROOT = Path(__file__).resolve().parent
SOURCE_FILES = (
    Path(".gitignore"),
    Path(".vscode") / "settings.json",
    Path(".vscode") / "tasks.json",
    Path("README.md"),
    Path("app.py"),
    Path("build_exe.py"),
    Path("build_source_archive.py"),
    Path("computer_ai.py"),
    Path("database.py"),
    Path("game_logic.py"),
    Path("launcher.py"),
    Path("requirements-build.txt"),
    Path("requirements.txt"),
    Path("wsgi.py"),
    Path("static") / "css" / "style.css",
    Path("static") / "js" / "game.js",
    Path("static") / "js" / "preferences.js",
    Path("static") / "js" / "setup.js",
    Path("templates") / "_display_settings.html",
    Path("templates") / "game.html",
    Path("templates") / "index.html",
    Path("templates") / "statistics.html",
    Path("tests") / "test_app.py",
    Path("tests") / "test_computer_ai.py",
    Path("tests") / "test_database.py",
    Path("tests") / "test_game_logic.py",
)


def main() -> None:
    missing_files = [
        relative_path
        for relative_path in SOURCE_FILES
        if not (PROJECT_ROOT / relative_path).is_file()
    ]
    if missing_files:
        missing_list = ", ".join(str(path) for path in missing_files)
        raise FileNotFoundError(f"Quelldateien fehlen: {missing_list}")

    archive_path = PROJECT_ROOT / "dist" / "MeinTicTacToe-Quellcode.zip"
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as archive:
        for relative_path in SOURCE_FILES:
            archive.write(
                PROJECT_ROOT / relative_path,
                arcname=relative_path.as_posix(),
            )
    print(f"Quellcode-Archiv erstellt: {archive_path}")


if __name__ == "__main__":
    main()
