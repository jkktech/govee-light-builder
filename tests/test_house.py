"""The House page (house.py): the lights as laid out by hand -> parts, zones and the flat picture; the house
file; the two looks that use them; the team lists."""
import json
import socket
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import test_r10_fourth_run as T  # noqa: E402

from goveelights import addrun, house, lan, live, output  # noqa: E402
from goveelights.diag_server import App as Diag  # noqa: E402
from goveelights.effects_ext import my_house as mh  # noqa: E402
from goveelights.layout import Layout, Run  # noqa: E402
from goveelights.scene import Scene  # noqa: E402

M = "AA"
# a side coming to the street (0-4), up a slope (5-8), the pair at the top (8, 9), down (9-12); then a low eave (13-18)
P = [(0, 10, 5 - i) for i in range(5)] + [(0.9 * i, 10 + 0.5 * i, 1) for i in range(1, 5)]
P += [(4.6, 12, 1)] + [(4.6 + 0.9 * i, 12 - 0.5 * i, 1) for i in range(1, 4)]
LIGHTS = [{"p": list(p)} for p in P] + [{"p": [6 + i, 0, 0], **({"new": True} if not i else {})} for i in range(6)]
N = len(LIGHTS)


class Cfg:
    def __init__(self, lights, d="/nonexistent"):
        self.data, self.path, self.devices = {"house": {M: lights}}, Path(d) / "govee_config.json", {}

    def save(self):
        pass


def built(lights=LIGHTS, count=N):
    cfg, base = Cfg(lights), Layout([Run(mac=M, name="Eaves", count=count)])
    xy = house.flat(lights, list(range(count)))
    return cfg, Layout([Run(mac=M, name="Eaves", count=count, geometry=house.knots(xy))], house.zones(cfg, base))


class Parts(unittest.TestCase):
    def test_peaks_corners_and_edges_are_found(self):
        ps = house.parts(LIGHTS)
        of = lambda k: [i for i, p in enumerate(ps) if k in p]  # noqa: E731
        self.assertEqual(of("peak"), [8, 9])
        self.assertEqual(of("corner"), [4])
        self.assertEqual(of("side"), [0, 1, 2, 3])
        self.assertEqual(of("eave"), list(range(13, 19)))
        self.assertEqual(house.lines(LIGHTS), [list(range(13)), list(range(13, 19))])

    def test_uneven_lights_still_have_two_at_the_peak_or_one_right_on_it(self):
        up = [(0.9 * i, 0.5 * i, 0) for i in range(6)]
        top = lambda pts: [i for i, p in enumerate(house.parts([{"p": list(q)} for q in pts])) if "peak" in p]  # noqa: E731
        self.assertEqual(top(up + [(5.4, 2.3, 0), (6.3, 1.8, 0), (7.2, 1.3, 0)]), [5, 6])
        self.assertEqual(top(up + [(5.4, 2.0, 0), (6.3, 1.5, 0), (7.2, 1.0, 0)]), [5])

    def test_what_you_say_a_light_is_wins(self):
        ls = [dict(x) for x in LIGHTS]
        ls[8]["k"], ls[2]["k"] = "none", "corner"
        ps = house.parts(ls)
        self.assertNotIn("peak", ps[8])
        self.assertIn("corner", ps[2])

    def test_zones_and_places(self):
        _, L = built()
        self.assertEqual(L.zones["Peak lights"], [8, 9])
        self.assertEqual(L.zones["Line 2"], list(range(13, 19)))
        for k, (x, y) in house.flat(LIGHTS, list(range(N))).items():
            self.assertAlmostEqual(L.pixels[k].x, x, places=3)
            self.assertAlmostEqual(L.pixels[k].y, y, places=3)

    def test_more_or_fewer_lights_than_the_box_has(self):
        _, L = built(count=N + 5)                                   # spare bulbs wait at the end of the strand
        self.assertEqual((L.pixels[-1].x, L.pixels[-1].y), (L.pixels[N - 1].x, L.pixels[N - 1].y))
        self.assertNotIn(N, L.zones["Line 2"])
        _, L = built(count=10)
        self.assertEqual(L.zones["Peak lights"], [8, 9])
        self.assertNotIn("Line 2", L.zones)

    def test_a_bad_list_is_refused(self):
        cfg, L = built()
        for bad in (None, [{"p": [1, 2]}], [{"p": [0, 0, float("nan")]}], [{"p": [0, 0, 0], "k": "roof"}], [{"p": [0, 0, 0]}] * 2001):
            with self.assertRaises(ValueError, msg=bad):
                house.set_lights(cfg, L, M, bad)
        self.assertEqual(cfg.data["house"][M], LIGHTS)
        house.set_lights(cfg, L, M, [{"p": [1, 2, 3], "new": True, "x": 1}])
        self.assertEqual(cfg.data["house"][M], [{"p": [1.0, 2.0, 3.0], "new": True}])
        house.set_lights(cfg, L, M, [{"p": [1, 2, 3], "inj": True}, {"p": [4, 5, 6]}])   # injector marker is kept (visual only)
        self.assertEqual(cfg.data["house"][M], [{"p": [1.0, 2.0, 3.0], "inj": True}, {"p": [4.0, 5.0, 6.0]}])


class BeforeTheBox(unittest.TestCase):
    def test_lights_placed_early_move_to_the_boxes_when_they_come(self):
        cfg, none, porch = Cfg([]), Layout([]), Layout([Run(mac="P", name="Porch", count=1)])
        cfg.data = {}
        for L in (none, porch):                                    # a porch bulb is not a light box
            house.set_lights(cfg, L, house.PLAN, LIGHTS)
            v = house.view(cfg, L)["runs"][-1]
            self.assertTrue(v["plan"] and len(v["lights"]) == N and any("peak" in p for p in v["parts"]))
        two = Layout([Run(mac="A", name="A", count=5), Run(mac="B", name="B", count=3)])
        self.assertEqual([r.mac for r in house.hand_over(cfg, two)], ["A", "B"])
        v = house.view(cfg, two)
        self.assertEqual([(r["mac"], len(r["lights"])) for r in v["runs"]], [("A", 5), ("B", N - 5)])
        self.assertNotIn(house.PLAN, cfg.data["house"])
        with self.assertRaises(ValueError):
            house.set_lights(cfg, two, house.PLAN, LIGHTS)


    def test_everything_but_the_real_lights_works_without_a_box(self):
        ctl = T.Rig(self, datetime(2026, 12, 10, 19, 0).astimezone()).ctl
        devs = dict(ctl.cfg.devices)
        ctl.cfg.devices.clear()
        ctl.cfg.data["zones"] = []
        ctl.build_engine()
        v = ctl.house_lights(house.PLAN, LIGHTS)
        L = ctl.engine.layout
        self.assertEqual((L.n, v["used"], ctl.status()["no_box"]), (N, True, True))
        self.assertEqual(len(L.zones["Peak lights"]), 2)
        ctl.cfg.data["zones"] = []
        ctl.build_engine()                                          # placed with a version that kept no parts
        self.assertTrue(ctl.house_view()["used"])
        ctl.part_save("Mine", [0, 8])
        ctl.stage.api("play", {"preset": "warm-white"})
        self.assertTrue(ctl.stage.on)
        for go in (ctl.stage.push, lambda: ctl.set_live(True)):
            with self.assertRaises(ValueError):
                go()
        self.assertTrue(ctl.stage.on)                               # the preview is still there
        mac = next(m for m, d in devs.items() if d.get("pixel_count"))
        ctl.cfg.devices[mac] = {**devs[mac], "pixel_count": N, "hidden": [], "geometry": [[0, 0, 0], [N - 1, N - 1, 0]]}
        ctl.build_engine()                                          # its box is here
        L = ctl.engine.layout
        self.assertEqual([r.mac for r in L.runs], [mac])
        self.assertGreater(L.maxy - L.miny, 1)                      # hung as it was planned, not in a straight line
        self.assertEqual((len(L.zones["Peak lights"]), L.zones["Mine"], ctl.status()["no_box"]), (2, [0, 8], False))
        self.assertNotIn(house.PLAN, ctl.cfg.data["house"])


class HouseFile(unittest.TestCase):
    def test_a_house_file_is_kept_beside_the_config_or_refused(self):
        good = {"faces": [{"c": "wall", "p": [[0, 0, 0], [1, 0, 0], [1, 1, 0]]}], "photo": "data:image/jpeg;base64,AA==",
                "peaks": [{"name": "Garage", "at": [4.3, 12.2, 1]}], "tiles": {},
                "edges": [[[0, 0, 0], [1, 0, 0]]], "lines": [[[0, 0, 0], [1, 0, 0]]], "moved": False}
        with tempfile.TemporaryDirectory() as d:
            cfg = Cfg(LIGHTS, d)
            self.assertEqual(house.model(cfg), {})
            house.save_model(cfg, good)
            self.assertEqual(house.model(cfg), good)
            self.assertEqual(house.names(cfg, LIGHTS), ["Garage", "Line 2"])
            for bad in ({}, {"faces": "x"}, {**good, "photo": "https://example.com/x.jpg"}, {**good, "tiles": {"wall": "x"}},
                        {**good, "peaks": [{"name": "P"}]}, {**good, "edges": [[[0, 0, 0]]]}, {**good, "lines": [[[0, 0]]]},
                        {**good, "faces": [{"c": "wall", "p": [[0, 0, float("inf")]] * 3}]}):
                with self.assertRaises(ValueError, msg=bad):
                    house.save_model(cfg, bad)
            self.assertEqual(house.model(cfg), good)
            house.save_edges(cfg, [[[0, 0, 0], [2, 0, 0]]], [])             # moved by hand: only the lines change
            self.assertEqual(house.model(cfg), {**good, "edges": [[[0, 0, 0], [2, 0, 0]]], "lines": [], "moved": True})
            with self.assertRaises(ValueError):
                house.save_edges(cfg, [[[0, 0]]], [])


    def test_the_example_in_the_guide_loads(self):
        import json
        doc = (Path(__file__).parent.parent / "docs" / "HOUSE-FILE.md").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            house.save_model(Cfg(LIGHTS, d), json.loads(doc.split("```json")[1].split("```")[0]))


class Looks(unittest.TestCase):
    def test_rain_runs_down_each_side_and_onto_the_roof_below(self):
        _, L = built()
        near = mh.links(L.pixels, range(N))
        self.assertNotIn(13, near[12])                               # different roofs
        self.assertIn([8, 9], [sorted(g) for g in mh.tops(L.pixels, near)])
        left, right = ([i for _, i in mh.route(L.pixels, near, s, 1)] for s in (8, 9))
        self.assertEqual(left[:9], [8, 7, 6, 5, 4, 3, 2, 1, 0])      # down the slope, then along the side
        self.assertEqual(right[:4], [9, 10, 11, 12])
        self.assertTrue(set(right[4:]) <= set(range(13, 19)) and right[4:])

    def test_a_single_top_light_sends_drops_down_both_sides(self):
        ls = [{"p": [0.9 * i, 5 - 0.5 * abs(i - 4), 0]} for i in range(9)]
        _, L = built(ls, 9)
        near = mh.links(L.pixels, range(9))
        self.assertEqual({mh.route(L.pixels, near, 4, seed)[1][1] for seed in range(20)}, {3, 5})

    def test_colour_each_part(self):
        _, L = built()
        f = Scene.from_dict({"layers": [{"effect": "house_colors", "params": {
            "peaks": "#ff0000", "corners": "#00ff00", "slopes": "#0000ff", "eaves": "#ffffff", "sides": "#000000"}}]}).render(0, L)
        self.assertEqual([f[i] for i in (8, 9, 4, 6, 15, 1)],
                         [(1, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 1), (0, 0, 0)])


class PorchLights(unittest.TestCase):
    def test_a_single_bulb_is_a_porch_light_and_plays_along(self):
        cfg = Cfg(LIGHTS)
        cfg.data["house"]["B"] = [{"p": [3, 6, 0], "new": True}]
        runs = [Run(mac=M, name="Eaves", count=N), Run(mac="B", name="Lantern", count=1)]
        base = Layout(runs)
        L = Layout([Run(mac=r.mac, name=r.name, count=r.count,
                        geometry=house.knots(house.flat(house.lights(cfg, r.mac), house.bulbs_in(r)))) for r in runs], house.zones(cfg, base))
        self.assertEqual(L.zones["Porch lights"], [N])
        self.assertEqual([(r["lamp"], r["parts"][-1]) for r in house.view(cfg, L)["runs"]][1], (True, ["porch"]))
        frame = Scene.from_dict({"layers": [{"effect": "house_colors", "params": {"porch": "#0000ff"}}]}).render(0, L)
        self.assertEqual([round(v) for v in frame[N]], [0, 0, 1])
        self.assertTrue(all(g != [N] for g in mh.tops(L.pixels, mh.links(L.pixels, range(N + 1))) if mh.links(L.pixels, range(N + 1))[g[0]]))


class LocalBulbs(unittest.TestCase):
    """A pretend H6008 on real network sockets: found, added, coloured, switched off. No cloud."""
    def test_found_on_the_network_and_driven_with_plain_commands(self):
        got, socks = [], {}
        for port in (4001, 4003):
            s = socks[port] = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.bind(("127.0.0.77", port))
            self.addCleanup(s.close)

        def bulb(port):
            while True:
                try:
                    m = json.loads(socks[port].recvfrom(2048)[0])["msg"]
                except OSError:
                    return
                if m["cmd"] == "scan":
                    socks[port].sendto(json.dumps({"msg": {"cmd": "scan", "data": {"ip": "127.0.0.77", "device": "BULB", "sku": "H6008"}}}).encode(), ("127.0.0.1", 4002))
                elif m["cmd"] != "devStatus":
                    got.append((m["cmd"], m["data"].get("value", m["data"].get("color"))))
        for port in socks:
            threading.Thread(target=bulb, args=(port,), daemon=True).start()
        try:
            net = lan.GoveeLan()
        except SystemExit:
            self.skipTest("UDP 4002 is in use")
        self.addCleanup(net.close)
        cfg = mock.Mock(devices={}, data={})
        cfg.upsert_discovered = lambda d: cfg.devices.setdefault(d["device"], {"name": "Lantern", "sku": d["sku"], "ip": d["source_ip"]})
        ctl = mock.Mock(cfg=cfg, lan=net, engine=mock.Mock(layout=mock.Mock(runs=[])))
        ctl.diag = Diag.__new__(Diag)
        ctl.diag.cfg, ctl.diag.lan, ctl.diag.seen, ctl.diag.streamers, ctl.diag.lock = cfg, net, {}, {}, threading.Lock()
        net.on_device = ctl.diag._on_device
        with mock.patch.object(addrun, "local_ipv4s", lambda: ["127.0.0.1"]):
            r = addrun.find_bulbs(ctl, wait=0.6)
        self.assertEqual(([b["mac"] for b in r["bulbs"]], r["unknown"]), (["BULB"], []))
        out = output.LanBulbOutput(net, cfg.devices)
        out.MIN_GAP_S = 0
        out.start()
        for px in ((128, 0, 0), (128, 0, 0), (0, 0, 255), (0, 0, 0)):
            out.send_frame("BULB", [px])
        time.sleep(0.2)
        self.assertEqual(got, [("turn", 1), ("brightness", 50), ("colorwc", {"r": 255, "g": 0, "b": 0}),
                               ("brightness", 100), ("colorwc", {"r": 0, "g": 0, "b": 255}), ("turn", 0)])
        out.stop()
        time.sleep(0.1)
        self.assertEqual(got[-1], ("turn", 0))

class App(unittest.TestCase):
    def test_walk_save_use_and_undo(self):
        ctl = T.Rig(self, datetime(2026, 12, 10, 19, 0).astimezone()).ctl
        mac = ctl.engine.layout.runs[0].mac
        before = (dict(ctl.cfg.devices[mac]).get("geometry"), list(ctl.cfg.data.get("zones") or []))
        with self.assertRaises(ValueError):
            ctl.house_apply()                                        # nothing laid out yet
        self.assertEqual(ctl.street_walk("start", mac, at=3, purpose="house")["bulb"], 3)
        self.assertTrue(ctl.house_show({mac: ["#ff0000", "#00ff20"], "gone": ["#ffffff"]}))       # the real lights as the picture
        self.assertEqual(ctl.bulbcheck.frames()[mac][:3], [(255, 0, 0), (0, 255, 32), (0, 0, 0)])
        self.assertIsNone(ctl.house_view()["walk"])
        self.assertIsNotNone(ctl.engine.takeover)
        for bad in (["#fff"], {mac: "red"}, {mac: ["nope"]}):
            with self.assertRaises(ValueError):
                ctl.house_show(bad)
        ctl.house_show(None)
        self.assertIsNone(ctl.engine.takeover)
        ctl.street_walk("start", mac, at=3, purpose="house")
        v = ctl.house_lights(mac, LIGHTS)
        self.assertEqual(v["walk"]["bulb"], 3)
        self.assertEqual([j for j, p in enumerate(v["runs"][0]["parts"]) if "peak" in p], [8, 9])
        ctl.house_apply()
        self.assertFalse(ctl.bulbcheck.active)
        self.assertEqual(len(ctl.engine.layout.zones["Peak lights"]), 2)
        ctl.map_undo()
        self.assertEqual((ctl.cfg.devices[mac].get("geometry"), ctl.cfg.data.get("zones")), before)


    def test_a_part_of_your_own(self):
        ctl = T.Rig(self, datetime(2026, 12, 10, 19, 0).astimezone()).ctl
        run = ctl.engine.layout.runs[0]
        lit = lambda t: ctl.engine.layout.layer_indices(t)                               # noqa: E731
        self.assertEqual(ctl.part_save("  Left   side ", [5, 2, 2, 9]), "Left side")
        self.assertEqual((lit("Left side"), ctl.layout_info()["mine"]), ([2, 5, 9], ["Left side"]))
        for name, bulbs, old in (("left side", [1], None), (run.name, [1], None), ("All", [1], None), ("", [1], None), ("X", [], None),
                                 ("X", [10 ** 6], None), ("X", ["1"], None), ("X", [1], run.name), ("X", [1], "nope")):
            with self.assertRaises(ValueError):
                ctl.part_save(name, bulbs, old)
        ctl.house_lights(run.mac, LIGHTS)
        ctl.house_apply()
        ctl.part_save("Door", [3], "Left side")                          # renamed after the house was saved
        self.assertEqual((lit("Door"), lit("Left side")), ([3], [3]))    # an old look follows the new name
        ctl.map_undo()                                                   # and undoing the house keeps it
        self.assertEqual(lit("Door"), [3])
        ctl.part_save("", [], "Door")
        self.assertEqual(ctl.layout_info()["mine"], [])


    def test_ready_made_parts_can_be_changed_deleted_and_brought_back(self):
        ctl = T.Rig(self, datetime(2026, 12, 10, 19, 0).astimezone()).ctl
        mac = ctl.engine.layout.runs[0].mac
        lit, parts = lambda t: ctl.engine.layout.layer_indices(t), lambda: ctl.layout_info()["parts"]          # noqa: E731
        ctl.house_lights(mac, LIGHTS)
        ctl.house_apply()
        before = {n: lit(n) for n in parts()}
        ctl.part_save("Peak lights", [1, 2, 3], "Peak lights")           # changed, same name
        ctl.part_save("Slopes", [4], "Gable slopes")                     # renamed: looks follow
        ctl.part_save("", [], "Corners" if "Corners" in before else "Flat eaves")
        ctl.part_save("Mine", [0])
        now = {n: lit(n) for n in parts()}
        self.assertEqual((now["Peak lights"], lit("Gable slopes"), len(now)), ([1, 2, 3], [4], len(before)))
        ctl.house_apply()                                                # saving the house keeps it that way
        self.assertEqual({n: lit(n) for n in parts()}, now)
        ctl.parts_reset()
        self.assertEqual({n: lit(n) for n in parts()}, {**before, "Mine": [0]})
        self.assertFalse(ctl.layout_info()["parts_off"])


class Celebrations(unittest.TestCase):
    def test_bursts_start_at_the_peak_and_the_count_ends_there(self):
        _, L = built()
        lit = lambda fr: [i for i in range(N) if max(fr[i]) > 0.3]                       # noqa: E731
        s = Scene.from_dict({"layers": [{"effect": "peak_burst", "params": {"embers": 0}}]})
        self.assertIn(8, lit(s.render(0.0, L)))
        self.assertNotIn(0, lit(s.render(0.05, L)))
        s = Scene.from_dict({"layers": [{"effect": "lights_out", "params": {"seconds": 10}}]})
        seen = {k: lit(s.render(k / 20, L)) for k in range(200)}
        self.assertEqual(len(seen[0]), N)
        self.assertTrue(len(seen[60]) > len(seen[120]) > len(seen[180]) > 0)
        self.assertLessEqual(set(seen[195]), {7, 8, 9, 10})                              # the last ones are at the top

    def test_what_a_score_does_can_be_changed_or_switched_off(self):
        from goveelights.controller import Controller
        ctl = mock.Mock(cfg=Cfg(LIGHTS), presets=mock.Mock(get=lambda i: {"name": "Mine", "layers": [
            {"effect": "solid", "params": {"color": "#123456"}}]}))
        moment = lambda *a, **k: Controller.moment(ctl, *a, **k)                         # noqa: E731
        ctl.cfg.data["game"] = {"moments": {"touchdown": {"look": "mine", "seconds": 40}, "win": {"on": False}}}
        d, secs = moment("touchdown", ["#ff0000", "#0000ff"])
        self.assertEqual((d["name"], d["layers"][0]["params"]["color"], secs), ("Touchdown!", "#ff0000", 40.0))
        ctl.cfg.data["game"]["moments"]["touchdown"]["team"] = False
        self.assertEqual(moment("touchdown", ["#ff0000"])[0]["layers"][0]["params"]["color"], "#123456")
        self.assertIsNone(moment("win", ["#ff0000"]))
        self.assertIsNotNone(moment("win", ["#ff0000"], asked=True))
        self.assertEqual(moment("field goal", ["#ff0000"])[0]["layers"][1]["effect"], "peak_burst")


class Updates(unittest.TestCase):
    def test_the_app_only_leaves_notes_for_the_updater(self):
        import os
        from goveelights.controller import updates
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"GL_UPDATES": d, "GL_UPDATE_SAYS": d + "/says"}):
            self.assertEqual(updates(), {"can": True, "auto": True, "asked": False})
            (Path(d) / "says").write_text("5\nUp to date\n")
            self.assertEqual(updates(auto=False, now=True), {"can": True, "auto": False, "asked": True, "at": 5, "says": "Up to date"})
            self.assertTrue(updates(auto=True)["auto"])
        with mock.patch.dict(os.environ, {"GL_UPDATES": ""}):
            self.assertEqual(updates(now=True), {"can": False})


class Nights(unittest.TestCase):
    def test_the_calendar_says_what_plays_each_night_and_why(self):
        from datetime import date

        from goveelights import schedule
        sch = {"on": "time", "on_time": "18:00", "off_time": "01:00", "default": {"preset": "a"},
               "rules": [{"name": "late", "days": [5], "off_time": "02:00"}, {"name": "x", "from": "12-25", "to": "12-25", "program": None}]}
        n = schedule.nights(date(2026, 12, 24), 3, sch)
        self.assertEqual([(x["date"], x["program"], x["rule"]) for x in n],
                         [("2026-12-24", {"preset": "a"}, None), ("2026-12-25", None, 1), ("2026-12-26", {"preset": "a"}, None)])
        self.assertIn("T02:00", n[2]["off"])


class Teams(unittest.TestCase):
    def test_list_is_sorted_and_kept(self):
        d = {"sports": [{"leagues": [{"teams": [{"team": {"abbreviation": "tex", "displayName": "Texas Longhorns"}},
                                                 {"team": {"abbreviation": "BAY", "displayName": "Baylor Bears"}}, {}]}]}]}
        with mock.patch.dict(live._teams, clear=True), mock.patch.object(live, "fetch_json", return_value=d) as f:
            for _ in range(2):
                self.assertEqual(live.teams("college-football"), [["BAY", "Baylor Bears"], ["TEX", "Texas Longhorns"]])
            self.assertEqual(f.call_count, 1)
        self.assertIn("groups=80", live.scoreboard_url("college-football"))


if __name__ == "__main__":
    unittest.main()
