"""Advent Calendar — Python + Tkinter ASCII art romantic animation showcase."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import random
import time
import tkinter as tk
import tkinter.font as tkfont
import unicodedata

COLS = 138
ROWS = 72
CW = 6
CH = 11
LOOP_DURATION = 23.0

Grid = dict[tuple[int, int], tuple[str, str]]
RGB = tuple[int, int, int]
Bounds = tuple[int, int, int, int]


def clamp(val: float, lo: float = 0.0, hi: float = 1.0) -> float:
    """Clamp val into [lo, hi]."""
    return lo if val < lo else (hi if val > hi else val)


def tint(rgb: RGB, factor: float) -> str:
    """Scale an RGB tuple by clamped factor in [0, 1] and format as #rrggbb."""
    f = clamp(factor, 0.0, 1.0)
    r = int(clamp(rgb[0] * f, 0.0, 255.0))
    g = int(clamp(rgb[1] * f, 0.0, 255.0))
    b = int(clamp(rgb[2] * f, 0.0, 255.0))
    return f"#{r:02x}{g:02x}{b:02x}"


def put_cell(grid: Grid, row: int, col: int, ch: str, color: str) -> None:
    """Write a character cell into grid if inside [0, ROWS) x [0, COLS)."""
    if 0 <= row < ROWS and 0 <= col < COLS and ch:
        grid[(row, col)] = (ch, color)


def put_text(grid: Grid, row: int, col: int, text: str, color: str) -> None:
    """Write a string onto grid, stepping 2 columns for East Asian wide glyphs."""
    if not (0 <= row < ROWS):
        return
    c = col
    for ch in text:
        wide = unicodedata.east_asian_width(ch) in ("W", "F")
        step = 2 if wide else 1
        if 0 <= c < COLS:
            if not (wide and c + 1 >= COLS):
                prev_left = grid.get((row, c - 1))
                if prev_left and unicodedata.east_asian_width(prev_left[0]) in ("W", "F"):
                    grid.pop((row, c - 1), None)
                grid[(row, c)] = (ch, color)
                if wide:
                    grid.pop((row, c + 1), None)
        c += step


class Starfield:
    """Deterministic twinkling star background on the ASCII grid."""

    def __init__(
        self,
        rows: int = ROWS,
        cols: int = COLS,
        count: int = 65,
        seed: int = 42,
    ) -> None:
        rng = random.Random(seed)
        chars = (".", ".", ".", "*", "+")
        self.stars: list[tuple[int, int, float, float, str]] = [
            (
                rng.randrange(rows),
                rng.randrange(cols),
                rng.uniform(0.0, math.tau),
                rng.uniform(1.2, 3.4),
                rng.choice(chars),
            )
            for _ in range(count)
        ]

    def render(self, grid: Grid, t: float) -> None:
        """Draw twinkling stars onto grid at timestamp t."""
        for r, c, phase, speed, ch in self.stars:
            level = 0.25 + 0.58 * (0.5 + 0.5 * math.sin(t * speed + phase))
            put_cell(grid, r, c, ch, tint((220, 228, 255), level))


def draw_card_frame(
    grid: Grid,
    progress: float,
    center_row: int = 27,
    center_col: int = 69,
    max_half_h: int = 23,
    max_half_w: int = 43,
) -> Bounds | None:
    """Clear the interior of an expanding card frame and return (r0, c0, r1, c1)."""
    p = clamp(progress, 0.0, 1.0)
    if p <= 0.05:
        return None
    half_h = max(3, int(round(max_half_h * p)))
    half_w = max(6, int(round(max_half_w * p)))
    r0 = max(2, center_row - half_h)
    r1 = min(ROWS - 14, center_row + half_h)
    c0 = max(2, center_col - half_w)
    c1 = min(COLS - 3, center_col + half_w)
    for rr in range(r0, r1 + 1):
        for cc in range(c0, c1 + 1):
            grid.pop((rr, cc), None)
    return (r0, c0, r1, c1)


_SDF_W = 141
_SDF_H = 141
_SDF_X0, _SDF_X1 = -1.10, 1.10
_SDF_Y0, _SDF_Y1 = -1.15, 0.85


def _build_parametric_heart_sdf() -> list[list[float]]:
    """Precompute an O(1)-lookup signed-distance grid for the smooth parametric heart."""
    samples = 180
    pts: list[tuple[float, float]] = []
    for i in range(samples):
        ang = (i / samples) * math.tau
        px = (16.0 * (math.sin(ang) ** 3)) / 16.0
        py = (
            13.0 * math.cos(ang)
            - 5.0 * math.cos(2.0 * ang)
            - 2.0 * math.cos(3.0 * ang)
            - math.cos(4.0 * ang)
        ) / 15.5
        pts.append((px, py))

    grid: list[list[float]] = []
    for iy in range(_SDF_H):
        ny = _SDF_Y0 + (iy / (_SDF_H - 1)) * (_SDF_Y1 - _SDF_Y0)
        xs_cross: list[float] = []
        x0, y0 = pts[-1]
        for x1, y1 in pts:
            if (y0 > ny) != (y1 > ny):
                xs_cross.append((x1 - x0) * (ny - y0) / (y1 - y0 + 1e-12) + x0)
            x0, y0 = x1, y1
        xs_cross.sort()

        row: list[float] = []
        for ix in range(_SDF_W):
            nx = _SDF_X0 + (ix / (_SDF_W - 1)) * (_SDF_X1 - _SDF_X0)
            inside = False
            for k in range(0, len(xs_cross) - 1, 2):
                if xs_cross[k] <= nx <= xs_cross[k + 1]:
                    inside = True
                    break
            min_d2 = 999.0
            for px, py in pts:
                d2 = (nx - px) ** 2 + (ny - py) ** 2
                if d2 < min_d2:
                    min_d2 = d2
            d = math.sqrt(min_d2)
            row.append(-d if inside else d)
        grid.append(row)
    return grid


_HEART_SDF = _build_parametric_heart_sdf()


def _heart_signed_distance(nx: float, ny: float) -> float:
    """Return <= 0 inside the smooth parametric heart curve (ny positive upward)."""
    if nx < _SDF_X0 or nx > _SDF_X1 or ny < _SDF_Y0 or ny > _SDF_Y1:
        return 1.0
    ix = int(round(((nx - _SDF_X0) / (_SDF_X1 - _SDF_X0)) * (_SDF_W - 1)))
    iy = int(round(((ny - _SDF_Y0) / (_SDF_Y1 - _SDF_Y0)) * (_SDF_H - 1)))
    return _HEART_SDF[iy][ix]


def render_keyhole_heart(grid: Grid, t: float, duration: float) -> None:
    """Render the opening horizontally-striped red ASCII heart with bold cream keyhole."""
    fade_in = clamp(t / 0.45)
    fade_out = clamp((duration - t) / 0.35)
    pulse = 0.92 + 0.08 * math.sin(t * 4.2)
    bright = fade_in * fade_out * pulse

    cx, cy = COLS * 0.5, ROWS * 0.48
    rx, ry = 45.0, 24.5
    for r in range(4, ROWS - 3):
        ny = (cy - r) / ry
        for c in range(12, COLS - 12):
            nx = (c - cx) / rx
            val = _heart_signed_distance(nx, ny)
            if val > 0.0:
                continue

            # Bold cream/ivory keyhole centered inside heart (matching reel)
            ky = ny - 0.01
            dist_head = math.hypot(nx * 1.05, (ky - 0.12) * 1.05)
            in_head_hole = dist_head < 0.115
            in_head_ring = 0.115 <= dist_head <= 0.285
            in_slot_hole = -0.62 <= ky <= 0.06 and abs(nx) < 0.052
            in_slot_ring = -0.68 <= ky <= 0.06 and 0.052 <= abs(nx) <= 0.125

            if in_head_hole or in_slot_hole:
                put_cell(grid, r, c, "|", tint((85, 68, 56), bright * 0.55))
                continue
            if in_head_ring or in_slot_ring:
                shade = 0.85 + 0.15 * math.cos(nx * 3.0)
                ch = "M" if r % 2 == 0 else "="
                put_cell(grid, r, c, ch, tint((248, 240, 224), bright * shade))
                continue

            # Smooth 3D-lit crimson horizontal scanlines
            rim = val > -0.055
            light = clamp(0.55 + 0.45 * (0.35 - nx * 0.35 + ny * 0.35), 0.38, 1.0)
            if rim:
                ch, col = ("W", (255, 64, 64))
            elif r % 2 == 0:
                ch, col = ("=", (228, 38, 44))
            else:
                ch, col = ("-", (175, 22, 28))
            put_cell(grid, r, c, ch, tint(col, bright * light))


def render_carousel_3d(
    grid: Grid,
    yaw: float,
    pulse: float = 1.0,
    min_row: int = 0,
    show_panels: bool = True,
) -> None:
    """Render the 3D rotating tricolor ASCII heart and curved orbiting side panels."""
    cos_y = math.cos(yaw)
    sin_y = math.sin(yaw)
    cx, cy = COLS * 0.5, ROWS * 0.50
    scale_x = 40.0 * pulse
    scale_y = 24.0 * pulse
    z_buf: dict[tuple[int, int], float] = {}

    def plot(r: int, c: int, z: float, ch: str, color: str) -> None:
        if r < min_row or not (0 <= r < ROWS and 0 <= c < COLS):
            return
        if z > z_buf.get((r, c), -999.0):
            z_buf[(r, c)] = z
            grid[(r, c)] = (ch, color)

    steps_x, steps_y = 95, 65
    for iy in range(steps_y):
        ny = 0.84 - (iy / (steps_y - 1)) * 1.98
        for ix in range(steps_x):
            nx = -1.04 + (ix / (steps_x - 1)) * 2.08
            d = _heart_signed_distance(nx, ny)
            if d > 0.0:
                continue
            thickness = 0.36 * math.sqrt(max(0.0, -d))
            is_rim = d > -0.065
            for side in (-1.0, 1.0):
                z0 = side * thickness
                rx = nx * cos_y + z0 * sin_y
                rz = -nx * sin_y + z0 * cos_y
                persp = 3.4 / (3.4 - rz * 0.65)
                col = int(round(cx + rx * scale_x * persp))
                row = int(round(cy - ny * scale_y * persp))
                shade = clamp(0.45 + 0.55 * ((rz + 0.45) / 0.9), 0.32, 1.0)
                if is_rim:
                    rgb = (242, 48, 52)
                    ch = "W" if iy % 2 == 0 else "M"
                elif abs(ny + 0.08) < 0.032:
                    rgb = (180, 245, 220)
                    ch = "W"
                elif ny > -0.08:
                    if abs(nx) < 0.055:
                        shade *= 0.38
                    rgb = (54, 114, 255)
                    ch = "=" if iy % 2 == 0 else "-"
                else:
                    rgb = (50, 224, 116)
                    ch = "=" if iy % 2 == 0 else "-"
                plot(row, col, rz, ch, tint(rgb, shade))

    if not show_panels:
        return

    # Curved 3D perspective side-panel wings orbiting smoothly around the heart
    for panel_idx, base_angle in enumerate((-1.20, 1.20, math.pi - 1.20, math.pi + 1.20)):
        ang = base_angle + yaw
        for u in range(-8, 9):
            local_ang = ang + u * 0.052
            px = math.sin(local_ang) * 1.48
            pz = math.cos(local_ang) * 1.48
            if abs(px) < 0.78:
                continue
            persp = 3.4 / (3.4 - pz * 0.58)
            col = int(round(cx + px * 38.0 * persp))
            depth_fade = clamp(0.36 + 0.64 * ((pz + 1.5) / 3.0), 0.25, 1.0)
            curve_v = 1.0 - (u * u) * 0.0035
            for iv in range(-28, 29):
                v = iv * 0.68 * curve_v
                row = int(round(cy + v * persp))
                is_edge = abs(u) == 8 or abs(iv) == 28
                rgb = (232, 70, 62) if is_edge else (178, 134, 92)
                if panel_idx % 2 == 1 and not is_edge:
                    rgb = (205, 165, 114)
                ch = "|" if abs(u) == 8 else ("-" if abs(iv) == 28 else ("=" if iv % 2 == 0 else ":"))
                plot(row, col, pz, ch, tint(rgb, depth_fade))


def _render_card_pedestal(grid: Grid, bounds: Bounds, style: str) -> None:
    """Render the clean centered lower carousel base beneath an open card frame."""
    start_r = bounds[2] + 2
    cx = COLS * 0.5
    max_r = min(ROWS - 2, start_r + 14)
    span_rows = max(1, max_r - start_r)
    for r in range(start_r, max_r + 1):
        frac = (r - start_r) / span_rows
        if style == "blue":
            half_w = int(round(14.0 * (1.0 - frac * 0.55) + 4.0 * math.sin(frac * math.pi * 0.85)))
        else:
            half_w = int(round(27.0 * (1.0 - frac * 0.85)))
        if half_w < 1:
            continue
        for c in range(int(cx - half_w), int(cx + half_w) + 1):
            norm_c = abs(c - cx) / max(1.0, half_w)
            if style == "blue":
                if r == start_r:
                    ch, rgb = ("M", (72, 132, 255))
                elif norm_c < 0.28 and (r + c) % 3 != 0:
                    ch, rgb = ("*", (228, 152, 82))
                else:
                    ch, rgb = ("=" if r % 2 == 0 else "-", (54, 108, 245))
                put_cell(grid, r, c, ch, tint(rgb, 0.85 - frac * 0.3))
            else:
                if r == start_r:
                    ch, rgb = ("W", (120, 232, 168))
                elif norm_c < 0.30 and r % 2 == 1:
                    ch, rgb = ("=", (198, 175, 128))
                else:
                    ch, rgb = ("=" if r % 2 == 0 else "-", (50, 212, 114))
                put_cell(grid, r, c, ch, tint(rgb, 0.88 - frac * 0.35))


LOVE_PHRASES: tuple[str, ...] = (
    "Ich liebe dich",
    "I love you",
    "Seni seviyorum",
    "Te quiero",
    "Ti amo",
    "Je t'aime",
    "愛してる",
    "사랑해",
    "Te amo",
    "Я тебя люблю",
    "Ik hou van jou",
    "Eu te amo",
    "Kocham cię",
    "Jeg elsker dig",
    "Jag älskar dig",
    "Szeretlek",
    "Volim te",
    "Te iubesc",
    "Mahal kita",
    "Σ'αγαπώ",
)


def _display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _heart_row_spans(ny: float) -> list[tuple[float, float]]:
    """Return horizontal normalized intervals [(x0, x1), ...] inside the heart at height ny."""
    xs = [(-1.05 + i * 0.02) for i in range(106)]
    inside = [x for x in xs if _heart_signed_distance(x, ny) <= 0.0]
    if not inside:
        return []
    spans: list[tuple[float, float]] = []
    start = prev = inside[0]
    for x in inside[1:]:
        if x - prev > 0.05:
            spans.append((start, prev))
            start = x
        prev = x
    spans.append((start, prev))
    return spans


def render_multilingual_heart(
    grid: Grid,
    local_t: float,
    duration: float,
    bounds: Bounds,
) -> None:
    """Render red 'I love you' phrases in ~20 languages forming a heart inside bounds."""
    r0, c0, r1, c1 = bounds
    inner_h = r1 - r0 - 3
    inner_w = c1 - c0 - 3
    if inner_h < 8 or inner_w < 16:
        return

    reveal = clamp(local_t / 0.85)
    fade_out = clamp((duration - local_t) / 0.45)
    if fade_out <= 0.0:
        return

    cx = (c0 + c1) * 0.5
    cy = (r0 + r1) * 0.5
    rx = inner_w * 0.46
    ry = inner_h * 0.43

    phrase_idx = 0
    row_top = r0 + 2
    row_bot = r1 - 2
    total_rows = max(1, row_bot - row_top + 1)

    for idx_r, r in enumerate(range(row_top, row_bot + 1)):
        row_progress = idx_r / total_rows
        if row_progress > reveal:
            break
        ny = (cy - r) / ry
        spans = _heart_row_spans(ny)
        if not spans:
            continue

        row_fade = clamp((reveal - row_progress) * 4.5 + 0.35) * fade_out
        for sx0, sx1 in spans:
            c_start = max(c0 + 2, int(round(cx + sx0 * rx)))
            c_end = min(c1 - 2, int(round(cx + sx1 * rx)))
            span_w = c_end - c_start + 1
            if span_w < 6:
                continue

            cur_c = c_start
            while cur_c <= c_end - 5:
                avail = c_end - cur_c + 1
                chosen = None
                chosen_pw = 0
                for offset in range(len(LOVE_PHRASES)):
                    cand = LOVE_PHRASES[(phrase_idx + offset) % len(LOVE_PHRASES)]
                    cw_len = _display_width(cand)
                    if cw_len <= avail:
                        chosen = cand
                        chosen_pw = cw_len
                        phrase_idx = phrase_idx + offset + 1
                        break
                if chosen is None:
                    break
                if cur_c == c_start and avail - chosen_pw - 2 < 6:
                    draw_c = c_start + max(0, (span_w - chosen_pw) // 2)
                else:
                    draw_c = cur_c
                rgb = (255, 76, 66) if (idx_r + phrase_idx) % 2 == 0 else (228, 44, 42)
                put_text(grid, r, draw_c, chosen, tint(rgb, row_fade))
                cur_c = draw_c + chosen_pw + 2


def _put_clipped(grid: Grid, r: int, c: int, ch: str, color: str, bounds: Bounds) -> None:
    r0, c0, r1, c1 = bounds
    if r0 < r < r1 and c0 < c < c1:
        put_cell(grid, r, c, ch, color)


def rng_flame(r: int, c: int, t: float) -> str:
    chars = ("W", "M", "#", "*", "+", "^")
    return chars[(r * 5 + c * 3 + int(t * 24)) % len(chars)]


@dataclass
class EnvelopeRoseState:
    """Stateful particle simulation for the burning-envelope-to-rose scene."""

    sparks: list[list[float]] = field(default_factory=list)
    smoke: list[list[float]] = field(default_factory=list)
    burst: bool = False
    rng: random.Random = field(default_factory=lambda: random.Random(2026))

    def reset(self) -> None:
        """Clear all particle buffers for the next loop cycle."""
        self.sparks.clear()
        self.smoke.clear()
        self.burst = False


def render_envelope_to_rose(
    grid: Grid,
    local_t: float,
    dt: float,
    duration: float,
    bounds: Bounds,
    state: EnvelopeRoseState,
) -> None:
    """Render shaded ASCII envelope -> fire/sparks/smoke -> realistic crimson ASCII rose."""
    r0, c0, r1, c1 = bounds
    if r1 - r0 < 12 or c1 - c0 < 20:
        return

    step_dt = clamp(dt, 0.0, 0.1)
    t_burn = 1.35
    t_fire_end = 3.05
    t_rose_start = 2.75
    fade_out = clamp((duration - local_t) / 0.4)
    if fade_out <= 0.0:
        return

    cr = (r0 + r1) * 0.5
    cc = (c0 + c1) * 0.5
    env_hh = max(6, int((r1 - r0) * 0.28))
    env_hw = max(12, int((c1 - c0) * 0.34))
    er0, er1 = int(cr - env_hh), int(cr + env_hh)
    ec0, ec1 = int(cc - env_hw), int(cc + env_hw)

    burn_frac = clamp((local_t - t_burn) / (t_fire_end - t_burn)) if local_t >= t_burn else 0.0
    env_alpha = clamp(local_t / 0.35) * (1.0 - burn_frac) * fade_out
    ink: RGB = (238, 192, 154)
    ink_mid: RGB = (196, 146, 108)
    ink_dark: RGB = (145, 98, 70)

    front_cells: list[tuple[int, int]] = []
    if env_alpha > 0.02:
        for r in range(er0, er1 + 1):
            norm_r = (r - er0) / max(1, er1 - er0)
            for c in range(ec0, ec1 + 1):
                norm_c = abs(c - cc) / max(1.0, env_hw)
                burn_threshold = (1.0 - norm_r) * 0.70 + (1.0 - norm_c) * 0.30
                if burn_frac > 0.0 and burn_threshold < burn_frac - 0.08:
                    continue
                is_front = burn_frac > 0.0 and abs(burn_threshold - burn_frac) <= 0.14
                if is_front:
                    front_cells.append((r, c))
                    flame_rgb = (255, 212, 105) if (r + c) % 2 == 0 else (255, 148, 44)
                    _put_clipped(grid, r, c, rng_flame(r, c, local_t), tint(flame_rgb, fade_out), bounds)
                    continue

                is_border = abs(r - er0) <= 0 or abs(r - er1) <= 0 or abs(c - ec0) <= 1 or abs(c - ec1) <= 1
                flap_y = er0 + norm_c * (env_hh * 1.12)
                lower_y = er1 - (1.0 - norm_c) * (env_hh * 0.72)
                is_flap = abs(r - flap_y) <= 0.75
                is_lower = r > cr and abs(r - lower_y) <= 0.75

                sx = (c - cc) / 4.0
                sy = (cr + 0.5 - r) / 2.5
                in_seal = _heart_signed_distance(sx, sy) <= 0.0
                if in_seal:
                    seal_col: RGB = (255, 228, 248) if abs(sx) < 0.35 else (242, 98, 212)
                    _put_clipped(grid, r, c, "M" if abs(sx) < 0.5 else "*", tint(seal_col, env_alpha), bounds)
                elif is_border:
                    ch = "W" if r in (er0, er1) else "M"
                    _put_clipped(grid, r, c, ch, tint(ink, env_alpha), bounds)
                elif is_flap or is_lower:
                    _put_clipped(grid, r, c, "=", tint((255, 220, 188), env_alpha), bounds)
                elif r < flap_y:
                    ch = "M" if (r + c) % 2 == 0 else "="
                    _put_clipped(grid, r, c, ch, tint(ink_mid, env_alpha * 0.92), bounds)
                else:
                    ch = "=" if (r + c) % 2 == 0 else "-"
                    _put_clipped(grid, r, c, ch, tint(ink_dark, env_alpha * 0.85), bounds)

    if local_t >= t_burn and not state.burst:
        state.burst = True
        for _ in range(130):
            ang = state.rng.uniform(-math.pi, math.pi)
            spd = state.rng.uniform(10.0, 30.0)
            state.sparks.append([
                cc + state.rng.uniform(-env_hw * 0.55, env_hw * 0.55),
                cr + state.rng.uniform(-env_hh * 0.45, env_hh * 0.45),
                math.cos(ang) * spd,
                math.sin(ang) * spd * 0.6 - 8.0,
                state.rng.uniform(0.45, 1.10),
                0.0,
            ])

    if t_burn <= local_t <= t_fire_end and front_cells:
        spawn_n = min(22, max(5, len(front_cells) // 3))
        for _ in range(spawn_n):
            fr, fc = state.rng.choice(front_cells)
            state.sparks.append([
                float(fc),
                float(fr),
                state.rng.uniform(-11.0, 11.0),
                state.rng.uniform(-18.0, -6.0),
                state.rng.uniform(0.35, 0.85),
                0.0,
            ])
        if len(state.smoke) < 320 and state.rng.random() < 0.78:
            fr, fc = state.rng.choice(front_cells)
            state.smoke.append([
                float(fc),
                float(fr),
                state.rng.uniform(-3.5, 3.5),
                state.rng.uniform(-10.0, -4.0),
                state.rng.uniform(0.6, 1.3),
                0.0,
            ])

    alive_sparks: list[list[float]] = []
    spark_fade = 1.0 if local_t < t_rose_start else clamp(1.0 - (local_t - t_rose_start) / 0.45)
    for sp in state.sparks:
        sp[5] += step_dt
        if sp[5] >= sp[4]:
            continue
        sp[0] += sp[2] * step_dt
        sp[1] += sp[3] * step_dt
        sp[2] *= math.exp(-1.8 * step_dt)
        sp[3] += 4.5 * step_dt
        life = (1.0 - sp[5] / sp[4]) * spark_fade
        if life > 0.04:
            col = tint((255, int(130 + 115 * life), int(45 + 65 * life)), life * fade_out)
            ch = "*" if life > 0.55 else "."
            _put_clipped(grid, int(round(sp[1])), int(round(sp[0])), ch, col, bounds)
        alive_sparks.append(sp)
    if len(alive_sparks) > 1200:
        alive_sparks = alive_sparks[-1200:]
    state.sparks = alive_sparks

    alive_smoke: list[list[float]] = []
    for sm in state.smoke:
        sm[5] += step_dt
        if sm[5] >= sm[4]:
            continue
        sm[0] += sm[2] * step_dt
        sm[1] += sm[3] * step_dt
        life = (1.0 - sm[5] / sm[4]) * spark_fade
        if life > 0.04:
            _put_clipped(grid, int(round(sm[1])), int(round(sm[0])), ":", tint((135, 132, 145), life * 0.55 * fade_out), bounds)
        alive_smoke.append(sm)
    state.smoke = alive_smoke

    # Dense cyan/blue digital shimmer + realistic sculpted crimson rose
    if local_t >= t_rose_start:
        rose_p = clamp((local_t - t_rose_start) / 1.15)
        rose_bright = rose_p * fade_out

        # Full-frame shimmering blue/cyan horizontal & vertical streaks (matching reel)
        for sr in range(r0 + 2, r1 - 1):
            row_wave = math.sin(sr * 0.45 + local_t * 3.5)
            for sc in range(c0 + 2, c1 - 1, 2):
                h = (sr * 37 + sc * 17 + int(local_t * 10)) % 9
                if h == 0 or (h == 3 and row_wave > 0.1):
                    col_rgb = (78, 196, 255) if (sr + sc) % 4 == 0 else (46, 112, 232)
                    ch = "-" if sr % 2 == 0 else "|"
                    _put_clipped(grid, sr, sc, ch, tint(col_rgb, 0.55 * rose_bright), bounds)

        calyx_r = int(cr + 1)
        stem_bot = min(r1 - 2, int(cr + env_hh * 1.48))
        for r in range(calyx_r, stem_bot + 1):
            frac = (r - calyx_r) / max(1, stem_bot - calyx_r)
            if frac > rose_p:
                continue
            sc = int(round(cc + math.sin(frac * math.pi) * 1.6))
            _put_clipped(grid, r, sc, "|", tint((44, 198, 96), rose_bright), bounds)
            _put_clipped(grid, r, sc + 1, "M", tint((58, 226, 116), rose_bright), bounds)

        if rose_p > 0.35:
            leaf_b = clamp((rose_p - 0.35) / 0.45) * rose_bright
            for d in range(1, 13):
                lr_base = calyx_r + int((stem_bot - calyx_r) * 0.38) - int(d * 0.35)
                lc = int(round(cc - d * 1.1))
                half_thick = max(0, int(1.6 * math.sin(math.pi * d / 13.0)))
                for off in range(-half_thick, half_thick + 1):
                    rgb = (72, 236, 126) if off == 0 else (38, 174, 84)
                    _put_clipped(grid, lr_base + off, lc, "W" if off == 0 else "=", tint(rgb, leaf_b), bounds)

                rr_base = calyx_r + int((stem_bot - calyx_r) * 0.56) - int(d * 0.32)
                rc = int(round(cc + 1.5 + d * 1.1))
                for off in range(-half_thick, half_thick + 1):
                    rgb = (72, 236, 126) if off == 0 else (38, 174, 84)
                    _put_clipped(grid, rr_base + off, rc, "W" if off == 0 else "=", tint(rgb, leaf_b), bounds)

        # Green sepal cup right under the blossom
        for r in range(calyx_r - 2, calyx_r + 2):
            w = 5 - (r - (calyx_r - 2))
            for dc in range(-w, w + 1):
                _put_clipped(grid, r, int(round(cc + dc)), "M", tint((48, 208, 104), rose_bright), bounds)

        # Compact, layered crimson rosebud blossom (no harsh @ bullseye)
        bloom_cy = cr - 5.2
        bloom_rx = 12.8 * (0.45 + 0.55 * rose_p)
        bloom_ry = 7.2 * (0.45 + 0.55 * rose_p)
        for r in range(r0 + 2, calyx_r + 1):
            for c in range(c0 + 2, c1 - 1):
                dx = (c - cc) / max(1.0, bloom_rx)
                dy = (r - bloom_cy) / max(1.0, bloom_ry)
                cup_w = 1.0 - 0.18 * max(0.0, dy) - 0.08 * max(0.0, -dy)
                ang = math.atan2(dy, dx)
                scallop = 0.09 * math.cos(ang * 5.0 - 0.3)
                dist = math.hypot(dx / cup_w, dy * 1.05) - scallop
                if dist > 1.0:
                    continue
                fold = math.sin(dist * 10.5 - ang * 2.0 + 0.8)
                if dist > 0.78:
                    rgb, ch = (252, 62, 62), "W"
                elif fold > 0.20:
                    rgb, ch = (224, 34, 40), "M"
                elif fold > -0.25:
                    rgb, ch = (182, 20, 28), "="
                else:
                    rgb, ch = (128, 12, 20), "-"
                _put_clipped(grid, r, c, ch, tint(rgb, rose_bright), bounds)


@dataclass
class LocketState:
    """Stateful sparkle seed data for the opening heart locket scene."""

    rng: random.Random = field(default_factory=lambda: random.Random(909))
    sparks: list[tuple[float, float, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._init_sparks()

    def _init_sparks(self) -> None:
        self.sparks = [
            (
                self.rng.uniform(-1.0, 1.0),
                self.rng.uniform(-1.0, 1.0),
                self.rng.uniform(0.0, math.tau),
            )
            for _ in range(90)
        ]

    def reset(self) -> None:
        """Re-seed locket coalesce sparks cleanly for the next loop."""
        self.rng.seed(909)
        self._init_sparks()


def _draw_locket_half(
    grid: Grid,
    center_r: float,
    center_c: float,
    rx: float,
    ry: float,
    inner_mode: str,
    bright: float,
    bounds: Bounds,
) -> None:
    """Draw a 3D-shaded silver heart locket shell with closed, red-heart, or gold interior."""
    for r in range(int(center_r - ry - 2), int(center_r + ry + 3)):
        ny = (center_r - r) / ry
        for c in range(int(center_c - rx - 2), int(center_c + rx + 3)):
            nx = (c - center_c) / rx
            d = _heart_signed_distance(nx, ny)
            if d > 0.0:
                continue
            if d > -0.095:
                spec = 0.75 + 0.25 * clamp(ny * 0.5 - nx * 0.4 + 0.4)
                ch = "W" if abs(nx) > 0.4 else "M"
                _put_clipped(grid, r, c, ch, tint((238, 244, 255), bright * spec), bounds)
            elif inner_mode == "silver":
                inner_d = _heart_signed_distance(nx * 1.45, ny * 1.45)
                if -0.09 <= inner_d <= 0.03:
                    _put_clipped(grid, r, c, "=", tint((148, 158, 178), bright), bounds)
                else:
                    spec = 0.65 + 0.35 * clamp(-nx * 0.5 + ny * 0.5 + 0.3)
                    ch = "M" if r % 2 == 0 else "="
                    _put_clipped(grid, r, c, ch, tint((212, 222, 240), bright * spec), bounds)
            elif inner_mode == "red_heart":
                inner_d = _heart_signed_distance(nx * 1.28, ny * 1.28)
                if inner_d <= 0.0:
                    rgb = (252, 64, 64) if inner_d > -0.10 else (202, 28, 36)
                    ch = "W" if inner_d > -0.08 else ("=" if r % 2 == 0 else "-")
                    _put_clipped(grid, r, c, ch, tint(rgb, bright), bounds)
                else:
                    _put_clipped(grid, r, c, "-", tint((118, 124, 142), bright * 0.55), bounds)
            else:
                inner_d = _heart_signed_distance(nx * 1.28, ny * 1.28)
                filigree = math.sin(nx * 8.0) * math.cos(ny * 7.0)
                if inner_d <= 0.0:
                    rgb = (252, 212, 108) if filigree > -0.1 else (208, 154, 64)
                    ch = "M" if filigree > 0.25 else ("=" if r % 2 == 0 else "-")
                    _put_clipped(grid, r, c, ch, tint(rgb, bright), bounds)
                else:
                    _put_clipped(grid, r, c, ":", tint((155, 132, 86), bright * 0.6), bounds)


def render_heart_locket(
    grid: Grid,
    local_t: float,
    dt: float,
    duration: float,
    bounds: Bounds,
    state: LocketState,
) -> None:
    """Render amber sparkles coalescing into a chained silver heart locket that opens."""
    del dt
    r0, c0, r1, c1 = bounds
    if r1 - r0 < 14 or c1 - c0 < 24:
        return

    fade_out = clamp((duration - local_t) / 0.4)
    if fade_out <= 0.0:
        return

    cc = (c0 + c1) * 0.5
    locket_r = (r0 + r1) * 0.56
    rx, ry = 16.5, 7.6
    coalesce = clamp(local_t / 0.80)
    open_frac = clamp((local_t - 2.05) / 0.85) if local_t >= 2.05 else 0.0

    spark_vis = clamp(1.0 - local_t / 1.25) * fade_out
    if spark_vis > 0.03:
        for sx, sy, phase in state.sparks:
            sr = int(round(locket_r + sy * (1.0 - coalesce * 0.65) * 13.0))
            sc = int(round(cc + sx * (1.0 - coalesce * 0.65) * 20.0))
            tw = 0.55 + 0.45 * math.sin(local_t * 6.0 + phase)
            _put_clipped(grid, sr, sc, "*", tint((255, 168, 68), spark_vis * tw), bounds)

    locket_bright = clamp((local_t - 0.30) / 0.60) * fade_out
    if locket_bright <= 0.02:
        return

    half_rx = rx * 0.92
    half_ry = ry * 0.94
    right_c = cc + open_frac * (half_rx + 1.0)
    left_c = cc - open_frac * (half_rx + 1.0)

    bail_r = int(round(locket_r - ry * 0.72))
    chain_top = r0 + 1
    chain_span = max(1, bail_r - chain_top)
    for r in range(chain_top, bail_r + 1):
        frac = (r - chain_top) / chain_span
        spread = (1.0 - frac) * 12.0
        _put_clipped(grid, r, int(round(right_c - spread)), "*", tint((226, 234, 248), locket_bright), bounds)
        _put_clipped(grid, r, int(round(right_c + spread)), "*", tint((226, 234, 248), locket_bright), bounds)

    _put_clipped(grid, bail_r, int(round(right_c)), "o", tint((246, 250, 255), locket_bright), bounds)

    if open_frac <= 0.05:
        _draw_locket_half(grid, locket_r, cc, rx, ry, "silver", locket_bright, bounds)
    else:
        _draw_locket_half(grid, locket_r, left_c, half_rx, half_ry, "red_heart", locket_bright, bounds)
        _draw_locket_half(grid, locket_r, right_c, half_rx, half_ry, "gold_filigree", locket_bright, bounds)


@dataclass
class TimelineState:
    """Persistent scene state across the looping Advent Calendar timeline."""

    stars: Starfield = field(default_factory=Starfield)
    env: EnvelopeRoseState = field(default_factory=EnvelopeRoseState)
    locket: LocketState = field(default_factory=LocketState)
    cycle_index: int = 0


def _card_frame_progress(local_t: float, duration: float) -> float:
    open_p = clamp(local_t / 0.35)
    close_p = clamp((duration - local_t) / 0.35)
    return min(open_p, close_p)


def render_timeline_frame(
    t: float,
    dt: float,
    state: TimelineState,
) -> tuple[Grid, Bounds | None]:
    """Compute one frame of the automatic ~23-second Advent Calendar loop."""
    t = max(0.0, t)
    cycle = int(t // LOOP_DURATION)
    if cycle != state.cycle_index:
        state.cycle_index = cycle
        state.env.reset()
        state.locket.reset()

    lt = t % LOOP_DURATION
    grid: Grid = {}
    state.stars.render(grid, t)

    if lt < 2.3:
        render_keyhole_heart(grid, lt, 2.3)
        return grid, None

    if lt < 3.8:
        yaw = ((lt - 2.3) / 1.5) * math.tau
        render_carousel_3d(grid, yaw)
        return grid, None

    if lt < 7.8:
        seg_t, seg_dur = lt - 3.8, 4.0
        prog = _card_frame_progress(seg_t, seg_dur)
        bounds = draw_card_frame(grid, prog)
        if bounds:
            _render_card_pedestal(grid, bounds, "blue")
            if seg_t > 0.25:
                render_multilingual_heart(grid, seg_t - 0.25, seg_dur - 0.5, bounds)
        else:
            render_carousel_3d(grid, yaw=0.0)
        return grid, bounds

    if lt < 9.3:
        yaw = ((lt - 7.8) / 1.5) * math.tau
        render_carousel_3d(grid, yaw)
        return grid, None

    if lt < 14.8:
        seg_t, seg_dur = lt - 9.3, 5.5
        prog = _card_frame_progress(seg_t, seg_dur)
        bounds = draw_card_frame(grid, prog)
        if bounds:
            _render_card_pedestal(grid, bounds, "blue")
            if seg_t > 0.25:
                render_envelope_to_rose(grid, seg_t - 0.25, dt, seg_dur - 0.5, bounds, state.env)
        else:
            render_carousel_3d(grid, yaw=0.0)
        return grid, bounds

    if lt < 16.3:
        yaw = ((lt - 14.8) / 1.5) * math.tau
        render_carousel_3d(grid, yaw)
        return grid, None

    if lt < 21.5:
        seg_t, seg_dur = lt - 16.3, 5.2
        prog = _card_frame_progress(seg_t, seg_dur)
        bounds = draw_card_frame(grid, prog)
        if bounds:
            _render_card_pedestal(grid, bounds, "green")
            if seg_t > 0.25:
                render_heart_locket(grid, seg_t - 0.25, dt, seg_dur - 0.5, bounds, state.locket)
        else:
            render_carousel_3d(grid, yaw=0.0)
        return grid, bounds

    yaw = ((lt - 21.5) / 1.5) * math.tau
    render_carousel_3d(grid, yaw)
    return grid, None


def choose_mono_font(families: list[str] | tuple[str, ...]) -> tuple[str, int]:
    """Select Consolas if installed else Courier, using pixel sizing for High-DPI safety."""
    family = "Consolas" if "Consolas" in families else "Courier"
    return (family, -11)


class AdventCalendarApp:
    """Tkinter desktop window rendering the pooled diffed ASCII grid at ~35 FPS."""

    def __init__(self, headless_test_frames: int = 0, auto_loop: bool = True) -> None:
        self.root = tk.Tk()
        self.root.title("Advent Calendar")
        self.root.configure(bg="#000000")
        self.root.resizable(False, False)

        width = COLS * CW
        height = ROWS * CH
        self.canvas = tk.Canvas(
            self.root,
            width=width,
            height=height,
            bg="#000000",
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()

        self.font = choose_mono_font(tkfont.families(self.root))
        self.items: dict[tuple[int, int], int] = {}
        self._free_items: list[int] = []
        self.outer_border = self.canvas.create_rectangle(
            0, 0, 0, 0, outline="#3b76ff", width=2, state="hidden"
        )
        self.inner_border = self.canvas.create_rectangle(
            0, 0, 0, 0, outline="#5b94ff", width=1, state="hidden"
        )

        self.prev_grid: Grid = {}
        self.state = TimelineState()
        self.start_ts = time.perf_counter()
        self.last_ts = self.start_ts
        self.frames_rendered = 0
        self._closed = False
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if headless_test_frames > 0:
            self.root.withdraw()
            for i in range(headless_test_frames):
                self._render_step(sim_t=i * 0.85, sim_dt=0.033)
                self.root.update_idletasks()
            self._on_close()
        elif auto_loop:
            self._tick()
            self.root.mainloop()

    def _on_close(self) -> None:
        self._closed = True
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def _acquire_item(self) -> int:
        if self._free_items:
            item = self._free_items.pop()
            self.canvas.itemconfigure(item, state="normal")
            return item
        item = self.canvas.create_text(
            0, 0, text="", fill="#000000", font=self.font, anchor="center"
        )
        self.canvas.tag_lower(item, self.outer_border)
        return item

    def _render_step(self, sim_t: float | None = None, sim_dt: float | None = None) -> None:
        if sim_t is None or sim_dt is None:
            now = time.perf_counter()
            t = now - self.start_ts
            dt = clamp(now - self.last_ts, 0.0, 0.1)
            self.last_ts = now
        else:
            t, dt = sim_t, sim_dt

        new_grid, bounds = render_timeline_frame(t, dt, self.state)

        for key in self.prev_grid.keys() - new_grid.keys():
            item = self.items.pop(key, None)
            if item is not None:
                self.canvas.itemconfigure(item, text="", state="hidden")
                self._free_items.append(item)

        for key, cell in new_grid.items():
            if self.prev_grid.get(key) == cell:
                continue
            item = self.items.get(key)
            if item is None:
                item = self._acquire_item()
                self.items[key] = item
            r, c = key
            wide = unicodedata.east_asian_width(cell[0]) in ("W", "F")
            x = (c + 1) * CW if wide else c * CW + CW * 0.5
            self.canvas.coords(item, x, r * CH + CH * 0.5)
            self.canvas.itemconfigure(item, text=cell[0], fill=cell[1])

        self.prev_grid = new_grid

        if bounds is None:
            self.canvas.itemconfigure(self.outer_border, state="hidden")
            self.canvas.itemconfigure(self.inner_border, state="hidden")
        else:
            r0, c0, r1, c1 = bounds
            x0, y0 = c0 * CW, r0 * CH
            x1, y1 = (c1 + 1) * CW, (r1 + 1) * CH
            self.canvas.coords(self.outer_border, x0 - 4, y0 - 4, x1 + 4, y1 + 4)
            self.canvas.coords(self.inner_border, x0, y0, x1, y1)
            self.canvas.itemconfigure(self.outer_border, state="normal")
            self.canvas.itemconfigure(self.inner_border, state="normal")

        self.frames_rendered += 1

    def _tick(self) -> None:
        if self._closed:
            return
        try:
            self._render_step()
            self.root.after(28, self._tick)
        except tk.TclError:
            self._closed = True


def main() -> None:
    """Launch the Advent Calendar application."""
    AdventCalendarApp()


if __name__ == "__main__":
    main()
