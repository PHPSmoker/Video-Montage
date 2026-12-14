"""Living Edit Recipe (.ecmix) — czysty, bez-zależnościowy format projektu Video Montage Studio i MCP."""

from __future__ import annotations

import copy
import json
import os
import time
from pathlib import Path
from typing import Any

RECIPE_VERSION = 1
RECIPE_EXT = ".ecmix"
RECIPE_APP = "video-montage-studio"

DEFAULT_MUSIC: dict[str, Any] = {
    "path": None,
    "volume": 0.75,
    "start": 0.0,
    "loop": True,
    "fade_in": 0.5,
    "fade_out": 1.5,
}

DEFAULT_SETTINGS: dict[str, Any] = {
    "transition": "fade",
    "transition_duration": 0.5,
    "transition_whoosh": False,
    "beat_sync": False,
    "orig_audio_volume": 0.25,
    "smart_audio_ducking": True,
    "normalize_clip_audio": True,
    "sfx_volume": 0.85,
    "resolution_preset": "16:9_1080",
    "fit_mode": "blur",
    "fps": 30,
    "quality": "balanced",
    "video_fade_in": 0.3,
    "video_fade_out": 0.5,
    "output_name": "",
}

DEFAULT_LYRICS: dict[str, Any] = {
    "enabled": False,
    "style": "text_cutout",
    "position": "upper",
    "accent_color": "cyan",
    "scale": 1.0,
    "offset": 0.0,
    "language": None,
    "model_size": "auto",
    "text": "",
    "cues": [],
}


def _to_path_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _to_opt_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return round(float(value), 3)
    except (TypeError, ValueError):
        return None


def _normalize_effect(fx: Any) -> dict[str, Any] | None:
    if isinstance(fx, dict):
        return copy.deepcopy(fx)
    to_dict = getattr(fx, "to_dict", None)
    if callable(to_dict):
        res = to_dict()
        if isinstance(res, dict):
            return copy.deepcopy(res)
    return None


def _normalize_clip(clip: Any) -> dict[str, Any] | None:
    if isinstance(clip, dict):
        raw_path = clip.get("path")
        transition = clip.get("transition")
        raw_effects = clip.get("effects") or []
        action_peak = clip.get("action_peak_sec")
        action_reason = clip.get("action_reason")
        action_score = clip.get("action_score")
    else:
        raw_path = getattr(clip, "path", None)
        transition = getattr(clip, "transition", None)
        raw_effects = getattr(clip, "effects", None) or []
        action_peak = getattr(clip, "action_peak_sec", None)
        action_reason = getattr(clip, "action_reason", None)
        action_score = getattr(clip, "action_score", None)

    path_str = _to_path_str(raw_path)
    if not path_str:
        return None

    effects: list[dict[str, Any]] = []
    for fx in raw_effects:
        norm_fx = _normalize_effect(fx)
        if norm_fx is not None:
            effects.append(norm_fx)

    return {
        "path": path_str,
        "transition": str(transition) if transition else None,
        "effects": effects,
        "action_peak_sec": _to_opt_float(action_peak),
        "action_reason": str(action_reason).strip() if action_reason else None,
        "action_score": _to_opt_float(action_score),
    }


def _normalize_music(music: dict[str, Any] | None) -> dict[str, Any]:
    out = copy.deepcopy(DEFAULT_MUSIC)
    if isinstance(music, dict):
        for key, val in music.items():
            if key == "path":
                out["path"] = _to_path_str(val)
            else:
                out[key] = copy.deepcopy(val)
    return out


def _normalize_settings(settings: dict[str, Any] | None) -> dict[str, Any]:
    out = copy.deepcopy(DEFAULT_SETTINGS)
    if isinstance(settings, dict):
        for key, val in settings.items():
            if val is not None:
                out[key] = copy.deepcopy(val)
    return out


def _normalize_lyrics(lyrics: dict[str, Any] | None) -> dict[str, Any]:
    out = copy.deepcopy(DEFAULT_LYRICS)
    if isinstance(lyrics, dict):
        for key, val in lyrics.items():
            if key == "cues":
                out["cues"] = copy.deepcopy(val) if isinstance(val, list) else []
            elif key == "language":
                out["language"] = str(val).strip() if val else None
            elif key == "text":
                out["text"] = str(val) if val is not None else ""
            elif val is not None:
                out[key] = copy.deepcopy(val)
    return out


def build_recipe_dict(
    clips: list[Any],
    music: dict[str, Any] | None = None,
    settings: dict[str, Any] | None = None,
    lyrics: dict[str, Any] | None = None,
    source: str = "gui",
    *,
    created_at: float | None = None,
) -> dict[str, Any]:
    """Tworzy znormalizowany słownik projektu .ecmix (RECIPE_VERSION = 1)."""
    now = round(time.time(), 3)
    safe_source = source if source in ("gui", "mcp", "autosave") else "gui"

    norm_clips: list[dict[str, Any]] = []
    for item in clips or []:
        c = _normalize_clip(item)
        if c is not None:
            norm_clips.append(c)

    return {
        "version": RECIPE_VERSION,
        "app": RECIPE_APP,
        "source": safe_source,
        "created_at": round(float(created_at), 3) if created_at is not None else now,
        "updated_at": now,
        "clips": norm_clips,
        "music": _normalize_music(music),
        "settings": _normalize_settings(settings),
        "lyrics": _normalize_lyrics(lyrics),
    }


def _ensure_ecmix_path(path: str | Path) -> Path:
    target = Path(path).expanduser()
    if target.suffix.lower() != RECIPE_EXT:
        target = target.with_name(target.name + RECIPE_EXT)
    return target


def save_recipe(path: str | Path, recipe: dict[str, Any]) -> Path:
    """Zapisuje plik projektu .ecmix atomowo (.tmp -> os.replace), dopisując rozszerzenie jeśli brak."""
    if not isinstance(recipe, dict):
        raise ValueError("Recipe must be a dictionary.")

    target = _ensure_ecmix_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    payload = build_recipe_dict(
        clips=recipe.get("clips") or [],
        music=recipe.get("music"),
        settings=recipe.get("settings"),
        lyrics=recipe.get("lyrics"),
        source=str(recipe.get("source") or "gui"),
        created_at=recipe.get("created_at"),
    )
    payload["updated_at"] = round(time.time(), 3)

    tmp_path = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_path, target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return target.resolve()


def load_recipe(path: str | Path) -> dict[str, Any]:
    """Wczytuje i waliduje projekt .ecmix, uzupełnia bezpieczne domyślne pola i raportuje brakujące pliki."""
    src = Path(path).expanduser()
    if not src.is_file():
        raise FileNotFoundError(f"Plik projektu nie istnieje: {src}")

    try:
        raw = json.loads(src.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Uszkodzony plik projektu JSON ({src.name}): {exc}") from exc

    if not isinstance(raw, dict):
        raise ValueError(f"Nieprawidłowa struktura pliku projektu: {src.name}")

    version = raw.get("version", 1)
    if not isinstance(version, int) or version < 1:
        raise ValueError(f"Nieprawidłowy numer wersji projektu: {version!r}")
    if version > RECIPE_VERSION:
        raise ValueError(
            f"Projekt wymaga nowszej wersji Video Montage Studio (wersja pliku: {version}, obsługiwana: {RECIPE_VERSION})."
        )

    clips_raw = raw.get("clips")
    if clips_raw is not None and not isinstance(clips_raw, list):
        raise ValueError("Pole 'clips' w pliku projektu musi być listą.")

    recipe = build_recipe_dict(
        clips=clips_raw or [],
        music=raw.get("music") if isinstance(raw.get("music"), dict) else None,
        settings=raw.get("settings") if isinstance(raw.get("settings"), dict) else None,
        lyrics=raw.get("lyrics") if isinstance(raw.get("lyrics"), dict) else None,
        source=str(raw.get("source") or "gui"),
        created_at=raw.get("created_at"),
    )
    if isinstance(raw.get("updated_at"), (int, float)):
        recipe["updated_at"] = round(float(raw["updated_at"]), 3)

    missing_files: list[str] = []
    seen_missing: set[str] = set()

    for clip in recipe["clips"]:
        p = Path(clip["path"])
        if not p.is_file():
            key = str(p).lower()
            if key not in seen_missing:
                seen_missing.add(key)
                missing_files.append(clip["path"])

    music_path = recipe["music"].get("path")
    if music_path:
        mp = Path(music_path)
        if not mp.is_file():
            key = str(mp).lower()
            if key not in seen_missing:
                seen_missing.add(key)
                missing_files.append(music_path)

    recipe["missing_files"] = missing_files
    return recipe


def get_autosave_path(workspace_dir: str | Path) -> Path:
    """Zwraca domyślną ścieżkę auto-zapisu ostatniej sesji (workspace/last_session.ecmix)."""
    return Path(workspace_dir) / "last_session.ecmix"
