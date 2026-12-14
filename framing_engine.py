"""Silnik inteligentnego kadrowania (ActionLock Framing — Smart Follow 9:16 / 1:1) dla Video Montage Studio.

100% lokalny, zero-modelowy silnik CV-DSP (0 MB wag sieci, czysty NumPy + FFmpeg):
- 1 szybki przelot FFmpeg (`fps=5,scale=160:90,format=gray` -> `pipe:1`).
- Ważona mapa aktywności: ruch międzyklatkowy + poziomy gradient krawędzi (salience) z tłumieniem statycznego HUD-u (góra 12%, dół 14%).
- Opcjonalne kotwice (`anchor_points`, np. z Impact FX / action_peak_sec) przyciągające kadr w oknie ±0.8s.
- Wygładzenie sprężyną krytycznie tłumioną (critically damped spring + deadzone 0.04) -> płynny ruch jak na gimbalu.
- Upraszczanie trajektorii (Ramer-Douglas-Peucker) -> zwięzłe, kawałkowo-liniowe wyrażenie FFmpeg `crop=...:x='...':y=0`.
- Dyskowy content-hash cache krzywej `(t, cx, cy)` niezależny od rozdzielczości docelowej (`9:16` <-> `1:1` = natychmiastowy cache hit).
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
FRAMING_CACHE_VERSION = "v1"

SCAN_W = 160
SCAN_H = 90
SCAN_FPS = 5.0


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


def _build_hud_suppression_mask(h: int = SCAN_H, w: int = SCAN_W) -> np.ndarray:
    """
    Maska wagowa tłumiąca górne 12% (tablice wyników, liczniki) i dolne 14% (HUD, napisy),
    z delikatnym priorem środka w poziomie (zapobiega przyklejaniu się do narożników).
    """
    y_norm = np.linspace(0.0, 1.0, h, dtype=np.float32)
    x_norm = np.linspace(0.0, 1.0, w, dtype=np.float32)

    wy = np.ones(h, dtype=np.float32)
    top_cut = 0.12
    bot_cut = 0.86
    wy[y_norm < top_cut] = 0.18
    wy[y_norm > bot_cut] = 0.18

    # Płynne przejście ~4% na granicach strefy HUD
    top_ramp = (y_norm >= top_cut) & (y_norm < top_cut + 0.05)
    wy[top_ramp] = 0.18 + 0.82 * ((y_norm[top_ramp] - top_cut) / 0.05)
    bot_ramp = (y_norm > bot_cut - 0.05) & (y_norm <= bot_cut)
    wy[bot_ramp] = 0.18 + 0.82 * ((bot_cut - y_norm[bot_ramp]) / 0.05)

    # Delikatny prior poziomy środka (0.72 na skrajach -> 1.0 w centrum)
    wx = 0.72 + 0.28 * np.exp(-0.5 * ((x_norm - 0.5) / 0.38) ** 2).astype(np.float32)

    return np.outer(wy, wx).astype(np.float32)


def _scan_raw_activity_curve(video_path: Path) -> dict[str, Any]:
    """
    Dekoduje wideo do 160x90 gray @ 5fps jednym procesem FFmpeg i zwraca surową krzywą
    punktu akcji: times[], cx[], cy[], dominant_point (x_norm, y_norm).
    """
    ffmpeg_path, _ = find_ffmpeg_binaries()
    frame_bytes = SCAN_W * SCAN_H

    def _run_scan(use_skip_noref: bool) -> bytes:
        cmd = [ffmpeg_path, "-hide_banner", "-loglevel", "error"]
        if use_skip_noref:
            cmd.extend(["-skip_frame", "noref"])
        cmd.extend([
            "-i", str(video_path),
            "-an", "-sn", "-dn",
            "-vf", f"fps={SCAN_FPS:g},scale={SCAN_W}:{SCAN_H}:flags=fast_bilinear,format=gray",
            "-f", "rawvideo",
            "-pix_fmt", "gray",
            "pipe:1",
        ])
        res = subprocess.run(
            cmd,
            capture_output=True,
            creationflags=SUBPROCESS_FLAGS,
            timeout=90,
        )
        return res.stdout if res.returncode == 0 else b""

    raw_bytes = _run_scan(use_skip_noref=True)
    if len(raw_bytes) < frame_bytes * 2:
        # Bezpieczny fallback dla bardzo krótkich klipów lub nietypowych GOP
        raw_bytes = _run_scan(use_skip_noref=False)

    if len(raw_bytes) < frame_bytes:
        return {
            "version": FRAMING_CACHE_VERSION,
            "fps": SCAN_FPS,
            "times": [0.0],
            "cx": [0.5],
            "cy": [0.5],
            "dominant_point": [0.5, 0.5],
        }

    n_frames = len(raw_bytes) // frame_bytes
    usable = n_frames * frame_bytes
    frames = np.frombuffer(raw_bytes[:usable], dtype=np.uint8).reshape(n_frames, SCAN_H, SCAN_W).astype(np.float32)

    mask = _build_hud_suppression_mask(SCAN_H, SCAN_W)
    x_grid = np.linspace(0.0, 1.0, SCAN_W, dtype=np.float32)[None, :]  # (1, W)
    y_grid = np.linspace(0.0, 1.0, SCAN_H, dtype=np.float32)[:, None]  # (H, 1)

    # 1) Ruch międzyklatkowy |f[t] - f[t-1]|
    motion = np.zeros_like(frames)
    if n_frames > 1:
        motion[1:] = np.abs(frames[1:] - frames[:-1])
        motion[0] = motion[1]

    # 2) Poziomy gradient krawędzi (salience obiektów / sylwetek)
    grad_x = np.zeros_like(frames)
    grad_x[:, :, 1:] = np.abs(frames[:, :, 1:] - frames[:, :, :-1])

    # Złożona mapa aktywności z tłumieniem HUD
    activity = (0.72 * motion + 0.28 * grad_x) * mask[None, :, :]

    cx_list: list[float] = []
    cy_list: list[float] = []
    frame_energies: list[float] = []
    last_cx = 0.5
    last_cy = 0.5

    for i in range(n_frames):
        act = activity[i]
        p65 = float(np.percentile(act, 65.0))
        excess = np.maximum(0.0, act - p65)
        weights = np.power(excess, 1.4, dtype=np.float32)
        w_sum = float(np.sum(weights))

        if w_sum > 1e-3:
            cx_val = float(np.sum(weights * x_grid) / w_sum)
            cy_val = float(np.sum(weights * y_grid) / w_sum)
            cx_val = max(0.05, min(0.95, cx_val))
            cy_val = max(0.08, min(0.92, cy_val))
            last_cx, last_cy = cx_val, cy_val
            frame_energies.append(w_sum)
        else:
            cx_val, cy_val = last_cx, last_cy
            frame_energies.append(0.0)

        cx_list.append(round(cx_val, 4))
        cy_list.append(round(cy_val, 4))

    times = [round(i / SCAN_FPS, 3) for i in range(n_frames)]

    # Dominujący punkt akcji (średnia ważona energią klatek — idealny pod automatyczne celowanie Impact FX)
    e_arr = np.array(frame_energies, dtype=np.float64)
    e_sum = float(np.sum(e_arr))
    if e_sum > 1e-6:
        dom_x = float(np.sum(np.array(cx_list, dtype=np.float64) * e_arr) / e_sum)
        dom_y = float(np.sum(np.array(cy_list, dtype=np.float64) * e_arr) / e_sum)
    else:
        dom_x = float(np.mean(cx_list)) if cx_list else 0.5
        dom_y = float(np.mean(cy_list)) if cy_list else 0.5

    return {
        "version": FRAMING_CACHE_VERSION,
        "fps": SCAN_FPS,
        "times": times,
        "cx": cx_list,
        "cy": cy_list,
        "dominant_point": [round(max(0.05, min(0.95, dom_x)), 3), round(max(0.08, min(0.92, dom_y)), 3)],
    }


def _apply_anchor_points(
    times: list[float],
    cx: list[float],
    anchor_points: list[tuple[float, float]] | None,
) -> list[float]:
    """Delikatnie przyciąga ścieżkę `cx(t)` do kotwic `(time_sec, x_norm)` w oknie ±0.8s."""
    if not anchor_points or not times:
        return list(cx)

    out = list(cx)
    for t_anc_raw, x_anc_raw in anchor_points:
        t_anc = float(t_anc_raw)
        x_anc = max(0.0, min(1.0, float(x_anc_raw)))
        for i, t in enumerate(times):
            dt = abs(t - t_anc)
            if dt <= 0.8:
                alpha = 0.78 * math.exp(-0.5 * (dt / 0.35) ** 2)
                out[i] = (1.0 - alpha) * out[i] + alpha * x_anc
    return out


def _smooth_critically_damped_spring(
    times: list[float],
    cx_raw: list[float],
    omega: float = 3.2,
    deadzone: float = 0.04,
) -> list[float]:
    """
    Wygładza trajektorię `cx(t)` modelem sprężyny krytycznie tłumionej + martwa strefa (`deadzone`),
    dając płynne, kinowe panoramowanie bez drgań i nerwowego skakania kadru.
    """
    if len(cx_raw) <= 1:
        return list(cx_raw)

    # Lekka mediana 3-punktowa na wejściu wycina pojedyncze 1-klatkowe przeskoki
    n = len(cx_raw)
    med = [cx_raw[0]]
    for i in range(1, n - 1):
        med.append(sorted((cx_raw[i - 1], cx_raw[i], cx_raw[i + 1]))[1])
    med.append(cx_raw[-1])

    pos = med[0]
    vel = 0.0
    smoothed = [pos]

    for i in range(1, n):
        dt = max(0.02, times[i] - times[i - 1])
        target = med[i]
        if abs(target - pos) < deadzone:
            target = pos

        diff = pos - target
        exp_term = math.exp(-omega * dt)
        new_pos = target + (diff + (vel + omega * diff) * dt) * exp_term
        new_vel = (vel - (vel + omega * diff) * omega * dt) * exp_term

        pos = max(0.0, min(1.0, new_pos))
        vel = new_vel
        smoothed.append(pos)

    return smoothed


def _rdp_simplify(points: list[tuple[float, float]], epsilon: float) -> list[tuple[float, float]]:
    """Algorytm Ramer-Douglas-Peucker upraszczający krzywą 2D (t_scaled, x_px) z zachowaniem punktów skrajnych."""
    if len(points) <= 2:
        return list(points)

    x1, y1 = points[0]
    x2, y2 = points[-1]
    dx = x2 - x1
    dy = y2 - y1
    denom = math.hypot(dx, dy)

    max_dist = -1.0
    max_idx = 0
    for i in range(1, len(points) - 1):
        px, py = points[i]
        if denom < 1e-9:
            dist = math.hypot(px - x1, py - y1)
        else:
            dist = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / denom
        if dist > max_dist:
            max_dist = dist
            max_idx = i

    if max_dist > epsilon:
        left = _rdp_simplify(points[: max_idx + 1], epsilon)
        right = _rdp_simplify(points[max_idx:], epsilon)
        return left[:-1] + right
    return [points[0], points[-1]]


def _build_piecewise_crop_x_expr(
    times: list[float],
    x_pixels: list[float],
    max_x: int,
    max_nodes: int = 16,
) -> tuple[str, int]:
    """
    Upraszcza krzywą `x_px(t)` do <= `max_nodes` węzłów i buduje zwięzłe, kawałkowo-liniowe wyrażenie FFmpeg
    dla filtra `crop=w:h:x='...':y=0` z twardym clampem `[0, max_x]`.
    """
    if max_x <= 0 or not times or not x_pixels:
        return "0", 1

    clamped = [max(0.0, min(float(max_x), float(v))) for v in x_pixels]
    if len(clamped) == 1 or (max(clamped) - min(clamped)) <= max(6.0, max_x * 0.012):
        const_x = int(round(max(0.0, min(float(max_x), sum(clamped) / len(clamped)))))
        return str(const_x), 1

    # Skalowanie czasu do podobnej rangi co piksele, żeby RDP dobrze zachowywał zmiany pozycji w czasie
    t_span = max(0.2, times[-1] - times[0])
    t_scale = max(10.0, float(max_x) / t_span)
    pts_scaled = [(t * t_scale, x) for t, x in zip(times, clamped)]

    eps = max(4.0, max_x * 0.015)
    simplified = _rdp_simplify(pts_scaled, eps)
    # Jeśli za dużo węzłów (np. długi klip z dużym ruchem), stopniowo zwiększ epsilon do <= max_nodes
    while len(simplified) > max_nodes:
        eps *= 1.35
        simplified = _rdp_simplify(pts_scaled, eps)
        if eps > max_x:
            break

    if len(simplified) > max_nodes:
        indices = np.linspace(0, len(simplified) - 1, max_nodes).round().astype(int).tolist()
        simplified = [simplified[i] for i in sorted(set(indices))]

    nodes: list[tuple[float, float]] = [
        (round(ts / t_scale, 3), round(max(0.0, min(float(max_x), xv)), 1))
        for ts, xv in simplified
    ]

    # Usuń zdublowane znaczniki czasu (bezpieczeństwo dzielenia przez dt)
    clean_nodes: list[tuple[float, float]] = [nodes[0]]
    for t_val, x_val in nodes[1:]:
        if t_val > clean_nodes[-1][0] + 0.02:
            clean_nodes.append((t_val, x_val))

    if len(clean_nodes) == 1:
        return str(int(round(clean_nodes[0][1]))), 1

    # Budowa zagnieżdżonego `if(lt(t, t_next), lerp, ...)` od końca
    expr = f"{clean_nodes[-1][1]:.1f}"
    for i in range(len(clean_nodes) - 2, -1, -1):
        t0, x0 = clean_nodes[i]
        t1, x1 = clean_nodes[i + 1]
        dt = max(0.02, t1 - t0)
        dx = x1 - x0
        if abs(dx) < 0.5:
            seg_expr = f"{x0:.1f}"
        else:
            sign = "+" if dx >= 0 else "-"
            seg_expr = f"{x0:.1f}{sign}{abs(dx):.1f}*(t-{t0:.3f})/{dt:.3f}"
        expr = f"if(lt(t,{t1:.3f}),{seg_expr},{expr})"

    return f"clip({expr},0,{max_x})", len(clean_nodes)


def analyze_smart_framing(
    video_path: Path | str,
    src_w: int,
    src_h: int,
    dst_w: int,
    dst_h: int,
    anchor_points: list[tuple[float, float]] | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    """
    Analizuje ścieżkę akcji klipu i generuje płynne wyrażenie `crop_x_expr` do inteligentnego kadrowania
    (np. 16:9 -> 9:16 lub 16:9 -> 1:1) w FFmpeg bez ucinania akcji ani twarzy.
    Cache'uje surową krzywą `(t, cx, cy)` niezależnie od `dst_w x dst_h`.
    """
    path = Path(video_path)
    if not path.is_file():
        raise FileNotFoundError(f"Plik wideo nie istnieje: {path}")

    sw = max(2, int(src_w))
    sh = max(2, int(src_h))
    dw = max(2, int(dst_w))
    dh = max(2, int(dst_h))

    src_ar = sw / float(sh)
    dst_ar = dw / float(dh)

    # Jeśli źródło nie jest szersze niż docelowy kadr -> brak potrzeby poziomego panoramowania
    if src_ar <= dst_ar + 0.02:
        return {
            "needs_pan": False,
            "crop_w": dw,
            "crop_h": dh,
            "scaled_w": dw,
            "scaled_h": dh,
            "crop_x_expr": "0",
            "dominant_point": (0.5, 0.5),
            "cached": True,
            "keyframes_count": 1,
        }

    # Przeskalowanie do pełnej wysokości dst_h z zachowaniem proporcji źródła (parzysta szerokość >= dst_w)
    scaled_h = dh
    scaled_w = max(dw, int(round(dh * src_ar)) // 2 * 2)
    max_x = max(0, scaled_w - dw)

    c_hash = _content_hash(path)
    cache_file = DSP_CACHE_DIR / f"framing_{FRAMING_CACHE_VERSION}_{c_hash}.json"

    raw_data: dict[str, Any] | None = None
    from_cache = False
    if use_cache and cache_file.is_file():
        try:
            loaded = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and loaded.get("times") and loaded.get("cx"):
                raw_data = loaded
                from_cache = True
        except Exception:
            raw_data = None

    if raw_data is None:
        raw_data = _scan_raw_activity_curve(path)
        try:
            tmp = cache_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(raw_data, ensure_ascii=False), encoding="utf-8")
            tmp.replace(cache_file)
        except Exception:
            pass

    times = [float(t) for t in raw_data["times"]]
    cx_base = [float(x) for x in raw_data["cx"]]
    dom_raw = raw_data.get("dominant_point") or [0.5, 0.5]
    dominant_point = (round(float(dom_raw[0]), 3), round(float(dom_raw[1]), 3))

    # Nałóż kotwice (np. z Impact FX / action_peak_sec) i wygładź sprężyną krytycznie tłumioną
    cx_anchored = _apply_anchor_points(times, cx_base, anchor_points)
    cx_smooth = _smooth_critically_damped_spring(times, cx_anchored, omega=3.2, deadzone=0.04)

    # Przelicz środek zainteresowania `cx_smooth` na lewą krawędź okna crop [0, max_x]
    x_pixels = [max(0.0, min(float(max_x), cx_v * scaled_w - dw * 0.5)) for cx_v in cx_smooth]

    crop_x_expr, kf_count = _build_piecewise_crop_x_expr(times, x_pixels, max_x=max_x, max_nodes=16)

    return {
        "needs_pan": True,
        "crop_w": dw,
        "crop_h": dh,
        "scaled_w": scaled_w,
        "scaled_h": scaled_h,
        "crop_x_expr": crop_x_expr,
        "dominant_point": dominant_point,
        "cached": from_cache,
        "keyframes_count": kf_count,
    }
