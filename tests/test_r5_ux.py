"""Round-5 UX fixes: a tap after Stop lights the house (unless the owner chose phone only),
plain power words, a date-aware Featured strip, an honest Tonight title, readable links,
Security above the palettes, the holiday calendar's single "now", header and Create names
that fit, tap targets, playlist units, dark native controls, the next game in local time,
the schedule-off "what if" showtimes, the collapsing preview, and the visitor page's
footer, lights-off line and single pick confirmation."""
from __future__ import annotations

import os
import re
import shutil
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_integration import SCH, Rig  # noqa: E402
from test_r3_web import APP, extract, run_node  # noqa: E402

from goveelights import tonight  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "goveelights" / "web" / "app.html").read_text(encoding="utf-8")
CSS = HTML[HTML.index("<style>"):HTML.index("</style>")]
QUICK = {"Quick": {"end": "resume", "cues": [{"preset": "candy-cane", "seconds": 5}]}}


class _Denver:
    def setUp(self):
        self._tz = os.environ.get("TZ")
        os.environ["TZ"] = "America/Denver"
        if hasattr(time, "tzset"):
            time.tzset()

    def tearDown(self):
        if self._tz is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = self._tz
        if hasattr(time, "tzset"):
            time.tzset()


# ------------------------------------------------------------------ 1: Stop, then a tap
class PhoneOnlyTests(_Denver, unittest.TestCase):
    def rig(self):
        r = Rig(self, datetime(2026, 11, 26, 18, 40).astimezone(), {"schedule": {**SCH, "enabled": False}})
        r.ctl.play_preset("warm-white")
        r.ctl.set_live(True)
        return r

    def test_trying_things_on_phone_only_leaves_the_house_dark(self):
        ctl = self.rig().ctl
        ctl.set_live(False)
        for go in (lambda: ctl.test_live("touchdown", phone=True),
                   lambda: ctl.try_event({"name": "New Year", "countdown": 10, "count": "out", "minutes": 10}, phone=True),
                   lambda: ctl.play_show("Christmas Eve spectacular", phone=True)):
            go()
            self.assertIsNotNone(ctl.interrupt)
            self.assertFalse(ctl.engine.live)
            ctl.end_interrupt()
        ctl.test_live("touchdown")
        self.assertTrue(ctl.engine.live)

    def test_stop_is_lights_off_not_phone_only(self):
        ctl = self.rig().ctl
        ctl.stop()
        st = ctl.status()
        self.assertFalse(st["live"])
        self.assertFalse(st["phone_only"])

    def test_phone_only_is_the_owners_choice_and_ends_with_live(self):
        ctl = self.rig().ctl
        ctl.set_live(False)                           # "Show on phone only"
        self.assertTrue(ctl.status()["phone_only"])
        ctl.stop()                                    # "Turn lights off": the next tap lights the house
        self.assertFalse(ctl.status()["phone_only"])
        ctl.set_live(False)
        ctl.set_live(True, manual=False)              # the schedule turned the lights on
        self.assertFalse(ctl.status()["phone_only"])


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class WhereItShowsTests(unittest.TestCase):
    """Taps only change the preview; Push to LIVE puts it on the house."""
    def test_taps_are_staged(self):
        self.assertIn("stage: true", extract(APP, "send"))
        for fn in ("playPreset", "playlistChips"):
            self.assertNotIn("live:", extract(APP, fn))
        self.assertIn("post('push')", extract(APP, "pushLive"))

    def test_plain_words(self):
        for gone in ("Phone only", "Live on the house</span>", "Switch to preview", "Stop playback"):
            self.assertNotIn(gone, HTML)
        for word in ("Push to LIVE", "PREVIEW", "ON THE HOUSE", "Turn lights off"):
            self.assertIn(word, HTML)


# ------------------------------------------------------------------ 2: Featured follows tonight
@unittest.skipUnless(shutil.which("node"), "node is not installed")
class FeaturedTests(unittest.TestCase):
    def run_feat(self, schedule):
        return run_node(extract(APP, "FEATURED")
                        + "\n" + extract(APP, "tonightIds") + "\n" + extract(APP, "featuredPresets") + """
const PRESETS = ['thanksgiving','harvest-moon','grand-finale','warm-white'].map(id => ({id, name:id, tags:[]}));
const PL = {'Holiday: Thanksgiving': {items:[{preset:'thanksgiving'},{preset:'harvest-moon'},{preset:'thanksgiving'}]}};
const ST = {schedule: %s};
console.log(JSON.stringify(featuredPresets().map(p => p.id)))""" % schedule)

    def test_tonights_program_comes_first(self):
        ids = self.run_feat("{active:false, next_program:{playlist:'Holiday: Thanksgiving'}}")
        self.assertEqual(ids[:3], ["thanksgiving", "harvest-moon", "grand-finale"])
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(self.run_feat("{active:true, program:{evolve:'warm-white'}}")[0], "warm-white")
        self.assertEqual(self.run_feat("{}")[0], "grand-finale")

    def test_heading_says_tonight_only_when_it_is(self):
        self.assertIn('id="featT">Featured<', HTML)
        self.assertIn("'Featured tonight' : 'Featured'", extract(APP, "drawFeatured"))
        self.assertIn("drawFeatured()", extract(APP, "refresh"))


# ------------------------------------------------------------------ 4, 5, 8, 9, 10, 11, 14: page polish
class PageStaticTests(unittest.TestCase):
    def test_links_and_buttons_in_links_are_readable(self):
        self.assertIn("a{color:var(--blue)}", CSS)
        self.assertIn("a button{color:var(--text)}", CSS)

    def test_security_and_devices_come_before_the_palettes(self):
        more = HTML[HTML.index('<section id="s-more">'):]
        self.assertLess(more.index('id="secCard"'), more.index('id="palList"'))
        self.assertLess(more.index('id="devInfo"'), more.index('id="palList"'))
        self.assertIn("<details", extract(APP, "drawPalList"))

    def test_dark_native_controls(self):
        self.assertIn('<meta name="color-scheme" content="dark">', HTML)
        self.assertRegex(CSS, r":root\{color-scheme:dark;")

    def test_tap_targets(self):
        self.assertRegex(CSS, r"button\.sm\{[^}]*min-height:40px;min-width:40px")
        self.assertRegex(CSS, r"\.seg button\{[^}]*min-height:40px")
        self.assertRegex(CSS, r"\.days button\{[^}]*min-width:40px;min-height:40px")
        self.assertRegex(CSS, r"(?m)^summary\{[^}]*min-height:40px")
        x = re.search(r"\.cols \.c \.x\{([^}]*)\}", CSS).group(1)
        self.assertGreaterEqual(int(re.search(r"width:(\d+)px", x).group(1)), 32)
        self.assertLessEqual(int(re.search(r"right:(-?\d+)px", x).group(1)), -20)      # mostly off the swatch
        for cid in ("gEn", "wEn"):
            self.assertRegex(HTML, r'<label class="bigsw"><b>[^<]+</b><input type="checkbox" role="switch" id="%s"' % cid)

    def test_create_name_has_its_own_row_and_header_name_wraps(self):
        # the name heads Create's sticky bar, before Undo / Save
        create = HTML[HTML.index('<section id="s-create">'):HTML.index('<div id="layerList"')]
        self.assertLess(create.index('class="edbar"'), create.index('id="nameBtn"'))
        self.assertLess(create.index('id="nameBtn"'), create.index('id="undoB"'))
        self.assertRegex(CSS, r"\.hd h1 span\{[^}]*-webkit-line-clamp:2")

    def test_playlist_minutes_show_their_unit(self):
        self.assertIn("${+it.minutes} min</span>", extract(APP, "plEditor"))

    def test_calendar_dates_have_room(self):
        self.assertIn(".calr{display:grid;grid-template-columns:112px 1fr;", CSS)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_preview_collapses_on_scroll_but_not_while_painting(self):
        out = run_node("""const cls = new Set(['h3']), hd = {style: {}, classList: {contains: c => cls.has(c), toggle(c, on){ on ? cls.add(c) : cls.delete(c) }}};
const els = {stage: {style: {}}, h3: {style: {}, offsetHeight: 300}}, $ = id => els[id], create = {classList: {contains: () => false}};
const document = {querySelector: q => q === 'header' ? hd : create}, window = {scrollY: 0}; let painting = false, hdPinned = false, hdFull = 0, geo = null;
""" + extract(APP, "headerMini") + """
const px = v => parseFloat(v) || 0, seen = [];
for (const [y, p] of [[0,false],[100,false],[256,false],[900,false],[900,true],[0,false]]){ window.scrollY = y; painting = p; headerMini({}); headerMini({});
  seen.push([els.stage.style.height, cls.has('mini'), (px(els.stage.style.height) || 300) + px(hd.style.marginBottom)]) }
cls.clear(); els.stage = {style: {}, offsetHeight: 324}; window.scrollY = 18; headerMini({});      // no lights set up yet: an empty picture, 324 high
seen.push(els.stage.style.height, hd.style.marginBottom);
console.log(JSON.stringify(seen))""")
        self.assertEqual([out.pop(), out.pop()], ["18px", "306px"])
        self.assertEqual([x[:2] for x in out], [["", False], ["200px", False], ["44px", True], ["44px", True], ["", False], ["", False]])
        self.assertEqual({x[2] for x in out}, {300})      # the page never changes length, so it can't bounce back
        self.assertIn("header.mini #pv{height:44px!important;object-fit:contain}", CSS)
        self.assertIn("hdPinned = true", APP)            # the strip is tappable to open the house back up
        self.assertIn("headerMini()", extract(APP, "togglePaint"))


# ------------------------------------------------------------------ 12: the next game
@unittest.skipUnless(shutil.which("node"), "node is not installed")
class GameStatusTests(unittest.TestCase):
    def test_pre_game_shows_when_not_a_score(self):
        out = run_node("""const els = {gStatus: {innerHTML: ''}, wStatus: {innerHTML: ''}}; const $ = id => els[id];
const esc = s => String(s ?? ''), sportIcon = l => l; let EXTRAS = {game:{enabled:true}};
let ST = {games: {'nfl:DEN': {id:'1', state:'pre', team:'DEN', opponent:'PIT', score:0, opp_score:0, detail:'11/27 - 3:00 PM EST', date:'2026-11-27T20:00Z'}}};
""" + extract(APP, "tfmt") + "\n" + extract(APP, "liveStatus") + """
liveStatus(); console.log(JSON.stringify(els.gStatus.innerHTML))""")
        self.assertTrue(out.startswith('<span aria-hidden="true">nfl</span> Next: <b>DEN vs PIT</b>, '), out)
        self.assertNotIn("0 –", out)
        self.assertNotIn("EST", out)


class NextGameTonightTests(_Denver, unittest.TestCase):
    def test_tomorrows_game_is_mentioned(self):
        r = Rig(self, datetime(2026, 11, 26, 18, 40).astimezone(),
                {"schedule": {**SCH, "rules": []}, "game": {"enabled": True, "teams": [{"league": "nfl", "team": "DEN"}]}})
        kick = datetime(2026, 11, 27, 13, 0).astimezone()
        r.ctl.games["nfl:DEN"] = {"id": "1", "state": "pre", "team": "DEN", "opponent": "PIT", "score": 0, "opp_score": 0,
                                  "date": kick.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
        p = tonight.build(r.ctl, datetime(2026, 11, 26, 18, 40).astimezone())
        self.assertEqual(p["games"][0]["text"], "next game: DEN vs PIT, Fri 1:00 pm")
        self.assertEqual(p["games"][0]["state"], "next")
        r.ctl.games["nfl:DEN"]["date"] = (kick + timedelta(days=6)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
        self.assertEqual(tonight.build(r.ctl, datetime(2026, 11, 26, 18, 40).astimezone())["games"][0]["text"], "DEN: no game today")


# ------------------------------------------------------------------ 13: "if it were on" includes showtimes
class ScheduleOffShowtimeTests(_Denver, unittest.TestCase):
    def test_only_when_on_showtimes_are_in_the_what_if(self):
        st = [{"show": "Quick", "from": "17:00", "to": "22:00", "every": 15, "only_when_on": True}]
        now = datetime(2026, 11, 26, 14, 0).astimezone()
        off = Rig(self, now, {"schedule": {**SCH, "enabled": False}, "showtimes": st, "shows": QUICK})
        on = Rig(self, now, {"schedule": {**SCH, "enabled": True}, "showtimes": st, "shows": QUICK})
        p_off, p_on = tonight.build(off.ctl, now), tonight.build(on.ctl, now)
        self.assertFalse(p_off["enabled"])
        lab = [x for x in p_off["timeline"] if x["label"] == "Show: Quick"]
        self.assertEqual(len(lab), 1)
        self.assertEqual(lab, [x for x in p_on["timeline"] if x["label"] == "Show: Quick"])
        self.assertIn("every 15 min", lab[0]["detail"])


# ------------------------------------------------------------------ 7: one "now" on the calendar
class CalendarNowTests(_Denver, unittest.TestCase):
    def test_only_the_winning_rule_is_now(self):
        r = Rig(self, datetime(2026, 11, 26, 12, 0).astimezone(), {"schedule": {**SCH, "enabled": False}})
        now = [x["name"] for x in r.ctl.calendar_preview()["rules"] if x["now"]]
        self.assertEqual(now, ["Thanksgiving"])


# ------------------------------------------------------------------ 6: the visitor page

if __name__ == "__main__":
    unittest.main()
