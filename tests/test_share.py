"""Sharing a look: only the look itself goes along, and what comes in from a GitHub issue is checked again."""
import io
import json
import re
import shutil
import subprocess
import tempfile
import types
import unittest
import urllib.error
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
        q = parse_qs(urlparse(share.issue_url(d, "BearPillow")).query)
        with tempfile.TemporaryDirectory() as tmp:
            a, b = share.add(q["body"][0], Path(tmp)), share.add(q["body"][0], Path(tmp))
            self.assertEqual((a.name, b.name), ("community-my-blookb.json", "community-my-blookb-2.json"))
            self.assertEqual(json.loads(a.read_text(encoding="utf-8")), {**d, "by": "BearPillow"})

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
        feed = [{"title": "Shared look: A", "number": 3, "body": share.body(good, "BearPillow"), "user": user, "labels": [{"name": "approved"}]},
                {"title": "Shared look: <b>B", "number": 2, "body": None, "user": user}, {"title": "A bug", "number": 1, "body": "", "user": user},
                {"title": "Shared look: C", "number": 4, "body": "", "user": user, "pull_request": {}}]
        with mock.patch.object(share, "fetch_json", return_value=feed):
            a, b = share.waiting()
        self.assertEqual((a["scene"], a["by"], a["approved"], a["strobe"], a["url"][-9:]), (good, "BearPillow", True, True, "/issues/3"))
        self.assertEqual((b["scene"], b["name"], b["approved"]), (None, "bB", False))

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_the_mailbox(self):
        p = subprocess.run(["node", str(ROOT / "tests/mailbox_check.mjs")], capture_output=True, text=True, timeout=60)
        r = json.loads(p.stdout or self.fail(p.stderr))
        self.assertEqual(r["out"], [503, 200, 400, 400, 400, 413, 200, 200, 200, 200, 200, 429, 200, 429, 502, 502])
        self.assertEqual((r["first"]["title"], r["made"]), ("Shared look: Hi b jkktech", 6))
        body = r["first"]["body"]
        self.assertEqual((body.count("```"), "1.2.3.4" in body, "@evil" in body), (2, False, False))
        self.assertEqual(share.look_in(body)["layers"][0]["target"], "all")          # and share.py reads it
        with mock.patch.object(share, "fetch_json", return_value=[{**r["first"], "number": 5, "user": {"login": "jkktech"}}]):
            self.assertEqual(share.waiting()[0]["by"], "")                      # a typed name is never shown

    def test_the_sender_goes_with_the_look(self):
        d, _ = share.clean(LOOK, {})
        with tempfile.TemporaryDirectory() as tmp:
            by = lambda who: json.loads(share.add(share.body(d, who), Path(tmp)).read_text(encoding="utf-8")).get("by")
            self.assertEqual(by("BearPillow"), "BearPillow")
            for typed in ("somebody", "RudeWord", "BearPillow.com", "Bear", "www.x.com", ""):       # not one of ours: no name
                self.assertIsNone(by(typed), typed)

    def test_nickname(self):
        saved = []
        cfg = types.SimpleNamespace(data={"share_name": "Bad Word"}, save=lambda: saved.append(1))
        a = share.nickname(cfg)
        self.assertEqual((share._name(a), share.nickname(cfg), len(saved)), (a, a, 1))       # one of ours, picked once
        self.assertEqual(share.nickname(types.SimpleNamespace(data={}, save=list)), a)       # installed again: the same
        self.assertEqual(len(set(share._NAME)), len(share._NAME))

    def test_sending(self):
        d, _ = share.clean(LOOK, {})
        with mock.patch.object(share, "MAILBOX", "https://box.example"), mock.patch("urllib.request.urlopen") as op:
            op.return_value.__enter__.return_value = io.BytesIO(b'{"ok": true}')
            share.send(d, "BearPillow")
            self.assertEqual(json.loads(op.call_args[0][0].data), {"look": d, "by": "BearPillow"})
            op.side_effect = urllib.error.HTTPError("u", 429, "", {}, io.BytesIO(b'{"error": "enough for now"}'))
            with self.assertRaisesRegex(ValueError, "enough for now"):
                share.send(d, "BearPillow")
            op.side_effect = OSError("down")
            with self.assertRaisesRegex(ValueError, "through GitHub"):
                share.send(d, "BearPillow")

    def test_every_ready_made_look_fits_in_an_address(self):
        for f in (ROOT / "presets").glob("*.json"):
            self.assertLess(len(share.issue_url(share.clean(json.loads(f.read_text(encoding="utf-8")))[0], "BearPillow")), 7500, f.name)

    def test_the_workflow_never_puts_the_issue_text_in_a_command(self):
        y = (ROOT / ".github/workflows/community-look.yml").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"\$\{\{(.*?)\}\}", y)), {" github.token ", " github.event.issue.number ", " github.event.repository.default_branch ", " github.repository "})
        self.assertIn("github.event.label.name == 'approved'", y)


if __name__ == "__main__":
    unittest.main()
