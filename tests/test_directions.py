"""Every direction an effect can run in has its opposite ("x-" is right to left), for every effect that has directions."""
import math
import unittest

from goveelights.effects import AXES, EFFECTS
from goveelights.layout import Layout, Run
from goveelights.scene import Scene

L = Layout([Run(mac="a", name="A", count=21, geometry=[[0, 0, 0], [10, 10, 8], [20, 20, 0]])])


def frames(effect, axis, **params):
    s = Scene.from_dict({"layers": [{"effect": effect, "params": {"axis": axis, **params}}]})
    return [s.render(k * .1, L) for k in range(12)]


class Directions(unittest.TestCase):
    def test_a_dot_runs_that_way(self):
        def path(axis):
            fs = frames("chase", axis, spacing=60, size=1, speed=8)
            return [max(range(21), key=lambda i: sum(f[i])) for f in fs if max(sum(c) for c in f) > .5]
        self.assertGreater(path("x")[-1], path("x")[0] + 4)
        self.assertLess(path("x-")[-1], path("x-")[0] - 4)
        high = [L.pixels[i].y for i in path("y-")]
        self.assertLess(high[-1], high[0] - 2)

    def test_every_effect_draws_every_way(self):
        some = [n for n, e in EFFECTS.items() if any(p.name == "axis" and p.options == AXES for p in e.params)]
        self.assertGreater(len(some), 8)
        for n in some:
            for a in AXES:
                self.assertEqual(len(frames(n, a)[-1]), 21, (n, a))
            if n in ("chase", "comet", "scanner", "wipe", "candy_cane", "rainbow", "gradient"):
                for f, g in zip(frames(n, "x"), frames(n, "x-")):                    # the same thing in a mirror
                    for i in range(21):
                        self.assertTrue(all(abs(p - q) < 1e-6 for p, q in zip(f[i], g[20 - i])), (n, i))


class Drawn(unittest.TestCase):
    TWO = Layout([Run(mac="a", name="A", count=11, geometry=[[0, 0, 0], [10, 10, 0]]),          # one roof edge...
                  Run(mac="b", name="B", count=11, geometry=[[0, 10, 6], [10, 0, 6]])])         # ...and one above it, wired the other way

    def test_a_drawn_way_goes_by_place_and_not_by_string(self):
        px = self.TWO.pixels
        for deg in (0, 30, 90, 135, 200, 315):
            s = Scene.from_dict({"layers": [{"effect": "wipe", "params": {"axis": f"angle:{deg}", "colors": ["#ff0000", "#0000ff"], "hold": 0, "speed": 10}}]})
            c, n = math.cos(math.radians(deg)), math.sin(math.radians(deg))
            along, turned = [p.x * c + p.y * n for p in px], [None] * len(px)
            for k in range(400):
                for i, f in enumerate(s.render(k * .02, self.TWO)):
                    if turned[i] is None and f[0] > .5:
                        turned[i] = k * .02
            first = min(turned)
            for i in range(len(px)):                              # every light in turn, at the line's own pace
                self.assertAlmostEqual(turned[i] - first, (along[i] - min(along)) / 10, delta=.05, msg=(deg, i))

    def test_the_four_plain_ways_are_the_same_drawn(self):
        for plain, deg in (("x", 0), ("y", 90), ("x-", 180), ("y-", 270)):
            for f, g in zip(frames("rainbow", plain), frames("rainbow", f"angle:{deg}")):
                self.assertTrue(all(abs(a - b) < 1e-6 for p, q in zip(f, g) for a, b in zip(p, q)), plain)

    def test_lights_on_the_same_line_match_whatever_string_they_are_on(self):
        for deg in (0, 60, 90, 225):
            c, n, way = math.cos(math.radians(deg)), math.sin(math.radians(deg)), {"axis": f"angle:{deg}"}
            for layer in ({"effect": "plasma", "params": way}, {"effect": "solid", "params": {"color": "#ff8000"}, "fx": [{"type": "wave", "params": way}]}):
                s, moved = Scene.from_dict({"layers": [layer]}), 0
                for k in range(40):
                    f = s.render(k * .1, self.TWO)
                    line = {}
                    for p, col in zip(self.TWO.pixels, f):
                        line.setdefault(round(p.x * c + p.y * n, 6), []).append(col)
                    for same in line.values():
                        self.assertTrue(all(abs(a - b) < 1e-6 for q in same for a, b in zip(q, same[0])))
                    moved += k > 0 and f != last
                    last = f
                self.assertGreater(moved, 35)

    def test_only_a_real_angle_is_kept(self):
        for bad in ("angle:", "angle:1e9", "angle:nan", "angle:12;", ["angle:1"], None):
            self.assertEqual(EFFECTS["wipe"].resolve({"axis": bad})["axis"], "strip")


class Steady(unittest.TestCase):
    def test_northern_lights_stays_calm(self):
        """A flare-up must not leap, however long the lights have been on."""
        s = Scene.from_dict({"layers": [{"effect": "aurora"}]})
        for start in (0, 200000):
            last, worst = None, 0
            for k in range(1800 * 4):                               # half an hour, four looks a second
                f = s.render(start + k / 4, L)
                if last:
                    worst = max(worst, max(abs(a - b) for p, q in zip(f, last) for a, b in zip(p, q)))
                last = f
            self.assertLess(worst, .35)


if __name__ == "__main__":
    unittest.main()
