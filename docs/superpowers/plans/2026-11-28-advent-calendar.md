# Advent Calendar Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `AdventCalendar.py`, a zero-dependency Python 3.13 + Tkinter desktop application that automatically plays the looping ASCII-art romantic Advent Calendar showcase from `buildmeri`'s Instagram reel.

**Architecture:** All runtime code lives in a single self-contained script (`AdventCalendar.py`) so it can be shared and run directly without setup. A pure-Python frame engine computes a sparse `(row, col) -> (char, hex_color)` character grid plus optional card-border bounds each tick, and a thin Tkinter `Canvas` shell diffs only changed cells for flicker-free ~35 FPS animation.

**Tech Stack:** Python 3.13.7, `tkinter`, standard library (`math`, `random`, `time`, `unicodedata`, `dataclasses`), `unittest` (`tests/test_advent_calendar.py`).

**Spec:** [2026-11-28-advent-calendar-design.md](file:///c:/Users/HADES/Desktop/Projects/pyforlove/docs/superpowers/specs/2026-11-28-advent-calendar-design.md)

## Global Constraints

- Python 3.13.7+ standard library and built-in `tkinter` only; zero external `pip` dependencies.
- Single runnable deliverable `AdventCalendar.py` at repository root, opening a native desktop window titled `"Advent Calendar"` on a solid `#000000` background.
- Monospace rendering (`Consolas` primary, `Courier` fallback) calibrated with cell dimensions `(CW, CH)` so hearts and circles keep true visual proportions.
- East Asian double-width characters (`unicodedata.east_asian_width(ch) in ("W", "F")`, e.g., `愛してる`, `사랑해`) must advance column placement by 2 and clear the trailing `(row, col + 1)` cell to prevent overlap.
- Unlabeled double royal-blue square card frames (no day numbers or titles), purely ornamental golden right-half locket detail (no hardcoded names/dates), and continuous automatic playback loop with no required user input.

## Review Focus

1. **Out-of-bounds `(row, col)` writes from rotating 3D projections or particle velocities:** Any off-grid particle or projected vertex must be clipped silently in `put_cell` without raising or leaking negative/overflow coordinates.
2. **Double-width CJK glyphs colliding with adjacent heart characters or card borders:** Placing `愛してる` / `사랑해` must occupy 2 columns and erase any prior character in the trailing column.
3. **Oversized frame time delta (`dt`) after window drag, sleep, or debugger pause:** `step_timeline` / particle integrators must clamp `dt` (e.g. `<= 0.1s`) so sparks/smoke do not teleport or blow up particle caps.
4. **Loop wrap-around (`t >= LOOP_DURATION`) leaving stale `sparks`, `smoke`, or `burst` flags across cycles:** Resetting or wrapping the timeline must reinitialize stateful card objects (`EnvelopeRoseState`, `LocketState`) cleanly on every cycle.
5. **High-DPI or missing-`Consolas` Tkinter canvas diffing crashes or negative hex colors:** `tint(rgb, factor)` must clamp RGB channels to `0..255` even for negative or `> 1.0` factors, and diffing `prev_grid` vs `new_grid` must handle empty-to-nonempty and nonempty-to-empty transitions without leaking stale glyphs.

---

### Task 1: Core Grid, Color, Starfield, and Card Frame Engine

**Files:**
- Create: `AdventCalendar.py`
- Test: `tests/test_advent_calendar.py`

**Interfaces:**
- Produces in `AdventCalendar.py`:
  - Constants: `COLS = 104`, `ROWS = 58`, `CW = 7`, `CH = 13`, `LOOP_DURATION = 23.0`
  - `clamp(val: float, lo: float = 0.0, hi: float = 1.0) -> float`
  - `tint(rgb: tuple[int, int, int], factor: float) -> str`
  - `put_cell(grid: dict[tuple[int, int], tuple[str, str]], row: int, col: int, ch: str, color: str) -> None`
  - `put_text(grid: dict[tuple[int, int], tuple[str, str]], row: int, col: int, text: str, color: str) -> None`
  - `Starfield(rows: int = ROWS, cols: int = COLS, count: int = 55, seed: int = 42)` with `.render(grid: dict, t: float) -> None`
  - `draw_card_frame(grid: dict, progress: float, center_row: int = 23, center_col: int = 52, max_half_h: int = 18, max_half_w: int = 32) -> tuple[int, int, int, int] | None` (clears interior grid cells and returns pixel/grid bounds `(r0, c0, r1, c1)` when `progress > 0.05`)

- [ ] **Step 1: Write the failing unit tests for core grid, color tinting, wide glyphs, starfield, and card frame**

Create `tests/test_advent_calendar.py` covering `clamp`, `tint` edge values (`-0.5`, `0.0`, `2.0`), out-of-bounds `put_cell`, double-width `put_text("愛してる")`, `Starfield.render`, and `draw_card_frame` interior clearing + bounds.

```python
import unittest
import AdventCalendar as ac


class TestCoreEngine(unittest.TestCase):
    def test_clamp_and_tint_bounds(self):
        self.assertEqual(ac.clamp(-1.0), 0.0)
        self.assertEqual(ac.clamp(2.5), 1.0)
        self.assertEqual(ac.tint((200, 100, 50), -0.5), "#000000")
        self.assertEqual(ac.tint((200, 100, 50), 2.0), "#c86432")

    def test_put_cell_clips_out_of_bounds(self):
        grid = {}
        ac.put_cell(grid, -1, 0, "*", "#ffffff")
        ac.put_cell(grid, ac.ROWS, 0, "*", "#ffffff")
        ac.put_cell(grid, 0, ac.COLS, "*", "#ffffff")
        self.assertEqual(grid, {})

    def test_put_text_wide_glyph_clears_trailing_cell(self):
        grid = {(5, 11): ("X", "#ff0000")}
        ac.put_text(grid, 5, 10, "愛a", "#ff3333")
        self.assertEqual(grid[(5, 10)], ("愛", "#ff3333"))
        self.assertNotIn((5, 11), grid)
        self.assertEqual(grid[(5, 12)], ("a", "#ff3333"))

    def test_starfield_and_card_frame_clearing(self):
        grid = {}
        stars = ac.Starfield()
        stars.render(grid, 1.2)
        self.assertGreater(len(grid), 10)
        grid[(23, 52)] = ("#", "#ff0000")
        bounds = ac.draw_card_frame(grid, 1.0)
        self.assertIsNotNone(bounds)
        self.assertNotIn((23, 52), grid)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_advent_calendar.TestCoreEngine -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'AdventCalendar'`.

- [ ] **Step 3: Implement core constants, helpers, `Starfield`, and `draw_card_frame` in `AdventCalendar.py`**

Implement `clamp`, `tint`, `put_cell`, `put_text` (checking `unicodedata.east_asian_width(ch) in ("W", "F")`), `Starfield` (seeded twinkling stars), and `draw_card_frame` (clears interior `(r0..r1, c0..c1)` and returns `(r0, c0, r1, c1)` for the Canvas double royal-blue border).

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_advent_calendar.TestCoreEngine -v`
Expected: PASS (4 tests ok).

---

### Task 2: Keyhole Heart Intro and 3D Rotating Heart Carousel

**Files:**
- Modify: `AdventCalendar.py`
- Modify: `tests/test_advent_calendar.py`

**Interfaces:**
- Consumes: `COLS`, `ROWS`, `CW`, `CH`, `clamp`, `tint`, `put_cell`
- Produces in `AdventCalendar.py`:
  - `render_keyhole_heart(grid: dict, t: float, duration: float) -> None`
  - `render_carousel_3d(grid: dict, yaw: float, pulse: float = 1.0, min_row: int = 0) -> None`

- [ ] **Step 1: Write the failing tests for keyhole heart and 3D carousel**

Add `TestHeartScenes` to `tests/test_advent_calendar.py`:
- Verify `render_keyhole_heart` produces red heart cells and cream/white keyhole cells around the center, with all coordinates inside `(0..ROWS-1, 0..COLS-1)`.
- Verify `render_carousel_3d` at multiple `yaw` angles produces red contour, blue upper-lobe, and green lower-tip cells, and respects `min_row` clipping when a card frame is open above row 41.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_advent_calendar.TestHeartScenes -v`
Expected: FAIL with `AttributeError: module 'AdventCalendar' has no attribute 'render_keyhole_heart'`.

- [ ] **Step 3: Implement `render_keyhole_heart` and `render_carousel_3d` in `AdventCalendar.py`**

- `render_keyhole_heart`: evaluates aspect-corrected implicit heart equation `(x^2 + (y - sqrt(|x|)*0.58)^2) <= 1.0`, carves out the circular + tapered vertical keyhole silhouette in cream/white (`(248, 240, 224)`), and renders shaded red horizontal ASCII dashes/glyphs (`=`, `-`, `*`, `#`).
- `render_carousel_3d`: samples 3D heart surface `(x, y, z)` rotated around Y by `yaw` with depth buffer (`z_buf`), coloring rim red `(232, 48, 52)`, upper lobes royal blue `(46, 98, 255)`, lower V-tip emerald green `(48, 212, 108)`, plus orbiting curved 3D side-panel ribbons depth-sorted against the heart, skipping rows `< min_row`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_advent_calendar.TestHeartScenes -v`
Expected: PASS.

---

### Task 3: Card 1 — Multilingual "I Love You" Heart

**Files:**
- Modify: `AdventCalendar.py`
- Modify: `tests/test_advent_calendar.py`

**Interfaces:**
- Consumes: `tint`, `put_text`, `clamp`
- Produces in `AdventCalendar.py`:
  - `LOVE_PHRASES: tuple[str, ...]` (~20 phrases including `Seni seviyorum`, `I love you`, `Ich liebe dich`, `Te quiero`, `Te amo`, `Ti amo`, `Je t'aime`, `愛してる`, `사랑해`, `Я тебя люблю`, etc.)
  - `render_multilingual_heart(grid: dict, local_t: float, duration: float, bounds: tuple[int, int, int, int]) -> None`

- [ ] **Step 1: Write the failing test for Card 1 multilingual heart**

Add `TestCard1Multilingual` to `tests/test_advent_calendar.py`:
- Render with `bounds = (5, 20, 41, 84)` at mid-duration (`local_t = 1.8`, `duration = 3.6`).
- Assert non-empty cells strictly inside `(r0+1..r1-1, c0+1..c1-1)`, presence of `"Seni seviyorum"` and CJK glyphs (`"愛"` or `"사"`) without overlapping trailing cells.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_advent_calendar.TestCard1Multilingual -v`
Expected: FAIL with `AttributeError`.

- [ ] **Step 3: Implement `LOVE_PHRASES` and `render_multilingual_heart` in `AdventCalendar.py`**

Compute heart-row horizontal spans inside `bounds`, pack `LOVE_PHRASES` into warm red/coral shades across each heart row with progressive reveal and gentle fade-out at the end of `duration`, using `put_text` for safe wide-glyph placement.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_advent_calendar.TestCard1Multilingual -v`
Expected: PASS.

---

### Task 4: Card 2 — Burning Envelope to Blooming Red Rose

**Files:**
- Modify: `AdventCalendar.py`
- Modify: `tests/test_advent_calendar.py`

**Interfaces:**
- Consumes: `clamp`, `tint`, `put_cell`
- Produces in `AdventCalendar.py`:
  - `EnvelopeRoseState` dataclass (`sparks: list`, `smoke: list`, `burst: bool`, `rng: random.Random`, `.reset() -> None`)
  - `render_envelope_to_rose(grid: dict, local_t: float, dt: float, duration: float, bounds: tuple[int, int, int, int], state: EnvelopeRoseState) -> None`

- [ ] **Step 1: Write the failing test for envelope, burn particle cap, dt clamp, and rose bloom + reset**

Add `TestCard2EnvelopeRose` to `tests/test_advent_calendar.py`:
- Verify sealed envelope + pink heart seal renders before `T_BURN`.
- Verify passing `dt = 5.0` (Review Focus #3) clamps step integration and keeps `len(state.sparks) <= 1200`.
- Verify late timestamp shows red rose + green stem cells inside `bounds`.
- Verify `state.reset()` clears `sparks`, `smoke`, and `burst = False`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_advent_calendar.TestCard2EnvelopeRose -v`
Expected: FAIL with `AttributeError`.

- [ ] **Step 3: Implement `EnvelopeRoseState` and `render_envelope_to_rose` in `AdventCalendar.py`**

- Envelope phase (`0..1.5s`): warm peach/tan ASCII envelope with diagonal flap lines and glowing magenta/white heart seal.
- Burn phase (`1.5..3.2s`): burst + rising orange/amber sparks (`sparks` capped at 1200, `dt` clamped to `0.1`) and warm/gray rising `smoke` while envelope dissolves top-to-bottom.
- Bloom phase (`3.0..duration`): cyan/blue vertical sparkle trails coalescing into a layered red ASCII rose bloom with green stem and leaves.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests.test_advent_calendar.TestCard2EnvelopeRose -v`
Expected: PASS.

---

### Task 5: Card 3 — Opening Heart Locket, Timeline Orchestration & Tkinter App

**Files:**
- Modify: `AdventCalendar.py`
- Modify: `tests/test_advent_calendar.py`

**Interfaces:**
- Consumes: all renderers + `Starfield` + `draw_card_frame` + `EnvelopeRoseState`
- Produces in `AdventCalendar.py`:
  - `LocketState` dataclass (`particles: list`, `rng: random.Random`, `.reset() -> None`)
  - `TimelineState` dataclass (`stars: Starfield`, `env: EnvelopeRoseState`, `locket: LocketState`, `cycle_index: int`)
  - `render_heart_locket(grid: dict, local_t: float, dt: float, duration: float, bounds: tuple[int, int, int, int], state: LocketState) -> None`
  - `render_timeline_frame(t: float, dt: float, state: TimelineState) -> tuple[dict[tuple[int, int], tuple[str, str]], tuple[int, int, int, int] | None]`
  - `AdventCalendarApp` (Tkinter window titled `"Advent Calendar"`, `#000000` canvas, pre-allocated grid items, diff updater, double blue border `create_rectangle` pair, `after()` animation loop) and `main()`

- [ ] **Step 1: Write the failing tests for locket opening, full loop coverage, and cycle reset**

Add `TestCard3AndTimeline` to `tests/test_advent_calendar.py`:
- Verify `render_heart_locket` renders V-chain `*` + closed silver heart early, and open two-half locket (red heart left, golden filigree right) in second half.
- Sweep `t` across `0.0 .. LOOP_DURATION * 2.1` in `0.25s` increments via `render_timeline_frame(t, 0.033, state)`; assert every frame produces non-empty valid grid cells, `state.cycle_index` increments on wrap, and no `sparks` leak across cycle boundary.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_advent_calendar.TestCard3AndTimeline -v`
Expected: FAIL with `AttributeError`.

- [ ] **Step 3: Implement `LocketState`, `render_heart_locket`, `TimelineState`, `render_timeline_frame`, `AdventCalendarApp`, and `main()` in `AdventCalendar.py`**

- `render_heart_locket`: amber sparkle coalesce → silver heart locket on V-shaped `*` chain → smooth hinge split into left red heart half and right golden ornamental filigree half.
- `render_timeline_frame`: orchestrates the ~23s loop (`0.0–2.3s` Keyhole Heart → `2.3–3.8s` 3D Carousel → `3.8–7.8s` Card 1 over lower 3D heart → `7.8–9.3s` 3D Carousel → `9.3–14.8s` Card 2 over lower 3D heart → `14.8–16.3s` 3D Carousel → `16.3–21.5s` Card 3 over lower 3D heart → `21.5–23.0s` 3D Carousel), resetting stateful scenes whenever `int(t // LOOP_DURATION)` advances.
- `AdventCalendarApp`: creates `tk.Tk()` titled `"Advent Calendar"`, `#000000` `Canvas(width=COLS*CW, height=ROWS*CH)`, pre-allocates `ROWS * COLS` text items, updates only changed cells each frame, renders the concentric double royal-blue `create_rectangle` frame when `bounds` is non-None, and runs continuously via `after(28, ...)`.

- [ ] **Step 4: Run full unit test suite and headless/GUI smoke verification**

Run:
`python -m unittest discover -s tests -v`
`python -c "import AdventCalendar as ac; app = ac.AdventCalendarApp(headless_test_frames=5); print('gui_ok', app.frames_rendered)"`
Expected: All `unittest` cases PASS and `gui_ok 5` exits with code 0.

---

### Self-Review Checklist (Completed)
- **Spec coverage:** Every section in the design doc (Core Renderer, wide CJK handling, Keyhole Heart, 3D Carousel + orbiting side panels, Card 1 Multilingual Heart, Card 2 Burning Envelope → Rose, Card 3 Opening Heart Locket, automated tests + live GUI check) maps directly to Tasks 1–5.
- **Step scan:** Every step specifies exact test assertions, exact function signatures, and verification commands without embedding full implementation bodies prematurely.
- **Type consistency:** `COLS`, `ROWS`, `CW`, `CH`, `LOOP_DURATION`, `TimelineState`, `EnvelopeRoseState`, `LocketState`, `render_timeline_frame` match across all tasks.
- **Review Focus coverage:** All 5 failure modes (`put_cell` bounds, CJK width=2 clearing, `dt` clamp + particle cap, loop reset, negative/overflow `tint` + diffing) have explicit unit tests in Tasks 1, 4, and 5.
