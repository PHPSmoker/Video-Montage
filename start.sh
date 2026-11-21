#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if command -v python3 >/dev/null 2>&1; then
    PYTHON_CMD="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_CMD="python"
else
    echo "[ERROR] Python 3.10+ not found. Please install Python 3 first."
    exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
    echo "[1/2] Creating virtual environment..."
    "$PYTHON_CMD" -m venv .venv
    echo "[2/2] Installing dependencies..."
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt
fi

echo "Starting Video Montage Studio..."
exec .venv/bin/python app.py
