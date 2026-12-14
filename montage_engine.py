"""Silnik montażu wideo oparty o FFmpeg (xfade, acrossfade, ciągły podkład muzyczny, batching)."""

from __future__ import annotations

import os
import random
import shutil
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Callable

from effects_engine import (
    EFFECT_COLORS,
    EFFECT_PRESETS,
    SFX_PRESETS,
    ImpactEffect,
    _detect_filter_script_flag,
    build_sfx_track,
    parse_effects_list,
    render_clip_with_effects,
)
from ffmpeg_utils import (
    SUBPROCESS_FLAGS,
    build_h264_encode_args,
    detect_hw_encoder,
    find_ffmpeg_binaries,
    probe_video,
)
from framing_engine import analyze_smart_framing
from lyrics_engine import (
    LYRICS_COLORS,
    LYRICS_POSITIONS,
    LYRICS_STYLES,
    LyricsConfig,
    build_ass_filter_expr,
    build_lyrics_video_lines,
    is_whisper_available,
    resolve_lyrics_ass_for_montage,
)
from music_dsp import analyze_rhythm, compute_beat_synced_durations

# Lista przejść obsługiwanych przez filtr xfade (z polskimi etykietami dla UI)
TRANSITIONS: list[dict[str, str]] = [
    {
        "id": "luma_dissolve",
        "label": "Przenikanie światłem (Luma Dissolve)",
        "label_en": "Luma Dissolve",
        "group": "Autorskie",
        "group_en": "Organic",
    },
    {
        "id": "shutter_breath",
        "label": "Oddech migawki (Shutter Breath)",
        "label_en": "Shutter Breath",
        "group": "Autorskie",
        "group_en": "Organic",
    },
    {
        "id": "inertia_whip",
        "label": "Bezwładny przesuw (Inertia Whip)",
        "label_en": "Inertia Whip",
        "group": "Autorskie",
        "group_en": "Organic",
    },
    {"id": "random", "label": "Losowe przejścia (mix płynnych)", "group": "Automatyczne"},
    {"id": "none", "label": "Brak (ostre cięcie)", "group": "Podstawowe"},
    {"id": "fade", "label": "Przenikanie (Fade)", "group": "Podstawowe"},
    {"id": "dissolve", "label": "Rozpuszczenie (Dissolve)", "group": "Podstawowe"},
    {"id": "fadeblack", "label": "Przez czerń (Fade Black)", "group": "Podstawowe"},
    {"id": "fadewhite", "label": "Przez biel (Fade White)", "group": "Podstawowe"},
    {"id": "fadegrays", "label": "Przez szarość (Fade Grays)", "group": "Podstawowe"},
    {"id": "smoothleft", "label": "Płynne przesunięcie w lewo", "group": "Przesunięcia"},
    {"id": "smoothright", "label": "Płynne przesunięcie w prawo", "group": "Przesunięcia"},
    {"id": "smoothup", "label": "Płynne przesunięcie w górę", "group": "Przesunięcia"},
    {"id": "smoothdown", "label": "Płynne przesunięcie w dół", "group": "Przesunięcia"},
    {"id": "slideleft", "label": "Wjazd z prawej (Slide Left)", "group": "Przesunięcia"},
    {"id": "slideright", "label": "Wjazd z lewej (Slide Right)", "group": "Przesunięcia"},
    {"id": "slideup", "label": "Wjazd z dołu (Slide Up)", "group": "Przesunięcia"},
    {"id": "slidedown", "label": "Wjazd z góry (Slide Down)", "group": "Przesunięcia"},
    {"id": "wipeleft", "label": "Ścieranie w lewo (Wipe Left)", "group": "Ścieranie"},
    {"id": "wiperight", "label": "Ścieranie w prawo (Wipe Right)", "group": "Ścieranie"},
    {"id": "wipeup", "label": "Ścieranie w górę (Wipe Up)", "group": "Ścieranie"},
    {"id": "wipedown", "label": "Ścieranie w dół (Wipe Down)", "group": "Ścieranie"},
    {"id": "coverleft", "label": "Nakrycie z prawej (Cover Left)", "group": "Odkrywanie"},
    {"id": "coverright", "label": "Nakrycie z lewej (Cover Right)", "group": "Odkrywanie"},
    {"id": "revealleft", "label": "Odsłonięcie w lewo (Reveal Left)", "group": "Odkrywanie"},
    {"id": "revealright", "label": "Odsłonięcie w prawo (Reveal Right)", "group": "Odkrywanie"},
    {"id": "circleopen", "label": "Otwarcie koła (Circle Open)", "group": "Efektowne"},
    {"id": "circleclose", "label": "Zamknięcie koła (Circle Close)", "group": "Efektowne"},
    {"id": "radial", "label": "Zegar / Radialne (Radial)", "group": "Efektowne"},
    {"id": "zoomin", "label": "Przybliżenie (Zoom In)", "group": "Efektowne"},
    {"id": "hblur", "label": "Rozmycie poziome (H-Blur)", "group": "Efektowne"},
    {"id": "pixelize", "label": "Pikselizacja (Pixelize)", "group": "Efektowne"},
    {"id": "horzopen", "label": "Kurtyna pozioma (Horz Open)", "group": "Efektowne"},
    {"id": "vertopen", "label": "Kurtyna pionowa (Vert Open)", "group": "Efektowne"},
    {"id": "diagtl", "label": "Skos góra-lewo (Diag TL)", "group": "Efektowne"},
    {"id": "diagtr", "label": "Skos góra-prawo (Diag TR)", "group": "Efektowne"},
]

VALID_XFADE_NAMES = {t["id"] for t in TRANSITIONS if t["id"] not in ("random", "none")}

# Autorskie przejścia optyczne (Organic Optical Cuts) realizowane natywnie przez xfade=transition=custom
# Wszystkie wyrażenia są świadome płaszczyzn YUV420p (PLANE=0 luma, PLANE=1/2 chroma U/V).
CUSTOM_ORGANIC_TRANSITIONS: dict[str, dict[str, str]] = {
    "luma_dissolve": {
        "fallback": "dissolve",
        # Najpierw przez obraz przebijają się światła/refleksy nowego ujęcia (B), dopiero potem cienie
        "expr": (
            "st(0,if(eq(PLANE,0),b0(X,Y),b0(X*2,Y*2)));"
            "st(1,clip((ld(0)-16)/219,0,1));"
            "st(2,clip((ld(1)+P*1.28-1)/0.28,0,1));"
            "st(3,ld(2)*ld(2)*(3-2*ld(2)));"
            "A*(1-ld(3))+B*ld(3)"
        ),
    },
    "shutter_breath": {
        "fallback": "fade",
        # Organiczne mrugnięcie ekspozycji na styku P≈0.5 z miękkim roll-offem świateł i ciepłym tonem (zero płaskiej bieli)
        "expr": (
            "st(0,pow(sin(PI*P),3.5));"
            "st(1,P*P*(3-2*P));"
            "st(2,A*(1-ld(1))+B*ld(1));"
            "if(eq(PLANE,0),clip(ld(2)+(240-ld(2))*0.34*ld(0),16,235),"
            "if(eq(PLANE,1),clip(ld(2)+(128-ld(2))*0.18*ld(0)-7*ld(0),16,240),"
            "clip(ld(2)+(128-ld(2))*0.18*ld(0)+9*ld(0),16,240)))"
        ),
    },
    "inertia_whip": {
        "fallback": "smoothleft",
        # Bezwładny przesuw kierunkowy (ease-in-out cubic) z miękkim zmiękczeniem krawędzi w szczycie pędu
        "expr": (
            "st(0,if(lt(P,0.5),4*P*P*P,1-pow(-2*P+2,3)/2));"
            "st(1,X+ld(0)*W);"
            "st(2,max(4,W*0.09*sin(PI*P)));"
            "st(3,clip((ld(1)-(W-ld(2)))/(2*ld(2)),0,1));"
            "if(eq(PLANE,0),"
            "a0(min(W-1,ld(1)),Y)*(1-ld(3))+b0(max(0,ld(1)-W),Y)*ld(3),"
            "if(eq(PLANE,1),"
            "a1(min(W-1,ld(1)),Y)*(1-ld(3))+b1(max(0,ld(1)-W),Y)*ld(3),"
            "a2(min(W-1,ld(1)),Y)*(1-ld(3))+b2(max(0,ld(1)-W),Y)*ld(3)))"
        ),
    },
}


@lru_cache(maxsize=4)
def _supports_custom_xfade_cached(ffmpeg_bin: str) -> bool:
    """Jednorazowy szybki test, czy zainstalowany FFmpeg wspiera xfade=transition=custom:expr=..."""
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-f", "lavfi", "-i", "color=c=black:s=64x64:r=25:d=0.2",
        "-f", "lavfi", "-i", "color=c=white:s=64x64:r=25:d=0.2",
        "-filter_complex", "[0:v][1:v]xfade=transition=custom:duration=0.08:offset=0.12:expr='A*(1-P)+B*P'",
        "-frames:v", "1",
        "-f", "null", "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=4, creationflags=SUBPROCESS_FLAGS)
        return proc.returncode == 0
    except Exception:
        return False


def supports_custom_xfade(ffmpeg_bin: str | None = None) -> bool:
    ff = ffmpeg_bin or find_ffmpeg_binaries()[0]
    return _supports_custom_xfade_cached(ff)


def _build_xfade_filter(trans_name: str, trans_d: float, offset: float, ffmpeg_bin: str | None = None) -> str:
    custom_spec = CUSTOM_ORGANIC_TRANSITIONS.get(trans_name)
    if custom_spec is not None:
        if supports_custom_xfade(ffmpeg_bin):
            expr = custom_spec["expr"]
            return f"xfade=transition=custom:duration={trans_d:.3f}:offset={offset:.3f}:expr='{expr}'"
        fallback_name = custom_spec["fallback"]
        return f"xfade=transition={fallback_name}:duration={trans_d:.3f}:offset={offset:.3f}"
    return f"xfade=transition={trans_name}:duration={trans_d:.3f}:offset={offset:.3f}"

RANDOM_TRANSITION_POOL = [
    "fade",
    "dissolve",
    "smoothleft",
    "smoothright",
    "smoothup",
    "smoothdown",
    "slideleft",
    "slideright",
    "wipeleft",
    "wiperight",
    "coverleft",
    "coverright",
    "revealleft",
    "revealright",
    "circleopen",
    "radial",
    "zoomin",
    "hblur",
    "diagtl",
    "diagtr",
    "horzopen",
    "vertopen",
    "fadeblack",
]

RESOLUTION_PRESETS: dict[str, tuple[int, int] | None] = {
    "16:9_1080": (1920, 1080),
    "16:9_720": (1280, 720),
    "9:16_1080": (1080, 1920),
    "9:16_720": (720, 1280),
    "1:1_1080": (1080, 1080),
    "auto": None,
}

QUALITY_PRESETS: dict[str, tuple[str, int]] = {
    "fast": ("veryfast", 23),
    "balanced": ("medium", 20),
    "high": ("slow", 17),
}

# Maksymalna liczba klipów w jednym przebiegu FFmpeg (chroni RAM przy dużych paczkach)
MAX_CLIPS_PER_PASS = 12


@dataclass
class ClipInput:
    path: Path
    duration: float
    width: int
    height: int
    has_audio: bool
    transition: str | None = None  # opcjonalne nadpisanie przejścia PRZED tym klipem
    effects: list[ImpactEffect] = field(default_factory=list)
    already_normalized: bool = False  # True dla klipów już znormalizowanych (FX / chunki pośrednie)
    trim_duration: float | None = None  # opcjonalne skrócenie końcówki (np. przez RhythmDNA beat_sync)
    framing_info: dict[str, object] | None = None  # pre-obliczony wynik ActionLock Framing (smart_follow)


@dataclass
class MontageConfig:
    clips: list[ClipInput]
    output_path: Path
    resolution_preset: str = "16:9_1080"
    fit_mode: str = "blur"  # blur | crop | pad | smart_follow
    fps: int = 30
    quality: str = "balanced"  # fast | balanced | high
    transition: str = "random"  # random | none | <xfade_name>
    transition_duration: float = 0.7
    video_fade_in: float = 0.4
    video_fade_out: float = 0.8
    # Dźwięk, efekty SFX i podkład muzyczny
    orig_audio_volume: float = 0.25  # 0.0 = wyciszony oryginał
    sfx_volume: float = 1.0  # globalny mnożnik głośności efektów SFX (0.0 = wyciszone SFX)
    music_path: Path | None = None
    music_duration: float = 0.0
    music_volume: float = 0.85
    music_start: float = 0.0
    loop_music: bool = True
    music_fade_in: float = 1.5
    music_fade_out: float = 2.5
    random_seed: int | None = None
    # Kinetyczne napisy piosenki (Kinetic Lyrics)
    lyrics: LyricsConfig | None = None
    # Autorskie mechaniki audio/przejść/rytmu (Organic Optical Cuts, Smart Audio Breath, RhythmDNA)
    transition_whoosh: bool = False
    smart_audio_ducking: bool = False
    normalize_clip_audio: bool = False
    beat_sync: bool = False


@dataclass
class RenderProgress:
    percent: float = 0.0
    stage: str = "Przygotowywanie..."
    current_time: float = 0.0
    total_time: float = 0.0
    log_tail: list[str] = field(default_factory=list)


class RenderCancelled(Exception):
    """Wyjątek rzucany gdy użytkownik anuluje renderowanie."""


def _even(n: int) -> int:
    val = max(16, int(n))
    return val if val % 2 == 0 else val - 1


def resolve_dimensions(config: MontageConfig) -> tuple[int, int]:
    preset = RESOLUTION_PRESETS.get(config.resolution_preset)
    if preset is not None:
        return preset
    if config.clips:
        first = config.clips[0]
        if first.width > 0 and first.height > 0:
            return _even(first.width), _even(first.height)
    return 1920, 1080


def _pick_transition_name(requested: str, rng: random.Random, prev_chosen: str | None) -> str:
    if requested == "none":
        return "none"
    if requested == "random":
        pool = [t for t in RANDOM_TRANSITION_POOL if t != prev_chosen] or RANDOM_TRANSITION_POOL
        return rng.choice(pool)
    if requested in VALID_XFADE_NAMES:
        return requested
    return "fade"


def _compute_cut_plan(
    clips: list[ClipInput],
    global_transition: str,
    requested_duration: float,
    rng: random.Random,
) -> tuple[list[tuple[str, float]], float]:
    """
    Zwraca listę (transition_name, actual_duration) dla każdego cięcia (długość N-1)
    oraz szacowany całkowity czas trwania kompilacji.
    """
    if not clips:
        return [], 0.0
    if len(clips) == 1:
        return [], clips[0].duration

    cuts: list[tuple[str, float]] = []
    total = clips[0].duration
    prev_chosen: str | None = None

    for i in range(1, len(clips)):
        req_name = clips[i].transition or global_transition
        chosen = _pick_transition_name(req_name, rng, prev_chosen)
        if chosen != "none":
            prev_chosen = chosen

        if chosen == "none" or requested_duration <= 0.05:
            actual_d = 0.0
            chosen = "none"
        else:
            # Bezpieczne ograniczenie czasu przejścia względem sąsiednich klipów
            max_allowed = min(clips[i - 1].duration * 0.42, clips[i].duration * 0.42)
            if max_allowed < 0.12:
                actual_d = 0.0
                chosen = "none"
            else:
                actual_d = round(min(requested_duration, max_allowed), 3)

        cuts.append((chosen, actual_d))
        total = total + clips[i].duration - actual_d

    return cuts, round(max(0.1, total), 3)


def _video_norm_filter(
    idx: int,
    width: int,
    height: int,
    fps: int,
    fit_mode: str,
    src_w: int = 0,
    src_h: int = 0,
    already_normalized: bool = False,
    framing_info: dict[str, object] | None = None,
    trim_duration: float | None = None,
) -> str:
    """Buduje filtr normalizujący klip wideo do wspólnego formatu, rozdzielczości, FPS i timebase."""
    trim_seg = f"trim=0:{trim_duration:.3f}," if (trim_duration is not None and trim_duration > 0.05) else ""

    if already_normalized:
        return f"[{idx}:v]{trim_seg}settb=AVTB,setpts=PTS-STARTPTS[v{idx}]"

    # Smart-passthrough: gdy proporcje klipu pasują do celu, pomijamy kosztowne blur/pad/crop/pan
    if src_w > 0 and src_h > 0 and height > 0:
        src_ar = src_w / src_h
        dst_ar = width / height
        if abs(src_ar - dst_ar) < 0.015:
            if src_w == width and src_h == height:
                return (
                    f"[{idx}:v]fps={fps},{trim_seg}format=yuv420p,"
                    f"setsar=1,settb=AVTB,setpts=PTS-STARTPTS[v{idx}]"
                )
            return (
                f"[{idx}:v]scale={width}:{height},"
                f"fps={fps},{trim_seg}format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[v{idx}]"
            )

    # ActionLock Framing (smart_follow): dynamiczne płynne panoramowanie poziome za akcją (np. 16:9 -> 9:16)
    if fit_mode == "smart_follow" and framing_info and framing_info.get("needs_pan"):
        sw = int(framing_info["scaled_w"])  # type: ignore[arg-type]
        sh = int(framing_info["scaled_h"])  # type: ignore[arg-type]
        cx_expr = str(framing_info["crop_x_expr"])
        return (
            f"[{idx}:v]setpts=PTS-STARTPTS,scale={sw}:{sh}:flags=lanczos,"
            f"crop={width}:{height}:x='{cx_expr}':y=0,"
            f"setsar=1,fps={fps},{trim_seg}format=yuv420p,settb=AVTB,setpts=PTS-STARTPTS[v{idx}]"
        )

    if fit_mode in ("crop", "smart_follow"):
        return (
            f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps},{trim_seg}format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[v{idx}]"
        )
    if fit_mode == "pad":
        return (
            f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"fps={fps},{trim_seg}format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[v{idx}]"
        )
    # Domyślny tryb: blur (rozmyte tło dopasowane do proporcji, szybkie skalowanie tła)
    bw = _even(max(64, width // 4))
    bh = _even(max(64, height // 4))
    return (
        f"[{idx}:v]fps={fps},{trim_seg}format=yuv420p,setsar=1,split=2[bg{idx}][fg{idx}];"
        f"[bg{idx}]scale={bw}:{bh}:force_original_aspect_ratio=increase,"
        f"crop={bw}:{bh},gblur=sigma=6,scale={width}:{height}:flags=bilinear[bgb{idx}];"
        f"[fg{idx}]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs{idx}];"
        f"[bgb{idx}][fgs{idx}]overlay=(W-w)/2:(H-h)/2,format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[v{idx}]"
    )


def _append_filter_complex_args(
    cmd: list[str],
    fg_text: str,
    temp_dir: Path,
    script_name: str,
    ffmpeg_path: str,
) -> None:
    """
    Dołącza filter_complex do komendy FFmpeg.
    Dla długich grafów (>6000 znaków) zapisuje do pliku UTF-8 (bez BOM) i używa `-/filter_complex`
    (FFmpeg 7+/9.1) lub `-filter_complex_script` (starsze FFmpeg), chroniąc przed limitem 32 KB na Windows.
    """
    if len(fg_text) > 6000:
        script_flag = _detect_filter_script_flag(ffmpeg_path)
        if script_flag:
            script_path = temp_dir / script_name
            script_path.write_text(fg_text + "\n", encoding="utf-8")
            cmd.extend([script_flag, str(script_path)])
            return
    cmd.extend(["-filter_complex", fg_text])


def _build_pass_filtergraph(
    clips: list[ClipInput],
    cuts: list[tuple[str, float]],
    width: int,
    height: int,
    fps: int,
    fit_mode: str,
    include_orig_audio: bool,
    orig_audio_volume: float,
    music_input_idx: int | None,
    music_duration: float,
    music_volume: float,
    music_start: float,
    loop_music: bool,
    music_fade_in: float,
    music_fade_out: float,
    video_fade_in: float,
    video_fade_out: float,
    apply_final_audio_fx: bool,
    sfx_input_idx: int | None = None,
    lyrics_ass_path: Path | None = None,
    lyrics_style: str = "kinetic_bold",
    smart_audio_ducking: bool = False,
    normalize_clip_audio: bool = False,
    ffmpeg_bin: str | None = None,
) -> tuple[str, str, str | None, float]:
    """
    Tworzy pełny filter_complex dla pojedynczego przebiegu FFmpeg.
    Zwraca: (filtergraph_str, final_video_label, final_audio_label_or_None, expected_duration)
    """
    lines: list[str] = []

    # 1. Normalizacja strumieni wideo (i opcjonalnie oryginalnego audio)
    for i, clip in enumerate(clips):
        lines.append(
            _video_norm_filter(
                i,
                width,
                height,
                fps,
                fit_mode,
                src_w=clip.width,
                src_h=clip.height,
                already_normalized=clip.already_normalized,
                framing_info=clip.framing_info,
                trim_duration=clip.trim_duration,
            )
        )
        if include_orig_audio:
            # Przy ostrych cięciach (transition='none') dokładamy 15 ms afade na krawędziach (łącznie 30 ms),
            # eliminując trzaski na styku bez skracania długości audio i bez rozjazdu A/V.
            extra_audio_filters: list[str] = []
            if clip.has_audio and normalize_clip_audio:
                extra_audio_filters.append("dynaudnorm=f=200:g=15:m=6:s=12:p=0.85")
            if clip.has_audio and clip.duration > 0.08:
                if i > 0 and (cuts[i - 1][0] == "none" or cuts[i - 1][1] <= 0.05):
                    extra_audio_filters.append("afade=t=in:st=0:d=0.015:curve=tri")
                if i < len(clips) - 1 and (cuts[i][0] == "none" or cuts[i][1] <= 0.05):
                    out_st = max(0.0, clip.duration - 0.015)
                    extra_audio_filters.append(f"afade=t=out:st={out_st:.3f}:d=0.015:curve=tri")

            if clip.has_audio:
                extra_suffix = ("," + ",".join(extra_audio_filters)) if extra_audio_filters else ""
                lines.append(
                    f"[{i}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                    f"atrim=0:{clip.duration:.3f},asetpts=PTS-STARTPTS{extra_suffix}[a{i}]"
                )
            else:
                lines.append(
                    f"anullsrc=channel_layout=stereo:sample_rate=48000,"
                    f"atrim=0:{clip.duration:.3f},asetpts=PTS-STARTPTS[a{i}]"
                )

    # 2. Łączenie klipów z przejściami xfade / acrossfade (lub concat dla ostrych cięć)
    cur_v = "v0"
    cur_a = "a0" if include_orig_audio else None
    cur_dur = clips[0].duration

    for i in range(1, len(clips)):
        trans_name, trans_d = cuts[i - 1]
        next_v = f"vx{i}"
        if trans_name != "none" and trans_d > 0.05:
            offset = max(0.0, cur_dur - trans_d)
            xfade_expr = _build_xfade_filter(trans_name, trans_d, offset, ffmpeg_bin=ffmpeg_bin)
            lines.append(f"[{cur_v}][v{i}]{xfade_expr}[{next_v}]")
            if include_orig_audio and cur_a is not None:
                next_a = f"ax{i}"
                lines.append(
                    f"[{cur_a}][a{i}]acrossfade=d={trans_d:.3f}:c1=tri:c2=tri[{next_a}]"
                )
                cur_a = next_a
            cur_dur = cur_dur + clips[i].duration - trans_d
        else:
            lines.append(f"[{cur_v}][v{i}]concat=n=2:v=1:a=0,settb=AVTB[{next_v}]")
            if include_orig_audio and cur_a is not None:
                next_a = f"ax{i}"
                lines.append(f"[{cur_a}][a{i}]concat=n=2:v=0:a=1[{next_a}]")
                cur_a = next_a
            cur_dur = cur_dur + clips[i].duration
        cur_v = next_v

    total_dur = round(max(0.1, cur_dur), 3)

    # 3. Kinetyczne napisy ASS (w tym tryb Light Drift: przyciemniony kadr + Screen glow) + fade-in/out wideo
    if lyrics_ass_path is not None and lyrics_ass_path.is_file():
        lines.extend(
            build_lyrics_video_lines(
                in_label=cur_v,
                out_label="vlyr",
                ass_path=lyrics_ass_path,
                style=lyrics_style,
                width=width,
                height=height,
                fps=fps,
                total_dur=total_dur,
            )
        )
        cur_v = "vlyr"

    v_fx: list[str] = []
    if video_fade_in > 0.05 and video_fade_in < total_dur * 0.45:
        v_fx.append(f"fade=t=in:st=0:d={video_fade_in:.3f}")
    if video_fade_out > 0.05 and video_fade_out < total_dur * 0.45:
        v_fade_start = max(0.0, total_dur - video_fade_out)
        v_fx.append(f"fade=t=out:st={v_fade_start:.3f}:d={video_fade_out:.3f}")
    if v_fx:
        lines.append(f"[{cur_v}]{','.join(v_fx)},format=yuv420p[vfinal]")
        cur_v = "vfinal"

    # 4. Miksowanie ciągłego podkładu muzycznego, audio klipów i efektów SFX (tylko w przebiegu finalnym)
    final_a: str | None = cur_a
    if apply_final_audio_fx:
        has_music = music_input_idx is not None and music_volume > 0.001
        has_orig = include_orig_audio and cur_a is not None and orig_audio_volume > 0.001
        has_sfx = sfx_input_idx is not None
        use_ducking = bool(
            smart_audio_ducking
            and has_music
            and has_orig
            and orig_audio_volume > 0.01
            and cur_a is not None
            and music_input_idx is not None
        )

        mix_inputs: list[str] = []

        if has_orig and cur_a is not None:
            orig_chain = [f"volume={orig_audio_volume:.3f}"]
            if video_fade_out > 0.1 and video_fade_out < total_dur * 0.45:
                o_out_st = max(0.0, total_dur - video_fade_out)
                orig_chain.append(f"afade=t=out:st={o_out_st:.3f}:d={video_fade_out:.3f}")

            if use_ducking:
                # Smart Audio Breath: rozdzielamy oryginalne audio przed suwakiem głośności,
                # aby detektor pasma głosu/reakcji (220–3600 Hz) płynnie sterował sidechainem muzyki.
                lines.append(f"[{cur_a}]asplit=2[orig_mix_in][orig_sc_in]")
                lines.append(f"[orig_mix_in]{','.join(orig_chain)}[orig_vol]")
                lines.append(
                    f"[orig_sc_in]highpass=f=220,lowpass=f=3600,"
                    f"apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS[orig_sc]"
                )
            else:
                lines.append(f"[{cur_a}]{','.join(orig_chain)}[orig_vol]")
            mix_inputs.append("[orig_vol]")

        if has_music and music_input_idx is not None:
            safe_start = max(0.0, music_start)
            if music_duration > 1.0 and safe_start >= music_duration - 0.5:
                safe_start = 0.0

            bgm_chain = [
                "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo",
                f"atrim=start={safe_start:.3f}:duration={total_dur:.3f}",
                "asetpts=PTS-STARTPTS",
                f"volume={music_volume:.3f}",
            ]

            effective_bgm_len = (
                total_dur
                if loop_music or music_duration <= 0
                else min(total_dur, max(0.1, music_duration - safe_start))
            )

            if music_fade_in > 0.05 and music_fade_in < effective_bgm_len * 0.45:
                bgm_chain.append(f"afade=t=in:st=0:d={music_fade_in:.3f}")
            if music_fade_out > 0.05 and music_fade_out < effective_bgm_len * 0.45:
                m_out_st = max(0.0, effective_bgm_len - music_fade_out)
                bgm_chain.append(f"afade=t=out:st={m_out_st:.3f}:d={music_fade_out:.3f}")

            if not loop_music and effective_bgm_len < total_dur:
                bgm_chain.append(f"apad=whole_dur={total_dur:.3f}")

            if use_ducking:
                lines.append(f"[{music_input_idx}:a]{','.join(bgm_chain)}[bgm_raw]")
                lines.append(
                    "[bgm_raw][orig_sc]sidechaincompress="
                    "threshold=0.035:ratio=4.5:attack=35:release=320:makeup=1[bgm]"
                )
            else:
                lines.append(f"[{music_input_idx}:a]{','.join(bgm_chain)}[bgm]")
            mix_inputs.append("[bgm]")

        if has_sfx and sfx_input_idx is not None:
            lines.append(
                f"[{sfx_input_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"atrim=0:{total_dur:.3f},apad=whole_dur={total_dur:.3f},asetpts=PTS-STARTPTS[sfx_trk]"
            )
            mix_inputs.append("[sfx_trk]")

        if len(mix_inputs) == 1:
            lines.append(f"{mix_inputs[0]}alimiter=limit=0.95:attack=5:release=50[afinal]")
            final_a = "afinal"
        elif len(mix_inputs) > 1:
            lines.append(
                f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:"
                f"dropout_transition=2:normalize=0,alimiter=limit=0.95:attack=5:release=50[afinal]"
            )
            final_a = "afinal"
        else:
            final_a = None

    return ";\n".join(lines), cur_v, final_a, total_dur


def _run_ffmpeg_pass(
    cmd: list[str],
    expected_duration: float,
    cancel_event: threading.Event,
    on_subprogress: Callable[[float, float], None],
    log_tail: list[str],
) -> None:
    """Uruchamia FFmpeg z -progress pipe:1 i raportuje postęp w czasie rzeczywistym."""
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        creationflags=SUBPROCESS_FLAGS,
    )

    stderr_lines: list[str] = []

    def _drain_stderr() -> None:
        assert proc.stderr is not None
        for raw in proc.stderr:
            line = raw.strip()
            if line:
                stderr_lines.append(line)
                if len(stderr_lines) > 80:
                    stderr_lines.pop(0)
                log_tail.append(line)
                if len(log_tail) > 25:
                    log_tail.pop(0)

    stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
    stderr_thread.start()

    try:
        assert proc.stdout is not None
        for raw in proc.stdout:
            if cancel_event.is_set():
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                raise RenderCancelled("Renderowanie zostało anulowane przez użytkownika.")

            line = raw.strip()
            if line.startswith("out_time_us="):
                val = line.split("=", 1)[1].strip()
                if val.lstrip("-").isdigit():
                    cur_sec = max(0.0, int(val) / 1_000_000.0)
                    frac = min(0.995, cur_sec / max(0.1, expected_duration))
                    on_subprogress(frac, cur_sec)
            elif line.startswith("out_time_ms="):
                val = line.split("=", 1)[1].strip()
                if val.lstrip("-").isdigit():
                    # Uwaga: w FFmpeg out_time_ms jest w mikrosekundach!
                    cur_sec = max(0.0, int(val) / 1_000_000.0)
                    frac = min(0.995, cur_sec / max(0.1, expected_duration))
                    on_subprogress(frac, cur_sec)
            elif line == "progress=end":
                on_subprogress(1.0, expected_duration)
    finally:
        proc.wait()
        stderr_thread.join(timeout=3)

    if cancel_event.is_set():
        raise RenderCancelled("Renderowanie zostało anulowane przez użytkownika.")

    if proc.returncode != 0:
        err_excerpt = "\n".join(stderr_lines[-12:]) if stderr_lines else "Nieznany błąd FFmpeg."
        raise RuntimeError(f"FFmpeg zakończył się błędem (kod {proc.returncode}):\n{err_excerpt}")


def _run_ffmpeg_pass_with_hw_fallback(
    base_cmd: list[str],
    quality: str,
    ffmpeg_path: str,
    output_path: Path,
    extra_output_args: list[str],
    expected_duration: float,
    cancel_event: threading.Event,
    on_subprogress: Callable[[float, float], None],
    log_tail: list[str],
) -> None:
    """Uruchamia przebieg FFmpeg z akceleracją HW (NVENC/QSV/AMF) i bezpiecznym fallbackiem na libx264."""
    hw_info = detect_hw_encoder(ffmpeg_path)
    if hw_info.get("is_hw"):
        hw_cmd = [
            *base_cmd,
            *build_h264_encode_args(quality=quality, use_hw=True, ffmpeg_bin=ffmpeg_path),
            *extra_output_args,
            str(output_path),
        ]
        try:
            _run_ffmpeg_pass(hw_cmd, expected_duration, cancel_event, on_subprogress, log_tail)
            return
        except RenderCancelled:
            raise
        except RuntimeError:
            log_tail.append(
                f"Enkoder HW ({hw_info.get('encoder')}) nie powiódł się — automatyczny fallback na CPU (libx264)..."
            )
            if len(log_tail) > 25:
                log_tail.pop(0)

    cpu_cmd = [
        *base_cmd,
        *build_h264_encode_args(quality=quality, use_hw=False, ffmpeg_bin=ffmpeg_path),
        *extra_output_args,
        str(output_path),
    ]
    _run_ffmpeg_pass(cpu_cmd, expected_duration, cancel_event, on_subprogress, log_tail)


def render_montage(
    config: MontageConfig,
    progress_cb: Callable[[RenderProgress], None],
    cancel_event: threading.Event,
    *,
    transition_whoosh: bool | None = None,
    smart_audio_ducking: bool | None = None,
    normalize_clip_audio: bool | None = None,
    beat_sync: bool | None = None,
) -> dict[str, object]:
    """
    Renderuje kompletną kompilację z przejściami i jednym ciągłym podkładem muzycznym.
    Dla dużych paczek (> MAX_CLIPS_PER_PASS) automatycznie dzieli montaż na etapy pośrednie.
    """
    if not config.clips:
        raise ValueError("Dodaj przynajmniej jeden klip wideo przed rozpoczęciem montażu.")

    ffmpeg_path, _ = find_ffmpeg_binaries()
    width, height = resolve_dimensions(config)
    fps = max(15, min(60, int(config.fps)))
    rng = random.Random(config.random_seed)

    use_transition_whoosh = bool(
        config.transition_whoosh if transition_whoosh is None else transition_whoosh
    )
    use_smart_ducking = bool(
        config.smart_audio_ducking if smart_audio_ducking is None else smart_audio_ducking
    )
    use_normalize_audio = bool(
        config.normalize_clip_audio if normalize_clip_audio is None else normalize_clip_audio
    )
    use_beat_sync = bool(
        config.beat_sync if beat_sync is None else beat_sync
    )

    include_orig_audio = config.orig_audio_volume > 0.001
    has_music = config.music_path is not None and config.music_path.is_file() and config.music_volume > 0.001

    config.output_path.parent.mkdir(parents=True, exist_ok=True)
    log_tail: list[str] = []

    temp_dir = Path(tempfile.mkdtemp(prefix="montage_render_"))
    try:
        # ── Etap 0: Równoległy pre-render klipów posiadających efekty punktowe (Impact FX) ──
        fx_indices = [idx for idx, c in enumerate(config.clips) if c.effects]
        total_effects_count = sum(len(c.effects) for c in config.clips)
        working_clips: list[ClipInput] = list(config.clips)
        clip_sfx_map: dict[int, list[dict[str, object]]] = {}

        fx_pct_budget = 26.0 if fx_indices else 0.0

        if fx_indices:
            total_fx = len(fx_indices)
            progress_cb(
                RenderProgress(
                    percent=1.0,
                    stage=f"Nakładanie efektów FX na {total_fx} klip(y)...",
                    current_time=0.0,
                    total_time=float(total_fx),
                    log_tail=list(log_tail),
                )
            )

            def _render_one_fx(clip_idx: int) -> tuple[int, ClipInput, list[dict[str, object]]]:
                if cancel_event.is_set():
                    raise RenderCancelled("Renderowanie zostało anulowane przez użytkownika.")
                src_clip = config.clips[clip_idx]
                fx_out = temp_dir / f"fx_clip_{clip_idx:03d}.mkv"
                fx_res = render_clip_with_effects(
                    input_path=src_clip.path,
                    output_path=fx_out,
                    effects=parse_effects_list(src_clip.effects, clip_duration=src_clip.duration),
                    width=width,
                    height=height,
                    fps=fps,
                    fit_mode=config.fit_mode,
                    include_audio=include_orig_audio,
                    mix_sfx_inline=False,
                    fast_preview=False,
                )
                new_clip = ClipInput(
                    path=fx_res["path"],
                    duration=float(fx_res["duration"]),
                    width=width,
                    height=height,
                    has_audio=bool(fx_res["has_audio"]),
                    transition=src_clip.transition,
                    effects=[],
                    already_normalized=True,
                )
                return clip_idx, new_clip, list(fx_res["remapped_sfx"] or [])

            max_fx_workers = min(2, total_fx)
            completed_fx = 0
            with ThreadPoolExecutor(max_workers=max_fx_workers) as fx_pool:
                future_map = {fx_pool.submit(_render_one_fx, c_idx): c_idx for c_idx in fx_indices}
                for fut in as_completed(future_map):
                    if cancel_event.is_set():
                        raise RenderCancelled("Renderowanie zostało anulowane przez użytkownika.")
                    c_idx, new_clip, remapped_sfx = fut.result()
                    working_clips[c_idx] = new_clip
                    if remapped_sfx:
                        clip_sfx_map[c_idx] = remapped_sfx
                    completed_fx += 1
                    fx_pct = round(1.0 + (completed_fx / total_fx) * (fx_pct_budget - 1.0), 1)
                    progress_cb(
                        RenderProgress(
                            percent=fx_pct,
                            stage=f"Nakładanie efektów FX ({completed_fx}/{total_fx})...",
                            current_time=float(completed_fx),
                            total_time=float(total_fx),
                            log_tail=list(log_tail),
                        )
                    )

        cuts, estimated_total = _compute_cut_plan(
            working_clips,
            config.transition,
            config.transition_duration,
            rng,
        )

        # ── Etap 0.25: RhythmDNA Beat Sync (delikatne dociągnięcie końcówek klipów do bitu muzyki) ──
        beat_sync_applied = False
        beat_sync_bpm: float | None = None
        if use_beat_sync and has_music and config.music_path is not None and len(working_clips) >= 2:
            if cancel_event.is_set():
                raise RenderCancelled("Renderowanie zostało anulowane przez użytkownika.")
            progress_cb(
                RenderProgress(
                    percent=round(max(1.5, fx_pct_budget), 1),
                    stage="Analiza rytmu muzyki (RhythmDNA Beat Sync)...",
                    current_time=0.0,
                    total_time=estimated_total,
                    log_tail=list(log_tail),
                )
            )
            try:
                rhythm = analyze_rhythm(config.music_path, use_cache=True)
                beat_sync_bpm = float(rhythm.get("bpm") or 0.0) or None
                strong_beats = [float(b) for b in (rhythm.get("strong_beats") or [])]
                all_beats = [float(b) for b in (rhythm.get("beats") or [])]
                beat_pool = strong_beats if len(strong_beats) >= 4 else all_beats

                # Jeśli muzyka jest zapętlona i krótsza niż montaż, rozwiń bity na kolejne pętle
                track_dur = float(rhythm.get("duration") or config.music_duration or 0.0)
                if config.loop_music and track_dur > 1.0 and beat_pool:
                    needed_end = config.music_start + estimated_total + 4.0
                    expanded = list(beat_pool)
                    loop_k = 1
                    while (loop_k * track_dur) < needed_end and loop_k <= 20:
                        offset_k = loop_k * track_dur
                        expanded.extend(round(b + offset_k, 3) for b in beat_pool)
                        loop_k += 1
                    beat_pool = expanded

                if beat_pool:
                    orig_durs = [c.duration for c in working_clips]
                    tr_durs = [td for _, td in cuts]
                    synced_durs = compute_beat_synced_durations(
                        clip_durations=orig_durs,
                        beats=beat_pool,
                        music_start=config.music_start,
                        transition_durations=tr_durs,
                        max_trim_sec=0.45,
                        min_clip_sec=1.2,
                    )
                    if len(synced_durs) == len(working_clips):
                        for idx, (clip_obj, new_dur) in enumerate(zip(working_clips, synced_durs)):
                            if new_dur < clip_obj.duration - 0.02:
                                working_clips[idx] = ClipInput(
                                    path=clip_obj.path,
                                    duration=new_dur,
                                    width=clip_obj.width,
                                    height=clip_obj.height,
                                    has_audio=clip_obj.has_audio,
                                    transition=clip_obj.transition,
                                    effects=clip_obj.effects,
                                    already_normalized=clip_obj.already_normalized,
                                    trim_duration=new_dur,
                                    framing_info=clip_obj.framing_info,
                                )
                                if idx in clip_sfx_map:
                                    clip_sfx_map[idx] = [
                                        ev for ev in clip_sfx_map[idx]
                                        if float(ev.get("time", 0.0)) <= new_dur + 0.05
                                    ]
                                beat_sync_applied = True

                        # Przelicz bezpieczne czasy przejść i łączny czas po przycięciu (zachowując wylosowane nazwy!)
                        new_cuts: list[tuple[str, float]] = []
                        new_total = working_clips[0].duration
                        for i in range(1, len(working_clips)):
                            c_name, c_dur = cuts[i - 1]
                            if c_name == "none" or c_dur <= 0.05:
                                new_cuts.append(("none", 0.0))
                                new_total += working_clips[i].duration
                            else:
                                max_allowed = min(
                                    working_clips[i - 1].duration * 0.42,
                                    working_clips[i].duration * 0.42,
                                )
                                if max_allowed < 0.12:
                                    new_cuts.append(("none", 0.0))
                                    new_total += working_clips[i].duration
                                else:
                                    adj_d = round(min(c_dur, max_allowed), 3)
                                    new_cuts.append((c_name, adj_d))
                                    new_total += working_clips[i].duration - adj_d
                        cuts = new_cuts
                        estimated_total = round(max(0.1, new_total), 3)
            except Exception as exc:
                log_tail.append(f"RhythmDNA Beat Sync pominięty: {exc}")
                if len(log_tail) > 25:
                    log_tail.pop(0)

        # ── Etap 0.35: ActionLock Framing (smart_follow) dla klipów bez pre-renderu FX ──
        if config.fit_mode == "smart_follow":
            frame_indices = [
                idx for idx, c in enumerate(working_clips)
                if not c.already_normalized and c.framing_info is None
            ]
            if frame_indices:
                if cancel_event.is_set():
                    raise RenderCancelled("Renderowanie zostało anulowane przez użytkownika.")
                progress_cb(
                    RenderProgress(
                        percent=round(max(2.0, fx_pct_budget), 1),
                        stage=f"Analiza inteligentnego kadrowania ({len(frame_indices)} klipów)...",
                        current_time=0.0,
                        total_time=float(len(frame_indices)),
                        log_tail=list(log_tail),
                    )
                )

                def _analyze_one_framing(c_idx: int) -> tuple[int, dict[str, object] | None]:
                    c_obj = working_clips[c_idx]
                    try:
                        f_info = analyze_smart_framing(
                            video_path=c_obj.path,
                            src_w=c_obj.width,
                            src_h=c_obj.height,
                            dst_w=width,
                            dst_h=height,
                            anchor_points=None,
                            use_cache=True,
                        )
                        return c_idx, f_info
                    except Exception:
                        return c_idx, None

                if len(frame_indices) == 1:
                    c_idx, f_info = _analyze_one_framing(frame_indices[0])
                    if f_info is not None:
                        working_clips[c_idx].framing_info = f_info
                else:
                    with ThreadPoolExecutor(max_workers=min(2, len(frame_indices))) as fr_pool:
                        futs = [fr_pool.submit(_analyze_one_framing, idx) for idx in frame_indices]
                        for fut in as_completed(futs):
                            if cancel_event.is_set():
                                raise RenderCancelled("Renderowanie zostało anulowane przez użytkownika.")
                            c_idx, f_info = fut.result()
                            if f_info is not None:
                                working_clips[c_idx].framing_info = f_info

        # Oblicz dokładny czas startu każdego klipu oraz punkty przejść (do idealnej synchronizacji SFX i transition_whoosh)
        sfx_wav_path: Path | None = None
        has_impact_sfx = bool(clip_sfx_map and config.sfx_volume > 0.001)
        has_whoosh_candidates = bool(
            use_transition_whoosh
            and len(working_clips) >= 2
            and any(t_name != "none" and t_d > 0.05 for t_name, t_d in cuts)
        )

        if has_impact_sfx or has_whoosh_candidates:
            clip_starts: list[float] = [0.0]
            transition_midpoints: list[float] = []
            cur_end = working_clips[0].duration
            for i in range(1, len(working_clips)):
                t_name, trans_d = cuts[i - 1]
                st_i = max(0.0, cur_end - trans_d)
                clip_starts.append(st_i)
                if t_name != "none" and trans_d > 0.05:
                    transition_midpoints.append(st_i + trans_d * 0.5)
                cur_end = st_i + working_clips[i].duration

            global_sfx_events: list[dict[str, object]] = []
            if has_impact_sfx:
                for clip_idx, ev_list in clip_sfx_map.items():
                    base_t = clip_starts[clip_idx]
                    for ev in ev_list:
                        global_sfx_events.append({
                            "sfx": ev["sfx"],
                            "time": round(base_t + float(ev["time"]), 3),
                            "volume": round(float(ev.get("volume", 0.85)) * config.sfx_volume, 3),
                        })

            if use_transition_whoosh and transition_midpoints:
                # transition_whoosh ma lead_in=0.08s w SFX_PRESET_MAP -> szczyt trafia idealnie w środek przejścia
                for mid_t in transition_midpoints:
                    global_sfx_events.append({
                        "sfx": "transition_whoosh",
                        "time": round(mid_t, 3),
                        "volume": 0.35,
                    })

            if global_sfx_events:
                sfx_wav_path = build_sfx_track(
                    sfx_events=global_sfx_events,
                    total_duration=estimated_total,
                    out_wav_path=temp_dir / "sfx_track.wav",
                    global_sfx_volume=1.0,
                )

        has_sfx = sfx_wav_path is not None and sfx_wav_path.is_file()

        # ── Etap 0.5: Opcjonalne kinetyczne napisy piosenki (Kinetic Lyrics ASS) ──
        lyrics_ass_path: Path | None = None
        lyrics_words_count = 0
        if config.lyrics is not None and config.lyrics.enabled:
            if cancel_event.is_set():
                raise RenderCancelled("Renderowanie zostało anulowane przez użytkownika.")
            progress_cb(
                RenderProgress(
                    percent=round(max(2.0, fx_pct_budget), 1),
                    stage="Generowanie kinetycznych napisów piosenki...",
                    current_time=0.0,
                    total_time=estimated_total,
                    log_tail=list(log_tail),
                )
            )
            lyrics_ass_path, lyrics_words_count = resolve_lyrics_ass_for_montage(
                lyrics_cfg=config.lyrics,
                music_path=config.music_path if has_music else None,
                music_start=config.music_start,
                total_duration=estimated_total,
                loop_music=config.loop_music,
                width=width,
                height=height,
                out_ass_path=temp_dir / "lyrics.ass",
            )

        main_base_pct = max(5.0 if lyrics_ass_path else 1.0, fx_pct_budget)
        main_span_pct = 99.0 - main_base_pct

        # Przypadek 1: Mała/średnia paczka — jeden przebieg bezpośrednio do MP4
        if len(working_clips) <= MAX_CLIPS_PER_PASS:
            progress_cb(
                RenderProgress(
                    percent=round(main_base_pct, 1),
                    stage=f"Renderowanie kompilacji ({len(working_clips)} klipów)...",
                    current_time=0.0,
                    total_time=estimated_total,
                    log_tail=list(log_tail),
                )
            )
            next_idx = len(working_clips)
            music_idx = next_idx if has_music else None
            if has_music:
                next_idx += 1
            sfx_idx = next_idx if has_sfx else None

            fg_text, v_lbl, a_lbl, exp_dur = _build_pass_filtergraph(
                clips=working_clips,
                cuts=cuts,
                width=width,
                height=height,
                fps=fps,
                fit_mode=config.fit_mode,
                include_orig_audio=include_orig_audio,
                orig_audio_volume=config.orig_audio_volume,
                music_input_idx=music_idx,
                music_duration=config.music_duration,
                music_volume=config.music_volume,
                music_start=config.music_start,
                loop_music=config.loop_music,
                music_fade_in=config.music_fade_in,
                music_fade_out=config.music_fade_out,
                video_fade_in=config.video_fade_in,
                video_fade_out=config.video_fade_out,
                apply_final_audio_fx=True,
                sfx_input_idx=sfx_idx,
                lyrics_ass_path=lyrics_ass_path,
                lyrics_style=(config.lyrics.style if config.lyrics else "kinetic_bold"),
                smart_audio_ducking=use_smart_ducking,
                normalize_clip_audio=use_normalize_audio,
                ffmpeg_bin=ffmpeg_path,
            )

            cmd = [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "warning", "-progress", "pipe:1"]
            for c in working_clips:
                cmd.extend(["-i", str(c.path)])
            if has_music and config.music_path is not None:
                if config.loop_music:
                    cmd.extend(["-stream_loop", "-1"])
                cmd.extend(["-i", str(config.music_path)])
            if has_sfx and sfx_wav_path is not None:
                cmd.extend(["-i", str(sfx_wav_path)])

            _append_filter_complex_args(cmd, fg_text, temp_dir, "pass_single.fg", ffmpeg_path)
            cmd.extend(["-map", f"[{v_lbl}]"])
            if a_lbl:
                cmd.extend(["-map", f"[{a_lbl}]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
            else:
                cmd.append("-an")

            def _on_single_prog(frac: float, cur_s: float) -> None:
                progress_cb(
                    RenderProgress(
                        percent=round(main_base_pct + frac * main_span_pct, 1),
                        stage=f"Renderowanie kompilacji ({len(working_clips)} klipów)...",
                        current_time=round(cur_s, 1),
                        total_time=exp_dur,
                        log_tail=list(log_tail),
                    )
                )

            _run_ffmpeg_pass_with_hw_fallback(
                base_cmd=cmd,
                quality=config.quality,
                ffmpeg_path=ffmpeg_path,
                output_path=config.output_path,
                extra_output_args=["-movflags", "+faststart"],
                expected_duration=exp_dur,
                cancel_event=cancel_event,
                on_subprogress=_on_single_prog,
                log_tail=log_tail,
            )

        # Przypadek 2: Duża paczka (> MAX_CLIPS_PER_PASS) — renderowanie etapowe (batching)
        else:
            chunk_size = MAX_CLIPS_PER_PASS
            chunk_ranges: list[tuple[int, int]] = []
            start = 0
            while start < len(working_clips):
                end = min(len(working_clips), start + chunk_size)
                # Unikaj samotnego 1-klipowego ostatniego chunka jeśli można go wyrównać
                if len(working_clips) - end == 1:
                    end = len(working_clips)
                chunk_ranges.append((start, end))
                start = end

            total_chunks = len(chunk_ranges)
            intermediate_clips: list[ClipInput] = []
            boundary_cuts: list[tuple[str, float]] = []
            chunks_budget = main_span_pct * 0.65
            final_budget = main_span_pct * 0.35

            for chunk_idx, (s_idx, e_idx) in enumerate(chunk_ranges):
                if cancel_event.is_set():
                    raise RenderCancelled("Renderowanie zostało anulowane przez użytkownika.")

                sub_clips = working_clips[s_idx:e_idx]
                sub_cuts = cuts[s_idx : e_idx - 1]
                chunk_out = temp_dir / f"chunk_{chunk_idx:03d}.mkv"

                stage_label = f"Etap {chunk_idx + 1}/{total_chunks + 1}: łączenie paczki klipów {s_idx + 1}–{e_idx}..."

                fg_text, v_lbl, a_lbl, sub_dur = _build_pass_filtergraph(
                    clips=sub_clips,
                    cuts=sub_cuts,
                    width=width,
                    height=height,
                    fps=fps,
                    fit_mode=config.fit_mode,
                    include_orig_audio=include_orig_audio,
                    orig_audio_volume=1.0,
                    music_input_idx=None,
                    music_duration=0.0,
                    music_volume=0.0,
                    music_start=0.0,
                    loop_music=False,
                    music_fade_in=0.0,
                    music_fade_out=0.0,
                    video_fade_in=0.0,
                    video_fade_out=0.0,
                    apply_final_audio_fx=False,
                    smart_audio_ducking=False,
                    normalize_clip_audio=use_normalize_audio,
                    ffmpeg_bin=ffmpeg_path,
                )

                cmd = [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "warning", "-progress", "pipe:1"]
                for c in sub_clips:
                    cmd.extend(["-i", str(c.path)])
                _append_filter_complex_args(
                    cmd, fg_text, temp_dir, f"pass_chunk_{chunk_idx:03d}.fg", ffmpeg_path
                )
                cmd.extend(["-map", f"[{v_lbl}]"])
                if a_lbl:
                    cmd.extend(["-map", f"[{a_lbl}]", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2"])
                else:
                    cmd.append("-an")

                chunk_base_pct = main_base_pct + (chunk_idx / total_chunks) * chunks_budget
                chunk_span_pct = chunks_budget / total_chunks

                def _on_chunk_prog(
                    frac: float,
                    cur_s: float,
                    _base: float = chunk_base_pct,
                    _span: float = chunk_span_pct,
                    _label: str = stage_label,
                    _dur: float = sub_dur,
                ) -> None:
                    progress_cb(
                        RenderProgress(
                            percent=round(_base + frac * _span, 1),
                            stage=_label,
                            current_time=round(cur_s, 1),
                            total_time=_dur,
                            log_tail=list(log_tail),
                        )
                    )

                _run_ffmpeg_pass_with_hw_fallback(
                    base_cmd=cmd,
                    quality="intermediate",
                    ffmpeg_path=ffmpeg_path,
                    output_path=chunk_out,
                    extra_output_args=[],
                    expected_duration=sub_dur,
                    cancel_event=cancel_event,
                    on_subprogress=_on_chunk_prog,
                    log_tail=log_tail,
                )

                probed = probe_video(chunk_out)
                intermediate_clips.append(
                    ClipInput(
                        path=chunk_out,
                        duration=probed["duration"] or sub_dur,
                        width=width,
                        height=height,
                        has_audio=probed["has_audio"],
                        already_normalized=True,
                    )
                )
                if e_idx < len(working_clips):
                    boundary_cuts.append(cuts[e_idx - 1])

            # Finałowy przebieg: łączenie paczek + jeden ciągły podkład muzyczny + SFX + docelowy kodek MP4
            final_stage = f"Etap {total_chunks + 1}/{total_chunks + 1}: finalny montaż i miksowanie podkładu..."
            next_idx = len(intermediate_clips)
            music_idx = next_idx if has_music else None
            if has_music:
                next_idx += 1
            sfx_idx = next_idx if has_sfx else None

            fg_text, v_lbl, a_lbl, exp_dur = _build_pass_filtergraph(
                clips=intermediate_clips,
                cuts=boundary_cuts,
                width=width,
                height=height,
                fps=fps,
                fit_mode="pad",  # Paczki mają już dokładny docelowy wymiar WxH
                include_orig_audio=include_orig_audio,
                orig_audio_volume=config.orig_audio_volume,
                music_input_idx=music_idx,
                music_duration=config.music_duration,
                music_volume=config.music_volume,
                music_start=config.music_start,
                loop_music=config.loop_music,
                music_fade_in=config.music_fade_in,
                music_fade_out=config.music_fade_out,
                video_fade_in=config.video_fade_in,
                video_fade_out=config.video_fade_out,
                apply_final_audio_fx=True,
                sfx_input_idx=sfx_idx,
                lyrics_ass_path=lyrics_ass_path,
                lyrics_style=(config.lyrics.style if config.lyrics else "kinetic_bold"),
                smart_audio_ducking=use_smart_ducking,
                normalize_clip_audio=False,  # Pojedyncze klipy zostały już wyrównane na etapie chunków
                ffmpeg_bin=ffmpeg_path,
            )

            cmd = [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "warning", "-progress", "pipe:1"]
            for c in intermediate_clips:
                cmd.extend(["-i", str(c.path)])
            if has_music and config.music_path is not None:
                if config.loop_music:
                    cmd.extend(["-stream_loop", "-1"])
                cmd.extend(["-i", str(config.music_path)])
            if has_sfx and sfx_wav_path is not None:
                cmd.extend(["-i", str(sfx_wav_path)])

            _append_filter_complex_args(cmd, fg_text, temp_dir, "pass_final.fg", ffmpeg_path)
            cmd.extend(["-map", f"[{v_lbl}]"])
            if a_lbl:
                cmd.extend(["-map", f"[{a_lbl}]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
            else:
                cmd.append("-an")

            final_base_pct = main_base_pct + chunks_budget

            def _on_final_prog(frac: float, cur_s: float) -> None:
                progress_cb(
                    RenderProgress(
                        percent=round(final_base_pct + frac * final_budget, 1),
                        stage=final_stage,
                        current_time=round(cur_s, 1),
                        total_time=exp_dur,
                        log_tail=list(log_tail),
                    )
                )

            _run_ffmpeg_pass_with_hw_fallback(
                base_cmd=cmd,
                quality=config.quality,
                ffmpeg_path=ffmpeg_path,
                output_path=config.output_path,
                extra_output_args=["-movflags", "+faststart"],
                expected_duration=exp_dur,
                cancel_event=cancel_event,
                on_subprogress=_on_final_prog,
                log_tail=log_tail,
            )

        # Weryfikacja wyniku
        out_info = probe_video(config.output_path)
        progress_cb(
            RenderProgress(
                percent=100.0,
                stage="Gotowe!",
                current_time=out_info["duration"],
                total_time=out_info["duration"],
                log_tail=list(log_tail),
            )
        )
        return {
            "filename": config.output_path.name,
            "path": str(config.output_path),
            "duration": out_info["duration"],
            "width": out_info["width"],
            "height": out_info["height"],
            "size": out_info["size"],
            "has_audio": out_info["has_audio"],
            "clips_count": len(config.clips),
            "effects_count": total_effects_count,
            "lyrics_words_count": lyrics_words_count,
            "beat_sync_applied": beat_sync_applied,
            "beat_sync_bpm": beat_sync_bpm,
        }
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
