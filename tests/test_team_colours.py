"""Team colours in a look: "team1"/"team2" and the "Team colours" palette follow whichever of your teams is on."""
import time
import unittest
from datetime import datetime, timezone

from goveelights.palettes import TEAM, TEAM_DEFAULT
from goveelights.scene import Scene
from goveelights.team_colours import team_now
from tests.test_integration import Rig

DAL, DEN = {"league": "nfl", "team": "DAL"}, {"league": "nfl", "team": "DEN"}
LOOK = {"name": "Ours", "layers": [
    {"effect": "gradient", "params": {"colors": ["team1", "#ffffff", "team2"]}},
    {"effect": "solid", "params": {"color": "team2"}},
    {"effect": "solid", "params": {"color": "#123456"}, "palette": TEAM}]}


class TeamNow(unittest.TestCase):
    def test_who_is_on(self):
        now = time.time()
        game = {"teams": [DAL, DEN]}
        self.assertEqual(team_now(game)["name"], "Cowboys")                       # the first in the list
        iso = datetime.fromtimestamp(now, timezone.utc).isoformat().replace("+00:00", "Z")
        self.assertEqual(team_now(game, {"nfl:DEN": {"state": "pre", "date": iso}}, now)["name"], "Broncos")      # plays today
        both = {"nfl:DEN": {"state": "pre", "date": iso}, "nfl:DAL": {"state": "in", "date": "", "polled": now}}
        self.assertEqual(team_now(game, both, now)["name"], "Cowboys")            # is playing
        self.assertEqual(team_now(None), {"name": "", "colors": TEAM_DEFAULT, "mine": False})
        self.assertEqual(team_now({"teams": ["junk", {"league": "nfl"}]})["mine"], False)


class Scenes(unittest.TestCase):
    def setUp(self):
        self.c = Rig(self, datetime(2026, 7, 4, 12, 0).astimezone()).ctl
        self.c.cfg.data["game"] = {"teams": [DAL, DEN]}

    def shown(self):
        s = self.c.engine.scene
        return ["#%02x%02x%02x" % tuple(round(v * 255) for v in c) for c in s.layers[0].resolved["colors"]]

    def test_the_look_keeps_the_words_and_plays_the_colours(self):
        dal = self.c.team()["colors"]
        self.c.play_scene(LOOK, {"kind": "scene", "name": "Ours"})
        self.assertEqual(self.shown(), [dal[0], "#ffffff", dal[1]])
        self.assertEqual(self.c.scene_dict["layers"][0]["params"]["colors"], ["team1", "#ffffff", "team2"])
        self.assertFalse(Scene.from_dict({"name": TEAM, "layers": [{"effect": "solid"}]}).follows_team)

    def test_the_house_changes_when_the_other_team_plays(self):
        self.c.play_scene(LOOK, {"kind": "scene", "name": "Ours"})
        self.c._team_tick()
        self.c.games = {"nfl:DEN": {"state": "in", "polled": time.time()}}
        self.c._team_tick()
        den = self.c.team()["colors"]
        self.assertEqual((self.c.team()["name"], self.shown()), ("Broncos", [den[0], "#ffffff", den[1]]))

    def test_a_celebration_uses_the_team_that_scored(self):
        pid = self.c.presets.save(LOOK)
        self.c.cfg.data["game"]["moments"] = {"win": {"look": pid}}
        d, _ = self.c.moment("win", ["#ff0000", "#00ff00"])
        s = Scene.from_dict(d, self.c.user_palettes)
        self.assertEqual(s.layers[0].resolved["colors"][1], (1.0, 1.0, 1.0))       # only the team's places change
        self.assertGreater(s.layers[0].resolved["colors"][0][0], .85)
        self.assertGreater(s.layers[1].resolved["color"][1], .85)
        self.assertEqual(s._palette(TEAM)[0], s.layers[0].resolved["colors"][0])
        self.c.presets.save({"name": "Plain", "layers": [{"effect": "solid", "params": {"color": "#0000ff"}}]}, "plain")
        self.c.cfg.data["game"]["moments"] = {"win": {"look": "plain"}}
        self.assertNotIn("team", self.c.moment("win", ["#ff0000", "#00ff00"])[0])   # any other look: as before


if __name__ == "__main__":
    unittest.main()
