"""Effects that keep time with the master tempo (tap tempo).

    beat_chase  dots that drift, then jump ahead on every beat (and turn round every few
                beats), colours stepping on each beat.
    house_hit   a whole-house hit: every run goes black for a moment, then flashes white
                together. Two layers of it frame the others (Blackout with Multiply below
                what should go dark, Flash with Add on top); it follows a timer or the
                fireworks' grand finales.

Drops (off unless a layer turns them on): beat_chase stages one every `phrase` beats: the
dots race for four beats, the house goes black for the last beat, then a white flash.
"""
from __future__ import annotations

import math

from ..color import BLACK
from ..effects import EFFECTS, Param, coord, frame_effect
from ..effects import Tone
from ..tempo import NO_BEAT, env, pulse

GROUP = "Party"
PARTY = ["#ff0060", "#ff7a00", "#ffd400", "#00ff7a", "#00b4ff", "#8a2cff"]
MAX_DT = 0.6


def _new_beat(st: dict, m: dict) -> bool:
    """True on the frame a new beat starts. With the layer's beat count (pulse()'s
    ``count``) that is when the count passes the highest one seen, so a grid that glides
    back a little never counts a beat twice. Without it: when the time since the beat
    wraps round (falls back by more than half), not on a small backward correction."""
    age, cnt = m["beat_age"], m.get("count")
    prev = st.get("age")
    st["age"] = age
    if cnt is not None:
        top = st.get("cnt")
        if top is None or cnt < top - 4:        # first frame, or a new grid (scene rebuilt)
            st["cnt"] = cnt
            return False
        if cnt > top:
            st["cnt"] = cnt
            return True
        return False
    st.pop("cnt", None)
    return prev is not None and age < prev - 0.03 and age < prev * 0.5


WHITE = (1.0, 1.0, 1.0)


def _drops(m: dict, beats: float | None, phrase: int) -> dict:
    """A drop staged on the tempo every `phrase` beats (0: never): {"dark": 0..1 (blackout
    before the hit), "hit": 0..1 (the whole-house flash), "build": 0..1 (the last beats
    before it)}."""
    out = {"dark": 0.0, "hit": 0.0, "build": 0.0}
    if phrase <= 0 or beats is None:
        return out
    pos = beats % phrase                           # staged on the tempo
    if beats >= phrase and pos < 1.0:
        out["hit"] = env(m["beat_age"], 0.4)       # beat_age: seconds since this (the drop's) beat
    if pos >= phrase - 5:
        out["build"] = min(1.0, (pos - (phrase - 5)) / 3.5)
    if pos >= phrase - 1.25:                       # a quarter beat to fade, then a whole beat of black
        out["dark"] = min(1.0, (pos - (phrase - 1.25)) / 0.25)
    return out


def _ease(dt: float, tau: float) -> float:
    return 1.0 - math.exp(-dt / max(1e-3, tau)) if dt > 0 else 0.0


def _mix(a, b, f):
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f)


# ------------------------------------------------------------ beat chase
@frame_effect("beat_chase", "Beat chase", [
    Param("colors", "colors", PARTY, help="dot colours; they step along on every beat"),
    Param("background", "color", "#000000"),
    Param("spacing", "number", 9, "Spacing (bulbs)", 2, 60, 1),
    Param("width", "number", 2.5, "Dot width (bulbs)", 0.5, 20, 0.5),
    Param("jump", "number", 4.5, "Jump per beat (bulbs)", 0, 30, 0.5),
    Param("speed", "number", 2.0, "Drift (bulbs/s)", 0, 30, 0.5),
    Param("flip", "int", 8, "Turn round every (beats)", 0, 64, 1, help="0: never"),
    Param("decay", "number", 0.25, "Beat flash (s)", 0.05, 1.5, 0.05),
    Param("axis", "choice", "strip", options=["strip", "run", "x"]),
    Param("hits", "number", 0.0, "Whole-house pulse", 0, 1, 0.05,
          help="on every beat the gaps between the dots light up in the beat's colour, on every run at once"),
    Param("drops", "choice", "off", "Drops (dark, then a white hit)", options=["on", "off"],
          help="on: every so many beats the house goes dark, then every run hits white"),
    Param("phrase", "int", 32, "Drop every (beats)", 0, 128, 4,
          help="0: none"),
    Tone("flash_color", "#ffffff", "Flash colour", "the dots flash towards this on the beat, and every run hits it on the drop"),
], "Dots drift, then jump ahead on every beat and turn round every few beats; colours step on the beat "
   "and the whole house can pulse with it.", group=GROUP)
def beat_chase(t, ctx, P, st):
    hot = P.get("flash_color", WHITE)
    dt = min(MAX_DT, max(0.0, ctx.dt))
    m = pulse(ctx, P["decay"], ctx.beats)
    d = st.get("dir", 1.0)
    new = _new_beat(st, m)
    if new:
        st["n"] = st.get("n", 0) + 1
        if P["flip"] and st["n"] % P["flip"] == 0:
            d = -d
        st["target"] = st.get("target", 0.0) + P["jump"] * d
    st["dir"] = d
    D = _drops(m, ctx.beats, P["phrase"] if P["drops"] == "on" else 0)
    hit, keep = D["hit"], 1.0 - D["dark"]
    speed = P["speed"] * (1.0 + 3.0 * D["build"])                     # the dots race in the build
    st["target"] = st.get("target", 0.0) + speed * d * dt
    pos = st.get("pos", st["target"])
    pos += (st["target"] - pos) * _ease(dt, 0.05)                      # the jump glides in ~0.1 s
    st["pos"] = pos
    cnt = st.get("n", 0)
    cols, bg = P["colors"] or [(1.0, 1.0, 1.0)], P["background"]
    sp, w = P["spacing"], P["width"]
    beat = m["beat"]
    bright = 0.5 + 0.5 * max(beat, min(1.0, m["level"] * 1.1))
    white = 0.45 * beat
    pv = P["hits"] * beat * 0.6
    if pv > 0:                                                         # the gaps pulse in the beat's colour
        bc = cols[cnt % len(cols)]
        bg = (bg[0] + (bc[0] - bg[0]) * pv, bg[1] + (bc[1] - bg[1]) * pv, bg[2] + (bc[2] - bg[2]) * pv)
    if hit > 0:
        bg = _mix(bg, hot, hit * 0.9)
    if keep < 1.0:
        bg = (bg[0] * keep, bg[1] * keep, bg[2] * keep)
    frame = [BLACK] * ctx.layout.n
    px, ax = ctx.layout.pixels, P["axis"]
    for i in ctx.idx:
        s, _ = coord(px[i], ax)
        x = s - pos
        best, cov = None, 0.0
        for kk in (math.floor((x - 0.5) / sp), math.floor((x + 0.5) / sp)):
            a = kk * sp
            o = max(0.0, min(x + 0.5, a + w) - max(x - 0.5, a))
            if o > cov:
                best, cov = kk, o
        if best is None or cov <= 0:
            frame[i] = bg
            continue
        c = cols[(best + cnt) % len(cols)]
        c = _mix(c, hot, max(white, hit))
        f = min(1.0, cov / min(1.0, w)) * bright
        c = _mix(bg, c, f)
        if keep < 1.0:
            c = (c[0] * keep, c[1] * keep, c[2] * keep)
        frame[i] = c
    return frame


# ------------------------------------------------------------ whole-house hit
CUES = ["timer", "fireworks finale"]
FW_CUES = "fireworks-cues"          # ctx.cache key the fireworks layers publish their finales under


def fireworks_cue(cache: dict, clock: float) -> tuple[float, float]:
    """(dark, flash age) from the fireworks layers of this scene (see fireworks' ``hush``):
    dark 1 from a finale's hush until its first burst, the age (s) of the newest big burst
    (the finale's opening burst and its closing salvo), NO_BEAT if none."""
    cues = cache.get(FW_CUES) or {}
    hush, last = None, None
    for c in cues.values():
        a, b = c.get("hush") or (None, None)
        if a is not None and a <= clock < b and clock - a < 30:
            hush = a if hush is None else max(hush, a)
        for h in c.get("hits", ()):
            if h <= clock and (last is None or h > last):
                last = h
    dark = 0.0
    if hush is not None and (last is None or last < hush):
        dark = min(1.0, (clock - hush) / 0.35)          # the house fades out in a third of a second
    return dark, (clock - last if last is not None and clock - last < 60 else NO_BEAT)


@frame_effect("house_hit", "Whole-house hit (blackout and flash)", [
    Param("part", "choice", "flash", "Which half", options=["flash", "blackout"],
          help="flash: on top, every run flashes at once on the hit (it adds its light) · "
               "blackout: above the layers that should go dark before it (it multiplies them). "
               "With the Normal blend each half picks its own blend"),
    Param("cue", "choice", "timer", "Hit on", options=CUES,
          help="timer: every so many seconds · fireworks finale: the fireworks layers' grand finales "
               "(their 'Quiet before the finale')"),
    Param("every", "number", 30, "Every (s)", 2, 600, 1, help="timer: seconds between hits"),
    Param("first", "number", 10, "First hit at (s)", 0, 600, 0.5, help="timer: when the first hit lands"),
    Param("dark", "number", 0.6, "Blackout before (s)", 0, 5, 0.05,
          help="timer: how long the house is dark before the hit"),
    Param("flash", "number", 0.4, "Flash (s)", 0.05, 3, 0.05, help="how long the flash takes to fade"),
    Param("color", "color", "#ffffff", "Flash colour"),
], "A whole-house hit: every run goes black for a moment, then flashes together. Use two layers: "
   "Blackout above what should go dark, Flash on top (with the Normal blend they multiply and add "
   "by themselves). Times it to a timer or the "
   "fireworks' grand finales.", group=GROUP)
def house_hit(t, ctx, P, st):
    clock, cue = ctx.clock, P["cue"]
    dark, age = 0.0, NO_BEAT
    if cue == "fireworks finale":
        dark, age = fireworks_cue(ctx.cache, clock)
    else:
        ev, first = max(0.5, P["every"]), P["first"]
        if clock >= first:
            age = (clock - first) % ev
        nxt = first if clock < first else first + (math.floor((clock - first) / ev) + 1) * ev
        lead = P["dark"]
        if lead > 0 and nxt - lead <= clock < nxt:
            dark = min(1.0, (clock - (nxt - lead)) / min(0.25, lead * 0.5))
    n = ctx.layout.n
    frame = [BLACK] * n
    if P["part"] == "blackout":
        v = 1.0 - dark
        c = (v, v, v)
        for i in ctx.idx:
            frame[i] = c
        return frame
    e = env(age, P["flash"]) if age < NO_BEAT else 0.0
    if e > 0.004:
        col = P["color"]
        c = (col[0] * e, col[1] * e, col[2] * e)
        for i in ctx.idx:
            frame[i] = c
    return frame


def _house_hit_blend(P: dict) -> str:
    """The blend a house_hit layer left on Normal gets: Normal would paint the house black
    (flash) or white (blackout) between hits."""
    return "multiply" if P.get("part") == "blackout" else "add"


EFFECTS["house_hit"].normal_blend = _house_hit_blend
