import unittest
import unicodedata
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
        ac.put_text(grid, 5, 11, "x", "#00ff00")
        self.assertNotIn((5, 10), grid)
        self.assertEqual(grid[(5, 11)], ("x", "#00ff00"))

    def test_starfield_and_card_frame_clearing(self):
        grid = {}
        stars = ac.Starfield()
        stars.render(grid, 1.2)
        self.assertGreater(len(grid), 10)
        grid[(23, 52)] = ("#", "#ff0000")
        bounds = ac.draw_card_frame(grid, 1.0)
        self.assertIsNotNone(bounds)
        self.assertNotIn((23, 52), grid)


def _parse_hex(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


class TestHeartScenes(unittest.TestCase):
    def test_keyhole_heart_renders_red_heart_and_cream_keyhole(self):
        grid = {}
        ac.render_keyhole_heart(grid, 1.0, 2.3)
        self.assertGreater(len(grid), 200)
        red_cells = 0
        cream_center = 0
        for (r, c), (_, color) in grid.items():
            self.assertTrue(0 <= r < ac.ROWS and 0 <= c < ac.COLS)
            rr, gg, bb = _parse_hex(color)
            if rr > 150 and gg < 90:
                red_cells += 1
            if 18 <= r <= 54 and 54 <= c <= 82 and rr > 190 and gg > 180 and bb > 160:
                cream_center += 1
        self.assertGreater(red_cells, 100)
        self.assertGreater(cream_center, 20)
        chars = {ch for ch, _ in grid.values()}
        self.assertIn("M", chars)
        self.assertNotIn("A", chars)

    def test_carousel_3d_renders_tricolor_heart_and_clips_min_row(self):
        grid = {}
        ac.render_carousel_3d(grid, yaw=0.35)
        reds = blues = greens = 0
        for (r, c), (_, color) in grid.items():
            self.assertTrue(0 <= r < ac.ROWS and 0 <= c < ac.COLS)
            rr, gg, bb = _parse_hex(color)
            if rr > 150 and gg < 90 and bb < 90:
                reds += 1
            elif bb > 150 and rr < 95:
                blues += 1
            elif gg > 140 and rr < 95:
                greens += 1
        self.assertGreater(reds, 30)
        self.assertGreater(blues, 30)
        self.assertGreater(greens, 20)

        clipped = {}
        ac.render_carousel_3d(clipped, yaw=0.0, min_row=53, show_panels=False)
        self.assertGreater(len(clipped), 20)
        self.assertTrue(all(r >= 53 for r, _ in clipped))


class TestCard1Multilingual(unittest.TestCase):
    def test_multilingual_heart_inside_bounds_and_cjk_safe(self):
        self.assertGreaterEqual(len(ac.LOVE_PHRASES), 18)
        self.assertIn("Seni seviyorum", ac.LOVE_PHRASES)
        self.assertIn("愛してる", ac.LOVE_PHRASES)

        grid = {}
        bounds = (6, 25, 52, 111)
        ac.render_multilingual_heart(grid, 1.8, 3.6, bounds)
        self.assertGreater(len(grid), 80)

        r0, c0, r1, c1 = bounds
        for r, c in grid:
            self.assertTrue(r0 < r < r1 and c0 < c < c1)

        all_chars = "".join(ch for ch, _ in grid.values())
        self.assertIn("Seni", all_chars)
        self.assertIn("愛", all_chars)
        for (r, c), (ch, _) in grid.items():
            if unicodedata.east_asian_width(ch) in ("W", "F"):
                self.assertNotIn((r, c + 1), grid)

        # Every contiguous horizontal token on each row must be a full LOVE_PHRASES entry
        found_phrases: list[str] = []
        for r in range(r0 + 1, r1):
            chars: list[str] = []
            c = c0 + 1
            while c < c1:
                cell = grid.get((r, c))
                if cell is None:
                    chars.append(" ")
                    c += 1
                else:
                    ch = cell[0]
                    chars.append(ch)
                    c += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
            tokens = [tok.strip() for tok in "".join(chars).split("  ") if tok.strip()]
            for tok in tokens:
                self.assertIn(tok, ac.LOVE_PHRASES, f"Truncated/unknown phrase: {tok!r}")
                found_phrases.append(tok)
        self.assertIn("Seni seviyorum", found_phrases)
        self.assertIn("I love you", found_phrases)
        self.assertIn("愛してる", found_phrases)


class TestCard2EnvelopeRose(unittest.TestCase):
    def test_envelope_burn_particle_cap_and_rose_bloom(self):
        bounds = (6, 25, 52, 111)
        state = ac.EnvelopeRoseState()

        # Phase A: Sealed envelope + pink heart seal
        g_env = {}
        ac.render_envelope_to_rose(g_env, 0.6, 0.033, 5.5, bounds, state)
        self.assertGreater(len(g_env), 150)
        self.assertFalse(state.burst)
        pink_seal = sum(
            1 for (_, col) in g_env.values()
            if _parse_hex(col)[0] > 170 and _parse_hex(col)[2] > 140
        )
        self.assertGreater(pink_seal, 3)

        # Phase B: Burn trigger with oversized dt (clamped) and particle cap
        g_burn = {}
        ac.render_envelope_to_rose(g_burn, 2.0, 5.0, 5.5, bounds, state)
        self.assertTrue(state.burst)
        self.assertLessEqual(len(state.sparks), 1200)
        self.assertGreater(len(g_burn), 50)

        # Phase C: Red rose + green stem bloom
        g_rose = {}
        ac.render_envelope_to_rose(g_rose, 4.6, 0.033, 5.5, bounds, state)
        r0, c0, r1, c1 = bounds
        reds = greens = 0
        for (r, c), (_, col) in g_rose.items():
            self.assertTrue(r0 < r < r1 and c0 < c < c1)
            rr, gg, bb = _parse_hex(col)
            if rr > 150 and gg < 90:
                reds += 1
            elif gg > 130 and rr < 95:
                greens += 1
        self.assertGreater(reds, 35)
        self.assertGreater(greens, 20)

        state.reset()
        self.assertEqual(state.sparks, [])
        self.assertEqual(state.smoke, [])
        self.assertFalse(state.burst)


class TestCard3AndTimeline(unittest.TestCase):
    def test_heart_locket_closed_and_open_halves(self):
        bounds = (6, 25, 52, 111)
        state = ac.LocketState()

        g_closed = {}
        ac.render_heart_locket(g_closed, 1.4, 0.033, 5.2, bounds, state)
        chain_stars = sum(1 for (r, _), (ch, _) in g_closed.items() if r < 24 and ch == "*")
        silver = sum(
            1 for (_, col) in g_closed.values()
            if _parse_hex(col)[0] > 180 and _parse_hex(col)[1] > 180 and _parse_hex(col)[2] > 180
        )
        self.assertGreaterEqual(chain_stars, 6)
        self.assertGreater(silver, 30)

        g_open = {}
        ac.render_heart_locket(g_open, 4.0, 0.033, 5.2, bounds, state)
        r0, c0, r1, c1 = bounds
        mid_c = (c0 + c1) // 2
        left_red = right_gold = 0
        for (r, c), (_, col) in g_open.items():
            self.assertTrue(r0 < r < r1 and c0 < c < c1)
            rr, gg, bb = _parse_hex(col)
            if c < mid_c and rr > 160 and gg < 80:
                left_red += 1
            elif c > mid_c and rr > 180 and gg > 130 and bb < 120:
                right_gold += 1
        self.assertGreater(left_red, 15)
        self.assertGreater(right_gold, 15)

    def test_timeline_full_loop_and_cycle_reset(self):
        state = ac.TimelineState()
        saw_card_frame = False
        saw_carousel_only = False
        checked_reset = False

        t = 0.0
        while t <= ac.LOOP_DURATION * 2.1:
            grid, card_bounds = ac.render_timeline_frame(t, 0.033, state)
            self.assertGreater(len(grid), 30)
            for r, c in grid:
                self.assertTrue(0 <= r < ac.ROWS and 0 <= c < ac.COLS)
            if card_bounds is not None:
                saw_card_frame = True
            else:
                saw_carousel_only = True
            if t > ac.LOOP_DURATION and not checked_reset:
                self.assertEqual(state.cycle_index, 1)
                self.assertFalse(state.env.burst)
                self.assertEqual(state.env.sparks, [])
                self.assertEqual(state.env.smoke, [])
                checked_reset = True
            t += 0.25

        self.assertTrue(saw_card_frame)
        self.assertTrue(saw_carousel_only)
        self.assertEqual(state.cycle_index, 2)


class TestTkinterAppAndFont(unittest.TestCase):
    def test_choose_mono_font_prefers_consolas_and_falls_back_to_courier(self):
        self.assertEqual(ac.choose_mono_font(["Arial", "Consolas", "Courier"]), ("Consolas", -11))
        self.assertEqual(ac.choose_mono_font(["Arial", "DejaVu Sans"]), ("Courier", -11))

    def test_app_render_step_diffs_cells_centers_wide_glyphs_and_toggles_borders(self):
        app = ac.AdventCalendarApp(auto_loop=False)
        try:
            app.root.withdraw()
            # Carousel frame: borders hidden
            app._render_step(sim_t=2.7, sim_dt=0.033)
            self.assertEqual(app.canvas.itemcget(app.outer_border, "state"), "hidden")
            self.assertEqual(app.canvas.itemcget(app.inner_border, "state"), "hidden")
            prev_keys = set(app.prev_grid.keys())

            # Card 1 frame: borders visible, CJK wide glyph centered across 2 columns
            app._render_step(sim_t=5.8, sim_dt=0.033)
            self.assertEqual(app.canvas.itemcget(app.outer_border, "state"), "normal")
            self.assertEqual(app.canvas.itemcget(app.inner_border, "state"), "normal")
            wide_keys = [
                (r, c)
                for (r, c), (ch, _) in app.prev_grid.items()
                if unicodedata.east_asian_width(ch) in ("W", "F")
            ]
            self.assertGreater(len(wide_keys), 0)
            wr, wc = wide_keys[0]
            cx, _ = app.canvas.coords(app.items[(wr, wc)])
            self.assertAlmostEqual(cx, (wc + 1) * ac.CW, places=1)

            # Back to carousel: borders hidden again, removed cells recycled to pool
            app._render_step(sim_t=8.2, sim_dt=0.033)
            self.assertEqual(app.canvas.itemcget(app.outer_border, "state"), "hidden")
            removed = prev_keys - set(app.prev_grid.keys())
            if removed:
                rk = next(iter(removed))
                self.assertNotIn(rk, app.items)
        finally:
            app._on_close()


if __name__ == "__main__":
    unittest.main()
