"""Silnik kinetycznych napisów piosenki (Kinetic Lyrics) dla Video Montage Studio.

Funkcje:
- Automatyczna synchronizacja słów z dowolnego podkładu muzycznego (faster-whisper + EQ pod wokal + cache).
- Parsowanie ręcznych napisów: LRC, SRT, prosty format 'start-end | tekst' lub lista słowników cue.
- Generowanie stylowych napisów ASS (libass w FFmpeg): kinetic_bold, neon_glow, glass_cinema,
  karaoke_highlight, minimal_clean — z płynnymi animacjami wejścia (pop-in / glow / karaoke).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ffmpeg_utils import BASE_DIR, SUBPROCESS_FLAGS, find_ffmpeg_binaries

LYRICS_CACHE_DIR = BASE_DIR / "workspace" / "lyrics_cache"
LYRICS_CACHE_DIR.mkdir(parents=True, exist_ok=True)

_WHISPER_LOCK = threading.Lock()
_WHISPER_MODELS: dict[tuple[str, str, str], Any] = {}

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

# Typowe halucynacje Whispera podczas partii czysto instrumentalnych
_HALLUCINATION_RE = re.compile(
    r"^(thank you|thanks for watching|subscribe|like and subscribe|music|instrumental|"
    r"applause|laughter|silence|you|bye|subtitles by|captions by|amara\.org|www\..*|\.+|\s*)$",
    re.IGNORECASE,
)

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
    model_size: str = "small"  # "base" | "small" | "medium"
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
    """Jeśli brakuje faster-whisper, automatycznie doinstalowuje go do bieżącego środowiska Python."""
    if is_whisper_available():
        return True
    import sys

    proc = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--quiet", "faster-whisper>=1.1.0"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        creationflags=SUBPROCESS_FLAGS,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Automatyczna instalacja faster-whisper nie powiodła się:\n{proc.stderr.strip()}"
        )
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
    - 'text_cutout': prawdziwa maska (maskedmerge w RGB gbrp) — ciemny kadr poza literami,
      naturalny pełny kolor klipu w środku wielkich liter przesuwających się przez środek!
    - 'light_drift': przyciemniony kadr + świetlisty tekst mieszany trybem Screen w RGB (gbrp).
    """
    ass_expr = build_ass_filter_path_expr(ass_path)
    if (style or "").strip() == "text_cutout":
        src_dark = f"{out_label}_s0"
        src_nat = f"{out_label}_s1"
        dark_lbl = f"{out_label}_dark"
        nat_lbl = f"{out_label}_nat"
        mask_lbl = f"{out_label}_mask"
        return [
            f"[{in_label}]split=2[{src_dark}][{src_nat}]",
            f"[{src_dark}]eq=brightness=-0.22:contrast=0.98:saturation=0.58:gamma=0.78,format=gbrp[{dark_lbl}]",
            f"[{src_nat}]eq=brightness=0.04:contrast=1.08:saturation=1.18:gamma=1.08,format=gbrp[{nat_lbl}]",
            (
                f"color=c=black:s={width}x{height}:r={fps}:d={total_dur + 0.5:.3f},"
                f"format=gbrp,{ass_expr},format=gbrp,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[{mask_lbl}]"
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
    """Wycina dokładny fragment piosenki (16kHz mono WAV) z lekkim EQ podbijającym pasmo wokalu."""
    ffmpeg_path, _ = find_ffmpeg_binaries()
    cmd = [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "error"]
    if loop_music:
        cmd.extend(["-stream_loop", "-1"])
    cmd.extend([
        "-ss", f"{max(0.0, music_start):.3f}",
        "-t", f"{max(0.5, duration):.3f}",
        "-i", str(music_path),
        "-vn",
        "-af", "aformat=channel_layouts=mono,highpass=f=180,lowpass=f=4500,dynaudnorm=f=150:g=11",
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


def _get_whisper_model(model_size: str) -> tuple[Any, str]:
    """Ładuje (i buforuje w pamięci) model faster-whisper; próbuje CUDA, z bezpiecznym fallbackiem na CPU."""
    from faster_whisper import WhisperModel

    size = model_size if model_size in ("tiny", "base", "small", "medium", "large-v3") else "small"
    with _WHISPER_LOCK:
        for dev, compute in (("cuda", "float16"), ("cpu", "int8")):
            key = (size, dev, compute)
            if key in _WHISPER_MODELS:
                return _WHISPER_MODELS[key], dev

        # Spróbuj CUDA, jeśli dostępna (i biblioteki cuBLAS/cuDNN działają)
        try:
            model = WhisperModel(size, device="cuda", compute_type="float16")
            _WHISPER_MODELS[(size, "cuda", "float16")] = model
            return model, "cuda"
        except Exception:
            model = WhisperModel(size, device="cpu", compute_type="int8")
            _WHISPER_MODELS[(size, "cpu", "int8")] = model
            return model, "cpu"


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
) -> tuple[list[LyricWord], str]:
    """Wykonuje transkrypcję z word_timestamps=True; jeśli CUDA rzuci błąd w trakcie (brak cublas/cudnn), przełącza na CPU."""
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    from faster_whisper import WhisperModel

    audio_arr = _load_wav_float32_mono(wav_path)

    def _exec(model_obj: Any) -> tuple[list[LyricWord], str]:
        segments, info = model_obj.transcribe(
            audio_arr,
            language=(language or None),
            word_timestamps=True,
            vad_filter=False,
            beam_size=5,
            condition_on_previous_text=False,
            initial_prompt=(prompt.strip() if prompt and prompt.strip() else None),
        )
        words: list[LyricWord] = []
        for seg in segments:
            seg_text = (seg.text or "").strip()
            if not seg_text or _HALLUCINATION_RE.match(seg_text):
                continue
            # Odfiltruj bardzo mało prawdopodobne halucynacje w czystych partiach instrumentalnych
            if getattr(seg, "no_speech_prob", 0.0) > 0.85 and getattr(seg, "avg_logprob", 0.0) < -1.1:
                continue
            if seg.words:
                for w in seg.words:
                    tok = _clean_word_token(w.word or "")
                    if not tok or _HALLUCINATION_RE.match(tok):
                        continue
                    st = max(0.0, float(w.start))
                    en = max(st + 0.12, float(w.end))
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

    model, dev = _get_whisper_model(model_size)
    try:
        return _exec(model)
    except Exception:
        if dev == "cuda":
            # Fallback na CPU gdy na Windows brakuje bibliotek cublas64_12 / cudnn
            size = model_size if model_size in ("tiny", "base", "small", "medium", "large-v3") else "small"
            with _WHISPER_LOCK:
                _WHISPER_MODELS.pop((size, "cuda", "float16"), None)
                cpu_key = (size, "cpu", "int8")
                if cpu_key not in _WHISPER_MODELS:
                    _WHISPER_MODELS[cpu_key] = WhisperModel(size, device="cpu", compute_type="int8")
                cpu_model = _WHISPER_MODELS[cpu_key]
            return _exec(cpu_model)
        raise


def transcribe_music_lyrics(
    music_path: Path,
    music_start: float = 0.0,
    duration: float = 30.0,
    loop_music: bool = True,
    language: str | None = None,
    model_size: str = "small",
    prompt: str | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    """
    Rozpoznaje tekst piosenki z dokładnymi timestampami słów dla zadanego okna czasowego [music_start, music_start+duration].
    Zwraca słownik: {'words': [...], 'language': 'en', 'cached': bool, 'formatted_text': '...'}.
    """
    if not music_path.is_file():
        raise FileNotFoundError(f"Plik muzyczny nie istnieje: {music_path}")
    if not is_whisper_available():
        ensure_whisper_installed()

    stat = music_path.stat()
    cache_key_raw = json.dumps(
        {
            "path": str(music_path.resolve()),
            "size": stat.st_size,
            "mtime": round(stat.st_mtime, 2),
            "start": round(float(music_start), 2),
            "dur": round(float(duration), 2),
            "loop": bool(loop_music),
            "lang": (language or "").strip().lower(),
            "model": model_size,
            "prompt": (prompt or "").strip(),
        },
        sort_keys=True,
    )
    cache_hash = hashlib.sha256(cache_key_raw.encode("utf-8")).hexdigest()[:16]
    cache_file = LYRICS_CACHE_DIR / f"lyrics_{cache_hash}.json"

    if use_cache and cache_file.is_file():
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            words = [LyricWord(**w) for w in data.get("words") or []]
            return {
                "words": [w.to_dict() for w in words],
                "language": data.get("language", ""),
                "cached": True,
                "formatted_text": format_cues_as_editable_text(words),
            }
        except Exception:
            pass

    temp_dir = Path(tempfile.mkdtemp(prefix="lyrics_whisper_"))
    try:
        wav_path = _extract_vocal_wav(
            music_path=music_path,
            out_wav=temp_dir / "vocal_slice.wav",
            music_start=music_start,
            duration=duration,
            loop_music=loop_music,
        )
        words, detected_lang = _run_whisper_transcribe(
            model_size=model_size,
            wav_path=wav_path,
            language=language,
            prompt=prompt,
        )
        # Ogranicz czasy do długości klipu
        clamped: list[LyricWord] = []
        for w in words:
            if w.start >= duration - 0.05:
                continue
            st = max(0.0, w.start)
            en = min(duration, max(st + 0.12, w.end))
            clamped.append(LyricWord(start=st, end=en, text=w.text))

        payload = {
            "words": [w.to_dict() for w in clamped],
            "language": detected_lang,
        }
        try:
            cache_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

        return {
            "words": payload["words"],
            "language": detected_lang,
            "cached": False,
            "formatted_text": format_cues_as_editable_text(clamped),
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
