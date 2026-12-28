"""The preview: what the app shows and changes before "Push to LIVE" puts it on the house.

Picking, building and tuning a look in the app only changes the stage. It has an engine of
its own that never sends anything and draws only while someone is watching. push() plays the
stage on the house and empties it: then the app shows the house itself. The schedule,
celebrations and shows keep driving the house underneath.

shortcut: one stage for every phone; one each if two people ever build looks at once."""
from __future__ import annotations

import threading
import time

from . import shows
from .engine import Engine, Scene
from .output import MemoryOutput

API = ("play", "scene", "colours/try", "look/speed", "master", "stop", "show/play", "live/test")


class Stage:
    GONE_S = 600                                    # nobody has watched for this long: back to the house

    def __init__(self, ctl):
        self.ctl = ctl
        # {"prog", "scene", "playing", "look", "master"[, "edited", "cues", "idx", "next_at", "back"]}
        self.on: dict | None = None
        self.engine: Engine | None = None
        self.seen = self._drawn = 0.0
        self._hex = ""
        self._draw = threading.Lock()

    # ------------------------------------------------------- what is on it
    def view(self) -> dict | None:
        """For /api/status."""
        on = self.on
        if on is None:
            return None
        lk = on["look"]
        return {"playing": on["playing"], "master": self.engine.master, "test": "test" in on["prog"],
                "timeline": self.ctl.timeline(self.engine.scene),
                "look": {**lk, "kind": lk["key"].split(":")[0], "remembered": self.ctl._is_preset(lk["id"])}}

    def _ready(self) -> Engine:
        """The stage's engine, drawing the house as it is laid out now."""
        c, e = self.ctl, self.engine
        if e is None or e.layout is not c.engine.layout:
            old, e = e, Engine(c.engine.layout, MemoryOutput(), gamma=c.engine.gamma)
            e.t0, e.dither = c.engine.t0, False
            if old is not None and self.on is not None:
                e.master = old.master
                e.set_scene(old.scene)
            self.engine = e
        if self.on is None:
            e.set_scene(None)
            e.overlays.clear()
            e.master = dict(c.engine.master)
        return e

    def _show(self, d: dict | None, label: dict, prog: dict, fade: float = 0.0, continuous: bool = False,
              from_start: bool = False, look: dict | None = None, only: str | None = None, **more):
        c = self.ctl
        scene = Scene.from_dict(d, c.user_palettes) if d else None      # a bad scene changes nothing
        with c.lock:
            was, e = self.on, self._ready()
            e.overlays.clear()
            if look is None:
                look = c._look_of(label)
                cur = was["look"] if was else c.look
                if continuous and cur and look["key"] == cur.get("key") == "draft":
                    look = cur                                         # the same draft, edited
            if continuous and was and was["look"]["key"] == look["key"]:
                speed = was["look"]["speed"]                           # being edited: the speed stays as set
            else:
                speed = c.presets.speed(look["id"]) if look.get("id") else float(look.get("speed", 1.0))
            if scene is not None:
                scene.from_start = from_start
                if continuous and was is None and isinstance(c.engine.scene, Scene):
                    scene.adopt_state(c.engine.scene, copy=True)       # goes on from what the house shows
                    e.set_scene(scene, 0, speed=speed)
                else:
                    e.set_scene(scene, fade, continuous=continuous, speed=speed, only=only)
            if was and was.get("speed_set") and continuous:
                more["speed_set"] = True
            self.on = {"prog": prog, "scene": scene.to_dict() if scene else None, "playing": label,
                       "look": {"key": look["key"], "id": look.get("id"), "speed": speed},
                       "master": was["master"] if was else {}, **more}
            self.seen = time.time()
            self._settle()

    def _settle(self):
        """Nothing left to push: the house shows exactly this."""
        c, on = self.ctl, self.on
        if (on is None or on.get("cues") or "test" in on["prog"] or not c.engine.live or c.interrupt or c.playing is None
                or on["scene"] != c.scene_dict or c.look is None or on["look"]["speed"] != c.engine.master.get("speed")
                or any(c.engine.master.get(k) != v for k, v in on["master"].items())):
            return
        same = on["playing"].get("kind") == "scene" and not c.evolve and not c.playlist or (on["playing"].get("kind"), on["playing"].get("name")) == (
            c.playing.get("kind"), c.playing.get("name"))
        if same:
            self.on = None

    def _from_house(self) -> bool:
        """Start from what the house plays. False: nothing there to start from."""
        c = self.ctl
        if self.on is not None:
            return True
        p = c.playing
        if c.interrupt or not p or not c.scene_dict:
            return False
        label = dict(p)
        prog = c.prog_of(p) or {"scene": True}
        if c.evolve:
            prog.update(minutes=c.evolve["minutes"], amount=c.evolve["amount"])
        e = self._ready()
        scene = Scene.from_dict(c.scene_dict, c.user_palettes)
        if isinstance(c.engine.scene, Scene):
            scene.adopt_state(c.engine.scene, copy=True)
        e.set_scene(scene)
        lk = c.look or c._other_look()
        self.on = {"prog": prog, "scene": scene.to_dict(), "playing": label, "master": {},
                   "look": {"key": lk["key"], "id": lk.get("id"), "speed": float(e.master.get("speed", 1.0))}}
        self.seen = time.time()
        return True

    # ------------------------------------------------------- the app's taps
    def api(self, a: str, b: dict) -> dict:
        """The app's own calls ({"stage": true}): the same names as the ones that drive the house."""
        c = self.ctl
        with c.lock:
            if a == "play":
                self.play(b)
            elif a == "scene":
                if not isinstance(b.get("scene"), dict):
                    raise ValueError("a scene must be an object")
                self._show(b["scene"], {"kind": "scene", "name": b["scene"].get("name", "untitled"), "id": b.get("id")},
                           {"scene": True}, continuous=True, from_start=b.get("restart") is True)
                on = self.on
                return {**c.scene_cost(on["scene"] if on else None), **c.timeline(self.engine.scene if on else None), "staged": bool(on)}
            elif a == "colours/try":
                return {"live": self.try_colours(b["scene"], str(b.get("id") or "")), "staged": bool(self.on)}
            elif a == "look/speed":
                return {"look": self.speed(b), "staged": bool(self.on)}
            elif a == "master":
                self.master(b)
            elif a == "stop":
                self._from_house()                     # the picture goes on; the house goes dark
                c.stop()
            elif a == "show/play":
                self.show(str(b["name"]), b.get("from", 0))
            else:
                return {"message": self.trial(b), "staged": True}
        return {"staged": bool(self.on)}

    def play(self, b: dict):
        c = self.ctl
        fade = float(b.get("fade", 1))
        if b.get("scene"):
            return self._show(b["scene"], {"kind": "scene", "name": b["scene"].get("name", "untitled")}, {"scene": True}, fade)
        if b.get("playlist"):
            name = b["playlist"]
            items = (c.cfg.data.get("playlists", {}).get(name) or {}).get("items")
            if not items:
                raise ValueError(f"playlist {name!r} is empty or missing")
            pid = items[0]["preset"]
            d = c.presets.get(pid)
            return self._show(d, {"kind": "playlist", "name": name, "item": pid, "item_name": d.get("name", pid)},
                              {"playlist": name}, fade)
        kind = "evolve" if b.get("evolve") else "preset"
        pid = b[kind]
        d = c.presets.get(pid)
        prog = {k: b[k] for k in ("evolve", "preset", "minutes", "amount") if b.get(k)}
        self._show(d, {"kind": kind, "id": pid, "name": d.get("name", pid)}, prog, fade)

    def try_colours(self, d: dict, pid: str) -> bool:
        """As Controller.try_colours, for the look in the preview."""
        if not self._from_house():
            return False
        on = self.on
        p = on["playing"]
        if not pid or pid != (p.get("item") if p["kind"] == "playlist" else p.get("id")) or on.get("cues"):
            self._settle()
            return False
        self._show(d, p, on["prog"], continuous=True, look=on["look"], edited=True)
        return True

    def speed(self, b: dict) -> dict | None:
        v = 1.0 if b.get("reset") else self.ctl.presets.check_speed(b.get("speed"), strict=True)
        if self._from_house():
            lk = self.on["look"]
            if b.get("look") in (None, lk["key"]):       # (another look has started since: leave it alone)
                self.on["look"] = {**lk, "speed": v}
                self.on["speed_set"] = True
                self.engine.master["speed"] = v
            self._settle()
        return (self.view() or {}).get("look") or self.ctl.look_view()

    def master(self, b: dict):
        b = self.ctl.clean_master(b)
        if not self._from_house():
            return self.ctl.set_master(b)
        self.on["master"] = {**self.on["master"], **b}
        self.engine.master.update(b)
        self._settle()

    def show(self, name: str, start: int = 0):
        c = self.ctl
        cues = c._show_cues(c.show_def(name))
        if isinstance(start, bool) or not isinstance(start, int) or not 0 <= start < len(cues):
            raise ValueError(f"show {name!r} has no cue {start + 1 if isinstance(start, int) else start!r}")
        self._cue({"cues": cues, "idx": start}, {"kind": "show", "name": name}, {"show": name, "from": start})

    def trial(self, b: dict) -> str:
        """A try-out (a countdown, a celebration, the weather): it plays through once, then the preview goes back."""
        c, back = self.ctl, self.on
        if back is not None and "test" in back["prog"]:
            back = back["back"]
        prog, ev, kind = {"test": {k: b[k] for k in ("event", "kind", "team") if k in b}}, b.get("event"), str(b.get("kind"))
        over = None
        if isinstance(ev, dict):
            cd = min(10, max(0, int(float(ev.get("countdown") or 0))))
            name = str(ev.get("name") or "Countdown")
            cues = ([{"make": lambda n: shows.countdown_scene(n + max(3, cd), max(3, cd), ev.get("colors"), ev.get("count", "fill")),
                      "seconds": max(3, cd)}] if cd else []) + [{"make": lambda n: c.party_scene(ev)[0], "seconds": 15}]
        elif kind in c.WEATHER_KINDS:
            spec = c.weather_overlay(kind)
            name, now = kind.capitalize(), time.time()
            over = (Scene.from_dict(spec[0]), spec[1], spec[2], now + 60, now, 0)      # until, start, no fading away
            under = self.on["scene"] if self.on else c.scene_dict
            cues = [{"make": lambda n: under, "seconds": 60}]
        elif kind == "countdown":
            name, cues = "Countdown test", [{"make": lambda n: shows.countdown_scene(n + 12, 12, style="out"), "seconds": 13}]
        else:
            d, secs = c.test_moment(kind, b.get("team"))
            name, cues = d["name"], [{"make": lambda n: d, "seconds": secs}]
        self._cue({"cues": cues, "idx": 0, "back": back}, {"kind": "event", "name": name}, prog)
        if over:
            self.engine.overlays[kind] = over
        return name

    def _cue(self, st: dict, label: dict, prog: dict):
        """Put cue st["idx"] of a show or a try-out on the stage."""
        c, now, cue = self.ctl, time.time(), st["cues"][st["idx"]]
        make = cue.get("make")
        d = make(now) if make else c._cue_scene(cue, None, now)
        self._show(d, label, prog, 0.3 if make else float(cue.get("fade", 1.5)),
                   look=c._other_look() if make else c._cue_look(cue), only=None if make else c._cue_only(cue),
                   **{**st, "next_at": now + c._cue_secs(cue)})

    def tick(self):
        """Once a second and with every frame: the next cue, the end of a try-out, nobody watching."""
        with self.ctl.lock:
            on, now = self.on, time.time()
            if on is None:
                return
            if now - self.seen > self.GONE_S:
                self.on = None
            elif on.get("cues") and now >= on["next_at"]:
                i = on["idx"] + 1
                if i >= len(on["cues"]) and "test" in on["prog"]:
                    self.back()
                else:
                    self._cue({**{k: on[k] for k in ("cues", "back") if k in on}, "idx": i % len(on["cues"])}, on["playing"], on["prog"])

    def back(self):
        """Off the stage: a try-out gives way to what was there before it, anything else to the house."""
        with self.ctl.lock:
            back, self.on = (self.on or {}).get("back"), None
            if back:
                self._ready()
                self.engine.master.update(back["master"])
                self.engine.set_scene(Scene.from_dict(back["scene"], self.ctl.user_palettes) if back["scene"] else None,
                                      speed=back["look"]["speed"])
                self.on, self.seen = back, time.time()
                self._settle()

    def clear(self):
        """Clear: nothing in the preview. The picture shows the house again, dark if its lights are off."""
        c = self.ctl
        with c.lock:
            self.on = None
            if not c.engine.live:
                c.stop(manual=False)               # a look waiting for the lights to come on goes too

    # ------------------------------------------------------- Push to LIVE
    def push(self):
        """The house shows what the preview shows, and the stage is empty again."""
        c = self.ctl
        if c.no_box:
            raise ValueError("connect your light box first (More, Run first-time setup again)")
        with c.lock:
            on, self.on = self.on, None
            try:
                if on is not None:
                    self._play(on)
            except Exception:
                self.on = on
                raise
        if not c.engine.live or on is None:
            c.set_live(True)                       # (not under the lock: taking the boxes takes a second or two)

    def _play(self, on: dict):
        c, p, lk, label = self.ctl, on["prog"], on["look"], on["playing"]
        if "test" in p:
            if isinstance(p["test"].get("event"), dict):
                c.try_event(p["test"]["event"])
            else:
                c.test_live(str(p["test"].get("kind")), team=p["test"].get("team"))
            return
        if on["master"]:
            c.set_master(on["master"])
        if on.get("speed_set") and lk["id"] and c._is_preset(lk["id"]):
            c.presets.set_speed(lk["id"], lk["speed"])
        if "show" in p:
            if not c.play_show(p["show"], start=p["from"]):
                raise ValueError("can't start a show while diagnostics or mapping is running")
        elif "playlist" in p:
            c.play_playlist(p["playlist"])
        elif "evolve" in p:
            c.play_evolve(p["evolve"], float(p.get("minutes", 3)), float(p.get("amount", 0.2)))
        elif "preset" in p:
            c.play_preset(p["preset"])
        else:
            c.play_scene(on["scene"], {k: label.get(k) for k in ("kind", "name", "id")}, fade=1.0)
            if not lk["id"]:
                c.set_look_speed({"speed": lk["speed"]})
        if on.get("edited"):
            c.try_colours(on["scene"], str(label.get("item") if label["kind"] == "playlist" else label.get("id")))

    def saved(self, pid: str, scene: dict) -> bool:
        """The draft in the preview was saved as a look: it keeps its speed and is that look now."""
        with self.ctl.lock:
            on = self.on
            if on is None or on["look"]["key"] != "draft" or scene.get("layers") != on["scene"].get("layers"):
                return False
            if on["look"]["speed"] != 1.0 and not self.ctl.presets.has_speed(pid):
                self.ctl.presets.set_speed(pid, on["look"]["speed"])
            on["look"] = {"key": f"preset:{pid}", "id": pid, "speed": on["look"]["speed"]}
            on["playing"] = {**on["playing"], "id": pid}
            return True

    # ------------------------------------------------------- the picture
    def frame(self) -> str | None:
        """The picture's colours, or None: show the house (nothing here, or a test has the lights)."""
        c = self.ctl
        self.tick()
        if self.on is None or c.engine.takeover is not None or c.map_state or c.match_state or c.diag_active:
            return None
        with self._draw:
            now = time.perf_counter()
            if now - self._drawn > 0.04:
                self._drawn, self.seen = now, time.time()
                with c.lock:
                    e = self._ready() if self.on else None
                if e is None:
                    return None
                e.brightness = c.engine.brightness
                e.tick()
                self._hex = "".join(f"{int(r * 255 + .5):02x}{int(g * 255 + .5):02x}{int(b * 255 + .5):02x}" for r, g, b in e.preview_colors)
            return self._hex
