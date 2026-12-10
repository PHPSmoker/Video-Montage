"""Silnik montażu wideo oparty o FFmpeg (xfade, acrossfade, ciągły podkład muzyczny, batching)."""

from __future__ import annotations

import os
import random
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from effects_engine import (
    EFFECT_COLORS,
    EFFECT_PRESETS,
    SFX_PRESETS,
    ImpactEffect,
    build_sfx_track,
    parse_effects_list,
    render_clip_with_effects,
)
from ffmpeg_utils import SUBPROCESS_FLAGS, find_ffmpeg_binaries, probe_video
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

# Lista przejść obsługiwanych przez filtr xfade (z polskimi etykietami dla UI)
TRANSITIONS: list[dict[str, str]] = [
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


@dataclass
class MontageConfig:
    clips: list[ClipInput]
    output_path: Path
    resolution_preset: str = "16:9_1080"
    fit_mode: str = "blur"  # blur | crop | pad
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


def _video_norm_filter(idx: int, width: int, height: int, fps: int, fit_mode: str) -> str:
    """Buduje filtr normalizujący klip wideo do wspólnego formatu, rozdzielczości, FPS i timebase."""
    if fit_mode == "crop":
        return (
            f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps},format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[v{idx}]"
        )
    if fit_mode == "pad":
        return (
            f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"fps={fps},format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[v{idx}]"
        )
    # Domyślny tryb: blur (rozmyte tło dopasowane do proporcji, szybkie skalowanie tła)
    bw = _even(max(64, width // 4))
    bh = _even(max(64, height // 4))
    return (
        f"[{idx}:v]fps={fps},format=yuv420p,setsar=1,split=2[bg{idx}][fg{idx}];"
        f"[bg{idx}]scale={bw}:{bh}:force_original_aspect_ratio=increase,"
        f"crop={bw}:{bh},gblur=sigma=6,scale={width}:{height}:flags=bilinear[bgb{idx}];"
        f"[fg{idx}]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs{idx}];"
        f"[bgb{idx}][fgs{idx}]overlay=(W-w)/2:(H-h)/2,format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[v{idx}]"
    )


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
) -> tuple[str, str, str | None, float]:
    """
    Tworzy pełny filter_complex dla pojedynczego przebiegu FFmpeg.
    Zwraca: (filtergraph_str, final_video_label, final_audio_label_or_None, expected_duration)
    """
    lines: list[str] = []

    # 1. Normalizacja strumieni wideo (i opcjonalnie oryginalnego audio)
    for i, clip in enumerate(clips):
        lines.append(_video_norm_filter(i, width, height, fps, fit_mode))
        if include_orig_audio:
            if clip.has_audio:
                lines.append(
                    f"[{i}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                    f"atrim=0:{clip.duration:.3f},asetpts=PTS-STARTPTS[a{i}]"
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
            lines.append(
                f"[{cur_v}][v{i}]xfade=transition={trans_name}:duration={trans_d:.3f}:offset={offset:.3f}[{next_v}]"
            )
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

        mix_inputs: list[str] = []

        if has_orig and cur_a is not None:
            orig_chain = [f"volume={orig_audio_volume:.3f}"]
            if video_fade_out > 0.1 and video_fade_out < total_dur * 0.45:
                o_out_st = max(0.0, total_dur - video_fade_out)
                orig_chain.append(f"afade=t=out:st={o_out_st:.3f}:d={video_fade_out:.3f}")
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

            lines.append(f"[{music_input_idx}:a]{','.join(bgm_chain)}[bgm]")
            mix_inputs.append("[bgm]")

        if has_sfx and sfx_input_idx is not None:
            lines.append(
                f"[{sfx_input_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"atrim=0:{total_dur:.3f},apad=whole_dur={total_dur:.3f},asetpts=PTS-STARTPTS[sfx_trk]"
            )
            mix_inputs.append("[sfx_trk]")

        if len(mix_inputs) == 1:
            lines.append(f"{mix_inputs[0]}alimiter=limit=0.95[afinal]")
            final_a = "afinal"
        elif len(mix_inputs) > 1:
            lines.append(
                f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:"
                f"dropout_transition=2:normalize=0,alimiter=limit=0.95[afinal]"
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


def render_montage(
    config: MontageConfig,
    progress_cb: Callable[[RenderProgress], None],
    cancel_event: threading.Event,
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
    preset, crf = QUALITY_PRESETS.get(config.quality, ("medium", 20))
    rng = random.Random(config.random_seed)

    include_orig_audio = config.orig_audio_volume > 0.001
    has_music = config.music_path is not None and config.music_path.is_file() and config.music_volume > 0.001

    config.output_path.parent.mkdir(parents=True, exist_ok=True)
    log_tail: list[str] = []

    temp_dir = Path(tempfile.mkdtemp(prefix="montage_render_"))
    try:
        # ── Etap 0: Pre-render klipów posiadających efekty punktowe (Impact FX) ──
        fx_indices = [idx for idx, c in enumerate(config.clips) if c.effects]
        total_effects_count = sum(len(c.effects) for c in config.clips)
        working_clips: list[ClipInput] = list(config.clips)
        clip_sfx_map: dict[int, list[dict[str, object]]] = {}

        fx_pct_budget = 26.0 if fx_indices else 0.0

        if fx_indices:
            for fx_pos, clip_idx in enumerate(fx_indices):
                if cancel_event.is_set():
                    raise RenderCancelled("Renderowanie zostało anulowane przez użytkownika.")
                src_clip = config.clips[clip_idx]
                fx_pct = round(1.0 + (fx_pos / len(fx_indices)) * (fx_pct_budget - 1.0), 1)
                progress_cb(
                    RenderProgress(
                        percent=fx_pct,
                        stage=f"Nakładanie efektów FX na klip {fx_pos + 1}/{len(fx_indices)}...",
                        current_time=0.0,
                        total_time=src_clip.duration,
                        log_tail=list(log_tail),
                    )
                )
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
                working_clips[clip_idx] = ClipInput(
                    path=fx_res["path"],
                    duration=float(fx_res["duration"]),
                    width=width,
                    height=height,
                    has_audio=bool(fx_res["has_audio"]),
                    transition=src_clip.transition,
                    effects=[],
                )
                if fx_res["remapped_sfx"]:
                    clip_sfx_map[clip_idx] = fx_res["remapped_sfx"]

        cuts, estimated_total = _compute_cut_plan(
            working_clips,
            config.transition,
            config.transition_duration,
            rng,
        )

        # Oblicz dokładny czas startu każdego klipu na osi czasu (do idealnej synchronizacji SFX)
        sfx_wav_path: Path | None = None
        if clip_sfx_map and config.sfx_volume > 0.001:
            clip_starts: list[float] = [0.0]
            cur_end = working_clips[0].duration
            for i in range(1, len(working_clips)):
                _, trans_d = cuts[i - 1]
                st_i = max(0.0, cur_end - trans_d)
                clip_starts.append(st_i)
                cur_end = st_i + working_clips[i].duration

            global_sfx_events: list[dict[str, object]] = []
            for clip_idx, ev_list in clip_sfx_map.items():
                base_t = clip_starts[clip_idx]
                for ev in ev_list:
                    global_sfx_events.append({
                        "sfx": ev["sfx"],
                        "time": round(base_t + float(ev["time"]), 3),
                        "volume": float(ev.get("volume", 0.85)),
                    })

            if global_sfx_events:
                sfx_wav_path = build_sfx_track(
                    sfx_events=global_sfx_events,
                    total_duration=estimated_total,
                    out_wav_path=temp_dir / "sfx_track.wav",
                    global_sfx_volume=config.sfx_volume,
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

            cmd.extend(["-filter_complex", fg_text, "-map", f"[{v_lbl}]"])
            if a_lbl:
                cmd.extend(["-map", f"[{a_lbl}]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
            else:
                cmd.append("-an")

            cmd.extend([
                "-c:v", "libx264",
                "-preset", preset,
                "-crf", str(crf),
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                str(config.output_path),
            ])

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

            _run_ffmpeg_pass(cmd, exp_dur, cancel_event, _on_single_prog, log_tail)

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
                )

                cmd = [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "warning", "-progress", "pipe:1"]
                for c in sub_clips:
                    cmd.extend(["-i", str(c.path)])
                cmd.extend(["-filter_complex", fg_text, "-map", f"[{v_lbl}]"])
                if a_lbl:
                    cmd.extend(["-map", f"[{a_lbl}]", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2"])
                else:
                    cmd.append("-an")
                cmd.extend([
                    "-c:v", "libx264",
                    "-preset", "ultrafast",
                    "-crf", "15",
                    "-pix_fmt", "yuv420p",
                    str(chunk_out),
                ])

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

                _run_ffmpeg_pass(cmd, sub_dur, cancel_event, _on_chunk_prog, log_tail)

                probed = probe_video(chunk_out)
                intermediate_clips.append(
                    ClipInput(
                        path=chunk_out,
                        duration=probed["duration"] or sub_dur,
                        width=width,
                        height=height,
                        has_audio=probed["has_audio"],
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

            cmd.extend(["-filter_complex", fg_text, "-map", f"[{v_lbl}]"])
            if a_lbl:
                cmd.extend(["-map", f"[{a_lbl}]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
            else:
                cmd.append("-an")

            cmd.extend([
                "-c:v", "libx264",
                "-preset", preset,
                "-crf", str(crf),
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                str(config.output_path),
            ])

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

            _run_ffmpeg_pass(cmd, exp_dur, cancel_event, _on_final_prog, log_tail)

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
        }
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
