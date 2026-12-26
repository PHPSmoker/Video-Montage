"""Launcher for Video Montage Studio.

Handles optional cross-platform `.venv` bootstrap when executed outside `.venv`,
picks a free port in the 8775+ range, writes `.studio_port.json` for ecosystem
discovery (Studio Handoff), waits for `/api/status`, and opens an app window.

Usage:
    python run.py [--port 8775] [--no-browser] [--import-dir "D:\\path\\to\\clips"]
"""

from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VENV_DIR = BASE_DIR / ".venv"
VENV_PYTHON = VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQ_FILE = BASE_DIR / "requirements.txt"
DEPS_MARK = VENV_DIR / ".deps_installed_v3"
DEPS_SHA_MARK = VENV_DIR / ".deps_req_sha256"
PORT_FILE = BASE_DIR / ".studio_port.json"
DEFAULT_PORT = 8775


def _requirements_sha256() -> str:
    if not REQ_FILE.is_file():
        return ""
    return hashlib.sha256(REQ_FILE.read_bytes()).hexdigest().lower()


def _deps_are_current() -> bool:
    req_sha = _requirements_sha256()
    if DEPS_SHA_MARK.is_file():
        try:
            return DEPS_SHA_MARK.read_text(encoding="utf-8").strip().lower() == req_sha
        except OSError:
            return False
    return DEPS_MARK.is_file()


def _mark_deps_installed() -> None:
    req_sha = _requirements_sha256()
    try:
        DEPS_MARK.write_text("ok", encoding="utf-8")
        if req_sha:
            DEPS_SHA_MARK.write_text(req_sha, encoding="utf-8")
    except OSError:
        pass


def _is_running_in_venv() -> bool:
    if os.environ.get("MONTAGE_SKIP_VENV") == "1":
        return True
    try:
        if VENV_PYTHON.exists() and Path(sys.executable).resolve() == VENV_PYTHON.resolve():
            return True
    except OSError:
        pass
    # Also detect when launched via venv python symlink/prefix
    try:
        return Path(sys.prefix).resolve() == VENV_DIR.resolve()
    except OSError:
        return False


def _bootstrap_venv_and_reexec() -> None:
    if sys.version_info < (3, 10):
        print("[ERROR] Python 3.10+ is required.")
        sys.exit(1)

    if not VENV_PYTHON.exists():
        print("[1/2] Creating virtual environment (.venv)...")
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV_DIR)])

    if not _deps_are_current():
        print("[2/2] Installing / updating dependencies...")
        subprocess.check_call([str(VENV_PYTHON), "-m", "pip", "install", "--upgrade", "pip"])
        subprocess.check_call([str(VENV_PYTHON), "-m", "pip", "install", "-r", str(REQ_FILE)])
        _mark_deps_installed()

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    cmd = [str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]]
    raise SystemExit(subprocess.call(cmd, env=env))


def find_free_port(preferred: int = DEFAULT_PORT, span: int = 10) -> int:
    for port in range(preferred, preferred + span):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def find_app_browser() -> str | None:
    candidates = [
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("PROGRAMFILES", "")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return shutil.which("msedge") or shutil.which("chrome")


def open_when_ready(url: str) -> None:
    status_url = f"{url}/api/status"
    for _ in range(60):
        try:
            with urllib.request.urlopen(status_url, timeout=0.6) as resp:
                if resp.status == 200:
                    break
        except Exception:
            time.sleep(0.15)

    browser = find_app_browser()
    if browser:
        try:
            subprocess.Popen(
                [browser, f"--app={url}", "--window-size=1440,900"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except Exception:
            pass
    webbrowser.open(url)


def _write_port_file(port: int, url: str) -> None:
    payload = {
        "app": "video-montage-studio",
        "port": port,
        "pid": os.getpid(),
        "url": url,
        "started_at": round(time.time(), 3),
    }
    try:
        tmp = PORT_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(PORT_FILE)
    except OSError:
        pass


def _cleanup_port_file() -> None:
    try:
        if not PORT_FILE.exists():
            return
        data = json.loads(PORT_FILE.read_text(encoding="utf-8"))
        if data.get("pid") == os.getpid():
            PORT_FILE.unlink(missing_ok=True)
    except Exception:
        pass


def _launch_server(args: argparse.Namespace) -> None:
    if args.import_dir:
        raw_dir = args.import_dir.strip().strip('"').strip("'")
        if raw_dir:
            try:
                resolved_dir = str(Path(raw_dir).expanduser().resolve())
            except OSError:
                resolved_dir = raw_dir
            os.environ["MONTAGE_INITIAL_DIR"] = resolved_dir

    if args.import_recipe:
        raw_recipe = args.import_recipe.strip().strip('"').strip("'")
        if raw_recipe:
            try:
                resolved_recipe = str(Path(raw_recipe).expanduser().resolve())
            except OSError:
                resolved_recipe = raw_recipe
            os.environ["MONTAGE_INITIAL_RECIPE"] = resolved_recipe

    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))

    import uvicorn
    import version as app_meta
    from app import app as fastapi_app

    env_port = int(os.environ.get("MONTAGE_PORT", "0") or "0")
    requested_port = args.port or env_port
    if requested_port > 0:
        port = 0
        for _ in range(10):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                try:
                    s.bind((args.host, requested_port))
                    port = requested_port
                    break
                except OSError:
                    time.sleep(0.2)
        if port == 0:
            port = find_free_port(requested_port)
    else:
        port = find_free_port(DEFAULT_PORT)
    url = f"http://{args.host}:{port}"

    _write_port_file(port, url)
    atexit.register(_cleanup_port_file)

    print("=" * 60)
    print(f"  {app_meta.APP_NAME} v{app_meta.APP_VERSION} — Local Video Compilation Builder")
    print(f"  Local URL / Adres: {url}")
    if os.environ.get("MONTAGE_INITIAL_DIR"):
        print(f"  Import folder: {os.environ['MONTAGE_INITIAL_DIR']}")
    if os.environ.get("MONTAGE_INITIAL_RECIPE"):
        print(f"  Import recipe: {os.environ['MONTAGE_INITIAL_RECIPE']}")
    print("  Close this window to stop the app server.")
    print("  Zamknij to okno, aby wylaczyc serwer aplikacji.")
    print("=" * 60)

    no_browser = args.no_browser or os.environ.get("MONTAGE_NO_BROWSER") == "1"
    if not no_browser:
        threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()

    config = uvicorn.Config(fastapi_app, host=args.host, port=port, log_level="warning")
    server = uvicorn.Server(config)
    fastapi_app.state.server_port = port
    fastapi_app.state.request_shutdown = lambda: setattr(server, "should_exit", True)

    try:
        server.run()
    finally:
        _cleanup_port_file()


def main() -> None:
    if not _is_running_in_venv():
        _bootstrap_venv_and_reexec()
        return

    parser = argparse.ArgumentParser(description="Video Montage Studio — local server launcher")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--import-dir",
        default=None,
        help="Optional initial folder with video clips to pre-load (passed via MONTAGE_INITIAL_DIR).",
    )
    parser.add_argument(
        "--import-recipe",
        default=None,
        help="Optional initial .ecmix recipe file to load on startup (passed via MONTAGE_INITIAL_RECIPE).",
    )
    args, _ = parser.parse_known_args()
    _launch_server(args)


if __name__ == "__main__":
    main()
