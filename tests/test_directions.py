"""Every direction an effect can run in has its opposite ("x-" is right to left), for every effect that has directions."""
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


if __name__ == "__main__":
    unittest.main()
