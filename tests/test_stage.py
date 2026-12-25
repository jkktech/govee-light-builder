"""Push to LIVE: the app's taps only change the preview, and push() puts it on the house."""
import json
import unittest
from datetime import datetime

from tests.test_integration import Rig


class StageTests(unittest.TestCase):
    def setUp(self):
        self.r = Rig(self, datetime(2026, 7, 4, 12, 0).astimezone())
        self.c, self.st = self.r.ctl, self.r.ctl.stage
        self.c.play_preset("warm-white", fade=0)
        self.c.set_live(True)

    def house(self):
        return self.c.playing.get("id") or self.c.playing["name"]

    def test_a_pick_stays_in_the_preview_until_pushed(self):
        self.st.api("play", {"preset": "candy-cane"})
        s = self.c.status()
        self.assertEqual((s["playing"]["id"], s["staged"]["playing"]["id"]), ("warm-white", "candy-cane"))
        self.assertTrue(self.st.frame())
        self.st.push()
        self.assertEqual(self.house(), "candy-cane")
        self.assertIsNone(self.c.status()["staged"])
        self.assertIsNone(self.st.frame())
        self.st.api("play", {"preset": "warm-white"})           # further picks are staged again
        self.assertEqual(self.house(), "candy-cane")

    def test_picking_what_the_house_shows_leaves_nothing_to_push(self):
        self.st.api("play", {"preset": "candy-cane"})
        self.st.api("play", {"preset": "warm-white"})
        self.assertIsNone(self.st.on)

    def test_editing_and_pushing_a_draft_with_its_speed(self):
        d = self.c.presets.get("candy-cane")
        self.st.api("scene", {"scene": d})
        self.st.api("look/speed", {"speed": 2})
        self.st.api("scene", {"scene": {**d, "brightness": 0.5}})
        self.assertEqual(self.house(), "warm-white")
        self.assertEqual(self.c.engine.master["speed"], 1.0)
        self.st.push()
        self.assertEqual((self.c.scene_dict["brightness"], self.c.engine.master["speed"]), (0.5, 2.0))

    def test_whole_house_colour_and_undo(self):
        self.st.api("master", {"hue": 0.25})
        self.assertNotEqual(self.c.engine.master.get("hue"), 0.25)
        self.assertIsNotNone(self.st.on)
        self.st.back()
        self.assertIsNone(self.st.on)
        self.st.api("master", {"hue": 0.25})
        self.st.push()
        self.assertEqual(self.c.engine.master["hue"], 0.25)

    def test_changed_colours_are_pushed_with_their_look(self):
        d = json.loads(json.dumps(self.c.presets.get("warm-white")))
        d["brightness"] = 0.4
        self.assertTrue(self.st.api("colours/try", {"scene": d, "id": "warm-white"})["live"])
        self.assertNotEqual(self.c.scene_dict["brightness"], 0.4)
        self.st.push()
        self.assertEqual((self.house(), self.c.scene_dict["brightness"]), ("warm-white", 0.4))

    def test_stop_darkens_the_house_and_the_preview_goes_on(self):
        self.st.api("stop", {})
        self.assertFalse(self.c.engine.live)
        self.assertEqual(self.st.on["playing"]["id"], "warm-white")
        self.st.push()
        self.assertTrue(self.c.engine.live)
        self.assertEqual(self.house(), "warm-white")

    def test_a_show_and_try_outs(self):
        self.st.api("show/play", {"name": "Christmas Eve spectacular", "from": 1})
        self.assertIsNone(self.c.interrupt)
        for _ in range(4):
            self.st.on["next_at"] = 0
            self.st.tick()
        self.st.push()
        self.assertEqual(self.c.interrupt["show"]["name"], "Christmas Eve spectacular")
        self.c.end_interrupt()
        self.st.api("play", {"preset": "candy-cane"})
        for b in ({"kind": "win"}, {"kind": "snow"}, {"kind": "rain"}, {"kind": "storm"}, {"kind": "wind"}, {"kind": "countdown"}, {"event": {"name": "NY", "countdown": 10, "minutes": 5}}):
            self.st.api("live/test", b)
            self.st._drawn = 0                                          # really draw it, not the frame just drawn
            self.assertTrue(self.st.frame())
            self.assertIsNone(self.c.interrupt)
        for _ in range(2):
            self.st.on["next_at"] = 0
            self.st.tick()
        self.assertEqual(self.st.on["playing"]["id"], "candy-cane")      # and back to what was there
        self.st.api("live/test", {"kind": "win"})
        self.st.push()
        self.assertIsNotNone(self.c.interrupt)

    def test_clear_empties_the_preview(self):
        self.st.api("play", {"preset": "candy-cane"})
        self.st.api("live/test", {"kind": "win"})
        self.st.clear()                                          # the try-out and the pick under it
        self.assertIsNone(self.st.on)
        self.assertEqual((self.house(), self.c.engine.live), ("warm-white", True))
        self.st.api("stop", {})                                  # and with the lights off: nothing left to push
        self.st.clear()
        self.assertEqual((self.st.on, self.c.playing, self.c.engine.live), (None, None, False))
        self.c.play_preset("candy-cane")
        self.st.clear()
        self.assertIsNone(self.c.playing)

    def test_nobody_watching_ends_it_and_the_schedule_is_not_held_up(self):
        self.st.api("play", {"preset": "candy-cane"})
        self.assertIsNone(self.c.override_until)
        self.st.seen -= 3600
        self.st.tick()
        self.assertIsNone(self.st.on)

    def test_every_kind_can_be_pushed(self):
        self.c.cfg.data.setdefault("playlists", {})["P"] = {"items": [{"preset": "candy-cane", "minutes": 1}]}
        for b, kind in (({"playlist": "P"}, "playlist"), ({"evolve": "candy-cane"}, "evolve"), ({"scene": self.c.presets.get("candy-cane")}, "scene")):
            self.st.api("play", b)
            self.st.push()
            self.assertEqual(self.c.playing["kind"], kind)

    def test_bad_input_changes_nothing(self):
        for a, b in (("scene", {}), ("play", {"playlist": "nope"}), ("show/play", {"name": "nope"}), ("live/test", {"kind": "nope"})):
            with self.assertRaises(ValueError):
                self.st.api(a, b)
        self.assertIsNone(self.st.on)


if __name__ == "__main__":
    unittest.main()
