"""Regression tests for the round-3 web fixes: showtime dates / 'only when on', blank cue
fields, the schedule default that isn't in the dropdown, the Create tab not starting a scene,
and the visitor page's status line and pick replies while a show is on."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "goveelights" / "web"
sys.path.insert(0, str(Path(__file__).resolve().parent))
SCRIPT_RE = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S | re.I)


def page_js(page: str) -> str:
    return "\n".join(SCRIPT_RE.findall((WEB / page).read_text(encoding="utf-8")))


def extract(js: str, name: str) -> str:
    """The source of one top-level `function name(...) {...}` or `const name = ...;` definition."""
    m = re.search(r"^(?:async\s+)?function\s+%s\s*\(" % re.escape(name), js, re.M)
    if m:
        i = js.index("{", js.index(")", m.end()))
        depth = 0
        for j in range(i, len(js)):
            depth += {"{": 1, "}": -1}.get(js[j], 0)
            if depth == 0:
                return js[m.start():j + 1]
        raise AssertionError(f"unbalanced function {name}")
    m = re.search(r"^const\s+%s\s*=" % re.escape(name), js, re.M)
    if not m:
        raise AssertionError(f"{name} not found")
    depth, j = 0, m.end()
    while j < len(js):
        ch = js[j]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch in "\n;" and depth == 0:
            return js[m.start():j] + ";"
        j += 1
    return js[m.start():]


def run_node(code: str):
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout.strip().splitlines()[-1])


APP = page_js("app.html")


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestAppFunctions(unittest.TestCase):
    def defs(self, *names):
        return "\n".join(extract(APP, n) for n in names)

    def test_showtime_dates_parse_and_display(self):
        out = run_node(self.defs("stDates", "parseStDates") + """
console.log(JSON.stringify([parseStDates('12-31'), parseStDates(' 1-1, 12-31 '), parseStDates(''), parseStDates('13-01'),
  parseStDates('dec 31'), stDates({date:'12-31'}), stDates({dates:['12-24','12-25']}), stDates({})]))""")
        self.assertEqual(out, [["12-31"], ["01-01", "12-31"], [], None, None, ["12-31"], ["12-24", "12-25"], []])

    def test_showtime_editor_has_date_and_only_when_on(self):
        src = extract(APP, "drawShowtimes")
        self.assertIn('data-f="date"', src)
        self.assertIn('data-f="only_when_on"', src)
        self.assertIn("st.only_when_on!==false", src)     # unset means on (the controller's default)
        self.assertIn("delete st.date", src)              # an empty date clears it

    def test_cue_secs_matches_the_server(self):
        from goveelights.controller import Controller
        cases = [{}, {"seconds": 0}, {"seconds": 45}, {"seconds": ""}, {"seconds": None}, {"seconds": 0.5}]
        out = run_node(self.defs("cueSecs") + f"\nconsole.log(JSON.stringify({json.dumps(cases)}.map(cueSecs)))")
        self.assertEqual(out, [Controller._cue_secs(c) for c in cases])

    def test_cue_blank_fields_are_not_saved(self):
        src = extract(APP, "shEditor")
        self.assertIn("f === 'countdown_to' && !i.value", src)       # a cleared countdown time is refused
        self.assertIn("delete c[f]", src)                            # a blank number goes back to the default
        self.assertNotIn("+i.value : i.value", src)                  # the old '' -> 0 path is gone
        out = run_node(self.defs("cuesBad") + """
console.log(JSON.stringify([cuesBad({cues:[{preset:'a'},{countdown_to:'00:00'}]}), cuesBad({cues:[{preset:'a'},{countdown_to:'', seconds:60}]})]))""")
        self.assertEqual(out, [-1, 1])
        self.assertIn("cuesBad(sh)", extract(APP, "saveExtras"))

    def test_schedule_keeps_what_it_plays(self):
        out = run_node(self.defs("progKey", "progVal", "keepProg") + """
const ev = {evolve:'warm-white', minutes:10};
console.log(JSON.stringify([keepProg({playlist:'Christmas'}, 'playlist:Christmas'), keepProg(ev, 'evolve:warm-white'), keepProg(ev, 'preset:warm-white'), keepProg(ev, '')]))""")
        self.assertEqual(out, [{"playlist": "Christmas"}, {"evolve": "warm-white", "minutes": 10}, {"preset": "warm-white"}, None])

    def test_opening_create_with_nothing_playing_does_not_push(self):
        harness = """
let draft = null, draftId = null, sel = 0, pushed = 0, tab = null, loadSeq = 0, savedSnap = null, started = 0;
const hist = {u: [], r: [], last: null};
const get = async () => ({scene: null}), push = () => pushed++, blankLayer = () => ({effect:'gradient'});
const norm = () => {}, renderEditor = () => {}, tabTo = t => tab = t, staleBar = () => {}, undoUI = () => {}, nameUI = () => {};
const startSheet = () => started++;
""" + self.defs("snap", "histEntry", "isDirty", "markSaved", "commit", "resetHistory", "blankScene", "housePlayingDraft",
                "fromHouse", "loadDraft", "askUnsaved", "editCurrent") + """
(async () => { await editCurrent(true); await editCurrent(false); console.log(JSON.stringify([pushed, draft.name, tab, started])) })();"""
        # nothing playing: Create opens on its first screen ("Make your own look"), still without pushing
        self.assertEqual(run_node(harness), [0, "New scene", "create", 1])


if __name__ == "__main__":
    unittest.main()
