"""Narzędzia do wykrywania FFmpeg/FFprobe, analizy plików multimedialnych i generowania miniatur."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".ts", ".mts", ".wmv", ".flv"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma"}

# Ukryj okno konsoli przy uruchamianiu podprocesów na Windows
SUBPROCESS_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _candidate_bin_dirs() -> list[Path]:
    dirs: list[Path] = [BASE_DIR / "bin"]
    exe_ext = ".exe" if os.name == "nt" else ""
    # Sprawdź ewentualne sąsiednie katalogi z podfolderem bin/
    try:
        for sibling in BASE_DIR.parent.iterdir():
            if sibling.is_dir():
                cand = sibling / "bin"
                if cand not in dirs and (cand / f"ffmpeg{exe_ext}").is_file():
                    dirs.append(cand)
    except OSError:
        pass

    if os.name == "nt":
        dirs.extend([
            Path(r"C:\ffmpeg\bin"),
            Path(r"C:\Program Files\ffmpeg\bin"),
            Path(r"C:\Program Files\ShareX"),
        ])
    return dirs


@lru_cache(maxsize=1)
def find_ffmpeg_binaries() -> tuple[str, str]:
    """Zwraca ścieżki (ffmpeg_path, ffprobe_path). W razie braku pobiera automatycznie przez static-ffmpeg."""
    env_ffmpeg = os.environ.get("FFMPEG_PATH")
    env_ffprobe = os.environ.get("FFPROBE_PATH")

    ffmpeg_path: str | None = env_ffmpeg if env_ffmpeg and Path(env_ffmpeg).is_file() else None
    ffprobe_path: str | None = env_ffprobe if env_ffprobe and Path(env_ffprobe).is_file() else None

    exe_ext = ".exe" if os.name == "nt" else ""

    if not ffmpeg_path or not ffprobe_path:
        for d in _candidate_bin_dirs():
            if not ffmpeg_path and (d / f"ffmpeg{exe_ext}").is_file():
                ffmpeg_path = str(d / f"ffmpeg{exe_ext}")
            if not ffprobe_path and (d / f"ffprobe{exe_ext}").is_file():
                ffprobe_path = str(d / f"ffprobe{exe_ext}")
            if ffmpeg_path and ffprobe_path:
                break

    if not ffmpeg_path:
        ffmpeg_path = shutil.which("ffmpeg")
    if not ffprobe_path:
        ffprobe_path = shutil.which("ffprobe")

    # Jeśli mamy ffmpeg ale brak ffprobe obok, spróbuj szukać ffprobe w tym samym folderze
    if ffmpeg_path and not ffprobe_path:
        sibling_probe = Path(ffmpeg_path).parent / f"ffprobe{exe_ext}"
        if sibling_probe.is_file():
            ffprobe_path = str(sibling_probe)

    # Automatyczny fallback: static-ffmpeg (pobiera gotowe binarki raz dla Windows/macOS/Linux)
    if not ffmpeg_path or not ffprobe_path:
        try:
            from static_ffmpeg.run import get_or_fetch_platform_executables_else_raise

            sf_ffmpeg, sf_ffprobe = get_or_fetch_platform_executables_else_raise()
            ffmpeg_path = ffmpeg_path or sf_ffmpeg
            ffprobe_path = ffprobe_path or sf_ffprobe
        except Exception:
            pass

    if not ffmpeg_path:
        raise RuntimeError(
            "FFmpeg not found. Install FFmpeg to PATH, place binaries in 'bin/', or run: pip install static-ffmpeg"
        )
    if not ffprobe_path:
        raise RuntimeError(
            "FFprobe not found. Place ffprobe next to ffmpeg or install static-ffmpeg."
        )

    return ffmpeg_path, ffprobe_path


def get_ffmpeg_version() -> str:
    try:
        ffmpeg_path, _ = find_ffmpeg_binaries()
        proc = subprocess.run(
            [ffmpeg_path, "-version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            creationflags=SUBPROCESS_FLAGS,
        )
        first_line = (proc.stdout or "").splitlines()[0] if proc.stdout else "FFmpeg"
        return first_line.strip()
    except Exception as exc:
        return f"Brak FFmpeg ({exc})"


def _parse_fps(rate_str: str | None) -> float:
    if not rate_str or rate_str in ("0/0", "N/A"):
        return 30.0
    if "/" in rate_str:
        num_s, den_s = rate_str.split("/", 1)
        try:
            num, den = float(num_s), float(den_s)
            if den > 0 and num > 0:
                val = num / den
                if 1.0 <= val <= 240.0:
                    return round(val, 3)
        except ValueError:
            pass
    try:
        val = float(rate_str)
        if 1.0 <= val <= 240.0:
            return round(val, 3)
    except ValueError:
        pass
    return 30.0


def _extract_rotation(video_stream: dict[str, Any]) -> int:
    tags = video_stream.get("tags") or {}
    if "rotate" in tags:
        try:
            return int(float(tags["rotate"])) % 360
        except (ValueError, TypeError):
            pass
    for side_data in video_stream.get("side_data_list") or []:
        if "rotation" in side_data:
            try:
                return int(float(side_data["rotation"])) % 360
            except (ValueError, TypeError):
                pass
    return 0


def probe_video(path: Path) -> dict[str, Any]:
    """Pobiera metadane pliku wideo za pomocą ffprobe."""
    _, ffprobe_path = find_ffmpeg_binaries()
    cmd = [
        ffprobe_path,
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        creationflags=SUBPROCESS_FLAGS,
    )
    if proc.returncode != 0:
        raise ValueError(f"Nie udało się odczytać pliku wideo: {path.name}")

    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams") or []
    fmt = data.get("format") or {}

    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v_stream:
        raise ValueError(f"Plik '{path.name}' nie zawiera strumienia wideo.")

    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    width = int(v_stream.get("width") or 0)
    height = int(v_stream.get("height") or 0)
    rotation = _extract_rotation(v_stream)
    if rotation in (90, 270):
        width, height = height, width

    duration = 0.0
    for candidate in (v_stream.get("duration"), fmt.get("duration")):
        if candidate is not None:
            try:
                val = float(candidate)
                if val > 0:
                    duration = val
                    break
            except (ValueError, TypeError):
                pass

    fps = _parse_fps(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate"))
    file_size = path.stat().st_size if path.exists() else int(fmt.get("size") or 0)

    return {
        "duration": round(duration, 3),
        "width": width,
        "height": height,
        "fps": fps,
        "has_audio": a_stream is not None,
        "codec": str(v_stream.get("codec_name") or ""),
        "size": file_size,
    }


def probe_audio(path: Path) -> dict[str, Any]:
    """Pobiera metadane pliku audio za pomocą ffprobe."""
    _, ffprobe_path = find_ffmpeg_binaries()
    cmd = [
        ffprobe_path,
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        creationflags=SUBPROCESS_FLAGS,
    )
    if proc.returncode != 0:
        raise ValueError(f"Nie udało się odczytać pliku audio: {path.name}")

    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams") or []
    fmt = data.get("format") or {}

    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not a_stream:
        raise ValueError(f"Plik '{path.name}' nie zawiera strumienia audio.")

    duration = 0.0
    for candidate in (fmt.get("duration"), a_stream.get("duration")):
        if candidate is not None:
            try:
                val = float(candidate)
                if val > 0:
                    duration = val
                    break
            except (ValueError, TypeError):
                pass

    file_size = path.stat().st_size if path.exists() else int(fmt.get("size") or 0)

    return {
        "duration": round(duration, 3),
        "sample_rate": int(a_stream.get("sample_rate") or 48000),
        "channels": int(a_stream.get("channels") or 2),
        "codec": str(a_stream.get("codec_name") or ""),
        "size": file_size,
    }


def generate_thumbnail(video_path: Path, thumb_path: Path, duration: float = 0.0) -> bool:
    """Generuje lekką miniaturę JPEG z pliku wideo."""
    ffmpeg_path, _ = find_ffmpeg_binaries()
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    seek_time = min(1.0, max(0.0, duration * 0.2)) if duration > 0.5 else 0.0

    cmd = [
        ffmpeg_path,
        "-y",
        "-ss", f"{seek_time:.3f}",
        "-i", str(video_path),
        "-frames:v", "1",
        "-vf", "scale=360:-2",
        "-q:v", "4",
        str(thumb_path),
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        timeout=20,
        creationflags=SUBPROCESS_FLAGS,
    )
    if proc.returncode == 0 and thumb_path.exists() and thumb_path.stat().st_size > 0:
        return True

    # Fallback od klatki 0
    if seek_time > 0:
        cmd[3] = "0"
        proc = subprocess.run(
            cmd,
            capture_output=True,
            timeout=20,
            creationflags=SUBPROCESS_FLAGS,
        )
        return proc.returncode == 0 and thumb_path.exists() and thumb_path.stat().st_size > 0
    return False
