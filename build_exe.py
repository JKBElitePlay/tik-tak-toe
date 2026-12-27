"""Reproduzierbarer PyInstaller-Build für die Windows-Anwendung."""

import subprocess
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
PYINSTALLER = PROJECT_ROOT / ".venv" / "Scripts" / "pyinstaller.exe"


def main() -> None:
    if not PYINSTALLER.is_file():
        raise FileNotFoundError(
            "PyInstaller fehlt. Installiere zuerst requirements-build.txt."
        )

    subprocess.run(
        [
            str(PYINSTALLER),
            "--noconfirm",
            "--clean",
            "--onefile",
            "--name",
            "MeinTicTacToe",
            "--distpath",
            str(PROJECT_ROOT / "dist"),
            "--workpath",
            str(PROJECT_ROOT / "build" / "pyinstaller-work"),
            "--specpath",
            str(PROJECT_ROOT / "build"),
            "--add-data",
            f"{PROJECT_ROOT / 'templates'};templates",
            "--add-data",
            f"{PROJECT_ROOT / 'static'};static",
            str(PROJECT_ROOT / "launcher.py"),
        ],
        cwd=PROJECT_ROOT,
        check=True,
    )
    print(f"EXE erstellt: {PROJECT_ROOT / 'dist' / 'MeinTicTacToe.exe'}")


if __name__ == "__main__":
    main()
