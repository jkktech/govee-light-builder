"""My house: "Space this eave evenly" moves only the lights between the first and last of one straight eave."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "goveelights/web/house.html").read_text(encoding="utf-8")


def cut(start, end):
    return HTML[HTML.index(start):HTML.index(end, HTML.index(start))]


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Even(unittest.TestCase):
    def test_even(self):
        # a slope broken in two (0,0 - 4,4 - 10,10), a peak at 10,10, the other slope down to 20,0; light 5 starts a new line
        js = "".join([cut("const sub =", ", cross"), ";", cut("const same =", "\n"), cut("const mix =", ", stage"), ";",
                      cut("const onto =", "/* The way along"), cut("function straight(", "function choose("),
                      """
let cur, L = [[0,0,0],[1,1,0],[5,5,0],[10,10,0],[13,7,0],[20,0,0]].map(p => ({p})), said = ''; L[0].new = L[5].new = true;
const H = {edges: [[[0,0,0],[4,4,0]], [[4,4,0],[10,10,0]], [[10,10,0],[20,0,0]]]}, list = () => L, copy = () => L.map(x => ({...x})),
  change = n => { L = n }, toast = s => { said = s };
const at = [0, 1, 3, 4, 5].map(straight); cur = 1; even(); console.log(JSON.stringify([at, L.map(x => x.p[0]), said]));"""])
        p = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
        at, xs, said = json.loads(p.stdout or self.fail(p.stderr))
        self.assertEqual(at, [[[0, 3]], [[0, 3]], [[0, 3]], [], []])       # two lights are nothing to even out; a new line is not joined
        self.assertEqual(xs, [0, 3.333, 6.667, 10, 13, 20])
        self.assertTrue(re.match(r"Lights 1 to 4 are now 70\.7 inches", said), said)

    def test_a_dot_goes_to_a_corner_then_an_edge_then_the_wall(self):
        js = cut("const segs =", "\n") + cut("function dotSpot(", "function tapDot(") + """
const stage = () => [1, 1], onScreen = p => p, hidden = p => p[2] > 5, corners = () => [[0, 0, 0], [30, 0, 9]], onWall = (x, y) => [x, y, 1],
  edgeAt = (x, y) => y < 12 ? {p: [x, 0, 0]} : null;
let dots = {lines: [[[50, 50, 0], [90, 50, 0]], [[7, 7, 0]]]};
console.log(JSON.stringify([dotSpot(2, 1), dotSpot(31, 4), dotSpot(60, 90), dotSpot(52, 47), dotSpot(52, 47, [0, 0]), segs().length]));"""
        p = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(p.stdout or self.fail(p.stderr)),       # a corner; one that is behind the house is not; the wall; another dot; not itself
                         [[0, 0, 0], [31, 0, 0], [60, 90, 1], [50, 50, 0], [52, 47, 1], 1])


if __name__ == "__main__":
    unittest.main()
