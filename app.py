"""Lokalna aplikacja webowa do montażu kompilacji wideo z przejściami i podkładem muzycznym."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import threading
import time
import uuid
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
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

WORKSPACE_DIR = BASE_DIR / "workspace"
CLIPS_UPLOAD_DIR = WORKSPACE_DIR / "uploads" / "clips"
MUSIC_UPLOAD_DIR = WORKSPACE_DIR / "uploads" / "music"
THUMBS_DIR = WORKSPACE_DIR / "thumbs"
FX_PREVIEWS_DIR = WORKSPACE_DIR / "fx_previews"
OUTPUT_DIR = BASE_DIR / "output"
STATIC_DIR = BASE_DIR / "static"

for _d in (CLIPS_UPLOAD_DIR, MUSIC_UPLOAD_DIR, THUMBS_DIR, FX_PREVIEWS_DIR, OUTPUT_DIR, STATIC_DIR):
    _d.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Montaż Kompilacji Wideo", version="1.1.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Stan w pamięci sesji lokalnej
state_lock = threading.RLock()
clips_store: dict[str, dict[str, Any]] = {}
clip_order: list[str] = []
current_music: dict[str, Any] | None = None
render_jobs: dict[str, dict[str, Any]] = {}


def _natural_sort_key(text: str) -> list[Any]:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", text)]


def _safe_filename(name: str, fallback: str = "plik") -> str:
    base = Path(name).name
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", base).strip(" .")
    return cleaned or fallback


def _safe_output_name(name: str | None) -> str:
    if not name or not name.strip():
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        return f"kompilacja_{stamp}.mp4"
    cleaned = _safe_filename(name.strip(), "kompilacja")
    if not cleaned.lower().endswith(".mp4"):
        cleaned += ".mp4"
    return cleaned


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
        "source": "folder" if clip["is_external"] else "upload",
        "transition": clip.get("transition"),
        "effects": list(clip.get("effects") or []),
        "has_thumb": clip["has_thumb"],
        "thumb_url": f"/api/clips/{clip['id']}/thumb" if clip["has_thumb"] else None,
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
        "stream_url": f"/api/music/stream?v={music['id']}",
    }


def _register_clip_file(file_path: Path, display_name: str, is_external: bool) -> dict[str, Any]:
    meta = probe_video(file_path)
    clip_id = uuid.uuid4().hex[:12]
    thumb_path = THUMBS_DIR / f"{clip_id}.jpg"
    has_thumb = generate_thumbnail(file_path, thumb_path, meta["duration"])

    record = {
        "id": clip_id,
        "name": display_name,
        "path": file_path,
        "thumb_path": thumb_path,
        "fx_preview_path": FX_PREVIEWS_DIR / f"{clip_id}.mp4",
        "has_thumb": has_thumb,
        "is_external": is_external,
        "transition": None,
        "effects": [],
        **meta,
    }
    with state_lock:
        clips_store[clip_id] = record
        clip_order.append(clip_id)
    return _clip_public_dict(record)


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


# ─── Modele Pydantic ──────────────────────────────────────────────────────────


class ImportFolderRequest(BaseModel):
    folder_path: str
    recursive: bool = False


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
    # Kinetyczne napisy piosenki (Kinetic Lyrics)
    lyrics_enabled: bool = False
    lyrics_mode: str = "auto"  # auto | manual
    lyrics_style: str = "text_cutout"
    lyrics_position: str = "upper"
    lyrics_accent_color: str = "cyan"
    lyrics_scale: float = 1.0
    lyrics_offset: float = 0.0
    lyrics_language: str | None = None
    lyrics_model_size: str = "small"
    lyrics_prompt: str | None = None
    lyrics_text: str | None = None
    lyrics_cues: list[dict[str, Any]] = Field(default_factory=list)


class TranscribeLyricsRequest(BaseModel):
    music_start: float = 0.0
    duration: float = 30.0
    loop_music: bool = True
    language: str | None = None
    model_size: str = "small"
    prompt: str | None = None


# ─── Endpointy UI & Status ────────────────────────────────────────────────────


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/status")
def api_status() -> dict[str, Any]:
    ffmpeg_ok = True
    ffmpeg_path_str = ""
    ffmpeg_ver = get_ffmpeg_version()
    try:
        ffmpeg_path_str, _ = find_ffmpeg_binaries()
    except Exception as exc:
        ffmpeg_ok = False
        ffmpeg_ver = str(exc)

    with state_lock:
        ordered_clips = [
            _clip_public_dict(clips_store[cid])
            for cid in clip_order
            if cid in clips_store and clips_store[cid]["path"].exists()
        ]
        music_info = _music_public_dict(current_music)

    return {
        "ffmpeg_ok": ffmpeg_ok,
        "ffmpeg_path": ffmpeg_path_str,
        "ffmpeg_version": ffmpeg_ver,
        "output_dir": str(OUTPUT_DIR),
        "suggested_folder": "",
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
        "outputs": _list_output_files(),
    }


# ─── Endpointy Klipów Wideo ───────────────────────────────────────────────────


@app.post("/api/clips/upload")
async def api_upload_clips(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    added: list[dict[str, Any]] = []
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
            clip_data = _register_clip_file(dest, orig_name, is_external=False)
            added.append(clip_data)
        except Exception as exc:
            if dest.exists():
                dest.unlink(missing_ok=True)
            errors.append(f"{orig_name}: {exc}")

    return {"added": added, "errors": errors}


@app.post("/api/clips/import-folder")
def api_import_folder(req: ImportFolderRequest) -> dict[str, Any]:
    folder = Path(req.folder_path.strip().strip('"').strip("'"))
    if not folder.exists() or not folder.is_dir():
        raise HTTPException(status_code=400, detail=f"Folder nie istnieje: {folder}")

    iterator = folder.rglob("*") if req.recursive else folder.iterdir()
    video_files = [
        p for p in iterator
        if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS
    ]
    video_files.sort(key=lambda p: _natural_sort_key(p.name))

    if not video_files:
        raise HTTPException(status_code=404, detail="Nie znaleziono żadnych plików wideo w tym folderze.")

    added: list[dict[str, Any]] = []
    errors: list[str] = []
    for vf in video_files:
        try:
            added.append(_register_clip_file(vf, vf.name, is_external=True))
        except Exception as exc:
            errors.append(f"{vf.name}: {exc}")

    return {"added": added, "errors": errors, "folder": str(folder)}


@app.post("/api/browse-folder")
def api_browse_folder() -> dict[str, Any]:
    """Otwiera systemowe okno wyboru folderu Windows (tkinter)."""
    result: dict[str, Any] = {"path": "", "supported": True}

    def _pick() -> None:
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            chosen = filedialog.askdirectory(title="Wybierz folder z przyciętymi filmami")
            root.destroy()
            result["path"] = chosen or ""
        except Exception as exc:
            result["supported"] = False
            result["error"] = str(exc)

    t = threading.Thread(target=_pick)
    t.start()
    t.join(timeout=120)
    return result


@app.post("/api/clips/reorder")
def api_reorder_clips(req: ReorderRequest) -> dict[str, Any]:
    with state_lock:
        valid = [cid for cid in req.clip_ids if cid in clips_store]
        remaining = [cid for cid in clip_order if cid in clips_store and cid not in valid]
        clip_order.clear()
        clip_order.extend(valid + remaining)
        return {"clip_ids": list(clip_order)}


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
        return _clip_public_dict(clip)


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

    # Szybka rozdzielczość podglądu (maks. 960px po dłuższym boku) z zachowaniem proporcji źródła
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
    if clip["thumb_path"].exists():
        clip["thumb_path"].unlink(missing_ok=True)
    fx_prev = clip.get("fx_preview_path")
    if fx_prev and Path(fx_prev).exists():
        Path(fx_prev).unlink(missing_ok=True)

    return {"deleted": clip_id}


@app.post("/api/clips/clear")
def api_clear_clips() -> dict[str, Any]:
    with state_lock:
        to_remove = list(clips_store.values())
        clips_store.clear()
        clip_order.clear()

    for clip in to_remove:
        if not clip["is_external"] and clip["path"].exists():
            clip["path"].unlink(missing_ok=True)
        if clip["thumb_path"].exists():
            clip["thumb_path"].unlink(missing_ok=True)
        fx_prev = clip.get("fx_preview_path")
        if fx_prev and Path(fx_prev).exists():
            Path(fx_prev).unlink(missing_ok=True)

    return {"cleared": len(to_remove)}


@app.get("/api/clips/{clip_id}/thumb")
def api_clip_thumb(clip_id: str) -> FileResponse:
    with state_lock:
        clip = clips_store.get(clip_id)
    if not clip or not clip["thumb_path"].exists():
        raise HTTPException(status_code=404, detail="Brak miniatury.")
    return FileResponse(str(clip["thumb_path"]), media_type="image/jpeg")


@app.get("/api/clips/{clip_id}/stream")
def api_clip_stream(clip_id: str) -> FileResponse:
    with state_lock:
        clip = clips_store.get(clip_id)
    if not clip or not clip["path"].exists():
        raise HTTPException(status_code=404, detail="Nie znaleziono pliku klipu.")
    return FileResponse(str(clip["path"]))


# ─── Endpointy Podkładu Muzycznego ────────────────────────────────────────────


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
            **meta,
        }
        pub = _music_public_dict(current_music)

    if old and old["path"].exists() and old["path"] != dest:
        old["path"].unlink(missing_ok=True)

    return {"music": pub}


@app.delete("/api/music")
def api_delete_music() -> dict[str, Any]:
    global current_music
    with state_lock:
        old = current_music
        current_music = None
    if old and old["path"].exists():
        old["path"].unlink(missing_ok=True)
    return {"removed": True}


@app.get("/api/music/stream")
def api_music_stream() -> FileResponse:
    with state_lock:
        music = current_music
    if not music or not music["path"].exists():
        raise HTTPException(status_code=404, detail="Brak załadowanego podkładu muzycznego.")
    return FileResponse(str(music["path"]))


@app.post("/api/music/transcribe-lyrics")
def api_transcribe_lyrics(req: TranscribeLyricsRequest) -> dict[str, Any]:
    with state_lock:
        music = dict(current_music) if current_music else None
    if not music or not music["path"].exists():
        raise HTTPException(status_code=400, detail="Najpierw dodaj podkład muzyczny (MP3/WAV).")
    try:
        res = transcribe_music_lyrics(
            music_path=Path(music["path"]),
            music_start=max(0.0, float(req.music_start)),
            duration=max(1.0, min(600.0, float(req.duration))),
            loop_music=bool(req.loop_music),
            language=(req.language or None),
            model_size=req.model_size or "small",
            prompt=req.prompt,
        )
        return res
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Błąd rozpoznawania tekstu piosenki: {exc}") from exc


# ─── Endpointy Renderowania & Wyników ─────────────────────────────────────────


@app.post("/api/render")
def api_start_render(req: RenderRequest) -> dict[str, Any]:
    with state_lock:
        # Sprawdź czy nie trwa już inny render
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

    out_filename = _safe_output_name(req.output_name)
    out_path = OUTPUT_DIR / out_filename
    # Jeśli plik istnieje, dopisz sufiks żeby nie nadpisać poprzedniej kompilacji
    if out_path.exists():
        stem = out_path.stem
        counter = 2
        while (OUTPUT_DIR / f"{stem}_{counter}.mp4").exists():
            counter += 1
        out_path = OUTPUT_DIR / f"{stem}_{counter}.mp4"

    config = MontageConfig(
        clips=selected_clips,
        output_path=out_path,
        resolution_preset=req.resolution_preset,
        fit_mode=req.fit_mode,
        fps=req.fps,
        quality=req.quality,
        transition=req.transition,
        transition_duration=max(0.0, min(3.0, req.transition_duration)),
        video_fade_in=max(0.0, min(5.0, req.video_fade_in)),
        video_fade_out=max(0.0, min(5.0, req.video_fade_out)),
        orig_audio_volume=max(0.0, min(2.0, req.orig_audio_volume)),
        sfx_volume=max(0.0, min(2.0, req.sfx_volume)),
        music_path=music_snapshot["path"] if music_snapshot else None,
        music_duration=float(music_snapshot["duration"]) if music_snapshot else 0.0,
        music_volume=max(0.0, min(2.0, req.music_volume)),
        music_start=max(0.0, req.music_start),
        loop_music=req.loop_music,
        music_fade_in=max(0.0, min(10.0, req.music_fade_in)),
        music_fade_out=max(0.0, min(10.0, req.music_fade_out)),
        lyrics=LyricsConfig(
            enabled=bool(req.lyrics_enabled),
            mode="manual" if req.lyrics_mode == "manual" else "auto",
            style=req.lyrics_style,
            position=req.lyrics_position,
            accent_color=req.lyrics_accent_color,
            scale=max(0.6, min(1.6, float(req.lyrics_scale))),
            offset=max(-3.0, min(3.0, float(req.lyrics_offset))),
            language=(req.lyrics_language.strip() if req.lyrics_language else None),
            model_size=req.lyrics_model_size or "small",
            prompt=(req.lyrics_prompt.strip() if req.lyrics_prompt else None),
            raw_text=req.lyrics_text,
            cues=list(req.lyrics_cues or []),
        )
        if req.lyrics_enabled
        else None,
    )

    job_id = uuid.uuid4().hex[:12]
    cancel_event = threading.Event()
    job_state: dict[str, Any] = {
        "job_id": job_id,
        "status": "running",
        "percent": 0.0,
        "stage": "Uruchamianie FFmpeg...",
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
        with state_lock:
            job_state["percent"] = prog.percent
            job_state["stage"] = prog.stage
            job_state["current_time"] = prog.current_time
            job_state["total_time"] = prog.total_time
            job_state["log_tail"] = prog.log_tail

    def _worker() -> None:
        try:
            res = render_montage(config, _progress_cb, cancel_event)
            with state_lock:
                job_state["status"] = "done"
                job_state["percent"] = 100.0
                job_state["stage"] = "Kompilacja gotowa!"
                job_state["result"] = {
                    **res,
                    "url": f"/api/outputs/{res['filename']}",
                    "download_url": f"/api/outputs/{res['filename']}?download=1",
                }
        except RenderCancelled as exc:
            if out_path.exists():
                out_path.unlink(missing_ok=True)
            with state_lock:
                job_state["status"] = "cancelled"
                job_state["stage"] = str(exc)
        except Exception as exc:
            if out_path.exists():
                out_path.unlink(missing_ok=True)
            with state_lock:
                job_state["status"] = "error"
                job_state["error"] = str(exc)
                job_state["stage"] = "Błąd renderowania"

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
    if os.name == "nt":
        os.startfile(str(OUTPUT_DIR))  # type: ignore[attr-defined]
        return JSONResponse({"opened": True, "path": str(OUTPUT_DIR)})
    return JSONResponse({"opened": False, "path": str(OUTPUT_DIR)})


# ─── Uruchamianie serwera ─────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(description="Montaż Kompilacji Wideo — lokalny serwer webowy")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="Nie otwieraj przeglądarki automatycznie")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    print(f"\n  🎬 Montaż Kompilacji Wideo działa pod adresem: {url}\n")

    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
