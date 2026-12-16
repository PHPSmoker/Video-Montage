#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONUTF8=1

VENV_PY=".venv/bin/python"
DEPS_MARK=".venv/.deps_installed_v3"

if [ ! -x "$VENV_PY" ] || [ ! -f "$DEPS_MARK" ]; then
    echo "================================================================"
    echo "  Video Montage Studio — First-time automatic setup"
    echo "================================================================"

    SYS_PY=""
    for cand in python3 python; do
        if command -v "$cand" >/dev/null 2>&1; then
            if "$cand" -c "import sys; sys.exit(0 if (3, 10) <= sys.version_info < (3, 13) and sys.maxsize > 2**32 else 1)" >/dev/null 2>&1; then
                SYS_PY="$cand"
                break
            fi
        fi
    done

    if [ -n "$SYS_PY" ]; then
        echo "[1/2] Creating virtual environment (.venv)..."
        [ -x "$VENV_PY" ] || "$SYS_PY" -m venv .venv
        echo "[2/2] Installing dependencies..."
        "$VENV_PY" -m pip install --upgrade pip
        "$VENV_PY" -m pip install -r requirements.txt
        echo "ok" > "$DEPS_MARK"
    else
        echo "[INFO] Compatible 64-bit Python 3.10-3.12 not found — downloading portable Python 3.12 via uv..."
        TOOLS_DIR="$(pwd)/.tools"
        UV_DIR="$TOOLS_DIR/uv"
        export UV_PYTHON_INSTALL_DIR="$TOOLS_DIR/python"
        export UV_PYTHON_PREFERENCE="only-managed"
        mkdir -p "$UV_DIR"
        if [ ! -x "$UV_DIR/uv" ]; then
            curl -LsSf https://astral.sh/uv/install.sh | env UV_UNMANAGED_INSTALL="$UV_DIR" sh
        fi
        "$UV_DIR/uv" venv .venv --python 3.12
        "$UV_DIR/uv" pip install --python "$VENV_PY" -r requirements.txt
        echo "ok" > "$DEPS_MARK"
    fi
fi

echo "Starting Video Montage Studio..."
exec "$VENV_PY" run.py "$@"
