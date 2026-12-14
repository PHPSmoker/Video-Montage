"""Silnik analizy rytmu i energii muzyki (RhythmDNA) dla Video Montage Studio.

100% lokalny, deterministyczny DSP w czystym NumPy + FFmpeg (0 MB wag sieci, bez librosa/torch):
- 1 przelot FFmpeg -> mono 22050 Hz PCM -> 3-pasmowy Spectral Flux (Sub/Bass, Mid/Vocal, High/Transient).
- Stabilne BPM (70..175 BPM), siatka bitów `beats`, mocne akcenty `strong_beats`.
- Precyzyjne punkty dropów `drops` (z naturalnym `suggested_music_start` 1–2 takty przed kulminacją).
- Strefy obecności wokalu `vocal_ranges`.
- Dyskowy content-hash cache w `workspace/dsp_cache/`.
- Helper `compute_beat_synced_durations()` przycinający wyłącznie końcówki klipów (0..max_trim_sec) do najbliższych bitów.
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from ffmpeg_utils import BASE_DIR, SUBPROCESS_FLAGS, find_ffmpeg_binaries

DSP_CACHE_DIR = BASE_DIR / "workspace" / "dsp_cache"
DSP_CACHE_DIR.mkdir(parents=True, exist_ok=True)
RHYTHM_CACHE_VERSION = "v1"

SAMPLE_RATE = 22050
N_FFT = 1024
HOP_LENGTH = 256
FRAME_DT = HOP_LENGTH / SAMPLE_RATE  # ~0.01161 s (~11.6 ms)


def _format_timestamp(seconds: float) -> str:
    sec = max(0.0, float(seconds))
    total_int = int(sec)
    tenths = int(round((sec - total_int) * 10))
    if tenths == 10:
        total_int += 1
        tenths = 0
    mins, secs = divmod(total_int, 60)
    return f"{mins:02d}:{secs:02d}.{tenths}"


def _content_hash(path: Path) -> str:
    """Błyskawiczny content-hash pliku: sha1(size + pierwsze 64KB + ostatnie 64KB)."""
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


def _decode_mono_pcm(audio_path: Path, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Dekoduje dowolny plik audio/wideo do mono float32 [-1, 1] jednym przelotem FFmpeg."""
    ffmpeg_path, _ = find_ffmpeg_binaries()
    cmd = [
        ffmpeg_path,
        "-v", "error",
        "-i", str(audio_path),
        "-vn", "-sn", "-dn",
        "-ac", "1",
        "-ar", str(sample_rate),
        "-f", "s16le",
        "-acodec", "pcm_s16le",
        "pipe:1",
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        creationflags=SUBPROCESS_FLAGS,
        timeout=90,
    )
    if proc.returncode != 0 or len(proc.stdout) < 4:
        err = (proc.stderr or b"").decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Nie udało się zdekodować audio ({audio_path.name}): {err}")

    usable = len(proc.stdout) - (len(proc.stdout) % 2)
    return np.frombuffer(proc.stdout[:usable], dtype=np.int16).astype(np.float32) / 32768.0


def _compute_3band_features(samples: np.ndarray) -> dict[str, np.ndarray]:
    """
    Liczy w blokach STFT (okno Hanna 1024, hop 256) oraz 3-pasmowy Spectral Flux i energię:
      - sub_bass   : 30..160 Hz
      - mid_vocal  : 250..3000 Hz
      - high_trans : 4000..10000 Hz
    """
    n_samples = len(samples)
    if n_samples < N_FFT:
        padded = np.zeros(N_FFT, dtype=np.float32)
        padded[:n_samples] = samples
        samples = padded
        n_samples = N_FFT

    n_frames = 1 + (n_samples - N_FFT) // HOP_LENGTH
    window = np.hanning(N_FFT).astype(np.float32)
    freqs = np.fft.rfftfreq(N_FFT, d=1.0 / SAMPLE_RATE)

    bass_mask = (freqs >= 30.0) & (freqs <= 160.0)
    mid_mask = (freqs >= 250.0) & (freqs <= 3000.0)
    high_mask = (freqs >= 4000.0) & (freqs <= 10000.0)

    flux_bass = np.zeros(n_frames, dtype=np.float32)
    flux_mid = np.zeros(n_frames, dtype=np.float32)
    flux_high = np.zeros(n_frames, dtype=np.float32)

    energy_bass = np.zeros(n_frames, dtype=np.float32)
    energy_mid = np.zeros(n_frames, dtype=np.float32)
    energy_total = np.zeros(n_frames, dtype=np.float32)

    # Przetwarzanie blokami (4096 ramek ≈ 47s) trzyma szczytowy RAM poniżej ~25 MB nawet przy długich miksach
    block_frames = 4096
    prev_log_spec: np.ndarray | None = None

    for start_f in range(0, n_frames, block_frames):
        end_f = min(n_frames, start_f + block_frames)
        cnt = end_f - start_f
        s0 = start_f * HOP_LENGTH
        s1 = (end_f - 1) * HOP_LENGTH + N_FFT
        chunk = samples[s0:s1]

        # Macierz okien bez kopiowania (widok stride_tricks)
        strides = (chunk.strides[0] * HOP_LENGTH, chunk.strides[0])
        frames_view = np.lib.stride_tricks.as_strided(chunk, shape=(cnt, N_FFT), strides=strides)
        mag = np.abs(np.fft.rfft(frames_view * window, axis=1)).astype(np.float32)

        # Logarytmiczna kompresja stabilizuje dynamikę ciche intro vs głośny drop
        log_mag = np.log1p(10.0 * mag)

        if prev_log_spec is None:
            diff = np.zeros_like(log_mag)
            if cnt > 1:
                diff[1:] = np.maximum(0.0, log_mag[1:] - log_mag[:-1])
        else:
            diff = np.empty_like(log_mag)
            diff[0] = np.maximum(0.0, log_mag[0] - prev_log_spec)
            if cnt > 1:
                diff[1:] = np.maximum(0.0, log_mag[1:] - log_mag[:-1])

        prev_log_spec = log_mag[-1].copy()

        flux_bass[start_f:end_f] = np.mean(diff[:, bass_mask], axis=1)
        flux_mid[start_f:end_f] = np.mean(diff[:, mid_mask], axis=1)
        flux_high[start_f:end_f] = np.mean(diff[:, high_mask], axis=1)

        energy_bass[start_f:end_f] = np.mean(mag[:, bass_mask], axis=1)
        energy_mid[start_f:end_f] = np.mean(mag[:, mid_mask], axis=1)
        energy_total[start_f:end_f] = np.mean(mag, axis=1)

    return {
        "flux_bass": flux_bass,
        "flux_mid": flux_mid,
        "flux_high": flux_high,
        "energy_bass": energy_bass,
        "energy_mid": energy_mid,
        "energy_total": energy_total,
    }


def _moving_average(x: np.ndarray, win: int) -> np.ndarray:
    if win <= 1 or len(x) == 0:
        return x.copy()
    kernel = np.ones(win, dtype=np.float32) / float(win)
    return np.convolve(x, kernel, mode="same").astype(np.float32)


def _norm_positive(x: np.ndarray, pct: float = 98.0) -> np.ndarray:
    if len(x) == 0:
        return x
    ref = float(np.percentile(x, pct))
    if ref <= 1e-7:
        max_v = float(np.max(x))
        if max_v <= 1e-7:
            return np.zeros_like(x)
        ref = max_v
    return np.clip(x / ref, 0.0, 2.0).astype(np.float32)


def _estimate_bpm_and_beats(
    onset: np.ndarray,
    bass_onset: np.ndarray,
    duration: float,
) -> tuple[float, list[float], list[float]]:
    """
    Wyznacza stabilne BPM (70..175) przez autokorelację FFT krzywej onsetów,
    następnie buduje zakotwiczoną fazowo siatkę bitów i wyróżnia mocne bity (`strong_beats`).
    """
    n = len(onset)
    if n < 32 or duration < 1.5 or float(np.max(onset)) < 1e-6:
        bpm = 120.0
        period = 0.5
        beats = [round(t, 3) for t in np.arange(0.0, duration, period).tolist()]
        strong = beats[::2]
        return bpm, beats, strong

    # Wygładzenie ~35ms + usunięcie lokalnego tła (~250ms) dla ostrych szpilek rytmu
    smooth_on = _moving_average(onset, 3)
    local_bg = _moving_average(smooth_on, max(5, int(round(0.25 / FRAME_DT))))
    odf = np.maximum(0.0, smooth_on - 0.85 * local_bg)

    if float(np.max(odf)) < 1e-6:
        odf = smooth_on

    # Autokorelacja przez FFT: O(N log N)
    n_fft = 1 << int(math.ceil(math.log2(max(2, n * 2))))
    spec = np.fft.rfft(odf - float(np.mean(odf)), n=n_fft)
    ac = np.fft.irfft(spec * np.conj(spec), n=n_fft)[:n].astype(np.float64)
    if ac[0] > 1e-9:
        ac /= ac[0]

    lag_min = max(4, int(round((60.0 / 175.0) / FRAME_DT)))
    lag_max = min(n - 2, int(round((60.0 / 70.0) / FRAME_DT)))
    if lag_max <= lag_min:
        bpm = 120.0
    else:
        lags = np.arange(lag_min, lag_max + 1, dtype=np.float64)
        bpms = 60.0 / (lags * FRAME_DT)
        # Delikatny prior log-normalny preferujący typowe tempo muzyczne (~120 BPM) + wsparcie harmoniczne 2x
        prior = np.exp(-0.5 * ((np.log2(bpms / 122.0)) / 0.55) ** 2)
        scores = np.maximum(0.0, ac[lag_min : lag_max + 1]) * prior

        # Dodaj bonus za zgodność podwójnego okresu (2*lag), co eliminuje fałszywe podziały
        for idx, lag_i in enumerate(range(lag_min, lag_max + 1)):
            dbl = lag_i * 2
            if dbl < n:
                scores[idx] += 0.35 * max(0.0, float(ac[dbl])) * prior[idx]

        best_idx = int(np.argmax(scores))
        best_lag = float(lag_min + best_idx)

        # Interpolacja paraboliczna wokół maksimum dla dokładności ~0.1 BPM
        if 0 < best_idx < len(scores) - 1:
            y0, y1, y2 = scores[best_idx - 1], scores[best_idx], scores[best_idx + 1]
            denom = (y0 - 2.0 * y1 + y2)
            if abs(denom) > 1e-12:
                delta = 0.5 * (y0 - y2) / denom
                if -0.6 <= delta <= 0.6:
                    best_lag += delta

        bpm = float(np.clip(60.0 / (best_lag * FRAME_DT), 70.0, 175.0))
        bpm = round(bpm, 1)

    period_frames = (60.0 / bpm) / FRAME_DT
    period_sec = 60.0 / bpm

    # Wyznacz fazę startową maksymalizującą trafienia na siatce (przeszukanie 1 okresu)
    p_int = max(2, int(round(period_frames)))
    best_phase = 0.0
    best_phase_score = -1.0
    step_phase = max(1, p_int // 48)
    for ph in range(0, p_int, step_phase):
        grid_idx = np.round(np.arange(ph, n, period_frames)).astype(np.int64)
        grid_idx = grid_idx[(grid_idx >= 0) & (grid_idx < n)]
        if len(grid_idx) == 0:
            continue
        sc = float(np.sum(odf[grid_idx]))
        if sc > best_phase_score:
            best_phase_score = sc
            best_phase = float(ph)

    # Budowa adaptacyjnej siatki bitów (dociąganie każdego bitu do lokalnego maksimum onsetu ±80ms)
    search_rad = max(2, int(round(min(0.08, 0.18 * period_sec) / FRAME_DT)))
    beat_frames: list[int] = []
    cur = best_phase
    while cur < n - 1:
        c_int = int(round(cur))
        lo = max(0, c_int - search_rad)
        hi = min(n, c_int + search_rad + 1)
        if hi > lo:
            # Lekka preferencja środka siatki, żeby nie przeskakiwać na słaby przedtakt
            local = odf[lo:hi]
            rel_idx = np.arange(lo, hi) - c_int
            win_w = np.exp(-0.5 * (rel_idx / max(1.5, search_rad * 0.65)) ** 2)
            best_local = lo + int(np.argmax(local * win_w))
            if not beat_frames or (best_local - beat_frames[-1]) >= max(2, int(round(0.5 * period_frames))):
                beat_frames.append(best_local)
            # Płynna korekcja fazy (20%) na wypadek lekkiego dryfu żywej perkusji
            cur = 0.80 * (cur + period_frames) + 0.20 * (best_local + period_frames)
        else:
            cur += period_frames

    beats = [round(min(duration, f * FRAME_DT), 3) for f in beat_frames]

    # Wyłonienie mocnych bitów (strong_beats): wysoki onset basu + ogólny onset + równomierne akcenty
    if not beat_frames:
        return bpm, [], []

    beat_strengths = np.array(
        [
            0.55 * float(bass_onset[f]) + 0.45 * float(odf[f])
            for f in beat_frames
        ],
        dtype=np.float32,
    )
    thresh = float(np.percentile(beat_strengths, 55.0)) if len(beat_strengths) > 4 else 0.0

    # Znajdź dominujący akcent metrum 4/4 (reszta modulo 4 z najwyższą średnią siłą)
    best_mod = 0
    best_mod_val = -1.0
    for m in range(4):
        vals = beat_strengths[m::4]
        if len(vals) > 0:
            mv = float(np.mean(vals))
            if mv > best_mod_val:
                best_mod_val = mv
                best_mod = m

    strong_beats: list[float] = []
    for idx, (bf, st_val) in enumerate(zip(beat_frames, beat_strengths)):
        is_downbeat = (idx % 4 == best_mod)
        if is_downbeat or float(st_val) >= max(thresh, 1e-5):
            strong_beats.append(round(min(duration, bf * FRAME_DT), 3))

    if not strong_beats:
        strong_beats = beats[::2]

    return bpm, beats, strong_beats


def _detect_drops(
    energy_bass: np.ndarray,
    energy_total: np.ndarray,
    duration: float,
    bpm: float,
    beats: list[float],
    strong_beats: list[float],
    max_drops: int = 12,
) -> list[dict[str, Any]]:
    """
    Wykrywa główne dropy i wejścia wysokiej energii (skok sub-basu i pełnej energii po buildupie).
    Dociąga punkt dropu do najbliższego mocnego bitu i wyznacza naturalny `suggested_music_start` (1–2 takty wcześniej).
    """
    if len(energy_total) == 0 or duration < 1.0:
        return []

    step_sec = 0.25
    step_frames = max(1, int(round(step_sec / FRAME_DT)))
    n_bins = max(1, len(energy_total) // step_frames)

    bass_b = np.array(
        [float(np.mean(energy_bass[i * step_frames : (i + 1) * step_frames])) for i in range(n_bins)],
        dtype=np.float32,
    )
    tot_b = np.array(
        [float(np.mean(energy_total[i * step_frames : (i + 1) * step_frames])) for i in range(n_bins)],
        dtype=np.float32,
    )

    max_tot = float(np.max(tot_b)) or 1e-6
    max_bass = float(np.max(bass_b)) or 1e-6
    norm_tot = np.clip(tot_b / max_tot, 0.0, 1.0)
    norm_bass = np.clip(bass_b / max_bass, 0.0, 1.0)

    win_bins = max(4, int(round(min(4.0, duration * 0.22) / step_sec)))
    candidates: list[tuple[float, int, float, float]] = []

    for i in range(n_bins):
        t = i * step_sec
        pre_lo = max(0, i - win_bins)
        post_hi = min(n_bins, i + win_bins)

        pre_bass = float(np.mean(norm_bass[pre_lo:i])) if i > pre_lo else float(norm_bass[0]) * 0.8
        post_bass = float(np.mean(norm_bass[i:post_hi])) if post_hi > i else float(norm_bass[i])
        pre_all = float(np.mean(norm_tot[pre_lo:i])) if i > pre_lo else float(norm_tot[0]) * 0.8
        post_all = float(np.mean(norm_tot[i:post_hi])) if post_hi > i else float(norm_tot[i])

        bass_jump = max(0.0, post_bass - pre_bass)
        all_jump = max(0.0, post_all - pre_all)

        # Łagodna kara za sam początek i koniec (żeby sugerowany start miał zapas materiału po dropie)
        edge_weight = 1.0
        if duration >= 16.0 and t < 1.5:
            edge_weight = 0.45
        elif duration >= 14.0 and (duration - t) < 6.0:
            edge_weight = 0.35

        score = (0.45 * bass_jump + 0.20 * all_jump + 0.35 * post_all) * edge_weight
        candidates.append((score, i, bass_jump, post_all))

    candidates.sort(key=lambda x: x[0], reverse=True)

    min_gap = max(3.5, min(12.0, duration * 0.22))
    snap_pool = strong_beats if strong_beats else beats
    bar_sec = 4.0 * (60.0 / max(70.0, min(175.0, bpm)))
    # Naturalny lead-in przed dropem: 1–2 takty (~2.0–4.0s), żeby zbudować napięcie i trafić w drop
    lead_in_sec = bar_sec * (2.0 if bar_sec <= 2.1 else 1.0)
    lead_in_sec = max(1.8, min(4.2, lead_in_sec))

    def _snap_to_nearest_beat(target_t: float, max_dist: float) -> float:
        if not snap_pool:
            return round(max(0.0, min(duration, target_t)), 3)
        nearest = min(snap_pool, key=lambda b: abs(b - target_t))
        if abs(nearest - target_t) <= max_dist:
            return round(nearest, 3)
        return round(max(0.0, min(duration, target_t)), 3)

    picked: list[dict[str, Any]] = []
    for score, idx, bass_jump, post_all in candidates:
        if len(picked) >= max_drops:
            break
        raw_t = idx * step_sec
        snapped_t = _snap_to_nearest_beat(raw_t, max_dist=0.35)
        if any(abs(snapped_t - p["time"]) < min_gap for p in picked):
            continue

        raw_start = max(0.0, snapped_t - lead_in_sec)
        suggested_start = _snap_to_nearest_beat(raw_start, max_dist=0.30) if raw_start > 0.3 else 0.0
        kind = "drop" if bass_jump >= 0.25 else "buildup_peak"
        energy_val = round(min(1.0, max(0.0, post_all)), 3)

        picked.append({
            "time": round(snapped_t, 3),
            "time_fmt": _format_timestamp(snapped_t),
            "energy": energy_val,
            "suggested_music_start": round(suggested_start, 3),
            "kind": kind,
        })

    picked.sort(key=lambda item: item["time"])
    return picked


def _detect_vocal_ranges(
    energy_mid: np.ndarray,
    energy_total: np.ndarray,
    duration: float,
) -> list[dict[str, float]]:
    """Wykrywa skondensowane przedziały aktywności pasma wokalnego (250–3000 Hz)."""
    if len(energy_mid) == 0 or duration < 0.5:
        return []

    step_sec = 0.25
    step_frames = max(1, int(round(step_sec / FRAME_DT)))
    n_bins = max(1, len(energy_mid) // step_frames)

    mid_b = np.array(
        [float(np.mean(energy_mid[i * step_frames : (i + 1) * step_frames])) for i in range(n_bins)],
        dtype=np.float32,
    )
    tot_b = np.array(
        [float(np.mean(energy_total[i * step_frames : (i + 1) * step_frames])) for i in range(n_bins)],
        dtype=np.float32,
    )

    p90_mid = float(np.percentile(mid_b, 90.0))
    if p90_mid <= 1e-6:
        return []

    ratio = mid_b / (tot_b + 1e-6)
    ratio_med = float(np.median(ratio))
    active = (mid_b >= p90_mid * 0.28) & (ratio >= ratio_med * 0.78)

    # Morfologiczne domknięcie krótkich przerw (< 1.0s = 4 biny)
    gap_bins = 4
    i = 0
    while i < n_bins:
        if not active[i]:
            j = i
            while j < n_bins and not active[j]:
                j += 1
            if i > 0 and j < n_bins and (j - i) <= gap_bins:
                active[i:j] = True
            i = j
        else:
            i += 1

    # Wydobądź ciągłe odcinki >= 0.6s
    ranges: list[dict[str, float]] = []
    i = 0
    while i < n_bins:
        if active[i]:
            j = i
            while j < n_bins and active[j]:
                j += 1
            st = round(i * step_sec, 2)
            en = round(min(duration, j * step_sec), 2)
            if en - st >= 0.6:
                ranges.append({"start": st, "end": en})
            i = j
        else:
            i += 1

    return ranges


def analyze_rhythm(
    audio_path: Path | str,
    top_drops: int = 5,
    use_cache: bool = True,
) -> dict[str, Any]:
    """
    Analizuje ścieżkę muzyczną (RhythmDNA): BPM, bity, mocne bity, dropy i strefy wokalu.
    Wykorzystuje dyskowy content-hash cache (`workspace/dsp_cache/rhythm_v1_<hash>.json`).
    """
    path = Path(audio_path)
    if not path.is_file():
        raise FileNotFoundError(f"Plik audio nie istnieje: {path}")

    top_drops = max(1, min(12, int(top_drops)))
    c_hash = _content_hash(path)
    cache_file = DSP_CACHE_DIR / f"rhythm_{RHYTHM_CACHE_VERSION}_{c_hash}.json"

    if use_cache and cache_file.is_file():
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(cached, dict) and "bpm" in cached and "beats" in cached:
                out = dict(cached)
                out["drops"] = list(cached.get("drops") or [])[:top_drops]
                out["cached"] = True
                return out
        except Exception:
            pass

    samples = _decode_mono_pcm(path, sample_rate=SAMPLE_RATE)
    duration = round(len(samples) / float(SAMPLE_RATE), 3)

    feats = _compute_3band_features(samples)
    fb = _norm_positive(feats["flux_bass"])
    fm = _norm_positive(feats["flux_mid"])
    fh = _norm_positive(feats["flux_high"])
    onset_combined = (0.48 * fb + 0.22 * fm + 0.30 * fh).astype(np.float32)

    bpm, beats, strong_beats = _estimate_bpm_and_beats(onset_combined, fb, duration)
    all_drops = _detect_drops(
        energy_bass=feats["energy_bass"],
        energy_total=feats["energy_total"],
        duration=duration,
        bpm=bpm,
        beats=beats,
        strong_beats=strong_beats,
        max_drops=12,
    )
    vocal_ranges = _detect_vocal_ranges(
        energy_mid=feats["energy_mid"],
        energy_total=feats["energy_total"],
        duration=duration,
    )

    payload: dict[str, Any] = {
        "version": RHYTHM_CACHE_VERSION,
        "duration": duration,
        "bpm": bpm,
        "beats": beats,
        "strong_beats": strong_beats,
        "drops": all_drops,
        "vocal_ranges": vocal_ranges,
    }

    try:
        tmp = cache_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp.replace(cache_file)
    except Exception:
        pass

    result = dict(payload)
    result["drops"] = all_drops[:top_drops]
    result["cached"] = False
    return result


def compute_beat_synced_durations(
    clip_durations: list[float],
    beats: list[float],
    music_start: float,
    transition_durations: list[float],
    max_trim_sec: float = 0.45,
    min_clip_sec: float = 1.2,
) -> list[float]:
    """
    Delikatnie skraca końcówki klipów (wyłącznie przycinanie 0..max_trim_sec — NIGDY nie wydłuża i nie zmienia prędkości!),
    aby momenty przejść xfade trafiały w najbliższy bit muzyki względem `music_start`.
    """
    n = len(clip_durations)
    if n == 0:
        return []
    if n == 1 or not beats:
        return [round(float(d), 3) for d in clip_durations]

    max_trim = max(0.0, float(max_trim_sec))
    min_clip = max(0.3, float(min_clip_sec))
    m_start = max(0.0, float(music_start))

    # Bity przeliczone na oś czasu montażu (t >= 0)
    rel_beats = sorted(b - m_start for b in beats if (b - m_start) >= 0.0)
    if not rel_beats:
        return [round(float(d), 3) for d in clip_durations]

    synced: list[float] = []
    timeline_pos = 0.0

    for i in range(n):
        orig_dur = float(clip_durations[i])
        # Ostatni klip zachowujemy bez niepotrzebnego ucinania końcówki
        if i == n - 1:
            synced.append(round(orig_dur, 3))
            break

        tr_dur = float(transition_durations[i]) if i < len(transition_durations) else 0.0
        tr_dur = max(0.0, min(tr_dur, orig_dur * 0.45))

        # Nie skracamy klipów bez zapasu powyżej min_clip_sec oraz tr_dur + 0.30s
        safe_floor = max(min_clip, tr_dur + 0.30)
        avail_trim = min(max_trim, max(0.0, orig_dur - safe_floor))

        if avail_trim < 0.03:
            new_dur = orig_dur
        else:
            # Środek przejścia xfade na osi montażu
            nominal_cut = timeline_pos + orig_dur - 0.5 * tr_dur
            lo_t = nominal_cut - avail_trim
            hi_t = nominal_cut

            # Wybierz bit w oknie [nominal_cut - avail_trim, nominal_cut] najbliższy nominal_cut (minimalne przycięcie)
            candidates = [b for b in rel_beats if lo_t <= b <= hi_t]
            if candidates:
                target_beat = max(candidates)
                trim = max(0.0, min(avail_trim, nominal_cut - target_beat))
                new_dur = orig_dur - trim
            else:
                new_dur = orig_dur

        new_dur = round(max(min(orig_dur, safe_floor), min(orig_dur, new_dur)), 3)
        synced.append(new_dur)
        timeline_pos += max(0.05, new_dur - tr_dur)

    return synced
