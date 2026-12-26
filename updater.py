"""Self-contained, stdlib-only auto-updater for Video Montage Studio.

Design principles:
- Zero third-party dependencies (pure Python stdlib) so it works even if ``.venv``
  is minimal or during emergency CLI recovery (``UPDATE.bat``).
- 100% opt-out & offline-safe: short timeouts, silent failure on background checks,
  user preference stored locally in ``workspace/update_state.json``.
- Non-destructive by design: never touches ``workspace/``, ``output/``, ``.venv/``,
  ``.tools/``, ``bin/``, ``.git/``, or user project files (``*.ecmix``).
- Integrity & rollback: verifies SHA-256 when published alongside the release ZIP,
  protects against Zip Slip, backs up replaced code files into ``.update_backup/``,
  and automatically rolls back if file replacement fails.
- Safe Windows self-replacement: runs a detached Python helper script after the
  server process exits so even ``START.bat`` can be updated cleanly without batch
  offset corruption.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable

import version as app_meta

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_CACHE_TTL_SEC = 12 * 3600  # 12 hours
HTTP_TIMEOUT_SEC = 4.5
DOWNLOAD_TIMEOUT_SEC = 45.0
MAX_BACKUPS_TO_KEEP = 2

# Top-level entries that must NEVER be overwritten or deleted by an update.
PROTECTED_TOP_LEVEL: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        ".tools",
        "venv",
        "bin",
        "workspace",
        "output",
        "dist",
        ".update_backup",
        ".studio_port.json",
        ".studio_handoff.json",
        "__pycache__",
    }
)

PROTECTED_SUFFIXES: frozenset[str] = frozenset({".ecmix"})

_state_lock = threading.RLock()
_job_lock = threading.RLock()

_update_job: dict[str, Any] = {
    "status": "idle",  # idle | running | restarting | done | error
    "stage": "idle",
    "progress": 0,
    "message": "",
    "error": "",
    "target_version": "",
    "sha256_verified": False,
    "started_at": 0.0,
}


# ─── Version Parsing & Comparison ─────────────────────────────────────────────


_SEMVER_RE = re.compile(
    r"^\s*v?(?P<major>\d+)\.(?P<minor>\d+)(?:\.(?P<patch>\d+))?(?:-(?P<pre>[0-9A-Za-z.-]+))?"
)


def normalize_version(raw: str) -> str:
    text = (raw or "").strip()
    if text.lower().startswith("v") and len(text) > 1 and text[1].isdigit():
        text = text[1:]
    return text


def parse_version(raw: str) -> tuple[int, int, int, int, str]:
    """Return a sortable tuple: (major, minor, patch, is_stable, prerelease).

    Stable releases sort higher than pre-releases of the same numeric version
    (e.g. ``2.1.0`` > ``2.1.0-rc1``).
    """
    match = _SEMVER_RE.match(raw or "")
    if not match:
        return (0, 0, 0, 0, raw or "")
    major = int(match.group("major"))
    minor = int(match.group("minor"))
    patch = int(match.group("patch") or 0)
    pre = match.group("pre") or ""
    is_stable = 0 if pre else 1
    return (major, minor, patch, is_stable, pre)


def is_newer_version(candidate: str, current: str | None = None) -> bool:
    cur = current if current is not None else app_meta.APP_VERSION
    return parse_version(candidate) > parse_version(cur)


# ─── Local State & Environment Inspection ─────────────────────────────────────


def _workspace_dir(base_dir: Path = BASE_DIR) -> Path:
    d = base_dir / "workspace"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _state_file(base_dir: Path = BASE_DIR) -> Path:
    return _workspace_dir(base_dir) / "update_state.json"


def _default_state() -> dict[str, Any]:
    return {
        "auto_check": True,
        "skipped_version": "",
        "last_checked_at": 0.0,
        "cached_release": None,
        "last_error": "",
    }


def _load_state(base_dir: Path = BASE_DIR) -> dict[str, Any]:
    with _state_lock:
        path = _state_file(base_dir)
        data = _default_state()
        if path.is_file():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data.update(loaded)
            except Exception:
                pass
        return data


def _save_state(state: dict[str, Any], base_dir: Path = BASE_DIR) -> None:
    with _state_lock:
        path = _state_file(base_dir)
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(path)
        except OSError:
            pass


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def detect_install_mode(base_dir: Path = BASE_DIR) -> dict[str, Any]:
    """Detect whether the app runs from a Release ZIP or a Git checkout."""
    git_dir = base_dir / ".git"
    if not git_dir.exists():
        return {
            "mode": "release_zip",
            "is_git": False,
            "git_dirty": False,
            "git_branch": "",
            "can_auto_update": True,
        }

    git_exe = shutil.which("git")
    branch = ""
    dirty = True
    if git_exe:
        try:
            res_br = subprocess.run(
                [git_exe, "-C", str(base_dir), "rev-parse", "--abbrev-ref", "HEAD"],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if res_br.returncode == 0:
                branch = res_br.stdout.strip()
            res_st = subprocess.run(
                [git_exe, "-C", str(base_dir), "status", "--porcelain"],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if res_st.returncode == 0:
                dirty = bool(res_st.stdout.strip())
        except Exception:
            dirty = True

    mode = "git_dirty" if dirty else "git_clean"
    return {
        "mode": mode,
        "is_git": True,
        "git_dirty": dirty,
        "git_branch": branch,
        "can_auto_update": (mode == "git_clean" and bool(git_exe)),
    }


def _build_http_request(url: str, accept: str = "application/vnd.github+json") -> urllib.request.Request:
    return urllib.request.Request(
        url,
        headers={
            "User-Agent": f"{app_meta.APP_SLUG}/{app_meta.APP_VERSION}",
            "Accept": accept,
        },
    )


def _select_release_assets(assets: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    zip_asset: dict[str, Any] | None = None
    sha_asset: dict[str, Any] | None = None

    prefix_low = app_meta.RELEASE_ASSET_PREFIX.lower()
    suffix_low = app_meta.RELEASE_ASSET_SUFFIX.lower()

    for asset in assets:
        name = str(asset.get("name") or "")
        low = name.lower()
        if low.endswith(suffix_low) and low.startswith(prefix_low):
            zip_asset = asset
            break

    if zip_asset is None:
        for asset in assets:
            name = str(asset.get("name") or "")
            if name.lower().endswith(".zip"):
                zip_asset = asset
                break

    zip_name_low = str(zip_asset.get("name") or "").lower() if zip_asset else ""
    for asset in assets:
        name = str(asset.get("name") or "")
        low = name.lower()
        if zip_name_low and low == f"{zip_name_low}.sha256":
            sha_asset = asset
            break
    if sha_asset is None:
        for asset in assets:
            name = str(asset.get("name") or "").lower()
            if name.endswith(".sha256") or "sha256" in name:
                sha_asset = asset
                break

    return zip_asset, sha_asset


def _fetch_latest_github_release() -> dict[str, Any]:
    api_url = f"https://api.github.com/repos/{app_meta.GITHUB_REPO}/releases/latest"
    req = _build_http_request(api_url)
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SEC) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise RuntimeError("Unexpected GitHub API response format.")

    tag_name = str(payload.get("tag_name") or "").strip()
    version_str = normalize_version(tag_name)
    if not version_str:
        raise RuntimeError("Latest GitHub release does not contain a tag_name.")

    assets = payload.get("assets") if isinstance(payload.get("assets"), list) else []
    zip_asset, sha_asset = _select_release_assets(assets)

    return {
        "tag_name": tag_name,
        "version": version_str,
        "name": str(payload.get("name") or tag_name).strip(),
        "body": str(payload.get("body") or "").strip(),
        "html_url": str(payload.get("html_url") or f"https://github.com/{app_meta.GITHUB_REPO}/releases").strip(),
        "published_at": str(payload.get("published_at") or "").strip(),
        "asset_name": str(zip_asset.get("name") or "") if zip_asset else "",
        "asset_url": str(zip_asset.get("browser_download_url") or "") if zip_asset else "",
        "asset_size": int(zip_asset.get("size") or 0) if zip_asset else 0,
        "sha256_url": str(sha_asset.get("browser_download_url") or "") if sha_asset else "",
        "sha256_name": str(sha_asset.get("name") or "") if sha_asset else "",
    }


def _format_status_response(state: dict[str, Any], base_dir: Path = BASE_DIR) -> dict[str, Any]:
    install = detect_install_mode(base_dir)
    release = state.get("cached_release") if isinstance(state.get("cached_release"), dict) else None
    latest_ver = str(release.get("version") or "") if release else ""
    update_available = bool(latest_ver and is_newer_version(latest_ver, app_meta.APP_VERSION))
    skipped = str(state.get("skipped_version") or "")
    is_skipped = bool(update_available and skipped and normalize_version(skipped) == normalize_version(latest_ver))

    with _job_lock:
        job_snapshot = dict(_update_job)

    return {
        "app_name": app_meta.APP_NAME,
        "current_version": app_meta.APP_VERSION,
        "github_repo": app_meta.GITHUB_REPO,
        "releases_url": f"https://github.com/{app_meta.GITHUB_REPO}/releases",
        "auto_check": bool(state.get("auto_check", True)),
        "skipped_version": skipped,
        "last_checked_at": float(state.get("last_checked_at") or 0.0),
        "last_error": str(state.get("last_error") or ""),
        "install_mode": install["mode"],
        "is_git": install["is_git"],
        "git_dirty": install["git_dirty"],
        "git_branch": install["git_branch"],
        "can_auto_update": install["can_auto_update"],
        "update_available": update_available,
        "badge_visible": bool(update_available and not is_skipped),
        "is_skipped": is_skipped,
        "latest": release,
        "job": job_snapshot,
    }


def get_update_status(base_dir: Path = BASE_DIR) -> dict[str, Any]:
    state = _load_state(base_dir)
    return _format_status_response(state, base_dir=base_dir)


def set_update_preferences(
    *,
    auto_check: bool | None = None,
    skipped_version: str | None = None,
    base_dir: Path = BASE_DIR,
) -> dict[str, Any]:
    state = _load_state(base_dir)
    if auto_check is not None:
        state["auto_check"] = bool(auto_check)
    if skipped_version is not None:
        state["skipped_version"] = normalize_version(skipped_version)
    _save_state(state, base_dir=base_dir)
    return _format_status_response(state, base_dir=base_dir)


def check_for_updates(
    *,
    force: bool = False,
    silent: bool = False,
    cache_ttl: int = DEFAULT_CACHE_TTL_SEC,
    base_dir: Path = BASE_DIR,
) -> dict[str, Any]:
    """Query GitHub Releases (respecting cache TTL and user opt-out)."""
    state = _load_state(base_dir)

    if not force and not state.get("auto_check", True):
        return _format_status_response(state, base_dir=base_dir)

    now = time.time()
    last_checked = float(state.get("last_checked_at") or 0.0)
    if not force and state.get("cached_release") and (now - last_checked) < cache_ttl:
        return _format_status_response(state, base_dir=base_dir)

    try:
        release = _fetch_latest_github_release()
        state["cached_release"] = release
        state["last_checked_at"] = now
        state["last_error"] = ""
        _save_state(state, base_dir=base_dir)
    except urllib.error.HTTPError as exc:
        msg = f"GitHub API HTTP {exc.code}"
        if exc.code == 403:
            msg = "GitHub API rate limit reached (HTTP 403). Try again later."
        elif exc.code == 404:
            msg = "No published GitHub releases found yet."
        if not silent:
            state["last_error"] = msg
            _save_state(state, base_dir=base_dir)
    except Exception as exc:
        if not silent:
            state["last_error"] = f"Offline / network error: {exc}"
            _save_state(state, base_dir=base_dir)

    return _format_status_response(state, base_dir=base_dir)


# ─── Download, Verification & Staging ─────────────────────────────────────────


def _set_job(**updates: Any) -> dict[str, Any]:
    with _job_lock:
        _update_job.update(updates)
        return dict(_update_job)


def get_update_job_status() -> dict[str, Any]:
    with _job_lock:
        return dict(_update_job)


def _download_file(url: str, dest: Path, on_progress: Callable[[int, int], None] | None = None) -> None:
    req = _build_http_request(url, accept="application/octet-stream")
    with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT_SEC) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        downloaded = 0
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                downloaded += len(chunk)
                if on_progress:
                    on_progress(downloaded, total)


def _parse_sha256_text(text: str, expected_filename: str = "") -> str:
    """Extract a 64-hex SHA-256 digest from standard ``sha256sum`` output."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    hex_re = re.compile(r"\b([0-9a-fA-F]{64})\b")
    target_low = expected_filename.lower()

    if target_low:
        for ln in lines:
            if target_low in ln.lower():
                m = hex_re.search(ln)
                if m:
                    return m.group(1).lower()

    for ln in lines:
        m = hex_re.search(ln)
        if m:
            return m.group(1).lower()
    return ""


def _safe_extract_zip(zip_path: Path, dest_dir: Path) -> Path:
    """Safely extract ZIP preventing path traversal (Zip Slip) and return content root."""
    dest_resolved = dest_dir.resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            member_path = (dest_resolved / member.filename).resolve()
            if member_path != dest_resolved and dest_resolved not in member_path.parents:
                raise RuntimeError(f"Blocked unsafe ZIP entry path: {member.filename}")
        zf.extractall(dest_resolved)

    entries = [p for p in dest_resolved.iterdir() if p.name != "__MACOSX"]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return dest_resolved


def _validate_extracted_root(src_root: Path) -> None:
    missing = [name for name in app_meta.ENTRY_REQUIRED_FILES if not (src_root / name).is_file()]
    if missing:
        raise RuntimeError(f"Release archive is incomplete (missing: {', '.join(missing)}).")


def prepare_release_staging(
    release: dict[str, Any],
    *,
    base_dir: Path = BASE_DIR,
    on_stage: Callable[[str, int, str], None] | None = None,
) -> dict[str, Any]:
    """Download, verify, and unpack a GitHub Release ZIP into workspace/_update_staging."""
    asset_url = str(release.get("asset_url") or "").strip()
    asset_name = str(release.get("asset_name") or "release.zip").strip()
    sha_url = str(release.get("sha256_url") or "").strip()
    target_ver = str(release.get("version") or "latest").strip()

    if not asset_url:
        raise RuntimeError("This GitHub release does not include a downloadable ZIP archive.")

    staging_root = _workspace_dir(base_dir) / "_update_staging"
    if staging_root.exists():
        shutil.rmtree(staging_root, ignore_errors=True)
    staging_root.mkdir(parents=True, exist_ok=True)

    zip_path = staging_root / asset_name

    def _emit(stage: str, pct: int, msg: str) -> None:
        if on_stage:
            on_stage(stage, pct, msg)

    _emit("downloading", 10, f"Downloading {asset_name}...")

    def _dl_progress(done: int, total: int) -> None:
        if total > 0:
            pct = 10 + int(min(1.0, done / total) * 50)
        else:
            pct = 35
        _emit("downloading", pct, f"Downloading {asset_name}...")

    _download_file(asset_url, zip_path, on_progress=_dl_progress)

    sha256_verified = False
    actual_sha = compute_file_sha256(zip_path)
    if sha_url:
        _emit("verifying", 65, "Verifying SHA-256 checksum...")
        sha_path = staging_root / "release.sha256"
        _download_file(sha_url, sha_path)
        expected_sha = _parse_sha256_text(sha_path.read_text(encoding="utf-8", errors="replace"), asset_name)
        if not expected_sha:
            raise RuntimeError("Published .sha256 file did not contain a valid SHA-256 hash.")
        if actual_sha != expected_sha:
            raise RuntimeError(
                f"SHA-256 verification failed! Expected {expected_sha[:16]}..., got {actual_sha[:16]}..."
            )
        sha256_verified = True
    else:
        _emit("verifying", 65, "Checking archive integrity...")

    _emit("extracting", 78, "Extracting update files...")
    extract_dir = staging_root / "extracted"
    src_root = _safe_extract_zip(zip_path, extract_dir)
    _validate_extracted_root(src_root)

    _emit("staging", 90, "Preparing safe swap...")
    return {
        "staging_root": staging_root,
        "src_root": src_root,
        "target_version": target_ver,
        "sha256": actual_sha,
        "sha256_verified": sha256_verified,
    }


# ─── Detached Helper Script (Safe Swap + Backup + Rollback + Restart) ─────────


_APPLY_HELPER_TEMPLATE = r'''"""Detached update applier generated by updater.py."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


def _log(log_path: Path, message: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {message}\n"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        pass


def _wait_for_pid_exit(pid: int, timeout_sec: float = 25.0) -> None:
    if pid <= 0:
        return
    deadline = time.time() + timeout_sec
    if os.name == "nt":
        import ctypes

        SYNCHRONIZE = 0x00100000
        handle = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, int(pid))
        if handle:
            try:
                ms = int(max(1.0, timeout_sec) * 1000)
                ctypes.windll.kernel32.WaitForSingleObject(handle, ms)
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        time.sleep(0.6)
        return

    while time.time() < deadline:
        try:
            os.kill(pid, 0)
        except OSError:
            break
        time.sleep(0.25)
    time.sleep(0.4)


def _sha256_or_empty(path: Path) -> str:
    if not path.is_file():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _prune_old_backups(backup_root: Path, keep: int) -> None:
    if not backup_root.is_dir():
        return
    dirs = sorted(
        [d for d in backup_root.iterdir() if d.is_dir()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for old in dirs[keep:]:
        shutil.rmtree(old, ignore_errors=True)


def _apply_files(
    src_root: Path,
    base_dir: Path,
    backup_dir: Path,
    protected_top: set[str],
    protected_suffixes: set[str],
    log_path: Path,
) -> None:
    copied_rel: list[Path] = []
    backed_up_rel: list[Path] = []

    try:
        for item in src_root.rglob("*"):
            rel = item.relative_to(src_root)
            if not rel.parts:
                continue
            if rel.parts[0] in protected_top:
                continue
            if item.suffix.lower() in protected_suffixes:
                continue
            if item.is_dir():
                (base_dir / rel).mkdir(parents=True, exist_ok=True)
                continue

            dest = base_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                bkp = backup_dir / rel
                bkp.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, bkp)
                backed_up_rel.append(rel)

            # Retry briefly in case antivirus / OS handle is releasing the file
            last_exc: Exception | None = None
            for attempt in range(8):
                try:
                    shutil.copy2(item, dest)
                    last_exc = None
                    break
                except OSError as exc:
                    last_exc = exc
                    time.sleep(0.35 * (attempt + 1))
            if last_exc is not None:
                raise last_exc
            copied_rel.append(rel)
    except Exception as exc:
        _log(log_path, f"ERROR during apply: {exc}. Rolling back...")
        for rel in copied_rel:
            if rel not in backed_up_rel:
                try:
                    (base_dir / rel).unlink(missing_ok=True)
                except OSError:
                    pass
        for rel in backed_up_rel:
            bkp = backup_dir / rel
            dest = base_dir / rel
            if bkp.is_file():
                try:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(bkp, dest)
                except OSError:
                    pass
        raise


def _relaunch_app(manifest: dict, base_dir: Path, log_path: Path) -> None:
    env = os.environ.copy()
    port = int(manifest.get("port") or 0)
    port_env = manifest.get("port_env_var") or "MONTAGE_PORT"
    no_browser_env = manifest.get("no_browser_env_var") or "MONTAGE_NO_BROWSER"
    if port > 0:
        env[port_env] = str(port)
    if not manifest.get("reopen_browser", True):
        env[no_browser_env] = "1"
    else:
        env.pop(no_browser_env, None)

    if os.name == "nt":
        launcher = base_dir / (manifest.get("launcher_win") or "START.bat")
        if launcher.is_file():
            _log(log_path, f"Launching {launcher.name} (port={port}, reopen_browser={manifest.get('reopen_browser')})")
            subprocess.Popen(
                ["cmd.exe", "/c", str(launcher)],
                cwd=str(base_dir),
                env=env,
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
            return
    else:
        launcher = base_dir / (manifest.get("launcher_unix") or "start.sh")
        if launcher.is_file():
            try:
                launcher.chmod(launcher.stat().st_mode | 0o111)
            except OSError:
                pass
            _log(log_path, f"Launching {launcher.name}")
            subprocess.Popen(
                ["bash", str(launcher)],
                cwd=str(base_dir),
                env=env,
                start_new_session=True,
            )
            return

    run_py = base_dir / "run.py"
    if run_py.is_file():
        subprocess.Popen([sys.executable, str(run_py)], cwd=str(base_dir), env=env)


def main() -> int:
    if len(sys.argv) < 2:
        return 2
    manifest_path = Path(sys.argv[1]).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    base_dir = Path(manifest["base_dir"]).resolve()
    src_root = Path(manifest["src_root"]).resolve()
    staging_root = Path(manifest["staging_root"]).resolve()
    log_path = base_dir / "workspace" / "update_last.log"

    _log(
        log_path,
        f"Starting update {manifest.get('old_version')} -> {manifest.get('target_version')} (parent PID={manifest.get('wait_pid')})",
    )
    _wait_for_pid_exit(int(manifest.get("wait_pid") or 0))

    req_before = _sha256_or_empty(base_dir / "requirements.txt")
    backup_root = base_dir / ".update_backup"
    stamp = time.strftime("%Y%m%d_%H%M%S")
    old_ver = str(manifest.get("old_version") or "prev").replace("/", "_")
    backup_dir = backup_root / f"v{old_ver}_{stamp}"
    backup_dir.mkdir(parents=True, exist_ok=True)

    protected_top = set(manifest.get("protected_top") or [])
    protected_suffixes = set(manifest.get("protected_suffixes") or [])

    try:
        _apply_files(src_root, base_dir, backup_dir, protected_top, protected_suffixes, log_path)
    except Exception as exc:
        _log(log_path, f"Update FAILED and rolled back: {exc}")
        if manifest.get("relaunch", True):
            _relaunch_app(manifest, base_dir, log_path)
        return 1

    req_after = _sha256_or_empty(base_dir / "requirements.txt")
    if req_after and req_after != req_before:
        _log(log_path, "requirements.txt changed — invalidating .venv dependency markers.")
        for marker in (".deps_installed_v3", ".deps_req_sha256"):
            try:
                (base_dir / ".venv" / marker).unlink(missing_ok=True)
            except OSError:
                pass

    _prune_old_backups(backup_root, int(manifest.get("max_backups") or 2))

    # Refresh cached update state so UI immediately knows update succeeded
    state_path = base_dir / "workspace" / "update_state.json"
    if state_path.is_file():
        try:
            st = json.loads(state_path.read_text(encoding="utf-8"))
            st["last_error"] = ""
            st["skipped_version"] = ""
            state_path.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    _log(log_path, f"Update to v{manifest.get('target_version')} applied cleanly.")

    if manifest.get("relaunch", True):
        _relaunch_app(manifest, base_dir, log_path)

    # Best-effort cleanup of extracted staging folder (keep script until process exits)
    try:
        extracted = staging_root / "extracted"
        if extracted.exists():
            shutil.rmtree(extracted, ignore_errors=True)
        for z in staging_root.glob("*.zip"):
            z.unlink(missing_ok=True)
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def _spawn_apply_helper(
    staging: dict[str, Any],
    *,
    base_dir: Path = BASE_DIR,
    wait_pid: int = 0,
    port: int = 0,
    reopen_browser: bool = False,
    relaunch: bool = True,
) -> Path:
    staging_root = Path(staging["staging_root"])
    helper_path = staging_root / "apply_update.py"
    manifest_path = staging_root / "apply_manifest.json"

    manifest = {
        "base_dir": str(base_dir.resolve()),
        "src_root": str(Path(staging["src_root"]).resolve()),
        "staging_root": str(staging_root.resolve()),
        "old_version": app_meta.APP_VERSION,
        "target_version": staging["target_version"],
        "wait_pid": int(wait_pid),
        "port": int(port),
        "reopen_browser": bool(reopen_browser),
        "relaunch": bool(relaunch),
        "protected_top": sorted(PROTECTED_TOP_LEVEL),
        "protected_suffixes": sorted(PROTECTED_SUFFIXES),
        "max_backups": MAX_BACKUPS_TO_KEEP,
        "launcher_win": app_meta.LAUNCHER_SCRIPT_WIN,
        "launcher_unix": app_meta.LAUNCHER_SCRIPT_UNIX,
        "port_env_var": app_meta.PORT_ENV_VAR,
        "no_browser_env_var": app_meta.NO_BROWSER_ENV_VAR,
    }

    helper_path.write_text(_APPLY_HELPER_TEMPLATE, encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    popen_kwargs: dict[str, Any] = {
        "cwd": str(staging_root),
        "close_fds": True,
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = (
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        )
    else:
        popen_kwargs["start_new_session"] = True

    subprocess.Popen([sys.executable, str(helper_path), str(manifest_path)], **popen_kwargs)
    return helper_path


def _apply_git_fast_forward(base_dir: Path = BASE_DIR) -> dict[str, Any]:
    git_exe = shutil.which("git")
    if not git_exe:
        raise RuntimeError("Git executable not found in PATH.")

    install = detect_install_mode(base_dir)
    if install["git_dirty"]:
        raise RuntimeError(
            "Local uncommitted Git changes detected. Commit or stash them, then run `git pull` manually."
        )

    req_before = compute_file_sha256(base_dir / "requirements.txt") if (base_dir / "requirements.txt").is_file() else ""

    fetch = subprocess.run(
        [git_exe, "-C", str(base_dir), "fetch", "--tags", "origin"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if fetch.returncode != 0:
        raise RuntimeError(fetch.stderr.strip() or "git fetch failed.")

    pull = subprocess.run(
        [git_exe, "-C", str(base_dir), "pull", "--ff-only"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if pull.returncode != 0:
        raise RuntimeError(pull.stderr.strip() or "git pull --ff-only failed.")

    req_after = compute_file_sha256(base_dir / "requirements.txt") if (base_dir / "requirements.txt").is_file() else ""
    if req_after and req_after != req_before:
        for marker in (".deps_installed_v3", ".deps_req_sha256"):
            (base_dir / ".venv" / marker).unlink(missing_ok=True)

    return {"stdout": pull.stdout.strip(), "requirements_changed": req_after != req_before}


def _spawn_simple_relaunch(
    *,
    base_dir: Path = BASE_DIR,
    wait_pid: int = 0,
    port: int = 0,
    reopen_browser: bool = False,
) -> None:
    staging_root = _workspace_dir(base_dir) / "_update_staging"
    staging_root.mkdir(parents=True, exist_ok=True)
    relaunch_script = staging_root / "relaunch_only.py"
    code = (
        "import os, subprocess, sys, time\n"
        "from pathlib import Path\n"
        f"pid = {int(wait_pid)}\n"
        "if pid > 0:\n"
        "    if os.name == 'nt':\n"
        "        import ctypes\n"
        "        h = ctypes.windll.kernel32.OpenProcess(0x00100000, False, pid)\n"
        "        if h:\n"
        "            ctypes.windll.kernel32.WaitForSingleObject(h, 20000)\n"
        "            ctypes.windll.kernel32.CloseHandle(h)\n"
        "    else:\n"
        "        for _ in range(80):\n"
        "            try:\n"
        "                os.kill(pid, 0)\n"
        "                time.sleep(0.25)\n"
        "            except OSError:\n"
        "                break\n"
        "time.sleep(0.5)\n"
        f"base = Path({str(base_dir.resolve())!r})\n"
        "env = os.environ.copy()\n"
        + (f"env[{app_meta.PORT_ENV_VAR!r}] = {str(port)!r}\n" if port > 0 else "")
        + (
            f"env[{app_meta.NO_BROWSER_ENV_VAR!r}] = '1'\n"
            if not reopen_browser
            else f"env.pop({app_meta.NO_BROWSER_ENV_VAR!r}, None)\n"
        )
        + "if os.name == 'nt':\n"
        f"    subprocess.Popen(['cmd.exe', '/c', str(base / {app_meta.LAUNCHER_SCRIPT_WIN!r})], cwd=str(base), env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)\n"
        "else:\n"
        f"    subprocess.Popen(['bash', str(base / {app_meta.LAUNCHER_SCRIPT_UNIX!r})], cwd=str(base), env=env, start_new_session=True)\n"
    )
    relaunch_script.write_text(code, encoding="utf-8")

    popen_kwargs: dict[str, Any] = {"cwd": str(staging_root), "close_fds": True}
    if os.name == "nt":
        popen_kwargs["creationflags"] = (
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        )
    else:
        popen_kwargs["start_new_session"] = True
    subprocess.Popen([sys.executable, str(relaunch_script)], **popen_kwargs)


def start_update_job(
    *,
    current_port: int = 0,
    reopen_browser: bool = False,
    on_ready_to_restart: Callable[[], None] | None = None,
    base_dir: Path = BASE_DIR,
) -> dict[str, Any]:
    """Start an asynchronous update job (used by the FastAPI endpoint)."""
    with _job_lock:
        if _update_job["status"] in ("running", "restarting"):
            return dict(_update_job)
        _update_job.update(
            {
                "status": "running",
                "stage": "checking",
                "progress": 5,
                "message": "Checking latest release...",
                "error": "",
                "target_version": "",
                "sha256_verified": False,
                "started_at": time.time(),
            }
        )

    def _worker() -> None:
        try:
            install = detect_install_mode(base_dir)
            if install["mode"] == "git_dirty":
                raise RuntimeError(
                    "Git repository has local uncommitted changes — auto-update is blocked to protect your work."
                )

            status = check_for_updates(force=True, silent=False, base_dir=base_dir)
            latest = status.get("latest")
            if not status.get("update_available") or not isinstance(latest, dict):
                _set_job(
                    status="done",
                    stage="up_to_date",
                    progress=100,
                    message=f"Already on latest version v{app_meta.APP_VERSION}.",
                )
                return

            target_ver = str(latest.get("version") or "")
            _set_job(target_version=target_ver)

            if install["mode"] == "git_clean":
                _set_job(stage="git_pull", progress=55, message="Running git pull --ff-only...")
                _apply_git_fast_forward(base_dir=base_dir)
                _set_job(
                    status="restarting",
                    stage="restarting",
                    progress=98,
                    message=f"Restarting into v{target_ver}...",
                )
                _spawn_simple_relaunch(
                    base_dir=base_dir,
                    wait_pid=os.getpid(),
                    port=current_port,
                    reopen_browser=reopen_browser,
                )
            else:
                staging = prepare_release_staging(
                    latest,
                    base_dir=base_dir,
                    on_stage=lambda st, pct, msg: _set_job(stage=st, progress=pct, message=msg),
                )
                _set_job(
                    status="restarting",
                    stage="restarting",
                    progress=98,
                    sha256_verified=bool(staging.get("sha256_verified")),
                    message=f"Applying v{target_ver} and restarting...",
                )
                _spawn_apply_helper(
                    staging,
                    base_dir=base_dir,
                    wait_pid=os.getpid(),
                    port=current_port,
                    reopen_browser=reopen_browser,
                    relaunch=True,
                )

            if on_ready_to_restart:
                threading.Timer(0.6, on_ready_to_restart).start()
        except Exception as exc:
            _set_job(
                status="error",
                stage="error",
                progress=0,
                error=str(exc),
                message=str(exc),
            )

    threading.Thread(target=_worker, daemon=True).start()
    return get_update_job_status()


def rollback_last_backup(base_dir: Path = BASE_DIR) -> str:
    """Restore code files from the most recent ``.update_backup/`` snapshot."""
    backup_root = base_dir / ".update_backup"
    if not backup_root.is_dir():
        raise RuntimeError("No update backup found in .update_backup/.")

    dirs = sorted(
        [d for d in backup_root.iterdir() if d.is_dir()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not dirs:
        raise RuntimeError("No backup snapshots found in .update_backup/.")

    latest_bkp = dirs[0]
    restored = 0
    for item in latest_bkp.rglob("*"):
        if item.is_dir():
            continue
        rel = item.relative_to(latest_bkp)
        if not rel.parts or rel.parts[0] in PROTECTED_TOP_LEVEL:
            continue
        dest = base_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, dest)
        restored += 1

    return f"Restored {restored} file(s) from {latest_bkp.name}."


# ─── Emergency / Standalone CLI (used by UPDATE.bat) ──────────────────────────


def run_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"{app_meta.APP_NAME} — Auto-Updater CLI")
    parser.add_argument("--check", action="store_true", help="Only check for updates and exit.")
    parser.add_argument("--yes", "-y", action="store_true", help="Install update without interactive prompt.")
    parser.add_argument("--rollback", action="store_true", help="Restore files from the most recent update backup.")
    parser.add_argument("--no-launch", action="store_true", help="Do not launch the app after updating.")
    args = parser.parse_args(argv)

    print("=" * 64)
    print(f"  {app_meta.APP_NAME} — Updater (v{app_meta.APP_VERSION})")
    print("=" * 64)

    if args.rollback:
        try:
            msg = rollback_last_backup()
            print(f"[OK] {msg}")
            return 0
        except Exception as exc:
            print(f"[ERROR] Rollback failed: {exc}")
            return 1

    status = check_for_updates(force=True, silent=False)
    if status.get("last_error"):
        print(f"[ERROR] {status['last_error']}")
        return 1

    latest = status.get("latest") or {}
    if not status.get("update_available"):
        print(f"[OK] You already have the latest version (v{app_meta.APP_VERSION}).")
        print(f"[OK] Masz juz najnowsza wersje (v{app_meta.APP_VERSION}).")
        return 0

    target_ver = latest.get("version", "")
    print(f"\n  New version available / Dostepna nowa wersja: v{app_meta.APP_VERSION} -> v{target_ver}")
    print(f"  Release URL: {latest.get('html_url', '')}")
    if latest.get("body"):
        preview_lines = latest["body"].splitlines()[:12]
        print("\n  Changes / Zmiany:")
        for ln in preview_lines:
            print(f"    {ln}")

    if args.check:
        return 0

    mode = status.get("install_mode")
    if mode == "git_dirty":
        print("\n[WARN] Git checkout with uncommitted changes detected.")
        print("[WARN] Wykryto repozytorium Git z niezapisanymi zmianami — pomijam nadpisywanie.")
        print("       Use `git pull` manually after committing/stashing.")
        return 1

    if not args.yes:
        ans = input(f"\nInstall v{target_ver} now? / Zainstalowac v{target_ver} teraz? [y/N]: ").strip().lower()
        if ans not in ("y", "yes", "t", "tak"):
            print("Cancelled / Anulowano.")
            return 0

    try:
        if mode == "git_clean":
            print("\n[1/1] Running git pull --ff-only...")
            res = _apply_git_fast_forward()
            print(res.get("stdout") or "[OK] Updated via git pull.")
            if not args.no_launch:
                _spawn_simple_relaunch(wait_pid=0, port=0, reopen_browser=True)
            return 0

        staging = prepare_release_staging(
            latest,
            on_stage=lambda _st, pct, msg: print(f"  [{pct:3d}%] {msg}"),
        )
        sha_note = "verified" if staging["sha256_verified"] else "not published in release"
        print(f"  SHA-256: {staging['sha256'][:16]}... ({sha_note})")
        print("\nApplying update safely in background helper...")
        _spawn_apply_helper(
            staging,
            wait_pid=os.getpid(),
            port=0,
            reopen_browser=True,
            relaunch=not args.no_launch,
        )
        print("[OK] Update staged! Files are being replaced now.")
        print("[OK] Aktualizacja przygotowana — pliki sa podmieniane.")
        return 0
    except Exception as exc:
        print(f"\n[ERROR] Update failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(run_cli())
