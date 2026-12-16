"""Silnik kinetycznych napisów piosenki (Kinetic Lyrics) dla Video Montage Studio.

Funkcje:
- Automatyczna synchronizacja słów z dowolnego podkładu muzycznego (faster-whisper + EQ pod wokal + cache).
- Parsowanie ręcznych napisów: LRC, SRT, prosty format 'start-end | tekst' lub lista słowników cue.
- Generowanie stylowych napisów ASS (libass w FFmpeg): kinetic_bold, neon_glow, glass_cinema,
  karaoke_highlight, minimal_clean — z płynnymi animacjami wejścia (pop-in / glow / karaoke).
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import logging
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from ffmpeg_utils import BASE_DIR, SUBPROCESS_FLAGS, find_ffmpeg_binaries, probe_audio

logger = logging.getLogger(__name__)

LYRICS_CACHE_DIR = BASE_DIR / "workspace" / "lyrics_cache"
LYRICS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
LYRICS_CACHE_VERSION = "v4"

_WHISPER_LOCK = threading.Lock()
_WHISPER_MODELS: dict[tuple[str, str, str], Any] = {}
_CUDA_READY: bool | None = None
_CUDA_DLL_DIRS_ADDED: bool = False
_CUDA_DLL_DIR_HANDLES: list[Any] = []
_VALID_WHISPER_SIZES = ("tiny", "base", "small", "medium", "large-v3", "large-v3-turbo")

_WHISPER_MODEL_SIZES: dict[str, str] = {
    "tiny": "~75 MB",
    "tiny.en": "~75 MB",
    "base": "~145 MB",
    "base.en": "~145 MB",
    "small": "~480 MB",
    "small.en": "~480 MB",
    "medium": "~1.5 GB",
    "medium.en": "~1.5 GB",
    "large-v2": "~3.0 GB",
    "large-v3": "~3.0 GB",
    "large-v3-turbo": "~1.6 GB",
    "turbo": "~1.6 GB",
}

_WHISPER_MODEL_REPOS_FALLBACK: dict[str, str] = {
    "tiny": "Systran/faster-whisper-tiny",
    "tiny.en": "Systran/faster-whisper-tiny.en",
    "base": "Systran/faster-whisper-base",
    "base.en": "Systran/faster-whisper-base.en",
    "small": "Systran/faster-whisper-small",
    "small.en": "Systran/faster-whisper-small.en",
    "medium": "Systran/faster-whisper-medium",
    "medium.en": "Systran/faster-whisper-medium.en",
    "large-v2": "Systran/faster-whisper-large-v2",
    "large-v3": "Systran/faster-whisper-large-v3",
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
}

LYRICS_STYLES: list[dict[str, Any]] = [
    {
        "id": "text_cutout",
        "label": "Text Cutout (Ciemny kadr + naturalny kolor w wielkich literach)",
        "label_en": "Text Cutout (Dark BG + Natural Clip Color Inside Giant Letters)",
        "description": "Ciemna strefa wszędzie poza napisami — wielkie grube litery płyną przez środek i odsłaniają naturalny kolor i jasność gry.",
        "description_en": "Darkened moody background everywhere outside the text — giant bold letters glide across the center revealing the natural vivid clip inside.",
    },
    {
        "id": "light_drift",
        "label": "Light Drift (Przyciemniony kadr + światło w ruchu)",
        "label_en": "Light Drift (Moody Dim + Glowing Drifting Text)",
        "description": "Nastrojowo lekko przyciemniony kadr gry z winietą i świetliste napisy przesuwające się w bok (tryb Screen — rozjaśniają grę bez czarnych ramek).",
        "description_en": "Moody dimmed gameplay with subtle vignette and luminous text drifting sideways (Screen blend illuminates the game with zero dark outlines).",
    },
    {
        "id": "kinetic_bold",
        "label": "Kinetic Bold (Viral Shorts / RL Edit)",
        "label_en": "Kinetic Bold (Viral Shorts / RL Edit)",
        "description": "Wielkie, dynamiczne słowa ALL-CAPS (1–2 wyrazy naraz) z szybkim pop-in i delikatną poświatą.",
        "description_en": "Big punchy ALL-CAPS words (1–2 at a time) with snappy pop-in zoom and soft shadow.",
    },
    {
        "id": "neon_glow",
        "label": "Neon Glow (Dwuwarstwowy blask)",
        "label_en": "Neon Glow (Dual-Layer Aura)",
        "description": "Nowoczesny tekst z kolorową neonową poświatą w tle i ostrym białym środkiem.",
        "description_en": "Modern kinetic text with a vibrant colored neon aura behind crisp white letters.",
    },
    {
        "id": "glass_cinema",
        "label": "Glass Cinema (Duże półprzezroczyste)",
        "label_en": "Glass Cinema (Large Translucent)",
        "description": "Duża, półprzezroczysta typografia wtapiająca się w kadr bez zasłaniania akcji.",
        "description_en": "Large semi-transparent typography that blends into gameplay without blocking action.",
    },
    {
        "id": "karaoke_highlight",
        "label": "Karaoke Highlight (Podświetlane słowa)",
        "label_en": "Karaoke Highlight (Active Word Pop)",
        "description": "Krótkie frazy (3–4 słowa), w których aktualnie śpiewane słowo podświetla się kolorem.",
        "description_en": "Short 3–4 word phrases where the currently sung word highlights in accent color.",
    },
    {
        "id": "minimal_clean",
        "label": "Minimal Clean (Estetyczny)",
        "label_en": "Minimal Clean (Aesthetic)",
        "description": "Czysta, nowoczesna typografia bez przesady z miękkim wejściem i wyjściem.",
        "description_en": "Clean modern typography with subtle shadow and smooth fade transitions.",
    },
]

LYRICS_POSITIONS: list[dict[str, Any]] = [
    {"id": "upper", "label": "Góra-środek (idealne do gier)", "label_en": "Upper-center (best for gameplay)", "y_frac": 0.28},
    {"id": "center", "label": "Środek ekranu (styl Edit)", "label_en": "Center screen (Edit style)", "y_frac": 0.48},
    {"id": "lower", "label": "Dół-środek (nad opisem TT/YT)", "label_en": "Lower-center (above TT/YT UI)", "y_frac": 0.72},
]

LYRICS_COLORS: list[dict[str, str]] = [
    {"id": "white", "label": "Biały", "label_en": "White", "hex": "#ffffff"},
    {"id": "cyan", "label": "Cyjan / Neon", "label_en": "Cyan / Neon", "hex": "#38e8ff"},
    {"id": "magenta", "label": "Róż / Magenta", "label_en": "Pink / Magenta", "hex": "#ff4fd8"},
    {"id": "gold", "label": "Złoty", "label_en": "Gold", "hex": "#ffd15c"},
    {"id": "violet", "label": "Fiolet", "label_en": "Violet", "hex": "#a855f7"},
    {"id": "lime", "label": "Limonkowy", "label_en": "Lime", "hex": "#84ff3b"},
    {"id": "red", "label": "Czerwony", "label_en": "Red", "hex": "#ff3b5c"},
]

_VALID_STYLE_IDS = {s["id"] for s in LYRICS_STYLES}
_VALID_POS_MAP = {p["id"]: float(p["y_frac"]) for p in LYRICS_POSITIONS}
_COLOR_HEX_MAP = {c["id"]: c["hex"] for c in LYRICS_COLORS}

# Typowe halucynacje Whispera dla CAŁYCH segmentów podczas partii czysto instrumentalnych
# (NIGDY nie stosować per-słowo w środku zdania, bo usuwało np. słowo "you"!)
_HALLUCINATION_RE = re.compile(
    r"^(thank you|thanks for watching|thank you for watching|subscribe|like and subscribe|"
    r"music|instrumental|applause|laughter|silence|subtitles by|captions by|amara\.org|www\..*|\.+|\s*)$",
    re.IGNORECASE,
)
_WEAK_SINGLE_HALLUCINATION_RE = re.compile(r"^(you|bye|thanks|thank you)\.?$", re.IGNORECASE)

# Krótkie słowa łączące, które warto skleić z kolejnym wyrazem w trybie kinetic (np. "ONE DAY", "FOR YOU")
_SHORT_CONNECTORS = {
    "a", "an", "the", "to", "of", "in", "on", "at", "by", "for", "my", "me", "we", "he", "she",
    "it", "is", "be", "am", "are", "was", "i", "i'm", "i'll", "i'd", "you", "you'll", "you're",
    "your", "our", "this", "that", "so", "no", "oh", "ooh", "hey", "na", "w", "z", "i", "do",
    "na", "nie", "to", "że", "bo", "się", "już", "tak", "jak", "tu", "tam", "co", "kto",
}


@dataclass
class LyricWord:
    start: float
    end: float
    text: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "start": round(float(self.start), 3),
            "end": round(float(self.end), 3),
            "text": self.text,
        }


@dataclass
class LyricsConfig:
    enabled: bool = False
    mode: str = "auto"  # "auto" (Whisper z muzyki) | "manual" (z tekstu/cues)
    style: str = "kinetic_bold"
    position: str = "upper"  # "upper" | "center" | "lower"
    accent_color: str = "cyan"
    scale: float = 1.0  # 0.6 - 1.6
    offset: float = 0.0  # przesunięcie w sekundach (-2.0 .. +2.0)
    language: str | None = None  # np. "en", "pl", None = auto
    model_size: str = "auto"  # "auto" (large-v3-turbo na CUDA, small na CPU) | "base" | "small" | "medium" | "large-v3-turbo"
    prompt: str | None = None  # opcjonalna podpowiedź tekstu piosenki dla Whispera
    raw_text: str | None = None  # opcjonalny ręczny tekst (LRC / SRT / start-end | tekst)
    cues: list[dict[str, Any]] = field(default_factory=list)


def is_whisper_available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def ensure_whisper_installed() -> bool:
    """Sprawdza dostępność faster-whisper bez uruchamiania cichego `pip install` w runtime HTTP.
    Instalacją zależności zajmuje się `START.bat` przy starcie aplikacji."""
    return is_whisper_available()


def _hex_to_ass_color(hex_color: str, alpha: int = 0) -> str:
    """Konwertuje #RRGGBB + alpha (0=nieprzezroczysty, 255=niewidoczny) na format ASS &HAABBGGRR."""
    h = hex_color.strip().lstrip("#")
    if len(h) != 6:
        h = "ffffff"
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    a = max(0, min(255, int(alpha)))
    return f"&H{a:02X}{b:02X}{g:02X}{r:02X}"


def _fmt_ass_time(sec: float) -> str:
    s = max(0.0, float(sec))
    cs = int(round(s * 100))
    hrs = cs // 360000
    cs %= 360000
    mins = cs // 6000
    cs %= 6000
    secs = cs // 100
    centis = cs % 100
    return f"{hrs}:{mins:02d}:{secs:02d}.{centis:02d}"


def _escape_ass_text(text: str) -> str:
    t = text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def escape_ffmpeg_filter_path(path: Path) -> str:
    """Bezpiecznie escapuje ścieżkę pliku (szczególnie Windows C:\\...) do użycia w filtrze FFmpeg ass='...'."""
    s = str(path.resolve()).replace("\\", "/")
    s = s.replace(":", "\\:").replace("'", "\\'").replace("[", "\\[").replace("]", "\\]")
    return s


def build_ass_filter_expr(ass_path: Path) -> str:
    escaped = escape_ffmpeg_filter_path(ass_path)
    return f"ass=filename='{escaped}'"


def is_light_blend_style(style: str | None) -> bool:
    return (style or "").strip() == "light_drift"


def build_lyrics_video_lines(
    in_label: str,
    out_label: str,
    ass_path: Path,
    style: str,
    width: int,
    height: int,
    fps: int,
    total_dur: float,
) -> list[str]:
    """
    Buduje linie filter_complex nakładające napisy na strumień wideo [in_label] -> [out_label].
    - 'text_cutout': prawdziwa maska (maskedmerge natywnie w yuv420p, bez kosztownej konwersji całego filmu do RGB) —
      ciemny kadr poza literami, naturalny pełny kolor klipu w środku wielkich liter przesuwających się przez środek!
    - 'light_drift': przyciemniony kadr + świetlisty tekst mieszany trybem Screen w RGB (gbrp).
    """
    ass_expr = build_ass_filter_path_expr(ass_path)
    if (style or "").strip() == "text_cutout":
        src_dark = f"{out_label}_s0"
        src_nat = f"{out_label}_s1"
        dark_lbl = f"{out_label}_dark"
        nat_lbl = f"{out_label}_nat"
        mask_y0 = f"{out_label}_my"
        mask_c0 = f"{out_label}_mc0"
        mask_u = f"{out_label}_mu"
        mask_v = f"{out_label}_mv"
        mask_lbl = f"{out_label}_mask"
        return [
            f"[{in_label}]format=yuv420p,split=2[{src_dark}][{src_nat}]",
            f"[{src_dark}]eq=brightness=-0.22:contrast=0.98:saturation=0.58:gamma=0.78[{dark_lbl}]",
            f"[{src_nat}]eq=brightness=0.04:contrast=1.08:saturation=1.18:gamma=1.08[{nat_lbl}]",
            (
                f"color=c=black:s={width}x{height}:r={fps}:d={total_dur + 0.5:.3f},"
                f"format=yuv420p,{ass_expr},setsar=1,settb=AVTB,setpts=PTS-STARTPTS,"
                f"lutyuv=y='clip((val-16)*255/219,0,255)',split=2[{mask_y0}][{mask_c0}]"
            ),
            f"[{mask_c0}]scale=iw/2:ih/2:flags=fast_bilinear,split=2[{mask_u}][{mask_v}]",
            (
                f"[{mask_y0}][{mask_u}][{mask_v}]"
                f"mergeplanes=map0s=0:map0p=0:map1s=1:map1p=0:map2s=2:map2p=0:format=yuv420p[{mask_lbl}]"
            ),
            f"[{dark_lbl}][{nat_lbl}][{mask_lbl}]maskedmerge,trim=0:{total_dur:.3f},setpts=PTS-STARTPTS,format=yuv420p[{out_label}]",
        ]
    if is_light_blend_style(style):
        dim_lbl = f"{out_label}_dim"
        lyr_lbl = f"{out_label}_lyr"
        return [
            f"[{in_label}]eq=brightness=-0.11:contrast=1.14:saturation=1.08,vignette=PI/4.2,format=gbrp[{dim_lbl}]",
            (
                f"color=c=black:s={width}x{height}:r={fps}:d={total_dur:.3f},"
                f"format=gbrp,{ass_expr},format=gbrp,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[{lyr_lbl}]"
            ),
            f"[{dim_lbl}][{lyr_lbl}]blend=all_mode=screen:all_opacity=0.95:shortest=1,format=yuv420p[{out_label}]",
        ]
    return [f"[{in_label}]{ass_expr},format=yuv420p[{out_label}]"]


def build_ass_filter_path_expr(ass_path: Path) -> str:
    return build_ass_filter_expr(ass_path)


def _clean_word_token(raw: str) -> str:
    w = raw.strip()
    # Usuń znaki interpunkcyjne z brzegów, zostaw apostrofy wewnątrz (I'll, You'll, Don't)
    w = re.sub(r'^[\s.,!?;:"„”()\[\]♪♫\-–—]+|[\s.,!?;:"„”()\[\]♪♫\-–—]+$', "", w)
    return w


def _extract_vocal_wav(
    music_path: Path,
    out_wav: Path,
    music_start: float,
    duration: float,
    loop_music: bool = True,
) -> Path:
    """Wycina dokładny fragment piosenki (16kHz mono WAV) z precyzyjnym seekiem po `-i` bez zniekształcania dykcji."""
    ffmpeg_path, _ = find_ffmpeg_binaries()
    cmd = [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "error"]
    if loop_music:
        cmd.extend(["-stream_loop", "-1"])
    cmd.extend([
        "-i", str(music_path),
        "-ss", f"{max(0.0, music_start):.3f}",
        "-t", f"{max(0.5, duration):.3f}",
        "-vn",
        "-ar", "16000",
        "-ac", "1",
        "-c:a", "pcm_s16le",
        str(out_wav),
    ])
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        creationflags=SUBPROCESS_FLAGS,
    )
    if proc.returncode != 0 or not out_wav.is_file():
        raise RuntimeError(f"Nie udało się wyodrębnić fragmentu audio do napisów: {proc.stderr.strip()}")
    return out_wav


def _register_venv_cuda_dll_dirs() -> None:
    """Rejestruje katalogi DLL zainstalowanych pakietów nvidia-cublas-cu12 / nvidia-cudnn-cu12 w .venv na Windows."""
    global _CUDA_DLL_DIRS_ADDED
    if _CUDA_DLL_DIRS_ADDED or os.name != "nt":
        return
    _CUDA_DLL_DIRS_ADDED = True
    nvidia_root = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
    if not nvidia_root.is_dir():
        return

    candidate_dirs: list[Path] = []
    for sub in ("cublas/bin", "cudnn/bin", "cuda_runtime/bin", "cuda_nvrtc/bin"):
        d = nvidia_root / sub
        if d.is_dir():
            candidate_dirs.append(d)
    try:
        for child in nvidia_root.iterdir():
            bin_dir = child / "bin"
            if bin_dir.is_dir() and bin_dir not in candidate_dirs:
                candidate_dirs.append(bin_dir)
    except OSError:
        pass

    current_path = os.environ.get("PATH", "")
    path_parts = [p.lower() for p in current_path.split(os.pathsep) if p]
    for d in candidate_dirs:
        ds = str(d)
        try:
            handle = os.add_dll_directory(ds)
            _CUDA_DLL_DIR_HANDLES.append(handle)
        except Exception:
            pass
        if ds.lower() not in path_parts:
            current_path = ds + os.pathsep + current_path
            path_parts.append(ds.lower())
    os.environ["PATH"] = current_path


def _probe_win_dll(dll_name: str) -> bool:
    """Bezpiecznie sprawdza, czy wymagana biblioteka CUDA/cuDNN DLL daje się załadować na Windows."""
    try:
        ctypes.WinDLL(dll_name)
        return True
    except OSError:
        pass
    try:
        # winmode=0 uwzględnia też systemowy PATH (np. CUDA Toolkit zainstalowany globalnie)
        ctypes.WinDLL(dll_name, winmode=0)
        return True
    except OSError:
        return False


def _is_cuda_whisper_ready() -> bool:
    """Jednorazowy pre-check CUDA + cublas/cudnn DLL (w tym z .venv) na Windows, żeby uniknąć crashy i zbędnego pobierania 1.6 GB."""
    global _CUDA_READY
    if _CUDA_READY is not None:
        return _CUDA_READY
    _register_venv_cuda_dll_dirs()
    try:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() <= 0:
            _CUDA_READY = False
            return False
    except Exception as exc:
        logger.info("Whisper CUDA niedostępna (%s) — używam trybu CPU (int8).", exc)
        _CUDA_READY = False
        return False

    if os.name == "nt":
        if not _probe_win_dll("cublas64_12.dll"):
            logger.info(
                "Whisper CUDA niedostępna (brak cublas64_12.dll — opcjonalne pakiety CUDA pominięte) — "
                "automatyczny fallback na CPU (int8, model small)."
            )
            _CUDA_READY = False
            return False

        # CTranslate2 >= 4.5 wymaga również cuDNN 9 (lub 8 w starszych buildach) przy transkrypcji Whisper
        has_cudnn_ops = _probe_win_dll("cudnn_ops64_9.dll") or _probe_win_dll("cudnn_ops_infer64_8.dll")
        has_cudnn_cnn = _probe_win_dll("cudnn_cnn64_9.dll") or _probe_win_dll("cudnn_cnn_infer64_8.dll")
        if not (has_cudnn_ops and has_cudnn_cnn):
            logger.info(
                "Whisper CUDA niedostępna (brak bibliotek cuDNN: cudnn_ops64_9.dll / cudnn_cnn64_9.dll) — "
                "automatyczny fallback na CPU (int8, model small)."
            )
            _CUDA_READY = False
            return False

    _CUDA_READY = True
    return True


def _resolve_whisper_model_size(requested: str | None) -> str:
    """Dla 'auto' wybiera large-v3-turbo na GPU CUDA (błyskawiczny ~1.5s/30s, najlepszy na muzykę) lub small na CPU."""
    req = (requested or "auto").strip().lower()
    if req in _VALID_WHISPER_SIZES:
        return req
    return "large-v3-turbo" if _is_cuda_whisper_ready() else "small"


def _resolve_whisper_repo_id(model_size: str) -> str | None:
    """Mapuje nazwę modelu Whisper (np. 'large-v3-turbo', 'small') na identyfikator repozytorium HuggingFace."""
    raw = (model_size or "").strip()
    if not raw:
        return None
    if "/" in raw:
        return raw
    size = _resolve_whisper_model_size(raw) if raw.lower() == "auto" else raw.lower()
    try:
        from faster_whisper import utils as fw_utils

        models_map = getattr(fw_utils, "_MODELS", None)
        if isinstance(models_map, dict) and size in models_map:
            return str(models_map[size])
    except Exception:
        pass
    return _WHISPER_MODEL_REPOS_FALLBACK.get(size)


def _get_whisper_model_size_label(model_size: str) -> str:
    """Zwraca orientacyjny rozmiar modelu do wyświetlenia w komunikacie pobierania (np. '~1.6 GB')."""
    raw = (model_size or "").strip().lower()
    size = _resolve_whisper_model_size(raw) if raw in ("", "auto") else raw
    return _WHISPER_MODEL_SIZES.get(size, "")


def _get_hf_hub_cache_dir() -> Path:
    """Wyznacza standardowy katalog cache HuggingFace Hub bez twardej zależności od wnętrzności biblioteki."""
    env_hub = os.environ.get("HF_HUB_CACHE", "").strip()
    if env_hub:
        return Path(env_hub).expanduser()
    env_home = os.environ.get("HF_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser() / "hub"
    xdg_cache = os.environ.get("XDG_CACHE_HOME", "").strip()
    if xdg_cache:
        return Path(xdg_cache).expanduser() / "huggingface" / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


def _is_whisper_model_cached(model_size: str) -> bool:
    """
    Bezpiecznie sprawdza, czy dany model faster-whisper jest już lokalnie pobrany (RAM / lokalna ścieżka / cache HF).
    Nigdy nie rzuca wyjątków i nie wymaga dodatkowych zależności.
    """
    try:
        raw = (model_size or "").strip()
        if not raw:
            return False
        size = _resolve_whisper_model_size(raw) if raw.lower() == "auto" else raw

        # 1. Już załadowany w pamięci procesu
        if any(k[0] == size for k in _WHISPER_MODELS):
            return True

        # 2. Lokalna ścieżka katalogu z modelem CTranslate2
        local_dir = Path(size)
        if local_dir.is_dir() and (local_dir / "model.bin").is_file():
            return True

        repo_id = _resolve_whisper_repo_id(size)
        if not repo_id:
            return False

        # 3. Oficjalny check przez huggingface_hub.try_to_load_from_cache (bez dostępu do sieci)
        try:
            from huggingface_hub import try_to_load_from_cache

            model_bin = try_to_load_from_cache(repo_id=repo_id, filename="model.bin")
            if isinstance(model_bin, (str, os.PathLike)):
                model_path = Path(model_bin)
                if model_path.is_file() and model_path.stat().st_size > 0:
                    cfg_hit = try_to_load_from_cache(repo_id=repo_id, filename="config.json")
                    if isinstance(cfg_hit, (str, os.PathLike)) and Path(cfg_hit).is_file():
                        return True
            return False
        except Exception:
            pass

        # 4. Fallback bez huggingface_hub: bezpośredni skan standardowego cache HF
        repo_folder = _get_hf_hub_cache_dir() / f"models--{repo_id.replace('/', '--')}" / "snapshots"
        if repo_folder.is_dir():
            for snap in repo_folder.iterdir():
                if not snap.is_dir():
                    continue
                bin_f = snap / "model.bin"
                cfg_f = snap / "config.json"
                if bin_f.is_file() and cfg_f.is_file() and bin_f.stat().st_size > 0:
                    return True
        return False
    except Exception:
        return False


def _format_model_download_message(model_size: str, ui_lang: str | None = None) -> str:
    """Buduje jasny, uczciwy komunikat o jednorazowym pobieraniu wag modelu z HuggingFace."""
    size_label = _get_whisper_model_size_label(model_size)
    model_desc = f"{model_size}, {size_label}" if size_label else model_size
    if (ui_lang or "").strip().lower() == "en":
        return (
            f"One-time Whisper AI model download ({model_desc}) — "
            f"may take 1–3 min, next time it loads instantly from disk..."
        )
    return (
        f"Jednorazowe pobieranie modelu AI Whisper ({model_desc}) — "
        f"może potrwać 1–3 min, następnym razem startuje natychmiastowo z dysku..."
    )


def _whisper_cpu_threads() -> int:
    return min(8, os.cpu_count() or 4)


def _prepare_whisper_model_files(
    size: str,
    progress_cb: Callable[[str, int, str], None] | None = None,
    pct_download: int = 38,
    pct_load: int = 45,
    ui_lang: str | None = None,
) -> None:
    """
    Sprawdza cache modelu przed ładowaniem:
    - jeśli modelu nie ma lokalnie, raportuje etap 'model_download' (widoczny w UI z rozmiarem i ETA 1–3 min)
      i pobiera wagi przez faster_whisper.utils.download_model, a następnie przechodzi do 'model';
    - jeśli model jest już w cache, od razu raportuje etap 'model'.
    """
    cached = _is_whisper_model_cached(size)
    if not cached:
        msg = _format_model_download_message(size, ui_lang=ui_lang)
        logger.info("[Whisper] %s", msg)
        if progress_cb:
            progress_cb("model_download", pct_download, msg)
        try:
            from faster_whisper import utils as fw_utils

            dl_fn = getattr(fw_utils, "download_model", None)
            if callable(dl_fn):
                dl_fn(size)
        except Exception as exc:
            # Jeśli wstępny download_model zgłosi problem, WhisperModel podejmie standardową próbę lub zwróci czytelny błąd
            logger.debug("Wstępne pobranie modelu %s przez download_model nie powiodło się: %s", size, exc)

    if progress_cb:
        progress_cb("model", pct_load, f"Ładowanie modelu Whisper ({size})...")


def _get_whisper_model(
    model_size: str,
    progress_cb: Callable[[str, int, str], None] | None = None,
    pct_download: int = 38,
    pct_load: int = 45,
    ui_lang: str | None = None,
) -> tuple[Any, str, str]:
    """
    Ładuje (i buforuje w pamięci) model faster-whisper; wykonuje jednorazowy pre-check CUDA,
    w przeciwnym razie bezpiecznie używa CPU int8 (z raportowaniem jednorazowego pobierania modelu).
    Zwraca: (model, device_name, active_model_size).
    """
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    from faster_whisper import WhisperModel

    is_auto = (model_size or "auto").strip().lower() == "auto"
    size = _resolve_whisper_model_size(model_size)
    with _WHISPER_LOCK:
        use_cuda = _is_cuda_whisper_ready()
        if use_cuda:
            cuda_key = (size, "cuda", "float16")
            if cuda_key in _WHISPER_MODELS:
                return _WHISPER_MODELS[cuda_key], "cuda", size
            _prepare_whisper_model_files(
                size=size,
                progress_cb=progress_cb,
                pct_download=pct_download,
                pct_load=pct_load,
                ui_lang=ui_lang,
            )
            try:
                model = WhisperModel(size, device="cuda", compute_type="float16")
                _WHISPER_MODELS[cuda_key] = model
                return model, "cuda", size
            except Exception as exc:
                global _CUDA_READY
                _CUDA_READY = False
                logger.warning(
                    "[Whisper] Nie udało się załadować modelu %s na CUDA (%s) — "
                    "automatyczny fallback na CPU (int8).",
                    size,
                    exc,
                )
                if is_auto:
                    size = "small"

        cpu_key = (size, "cpu", "int8")
        if cpu_key in _WHISPER_MODELS:
            return _WHISPER_MODELS[cpu_key], "cpu", size
        _prepare_whisper_model_files(
            size=size,
            progress_cb=progress_cb,
            pct_download=pct_download,
            pct_load=pct_load,
            ui_lang=ui_lang,
        )
        model = WhisperModel(
            size,
            device="cpu",
            compute_type="int8",
            cpu_threads=_whisper_cpu_threads(),
        )
        _WHISPER_MODELS[cpu_key] = model
        return model, "cpu", size


def _load_wav_float32_mono(wav_path: Path) -> Any:
    """Wczytuje 16kHz mono 16-bit PCM WAV bezpośrednio do tablicy float32 (omija błędy PyAV na Pythonie 3.13+)."""
    import wave
    import numpy as np

    with wave.open(str(wav_path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def _run_whisper_transcribe(
    model_size: str,
    wav_path: Path,
    language: str | None,
    prompt: str | None,
    progress_cb: Callable[[str, int, str], None] | None = None,
    pct_start: int = 55,
    pct_end: int = 95,
    ui_lang: str | None = None,
) -> tuple[list[LyricWord], str]:
    """Wykonuje transkrypcję z word_timestamps=True, vad_filter=False (bez wycinania śpiewu), beam_size=5 i płynnym progresem."""
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

    audio_arr = _load_wav_float32_mono(wav_path)
    audio_dur = max(1.0, len(audio_arr) / 16000.0)

    def _exec(model_obj: Any, device_name: str, active_size: str) -> tuple[list[LyricWord], str]:
        last_pct = pct_start
        if progress_cb:
            progress_cb("transcribe", pct_start, f"Rozpoznawanie słów Whisper ({active_size}, {device_name.upper()})...")
        segments, info = model_obj.transcribe(
            audio_arr,
            language=(language or None),
            word_timestamps=True,
            vad_filter=False,
            beam_size=5,
            condition_on_previous_text=False,
            no_speech_threshold=0.95,
            log_prob_threshold=-1.5,
            initial_prompt=(prompt.strip() if prompt and prompt.strip() else None),
        )
        words: list[LyricWord] = []
        span_pct = max(1, pct_end - pct_start)
        for seg in segments:
            seg_end = float(getattr(seg, "end", 0.0) or 0.0)
            pct = pct_start + int(min(1.0, seg_end / audio_dur) * span_pct)
            if progress_cb and pct > last_pct:
                last_pct = pct
                progress_cb(
                    "transcribe",
                    min(pct_end, pct),
                    f"Rozpoznawanie słów ({min(seg_end, audio_dur):.1f}s / {audio_dur:.1f}s)...",
                )
            seg_text = (seg.text or "").strip()
            if not seg_text or _HALLUCINATION_RE.match(seg_text):
                continue
            no_sp = float(getattr(seg, "no_speech_prob", 0.0) or 0.0)
            avg_lp = float(getattr(seg, "avg_logprob", 0.0) or 0.0)
            if _WEAK_SINGLE_HALLUCINATION_RE.match(seg_text) and no_sp > 0.65:
                continue
            # Odfiltruj wyłącznie bardzo pewne halucynacje w czystych partiach instrumentalnych
            if no_sp > 0.96 and avg_lp < -1.35:
                continue
            if seg.words:
                for w in seg.words:
                    raw_tok = str(w.word or "")
                    tok = _clean_word_token(raw_tok)
                    if not tok:
                        continue
                    st = max(0.0, float(w.start))
                    en = max(st + 0.12, float(w.end))
                    # Sklejaj subwordy z apostrofem/łącznikiem (np. "o" + "'clock" -> "o'clock", "I" + "'m" -> "I'm")
                    is_cont = (bool(raw_tok) and not raw_tok[0].isspace()) or tok.startswith(("'", "’"))
                    if is_cont and words and (st - words[-1].end) <= 0.35:
                        words[-1].text = f"{words[-1].text}{tok}"
                        words[-1].end = max(words[-1].end, en)
                    else:
                        words.append(LyricWord(start=st, end=en, text=tok))
            else:
                toks = [_clean_word_token(x) for x in seg_text.split()]
                toks = [t for t in toks if t]
                if toks:
                    seg_dur = max(0.2, float(seg.end) - float(seg.start))
                    step = seg_dur / len(toks)
                    for idx, tok in enumerate(toks):
                        st = max(0.0, float(seg.start) + idx * step)
                        en = max(st + 0.12, st + step)
                        words.append(LyricWord(start=st, end=en, text=tok))
        detected_lang = getattr(info, "language", "") or (language or "en")
        return words, detected_lang

    pct_dl = min(38, pct_start)
    pct_ld = min(48, pct_start)
    model, dev, active_size = _get_whisper_model(
        model_size,
        progress_cb=progress_cb,
        pct_download=pct_dl,
        pct_load=pct_ld,
        ui_lang=ui_lang,
    )
    try:
        return _exec(model, dev, active_size)
    except Exception as exc:
        if dev == "cuda":
            global _CUDA_READY
            _CUDA_READY = False
            logger.warning(
                "[Whisper] Błąd CUDA podczas transkrypcji modelu %s (%s) — ponawiam bezpiecznie na CPU (int8).",
                active_size,
                exc,
            )
            fallback_req = "small" if (model_size or "auto").strip().lower() == "auto" else active_size
            with _WHISPER_LOCK:
                _WHISPER_MODELS.pop((active_size, "cuda", "float16"), None)
            cpu_model, _cpu_dev, cpu_size = _get_whisper_model(
                fallback_req,
                progress_cb=progress_cb,
                pct_download=pct_dl,
                pct_load=pct_ld,
                ui_lang=ui_lang,
            )
            return _exec(cpu_model, "cpu", cpu_size)
        raise


def _audio_content_hash(path: Path) -> str:
    """Błyskawiczny content-hash pliku audio: sha1(size + pierwsze 64KB + ostatnie 64KB)."""
    chunk_size = 65536
    size = path.stat().st_size
    h = hashlib.sha1()
    h.update(str(size).encode("ascii"))
    with path.open("rb") as f:
        if size <= chunk_size * 2:
            h.update(f.read())
        else:
            h.update(f.read(chunk_size))
            f.seek(max(0, size - chunk_size))
            h.update(f.read(chunk_size))
    return h.hexdigest()[:16]


def _slice_track_words_for_window(
    track_words: list[LyricWord],
    music_start: float,
    duration: float,
    track_duration: float,
    loop_music: bool,
) -> list[LyricWord]:
    """Przycina i przesuwa słowa zapisane w osi czasu utworu do okna montażu [music_start, music_start + duration]."""
    out: list[LyricWord] = []
    safe_start = max(0.0, float(music_start))
    safe_dur = max(0.1, float(duration))
    t_dur = float(track_duration) if track_duration and track_duration > 0.2 else 0.0

    if loop_music and t_dur > 0.2:
        # Iteruj po kolejnych pętlach utworu pokrywających [safe_start, safe_start + safe_dur]
        first_cycle = int(math.floor(safe_start / t_dur))
        last_cycle = int(math.floor((safe_start + safe_dur) / t_dur))
        for cycle in range(first_cycle, last_cycle + 1):
            cycle_offset = cycle * t_dur - safe_start
            for w in track_words:
                st = w.start + cycle_offset
                en = w.end + cycle_offset
                if en <= 0.02 or st >= safe_dur - 0.05:
                    continue
                st_c = max(0.0, st)
                en_c = min(safe_dur, max(st_c + 0.12, en))
                out.append(LyricWord(start=st_c, end=en_c, text=w.text))
    else:
        for w in track_words:
            st = w.start - safe_start
            en = w.end - safe_start
            if en <= 0.02 or st >= safe_dur - 0.05:
                continue
            st_c = max(0.0, st)
            en_c = min(safe_dur, max(st_c + 0.12, en))
            out.append(LyricWord(start=st_c, end=en_c, text=w.text))

    out.sort(key=lambda item: item.start)
    return out


def _find_cached_track_lyrics(
    base_prefix: str,
    req_start: float,
    req_end: float,
) -> tuple[list[LyricWord], str, float] | None:
    """Szuka w cache wpisu (pełny utwór lub buforowane okno) pokrywającego żądany zakres utworu [req_start, req_end]."""
    full_file = LYRICS_CACHE_DIR / f"{base_prefix}_full.json"
    candidates: list[Path] = []
    if full_file.is_file():
        candidates.append(full_file)
    candidates.extend(sorted(LYRICS_CACHE_DIR.glob(f"{base_prefix}_win_*.json")))

    for fp in candidates:
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
            c_start = float(data.get("window_start", 0.0))
            c_end = float(data.get("window_end", 0.0))
            c_track_dur = float(data.get("track_duration", c_end))
            if c_start <= req_start + 0.05 and c_end >= req_end - 0.05:
                words = [LyricWord(**w) for w in data.get("words") or []]
                return words, str(data.get("language", "")), c_track_dur
        except Exception:
            continue
    return None


def transcribe_music_lyrics(
    music_path: Path,
    music_start: float = 0.0,
    duration: float = 30.0,
    loop_music: bool = True,
    language: str | None = None,
    model_size: str = "auto",
    prompt: str | None = None,
    use_cache: bool = True,
    progress_cb: Callable[[str, int, str], None] | None = None,
    ui_lang: str | None = None,
) -> dict[str, Any]:
    """
    Rozpoznaje tekst piosenki z dokładnymi timestampami słów dla zadanego okna czasowego [music_start, music_start+duration].
    Cache'uje po content-hashu pliku audio w osi czasu utworu (cały utwór tylko dla krótkich plików <= 60s,
    a dla standardowych piosenek zgrabne buforowane okno z zapasem ±2s/±5s), więc drobna zmiana `music_start`
    lub długości montażu trafia w cache bez mielenia całej 3–5 min piosenki na CPU.
    Zwraca słownik: {'words': [...], 'language': 'en', 'cached': bool, 'formatted_text': '...'}.
    """
    if not music_path.is_file():
        raise FileNotFoundError(f"Plik muzyczny nie istnieje: {music_path}")
    if not is_whisper_available():
        raise RuntimeError(
            "Pakiet faster-whisper nie jest zainstalowany w bieżącym środowisku Python. "
            "Uruchom ponownie START.bat (pobiera wymagane dodatki automatycznie) lub użyj trybu ręcznego LRC/SRT."
        )

    def _report(stage: str, pct: int, msg: str) -> None:
        if progress_cb:
            try:
                progress_cb(stage, pct, msg)
            except Exception:
                pass

    _report("cache", 10, "Sprawdzanie pamięci podręcznej napisów...")

    content_hash = _audio_content_hash(music_path)
    track_dur = 0.0
    try:
        track_dur = float(probe_audio(music_path).get("duration") or 0.0)
    except Exception:
        track_dur = 0.0

    safe_start = max(0.0, float(music_start))
    safe_dur = max(0.5, float(duration))
    effective_dur = track_dur if track_dur > 0.2 else (safe_start + safe_dur)

    prompt_clean = (prompt or "").strip()
    prompt_hash = hashlib.sha1(prompt_clean.encode("utf-8")).hexdigest()[:8] if prompt_clean else "noprompt"
    lang_norm = (language or "").strip().lower() or "auto"
    size_norm = _resolve_whisper_model_size(model_size)
    base_prefix = f"lyrics_{LYRICS_CACHE_VERSION}_{content_hash}_{size_norm}_{lang_norm}_{prompt_hash}"

    # Wyznacz realnie potrzebne zakresy utworu (nie miel całego 3–5 min utworu dla krótkiej rolki!)
    needed_spans: list[tuple[float, float]] = []
    is_short_full_track = track_dur > 0.2 and track_dur <= 60.0
    if is_short_full_track:
        needed_spans.append((0.0, track_dur))
    elif loop_music and track_dur > 0.2:
        wrapped_start = safe_start % track_dur
        if safe_dur >= track_dur:
            needed_spans.append((0.0, track_dur))
        elif wrapped_start + safe_dur <= track_dur:
            needed_spans.append((wrapped_start, wrapped_start + safe_dur))
        else:
            # Montaż przechodzi przez koniec piosenki i zawija na jej początek -> dwa krótkie zakresy
            tail_start = wrapped_start
            head_end = min(track_dur, (wrapped_start + safe_dur) - track_dur)
            needed_spans.append((tail_start, track_dur))
            if head_end > 0.1:
                needed_spans.append((0.0, head_end))
    else:
        req_start = min(effective_dur, safe_start)
        req_end = min(effective_dur, safe_start + safe_dur)
        if req_end > req_start + 0.05:
            needed_spans.append((req_start, req_end))

    if not needed_spans:
        needed_spans.append((0.0, min(effective_dur, max(1.0, safe_dur))))

    combined_track_words: list[LyricWord] = []
    detected_lang = language or ""
    cached_tdur = track_dur
    all_cached = True
    missing_spans: list[tuple[float, float, float, float, Path]] = []

    for r_st, r_en in needed_spans:
        if use_cache:
            hit = _find_cached_track_lyrics(base_prefix, r_st, r_en)
            if hit is not None:
                c_words, c_lang, c_tdur = hit
                combined_track_words.extend(c_words)
                if not detected_lang and c_lang:
                    detected_lang = c_lang
                if not cached_tdur and c_tdur:
                    cached_tdur = c_tdur
                continue

        all_cached = False
        if is_short_full_track:
            win_start, win_end = 0.0, track_dur
            cache_file = LYRICS_CACHE_DIR / f"{base_prefix}_full.json"
        else:
            # Zgrabne buforowane okno z zapasem ±2s/±5s wyrównane do 5s (szybkie na CPU, a drobna korekta trafia w cache)
            win_start = 0.0 if r_st <= 2.0 else max(0.0, math.floor((r_st - 2.0) / 5.0) * 5.0)
            win_end = min(effective_dur, max(win_start + 10.0, math.ceil((r_en + 5.0) / 5.0) * 5.0))
            cache_file = LYRICS_CACHE_DIR / f"{base_prefix}_win_{int(win_start)}_{int(win_end)}.json"
        missing_spans.append((r_st, r_en, win_start, win_end, cache_file))

    if all_cached:
        sliced = _slice_track_words_for_window(
            track_words=combined_track_words,
            music_start=safe_start,
            duration=safe_dur,
            track_duration=track_dur or cached_tdur,
            loop_music=loop_music,
        )
        _report("done", 100, "Wczytano z pamięci podręcznej.")
        return {
            "words": [w.to_dict() for w in sliced],
            "language": detected_lang or "en",
            "cached": True,
            "formatted_text": format_cues_as_editable_text(sliced),
        }

    temp_dir = Path(tempfile.mkdtemp(prefix="lyrics_whisper_"))
    try:
        total_missing = len(missing_spans)
        for idx, (_r_st, _r_en, win_start, win_end, cache_file) in enumerate(missing_spans):
            _report("extract", 20 + idx * 10, "Wyodrębnianie ścieżki wokalu...")
            win_dur = max(0.5, win_end - win_start)
            wav_path = _extract_vocal_wav(
                music_path=music_path,
                out_wav=temp_dir / f"vocal_slice_{idx}.wav",
                music_start=win_start,
                duration=win_dur,
                loop_music=False,
            )
            seg_pct_start = 55 + int((idx / total_missing) * 40)
            seg_pct_end = 55 + int(((idx + 1) / total_missing) * 40)
            rel_words, lang_out = _run_whisper_transcribe(
                model_size=model_size,
                wav_path=wav_path,
                language=language,
                prompt=prompt,
                progress_cb=_report,
                pct_start=seg_pct_start,
                pct_end=seg_pct_end,
                ui_lang=ui_lang,
            )
            if lang_out:
                detected_lang = lang_out

            # Przenieś czasy słów do bezwzględnej osi czasu utworu
            span_words = [
                LyricWord(
                    start=max(0.0, win_start + w.start),
                    end=max(win_start + w.start + 0.12, win_start + w.end),
                    text=w.text,
                )
                for w in rel_words
            ]
            combined_track_words.extend(span_words)

            cache_payload = {
                "version": LYRICS_CACHE_VERSION,
                "content_hash": content_hash,
                "window_start": round(win_start, 3),
                "window_end": round(win_end, 3),
                "track_duration": round(effective_dur, 3),
                "language": detected_lang or "en",
                "words": [w.to_dict() for w in span_words],
            }
            try:
                cache_file.write_text(json.dumps(cache_payload, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass

        # Deduplikacja słów jeśli dwa okna nachodziły na siebie
        combined_track_words.sort(key=lambda item: item.start)
        deduped: list[LyricWord] = []
        for w in combined_track_words:
            if deduped and abs(w.start - deduped[-1].start) < 0.08 and w.text.lower() == deduped[-1].text.lower():
                continue
            deduped.append(w)

        sliced = _slice_track_words_for_window(
            track_words=deduped,
            music_start=safe_start,
            duration=safe_dur,
            track_duration=track_dur or effective_dur,
            loop_music=loop_music,
        )
        _report("done", 100, "Zakończono rozpoznawanie tekstu.")
        return {
            "words": [w.to_dict() for w in sliced],
            "language": detected_lang or "en",
            "cached": False,
            "formatted_text": format_cues_as_editable_text(sliced),
        }
    finally:
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)


def format_cues_as_editable_text(cues: list[LyricWord] | list[dict[str, Any]]) -> str:
    """Formatuje listę słów/fraz do czytelnego, łatwego w edycji formatu: '0.50-1.15 | ONE DAY'."""
    lines: list[str] = []
    for item in cues:
        if isinstance(item, LyricWord):
            st, en, txt = item.start, item.end, item.text
        else:
            st = float(item.get("start", 0.0))
            en = float(item.get("end", st + 0.5))
            txt = str(item.get("text", "")).strip()
        if txt:
            lines.append(f"{st:.2f}-{en:.2f} | {txt}")
    return "\n".join(lines)


def _parse_srt_time(s: str) -> float:
    m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)", s.strip())
    if not m:
        return 0.0
    h, mn, sc, ms = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4).ljust(3, "0")[:3])
    return h * 3600 + mn * 60 + sc + ms / 1000.0


def parse_lyrics_text(
    raw_text: str,
    total_duration: float,
    music_start: float = 0.0,
) -> list[LyricWord]:
    """
    Parsuje ręcznie podany tekst napisów:
    - format edytora: `1.20-1.85 | ONE DAY`
    - format LRC: `[00:35.10] One day you'll leave this world behind` (automatycznie przesuwany o -music_start)
    - format SRT: `00:00:01,200 --> 00:00:02,800`
    - zwykły tekst bez czasów: równomiernie rozłożony po liniach w czasie total_duration.
    """
    text = (raw_text or "").strip()
    if not text:
        return []

    # 1. Format prosty: "start-end | tekst"
    simple_re = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*\|\s*(.+?)\s*$")
    simple_cues: list[LyricWord] = []
    for line in text.splitlines():
        m = simple_re.match(line)
        if m:
            st = float(m.group(1))
            en = float(m.group(2))
            txt = m.group(3).strip()
            if txt and en > st:
                simple_cues.append(LyricWord(start=st, end=en, text=txt))
    if simple_cues:
        return sorted(simple_cues, key=lambda c: c.start)

    # 2. Format LRC: [mm:ss.xx] tekst
    lrc_re = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)")
    lrc_rows: list[tuple[float, str]] = []
    for line in text.splitlines():
        for m in lrc_re.finditer(line):
            ts = int(m.group(1)) * 60 + float(m.group(2))
            content = m.group(3).strip()
            if content:
                lrc_rows.append((ts, content))
    if lrc_rows:
        lrc_rows.sort(key=lambda x: x[0])
        cues: list[LyricWord] = []
        for idx, (ts, content) in enumerate(lrc_rows):
            rel_start = ts - music_start
            next_ts = lrc_rows[idx + 1][0] if idx + 1 < len(lrc_rows) else ts + 3.0
            rel_end = min(total_duration, next_ts - music_start)
            if rel_end <= 0.05 or rel_start >= total_duration - 0.05:
                continue
            rel_start = max(0.0, rel_start)
            # Rozbij linię LRC na słowa z proporcjonalnym czasem
            words = [w for w in content.split() if w.strip()]
            if not words:
                continue
            span = max(0.25, rel_end - rel_start)
            step = span / len(words)
            for wi, w in enumerate(words):
                cues.append(LyricWord(start=rel_start + wi * step, end=rel_start + (wi + 1) * step, text=w))
        return cues

    # 3. Format SRT
    srt_re = re.compile(r"(\d+:\d+:\d+[,.]\d+)\s*-->\s*(\d+:\d+:\d+[,.]\d+)")
    if srt_re.search(text):
        cues = []
        blocks = re.split(r"\r?\n\s*\r?\n", text)
        for blk in blocks:
            lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
            ts_idx = next((i for i, ln in enumerate(lines) if srt_re.search(ln)), None)
            if ts_idx is None:
                continue
            m = srt_re.search(lines[ts_idx])
            assert m is not None
            st = _parse_srt_time(m.group(1))
            en = _parse_srt_time(m.group(2))
            body = " ".join(lines[ts_idx + 1 :]).strip()
            if body and en > st:
                cues.append(LyricWord(start=st, end=en, text=body))
        if cues:
            return sorted(cues, key=lambda c: c.start)

    # 4. Zwykły tekst (każda linia rozłożona równomiernie)
    plain_lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not plain_lines:
        return []
    usable = max(1.0, total_duration - 0.6)
    step = usable / len(plain_lines)
    return [
        LyricWord(start=0.3 + i * step, end=0.3 + (i + 1) * step - 0.08, text=ln)
        for i, ln in enumerate(plain_lines)
    ]


def parse_cues_list(raw_cues: list[dict[str, Any]] | list[LyricWord]) -> list[LyricWord]:
    out: list[LyricWord] = []
    for item in raw_cues or []:
        if isinstance(item, LyricWord):
            if item.text.strip() and item.end > item.start:
                out.append(item)
            continue
        if not isinstance(item, dict):
            continue
        txt = str(item.get("text") or "").strip()
        try:
            st = float(item.get("start", 0.0))
            en = float(item.get("end", st + 0.4))
        except (TypeError, ValueError):
            continue
        if txt and en > st:
            out.append(LyricWord(start=max(0.0, st), end=max(st + 0.1, en), text=txt))
    out.sort(key=lambda w: w.start)
    return out


def _group_kinetic_bursts(words: list[LyricWord], max_chars: int = 12, max_words: int = 2) -> list[LyricWord]:
    """
    Inteligentnie grupuje pojedyncze słowa w 1–2 wyrazowe mocne „strzały” kinetyczne
    (jak w viralowych editach: 'ONE DAY', 'FOR YOU', 'BEHIND', 'REMEMBER').
    """
    if not words:
        return []
    # Jeśli wejście zawiera już gotowe frazy (wielowyrazowe), zachowaj je bez ponownego sklejania
    if any(" " in w.text.strip() for w in words):
        return words

    bursts: list[LyricWord] = []
    i = 0
    n = len(words)
    while i < n:
        cur = words[i]
        cur_low = cur.text.lower()
        if i + 1 < n and max_words >= 2:
            nxt = words[i + 1]
            gap = nxt.start - cur.end
            combined = f"{cur.text} {nxt.text}"
            should_pair = (
                gap <= 0.35
                and len(combined) <= max_chars
                and not (nxt.text[:1].isupper() and cur.text[:1].islower())
                and (cur_low in _SHORT_CONNECTORS or len(cur.text) <= 3 or (len(cur.text) <= 4 and len(nxt.text) <= 4))
            )
            if should_pair:
                bursts.append(LyricWord(start=cur.start, end=nxt.end, text=combined))
                i += 2
                continue
        bursts.append(LyricWord(start=cur.start, end=cur.end, text=cur.text))
        i += 1

    # Zapobiegnij nakładaniu się kolejnych słów (czysty hard-swap w rytm muzyki!)
    cleaned: list[LyricWord] = []
    for idx, b in enumerate(bursts):
        st = b.start
        en = b.end
        if idx + 1 < len(bursts):
            nxt_st = bursts[idx + 1].start
            # Lekko dociągnij koniec, żeby nie było „martwej dziury” między słowami w tej samej frazie
            if 0.0 < nxt_st - en <= 0.22:
                en = nxt_st - 0.02
            elif en > nxt_st - 0.02:
                en = max(st + 0.14, nxt_st - 0.02)
        else:
            en = en + 0.18
        cleaned.append(LyricWord(start=st, end=en, text=b.text))
    return cleaned


def _group_karaoke_lines(words: list[LyricWord], max_words: int = 4, max_chars: int = 24) -> list[list[LyricWord]]:
    """Grupuje słowa w krótkie 3–4 wyrazowe linie pod tryb karaoke_highlight."""
    if not words:
        return []
    lines: list[list[LyricWord]] = []
    cur_line: list[LyricWord] = []
    cur_chars = 0

    for w in words:
        gap = (w.start - cur_line[-1].end) if cur_line else 0.0
        w_len = len(w.text)
        if cur_line and (
            len(cur_line) >= max_words
            or cur_chars + 1 + w_len > max_chars
            or gap > 0.75
        ):
            lines.append(cur_line)
            cur_line = []
            cur_chars = 0
        cur_line.append(w)
        cur_chars += (1 if cur_chars else 0) + w_len

    if cur_line:
        lines.append(cur_line)
    return lines


def generate_lyrics_ass(
    words: list[LyricWord],
    out_ass_path: Path,
    width: int,
    height: int,
    total_duration: float,
    style: str = "kinetic_bold",
    position: str = "upper",
    accent_color: str = "cyan",
    scale: float = 1.0,
    offset: float = 0.0,
) -> Path:
    """Generuje kompletny plik napisów ASS gotowy do wypalenia filtrem FFmpeg `ass=`."""
    style_id = style if style in _VALID_STYLE_IDS else "kinetic_bold"
    y_frac = _VALID_POS_MAP.get(position, 0.28)
    accent_hex = _COLOR_HEX_MAP.get(accent_color, "#38e8ff")
    scale_clamped = max(0.6, min(1.6, float(scale)))
    offset_clamped = max(-3.0, min(3.0, float(offset)))

    # Przesuń i odfiltruj słowa poza zakresem filmu
    shifted: list[LyricWord] = []
    for w in words:
        st = w.start + offset_clamped
        en = w.end + offset_clamped
        if en <= 0.02 or st >= total_duration - 0.02:
            continue
        shifted.append(
            LyricWord(
                start=max(0.0, st),
                end=min(total_duration, max(st + 0.14, en)),
                text=w.text.strip(),
            )
        )

    pos_x = int(round(width * 0.5))
    pos_y = int(round(height * y_frac))

    # Responsywny rozmiar fontu dopasowany zarówno do pionu 9:16 (1080x1920), jak i poziomu 16:9 (1920x1080)
    is_portrait = height > width
    base_unit = width if is_portrait else int(height * 0.92)

    white_solid = _hex_to_ass_color("#ffffff", 0)
    white_soft = _hex_to_ass_color("#ffffff", 22)
    white_glass = _hex_to_ass_color("#ffffff", 118)  # ~54% widoczności (nowoczesny glass blend!)
    accent_solid = _hex_to_ass_color(accent_hex, 0)
    accent_glow = _hex_to_ass_color(accent_hex, 72)
    black_outline = _hex_to_ass_color("#05070d", 36)
    black_shadow = _hex_to_ass_color("#000000", 125)
    soft_shadow = _hex_to_ass_color("#000000", 165)

    if style_id == "text_cutout":
        # Maska Track Matte: wielkie, wysokie i masywne białe litery (Impact) na czarnym tle
        # Tam gdzie biały -> 100% naturalny kolor klipu; tam gdzie czarny -> przyciemniony kadr!
        font_name = "Impact"
        font_size = int(round(base_unit * 0.42 * scale_clamped))
        pure_white = _hex_to_ass_color("#ffffff", 0)
        no_col = _hex_to_ass_color("#000000", 255)
        style_defs = [
            f"Style: CutoutMask,{font_name},{font_size},{pure_white},{pure_white},{no_col},{no_col},1,0,0,0,108,100,2,0,1,0,0,5,0,0,0,1",
        ]
    elif style_id == "light_drift":
        # Trzy warstwy czystego światła na czarnym tle (bez czarnej ramki!) do mieszania trybem Screen w RGB
        font_name = "Impact"
        font_size = int(round(base_unit * 0.165 * scale_clamped))
        aura_col = _hex_to_ass_color(accent_hex, 118)  # szerokie ambientowe światło rozjaśniające kadr
        glow_col = _hex_to_ass_color(accent_hex, 62)   # średnia poświata wokół liter
        core_col = _hex_to_ass_color("#ffffff", 46)    # jasny, lekko świetlisty rdzeń liter
        no_col = _hex_to_ass_color("#000000", 255)
        style_defs = [
            f"Style: LightAura,{font_name},{font_size},{aura_col},{aura_col},{no_col},{no_col},1,0,0,0,100,100,4,0,1,0,0,5,30,30,30,1",
            f"Style: LightGlow,{font_name},{font_size},{glow_col},{glow_col},{no_col},{no_col},1,0,0,0,100,100,4,0,1,0,0,5,30,30,30,1",
            f"Style: LightCore,{font_name},{font_size},{core_col},{core_col},{no_col},{no_col},1,0,0,0,100,100,4,0,1,0,0,5,30,30,30,1",
        ]
    elif style_id == "kinetic_bold":
        font_name = "Impact"
        font_size = int(round(base_unit * 0.145 * scale_clamped))
        style_defs = [
            f"Style: Main,{font_name},{font_size},{white_soft},{accent_solid},{black_outline},{black_shadow},1,0,0,0,100,100,2,0,1,3.5,5,5,40,40,40,1",
            f"Style: Accent,{font_name},{int(font_size * 1.08)},{accent_solid},{white_solid},{black_outline},{black_shadow},1,0,0,0,100,100,2,0,1,3.5,5,5,40,40,40,1",
        ]
    elif style_id == "neon_glow":
        font_name = "Impact"
        font_size = int(round(base_unit * 0.142 * scale_clamped))
        style_defs = [
            f"Style: Glow,{font_name},{font_size},{accent_glow},{accent_glow},{accent_glow},{soft_shadow},1,0,0,0,100,100,2,0,1,9,0,5,40,40,40,1",
            f"Style: Main,{font_name},{font_size},{white_solid},{accent_solid},{black_outline},{soft_shadow},1,0,0,0,100,100,2,0,1,2.5,0,5,40,40,40,1",
        ]
    elif style_id == "glass_cinema":
        font_name = "Impact"
        font_size = int(round(base_unit * 0.175 * scale_clamped))
        glass_outline = _hex_to_ass_color(accent_hex, 170)
        style_defs = [
            f"Style: Main,{font_name},{font_size},{white_glass},{accent_glow},{glass_outline},{soft_shadow},1,0,0,0,100,100,4,0,1,2.0,3,5,30,30,30,1",
        ]
    elif style_id == "karaoke_highlight":
        font_name = "Arial Black"
        font_size = int(round(base_unit * 0.088 * scale_clamped))
        style_defs = [
            f"Style: Main,{font_name},{font_size},{white_solid},{accent_solid},{black_outline},{black_shadow},1,0,0,0,100,100,1,0,1,4,4,5,50,50,40,1",
        ]
    else:  # minimal_clean
        font_name = "Bahnschrift"
        font_size = int(round(base_unit * 0.095 * scale_clamped))
        style_defs = [
            f"Style: Main,{font_name},{font_size},{white_soft},{accent_solid},{black_outline},{soft_shadow},1,0,0,0,100,100,3,0,1,2.0,3,5,50,50,40,1",
        ]

    header = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        *style_defs,
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    events: list[str] = []

    if style_id == "karaoke_highlight":
        grouped_lines = _group_karaoke_lines(shifted, max_words=4 if is_portrait else 6, max_chars=22 if is_portrait else 36)
        dim_white = _hex_to_ass_color("#ffffff", 95)
        for line_words in grouped_lines:
            line_start = line_words[0].start
            line_end = line_words[-1].end + 0.12
            # Generujemy osobny event dla każdego aktywnego słowa w linii, dzięki czemu aktywne słowo podświetla się dokładnie na czas!
            for active_idx, active_w in enumerate(line_words):
                ev_start = active_w.start
                ev_end = line_words[active_idx + 1].start if active_idx + 1 < len(line_words) else line_end
                if ev_end <= ev_start + 0.02:
                    ev_end = ev_start + 0.12
                parts: list[str] = []
                for wi, w in enumerate(line_words):
                    safe_w = _escape_ass_text(w.text.upper())
                    if wi == active_idx:
                        parts.append(f"{{\\c{accent_solid}\\fscx108\\fscy108}}{safe_w}{{\\c{dim_white}\\fscx100\\fscy100}}")
                    elif wi < active_idx:
                        parts.append(f"{{\\c{white_solid}}}{safe_w}")
                    else:
                        parts.append(f"{{\\c{dim_white}}}{safe_w}")
                fade_tag = "\\fad(60,0)" if active_idx == 0 else ("\\fad(0,90)" if active_idx == len(line_words) - 1 else "")
                text_body = f"{{\\an5\\pos({pos_x},{pos_y}){fade_tag}}}" + " ".join(parts)
                events.append(f"Dialogue: 1,{_fmt_ass_time(ev_start)},{_fmt_ass_time(ev_end)},Main,,0,0,0,,{text_body}")

    elif style_id == "minimal_clean":
        grouped_lines = _group_karaoke_lines(shifted, max_words=3 if is_portrait else 5, max_chars=22 if is_portrait else 34)
        for line_words in grouped_lines:
            st = line_words[0].start
            en = line_words[-1].end + 0.15
            phrase = _escape_ass_text(" ".join(w.text for w in line_words))
            anim = f"{{\\an5\\pos({pos_x},{pos_y})\\fad(110,130)\\fscx95\\fscy95\\t(0,140,\\fscx100\\fscy100)}}"
            events.append(f"Dialogue: 1,{_fmt_ass_time(st)},{_fmt_ass_time(en)},Main,,0,0,0,,{anim}{phrase}")

    elif style_id == "text_cutout":
        # Wielkie, wysokie słowa płynące poziomo przez środek ekranu, odkrywając naturalny kolor klipu
        bursts = _group_kinetic_bursts(shifted, max_chars=9 if is_portrait else 14, max_words=2)
        cutout_y = int(round(height * (0.50 if position == "center" else y_frac)))
        font_px = int(round(base_unit * 0.42 * scale_clamped))
        for idx, b in enumerate(bursts):
            safe_txt = _escape_ass_text(b.text.upper())
            dur_s = max(0.18, b.end - b.start)
            dur_ms = int(round(dur_s * 1000))
            fade_in = min(85, max(35, dur_ms // 5))
            fade_out = min(95, max(40, dur_ms // 4))

            # Dopasowanie skali jeśli bardzo długie słowo, żeby całe mieściło się czytelnie w kadrze podczas dryfu
            fit_x = 108
            if len(safe_txt) >= 8:
                fit_x = max(72, int(round(108 * (7.5 / len(safe_txt)))))

            travel = int(round(min(width * 0.34, max(width * 0.16, width * 0.22 * min(1.5, dur_s)))))
            # Płynny ruch z prawej do lewej przez sam środek
            x1 = int(round(pos_x + travel * 0.5))
            x2 = int(round(pos_x - travel * 0.5))

            anim = (
                f"{{\\an5\\move({x1},{cutout_y},{x2},{cutout_y})\\fscx{fit_x}\\fscy100\\blur1.0\\fad({fade_in},{fade_out})}}"
            )
            events.append(
                f"Dialogue: 0,{_fmt_ass_time(b.start)},{_fmt_ass_time(b.end)},CutoutMask,,0,0,0,,{anim}{safe_txt}"
            )

    elif style_id == "light_drift":
        # Świetliste słowa płynnie przesuwające się w bok (rozjaśniają przyciemnioną grę pod sobą)
        bursts = _group_kinetic_bursts(shifted, max_chars=12 if is_portrait else 18, max_words=2)
        for idx, b in enumerate(bursts):
            safe_txt = _escape_ass_text(b.text.upper())
            dur_s = max(0.16, b.end - b.start)
            dur_ms = int(round(dur_s * 1000))
            fade_in = min(115, max(45, dur_ms // 4))
            fade_out = min(135, max(55, dur_ms // 3))

            fit_pct = 100
            if len(safe_txt) >= 10:
                fit_pct = max(70, int(round(100 * (9.5 / len(safe_txt)))))
            start_pct = int(round(fit_pct * 0.94))
            end_pct = int(round(fit_pct * 1.04))

            # Płynny ruch w bok (naprzemiennie lewo->prawo i prawo->lewo, proporcjonalny do czasu trwania)
            drift_px = int(round(min(width * 0.16, max(width * 0.085, width * 0.11 * min(1.5, dur_s)))))
            direction = 1 if (idx % 2 == 0) else -1
            x1 = int(round(pos_x - direction * (drift_px * 0.5)))
            x2 = int(round(pos_x + direction * (drift_px * 0.5)))
            # Minimalna rotacja wysokości między kolejnymi wyrazami dla organicznego feelingu editu
            y_jitter = (-1 if idx % 3 == 0 else (1 if idx % 3 == 1 else 0)) * int(round(height * 0.015))
            y_pos = pos_y + y_jitter

            move_and_scale = (
                f"\\an5\\move({x1},{y_pos},{x2},{y_pos})\\fad({fade_in},{fade_out})"
                f"\\fscx{start_pct}\\fscy{start_pct}\\t(0,{dur_ms},\\fscx{end_pct}\\fscy{end_pct})"
            )
            # Layer 0: szeroka wiązka światła rozjaśniająca boisko
            events.append(
                f"Dialogue: 0,{_fmt_ass_time(b.start)},{_fmt_ass_time(b.end)},LightAura,,0,0,0,,"
                f"{{{move_and_scale}\\blur44}}{safe_txt}"
            )
            # Layer 1: średni bloom wokół liter
            events.append(
                f"Dialogue: 1,{_fmt_ass_time(b.start)},{_fmt_ass_time(b.end)},LightGlow,,0,0,0,,"
                f"{{{move_and_scale}\\blur14}}{safe_txt}"
            )
            # Layer 2: ostry świetlisty rdzeń napisu
            events.append(
                f"Dialogue: 2,{_fmt_ass_time(b.start)},{_fmt_ass_time(b.end)},LightCore,,0,0,0,,"
                f"{{{move_and_scale}\\blur1.2}}{safe_txt}"
            )

    else:
        # Tryby kinetyczne: kinetic_bold, neon_glow, glass_cinema (1–2 mocne słowa naraz!)
        bursts = _group_kinetic_bursts(shifted, max_chars=12 if is_portrait else 18, max_words=2)
        for idx, b in enumerate(bursts):
            safe_txt = _escape_ass_text(b.text.upper())
            dur_ms = max(120, int(round((b.end - b.start) * 1000)))
            t_in = min(90, dur_ms // 3)
            t_settle = min(160, dur_ms // 2)
            fade_out = min(90, dur_ms // 4)

            # Dopasowanie skali jeśli wyjątkowo długie słowo (żeby nie wyszło poza krawędź pionowego ekranu)
            fit_pct = 100
            if len(safe_txt) >= 10:
                fit_pct = max(72, int(round(100 * (9.5 / len(safe_txt)))))
            pop_start = int(round(fit_pct * 0.84))
            pop_peak = int(round(fit_pct * 1.05))

            # Lekkie zróżnicowanie akcentu co 4. słowo (albo długie kluczowe słowo) w kinetic_bold
            if style_id == "neon_glow":
                glow_anim = (
                    f"{{\\an5\\pos({pos_x},{pos_y})\\blur14\\fad(40,{fade_out})"
                    f"\\fscx{pop_start}\\fscy{pop_start}"
                    f"\\t(0,{t_in},\\fscx{pop_peak}\\fscy{pop_peak})"
                    f"\\t({t_in},{t_settle},\\fscx{fit_pct}\\fscy{fit_pct})}}"
                )
                fg_anim = (
                    f"{{\\an5\\pos({pos_x},{pos_y})\\blur1.2\\fad(30,{fade_out})"
                    f"\\fscx{pop_start}\\fscy{pop_start}"
                    f"\\t(0,{t_in},\\fscx{pop_peak}\\fscy{pop_peak})"
                    f"\\t({t_in},{t_settle},\\fscx{fit_pct}\\fscy{fit_pct})}}"
                )
                events.append(f"Dialogue: 0,{_fmt_ass_time(b.start)},{_fmt_ass_time(b.end)},Glow,,0,0,0,,{glow_anim}{safe_txt}")
                events.append(f"Dialogue: 1,{_fmt_ass_time(b.start)},{_fmt_ass_time(b.end)},Main,,0,0,0,,{fg_anim}{safe_txt}")

            elif style_id == "glass_cinema":
                glass_anim = (
                    f"{{\\an5\\pos({pos_x},{pos_y})\\blur2.0\\fad(65,{fade_out})"
                    f"\\fscx{pop_start}\\fscy{pop_start}"
                    f"\\t(0,{t_settle},\\fscx{fit_pct}\\fscy{fit_pct})}}"
                )
                events.append(f"Dialogue: 0,{_fmt_ass_time(b.start)},{_fmt_ass_time(b.end)},Main,,0,0,0,,{glass_anim}{safe_txt}")

            else:  # kinetic_bold
                is_emphasis = (idx % 4 == 3) or (len(safe_txt) >= 7 and " " not in safe_txt)
                st_name = "Accent" if (is_emphasis and accent_color != "white") else "Main"
                bold_anim = (
                    f"{{\\an5\\pos({pos_x},{pos_y})\\blur1.5\\fad(30,{fade_out})"
                    f"\\fscx{pop_start}\\fscy{pop_start}"
                    f"\\t(0,{t_in},\\fscx{pop_peak}\\fscy{pop_peak})"
                    f"\\t({t_in},{t_settle},\\fscx{fit_pct}\\fscy{fit_pct})}}"
                )
                events.append(f"Dialogue: 1,{_fmt_ass_time(b.start)},{_fmt_ass_time(b.end)},{st_name},,0,0,0,,{bold_anim}{safe_txt}")

    out_ass_path.parent.mkdir(parents=True, exist_ok=True)
    out_ass_path.write_text("\n".join(header + events) + "\n", encoding="utf-8-sig")
    return out_ass_path


def resolve_lyrics_ass_for_montage(
    lyrics_cfg: LyricsConfig | None,
    music_path: Path | None,
    music_start: float,
    total_duration: float,
    loop_music: bool,
    width: int,
    height: int,
    out_ass_path: Path,
) -> tuple[Path | None, int]:
    """
    Kompletny pipeline: jeśli napisy są włączone, pozyskuje słowa (z cues / raw_text / auto-Whisper z muzyki)
    i generuje gotowy plik ASS. Zwraca (ass_path_or_None, words_count).
    """
    if not lyrics_cfg or not lyrics_cfg.enabled:
        return None, 0

    words: list[LyricWord] = []
    if lyrics_cfg.cues:
        words = parse_cues_list(lyrics_cfg.cues)
    elif lyrics_cfg.mode == "manual" and lyrics_cfg.raw_text:
        words = parse_lyrics_text(
            raw_text=lyrics_cfg.raw_text,
            total_duration=total_duration,
            music_start=music_start,
        )
    elif lyrics_cfg.raw_text and not music_path:
        words = parse_lyrics_text(
            raw_text=lyrics_cfg.raw_text,
            total_duration=total_duration,
            music_start=music_start,
        )
    elif music_path is not None and music_path.is_file():
        tr = transcribe_music_lyrics(
            music_path=music_path,
            music_start=music_start,
            duration=total_duration,
            loop_music=loop_music,
            language=lyrics_cfg.language,
            model_size=lyrics_cfg.model_size or "small",
            prompt=lyrics_cfg.prompt or (lyrics_cfg.raw_text if lyrics_cfg.mode == "auto" else None),
        )
        words = parse_cues_list(tr["words"])

    if not words:
        return None, 0

    ass_path = generate_lyrics_ass(
        words=words,
        out_ass_path=out_ass_path,
        width=width,
        height=height,
        total_duration=total_duration,
        style=lyrics_cfg.style,
        position=lyrics_cfg.position,
        accent_color=lyrics_cfg.accent_color,
        scale=lyrics_cfg.scale,
        offset=lyrics_cfg.offset,
    )
    return ass_path, len(words)
