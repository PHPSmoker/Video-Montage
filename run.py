"""Cross-platform launcher for Video Montage Studio.

Creates `.venv`, installs dependencies on first run, and starts `app.py`.
Usage:
    python run.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VENV_DIR = BASE_DIR / ".venv"
VENV_PYTHON = VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQ_FILE = BASE_DIR / "requirements.txt"
DEPS_MARK = VENV_DIR / ".deps_installed_v2"


def main() -> None:
    if sys.version_info < (3, 10):
        print("[ERROR] Python 3.10+ is required.")
        sys.exit(1)

    if not VENV_PYTHON.exists():
        print("[1/2] Creating virtual environment (.venv)...")
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV_DIR)])

    if not DEPS_MARK.exists():
        print("[2/2] Installing / updating dependencies...")
        subprocess.check_call([str(VENV_PYTHON), "-m", "pip", "install", "--upgrade", "pip"])
        subprocess.check_call([str(VENV_PYTHON), "-m", "pip", "install", "-r", str(REQ_FILE)])
        DEPS_MARK.write_text("ok", encoding="utf-8")

    print("Starting Video Montage Studio...")
    cmd = [str(VENV_PYTHON), str(BASE_DIR / "app.py"), *sys.argv[1:]]
    raise SystemExit(subprocess.call(cmd))


if __name__ == "__main__":
    main()
