"""Lokalna aplikacja webowa do montażu kompilacji wideo z przejściami, Impact FX, Kinetic Lyrics i podkładem muzycznym."""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from effects_engine import (
    EFFECT_COLORS,
    EFFECT_PRESETS,
    SFX_PRESETS,
    get_sfx_wav,
    parse_effects_list,
    render_clip_with_effects,
)
from ffmpeg_utils import (
    AUDIO_EXTENSIONS,
    BASE_DIR,
    VIDEO_EXTENSIONS,
    detect_hw_encoder,
    find_ffmpeg_binaries,
    generate_thumbnail,
    get_ffmpeg_version,
    probe_audio,
    probe_video,
)
from lyrics_engine import (
    LYRICS_COLORS,
    LYRICS_POSITIONS,
    LYRICS_STYLES,
    LyricsConfig,
    is_whisper_available,
    transcribe_music_lyrics,
)
from montage_engine import (
    TRANSITIONS,
    ClipInput,
    MontageConfig,
    RenderCancelled,
    RenderProgress,
    render_montage,
)
import music_dsp
import recipe_io
import updater
import version as app_meta
import win_dialogs

WORKSPACE_DIR = BASE_DIR / "workspace"
CLIPS_UPLOAD_DIR = WORKSPACE_DIR / "uploads" / "clips"
MUSIC_UPLOAD_DIR = WORKSPACE_DIR / "uploads" / "music"
THUMBS_DIR = WORKSPACE_DIR / "thumbs"
FX_PREVIEWS_DIR = WORKSPACE_DIR / "fx_previews"
OUTPUT_DIR = BASE_DIR / "output"
STATIC_DIR = BASE_DIR / "static"

for _d in (CLIPS_UPLOAD_DIR, MUSIC_UPLOAD_DIR, THUMBS_DIR, FX_PREVIEWS_DIR, OUTPUT_DIR, STATIC_DIR):
    _d.mkdir(parents=True, exist_ok=True)

VIDEO_MIME_TYPES: dict[str, str] = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".ts": "video/mp2t",
    ".mts": "video/mp2t",
    ".m2ts": "video/mp2t",
    ".wmv": "video/x-ms-wmv",
    ".flv": "video/x-flv",
}

AUDIO_MIME_TYPES: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".opus": "audio/opus",
    ".wma": "audio/x-ms-wma",
}

# Stan w pamięci sesji lokalnej
state_lock = threading.RLock()
autosave_lock = threading.Lock()
thumb_locks_guard = threading.Lock()
thumb_locks: dict[str, threading.Lock] = {}

clips_store: dict[str, dict[str, Any]] = {}
clip_order: list[str] = []
current_music: dict[str, Any] | None = None
session_settings: dict[str, Any] = {}
session_lyrics: dict[str, Any] = {}
session_music_config: dict[str, Any] = {}
render_jobs: dict[str, dict[str, Any]] = {}
lyrics_jobs: dict[str, dict[str, Any]] = {}
last_browse_dir: str | None = None
initial_dir_imported: bool = False


def _natural_sort_key(text: str) -> list[Any]:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", text)]


def _safe_filename(name: str, fallback: str = "plik") -> str:
    base = Path(name).name
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base).strip(" .")
    return cleaned or fallback


def _safe_output_name(name: str | None, lang: str = "pl") -> str:
    default_prefix = "compilation" if lang == "en" else "kompilacja"
    if not name or not name.strip():
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        return f"{default_prefix}_{stamp}.mp4"
    cleaned = _safe_filename(name.strip(), default_prefix)
    if not cleaned.lower().endswith(".mp4"):
        cleaned += ".mp4"
    return cleaned


def _guess_video_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in VIDEO_MIME_TYPES:
        return VIDEO_MIME_TYPES[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def _guess_audio_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in AUDIO_MIME_TYPES:
        return AUDIO_MIME_TYPES[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def _file_content_hash(path: Path) -> str:
    """Szybki content-hash pliku (rozmiar + pierwsze 64 KB + ostatnie 64 KB) do dyskowego cache miniatur."""
    chunk_size = 65536
    st = path.stat()
    size = st.st_size
    h = hashlib.sha1()
    h.update(f"{size}:{st.st_mtime_ns}".encode("ascii"))
    try:
        with path.open("rb") as f:
            if size <= chunk_size * 2:
                h.update(f.read())
            else:
                h.update(f.read(chunk_size))
                f.seek(max(0, size - chunk_size))
                h.update(f.read(chunk_size))
    except OSError:
        h.update(str(path).encode("utf-8", errors="ignore"))
    return h.hexdigest()[:16]


def _get_thumb_lock(content_hash: str) -> threading.Lock:
    with thumb_locks_guard:
        lock = thumb_locks.get(content_hash)
        if lock is None:
            lock = threading.Lock()
            thumb_locks[content_hash] = lock
        return lock


def _classify_render_stage(stage_text: str) -> tuple[str, dict[str, Any]]:
    """Mapuje tekst etapu z montage_engine na ustrukturyzowany stage_code + stage_params dla czystego i18n."""
    if not stage_text:
        return "processing", {}
    if stage_text.startswith("Uruchamianie FFmpeg"):
        return "starting", {}
    if stage_text.startswith("Przygotowywanie"):
        return "preparing", {}
    if stage_text.startswith("Gotowe") or stage_text.startswith("Kompilacja gotowa"):
        return "done", {}
    if stage_text.startswith("Błąd renderowania"):
        return "error", {}
    if "anulowane" in stage_text.lower():
        return "cancelled", {}
    if stage_text.startswith("Generowanie kinetycznych napisów"):
        return "lyrics", {}

    m = re.match(r"^Nakładanie efektów FX na klip (\d+)/(\d+)", stage_text)
    if m:
        return "fx_clip", {"index": int(m.group(1)), "total": int(m.group(2))}

    m = re.match(r"^Renderowanie kompilacji \((\d+) klip", stage_text)
    if m:
        return "render_single", {"count": int(m.group(1))}

    m = re.match(r"^Etap (\d+)/(\d+): łączenie paczki klipów (\d+)[–-](\d+)", stage_text)
    if m:
        return "render_batch", {
            "step": int(m.group(1)),
            "total_steps": int(m.group(2)),
            "from": int(m.group(3)),
            "to": int(m.group(4)),
        }

    m = re.match(r"^Etap (\d+)/(\d+): finalny montaż", stage_text)
    if m:
        return "render_final", {"step": int(m.group(1)), "total_steps": int(m.group(2))}

    return "custom", {"text": stage_text}


def _clip_public_dict(clip: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": clip["id"],
        "name": clip["name"],
        "duration": clip["duration"],
        "width": clip["width"],
        "height": clip["height"],
        "fps": clip["fps"],
        "has_audio": clip["has_audio"],
        "size": clip["size"],
        "source": "disk" if clip["is_external"] else "upload",
        "transition": clip.get("transition"),
        "effects": list(clip.get("effects") or []),
        "action_peak_sec": clip.get("action_peak_sec"),
        "action_reason": clip.get("action_reason"),
        "action_score": clip.get("action_score"),
        "has_thumb": True,
        "thumb_url": f"/api/clips/{clip['id']}/thumb?h={clip['content_hash']}",
        "stream_url": f"/api/clips/{clip['id']}/stream",
    }


def _music_public_dict(music: dict[str, Any] | None) -> dict[str, Any] | None:
    if not music:
        return None
    return {
        "id": music["id"],
        "name": music["name"],
        "duration": music["duration"],
        "size": music["size"],
        "codec": music["codec"],
        "source": "disk" if music.get("is_external") else "upload",
        "stream_url": f"/api/music/stream?v={music['id']}",
    }


def _read_handoff_manifest(directory: Path) -> dict[str, Any] | None:
    """Czyta opcjonalny plik .studio_handoff.json z folderu wyjściowego EventCut Studio."""
    manifest_path = directory / ".studio_handoff.json"
    if not manifest_path.is_file():
        return None
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(raw, dict):
        return None
    clips_list = raw.get("clips")
    if not isinstance(clips_list, list):
        return None

    by_path: dict[str, dict[str, Any]] = {}
    by_name: dict[str, dict[str, Any]] = {}
    for order_idx, entry in enumerate(clips_list):
        if not isinstance(entry, dict):
            continue
        peak_raw = entry.get("action_peak_sec")
        peak_val: float | None = None
        if peak_raw is not None:
            try:
                peak_val = round(max(0.0, float(peak_raw)), 3)
            except (TypeError, ValueError):
                peak_val = None
        score_raw = entry.get("action_score")
        score_val: float | None = None
        if score_raw is not None:
            try:
                score_val = round(float(score_raw), 3)
            except (TypeError, ValueError):
                score_val = None
        reason_raw = entry.get("action_reason")
        reason_val = str(reason_raw).strip() if reason_raw else None

        dna = {
            "action_peak_sec": peak_val,
            "action_reason": reason_val,
            "action_score": score_val,
            "order_idx": order_idx,
        }
        raw_p = entry.get("path")
        if raw_p:
            try:
                by_path[str(Path(str(raw_p)).resolve()).lower()] = dna
            except OSError:
                by_path[str(raw_p).lower()] = dna
        fname = entry.get("filename")
        if fname:
            by_name[str(fname).lower()] = dna

    return {
        "raw": raw,
        "by_path": by_path,
        "by_name": by_name,
        "path": manifest_path,
    }


def _get_latest_handoff(max_age_hours: float = 48.0) -> dict[str, Any]:
    """Sprawdza wskaźnik najnowszego eksportu EventCut Studio (%LOCALAPPDATA% lub ~)."""
    candidates: list[Path] = []
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.append(Path(local_app_data) / "StudioEcosystem" / "last_handoff.json")
    candidates.append(Path.home() / ".studio_handoff_latest.json")

    best_pointer: dict[str, Any] | None = None
    best_ts = -1.0
    for ptr_path in candidates:
        if not ptr_path.is_file():
            continue
        try:
            data = json.loads(ptr_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        ts = float(data.get("created_at") or ptr_path.stat().st_mtime)
        if ts > best_ts:
            best_ts = ts
            best_pointer = data

    if not best_pointer:
        return {"available": False}

    if time.time() - best_ts > max_age_hours * 3600.0:
        return {"available": False}

    out_dir_raw = str(best_pointer.get("output_dir") or "").strip()
    if not out_dir_raw:
        return {"available": False}
    out_dir = Path(out_dir_raw)
    if not out_dir.is_dir():
        return {"available": False}

    manifest = _read_handoff_manifest(out_dir)
    if not manifest:
        return {"available": False}

    existing_count = 0
    for entry in manifest["raw"].get("clips") or []:
        if not isinstance(entry, dict):
            continue
        p_raw = entry.get("path")
        fname = entry.get("filename")
        if p_raw and Path(str(p_raw)).is_file():
            existing_count += 1
        elif fname and (out_dir / str(fname)).is_file():
            existing_count += 1

    if existing_count <= 0:
        return {"available": False}

    return {
        "available": True,
        "output_dir": str(out_dir.resolve()),
        "clip_count": existing_count,
        "created_at": round(best_ts, 3),
        "source_app": str(best_pointer.get("source_app") or manifest["raw"].get("source_app") or "eventcut-studio"),
    }


def _probe_and_prepare_clip(
    file_path: Path,
    display_name: str,
    is_external: bool,
    action_dna: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Wykonuje ffprobe i wylicza content-hash bez blokującego generowania miniatury (miniatura powstaje leniwie)."""
    meta = probe_video(file_path)
    content_hash = _file_content_hash(file_path)
    clip_id = uuid.uuid4().hex[:12]
    thumb_path = THUMBS_DIR / f"{content_hash}.jpg"
    peak_sec = action_dna.get("action_peak_sec") if action_dna else None
    if peak_sec is not None and meta.get("duration", 0) > 0:
        peak_sec = round(min(max(0.0, float(peak_sec)), float(meta["duration"])), 3)
    return {
        "id": clip_id,
        "name": display_name,
        "path": file_path,
        "content_hash": content_hash,
        "thumb_path": thumb_path,
        "fx_preview_path": FX_PREVIEWS_DIR / f"{clip_id}.mp4",
        "is_external": is_external,
        "transition": None,
        "effects": [],
        "action_peak_sec": peak_sec,
        "action_reason": action_dna.get("action_reason") if action_dna else None,
        "action_score": action_dna.get("action_score") if action_dna else None,
        **meta,
    }


def _clear_clips_internal() -> int:
    with state_lock:
        to_remove = list(clips_store.values())
        clips_store.clear()
        clip_order.clear()

    for clip in to_remove:
        if not clip["is_external"] and clip["path"].exists():
            clip["path"].unlink(missing_ok=True)
        fx_prev = clip.get("fx_preview_path")
        if fx_prev and Path(fx_prev).exists():
            Path(fx_prev).unlink(missing_ok=True)
    return len(to_remove)


def _register_clips_parallel(
    items: list[tuple[Path, str, bool]] | list[tuple[Path, str, bool, dict[str, Any] | None]],
    replace: bool = False,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Równolegle analizuje (probe_video) listę plików wideo z zachowaniem wejściowej kolejności."""
    if not items:
        if replace:
            _clear_clips_internal()
        return [], []

    prepared: list[dict[str, Any] | None] = [None] * len(items)
    errors: list[str] = []

    def _work(idx: int, item: tuple[Any, ...]) -> tuple[int, dict[str, Any] | None, str | None]:
        fpath: Path = item[0]
        dname: str = item[1]
        is_ext: bool = item[2]
        action_dna: dict[str, Any] | None = item[3] if len(item) > 3 else None
        try:
            rec = _probe_and_prepare_clip(fpath, dname, is_ext, action_dna=action_dna)
            return idx, rec, None
        except Exception as exc:
            if not is_ext and fpath.exists():
                fpath.unlink(missing_ok=True)
            return idx, None, f"{dname}: {exc}"

    workers = max(1, min(4, len(items)))
    if workers == 1:
        for i, it in enumerate(items):
            idx, rec, err = _work(i, it)
            if rec is not None:
                prepared[idx] = rec
            elif err:
                errors.append(err)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_work, i, it) for i, it in enumerate(items)]
            for fut in futures:
                idx, rec, err = fut.result()
                if rec is not None:
                    prepared[idx] = rec
                elif err:
                    errors.append(err)

    if replace:
        _clear_clips_internal()

    added: list[dict[str, Any]] = []
    with state_lock:
        for rec in prepared:
            if rec is None:
                continue
            cid = rec["id"]
            clips_store[cid] = rec
            clip_order.append(cid)
            added.append(_clip_public_dict(rec))

    return added, errors


def _import_folder_paths(
    folder: Path,
    recursive: bool = False,
    replace: bool = False,
) -> tuple[list[dict[str, Any]], list[str], bool]:
    manifest = _read_handoff_manifest(folder)
    iterator = folder.rglob("*") if recursive else folder.iterdir()
    video_files = [
        p for p in iterator
        if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS
    ]

    def _lookup_dna(vf: Path) -> dict[str, Any] | None:
        if not manifest:
            return None
        try:
            key_p = str(vf.resolve()).lower()
        except OSError:
            key_p = str(vf).lower()
        return manifest["by_path"].get(key_p) or manifest["by_name"].get(vf.name.lower())

    if manifest:
        with_order: list[tuple[int, Path, dict[str, Any] | None]] = []
        others: list[Path] = []
        for vf in video_files:
            dna = _lookup_dna(vf)
            if dna is not None:
                with_order.append((int(dna["order_idx"]), vf, dna))
            else:
                others.append(vf)
        with_order.sort(key=lambda t: t[0])
        others.sort(key=lambda p: _natural_sort_key(p.name))
        items: list[tuple[Path, str, bool, dict[str, Any] | None]] = [
            (vf, vf.name, True, dna) for _, vf, dna in with_order
        ] + [(vf, vf.name, True, None) for vf in others]
    else:
        video_files.sort(key=lambda p: _natural_sort_key(p.name))
        items = [(vf, vf.name, True, None) for vf in video_files]

    added, errors = _register_clips_parallel(items, replace=replace)
    return added, errors, manifest is not None


def _list_output_files() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not OUTPUT_DIR.exists():
        return items
    for p in OUTPUT_DIR.iterdir():
        if p.is_file() and p.suffix.lower() == ".mp4":
            stat = p.stat()
            items.append({
                "filename": p.name,
                "size": stat.st_size,
                "modified": stat.st_mtime,
                "url": f"/api/outputs/{p.name}",
                "download_url": f"/api/outputs/{p.name}?download=1",
            })
    items.sort(key=lambda x: x["modified"], reverse=True)
    return items


def _get_initial_dir() -> Path | None:
    raw = os.environ.get("MONTAGE_INITIAL_DIR", "").strip().strip('"').strip("'")
    if not raw:
        return None
    p = Path(raw)
    return p if p.is_dir() else None


def _get_initial_recipe() -> Path | None:
    raw = os.environ.get("MONTAGE_INITIAL_RECIPE", "").strip().strip('"').strip("'")
    if not raw:
        return None
    p = Path(raw)
    return p if p.is_file() else None


def _build_current_recipe_dict(
    source: str = "gui",
    settings_override: dict[str, Any] | None = None,
    lyrics_override: dict[str, Any] | None = None,
    music_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    with state_lock:
        clips_payload: list[dict[str, Any]] = []
        for cid in clip_order:
            c = clips_store.get(cid)
            if not c or not Path(c["path"]).exists():
                continue
            clips_payload.append({
                "path": str(Path(c["path"]).resolve()),
                "transition": c.get("transition"),
                "effects": list(c.get("effects") or []),
                "action_peak_sec": c.get("action_peak_sec"),
                "action_reason": c.get("action_reason"),
                "action_score": c.get("action_score"),
            })

        music_cfg = dict(session_music_config)
        if isinstance(music_override, dict):
            music_cfg.update({k: v for k, v in music_override.items() if k != "path" and v is not None})
        music_cfg["path"] = (
            str(Path(current_music["path"]).resolve())
            if current_music and Path(current_music["path"]).exists()
            else None
        )

        settings_payload = dict(session_settings)
        if isinstance(settings_override, dict):
            settings_payload.update(settings_override)

        lyrics_payload = dict(session_lyrics)
        if isinstance(lyrics_override, dict):
            lyrics_payload.update(lyrics_override)

    return recipe_io.build_recipe_dict(
        clips=clips_payload,
        music=music_cfg,
        settings=settings_payload,
        lyrics=lyrics_payload,
        source=source,
    )


def _write_autosave_now() -> Path | None:
    try:
        recipe = _build_current_recipe_dict(source="autosave")
        autosave_path = recipe_io.get_autosave_path(WORKSPACE_DIR)
        with autosave_lock:
            return recipe_io.save_recipe(autosave_path, recipe)
    except Exception:
        return None


def _schedule_autosave_bg() -> None:
    threading.Thread(target=_write_autosave_now, daemon=True).start()


def _apply_recipe_dict(recipe: dict[str, Any]) -> dict[str, Any]:
    """Odtwarza stan sesji (klipy + FX/przejścia/Action DNA + muzyka + ustawienia + napisy) z obiektu .ecmix."""
    global current_music, session_settings, session_lyrics, session_music_config

    raw_clips = recipe.get("clips") or []
    valid_items: list[tuple[Path, str, bool, dict[str, Any] | None]] = []
    clip_extras: list[tuple[str | None, list[dict[str, Any]]]] = []

    for entry in raw_clips:
        if not isinstance(entry, dict):
            continue
        raw_p = str(entry.get("path") or "").strip()
        if not raw_p:
            continue
        p = Path(raw_p)
        if not p.is_file():
            continue
        dna = {
            "action_peak_sec": entry.get("action_peak_sec"),
            "action_reason": entry.get("action_reason"),
            "action_score": entry.get("action_score"),
        }
        valid_items.append((p, p.name, True, dna))
        clip_extras.append((entry.get("transition") or None, list(entry.get("effects") or [])))

    added, _ = _register_clips_parallel(valid_items, replace=True)

    with state_lock:
        for pub_clip, (trans, raw_fx) in zip(added, clip_extras):
            rec = clips_store.get(pub_clip["id"])
            if not rec:
                continue
            rec["transition"] = trans
            if raw_fx:
                parsed = parse_effects_list(raw_fx, clip_duration=float(rec["duration"]))
                rec["effects"] = [e.to_dict() for e in parsed]

        music_cfg = dict(recipe.get("music") or {})
        old_music = current_music
        new_music: dict[str, Any] | None = None
        m_path_raw = music_cfg.get("path")
        if m_path_raw:
            mp = Path(str(m_path_raw))
            if mp.is_file():
                try:
                    m_meta = probe_audio(mp)
                    new_music = {
                        "id": uuid.uuid4().hex[:10],
                        "name": mp.name,
                        "path": mp,
                        "is_external": True,
                        **m_meta,
                    }
                except Exception:
                    new_music = None
        current_music = new_music
        session_music_config = {k: v for k, v in music_cfg.items() if k != "path"}
        session_settings = dict(recipe.get("settings") or {})
        session_lyrics = dict(recipe.get("lyrics") or {})

        ordered_clips = [
            _clip_public_dict(clips_store[cid])
            for cid in clip_order
            if cid in clips_store and clips_store[cid]["path"].exists()
        ]
        music_pub = _music_public_dict(current_music)

    if old_music and not old_music.get("is_external") and old_music["path"].exists():
        if not new_music or old_music["path"] != new_music["path"]:
            old_music["path"].unlink(missing_ok=True)

    return {
        "clips": ordered_clips,
        "music": music_pub,
        "music_config": dict(session_music_config),
        "settings": dict(session_settings),
        "lyrics": dict(session_lyrics),
        "missing_files": list(recipe.get("missing_files") or []),
    }


def _cleanup_workspace_cache(max_age_days: int = 7, max_total_mb: int = 500) -> None:
    """Sprząta osierocone pliki tymczasowe starsze niż 7 dni lub przekraczające 500 MB (nigdy nie dotyka output/)."""
    cutoff = time.time() - max_age_days * 86400
    max_bytes = max_total_mb * 1024 * 1024
    cache_dirs = (CLIPS_UPLOAD_DIR, MUSIC_UPLOAD_DIR, FX_PREVIEWS_DIR, THUMBS_DIR)

    with state_lock:
        active_paths: set[Path] = set()
        for c in clips_store.values():
            try:
                active_paths.add(Path(c["path"]).resolve())
                active_paths.add(Path(c["thumb_path"]).resolve())
                if c.get("fx_preview_path"):
                    active_paths.add(Path(c["fx_preview_path"]).resolve())
            except OSError:
                pass
        if current_music and current_music.get("path"):
            try:
                active_paths.add(Path(current_music["path"]).resolve())
            except OSError:
                pass

    entries: list[tuple[float, int, Path]] = []
    total_size = 0

    for d in cache_dirs:
        if not d.is_dir():
            continue
        try:
            for p in d.iterdir():
                if not p.is_file():
                    continue
                try:
                    resolved = p.resolve()
                    if resolved in active_paths:
                        continue
                    st = p.stat()
                    if st.st_mtime < cutoff:
                        p.unlink(missing_ok=True)
                        continue
                    total_size += st.st_size
                    entries.append((st.st_mtime, st.st_size, p))
                except OSError:
                    continue
        except OSError:
            continue

    if total_size > max_bytes:
        entries.sort(key=lambda item: item[0])  # najstarsze pierwsze
        for _, fsize, p in entries:
            if total_size <= max_bytes:
                break
            try:
                p.unlink(missing_ok=True)
                total_size -= fsize
            except OSError:
                pass


def _startup_background_tasks() -> None:
    global initial_dir_imported, last_browse_dir
    try:
        _cleanup_workspace_cache(max_age_days=7, max_total_mb=500)
    except Exception:
        pass

    if initial_dir_imported:
        return
    initial_dir_imported = True

    # Priorytet 1: jawny projekt .ecmix (--import-recipe)
    init_recipe = _get_initial_recipe()
    if init_recipe:
        last_browse_dir = str(init_recipe.parent)
        try:
            loaded = recipe_io.load_recipe(init_recipe)
            _apply_recipe_dict(loaded)
            return
        except Exception:
            pass

    # Priorytet 2: jawny folder z klipami (--import-dir / Studio Handoff)
    init_dir = _get_initial_dir()
    if init_dir:
        last_browse_dir = str(init_dir)
        try:
            _import_folder_paths(init_dir, recursive=False)
            return
        except Exception:
            pass

    # Priorytet 3: ciche przywrócenie ostatniej sesji (workspace/last_session.ecmix)
    autosave_path = recipe_io.get_autosave_path(WORKSPACE_DIR)
    if autosave_path.is_file():
        try:
            loaded = recipe_io.load_recipe(autosave_path)
            _apply_recipe_dict(loaded)
        except Exception:
            pass


def _background_update_check() -> None:
    time.sleep(1.2)
    try:
        updater.check_for_updates(force=False, silent=True)
    except Exception:
        pass


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    threading.Thread(target=_startup_background_tasks, daemon=True).start()
    threading.Thread(target=_background_update_check, daemon=True).start()
    yield


app = FastAPI(title=app_meta.APP_NAME, version=app_meta.APP_VERSION, lifespan=_lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ─── Modele Pydantic ──────────────────────────────────────────────────────────


class ImportFolderRequest(BaseModel):
    folder_path: str
    recursive: bool = False


class HandoffImportRequest(BaseModel):
    directory: str
    replace: bool = True


class AutoFxPeaksRequest(BaseModel):
    preset: str = "super_impact"


class ProjectAutosaveRequest(BaseModel):
    settings: dict[str, Any] | None = None
    lyrics: dict[str, Any] | None = None
    music: dict[str, Any] | None = None


class ProjectSaveDialogRequest(BaseModel):
    settings: dict[str, Any] | None = None
    lyrics: dict[str, Any] | None = None
    music: dict[str, Any] | None = None
    lang: str = "pl"
    default_name: str | None = None


class LoadRecipeRequest(BaseModel):
    path: str


class ReorderRequest(BaseModel):
    clip_ids: list[str]


class ClipUpdateRequest(BaseModel):
    transition: str | None = None
    effects: list[dict[str, Any]] | None = None


class ClipPreviewFxRequest(BaseModel):
    effects: list[dict[str, Any]] | None = None
    sfx_volume: float = 1.0


class RenderRequest(BaseModel):
    clip_ids: list[str] = Field(default_factory=list)
    resolution_preset: str = "16:9_1080"
    fit_mode: str = "blur"
    fps: int = 30
    quality: str = "balanced"
    transition: str = "random"
    transition_duration: float = 0.7
    video_fade_in: float = 0.4
    video_fade_out: float = 0.8
    orig_audio_volume: float = 0.25
    sfx_volume: float = 1.0
    music_volume: float = 0.85
    music_start: float = 0.0
    loop_music: bool = True
    music_fade_in: float = 1.5
    music_fade_out: float = 2.5
    output_name: str | None = None
    lang: str = "pl"
    # Kinetyczne napisy piosenki (Kinetic Lyrics)
    lyrics_enabled: bool = False
    lyrics_mode: str = "auto"  # auto | manual
    lyrics_style: str = "text_cutout"
    lyrics_position: str = "upper"
    lyrics_accent_color: str = "cyan"
    lyrics_scale: float = 1.0
    lyrics_offset: float = 0.0
    lyrics_language: str | None = None
    lyrics_model_size: str = "auto"
    lyrics_prompt: str | None = None
    lyrics_text: str | None = None
    lyrics_cues: list[dict[str, Any]] = Field(default_factory=list)
    # Organic Optical Cuts, Smart Audio Breath & RhythmDNA
    transition_whoosh: bool = False
    smart_audio_ducking: bool = False
    normalize_clip_audio: bool = False
    beat_sync: bool = False


class TranscribeLyricsRequest(BaseModel):
    music_start: float = 0.0
    duration: float = 30.0
    loop_music: bool = True
    language: str | None = None
    model_size: str = "auto"
    prompt: str | None = None
    ui_lang: str | None = None


async def _extract_lang_param(request: Request, query_lang: str) -> str:
    if query_lang in ("pl", "en"):
        return query_lang
    try:
        body = await request.json()
        if isinstance(body, dict) and body.get("lang") in ("pl", "en"):
            return str(body["lang"])
    except Exception:
        pass
    return "pl"


# ─── Endpointy UI & Status ────────────────────────────────────────────────────


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/status")
def api_status() -> dict[str, Any]:
    ffmpeg_ok = True
    ffmpeg_path_str = ""
    ffmpeg_ver = get_ffmpeg_version()
    hw_encoder: dict[str, Any] = {"encoder": "libx264", "is_hw": False, "name": "CPU (libx264)"}
    try:
        ffmpeg_path_str, _ = find_ffmpeg_binaries()
        hw_encoder = detect_hw_encoder(ffmpeg_path_str)
    except Exception as exc:
        ffmpeg_ok = False
        ffmpeg_ver = str(exc)

    init_dir = _get_initial_dir()

    with state_lock:
        ordered_clips = [
            _clip_public_dict(clips_store[cid])
            for cid in clip_order
            if cid in clips_store and clips_store[cid]["path"].exists()
        ]
        music_info = _music_public_dict(current_music)
        sess_settings = dict(session_settings)
        sess_lyrics = dict(session_lyrics)
        sess_music_cfg = dict(session_music_config)

    return {
        "app_version": app_meta.APP_VERSION,
        "update": _get_update_status_payload(),
        "ffmpeg_ok": ffmpeg_ok,
        "ffmpeg_path": ffmpeg_path_str,
        "ffmpeg_version": ffmpeg_ver,
        "hw_encoder": hw_encoder,
        "output_dir": str(OUTPUT_DIR),
        "suggested_folder": str(init_dir) if init_dir else "",
        "latest_handoff": _get_latest_handoff(),
        "transitions": TRANSITIONS,
        "effect_presets": EFFECT_PRESETS,
        "effect_colors": [
            {"id": c["id"], "label": c["label"], "label_en": c["label_en"], "hex": c["hex"]}
            for c in EFFECT_COLORS
        ],
        "sfx_presets": SFX_PRESETS,
        "lyrics_styles": LYRICS_STYLES,
        "lyrics_positions": LYRICS_POSITIONS,
        "lyrics_colors": LYRICS_COLORS,
        "whisper_available": is_whisper_available(),
        "clips": ordered_clips,
        "music": music_info,
        "session_settings": sess_settings,
        "session_lyrics": sess_lyrics,
        "session_music_config": sess_music_cfg,
        "outputs": _list_output_files(),
    }


# ─── Endpointy Klipów Wideo & Zero-Copy Dialogów ──────────────────────────────


@app.post("/api/clips/upload")
async def api_upload_clips(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    saved_items: list[tuple[Path, str, bool]] = []
    errors: list[str] = []

    for up in files:
        orig_name = up.filename or "klip.mp4"
        ext = Path(orig_name).suffix.lower()
        if ext not in VIDEO_EXTENSIONS:
            errors.append(f"{orig_name}: nieobsługiwany format wideo ({ext or 'brak rozszerzenia'}).")
            await up.close()
            continue

        safe = _safe_filename(orig_name, f"klip{ext}")
        dest = CLIPS_UPLOAD_DIR / f"{uuid.uuid4().hex[:8]}_{safe}"
        try:
            with dest.open("wb") as out_f:
                while chunk := await up.read(1024 * 1024):
                    out_f.write(chunk)
            await up.close()
            saved_items.append((dest, orig_name, False))
        except Exception as exc:
            if dest.exists():
                dest.unlink(missing_ok=True)
            errors.append(f"{orig_name}: {exc}")

    added, probe_errors = _register_clips_parallel(saved_items)
    if added:
        _schedule_autosave_bg()
    return {"added": added, "errors": errors + probe_errors}


@app.post("/api/clips/import-folder")
def api_import_folder(req: ImportFolderRequest) -> dict[str, Any]:
    global last_browse_dir
    folder = Path(req.folder_path.strip().strip('"').strip("'"))
    if not folder.exists() or not folder.is_dir():
        raise HTTPException(status_code=400, detail=f"Folder nie istnieje: {folder}")

    last_browse_dir = str(folder)
    added, errors, has_manifest = _import_folder_paths(folder, recursive=req.recursive, replace=False)
    if not added and not errors:
        raise HTTPException(status_code=404, detail="Nie znaleziono żadnych plików wideo w tym folderze.")

    if added:
        _schedule_autosave_bg()
    return {"added": added, "errors": errors, "folder": str(folder), "has_manifest": has_manifest}


@app.get("/api/handoff/latest")
def api_handoff_latest() -> dict[str, Any]:
    return _get_latest_handoff()


@app.post("/api/handoff/import")
def api_handoff_import(req: HandoffImportRequest) -> dict[str, Any]:
    """Importuje folder z EventCut Studio (Studio Handoff), zachowując kolejność i Action DNA."""
    global last_browse_dir
    folder = Path(req.directory.strip().strip('"').strip("'"))
    if not folder.exists() or not folder.is_dir():
        raise HTTPException(status_code=400, detail=f"Folder nie istnieje: {folder}")

    last_browse_dir = str(folder)
    added, errors, has_manifest = _import_folder_paths(folder, recursive=False, replace=req.replace)
    if not added and not errors:
        raise HTTPException(status_code=404, detail="Nie znaleziono żadnych plików wideo w tym folderze.")

    with state_lock:
        ordered_clips = [
            _clip_public_dict(clips_store[cid])
            for cid in clip_order
            if cid in clips_store and clips_store[cid]["path"].exists()
        ]

    _schedule_autosave_bg()
    return {
        "added": added,
        "clips": ordered_clips,
        "errors": errors,
        "folder": str(folder.resolve()),
        "replaced": req.replace,
        "has_manifest": has_manifest,
    }


@app.post("/api/clips/auto-fx-peaks")
def api_auto_fx_peaks(req: AutoFxPeaksRequest | None = None) -> dict[str, Any]:
    """Dodaje 1 efekt Impact FX w wykrytym action_peak_sec dla klipów, które jeszcze nie mają żadnych FX."""
    preset = (req.preset if req else "super_impact") or "super_impact"
    applied = 0
    with state_lock:
        for cid in clip_order:
            clip = clips_store.get(cid)
            if not clip:
                continue
            peak = clip.get("action_peak_sec")
            if peak is None:
                continue
            if clip.get("effects"):
                continue
            raw_fx = {
                "type": preset,
                "time": float(peak),
                "x": 0.5,
                "y": 0.5,
                "intensity": 1.0,
            }
            parsed = parse_effects_list([raw_fx], clip_duration=float(clip["duration"]))
            if parsed:
                clip["effects"] = [e.to_dict() for e in parsed]
                applied += 1

        ordered_clips = [
            _clip_public_dict(clips_store[cid])
            for cid in clip_order
            if cid in clips_store and clips_store[cid]["path"].exists()
        ]

    if applied > 0:
        _schedule_autosave_bg()
    return {"applied": applied, "clips": ordered_clips}


@app.post("/api/browse-folder")
async def api_browse_folder(request: Request, lang: str = Query(default="")) -> dict[str, Any]:
    """Otwiera natywne okno wyboru folderu Windows w osobnym podprocesie (DPI-aware + PowerShell fallback)."""
    global last_browse_dir
    safe_lang = await _extract_lang_param(request, lang)
    try:
        chosen = win_dialogs.pick_folder(initial_dir=last_browse_dir, lang=safe_lang)
        if chosen:
            last_browse_dir = chosen
        return {"path": chosen or "", "supported": True, "cancelled": not bool(chosen)}
    except Exception as exc:
        return {"path": "", "supported": False, "cancelled": True, "error": str(exc)}


@app.post("/api/browse-video-files")
async def api_browse_video_files(request: Request, lang: str = Query(default="")) -> dict[str, Any]:
    """Zero-copy wybór wielu plików wideo z dysku przez natywne okno Windows (bez kopiowania do workspace/)."""
    global last_browse_dir
    safe_lang = await _extract_lang_param(request, lang)
    try:
        selected = win_dialogs.pick_video_files(initial_dir=last_browse_dir, lang=safe_lang)
    except Exception as exc:
        return {"added": [], "errors": [], "supported": False, "cancelled": True, "error": str(exc)}

    if not selected:
        return {"added": [], "errors": [], "supported": True, "cancelled": True}

    valid_paths: list[Path] = []
    errors: list[str] = []
    for raw in selected:
        p = Path(raw)
        if not p.is_file():
            errors.append(f"{p.name}: plik nie istnieje.")
            continue
        if p.suffix.lower() not in VIDEO_EXTENSIONS:
            errors.append(f"{p.name}: nieobsługiwany format wideo.")
            continue
        valid_paths.append(p)

    if valid_paths:
        last_browse_dir = str(valid_paths[0].parent)

    valid_paths.sort(key=lambda p: _natural_sort_key(p.name))
    items = [(p, p.name, True) for p in valid_paths]
    added, probe_errors = _register_clips_parallel(items)
    if added:
        _schedule_autosave_bg()
    return {"added": added, "errors": errors + probe_errors, "supported": True, "cancelled": False}


@app.post("/api/browse-audio-file")
async def api_browse_audio_file(request: Request, lang: str = Query(default="")) -> dict[str, Any]:
    """Zero-copy wybór podkładu muzycznego z dysku przez natywne okno Windows (bez kopiowania pliku)."""
    global current_music, last_browse_dir
    safe_lang = await _extract_lang_param(request, lang)
    try:
        chosen = win_dialogs.pick_audio_file(initial_dir=last_browse_dir, lang=safe_lang)
    except Exception as exc:
        return {"music": None, "supported": False, "cancelled": True, "error": str(exc)}

    if not chosen:
        return {"music": None, "supported": True, "cancelled": True}

    audio_path = Path(chosen)
    if not audio_path.is_file():
        raise HTTPException(status_code=404, detail=f"Plik audio nie istnieje: {audio_path}")
    if audio_path.suffix.lower() not in AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Nieobsługiwany format audio. Dozwolone: MP3, WAV, M4A, AAC, FLAC, OGG, OPUS.",
        )

    last_browse_dir = str(audio_path.parent)
    try:
        meta = probe_audio(audio_path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Błąd analizy pliku audio: {exc}") from exc

    music_id = uuid.uuid4().hex[:10]
    with state_lock:
        old = current_music
        current_music = {
            "id": music_id,
            "name": audio_path.name,
            "path": audio_path,
            "is_external": True,
            **meta,
        }
        pub = _music_public_dict(current_music)

    # Usuwaj poprzedni plik wyłącznie jeśli był tymczasowym uploadem (nigdy oryginałów z dysku!)
    if old and not old.get("is_external") and old["path"].exists() and old["path"] != audio_path:
        old["path"].unlink(missing_ok=True)

    _schedule_autosave_bg()
    return {"music": pub, "supported": True, "cancelled": False}


@app.post("/api/clips/reorder")
def api_reorder_clips(req: ReorderRequest) -> dict[str, Any]:
    with state_lock:
        valid = [cid for cid in req.clip_ids if cid in clips_store]
        remaining = [cid for cid in clip_order if cid in clips_store and cid not in valid]
        clip_order.clear()
        clip_order.extend(valid + remaining)
        order_copy = list(clip_order)
    _schedule_autosave_bg()
    return {"clip_ids": order_copy}


@app.patch("/api/clips/{clip_id}")
def api_update_clip(clip_id: str, req: ClipUpdateRequest) -> dict[str, Any]:
    with state_lock:
        clip = clips_store.get(clip_id)
        if not clip:
            raise HTTPException(status_code=404, detail="Nie znaleziono klipu.")
        if "transition" in req.model_fields_set:
            clip["transition"] = req.transition or None
        if "effects" in req.model_fields_set:
            parsed = parse_effects_list(req.effects or [], clip_duration=float(clip["duration"]))
            clip["effects"] = [e.to_dict() for e in parsed]
        pub = _clip_public_dict(clip)
    _schedule_autosave_bg()
    return pub


@app.post("/api/clips/{clip_id}/preview-fx")
def api_preview_clip_fx(clip_id: str, req: ClipPreviewFxRequest) -> dict[str, Any]:
    with state_lock:
        clip = clips_store.get(clip_id)
        if not clip or not clip["path"].exists():
            raise HTTPException(status_code=404, detail="Nie znaleziono klipu.")
        clip_path = Path(clip["path"])
        clip_dur = float(clip["duration"])
        src_w = int(clip["width"]) or 1280
        src_h = int(clip["height"]) or 720
        src_fps = max(24, min(30, int(round(float(clip.get("fps") or 30)))))
        preview_path = Path(clip.get("fx_preview_path") or (FX_PREVIEWS_DIR / f"{clip_id}.mp4"))
        raw_effects = req.effects if req.effects is not None else (clip.get("effects") or [])

    parsed_effects = parse_effects_list(raw_effects, clip_duration=clip_dur)
    if not parsed_effects:
        return {
            "preview_url": f"/api/clips/{clip_id}/stream",
            "duration": clip_dur,
            "effects_count": 0,
            "rendered": False,
        }

    max_side = 960
    scale = min(1.0, max_side / max(src_w, src_h))
    pw = max(320, int(round(src_w * scale)) // 2 * 2)
    ph = max(240, int(round(src_h * scale)) // 2 * 2)

    try:
        res = render_clip_with_effects(
            input_path=clip_path,
            output_path=preview_path,
            effects=parsed_effects,
            width=pw,
            height=ph,
            fps=src_fps,
            fit_mode="pad",
            include_audio=True,
            mix_sfx_inline=True,
            sfx_volume=max(0.0, min(2.0, req.sfx_volume)),
            fast_preview=True,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Błąd generowania podglądu FX: {exc}") from exc

    return {
        "preview_url": f"/api/clips/{clip_id}/fx-preview?v={int(time.time() * 1000)}",
        "duration": res["duration"],
        "effects_count": len(parsed_effects),
        "rendered": True,
    }


@app.get("/api/clips/{clip_id}/fx-preview")
def api_clip_fx_preview(clip_id: str) -> FileResponse:
    with state_lock:
        clip = clips_store.get(clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Nie znaleziono klipu.")
    preview_path = Path(clip.get("fx_preview_path") or (FX_PREVIEWS_DIR / f"{clip_id}.mp4"))
    if not preview_path.is_file():
        raise HTTPException(status_code=404, detail="Brak wyrenderowanego podglądu efektów.")
    return FileResponse(str(preview_path), media_type="video/mp4")


@app.get("/api/sfx/{sfx_id}")
def api_stream_sfx(sfx_id: str) -> FileResponse:
    wav_path = get_sfx_wav(sfx_id)
    if not wav_path or not wav_path.is_file():
        raise HTTPException(status_code=404, detail="Nie znaleziono dźwięku SFX.")
    return FileResponse(str(wav_path), media_type="audio/wav")


@app.delete("/api/clips/{clip_id}")
def api_delete_clip(clip_id: str) -> dict[str, Any]:
    with state_lock:
        clip = clips_store.pop(clip_id, None)
        if clip_id in clip_order:
            clip_order.remove(clip_id)

    if not clip:
        raise HTTPException(status_code=404, detail="Nie znaleziono klipu.")

    if not clip["is_external"] and clip["path"].exists():
        clip["path"].unlink(missing_ok=True)
    fx_prev = clip.get("fx_preview_path")
    if fx_prev and Path(fx_prev).exists():
        Path(fx_prev).unlink(missing_ok=True)

    _schedule_autosave_bg()
    return {"deleted": clip_id}


@app.post("/api/clips/clear")
def api_clear_clips() -> dict[str, Any]:
    cleared = _clear_clips_internal()
    _schedule_autosave_bg()
    return {"cleared": cleared}


@app.get("/api/clips/{clip_id}/thumb")
def api_clip_thumb(clip_id: str) -> FileResponse:
    with state_lock:
        clip = clips_store.get(clip_id)
        if not clip:
            raise HTTPException(status_code=404, detail="Nie znaleziono klipu.")
        src_path = Path(clip["path"])
        thumb_path = Path(clip["thumb_path"])
        content_hash = str(clip["content_hash"])
        duration = float(clip.get("duration") or 0.0)

    if not thumb_path.is_file():
        if not src_path.is_file():
            raise HTTPException(status_code=404, detail="Brak pliku źródłowego dla miniatury.")
        lock = _get_thumb_lock(content_hash)
        with lock:
            if not thumb_path.is_file():
                ok = generate_thumbnail(src_path, thumb_path, duration)
                if not ok or not thumb_path.is_file():
                    raise HTTPException(status_code=404, detail="Nie udało się wygenerować miniatury.")

    return FileResponse(
        str(thumb_path),
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/api/clips/{clip_id}/stream")
def api_clip_stream(clip_id: str) -> FileResponse:
    with state_lock:
        clip = clips_store.get(clip_id)
    if not clip or not clip["path"].exists():
        raise HTTPException(status_code=404, detail="Nie znaleziono pliku klipu.")
    src_path = Path(clip["path"])
    return FileResponse(str(src_path), media_type=_guess_video_mime(src_path))


# ─── Endpointy Podkładu Muzycznego & Asynchronicznej Transkrypcji ─────────────


@app.post("/api/music/upload")
async def api_upload_music(file: UploadFile = File(...)) -> dict[str, Any]:
    global current_music

    orig_name = file.filename or "podklad.mp3"
    ext = Path(orig_name).suffix.lower()
    if ext not in AUDIO_EXTENSIONS:
        await file.close()
        raise HTTPException(
            status_code=400,
            detail=f"Nieobsługiwany format audio ({ext or 'brak'}). Dozwolone: MP3, WAV, M4A, AAC, FLAC, OGG, OPUS.",
        )

    music_id = uuid.uuid4().hex[:10]
    safe = _safe_filename(orig_name, f"podklad{ext}")
    dest = MUSIC_UPLOAD_DIR / f"{music_id}_{safe}"

    try:
        with dest.open("wb") as out_f:
            while chunk := await file.read(1024 * 1024):
                out_f.write(chunk)
        await file.close()
        meta = probe_audio(dest)
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Błąd analizy pliku audio: {exc}") from exc

    with state_lock:
        old = current_music
        current_music = {
            "id": music_id,
            "name": orig_name,
            "path": dest,
            "is_external": False,
            **meta,
        }
        pub = _music_public_dict(current_music)

    if old and not old.get("is_external") and old["path"].exists() and old["path"] != dest:
        old["path"].unlink(missing_ok=True)

    _schedule_autosave_bg()
    return {"music": pub}


@app.delete("/api/music")
def api_delete_music() -> dict[str, Any]:
    global current_music
    with state_lock:
        old = current_music
        current_music = None
    if old and not old.get("is_external") and old["path"].exists():
        old["path"].unlink(missing_ok=True)
    _schedule_autosave_bg()
    return {"removed": True}


@app.get("/api/music/analyze-rhythm")
def api_analyze_music_rhythm() -> dict[str, Any]:
    """Analizuje BPM, siatkę bitów i najmocniejsze dropy aktualnego podkładu (RhythmDNA DSP)."""
    with state_lock:
        music = dict(current_music) if current_music else None
    if not music or not Path(music["path"]).is_file():
        raise HTTPException(status_code=400, detail="Najpierw dodaj podkład muzyczny (MP3/WAV).")
    try:
        res = music_dsp.analyze_rhythm(Path(music["path"]), top_drops=5, use_cache=True)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Błąd analizy rytmu muzyki: {exc}") from exc
    return {
        "bpm": res.get("bpm", 0.0),
        "duration": res.get("duration", 0.0),
        "drops": res.get("drops") or [],
        "beats_count": len(res.get("beats") or []),
        "vocal_ranges": res.get("vocal_ranges") or [],
        "cached": bool(res.get("cached", False)),
    }


# ─── Endpointy Projektu Living Edit Recipe (.ecmix) & Auto-Save ───────────────


@app.post("/api/project/autosave")
def api_project_autosave(req: ProjectAutosaveRequest) -> dict[str, Any]:
    with state_lock:
        if isinstance(req.settings, dict):
            session_settings.update(req.settings)
        if isinstance(req.lyrics, dict):
            session_lyrics.update(req.lyrics)
        if isinstance(req.music, dict):
            session_music_config.update({k: v for k, v in req.music.items() if k != "path"})
    saved = _write_autosave_now()
    return {"saved": saved is not None, "path": str(saved) if saved else ""}


@app.post("/api/project/save-dialog")
def api_project_save_dialog(req: ProjectSaveDialogRequest) -> dict[str, Any]:
    global last_browse_dir
    safe_lang = "en" if req.lang == "en" else "pl"
    fallback_name = "project.ecmix" if safe_lang == "en" else "projekt.ecmix"
    default_name = (req.default_name or "").strip() or fallback_name
    if not default_name.lower().endswith(".ecmix"):
        default_name += ".ecmix"

    try:
        chosen = win_dialogs.pick_save_ecmix_file(
            initial_dir=last_browse_dir or str(OUTPUT_DIR),
            default_name=default_name,
            lang=safe_lang,
        )
    except Exception as exc:
        return {"saved": False, "cancelled": True, "supported": False, "error": str(exc)}

    if not chosen:
        return {"saved": False, "cancelled": True, "supported": True}

    with state_lock:
        if isinstance(req.settings, dict):
            session_settings.update(req.settings)
        if isinstance(req.lyrics, dict):
            session_lyrics.update(req.lyrics)
        if isinstance(req.music, dict):
            session_music_config.update({k: v for k, v in req.music.items() if k != "path"})

    recipe = _build_current_recipe_dict(
        source="gui",
        settings_override=req.settings,
        lyrics_override=req.lyrics,
        music_override=req.music,
    )
    saved_path = recipe_io.save_recipe(chosen, recipe)
    last_browse_dir = str(saved_path.parent)
    _schedule_autosave_bg()
    return {
        "saved": True,
        "cancelled": False,
        "supported": True,
        "path": str(saved_path),
        "filename": saved_path.name,
    }


@app.post("/api/project/open-dialog")
async def api_project_open_dialog(request: Request, lang: str = Query(default="")) -> dict[str, Any]:
    global last_browse_dir
    safe_lang = await _extract_lang_param(request, lang)
    try:
        chosen = win_dialogs.pick_open_ecmix_file(
            initial_dir=last_browse_dir or str(OUTPUT_DIR),
            lang=safe_lang,
        )
    except Exception as exc:
        return {"loaded": False, "cancelled": True, "supported": False, "error": str(exc)}

    if not chosen:
        return {"loaded": False, "cancelled": True, "supported": True}

    try:
        recipe_path = Path(chosen)
        recipe = recipe_io.load_recipe(recipe_path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    last_browse_dir = str(recipe_path.parent)
    applied = _apply_recipe_dict(recipe)
    _schedule_autosave_bg()
    return {
        "loaded": True,
        "cancelled": False,
        "supported": True,
        "path": str(recipe_path.resolve()),
        "filename": recipe_path.name,
        **applied,
    }


@app.post("/api/project/load-recipe")
def api_project_load_recipe(req: LoadRecipeRequest) -> dict[str, Any]:
    global last_browse_dir
    recipe_path = Path(req.path.strip().strip('"').strip("'")).expanduser()
    try:
        recipe = recipe_io.load_recipe(recipe_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    last_browse_dir = str(recipe_path.parent)
    applied = _apply_recipe_dict(recipe)
    _schedule_autosave_bg()
    return {
        "loaded": True,
        "path": str(recipe_path.resolve()),
        "filename": recipe_path.name,
        **applied,
    }


@app.get("/api/music/stream")
def api_music_stream() -> FileResponse:
    with state_lock:
        music = current_music
    if not music or not music["path"].exists():
        raise HTTPException(status_code=404, detail="Brak załadowanego podkładu muzycznego.")
    audio_path = Path(music["path"])
    return FileResponse(str(audio_path), media_type=_guess_audio_mime(audio_path))


@app.post("/api/music/transcribe-lyrics/start")
def api_start_transcribe_lyrics(req: TranscribeLyricsRequest) -> dict[str, Any]:
    with state_lock:
        music = dict(current_music) if current_music else None
    if not music or not Path(music["path"]).exists():
        raise HTTPException(status_code=400, detail="Najpierw dodaj podkład muzyczny (MP3/WAV).")

    job_id = uuid.uuid4().hex[:12]
    job_state: dict[str, Any] = {
        "job_id": job_id,
        "status": "running",
        "percent": 5,
        "stage_code": "cache",
        "detail": "",
        "started_at": time.time(),
        "result": None,
        "error": None,
    }
    with state_lock:
        lyrics_jobs[job_id] = job_state

    def _on_progress(stage: str, pct: int, detail: str) -> None:
        with state_lock:
            job_state["stage_code"] = stage or "transcribe"
            job_state["percent"] = max(0, min(100, int(pct)))
            job_state["detail"] = detail or ""

    def _worker() -> None:
        try:
            res = transcribe_music_lyrics(
                music_path=Path(music["path"]),
                music_start=max(0.0, float(req.music_start)),
                duration=max(1.0, min(600.0, float(req.duration))),
                loop_music=bool(req.loop_music),
                language=(req.language or None),
                model_size=req.model_size or "auto",
                prompt=req.prompt,
                progress_cb=_on_progress,
                ui_lang=req.ui_lang,
            )
            with state_lock:
                job_state["status"] = "done"
                job_state["percent"] = 100
                job_state["stage_code"] = "done"
                job_state["result"] = res
        except Exception as exc:
            with state_lock:
                job_state["status"] = "error"
                job_state["stage_code"] = "error"
                job_state["error"] = str(exc)

    threading.Thread(target=_worker, daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/music/transcribe-lyrics/{job_id}")
def api_transcribe_lyrics_status(job_id: str) -> dict[str, Any]:
    with state_lock:
        job = lyrics_jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Nie znaleziono zadania transkrypcji.")
        return {
            "job_id": job["job_id"],
            "status": job["status"],
            "percent": job["percent"],
            "stage_code": job["stage_code"],
            "detail": job["detail"],
            "elapsed": round(time.time() - job["started_at"], 1),
            "result": job["result"],
            "error": job["error"],
        }


@app.post("/api/music/transcribe-lyrics")
def api_transcribe_lyrics(req: TranscribeLyricsRequest) -> dict[str, Any]:
    """Kompatybilny synchroniczny endpoint rozpoznawania tekstu piosenki."""
    with state_lock:
        music = dict(current_music) if current_music else None
    if not music or not Path(music["path"]).exists():
        raise HTTPException(status_code=400, detail="Najpierw dodaj podkład muzyczny (MP3/WAV).")
    try:
        return transcribe_music_lyrics(
            music_path=Path(music["path"]),
            music_start=max(0.0, float(req.music_start)),
            duration=max(1.0, min(600.0, float(req.duration))),
            loop_music=bool(req.loop_music),
            language=(req.language or None),
            model_size=req.model_size or "auto",
            prompt=req.prompt,
            ui_lang=req.ui_lang,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Błąd rozpoznawania tekstu piosenki: {exc}") from exc


# ─── Endpointy Renderowania & Wyników ─────────────────────────────────────────


@app.post("/api/render")
def api_start_render(req: RenderRequest) -> dict[str, Any]:
    with state_lock:
        for j in render_jobs.values():
            if j["status"] == "running":
                raise HTTPException(status_code=409, detail="Inny montaż jest już w trakcie renderowania.")

        ordered_ids = req.clip_ids if req.clip_ids else list(clip_order)
        selected_clips: list[ClipInput] = []
        for cid in ordered_ids:
            c = clips_store.get(cid)
            if c and c["path"].exists():
                clip_dur = float(c["duration"])
                selected_clips.append(
                    ClipInput(
                        path=c["path"],
                        duration=clip_dur,
                        width=int(c["width"]),
                        height=int(c["height"]),
                        has_audio=bool(c["has_audio"]),
                        transition=c.get("transition"),
                        effects=parse_effects_list(c.get("effects") or [], clip_duration=clip_dur),
                    )
                )
        music_snapshot = dict(current_music) if current_music else None

    if not selected_clips:
        raise HTTPException(status_code=400, detail="Brak klipów do zmontowania. Dodaj przynajmniej jeden film.")

    render_lang = "en" if req.lang == "en" else "pl"
    out_filename = _safe_output_name(req.output_name, lang=render_lang)
    out_path = OUTPUT_DIR / out_filename
    if out_path.exists():
        stem = out_path.stem
        counter = 2
        while (OUTPUT_DIR / f"{stem}_{counter}.mp4").exists():
            counter += 1
        out_path = OUTPUT_DIR / f"{stem}_{counter}.mp4"

    config_kwargs: dict[str, Any] = {
        "clips": selected_clips,
        "output_path": out_path,
        "resolution_preset": req.resolution_preset,
        "fit_mode": req.fit_mode,
        "fps": req.fps,
        "quality": req.quality,
        "transition": req.transition,
        "transition_duration": max(0.0, min(3.0, req.transition_duration)),
        "video_fade_in": max(0.0, min(5.0, req.video_fade_in)),
        "video_fade_out": max(0.0, min(5.0, req.video_fade_out)),
        "orig_audio_volume": max(0.0, min(2.0, req.orig_audio_volume)),
        "sfx_volume": max(0.0, min(2.0, req.sfx_volume)),
        "music_path": music_snapshot["path"] if music_snapshot else None,
        "music_duration": float(music_snapshot["duration"]) if music_snapshot else 0.0,
        "music_volume": max(0.0, min(2.0, req.music_volume)),
        "music_start": max(0.0, req.music_start),
        "loop_music": req.loop_music,
        "music_fade_in": max(0.0, min(10.0, req.music_fade_in)),
        "music_fade_out": max(0.0, min(10.0, req.music_fade_out)),
        "lyrics": LyricsConfig(
            enabled=bool(req.lyrics_enabled),
            mode="manual" if req.lyrics_mode == "manual" else "auto",
            style=req.lyrics_style,
            position=req.lyrics_position,
            accent_color=req.lyrics_accent_color,
            scale=max(0.6, min(1.6, float(req.lyrics_scale))),
            offset=max(-3.0, min(3.0, float(req.lyrics_offset))),
            language=(req.lyrics_language.strip() if req.lyrics_language else None),
            model_size=req.lyrics_model_size or "auto",
            prompt=(req.lyrics_prompt.strip() if req.lyrics_prompt else None),
            raw_text=req.lyrics_text,
            cues=list(req.lyrics_cues or []),
        )
        if req.lyrics_enabled
        else None,
        "transition_whoosh": bool(req.transition_whoosh),
        "smart_audio_ducking": bool(req.smart_audio_ducking),
        "normalize_clip_audio": bool(req.normalize_clip_audio),
    }
    supported_cfg_fields = {f.name for f in dataclasses.fields(MontageConfig)}
    if "beat_sync" in supported_cfg_fields:
        config_kwargs["beat_sync"] = bool(req.beat_sync)
    config = MontageConfig(**config_kwargs)

    render_recipe_snapshot = _build_current_recipe_dict(
        source="gui",
        music_override={
            "volume": round(max(0.0, min(2.0, req.music_volume)), 3),
            "start": round(max(0.0, req.music_start), 3),
            "loop": bool(req.loop_music),
            "fade_in": round(max(0.0, min(10.0, req.music_fade_in)), 3),
            "fade_out": round(max(0.0, min(10.0, req.music_fade_out)), 3),
        },
        settings_override={
            "transition": req.transition,
            "transition_duration": req.transition_duration,
            "transition_whoosh": bool(req.transition_whoosh),
            "beat_sync": bool(req.beat_sync),
            "orig_audio_volume": req.orig_audio_volume,
            "smart_audio_ducking": bool(req.smart_audio_ducking),
            "normalize_clip_audio": bool(req.normalize_clip_audio),
            "sfx_volume": req.sfx_volume,
            "resolution_preset": req.resolution_preset,
            "fit_mode": req.fit_mode,
            "fps": req.fps,
            "quality": req.quality,
            "video_fade_in": req.video_fade_in,
            "video_fade_out": req.video_fade_out,
            "output_name": req.output_name or "",
        },
        lyrics_override={
            "enabled": bool(req.lyrics_enabled),
            "style": req.lyrics_style,
            "position": req.lyrics_position,
            "accent_color": req.lyrics_accent_color,
            "scale": req.lyrics_scale,
            "offset": req.lyrics_offset,
            "language": req.lyrics_language or None,
            "model_size": req.lyrics_model_size or "auto",
            "text": req.lyrics_text or "",
            "cues": list(req.lyrics_cues or []),
        },
    )

    job_id = uuid.uuid4().hex[:12]
    cancel_event = threading.Event()
    job_state: dict[str, Any] = {
        "job_id": job_id,
        "status": "running",
        "percent": 0.0,
        "stage": "Uruchamianie FFmpeg...",
        "stage_code": "starting",
        "stage_params": {},
        "current_time": 0.0,
        "total_time": 0.0,
        "started_at": time.time(),
        "result": None,
        "error": None,
        "log_tail": [],
        "cancel_event": cancel_event,
    }
    with state_lock:
        render_jobs[job_id] = job_state

    def _progress_cb(prog: RenderProgress) -> None:
        stage_code, stage_params = _classify_render_stage(prog.stage)
        with state_lock:
            job_state["percent"] = prog.percent
            job_state["stage"] = prog.stage
            job_state["stage_code"] = stage_code
            job_state["stage_params"] = stage_params
            job_state["current_time"] = prog.current_time
            job_state["total_time"] = prog.total_time
            job_state["log_tail"] = prog.log_tail

    def _worker() -> None:
        try:
            res = render_montage(config, _progress_cb, cancel_event)
            recipe_saved_path: str | None = None
            try:
                recipe_file = recipe_io.save_recipe(out_path.with_suffix(".ecmix"), render_recipe_snapshot)
                recipe_saved_path = str(recipe_file)
            except Exception:
                pass
            with state_lock:
                job_state["status"] = "done"
                job_state["percent"] = 100.0
                job_state["stage"] = "Kompilacja gotowa!"
                job_state["stage_code"] = "done"
                job_state["stage_params"] = {}
                job_state["result"] = {
                    **res,
                    "url": f"/api/outputs/{res['filename']}",
                    "download_url": f"/api/outputs/{res['filename']}?download=1",
                    "recipe_path": recipe_saved_path,
                }
        except RenderCancelled as exc:
            if out_path.exists():
                out_path.unlink(missing_ok=True)
            with state_lock:
                job_state["status"] = "cancelled"
                job_state["stage"] = str(exc)
                job_state["stage_code"] = "cancelled"
                job_state["stage_params"] = {}
        except Exception as exc:
            if out_path.exists():
                out_path.unlink(missing_ok=True)
            with state_lock:
                job_state["status"] = "error"
                job_state["error"] = str(exc)
                job_state["stage"] = "Błąd renderowania"
                job_state["stage_code"] = "error"
                job_state["stage_params"] = {}

    threading.Thread(target=_worker, daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/render/{job_id}")
def api_render_status(job_id: str) -> dict[str, Any]:
    with state_lock:
        job = render_jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Nie znaleziono zadania renderowania.")
        return {
            "job_id": job["job_id"],
            "status": job["status"],
            "percent": job["percent"],
            "stage": job["stage"],
            "stage_code": job.get("stage_code", "processing"),
            "stage_params": job.get("stage_params") or {},
            "current_time": job["current_time"],
            "total_time": job["total_time"],
            "elapsed": round(time.time() - job["started_at"], 1),
            "result": job["result"],
            "error": job["error"],
            "log_tail": job["log_tail"],
        }


@app.post("/api/render/{job_id}/cancel")
def api_cancel_render(job_id: str) -> dict[str, Any]:
    with state_lock:
        job = render_jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Nie znaleziono zadania.")
        job["cancel_event"].set()
    return {"cancelling": True}


@app.get("/api/outputs")
def api_outputs() -> dict[str, Any]:
    return {"outputs": _list_output_files()}


@app.get("/api/outputs/{filename}")
def api_get_output(filename: str, download: int = Query(default=0)) -> FileResponse:
    safe = _safe_filename(filename)
    path = (OUTPUT_DIR / safe).resolve()
    if path.parent != OUTPUT_DIR.resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="Nie znaleziono pliku wynikowego.")
    if download:
        return FileResponse(str(path), media_type="video/mp4", filename=path.name)
    return FileResponse(str(path), media_type="video/mp4")


@app.delete("/api/outputs/{filename}")
def api_delete_output(filename: str) -> dict[str, Any]:
    safe = _safe_filename(filename)
    path = (OUTPUT_DIR / safe).resolve()
    if path.parent != OUTPUT_DIR.resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="Nie znaleziono pliku.")
    path.unlink(missing_ok=True)
    return {"deleted": safe}


@app.post("/api/open-output-folder")
def api_open_output_folder() -> JSONResponse:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        if os.name == "nt":
            os.startfile(str(OUTPUT_DIR))  # type: ignore[attr-defined]
            return JSONResponse({"opened": True, "path": str(OUTPUT_DIR)})
        if sys.platform == "darwin":
            subprocess.Popen(["open", str(OUTPUT_DIR)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return JSONResponse({"opened": True, "path": str(OUTPUT_DIR)})
        if shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", str(OUTPUT_DIR)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return JSONResponse({"opened": True, "path": str(OUTPUT_DIR)})
    except OSError:
        pass
    return JSONResponse({"opened": False, "path": str(OUTPUT_DIR)})


# ─── Endpointy Auto-Update (GitHub Releases / Git Safe Mode) ──────────────────


class UpdatePreferencesRequest(BaseModel):
    auto_check: bool | None = None
    skipped_version: str | None = None


class UpdateApplyRequest(BaseModel):
    reopen_browser: bool = False


def _active_busy_reason() -> str:
    with state_lock:
        for j in render_jobs.values():
            if j.get("status") == "running":
                return "render"
        for j in lyrics_jobs.values():
            if j.get("status") == "running":
                return "lyrics"
    return ""


def _get_update_status_payload() -> dict[str, Any]:
    payload = updater.get_update_status()
    busy_reason = _active_busy_reason()
    payload["busy"] = bool(busy_reason)
    payload["busy_reason"] = busy_reason
    return payload


def _request_graceful_shutdown() -> None:
    try:
        _write_autosave_now()
    except Exception:
        pass
    shutdown_fn = getattr(app.state, "request_shutdown", None)
    if callable(shutdown_fn):
        shutdown_fn()

        def _force_exit_fallback() -> None:
            time.sleep(5.0)
            os._exit(0)

        threading.Thread(target=_force_exit_fallback, daemon=True).start()
    else:
        threading.Timer(0.4, lambda: os._exit(0)).start()


@app.get("/api/update/status")
def api_update_status() -> dict[str, Any]:
    return _get_update_status_payload()


@app.post("/api/update/check")
def api_update_check() -> dict[str, Any]:
    payload = updater.check_for_updates(force=True, silent=False)
    busy_reason = _active_busy_reason()
    payload["busy"] = bool(busy_reason)
    payload["busy_reason"] = busy_reason
    return payload


@app.post("/api/update/preferences")
def api_update_preferences(req: UpdatePreferencesRequest) -> dict[str, Any]:
    payload = updater.set_update_preferences(
        auto_check=req.auto_check,
        skipped_version=req.skipped_version,
    )
    busy_reason = _active_busy_reason()
    payload["busy"] = bool(busy_reason)
    payload["busy_reason"] = busy_reason
    return payload


@app.post("/api/update/apply")
def api_update_apply(req: UpdateApplyRequest | None = None) -> dict[str, Any]:
    busy_reason = _active_busy_reason()
    if busy_reason == "render":
        raise HTTPException(
            status_code=409,
            detail="Cannot update while a video render is in progress. / Nie można zaktualizować podczas renderowania wideo.",
        )
    if busy_reason == "lyrics":
        raise HTTPException(
            status_code=409,
            detail="Cannot update while AI lyrics transcription is running. / Nie można zaktualizować podczas transkrypcji napisów AI.",
        )

    install = updater.detect_install_mode()
    if install["mode"] == "git_dirty":
        raise HTTPException(
            status_code=409,
            detail="Local uncommitted Git changes detected. Commit or stash them, then run `git pull`. / Wykryto lokalne niezapisane zmiany Git — wykonaj `git pull` ręcznie.",
        )

    try:
        _write_autosave_now()
    except Exception:
        pass

    current_port = int(getattr(app.state, "server_port", 0) or 0)
    reopen = bool(req.reopen_browser) if req is not None else False
    job = updater.start_update_job(
        current_port=current_port,
        reopen_browser=reopen,
        on_ready_to_restart=_request_graceful_shutdown,
    )
    return {"started": True, "job": job}


@app.get("/api/update/progress")
def api_update_progress() -> dict[str, Any]:
    return updater.get_update_job_status()


# ─── Uruchamianie serwera (fallback bezpośredni; domyślny launcher to run.py) ──


def main() -> None:
    parser = argparse.ArgumentParser(description="Video Montage Studio — local web server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8775)
    parser.add_argument("--no-browser", action="store_true", help="Nie otwieraj przeglądarki automatycznie")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    print(f"\n  Video Montage Studio działa pod adresem: {url}\n")

    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
