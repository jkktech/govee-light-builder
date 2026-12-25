import datetime as dt
import json
import time
import unittest
from unittest import mock

from goveelights.effects import EFFECTS
from goveelights.effects_ext import night_sky as ns
from goveelights.fx import Ctx
from goveelights.scene import Scene

from test_rack import house, valid

NAMES = ("starry_night",)
PRESETS = ("starry-night", "starry-night-sleigh")


def step(name, L, idx, P, st, t, d):
    return EFFECTS[name].fn(t, Ctx(L, idx, t, d), P, st)


def run(name, L, target="all", params=None, frames=40, dt_=0.05, t0=0.0, state=None):
    P = EFFECTS[name].resolve(params or {})
    idx = L.indices(target) if isinstance(target, str) else target
    st = {} if state is None else state
    out = None
    for k in range(frames):
        out = step(name, L, idx, P, st, t0 + k * dt_, 0.0 if k == 0 else dt_)
    return out, st


def lum(c):
    return max(c)


class RegistrationTests(unittest.TestCase):
    def test_registered(self):
        labels = {"starry_night": "Starry night"}
        for n in NAMES:
            e = EFFECTS[n]
            self.assertTrue(e.frame)
            self.assertEqual(e.group, "Scenes")
            self.assertEqual(e.label, labels[n])
            self.assertTrue(e.description)
            for p in e.params:
                self.assertTrue(p.label, (n, p.name))
                self.assertTrue(p.help or p.kind in ("color", "number", "int", "colors", "choice"), (n, p.name))

    def test_presets_load_and_render(self):
        L = house()
        for pid in PRESETS:
            with open(f"presets/{pid}.json", encoding="utf-8") as f:
                sc = Scene.from_dict(json.load(f))
            for k in range(30):
                valid(self, sc.render(k * 0.1, L), L.n)


class RobustnessTests(unittest.TestCase):
    def setUp(self):
        self.L = house()

    def test_targets_and_outside_dark(self):
        L = self.L
        targets = ["all", "Eaves", "Peak", "Accent", "Porch", "Whole front", "Whole front gable",
                   "Front gable outline", "Flat eaves", "Zigzag top half", "Garage peak",
                   [5], [], [204, 205], [9999, -3]]
        for n in NAMES:
            for tg in targets:
                idx = L.indices(tg) if isinstance(tg, str) else tg
                cols, _ = run(n, L, idx, frames=30, dt_=0.3)
                valid(self, cols, L.n)
                s = set(idx)
                self.assertTrue(all(max(c) == 0 for i, c in enumerate(cols) if i not in s), (n, tg))

    def test_param_extremes_and_choices(self):
        L = self.L
        for n in NAMES:
            eff = EFFECTS[n]
            for pick in ("min", "max"):
                params = {}
                for p in eff.params:
                    if p.kind in ("number", "int"):
                        params[p.name] = getattr(p, pick)
                    elif p.kind == "choice":
                        params[p.name] = p.options[0 if pick == "min" else -1]
                    elif p.kind == "colors":
                        params[p.name] = [] if pick == "min" else ["#000000"]
                cols, _ = run(n, L, "all", params, frames=80, dt_=0.1)
                valid(self, cols, L.n)
            for p in eff.params:
                if p.kind == "choice":
                    for o in p.options:
                        cols, _ = run(n, L, L.indices(["Whole front gable", "Porch"]), {p.name: o}, frames=40, dt_=0.2)
                        valid(self, cols, L.n)

    def test_dt_zero_huge_negative_and_clock_jumps(self):
        L = self.L
        idx = L.indices("all")
        for n in NAMES:
            P = EFFECTS[n].resolve({})
            st = {}
            for t, d in [(0, 0), (0, 0), (1, 5.0), (1.1, -1.0), (1.2, float("nan")), (500, 0.05),
                         (3, 0.05), (3.05, 0.05), (1e6, 0.05), (1e6 + 0.05, 0.05), (1e6 + 400, 0.05)]:
                valid(self, step(n, L, idx, P, st, t, d), L.n)

    def test_deterministic(self):
        L = self.L
        for n in NAMES:
            a, _ = run(n, L, "all", frames=300, dt_=0.05)
            b, _ = run(n, L, "all", frames=300, dt_=0.05)
            self.assertEqual(a, b, n)

    def test_bounded_state(self):
        L = self.L
        idx = L.indices("all")
        P = EFFECTS["starry_night"].resolve({"shooting_every": 1, "doubles": 1, "tail": 30, "shooting_speed": 10})
        st = {}
        for k in range(3000):
            step("starry_night", L, idx, P, st, k * 0.1, 0.1 if k else 0.0)
            self.assertLessEqual(len(st["meteors"]), ns.SN_MAX_METEORS)

    def test_speed_under_budget(self):
        L = self.L
        for n, tg, params in (("starry_night", "all", {"shooting_every": 2, "doubles": 1}),):
            idx = L.indices(tg)
            P = EFFECTS[n].resolve(params)
            st, ms = {}, []
            for k in range(600):
                t0 = time.perf_counter()
                step(n, L, idx, P, st, k * 0.05, 0.05 if k else 0.0)
                ms.append((time.perf_counter() - t0) * 1000)
            self.assertLess(sum(ms) / len(ms), 8.0, n)


class StarryNightTests(unittest.TestCase):
    def setUp(self):
        self.L = house()

    def test_blue_sky_and_sparse_stars(self):
        L = self.L
        idx = L.indices("all")
        cols, st = run("starry_night", L, idx, {"shooting_every": 0}, frames=20)
        stars = st["stars"]
        self.assertTrue(0.05 * len(idx) < len(stars) < 0.25 * len(idx))
        self.assertFalse(any(i + 1 in stars for i in stars))          # never two neighbours
        sky = [cols[i] for i in idx if i not in stars]
        self.assertTrue(all(c[2] > c[0] and c[2] > c[1] and c[2] > 0.15 for c in sky))   # blue, not off
        self.assertTrue(any(min(cols[i]) > 0.3 for i in stars))      # stars read white-ish

    def test_stars_twinkle_at_different_rates(self):
        L = self.L
        idx = L.indices("all")
        P = EFFECTS["starry_night"].resolve({"shooting_every": 0})
        st = {}
        series = {}
        for k in range(200):
            cols = step("starry_night", L, idx, P, st, k * 0.05, 0.05 if k else 0.0)
            for i in st["stars"]:
                series.setdefault(i, []).append(lum(cols[i]))
        moving = [i for i, s in series.items() if max(s) - min(s) > 0.1]
        self.assertGreater(len(moving), len(series) // 3)
        self.assertGreater(len({round(r[0], 3) for r in st["stars"].values()}), 5)

    def test_shooting_star_streaks_along_the_top(self):
        L = self.L
        idx = L.indices("all")
        P = EFFECTS["starry_night"].resolve({"shooting_every": 4, "doubles": 0, "twinkle": 0, "stars": 0})
        st = {}
        base = step("starry_night", L, idx, P, st, 0.0, 0.0)
        heads, eaves = [], set(L.indices("Eaves"))
        for k in range(1, 400):
            t = k * 0.05
            cols = step("starry_night", L, idx, P, st, t, 0.05)
            hot = [i for i in idx if lum(cols[i]) > lum(base[i]) + 0.4]
            if hot:
                self.assertTrue(set(hot) <= eaves, hot)                # on the roofline, not the zigzag
                heads.append((t, max(hot, key=lambda i: lum(cols[i]))))
        self.assertTrue(heads)
        # several shooting stars in 20 s, each moving along a streak
        self.assertGreaterEqual(len({round(t) for t, _ in heads}), 3)
        # the first starts near a gable apex (the highest bulbs)
        first = heads[0][1]
        self.assertGreater(L.pixels[first].y, 2.0)

    def test_modulating_stars_keeps_shooting_stars(self):
        """An LFO on 'Stars' changes it every frame: that must not wipe the shooting stars."""
        import math
        L = self.L
        idx = L.indices("all")
        base = EFFECTS["starry_night"].resolve({"shooting_every": 2, "doubles": 0, "twinkle": 0})
        st, hot = {}, 0
        eaves = L.indices("Eaves")
        for k in range(200):
            t = k * 0.05
            P = dict(base, stars=0.14 + 0.05 * math.sin(t))
            cols = step("starry_night", L, idx, P, st, t, 0.05 if k else 0.0)
            if any(min(cols[i]) > 0.8 and i not in st["stars"] for i in eaves):
                hot += 1
        self.assertGreater(hot, 10)

    def test_shooting_star_has_a_pale_fading_tail(self):
        L = self.L
        idx = L.indices("all")
        P = EFFECTS["starry_night"].resolve({"shooting_every": 4, "doubles": 0, "twinkle": 0, "stars": 0})
        st, best = {}, None
        for k in range(200):
            t = k * 0.04
            cols = step("starry_night", L, idx, P, st, t, 0.04 if k else 0.0)
            for m in st["meteors"]:
                x = (t - m["t0"]) * m["v"]
                if 6 < x < 10 and best is None:
                    pth = st["tracks"][m["k"]][0]
                    best = (cols, pth, m["s0"] + m["dir"] * x, m["dir"])
        self.assertIsNotNone(best)
        cols, pth, sh, d = best
        sky = sum(cols[idx[0]]) / 3 + 0.02
        # bulbs 1..4 behind the head: brighter than the sky, fading, and pale (not blue)
        behind = []
        for back in (1, 2, 3, 4):
            j = min(range(len(pth.s)), key=lambda j: abs(pth.s[j] - (sh - d * back)))
            behind.append(cols[pth.order[j]])
        lums = [0.3 * c[0] + 0.6 * c[1] + 0.1 * c[2] for c in behind]
        self.assertTrue(all(a >= b - 0.02 for a, b in zip(lums, lums[1:])), lums)
        self.assertGreater(lums[3], 3 * (0.3 * cols[idx[0]][0] + 0.6 * cols[idx[0]][1] + 0.1 * cols[idx[0]][2]))
        self.assertGreater(min(behind[2]), 0.25, (behind, sky))

    def test_none_when_disabled(self):
        L = self.L
        _, st = run("starry_night", L, "all", {"shooting_every": 0}, frames=400, dt_=0.1)
        self.assertEqual(st["meteors"], [])

    def test_peak_only_falls_back_to_top_row(self):
        L = self.L
        idx = L.indices("Peak")
        _, st = run("starry_night", L, idx, {"shooting_every": 1}, frames=5)
        self.assertTrue(st["tracks"])
        self.assertTrue(set(st["tracks"][0][0].order) <= set(idx))


if __name__ == "__main__":
    unittest.main()
