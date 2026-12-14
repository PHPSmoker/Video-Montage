"""Silnik efektów punktowych (Impact FX) i syntezy SFX dla Video Montage Studio.

Czysty Python (stdlib) + FFmpeg — zero dodatkowych zależności zewnętrznych.
Obsługuje:
  - lens_flare   : promienisty rozbłysk / anamorphic lens flare + błysk ekspozycji w punkcie (x, y)
  - punch_shake  : dynamiczny Punch Zoom w punkt (x, y) + tłumione drgnięcie kamery
  - shockwave    : rozszerzający się pierścień energetyczny w punkcie (x, y) + RGB split
  - rgb_glitch   : wielopulsowe rozszczepienie kanałów RGB (chromatic aberration) + kontrast
  - slowmo_hit   : chwilowe spowolnienie (Micro Slow-Mo / Hitstop) z obsługą audio atempo
  - super_impact : gotowe kombo (Lens Flare + Shockwave + Punch Zoom & Shake + RGB accent)
  - SFX audio    : proceduralna synteza 48 kHz stereo WAV (whoosh_boom, boom, hit, laser_pop, slowmo_drop)
"""

from __future__ import annotations

import array
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import uuid
import wave
import zlib
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from ffmpeg_utils import (
    BASE_DIR,
    SUBPROCESS_FLAGS,
    build_h264_encode_args,
    detect_hw_encoder,
    find_ffmpeg_binaries,
    probe_video,
)
from framing_engine import analyze_smart_framing

FX_CACHE_DIR = BASE_DIR / "workspace" / "fx_cache"
FX_CACHE_VERSION = "v1"

# ─── Katalog presetów efektów, kolorów i dźwięków SFX ────────────────────────

EFFECT_PRESETS: list[dict[str, Any]] = [
    {
        "id": "super_impact",
        "icon": "🔥",
        "label": "Combo: Rozbłysk + Punch + Fala",
        "label_en": "Combo: Flare + Punch + Shockwave",
        "description": "Pełny efekt epickiego uderzenia: rozbłysk światła, fala uderzeniowa, punch zoom, shake i błysk RGB.",
        "description_en": "Full epic hit combo: lens flare, shockwave ring, punch zoom, camera shake, and RGB accent.",
        "default_duration": 0.55,
        "default_color": "gold",
        "default_sfx": "whoosh_boom",
        "uses_point": True,
        "uses_color": True,
    },
    {
        "id": "lens_flare",
        "icon": "⚡",
        "label": "Rozbłysk / Lens Flare",
        "label_en": "Lens Flare / Flash Burst",
        "description": "Kinowy rozbłysk światła z poświatą i poziomą flarą w punkcie uderzenia.",
        "description_en": "Cinematic starburst glow and anamorphic streak at the impact point.",
        "default_duration": 0.45,
        "default_color": "gold",
        "default_sfx": "hit",
        "uses_point": True,
        "uses_color": True,
    },
    {
        "id": "punch_shake",
        "icon": "💥",
        "label": "Punch Zoom + Camera Shake",
        "label_en": "Punch Zoom + Camera Shake",
        "description": "Dynamiczny kop przybliżeniem w punkt uderzenia i tłumione drgnięcie kamery.",
        "description_en": "Snappy punch-in zoom toward the impact point with damped camera shake.",
        "default_duration": 0.40,
        "default_color": "white",
        "default_sfx": "boom",
        "uses_point": True,
        "uses_color": False,
    },
    {
        "id": "shockwave",
        "icon": "🌊",
        "label": "Fala uderzeniowa + RGB Split",
        "label_en": "Shockwave Ring + RGB Split",
        "description": "Rozchodzący się pierścień energii z punktu uderzenia oraz chwilowe rozszczepienie RGB.",
        "description_en": "Expanding luminous shockwave ring from the hit point plus chromatic RGB split.",
        "default_duration": 0.48,
        "default_color": "cyan",
        "default_sfx": "laser_pop",
        "uses_point": True,
        "uses_color": True,
    },
    {
        "id": "rgb_glitch",
        "icon": "🌈",
        "label": "RGB Split / Chromatic Glitch",
        "label_en": "RGB Split / Chromatic Glitch",
        "description": "Szybkie rozszczepienie kanałów RGB z podbiciem kontrastu i nasycenia.",
        "description_en": "Punchy multi-pulse chromatic aberration glitch with contrast/saturation kick.",
        "default_duration": 0.35,
        "default_color": "magenta",
        "default_sfx": "hit",
        "uses_point": False,
        "uses_color": False,
    },
    {
        "id": "slowmo_hit",
        "icon": "🐢",
        "label": "Micro Slow-Mo / Hitstop",
        "label_en": "Micro Slow-Mo / Hitstop",
        "description": "Chwilowe spowolnienie akcji (~0.4x) w momencie strzału z kinowym podbiciem i powrotem do 1x.",
        "description_en": "Brief cinematic slow-motion (~0.4x) on impact with subtle glow, then back to 1x.",
        "default_duration": 0.60,
        "default_color": "cyan",
        "default_sfx": "slowmo_drop",
        "uses_point": False,
        "uses_color": False,
    },
]

VALID_EFFECT_TYPES = {p["id"] for p in EFFECT_PRESETS}
EFFECT_PRESET_MAP = {p["id"]: p for p in EFFECT_PRESETS}

EFFECT_COLORS: list[dict[str, Any]] = [
    {"id": "gold", "label": "Złoty", "label_en": "Gold", "hex": "#ffd15c", "rgb": (255, 206, 78)},
    {"id": "white", "label": "Biały", "label_en": "White", "hex": "#ffffff", "rgb": (255, 255, 255)},
    {"id": "cyan", "label": "Cyjan / Neon", "label_en": "Neon Cyan", "hex": "#38e8ff", "rgb": (56, 232, 255)},
    {"id": "orange", "label": "Ognisty", "label_en": "Blaze Orange", "hex": "#ff7a29", "rgb": (255, 118, 36)},
    {"id": "magenta", "label": "Magenta", "label_en": "Magenta", "hex": "#ff4fd8", "rgb": (255, 76, 214)},
    {"id": "red", "label": "Czerwony", "label_en": "Crimson Red", "hex": "#ff3b5c", "rgb": (255, 58, 92)},
    {"id": "lime", "label": "Limonkowy", "label_en": "Electric Lime", "hex": "#84ff3b", "rgb": (132, 255, 62)},
]

EFFECT_COLOR_MAP = {c["id"]: c for c in EFFECT_COLORS}

SFX_PRESETS: list[dict[str, Any]] = [
    {"id": "none", "label": "Brak dźwięku SFX", "label_en": "No SFX", "lead_in": 0.0},
    {"id": "whoosh_boom", "label": "Whoosh → Bass Boom", "label_en": "Whoosh → Bass Boom", "lead_in": 0.22},
    {"id": "boom", "label": "Bass Boom (Sub Drop)", "label_en": "Bass Boom (Sub Drop)", "lead_in": 0.0},
    {"id": "hit", "label": "Impact Punch (Uderzenie)", "label_en": "Impact Punch", "lead_in": 0.0},
    {"id": "laser_pop", "label": "Neon Energy Burst", "label_en": "Neon Energy Burst", "lead_in": 0.0},
    {"id": "slowmo_drop", "label": "Slow-Mo Bass Dive", "label_en": "Slow-Mo Bass Dive", "lead_in": 0.0},
    {"id": "transition_whoosh", "label": "Subtelny świst przejścia", "label_en": "Subtle Transition Whoosh", "lead_in": 0.08},
]

SFX_PRESET_MAP = {s["id"]: s for s in SFX_PRESETS}


@dataclass
class ImpactEffect:
    type: str = "super_impact"
    time: float = 0.0
    duration: float | None = None
    intensity: float = 1.0
    x: float = 0.5
    y: float = 0.5
    color: str | None = None
    sfx: str | None = None
    sfx_volume: float = 0.85
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def normalized(self, clip_duration: float | None = None) -> ImpactEffect:
        fx_type = self.type if self.type in VALID_EFFECT_TYPES else "super_impact"
        preset = EFFECT_PRESET_MAP[fx_type]

        dur = float(self.duration) if self.duration is not None else float(preset["default_duration"])
        dur = round(max(0.15, min(2.5, dur)), 3)

        t = max(0.0, float(self.time))
        if clip_duration is not None and clip_duration > 0.1:
            t = min(t, max(0.0, clip_duration - 0.05))
        t = round(t, 3)

        intensity = round(max(0.25, min(1.5, float(self.intensity))), 2)
        x = round(max(0.0, min(1.0, float(self.x))), 4)
        y = round(max(0.0, min(1.0, float(self.y))), 4)

        color = self.color if self.color in EFFECT_COLOR_MAP else str(preset["default_color"])
        sfx = self.sfx if self.sfx in SFX_PRESET_MAP else str(preset["default_sfx"])
        sfx_vol = round(max(0.0, min(1.5, float(self.sfx_volume))), 2)

        return ImpactEffect(
            id=self.id or uuid.uuid4().hex[:8],
            type=fx_type,
            time=t,
            duration=dur,
            intensity=intensity,
            x=x,
            y=y,
            color=color,
            sfx=sfx,
            sfx_volume=sfx_vol,
        )

    def to_dict(self) -> dict[str, Any]:
        n = self.normalized()
        return {
            "id": n.id,
            "type": n.type,
            "time": n.time,
            "duration": n.duration,
            "intensity": n.intensity,
            "x": n.x,
            "y": n.y,
            "color": n.color,
            "sfx": n.sfx,
            "sfx_volume": n.sfx_volume,
        }


def parse_effect(raw: ImpactEffect | dict[str, Any], clip_duration: float | None = None) -> ImpactEffect:
    if isinstance(raw, ImpactEffect):
        return raw.normalized(clip_duration)
    if not isinstance(raw, dict):
        raise ValueError("Nieprawidłowy format efektu.")
    fx = ImpactEffect(
        id=str(raw.get("id") or uuid.uuid4().hex[:8]),
        type=str(raw.get("type") or "super_impact"),
        time=float(raw.get("time", 0.0)),
        duration=float(raw["duration"]) if raw.get("duration") is not None else None,
        intensity=float(raw.get("intensity", 1.0)),
        x=float(raw.get("x", 0.5)),
        y=float(raw.get("y", 0.5)),
        color=str(raw["color"]) if raw.get("color") else None,
        sfx=str(raw["sfx"]) if raw.get("sfx") is not None else None,
        sfx_volume=float(raw.get("sfx_volume", 0.85)),
    )
    return fx.normalized(clip_duration)


def parse_effects_list(
    raw_list: list[Any] | None,
    clip_duration: float | None = None,
) -> list[ImpactEffect]:
    if not raw_list:
        return []
    parsed = [parse_effect(item, clip_duration=clip_duration) for item in raw_list]
    parsed.sort(key=lambda e: e.time)
    return parsed


# ─── Minimalny enkoder PNG RGBA (czysty Python stdlib) ───────────────────────


def _write_rgba_png(path: Path, width: int, height: int, rgba_rows: list[bytes]) -> None:
    """Zapisuje nieskompresowane wiersze RGBA jako poprawny plik PNG 8-bit."""
    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw_scanlines = b"".join(b"\x00" + row for row in rgba_rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw_scanlines, level=6))
        + _chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(png_bytes)
    tmp.replace(path)


def _mirror_quadrant_to_rows(
    half_w: int,
    half_h: int,
    quad_pixels: list[list[tuple[int, int, int, int]]],
) -> list[bytes]:
    """Odbija 1 ćwiartkę (half_w x half_h) symetrycznie na pełny obraz (2*half_w x 2*half_h)."""
    full_rows: list[bytes] = []
    # Górna połowa: y od half_h-1 do 0
    for qy in range(half_h - 1, -1, -1):
        qrow = quad_pixels[qy]
        row_buf = bytearray(half_w * 2 * 4)
        idx = 0
        # Lewa strona: x od half_w-1 do 0
        for qx in range(half_w - 1, -1, -1):
            r, g, b, a = qrow[qx]
            row_buf[idx] = r
            row_buf[idx + 1] = g
            row_buf[idx + 2] = b
            row_buf[idx + 3] = a
            idx += 4
        # Prawa strona: x od 0 do half_w-1
        for qx in range(half_w):
            r, g, b, a = qrow[qx]
            row_buf[idx] = r
            row_buf[idx + 1] = g
            row_buf[idx + 2] = b
            row_buf[idx + 3] = a
            idx += 4
        full_rows.append(bytes(row_buf))
    # Dolna połowa: odbicie lustrzane górnej
    for qy in range(half_h):
        full_rows.append(full_rows[half_h - 1 - qy])
    return full_rows


def get_lens_flare_png(color_id: str, cache_dir: Path = FX_CACHE_DIR) -> Path:
    """Generuje (lub zwraca z cache) kinowy sprite rozbłysku RGBA (384x240) z anamorphic streak + star spikes."""
    c_info = EFFECT_COLOR_MAP.get(color_id, EFFECT_COLOR_MAP["gold"])
    cr, cg, cb = c_info["rgb"]
    out_path = cache_dir / f"flare_{FX_CACHE_VERSION}_{c_info['id']}.png"
    if out_path.is_file() and out_path.stat().st_size > 200:
        return out_path

    half_w, half_h = 192, 120  # 384 x 240 — szeroki kinowy anamorphic flare
    exp = math.exp
    sqrt = math.sqrt
    quad: list[list[tuple[int, int, int, int]]] = []

    for qy in range(half_h):
        yn = (qy + 0.5) / half_h  # 0..1 (pion)
        y_sq = yn * yn
        row: list[tuple[int, int, int, int]] = []
        # Wygaszenie przy krawędzi pionowej, żeby nigdy nie było ostrej ramki
        edge_y = max(0.0, 1.0 - (yn ** 4))
        for qx in range(half_w):
            xn = (qx + 0.5) / half_w  # 0..1 (poziom — szerszy!)
            # Okrągłe współrzędne (proporcja 192:120 = 1.6)
            xr = xn * 1.6
            r2 = xr * xr + y_sq
            r = sqrt(r2)

            edge_x = max(0.0, 1.0 - (xn ** 4))
            edge_fade = edge_x * edge_y

            # 1. Oślepiający biały rdzeń
            core = exp(-r2 / 0.014)
            # 2. Miękka kolorowa poświata (halo)
            halo = 0.78 * exp(-r2 / 0.13)
            # 3. Szeroka pozioma flara anamorficzna (klasyk filmowy)
            streak_h = 0.92 * exp(-(y_sq) / 0.0014) * exp(-(xn * xn) / 0.34)
            streak_h_soft = 0.42 * exp(-(y_sq) / 0.012) * exp(-(xn * xn) / 0.42)
            # 4. Pionowy promień gwiazdy
            streak_v = 0.55 * exp(-(xr * xr) / 0.0022) * exp(-(y_sq) / 0.24)
            # 5. Ukośne promienie 45° (4-ramienna gwiazda)
            diag_d = abs(xr - yn)
            diag_spike = 0.44 * exp(-(diag_d * diag_d) / 0.0018) * exp(-r2 / 0.22)
            # 6. Subtelny wewnętrzny pierścień optyczny (lens ring)
            ring = 0.22 * exp(-((r - 0.42) ** 2) / 0.0035) * (1.0 - min(1.0, r))

            glow = (halo + streak_h_soft + streak_v + diag_spike + ring) * edge_fade
            hot = (core + streak_h * 0.85) * edge_fade

            total = min(1.0, hot + glow * 0.88)
            if total < 0.003:
                row.append((0, 0, 0, 0))
                continue

            # W rdzeniu przechodzimy płynnie od koloru do czystej bieli (HDR look)
            white_mix = min(1.0, hot * 1.35)
            pr = min(255, int(cr + (255 - cr) * white_mix))
            pg = min(255, int(cg + (255 - cg) * white_mix))
            pb = min(255, int(cb + (255 - cb) * white_mix))
            pa = min(255, int(255 * (total ** 0.82)))
            row.append((pr, pg, pb, pa))
        quad.append(row)

    rows = _mirror_quadrant_to_rows(half_w, half_h, quad)
    _write_rgba_png(out_path, half_w * 2, half_h * 2, rows)
    return out_path


def get_shockwave_sequence(
    color_id: str,
    cache_dir: Path = FX_CACHE_DIR,
    num_frames: int = 16,
) -> Path:
    """
    Generuje (lub zwraca z cache) 16-klatkową sekwencję PNG (192x192 RGBA)
    rozszerzającej się świetlistej fali uderzeniowej. Zwraca ścieżkę folderu z ring_00.png..ring_15.png.
    """
    c_info = EFFECT_COLOR_MAP.get(color_id, EFFECT_COLOR_MAP["cyan"])
    cr, cg, cb = c_info["rgb"]
    seq_dir = cache_dir / f"shockwave_{FX_CACHE_VERSION}_{c_info['id']}_{num_frames}"
    sentinel = seq_dir / f"ring_{num_frames - 1:02d}.png"
    if sentinel.is_file() and sentinel.stat().st_size > 100:
        return seq_dir

    seq_dir.mkdir(parents=True, exist_ok=True)
    half = 96  # 192 x 192 (gładkie skalowanie bilinear do 600-1000px w FFmpeg)
    exp = math.exp
    sqrt = math.sqrt

    # Prekalkulacja odległości r dla ćwiartki 96x96
    r_grid: list[list[float]] = []
    for qy in range(half):
        yn = (qy + 0.5) / half
        r_grid.append([sqrt(((qx + 0.5) / half) ** 2 + yn * yn) for qx in range(half)])

    for f_idx in range(num_frames):
        p = f_idx / max(1, num_frames - 1)  # 0.0 -> 1.0
        # Ease-out cubic: bardzo szybki wybuch na starcie, miękkie wytracanie
        eased = 1.0 - ((1.0 - p) ** 2.6)
        radius = 0.08 + 0.82 * eased
        # Grubość pierścienia: szersza na starcie, cieńsza gdy się rozchodzi
        sigma_core = 0.032 * (1.0 - 0.45 * p)
        sigma_aura = 0.095 * (1.0 - 0.30 * p)
        # Opacity: mocne wejście, płynny zanik do 0
        fade = ((1.0 - p) ** 1.35) * (min(1.0, p / 0.12) if p < 0.12 else 1.0)
        if f_idx == 0:
            fade = 0.92
        elif f_idx == num_frames - 1:
            fade = 0.0

        inv_2sc2 = 1.0 / (2.0 * sigma_core * sigma_core)
        inv_2sa2 = 1.0 / (2.0 * sigma_aura * sigma_aura)

        quad: list[list[tuple[int, int, int, int]]] = []
        for qy in range(half):
            r_row = r_grid[qy]
            row: list[tuple[int, int, int, int]] = []
            for qx in range(half):
                r = r_row[qx]
                if fade <= 0.001 or r >= 0.99:
                    row.append((0, 0, 0, 0))
                    continue
                edge_fade = max(0.0, 1.0 - (r ** 8))
                dr = r - radius
                dr2 = dr * dr
                rim_core = exp(-dr2 * inv_2sc2)
                rim_aura = 0.72 * exp(-dr2 * inv_2sa2)
                # Drugi mniejszy wewnętrzny echo-pierścień
                dr_in = r - radius * 0.76
                echo = 0.30 * exp(-(dr_in * dr_in) * inv_2sc2 * 1.4)

                # Krótki centralny błysk w pierwszych 3 klatkach
                center_pop = 0.0
                if p < 0.25:
                    center_pop = (1.0 - p / 0.25) * 0.85 * exp(-(r * r) / 0.025)

                val = min(1.0, (rim_core + rim_aura + echo + center_pop) * fade * edge_fade)
                if val < 0.004:
                    row.append((0, 0, 0, 0))
                    continue

                white_mix = min(1.0, (rim_core * 0.9 + center_pop) * 1.15)
                pr = min(255, int(cr + (255 - cr) * white_mix))
                pg = min(255, int(cg + (255 - cg) * white_mix))
                pb = min(255, int(cb + (255 - cb) * white_mix))
                pa = min(255, int(255 * val))
                row.append((pr, pg, pb, pa))
            quad.append(row)

        rows = _mirror_quadrant_to_rows(half, half, quad)
        _write_rgba_png(seq_dir / f"ring_{f_idx:02d}.png", half * 2, half * 2, rows)

    return seq_dir


# ─── Proceduralny syntezator SFX (48 kHz stereo WAV, czysty Python) ──────────


def _write_stereo_wav(path: Path, samples_l: list[float], samples_r: list[float], sr: int = 48000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = min(len(samples_l), len(samples_r))
    buf = bytearray(n * 4)
    pack_into = struct.pack_into
    for i in range(n):
        lv = max(-1.0, min(1.0, samples_l[i]))
        rv = max(-1.0, min(1.0, samples_r[i]))
        pack_into("<hh", buf, i * 4, int(lv * 32000), int(rv * 32000))
    tmp = path.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(buf)
    tmp.replace(path)


def get_sfx_wav(sfx_id: str, cache_dir: Path = FX_CACHE_DIR) -> Path | None:
    """Generuje (lub zwraca z cache) kinowy plik WAV 48kHz stereo dla zadanego SFX."""
    if not sfx_id or sfx_id == "none" or sfx_id not in SFX_PRESET_MAP:
        return None

    out_path = cache_dir / f"sfx_{FX_CACHE_VERSION}_{sfx_id}.wav"
    if out_path.is_file() and out_path.stat().st_size > 1000:
        return out_path

    sr = 48000
    rng = random.Random(4207)
    sin = math.sin
    exp = math.exp
    tanh = math.tanh
    two_pi = 2.0 * math.pi

    samples_l: list[float] = []
    samples_r: list[float] = []

    if sfx_id == "boom":
        dur = 1.15
        n = int(sr * dur)
        phase = 0.0
        lp = 0.0
        for i in range(n):
            t = i / sr
            # Sub-bass pitch drop 125Hz -> 36Hz
            freq = 36.0 + 89.0 * exp(-t * 14.0)
            phase += two_pi * freq / sr
            sub = sin(phase) * exp(-t * 3.1)
            # Transient punch (pierwsze 40ms)
            punch = sin(two_pi * (210.0 * t * exp(-t * 20.0))) * exp(-t * 48.0) * 0.9
            # Niski szum uderzenia (low-passed noise)
            noise = rng.uniform(-1.0, 1.0)
            lp = lp * 0.84 + noise * 0.16
            crunch = lp * exp(-t * 9.5) * 0.85
            # Delikatny stereo spread
            attack = min(1.0, t / 0.004)
            sig = tanh((sub * 1.15 + punch + crunch) * 1.45) * 0.92 * attack
            samples_l.append(sig)
            samples_r.append(tanh((sub * 1.15 + punch - crunch * 0.6 + crunch * 0.4) * 1.45) * 0.92 * attack)

    elif sfx_id == "hit":
        dur = 0.55
        n = int(sr * dur)
        phase = 0.0
        lp = 0.0
        for i in range(n):
            t = i / sr
            freq = 52.0 + 185.0 * exp(-t * 28.0)
            phase += two_pi * freq / sr
            body = sin(phase) * exp(-t * 8.5)
            # Ostry klik kontaktu (piłka / uderzenie)
            noise = rng.uniform(-1.0, 1.0)
            lp = lp * 0.55 + noise * 0.45
            snap = lp * exp(-t * 42.0) * 1.1
            ring = sin(two_pi * 320.0 * t) * exp(-t * 22.0) * 0.35
            attack = min(1.0, t / 0.002)
            sig = tanh((body * 1.2 + snap + ring) * 1.55) * 0.90 * attack
            samples_l.append(sig)
            samples_r.append(sig)

    elif sfx_id == "whoosh_boom":
        lead = float(SFX_PRESET_MAP["whoosh_boom"]["lead_in"])  # 0.22s narastania przed hitem
        tail = 1.15
        n = int(sr * (lead + tail))
        phase = 0.0
        lp_l = 0.0
        lp_r = 0.0
        for i in range(n):
            t = i / sr
            if t < lead:
                # Narastający świst przed uderzeniem
                p = t / lead
                env = (p ** 2.3) * 0.72
                nl = rng.uniform(-1.0, 1.0)
                nr = rng.uniform(-1.0, 1.0)
                alpha = 0.06 + 0.38 * p
                lp_l = lp_l * (1.0 - alpha) + nl * alpha
                lp_r = lp_r * (1.0 - alpha) + nr * alpha
                sweep = sin(two_pi * (90.0 + 380.0 * (p ** 2)) * t) * 0.22 * env
                samples_l.append(tanh((lp_l * 1.8 * env + sweep) * 1.2))
                samples_r.append(tanh((lp_r * 1.8 * env + sweep) * 1.2))
            else:
                th = t - lead
                freq = 35.0 + 115.0 * exp(-th * 15.0)
                phase += two_pi * freq / sr
                sub = sin(phase) * exp(-th * 3.0)
                punch = sin(two_pi * 170.0 * th * exp(-th * 16.0)) * exp(-th * 40.0) * 1.05
                nl = rng.uniform(-1.0, 1.0)
                lp_l = lp_l * 0.80 + nl * 0.20
                crunch = lp_l * exp(-th * 10.0) * 0.95
                attack = min(1.0, th / 0.003)
                sig_l = tanh((sub * 1.2 + punch + crunch) * 1.5) * 0.94 * attack
                sig_r = tanh((sub * 1.2 + punch + crunch * 0.85) * 1.5) * 0.94 * attack
                samples_l.append(sig_l)
                samples_r.append(sig_r)

    elif sfx_id == "laser_pop":
        dur = 0.75
        n = int(sr * dur)
        phase1 = 0.0
        phase2 = 0.0
        phase_sub = 0.0
        for i in range(n):
            t = i / sr
            # Futurystyczny energetyczny błysk (FM shimmer + sub hit)
            f1 = 180.0 + 1400.0 * exp(-t * 16.0)
            f2 = f1 * 1.503
            f_sub = 48.0 + 90.0 * exp(-t * 18.0)
            phase1 += two_pi * f1 / sr
            phase2 += two_pi * f2 / sr
            phase_sub += two_pi * f_sub / sr
            mod = sin(two_pi * 45.0 * t) * 0.8 * exp(-t * 5.0)
            shimmer_l = sin(phase1 + mod) * exp(-t * 6.5) * 0.55
            shimmer_r = sin(phase2 - mod) * exp(-t * 6.5) * 0.55
            sub = sin(phase_sub) * exp(-t * 5.2) * 0.85
            attack = min(1.0, t / 0.003)
            samples_l.append(tanh((sub + shimmer_l) * 1.35) * 0.90 * attack)
            samples_r.append(tanh((sub + shimmer_r) * 1.35) * 0.90 * attack)

    elif sfx_id == "slowmo_drop":
        dur = 1.45
        n = int(sr * dur)
        phase = 0.0
        lp = 0.0
        for i in range(n):
            t = i / sr
            # Głęboki opadający efekt spowolnienia czasu (power-down bass dive)
            freq = 28.0 + 130.0 * exp(-t * 3.8)
            phase += two_pi * freq / sr
            sub = sin(phase) * exp(-t * 1.9)
            overtone = sin(phase * 2.0) * 0.25 * exp(-t * 3.4)
            noise = rng.uniform(-1.0, 1.0)
            alpha = max(0.015, 0.22 * exp(-t * 4.5))
            lp = lp * (1.0 - alpha) + noise * alpha
            air = lp * exp(-t * 2.5) * 0.9
            attack = min(1.0, t / 0.012)
            tail_fade = max(0.0, min(1.0, (dur - t) / 0.2))
            sig = tanh((sub * 1.1 + overtone + air) * 1.35) * 0.88 * attack * tail_fade
            samples_l.append(sig)
            samples_r.append(sig)

    elif sfx_id == "transition_whoosh":
        # Delikatny, kinowy oddech powietrza (~220 ms): gładka obwiednia + przemiatanie pasma + subtelny ciepły sub-puls
        dur = 0.22
        peak_t = float(SFX_PRESET_MAP["transition_whoosh"]["lead_in"])  # 0.08s
        n = int(sr * dur)
        phase_sub = 0.0
        lp_l = 0.0
        lp_r = 0.0
        hp_l = 0.0
        hp_r = 0.0
        for i in range(n):
            t = i / sr
            if t < peak_t:
                # Miękkie narastanie (sinusoidalne)
                p = t / max(0.001, peak_t)
                env = sin(p * math.pi * 0.5) ** 1.6
                sweep = p
            else:
                # Jedwabiste opadanie ogona powietrza
                p = (t - peak_t) / max(0.001, dur - peak_t)
                env = (max(0.0, 1.0 - p) ** 1.85)
                sweep = max(0.0, 1.0 - p)

            # Przemiatanie filtra pasmowego (powietrze 380 Hz -> 2200 Hz -> 420 Hz)
            nl = rng.uniform(-1.0, 1.0)
            nr = rng.uniform(-1.0, 1.0)
            lp_alpha = 0.045 + 0.24 * (sweep ** 1.3)
            hp_alpha = 0.025
            lp_l = lp_l + lp_alpha * (nl - lp_l)
            lp_r = lp_r + lp_alpha * (nr - lp_r)
            hp_l = hp_l + hp_alpha * (lp_l - hp_l)
            hp_r = hp_r + hp_alpha * (lp_r - hp_r)
            air_l = (lp_l - hp_l) * 1.9
            air_r = (lp_r - hp_r) * 1.9

            # Bardzo subtelny, ciepły sub-puls (92 Hz -> 56 Hz) zakotwiczający przejście bez agresywnego huku
            sub_freq = 56.0 + 36.0 * exp(-t * 14.0)
            phase_sub += two_pi * sub_freq / sr
            sub = sin(phase_sub) * 0.20 * exp(-((t - peak_t) ** 2) / 0.0022)

            # Delikatny ruch stereo (L -> R) w trakcie przelotu
            pan = 0.5 + 0.14 * ((t / dur) * 2.0 - 1.0)
            gl = math.sqrt(max(0.1, 1.0 - pan)) * 1.35
            gr = math.sqrt(max(0.1, pan)) * 1.35

            sig_l = tanh((air_l * gl + sub) * env * 1.15) * 0.72
            sig_r = tanh((air_r * gr + sub) * env * 1.15) * 0.72
            samples_l.append(sig_l)
            samples_r.append(sig_r)

    _write_stereo_wav(out_path, samples_l, samples_r, sr=sr)
    return out_path


def generate_transition_whoosh_wav(cache_dir: Path = FX_CACHE_DIR) -> Path | None:
    """Zwraca (lub generuje do cache) plik WAV delikatnego kinowego dźwięku przejścia (~220 ms)."""
    return get_sfx_wav("transition_whoosh", cache_dir=cache_dir)


# ─── Mapowanie współrzędnych (x, y) dla trybów dopasowania blur/crop/pad ─────


def map_point_to_canvas(
    x: float,
    y: float,
    src_w: int,
    src_h: int,
    dst_w: int,
    dst_h: int,
    fit_mode: str,
) -> tuple[float, float]:
    """Przelicza znormalizowany punkt (0..1, 0..1) z kadru źródłowego na kadr docelowy (0..1, 0..1)."""
    if src_w <= 0 or src_h <= 0 or dst_w <= 0 or dst_h <= 0:
        return x, y
    src_ar = src_w / src_h
    dst_ar = dst_w / dst_h
    if abs(src_ar - dst_ar) < 0.01:
        return x, y

    if fit_mode == "smart_follow" and src_ar > dst_ar + 0.02:
        # ActionLock Framing podąża za kotwicą (fx.time, fx.x) w poziomie z clampingiem do krawędzi kadru
        scaled_w = dst_h * src_ar
        win_x = max(0.0, min(scaled_w - dst_w, x * scaled_w - dst_w * 0.5))
        nx = (x * scaled_w - win_x) / dst_w
        return max(0.02, min(0.98, nx)), max(0.02, min(0.98, y))

    if fit_mode in ("crop", "smart_follow"):
        scale = max(dst_w / src_w, dst_h / src_h)
        scaled_w = src_w * scale
        scaled_h = src_h * scale
        off_x = (scaled_w - dst_w) / 2.0
        off_y = (scaled_h - dst_h) / 2.0
        nx = (x * scaled_w - off_x) / dst_w
        ny = (y * scaled_h - off_y) / dst_h
        return max(0.02, min(0.98, nx)), max(0.02, min(0.98, ny))

    # blur lub pad — obraz źródłowy jest wycentrowany z zachowaniem proporcji (decrease)
    scale = min(dst_w / src_w, dst_h / src_h)
    scaled_w = src_w * scale
    scaled_h = src_h * scale
    off_x = (dst_w - scaled_w) / 2.0
    off_y = (dst_h - scaled_h) / 2.0
    nx = (off_x + x * scaled_w) / dst_w
    ny = (off_y + y * scaled_h) / dst_h
    return max(0.02, min(0.98, nx)), max(0.02, min(0.98, ny))


# ─── Logika Micro Slow-Mo i przeliczania timestampów ──────────────────────────


def _slowmo_speed(intensity: float) -> float:
    """Przelicza intensity (0.25..1.5) na mnożnik prędkości slow-mo (0.58..0.28)."""
    return round(max(0.28, min(0.62, 0.65 - 0.25 * intensity)), 3)


def _atempo_chain(speed: float) -> str:
    """Buduje poprawny łańcuch filtrów FFmpeg atempo (każdy etap w zakresie 0.5..2.0)."""
    parts: list[str] = []
    rem = max(0.125, min(4.0, speed))
    while rem < 0.5:
        parts.append("atempo=0.5")
        rem /= 0.5
    while rem > 2.0:
        parts.append("atempo=2.0")
        rem /= 2.0
    parts.append(f"atempo={rem:.4f}")
    return ",".join(parts)


def compute_slowmo_segments(
    clip_duration: float,
    effects: list[ImpactEffect],
) -> tuple[list[tuple[float, float, float]], float]:
    """
    Zwraca listę niepokrywających się segmentów (start, end, speed) pokrywających [0, clip_duration]
    oraz wynikową szacowaną długość klipu po spowolnieniu.
    """
    slowmos = [e for e in effects if e.type == "slowmo_hit"]
    if not slowmos or clip_duration <= 0.2:
        return [(0.0, clip_duration, 1.0)], clip_duration

    slowmos.sort(key=lambda e: e.time)
    windows: list[tuple[float, float, float]] = []
    for e in slowmos:
        s = max(0.0, min(clip_duration - 0.12, e.time))
        e_end = min(clip_duration, s + max(0.15, e.duration or 0.6))
        if e_end <= s + 0.1:
            continue
        spd = _slowmo_speed(e.intensity)
        if windows and s < windows[-1][1]:
            # Unikaj nachodzenia okien slow-mo
            s = windows[-1][1]
            if e_end <= s + 0.1:
                continue
        windows.append((round(s, 3), round(e_end, 3), spd))

    if not windows:
        return [(0.0, clip_duration, 1.0)], clip_duration

    segments: list[tuple[float, float, float]] = []
    cursor = 0.0
    total_out = 0.0
    for ws, we, spd in windows:
        if ws > cursor + 0.02:
            segments.append((cursor, ws, 1.0))
            total_out += ws - cursor
        segments.append((ws, we, spd))
        total_out += (we - ws) / spd
        cursor = we
    if clip_duration > cursor + 0.02:
        segments.append((cursor, clip_duration, 1.0))
        total_out += clip_duration - cursor

    return segments, round(total_out, 3)


def remap_time_through_segments(orig_t: float, segments: list[tuple[float, float, float]]) -> float:
    """Przelicza oryginalny timestamp klipu na timestamp po zastosowaniu segmentów slow-mo."""
    out_t = 0.0
    for s, e, spd in segments:
        if orig_t <= s:
            return round(out_t, 3)
        if orig_t <= e:
            return round(out_t + (orig_t - s) / spd, 3)
        out_t += (e - s) / spd
    return round(out_t, 3)


def estimate_clip_duration_with_effects(clip_duration: float, effects: list[ImpactEffect]) -> float:
    if not effects:
        return clip_duration
    _, out_dur = compute_slowmo_segments(clip_duration, effects)
    return out_dur


# ─── Składanie ścieżki audio SFX dla całego montażu ──────────────────────────


def _read_wav_stereo_48k_float(wav_path: Path) -> list[float] | Any:
    """Wczytuje plik 16-bit PCM WAV (mono/stereo) jako przeplatane próbki stereo float (-1..1)."""
    with wave.open(str(wav_path), "rb") as wf:
        nch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw != 2 or not raw:
        return []
    usable = len(raw) - (len(raw) % 2)
    samples = array.array("h")
    samples.frombytes(raw[:usable])
    if sys.byteorder == "big":
        samples.byteswap()
    inv = 1.0 / 32768.0
    if nch == 2:
        return [s * inv for s in samples]
    if nch == 1:
        out: list[float] = []
        for s in samples:
            v = s * inv
            out.append(v)
            out.append(v)
        return out
    # Inna liczba kanałów -> bierzemy pierwsze 2
    out = []
    for i in range(0, len(samples) - (nch - 1), nch):
        out.append(samples[i] * inv)
        out.append(samples[i + 1] * inv)
    return out


def build_sfx_track(
    sfx_events: list[dict[str, Any]],
    total_duration: float,
    out_wav_path: Path,
    global_sfx_volume: float = 1.0,
) -> Path | None:
    """
    Składa jedną ścieżkę stereo WAV 48 kHz ze wszystkimi zdarzeniami SFX z całej kompilacji
    bezpośrednio w pamięci Pythona (zero procesów FFmpeg — kilkanaście ms!).
    Każdy element sfx_events: {"sfx": str, "time": float, "volume": float}
    """
    if not sfx_events or global_sfx_volume <= 0.001:
        return None

    sr = 48000
    valid_items: list[tuple[Path, float, float]] = []
    for ev in sfx_events:
        sfx_id = str(ev.get("sfx") or "none")
        vol = float(ev.get("volume", 0.85)) * global_sfx_volume
        if sfx_id == "none" or vol <= 0.001:
            continue
        wav_p = get_sfx_wav(sfx_id)
        if not wav_p:
            continue
        lead_in = float(SFX_PRESET_MAP.get(sfx_id, {}).get("lead_in", 0.0))
        start_sec = max(0.0, float(ev.get("time", 0.0)) - lead_in)
        if start_sec < total_duration + 0.25:
            valid_items.append((wav_p, start_sec, min(2.0, vol)))

    if not valid_items:
        return None

    total_frames = max(1, int(round(max(0.2, total_duration) * sr)))
    total_samples = total_frames * 2
    out_wav_path.parent.mkdir(parents=True, exist_ok=True)

    # Szybka ścieżka wektorowa przez numpy (jeśli dostępny), z bezstratnym fallbackiem na stdlib array
    try:
        import numpy as np

        mix_np = np.zeros(total_samples, dtype=np.float32)
        wav_cache_np: dict[Path, Any] = {}
        for wav_p, start_sec, vol in valid_items:
            if wav_p not in wav_cache_np:
                with wave.open(str(wav_p), "rb") as wf:
                    nch = wf.getnchannels()
                    raw = wf.readframes(wf.getnframes())
                arr = np.frombuffer(raw, dtype="<i2").astype(np.float32) * (1.0 / 32768.0)
                if nch == 1:
                    arr = np.repeat(arr, 2)
                elif nch > 2:
                    arr = arr.reshape(-1, nch)[:, :2].reshape(-1)
                wav_cache_np[wav_p] = arr

            clip_arr = wav_cache_np[wav_p]
            start_idx = max(0, int(round(start_sec * sr))) * 2
            if start_idx >= total_samples or clip_arr.size == 0:
                continue
            copy_len = min(clip_arr.size, total_samples - start_idx)
            mix_np[start_idx : start_idx + copy_len] += clip_arr[:copy_len] * vol

        # Transparentny soft-limiter (liniowy do 0.85, miękkie nasycenie do 0.95)
        abs_m = np.abs(mix_np)
        over = abs_m > 0.85
        if np.any(over):
            mix_np[over] = np.sign(mix_np[over]) * (
                0.85 + 0.10 * np.tanh((abs_m[over] - 0.85) / 0.10)
            )
        pcm_bytes = np.clip(mix_np * 32767.0, -32768.0, 32767.0).astype("<i2").tobytes()
    except Exception:
        mix_buf = array.array("f", [0.0]) * total_samples
        wav_cache_py: dict[Path, list[float]] = {}
        active_lo = total_samples
        active_hi = 0

        for wav_p, start_sec, vol in valid_items:
            if wav_p not in wav_cache_py:
                wav_cache_py[wav_p] = _read_wav_stereo_48k_float(wav_p)
            clip_s = wav_cache_py[wav_p]
            start_idx = max(0, int(round(start_sec * sr))) * 2
            if start_idx >= total_samples or not clip_s:
                continue
            end_idx = min(total_samples, start_idx + len(clip_s))
            for i in range(end_idx - start_idx):
                mix_buf[start_idx + i] += clip_s[i] * vol
            if start_idx < active_lo:
                active_lo = start_idx
            if end_idx > active_hi:
                active_hi = end_idx

        out_i16 = array.array("h", [0]) * total_samples
        tanh = math.tanh
        if active_lo < active_hi:
            for i in range(active_lo, active_hi):
                v = mix_buf[i]
                if v > 0.85:
                    v = 0.85 + 0.10 * tanh((v - 0.85) / 0.10)
                elif v < -0.85:
                    v = -0.85 - 0.10 * tanh((-v - 0.85) / 0.10)
                iv = int(v * 32767.0)
                if iv > 32767:
                    iv = 32767
                elif iv < -32768:
                    iv = -32768
                out_i16[i] = iv
        if sys.byteorder == "big":
            out_i16.byteswap()
        pcm_bytes = out_i16.tobytes()

    tmp = out_wav_path.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_bytes)
    tmp.replace(out_wav_path)
    return out_wav_path


# ─── Renderowanie pojedynczego klipu z efektami Impact FX ────────────────────


def _even(n: int) -> int:
    val = max(16, int(n))
    return val if val % 2 == 0 else val - 1


@lru_cache(maxsize=4)
def _detect_filter_script_flag(ffmpeg_bin: str) -> str | None:
    """Wykrywa (i cachuje) flagę ładowania filter_complex z pliku: `-/filter_complex` (FFmpeg 7+/9.1) lub `-filter_complex_script`."""
    try:
        with tempfile.TemporaryDirectory(prefix="ff_fgflag_") as td:
            script_p = Path(td) / "test.fg"
            script_p.write_text("[0:v]scale=64:64[vout]\n", encoding="utf-8")
            for flag in ("-/filter_complex", "-filter_complex_script"):
                res = subprocess.run(
                    [
                        ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
                        "-f", "lavfi", "-i", "color=c=black:s=64x64:d=0.04",
                        flag, str(script_p),
                        "-map", "[vout]", "-frames:v", "1", "-f", "null", "-",
                    ],
                    capture_output=True,
                    timeout=4,
                    creationflags=SUBPROCESS_FLAGS,
                )
                if res.returncode == 0:
                    return flag
    except Exception:
        pass
    return None


def _norm_clip_filter(
    width: int,
    height: int,
    fps: int,
    fit_mode: str,
    out_label: str = "vnorm",
    src_w: int = 0,
    src_h: int = 0,
    framing_info: dict[str, Any] | None = None,
) -> str:
    # Smart-passthrough: gdy proporcje klipu pasują do celu, pomijamy kosztowne blur/pad/crop/pan
    if src_w > 0 and src_h > 0 and height > 0:
        src_ar = src_w / src_h
        dst_ar = width / height
        if abs(src_ar - dst_ar) < 0.015:
            if src_w == width and src_h == height:
                return f"[0:v]fps={fps},format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[{out_label}]"
            return (
                f"[0:v]scale={width}:{height},"
                f"fps={fps},format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[{out_label}]"
            )

    if fit_mode == "smart_follow" and framing_info and framing_info.get("needs_pan"):
        sw = int(framing_info["scaled_w"])
        sh = int(framing_info["scaled_h"])
        cx_expr = str(framing_info["crop_x_expr"])
        return (
            f"[0:v]setpts=PTS-STARTPTS,scale={sw}:{sh}:flags=lanczos,"
            f"crop={width}:{height}:x='{cx_expr}':y=0,"
            f"setsar=1,fps={fps},format=yuv420p,settb=AVTB,setpts=PTS-STARTPTS[{out_label}]"
        )

    if fit_mode in ("crop", "smart_follow"):
        return (
            f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps},format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[{out_label}]"
        )
    if fit_mode == "pad":
        return (
            f"[0:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"fps={fps},format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[{out_label}]"
        )
    bw = _even(max(64, width // 4))
    bh = _even(max(64, height // 4))
    return (
        f"[0:v]fps={fps},format=yuv420p,setsar=1,split=2[bg0][fg0];"
        f"[bg0]scale={bw}:{bh}:force_original_aspect_ratio=increase,"
        f"crop={bw}:{bh},gblur=sigma=6,scale={width}:{height}:flags=bilinear[bgb0];"
        f"[fg0]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs0];"
        f"[bgb0][fgs0]overlay=(W-w)/2:(H-h)/2,format=yuv420p,setsar=1,settb=AVTB,setpts=PTS-STARTPTS[{out_label}]"
    )


def render_clip_with_effects(
    input_path: Path,
    output_path: Path,
    effects: list[ImpactEffect],
    width: int,
    height: int,
    fps: int,
    fit_mode: str = "blur",
    include_audio: bool = True,
    mix_sfx_inline: bool = False,
    sfx_volume: float = 1.0,
    fast_preview: bool = False,
) -> dict[str, Any]:
    """
    Renderuje pojedynczy klip z nałożonymi efektami punktowymi (Impact FX).
    Zwraca metadane nowego pliku oraz przeliczone zdarzenia SFX:
      {
        "path": Path,
        "duration": float,
        "has_audio": bool,
        "remapped_sfx": [{"sfx": str, "time": float, "volume": float}, ...]
      }
    """
    ffmpeg_path, _ = find_ffmpeg_binaries()
    meta = probe_video(input_path)
    src_dur = max(0.1, float(meta["duration"]))
    src_w = int(meta["width"])
    src_h = int(meta["height"])
    src_has_audio = bool(meta["has_audio"])

    norm_effects = parse_effects_list(effects, clip_duration=src_dur)
    segments, est_dur = compute_slowmo_segments(src_dur, norm_effects)
    has_slowmo = any(abs(spd - 1.0) > 0.01 for _, _, spd in segments)

    # Przelicz czasy i współrzędne wszystkich efektów na docelowy kadr i oś czasu (po slow-mo)
    mapped_effects: list[dict[str, Any]] = []
    remapped_sfx: list[dict[str, Any]] = []

    for fx in norm_effects:
        t_new = remap_time_through_segments(fx.time, segments)
        cx, cy = map_point_to_canvas(fx.x, fx.y, src_w, src_h, width, height, fit_mode)
        dur = float(fx.duration or EFFECT_PRESET_MAP[fx.type]["default_duration"])
        mapped_effects.append({
            "fx": fx,
            "t": t_new,
            "dur": dur,
            "cx": cx,
            "cy": cy,
            "intensity": fx.intensity,
            "color": fx.color or EFFECT_PRESET_MAP[fx.type]["default_color"],
        })
        if fx.sfx and fx.sfx != "none" and fx.sfx_volume > 0.001:
            remapped_sfx.append({
                "sfx": fx.sfx,
                "time": t_new,
                "volume": fx.sfx_volume,
            })

    # Zbuduj listy wejść FFmpeg (input 0 = wideo źródłowe, potem overlaye PNG/sekwencje, ew. SFX)
    cmd = [ffmpeg_path, "-y", "-hide_banner", "-loglevel", "warning", "-i", str(input_path)]
    fg_lines: list[str] = []

    # 1. Normalizacja obrazu (ze smart-passthrough lub ActionLock Framing smart_follow)
    framing_info: dict[str, Any] | None = None
    if fit_mode == "smart_follow":
        try:
            anchors = [(fx.time, fx.x) for fx in norm_effects] if norm_effects else None
            framing_info = analyze_smart_framing(
                video_path=input_path,
                src_w=src_w,
                src_h=src_h,
                dst_w=width,
                dst_h=height,
                anchor_points=anchors,
                use_cache=True,
            )
        except Exception:
            framing_info = None

    fg_lines.append(
        _norm_clip_filter(
            width,
            height,
            fps,
            fit_mode,
            out_label="vbase",
            src_w=src_w,
            src_h=src_h,
            framing_info=framing_info,
        )
    )
    cur_v = "vbase"
    cur_a: str | None = None

    if include_audio:
        if src_has_audio:
            fg_lines.append(
                f"[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"atrim=0:{src_dur:.3f},asetpts=PTS-STARTPTS[abase]"
            )
        else:
            fg_lines.append(
                f"anullsrc=channel_layout=stereo:sample_rate=48000,"
                f"atrim=0:{src_dur:.3f},asetpts=PTS-STARTPTS[abase]"
            )
        cur_a = "abase"

    # 2. Micro Slow-Mo / Hitstop (zmiana tempa w wybranych oknach + kinowy akcent)
    if has_slowmo and len(segments) > 1:
        n_seg = len(segments)
        v_splits = "".join(f"[vs{k}]" for k in range(n_seg))
        fg_lines.append(f"[{cur_v}]split={n_seg}{v_splits}")

        a_splits_ready = False
        if cur_a is not None:
            a_splits = "".join(f"[as{k}]" for k in range(n_seg))
            fg_lines.append(f"[{cur_a}]asplit={n_seg}{a_splits}")
            a_splits_ready = True

        concat_v_inputs: list[str] = []
        concat_a_inputs: list[str] = []

        for k, (seg_s, seg_e, spd) in enumerate(segments):
            if abs(spd - 1.0) > 0.01:
                # Segment spowolniony + delikatny kinowy kontrast i nasycenie podczas slow-mo
                fg_lines.append(
                    f"[vs{k}]trim=start={seg_s:.3f}:end={seg_e:.3f},setpts=(PTS-STARTPTS)/{spd:.4f},"
                    f"fps={fps},eq=contrast=1.08:saturation=1.14,settb=AVTB[vso{k}]"
                )
                if a_splits_ready:
                    fg_lines.append(
                        f"[as{k}]atrim=start={seg_s:.3f}:end={seg_e:.3f},asetpts=PTS-STARTPTS,"
                        f"{_atempo_chain(spd)},asetpts=PTS-STARTPTS[aso{k}]"
                    )
            else:
                fg_lines.append(
                    f"[vs{k}]trim=start={seg_s:.3f}:end={seg_e:.3f},setpts=PTS-STARTPTS,"
                    f"fps={fps},settb=AVTB[vso{k}]"
                )
                if a_splits_ready:
                    fg_lines.append(
                        f"[as{k}]atrim=start={seg_s:.3f}:end={seg_e:.3f},asetpts=PTS-STARTPTS[aso{k}]"
                    )
            concat_v_inputs.append(f"[vso{k}]")
            if a_splits_ready:
                concat_a_inputs.append(f"[aso{k}]")

        fg_lines.append(
            f"{''.join(concat_v_inputs)}concat=n={n_seg}:v=1:a=0,fps={fps},settb=AVTB,setpts=PTS-STARTPTS[vslow]"
        )
        cur_v = "vslow"
        if a_splits_ready:
            fg_lines.append(
                f"{''.join(concat_a_inputs)}concat=n={n_seg}:v=0:a=1,asetpts=PTS-STARTPTS[aslow]"
            )
            cur_a = "aslow"

    # 3. Punch Zoom + Camera Shake (jedna złączona ekspresja dla wszystkich punch/combo na klipie)
    punch_items = [m for m in mapped_effects if m["fx"].type in ("punch_shake", "super_impact")]
    if punch_items:
        zoom_terms: list[str] = []
        shx_terms: list[str] = []
        shy_terms: list[str] = []
        # Wybierz punkt ogniskowania (dla wielu efektów użyj aktywnego okna)
        fx_expr_terms: list[str] = []
        fy_expr_terms: list[str] = []
        active_any_terms: list[str] = []

        for m in punch_items:
            t0 = m["t"]
            d = m["dur"]
            t1 = round(t0 + d, 3)
            inten = m["intensity"]
            amp = round(min(0.26, 0.13 * inten), 4)
            shake_px = round(min(width, height) * 0.016 * inten, 2)
            # Szybki atak w 0.04s + gładkie wykładnicze wygaszanie
            decay = round(5.5 / max(0.2, d), 3)
            env = f"between(t,{t0:.3f},{t1:.3f})*exp(-{decay}*(t-{t0:.3f}))"
            zoom_terms.append(f"{amp}*{env}")
            shx_terms.append(f"{shake_px}*{env}*sin(52*(t-{t0:.3f}))")
            shy_terms.append(f"{shake_px}*{env}*cos(67*(t-{t0:.3f}))")
            fx_expr_terms.append(f"between(t,{t0:.3f},{t1:.3f})*{m['cx']:.4f}")
            fy_expr_terms.append(f"between(t,{t0:.3f},{t1:.3f})*{m['cy']:.4f}")
            active_any_terms.append(f"between(t,{t0:.3f},{t1:.3f})")

        z_sum = "+".join(zoom_terms)
        shx_sum = "+".join(shx_terms)
        shy_sum = "+".join(shy_terms)
        active_sum = "+".join(active_any_terms)
        cx_expr = f"if(gt({active_sum},0),min(1,({ '+'.join(fx_expr_terms) })/max(1,{active_sum})),0.5)"
        cy_expr = f"if(gt({active_sum},0),min(1,({ '+'.join(fy_expr_terms) })/max(1,{active_sum})),0.5)"

        w_expr = f"max({width},trunc({width}*(1+min(0.32,{z_sum}))/2)*2)"
        h_expr = f"max({height},trunc({height}*(1+min(0.32,{z_sum}))/2)*2)"
        x_expr = f"max(0,min(iw-ow,(iw-ow)*({cx_expr})+({shx_sum})))"
        y_expr = f"max(0,min(ih-oh,(ih-oh)*({cy_expr})+({shy_sum})))"

        fg_lines.append(
            f"[{cur_v}]scale=w='{w_expr}':h='{h_expr}':eval=frame:flags=bilinear,"
            f"crop={width}:{height}:'{x_expr}':'{y_expr}',setsar=1[vpunch]"
        )
        cur_v = "vpunch"

    # 4. RGB Split / Chromatic Aberration (natywny chromashift w YUV420p — bez konwersji całego klipu do RGBA!)
    rgb_items = [m for m in mapped_effects if m["fx"].type in ("rgb_glitch", "shockwave", "super_impact")]
    if rgb_items:
        rgb_chain: list[str] = []
        for m in rgb_items:
            t0 = m["t"]
            d = m["dur"]
            inten = m["intensity"]
            fx_t = m["fx"].type
            scale_px = max(4, int(round(width * 0.011 * inten)))

            if fx_t == "rgb_glitch":
                # 3 agresywne pulsy glitchowe z naprzemiennym przesunięciem chrominancji Cb/Cr
                s1 = min(40, int(scale_px * 1.45))
                s2 = min(32, int(scale_px * 0.95))
                s3 = max(3, int(scale_px * 0.45))
                v1 = max(2, s1 // 3)
                v2 = max(2, s2 // 3)
                t_a = round(t0 + min(0.09, d * 0.28), 3)
                t_b = round(t0 + min(0.19, d * 0.60), 3)
                t_c = round(t0 + min(0.30, d * 0.92), 3)
                rgb_chain.append(
                    f"chromashift=crh={s1}:cbh=-{s1}:crv={v1}:cbv=-{v1}:edge=smear:enable='between(t,{t0:.3f},{t_a:.3f})'"
                )
                rgb_chain.append(
                    f"chromashift=crh=-{s2}:cbh={s2}:crv=-{v2}:cbv={v2}:edge=smear:enable='between(t,{t_a:.3f},{t_b:.3f})'"
                )
                rgb_chain.append(
                    f"chromashift=crh={s3}:cbh=-{s3}:edge=smear:enable='between(t,{t_b:.3f},{t_c:.3f})'"
                )
            else:
                # 2 gładkie pulsy shockwave/impact chromatic split
                s1 = min(34, int(scale_px * (1.15 if fx_t == "super_impact" else 1.0)))
                s2 = max(3, int(s1 * 0.48))
                t_a = round(t0 + min(0.10, d * 0.28), 3)
                t_b = round(t0 + min(0.22, d * 0.62), 3)
                rgb_chain.append(
                    f"chromashift=crh={s1}:cbh=-{s1}:edge=smear:enable='between(t,{t0:.3f},{t_a:.3f})'"
                )
                rgb_chain.append(
                    f"chromashift=crh={s2}:cbh=-{s2}:edge=smear:enable='between(t,{t_a:.3f},{t_b:.3f})'"
                )

        if rgb_chain:
            fg_lines.append(f"[{cur_v}]{','.join(rgb_chain)}[vrgb]")
            cur_v = "vrgb"

    # 5. Krótki błysk ekspozycji i nasycenia (Exposure Flash Pop) dla flare / combo / shockwave / glitch
    flash_items = [
        m for m in mapped_effects
        if m["fx"].type in ("lens_flare", "super_impact", "shockwave", "rgb_glitch")
    ]
    if flash_items:
        br_terms: list[str] = []
        sat_terms: list[str] = []
        con_terms: list[str] = []
        for m in flash_items:
            t0 = m["t"]
            d = min(0.45, m["dur"])
            t1 = round(t0 + d, 3)
            inten = m["intensity"]
            fx_t = m["fx"].type
            decay = round(6.5 / max(0.18, d), 3)
            env = f"between(t,{t0:.3f},{t1:.3f})*exp(-{decay}*(t-{t0:.3f}))"
            if fx_t in ("lens_flare", "super_impact"):
                br_amp = round(min(0.32, 0.18 * inten), 3)
                sat_amp = round(min(0.45, 0.26 * inten), 3)
                con_amp = round(min(0.25, 0.14 * inten), 3)
            elif fx_t == "shockwave":
                br_amp = round(min(0.20, 0.11 * inten), 3)
                sat_amp = round(min(0.35, 0.20 * inten), 3)
                con_amp = round(min(0.20, 0.12 * inten), 3)
            else:  # rgb_glitch
                br_amp = round(min(0.14, 0.08 * inten), 3)
                sat_amp = round(min(0.55, 0.35 * inten), 3)
                con_amp = round(min(0.32, 0.22 * inten), 3)
            br_terms.append(f"{br_amp}*{env}")
            sat_terms.append(f"{sat_amp}*{env}")
            con_terms.append(f"{con_amp}*{env}")

        fg_lines.append(
            f"[{cur_v}]eq="
            f"brightness='min(0.42,{'+'.join(br_terms)})':"
            f"contrast='1+min(0.45,{'+'.join(con_terms)})':"
            f"saturation='1+min(0.75,{'+'.join(sat_terms)})':"
            f"eval=frame[veq]"
        )
        cur_v = "veq"

    # 6. Proceduralne overlaye RGBA (Lens Flare + Shockwave Ring) w punktach (cx, cy)
    next_input_idx = 1
    ov_counter = 0

    for m in mapped_effects:
        fx_t = m["fx"].type
        t0 = m["t"]
        d = m["dur"]
        t1 = round(t0 + d, 3)
        inten = m["intensity"]
        color = m["color"]
        px = int(round(m["cx"] * width))
        py = int(round(m["cy"] * height))

        # 6a. Shockwave expanding energy ring (shockwave lub super_impact)
        if fx_t in ("shockwave", "super_impact"):
            seq_dir = get_shockwave_sequence(color)
            num_frames = 16
            sw_dur = max(0.22, min(0.85, d))
            seq_fps = max(8.0, num_frames / sw_dur)
            cmd.extend([
                "-framerate", f"{seq_fps:.3f}",
                "-i", str(seq_dir / "ring_%02d.png"),
            ])
            ring_size = _even(int(min(width, height) * (0.72 + 0.42 * inten)))
            alpha_mul = round(min(1.0, 0.72 + 0.28 * inten), 3)
            in_i = next_input_idx
            next_input_idx += 1
            ov_counter += 1
            ov_lbl = f"sw{ov_counter}"
            next_v = f"vov{ov_counter}"

            fg_lines.append(
                f"[{in_i}:v]format=rgba,scale={ring_size}:{ring_size}:flags=bilinear,"
                f"colorchannelmixer=aa={alpha_mul},fps={fps},settb=AVTB,"
                f"setpts=PTS-STARTPTS+{t0:.3f}/TB[{ov_lbl}]"
            )
            fg_lines.append(
                f"[{cur_v}][{ov_lbl}]overlay=x={px - ring_size // 2}:y={py - ring_size // 2}:"
                f"eof_action=pass:shortest=0:enable='between(t,{t0:.3f},{t0 + sw_dur + 0.05:.3f})'[{next_v}]"
            )
            cur_v = next_v

        # 6b. Anamorphic Lens Flare & Starburst (lens_flare lub super_impact)
        if fx_t in ("lens_flare", "super_impact"):
            flare_png = get_lens_flare_png(color)
            fl_dur = max(0.20, min(1.2, d))
            fade_in = round(min(0.05, fl_dur * 0.14), 3)
            fade_out_st = round(fade_in + 0.02, 3)
            fade_out_d = round(max(0.08, fl_dur - fade_out_st), 3)

            cmd.extend([
                "-loop", "1",
                "-framerate", str(fps),
                "-t", f"{fl_dur:.3f}",
                "-i", str(flare_png),
            ])
            # Szeroki anamorphic lens flare (proporcja 384:240 = 1.6)
            fl_w = _even(int(max(width * 0.58, min(width, height) * (0.85 + 0.50 * inten))))
            fl_h = _even(int(fl_w * 240 / 384))
            alpha_mul = round(min(1.0, 0.72 + 0.28 * inten), 3)

            in_i = next_input_idx
            next_input_idx += 1
            ov_counter += 1
            ov_lbl = f"fl{ov_counter}"
            next_v = f"vov{ov_counter}"

            fg_lines.append(
                f"[{in_i}:v]format=rgba,scale={fl_w}:{fl_h}:flags=bilinear,"
                f"colorchannelmixer=aa={alpha_mul},"
                f"fade=t=in:st=0:d={fade_in:.3f}:alpha=1,"
                f"fade=t=out:st={fade_out_st:.3f}:d={fade_out_d:.3f}:alpha=1,"
                f"settb=AVTB,setpts=PTS-STARTPTS+{t0:.3f}/TB[{ov_lbl}]"
            )
            fg_lines.append(
                f"[{cur_v}][{ov_lbl}]overlay=x={px - fl_w // 2}:y={py - fl_h // 2}:"
                f"eof_action=pass:shortest=0:enable='between(t,{t0:.3f},{t1 + 0.05:.3f})'[{next_v}]"
            )
            cur_v = next_v

    # 7. Opcjonalne wmiksowanie SFX inline (dla szybkiego podglądu 1 klipu w modalu UI!)
    temp_sfx_dir: Path | None = None
    try:
        if mix_sfx_inline and remapped_sfx and sfx_volume > 0.001:
            temp_sfx_dir = Path(tempfile.mkdtemp(prefix="clip_fx_sfx_"))
            sfx_wav = build_sfx_track(
                remapped_sfx,
                total_duration=est_dur,
                out_wav_path=temp_sfx_dir / "clip_sfx.wav",
                global_sfx_volume=sfx_volume,
            )
            if sfx_wav and sfx_wav.is_file():
                sfx_in = next_input_idx
                next_input_idx += 1
                cmd.extend(["-i", str(sfx_wav)])
                if cur_a is not None:
                    fg_lines.append(
                        f"[{cur_a}][{sfx_in}:a]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
                        f"alimiter=limit=0.95[afinal]"
                    )
                    cur_a = "afinal"
                else:
                    fg_lines.append(f"[{sfx_in}:a]alimiter=limit=0.95[afinal]")
                    cur_a = "afinal"

        # Upewnij się że końcowy format to yuv420p
        fg_lines.append(f"[{cur_v}]format=yuv420p,setsar=1,settb=AVTB[vout]")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        fg_str = ";\n".join(fg_lines)
        script_flag = _detect_filter_script_flag(ffmpeg_path) if len(fg_str) > 6000 else None
        if script_flag:
            if temp_sfx_dir is None:
                temp_sfx_dir = Path(tempfile.mkdtemp(prefix="clip_fx_fg_"))
            fg_file = temp_sfx_dir / "fx_filtergraph.txt"
            fg_file.write_text(fg_str + "\n", encoding="utf-8")
            cmd.extend([script_flag, str(fg_file), "-map", "[vout]"])
        else:
            cmd.extend(["-filter_complex", fg_str, "-map", "[vout]"])

        if cur_a is not None:
            if fast_preview:
                cmd.extend(["-map", f"[{cur_a}]", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"])
            else:
                cmd.extend(["-map", f"[{cur_a}]", "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2"])
        else:
            cmd.append("-an")

        enc_quality = "preview" if fast_preview else "intermediate"
        extra_out = ["-movflags", "+faststart"] if fast_preview else []
        hw_info = detect_hw_encoder(ffmpeg_path)
        proc = None

        if hw_info.get("is_hw"):
            hw_cmd = [
                *cmd,
                *build_h264_encode_args(quality=enc_quality, use_hw=True, ffmpeg_bin=ffmpeg_path),
                *extra_out,
                str(output_path),
            ]
            proc = subprocess.run(
                hw_cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=300,
                creationflags=SUBPROCESS_FLAGS,
            )
            if proc.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
                proc = None

        if proc is None:
            cpu_cmd = [
                *cmd,
                *build_h264_encode_args(quality=enc_quality, use_hw=False, ffmpeg_bin=ffmpeg_path),
                *extra_out,
                str(output_path),
            ]
            proc = subprocess.run(
                cpu_cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=300,
                creationflags=SUBPROCESS_FLAGS,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"Błąd renderowania efektów na klipie {input_path.name}:\n{proc.stderr[-600:]}")
    finally:
        if temp_sfx_dir is not None:
            shutil.rmtree(temp_sfx_dir, ignore_errors=True)

    probed = probe_video(output_path)
    return {
        "path": output_path,
        "duration": float(probed["duration"]) or est_dur,
        "width": int(probed["width"]) or width,
        "height": int(probed["height"]) or height,
        "has_audio": bool(probed["has_audio"]),
        "remapped_sfx": remapped_sfx,
    }
