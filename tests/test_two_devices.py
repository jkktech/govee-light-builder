"""Two phones with the app open: a page that read the settings earlier can't put old ones back."""
import copy
import threading
import types
import unittest

from goveelights.controller import SAVED, saved_tag, stale


def ctl(**data):
    return types.SimpleNamespace(cfg=types.SimpleNamespace(data=data, lock=threading.RLock()), ecfg={},
                                 presets=types.SimpleNamespace(user=__import__("pathlib").Path(".")))


class TwoDevicesTests(unittest.TestCase):
    def test_a_save_from_an_old_page_is_refused_and_a_fresh_one_is_not(self):
        c = ctl(game={"delay": 30, "teams": [{"league": "nfl", "team": "DAL"}]})
        read = saved_tag(c, "game")
        self.assertIsNone(stale(c, "game", {"base": read}))
        c.cfg.data["game"]["delay"] = 65                      # the iPad
        self.assertTrue(stale(c, "game", {"base": read})["stale"])
        self.assertIsNone(stale(c, "game", {"base": saved_tag(c, "game")}))
        self.assertIsNone(stale(c, "game", {}))               # scripts that send no tag still work

    def test_team_colours_the_app_fills_in_are_not_a_change(self):
        c = ctl(game={"teams": [{"league": "nfl", "team": "DAL"}]})
        read, before = saved_tag(c, "game"), copy.deepcopy(c.cfg.data)
        c.cfg.data["game"]["teams"][0]["colors"] = ["#003594", "#869397"]
        self.assertEqual(saved_tag(c, "game"), read)
        self.assertNotEqual(c.cfg.data, before)

    def test_every_part_has_a_tag_even_when_nothing_is_saved(self):
        self.assertTrue(all(saved_tag(ctl(), k) for k in SAVED))


if __name__ == "__main__":
    unittest.main()
