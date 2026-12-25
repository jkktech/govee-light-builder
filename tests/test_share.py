"""Sharing a look: only the look itself goes along, and what comes in from a GitHub issue is checked again."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

from goveelights import share

ROOT = Path(__file__).resolve().parent.parent
LOOK = {"name": "My <b>look</b> ```", "favorite": True, "tags": ["Party", "Featured", "<script>", "Community"], "secret": "x", "layers": [
    {"effect": "gradient", "params": {"colors": ["#ff0000", "team1"], "speed": 4, "junk": "192.168.1.71"}, "palette": "Ours",
     "target": ["Peak", "AA:BB:CC:DD:EE:FF:00:11"], "mod": {"speed": {"shape": "sine", "rate": 0.2, "depth": 0.5, "note": "hi"}}},
    {"effect": "strobe_pro", "params": {"unsafe_ok": True}, "target": "Kim's room"}]}


class Share(unittest.TestCase):
    def test_only_the_look_goes_along(self):
        d, notes = share.clean(LOOK, {"Ours": ["#00ff00", "#0000ff"]})
        text = json.dumps(d)
        for gone in ("192.168", "AA:BB", "Kim", "secret", "junk", "note", "unsafe_ok", "<", "`", "Ours", "Featured", "favorite"):
            self.assertNotIn(gone, text)
        self.assertEqual(d["layers"][0]["params"]["colors"], ["#00ff00", "#0000ff"])       # your own palette, as colours
        self.assertEqual((d["layers"][0]["target"], d["layers"][1]["target"]), ("Peak", "all"))
        self.assertEqual(d["tags"], ["Party", "script", "Community"])
        self.assertEqual(len(notes), 1)

    def test_the_address_carries_it_and_the_issue_adds_it(self):
        d, _ = share.clean(LOOK, {})
        q = parse_qs(urlparse(share.issue_url(d)).query)
        with tempfile.TemporaryDirectory() as tmp:
            a, b = share.add(q["body"][0], Path(tmp)), share.add(q["body"][0], Path(tmp))
            self.assertEqual((a.name, b.name), ("community-my-blookb.json", "community-my-blookb-2.json"))
            self.assertEqual(json.loads(a.read_text(encoding="utf-8")), d)

    def test_bad_ones_are_refused(self):
        for text in ("", "hello", '```json\n{"layers": [{"effect": "nope"}]}\n```', '```json\n{"layers": []}\n```',
                     "```json\n{" + " " * 30000 + "}\n```", '```json\n{"name": "x"}\n```'):
            with self.assertRaises(ValueError):
                share.add(text, Path("/nonexistent"))
        with self.assertRaises(ValueError):
            share.clean({"name": "x", "layers": [{"effect": "paint", "params": {"pixels": {"3": "#ff0000"}}}]})

    def test_what_is_waiting(self):
        good, _ = share.clean(LOOK, {})
        user = {"login": "someone"}
        feed = [{"title": "Shared look: A", "number": 3, "body": share.body(good), "user": user, "labels": [{"name": "approved"}]},
                {"title": "Shared look: <b>B", "number": 2, "body": None, "user": user}, {"title": "A bug", "number": 1, "body": "", "user": user},
                {"title": "Shared look: C", "number": 4, "body": "", "user": user, "pull_request": {}}]
        with mock.patch.object(share, "fetch_json", return_value=feed):
            a, b = share.waiting()
        self.assertEqual((a["scene"], a["by"], a["approved"], a["strobe"], a["url"][-9:]), (good, "someone", True, True, "/issues/3"))
        self.assertEqual((b["scene"], b["name"], b["approved"]), (None, "bB", False))

    def test_every_ready_made_look_fits_in_an_address(self):
        for f in (ROOT / "presets").glob("*.json"):
            self.assertLess(len(share.issue_url(share.clean(json.loads(f.read_text(encoding="utf-8")))[0])), 7500, f.name)

    def test_the_workflow_never_puts_the_issue_text_in_a_command(self):
        y = (ROOT / ".github/workflows/community-look.yml").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"\$\{\{(.*?)\}\}", y)), {" github.token ", " github.event.issue.number ", " github.event.repository.default_branch "})
        self.assertIn("github.event.label.name == 'approved'", y)


if __name__ == "__main__":
    unittest.main()
