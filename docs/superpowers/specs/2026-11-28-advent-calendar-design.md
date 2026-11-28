# Advent Calendar — Design Document

**Date:** 2026-11-28  
**Project:** `pyforlove` (`AdventCalendar.py`)  
**Approach:** Pure Python 3.13 + Tkinter (`Canvas` diff-based ASCII cell renderer)

---

## 1. Intent & Why

Create a romantic, automatically looping desktop gift application in Python for the user's partner (`sevgili`). The application faithfully reproduces the visual look, atmosphere, and animated sequence of `buildmeri`'s *"Advent Calendar" with Python* Instagram reel: a retro terminal-style ASCII art showcase running inside a native Windows window titled `Advent Calendar`.

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- **Faithful visual reproduction:** Match the reel's dark starry canvas, double royal-blue framed card windows, 3D rotating multicolored ASCII heart carousel, and all animated surprise scenes in the exact automatic loop.
- **Zero external dependencies:** Run out-of-the-box with Python 3.13 standard library (`tkinter`, `math`, `random`, `time`) so the single `AdventCalendar.py` file is effortless to run and share.
- **Smooth real-time animation:** Maintain smooth animation (~30–40 FPS) using sparse/diff-based `Canvas` cell updates (updating only cells whose character or color changed between frames).
- **Automatic continuous playback:** Open directly into the animation and loop seamlessly without requiring user clicks or keyboard input.

### Non-Goals
- Interactive clickable numbered Advent Calendar doors/tiles.
- Background music or audio playback (Tkinter has no native MP3/streaming audio without external dependencies).
- Custom per-user text entry UI, web server, or network features.

### Anti-Goals
- Clearing and recreating thousands of `Canvas` items every frame (causes severe flicker and frame drops).
- Requiring `pip install` packages like `pygame` or `numpy` for the recipient to run `AdventCalendar.py`.
- Distorted aspect ratio where hearts or circles appear squashed vertically/horizontally due to ignoring monospace glyph width/height (`CW` vs `CH`).

## 3. Constraints

- **Runtime:** Python 3.13.7+ on Windows (`tkinter` verified available).
- **Window:** Native `tkinter.Tk` window titled `"Advent Calendar"`, non-resizable or centered fixed-aspect canvas, solid `#000000` background.
- **Typography:** Monospace font (`Consolas` primary, `Courier` fallback) sized so cell dimensions `(CW, CH)` map cleanly to a proportional 2D/3D coordinate system.
- **Deliverable layout:** Main runnable script at `AdventCalendar.py` in repository root, accompanied by automated non-GUI verification tests in `tests/test_advent_calendar.py`.

## 4. Approaches Considered

1. **Pure Python + Tkinter (`Canvas` sparse/diff cell grid) — Selected**
   - Uses built-in `tkinter` only. Pre-allocates or manages a `(row, col)` character grid and updates only changed cells each tick via `canvas.itemconfig`.
   - Trade-off: Slightly less raw pixel-blitting throughput than Pygame, mitigated cleanly by grid diffing; wins decisively on zero dependencies and ease of sending to a partner.
2. **Python + Pygame — Rejected**
   - Strong 60 FPS surface rendering and optional audio, but requires external `pygame` installation on any machine running the `.py` file.

## 5. Architecture & Visual Sequence

### Core Renderer (`AsciiCanvas` / Grid Engine)
- Maintains a logical grid of `ROWS x COLS` (dense enough for readable multilingual phrases inside Card 1 while preserving clean 30–40 FPS diff updates, e.g. ~100–110 cols × ~56–64 rows at ~9–10 pt monospace) and cell geometry `CW, CH`.
- Each frame builds a `new_grid: dict[tuple[int, int], tuple[str, str]]` mapping `(row, col) -> (char, hex_color)`.
- **Wide-glyph handling:** When placing text containing double-width East Asian characters (`unicodedata.east_asian_width(ch) in ("W", "F")`, e.g., `愛してる`, `사랑해`), advance the column cursor by 2 and skip/clear the trailing `(row, col + 1)` cell so fallback glyphs never collide or overlap neighboring characters.
- Diffs `new_grid` against `prev_grid`:
  - Only cells that were added, removed, or changed `(char, color)` invoke `canvas.itemconfigure(...)`.
- Provides helper utilities:
  - `tint(rgb, scale)` / `clamp(x)` for shading, fade-in/fade-out, ember cooling, and depth fog.
  - Persistent twinkling background starfield rendered behind active scenes.
  - 3D projection helpers (`project_3d`) and double-bordered royal-blue card frame renderer (`draw_card_frame`) that expands/shrinks smoothly above the lower portion of the 3D heart. Frame borders are completely unlabeled (no Advent day numbers or titles, matching the reel).

### Automatic Scene Sequence (~22–24s Loop)
1. **Keyhole Heart Intro:**
   - Large red ASCII heart centered on the black starry background with a cream/white keyhole silhouette cut out of its center.
   - Gently shimmers/pulses, then morphs/spins into the 3D heart carousel.
2. **3D Rotating Heart Carousel (Hub & Transition):**
   - 3D volumetric ASCII heart rotating smoothly around its vertical axis: red outer contour, royal-blue upper lobes, emerald-green lower V-tip, flanked by separate curved 3D perspective side-panel ribbons/cards orbiting on the left and right edges (depth-sorted against the heart).
   - Used as the transition bridge between every card; pauses facing forward as an unlabeled double-blue-bordered card frame opens from its center (leaving the lower section of the 3D heart visible beneath the card, matching the reel).
3. **Card 1 — Multilingual "I Love You" Heart:**
   - Double royal-blue square frame expands open (unlabeled).
   - Phrases for "I love you" in ~20 languages (including *Seni seviyorum*, *I love you*, *Ich liebe dich*, *Te quiero*, *Te amo*, *Ti amo*, *Je t'aime*, *愛してる*, *사랑해*, *Я тебя люблю*, *Ik hou van jou*, *Eu te amo*, *Kocham cię*, *Jeg elsker dig*, etc.) render simultaneously in warm red/coral ASCII positions forming a heart shape, hold, then fade/clear as the frame closes back into the 3D carousel.
4. **Card 2 — Burning Envelope → Blooming Red Rose:**
   - Double royal-blue frame opens; a warm peach/tan ASCII envelope draws in with a glowing pink/white heart seal at the center flap.
   - At burn trigger (`T_BURN`), the envelope ignites with particle-simulated orange/amber sparks (`sparks`) and rising gray/warm smoke (`smoke`) until consumed.
   - Out of cyan/blue vertical sparkle trails, a red ASCII rose with layered petals and a green stem/leaves blooms into view, holds, and returns to the 3D carousel.
5. **Card 3 — Opening Heart Locket:**
   - Double royal-blue frame opens; warm amber sparkle particles coalesce into a silver/white ASCII heart locket suspended from a V-shaped `*` chain attached to the top border.
   - The locket hinges smoothly open into two halves: left half displays a glowing red ASCII heart, right half displays purely decorative golden/cream ornamental detail (no hardcoded personal name or date, matching the reel).
   - Closes/clears and rotates through the 3D heart carousel back to the beginning of the loop.

## 6. Verification Strategy

- Automated `unittest` suite (`tests/test_advent_calendar.py`) verifies:
  - Color/math helpers (`clamp`, `tint`, 3D rotation/projection bounds).
  - Every scene function (`keyhole_heart`, `carousel_3d`, `multilingual_heart`, `envelope_to_rose`, `heart_locket`) produces non-empty valid `(row, col)` cells within `0 <= row < ROWS` and `0 <= col < COLS` across sampled timestamps `t` without exceptions.
  - Full timeline loop transitions cleanly across the entire cycle duration.
- Live GUI verification run via Python (`AdventCalendar.py` smoke-launched to confirm clean window creation and frame loop without Tkinter/runtime errors).

## 7. Left to the Builder

- Exact ASCII character density ramps, font point size, and `ROWS x COLS` dimensions tuned for Windows `Consolas` proportions.
- Exact parametric heart/rose/locket geometry and per-scene sub-second timings/easing curves to visually match the reel's pacing.
- Color hex values for red, royal blue, emerald green, peach/tan, ember orange, cyan sparkles, and silver/gold locket tones.
