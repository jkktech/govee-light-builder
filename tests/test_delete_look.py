"""Deleting a ready-made look takes it off the lists; it still plays where it is used, and can be put back."""
import shutil
import tempfile
import unittest
from pathlib import Path

from goveelights.controller import PresetStore

PRESETS = Path(__file__).resolve().parent.parent / "presets"


class DeleteLook(unittest.TestCase):
    def test_hide_and_put_back(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        store = PresetStore(PRESETS, user=tmp)
        hidden = lambda: [p["id"] for p in store.list() if p["hidden"]]
        store.set_meta("comets", favorite=True)
        store.hide("comets")
        self.assertEqual(hidden(), ["comets"])
        self.assertTrue((PRESETS / "comets.json").exists())
        self.assertEqual(store.get("comets")["name"], "Comets")          # a playlist still plays it
        self.assertEqual([p["id"] for p in PresetStore(PRESETS, user=tmp).list() if p["hidden"]], ["comets"])      # kept after a restart
        store.save({**store.get("comets"), "brightness": 0.5}, "comets")
        self.assertEqual(hidden(), [])                                   # your own version of it is not deleted
        store.delete("comets")
        store.hide("comets", False)
        self.assertEqual(hidden(), [])
        self.assertTrue(next(p for p in store.list() if p["id"] == "comets")["favorite"])
        mine = store.save({"name": "Mine", "layers": [{"effect": "solid"}]})
        for pid in (mine, "nope", "../x"):
            with self.assertRaises(ValueError):
                store.hide(pid)


if __name__ == "__main__":
    unittest.main()
