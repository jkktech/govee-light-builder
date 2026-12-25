"""Christmas-Eve night scenes for the house.

    starry_night  A calm deep-blue / indigo night over the whole house: a sparse, fixed set
                  of bulbs are stars that twinkle softly, each at its own pace, and every N
                  seconds a shooting star streaks across the top of the house (along the
                  gable outlines, over an apex and down the slope) with a bright,
                  anti-aliased head and a fading tail. Now and then two come together.

It is a @frame_effect generator: what it remembers (timelines, shooting stars,
cached geometry) lives in the layer's state dict, randomness is hashed or comes from a
random.Random kept there (deterministic for a seed and a frame sequence), lists are
bounded, and every clock jump (backwards, a stall, dt 0) is handled.
"""
from __future__ import annotations

import bisect
import math
import random

from .. import geometry as geo
from ..color import BLACK, hash01, lerp, noise2
from ..effects import Param, frame_effect
from ..effects import Tone
from ..sparkle import glint_star

TAU = 2 * math.pi
WHITE = (1.0, 1.0, 1.0)

# ====================================================================== shared helpers
def _smooth(x: float) -> float:
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    return x * x * (3 - 2 * x)


def _target(ctx) -> tuple[list, list[int]]:
    n = len(ctx.layout.pixels)
    return [BLACK] * n, [i for i in ctx.idx if 0 <= i < n]


def _clamp(frame: list, idx) -> list:
    for i in idx:
        r, g, b = frame[i]
        if not (0.0 <= r <= 1.0 and 0.0 <= g <= 1.0 and 0.0 <= b <= 1.0):
            frame[i] = (min(1.0, max(0.0, r)) if r == r else 0.0,
                        min(1.0, max(0.0, g)) if g == g else 0.0,
                        min(1.0, max(0.0, b)) if b == b else 0.0)
    return frame


def _sig(layout, idx) -> tuple:
    return (id(layout), len(layout.pixels), len(idx), hash(tuple(idx)))


def _zigzag(layout, idx: list[int]) -> list[list[int]]:
    """Rows (bottom first, each left to right) of the part of the target that is wired as a
    zigzag (the Peak), or [] if nothing in the target is."""
    px = layout.pixels
    groups: dict[str, list[int]] = {}
    for i in idx:
        groups.setdefault(px[i].run, []).append(i)
    for g in sorted(groups.values(), key=len, reverse=True):
        r = geo._rows_by_reversal(px, g)
        if r:
            r = [sorted(row, key=lambda i: px[i].x) for row in r]
            r.sort(key=lambda row: sum(px[i].y for i in row) / len(row))
            return r
    return []


def _rows_by_height(px, idx, tol=0.45) -> list[list[int]]:
    """Group bulbs into horizontal rows by height (bottom first, each left to right)."""
    out: list[list[int]] = []
    for i in sorted(idx, key=lambda i: px[i].y):
        if out and abs(px[i].y - px[out[-1][0]].y) <= tol:
            out[-1].append(i)
        else:
            out.append([i])
    return [sorted(r, key=lambda i: px[i].x) for r in out]


def _crown(layout, idx: list[int], zig: list[list[int]], count: int = 2) -> list[int]:
    """The bulbs crowning the zigzag (the gable apex) if they are in the target; else the
    middle of the zigzag's top row; with no zigzag, the target's highest bulbs."""
    px = layout.pixels
    iset = set(idx)
    if zig:
        body = [i for r in zig for i in r]
        zset = set(body)
        xs = [px[i].x for i in body]
        lo, hi, top = min(xs), max(xs), max(px[i].y for i in body)
        mid = (lo + hi) / 2
        above = sorted((p.i for p in px if p.i not in zset and p.y > top + 0.3 and lo - 1 <= p.x <= hi + 1),
                       key=lambda i: (-px[i].y, abs(px[i].x - mid)))[:count]
        if above and all(i in iset for i in above):
            return above
        row = zig[-1]
        cx = sum(px[i].x for i in row) / len(row)
        return sorted(row, key=lambda i: abs(px[i].x - cx))[:count if len(row) >= 4 else 1]
    if not idx:
        return []
    xs = [px[i].x for i in idx]
    mid = (min(xs) + max(xs)) / 2
    top = max(px[i].y for i in idx)
    cand = [i for i in idx if px[i].y >= top - 0.35]
    return sorted(cand, key=lambda i: abs(px[i].x - mid))[:count]


def _tracks(layout, idx) -> list:
    """The target split into physically continuous chains of bulbs (strip order, split
    where the next bulb is on another run or not a neighbour), as geometry.Paths."""
    px = layout.pixels
    groups, cur = [], []
    for i in idx:
        if cur:
            a, b = px[cur[-1]], px[i]
            if a.run != b.run or math.hypot(b.x - a.x, b.y - a.y) > 2.5:
                groups.append(cur)
                cur = []
        cur.append(i)
    if cur:
        groups.append(cur)
    return [geo.path(layout, g) for g in groups if len(g) >= 2]


# ====================================================================== starry night
SN_MAX_METEORS = 6
SN_HEAD_W = 1.25       # half-width of the meteor's anti-aliased leading edge (bulbs)


def _sn_setup(ctx, st, P):
    L = ctx.layout
    idx = [i for i in ctx.idx if 0 <= i < len(L.pixels)]
    px = L.pixels
    seed = P["seed"]
    sig = _sig(L, idx)
    # ---- the stars: a sparse, fixed set; never two neighbours on the same strand. Keyed on
    # the share and the seed only, so modulating 'Stars' never disturbs the shooting stars.
    skey = (sig, round(P["stars"], 3), seed)
    if st.get("skey") != skey:
        st["skey"] = skey
        _sn_stars(st, idx, P["stars"], seed)
    if st.get("key") == sig:
        return
    st["key"] = sig
    # ---- the sky: per-bulb noise coordinates (the sky drifts slowly between blue and indigo)
    st["sky"] = [(i, px[i].x * 0.085, px[i].y * 0.22) for i in idx]
    # ---- where shooting stars fly: the rooflines (highest first), else the top row
    tracks = []
    for pth in _tracks(L, idx):
        if geo._rows_by_reversal(px, pth.order) is not None or geo.continues_a_fill(px, pth.order):
            continue                                   # a zigzag fill is not a roofline
        tracks.append(pth)
    if not tracks:
        rows = _zigzag(L, idx) or _rows_by_height(px, idx)
        if rows and len(rows[-1]) >= 2:
            tracks = [geo.path(L, rows[-1])]
    sky = []
    for pth in tracks:
        if pth.length < 3:
            continue
        ys = pth.y
        apexes = []
        for k, y in enumerate(ys):
            lo, hi = max(0, k - 4), min(len(ys), k + 5)
            if all(y >= ys[j] - 1e-6 for j in range(lo, hi)) and y - min(ys[max(0, k - 12):k + 13]) >= 1.5:
                if not apexes or pth.s[k] - apexes[-1] > 3:
                    apexes.append(pth.s[k])
        sky.append((pth, apexes, max(ys), pth.length * (1.0 + max(0.0, max(ys) - min(ys)))))
    # the highest rooflines get nearly all the shooting stars; lower ones the odd one
    hi = max((s[2] for s in sky), default=0.0)
    st["tracks"] = [(pth, ap, w * math.exp(-(hi - top) / 2.0)) for pth, ap, top, w in sky]
    # ---- the zigzag (if any): some shooting stars can streak diagonally down across its rows
    zz = [i for row in _zigzag(L, idx) for i in row]
    st["zz"] = [(i, px[i].x, px[i].y) for i in zz]
    if zz:
        ys = [px[i].y for i in zz]
        top = max(ys)
        crown = [px[i].x for i in zz if px[i].y >= top - 0.35]
        st["zz_box"] = (sum(crown) / len(crown), top, min(ys),
                        (max(px[i].x for i in zz) - min(px[i].x for i in zz)) / 2.0)
    st["meteors"] = []                                 # the tracks changed: old meteors are void


def _sn_stars(st, idx, share, seed):
    stars = {}
    for i in idx:
        h = hash01(i, seed, 501)
        if h < share and (i - 1) not in stars:
            a, b, c = hash01(i, seed, 502), hash01(i, seed, 503), hash01(i, seed, 504)
            stars[i] = (0.12 + 0.5 * a,                  # twinkle rate (Hz): each star its own pace
                        b * 97.0,                        # phase
                        0.5 + 0.5 * c * c,               # resting brightness: a few big stars
                        hash01(i, seed, 505))            # colour pick
    st["stars"] = stars


def _sn_spawn(st, rng, P, clock, delay=0.0, avoid=None):
    tracks = st["tracks"]
    if len(st["meteors"]) >= SN_MAX_METEORS:
        return None
    # the rng is only drawn on for this when the option is on, so other paths never change
    if P["zigzag"] > 0 and st.get("zz") and (not tracks or rng.random() < P["zigzag"]):
        ax, top, bot, half = st["zz_box"]
        d = 1 if rng.random() < 0.5 else -1
        x0 = ax - d * (0.15 + 0.35 * rng.random()) * half      # start up near the apex ...
        dx, dy = d * 1.0, -(0.38 + 0.3 * rng.random())          # ... and streak down across the rows
        n = math.hypot(dx, dy)
        ux, uy = dx / n, dy / n
        ln = 1.5 * (top - bot + 0.8) / -uy                      # still burning as it leaves the bottom row
        m = {"k": -1, "x0": x0, "y0": top + 0.4, "ux": ux, "uy": uy, "len": max(3.0, ln),
             "v": P["shooting_speed"] * (0.55 + 0.2 * rng.random()),
             "b": 0.9 + 0.1 * rng.random(), "t0": clock + delay, "apex": None}
        st["meteors"].append(m)
        return m
    if not tracks:
        return None
    tot = sum(w for _, _, w in tracks)
    r, k = rng.random() * tot, 0
    while k < len(tracks) - 1 and r > tracks[k][2]:
        r -= tracks[k][2]
        k += 1
    pth, apexes, _ = tracks[k]
    Lp = pth.length
    length = min(Lp * 0.9, 16.0 + rng.random() * 14.0)
    choices = [a for a in apexes if a != avoid] or apexes
    if choices:
        a = choices[int(rng.random() * len(choices)) % len(choices)]
        d = 1 if rng.random() < 0.5 else -1
        room_fwd = (Lp - a) if d > 0 else a
        if room_fwd < 5:                               # nothing beyond the apex: fly the other way
            d = -d
        s0 = a - d * rng.random() * 5.0                # start just before (or at) the apex: over and down
        start_key = a
    else:
        d = 1 if rng.random() < 0.5 else -1
        s0 = rng.random() * Lp
        if (Lp - s0 if d > 0 else s0) < length * 0.6:
            d = -d
        start_key = None
    s0 = min(Lp, max(0.0, s0))
    m = {"k": k, "s0": s0, "dir": d, "len": max(3.0, length),
         "v": P["shooting_speed"] * (0.85 + 0.3 * rng.random()),
         "b": 0.85 + 0.15 * rng.random(), "t0": clock + delay, "apex": start_key}
    st["meteors"].append(m)
    return m


def _sn_env(x: float, length: float) -> float:
    """A meteor's brightness when its head has flown x bulbs: flares in, burns out."""
    if x <= 0:
        return 0.0
    return _smooth(x / 1.5) * (1.0 - _smooth((x - 0.55 * length) / (0.45 * length)))


@frame_effect("starry_night", "Starry night", [
    Param("sky", "color", "#0a1eff", "Sky colour", help="deep, saturated blue reads best on LEDs"),
    Param("sky2", "color", "#3a10d0", "Second sky colour",
          help="the sky drifts slowly between the two (indigo by default)"),
    Param("sky_level", "number", 0.6, "Sky brightness", 0, 1, 0.01,
          help="low enough for the stars to stand out, high enough to survive the late-night dim "
               "(very dark reads as off)"),
    Param("drift", "number", 1.0, "Sky drift", 0, 5, 0.1, help="how fast the sky's colours wander; 0 = still"),
    Param("stars", "number", 0.14, "Stars", 0, 0.5, 0.01, help="share of bulbs that are stars"),
    Param("star_colors", "colors", ["#ffffff", "#cfdcff", "#ffe2a8"], "Star colours",
          help="the first colour is the most common"),
    Param("star_level", "number", 0.85, "Star brightness", 0.05, 1, 0.01),
    Param("twinkle", "number", 0.6, "Twinkle depth", 0, 1, 0.05,
          help="how far each star dims as it twinkles; 0 = steady"),
    Param("twinkle_speed", "number", 1.0, "Twinkle speed", 0.1, 5, 0.1),
    Param("shooting_every", "number", 10, "Shooting star every (s)", 0, 300, 1,
          help="average seconds between shooting stars (a little irregular); 0 = none"),
    Param("shooting_speed", "number", 22, "Shooting star speed (bulbs/s)", 10, 120, 1),
    Param("tail", "number", 8, "Tail length (bulbs)", 1, 30, 0.5),
    Param("shooting_color", "color", "#ffffff", "Shooting star colour"),
    Param("tail_color", "color", "#c8d8ff", "Tail colour",
          help="the tail turns from the head colour to this as it fades; keep it pale so it reads"),
    Param("doubles", "number", 0.25, "Doubles", 0, 1, 0.05,
          help="chance that a second shooting star follows the first moments later"),
    Param("zigzag", "number", 0.0, "Across the zigzag", 0, 1, 0.05,
          help="share of shooting stars that streak diagonally down across the zigzag rows instead "
               "of along the roofline (when the target has a zigzag)"),
    Param("seed", "int", 3, "Seed", 0, 9999, 1, help="which bulbs are stars, and the shooting stars' paths"),
    Tone("glint_color", "#ffffff", "Star blaze colour", "now and then a star blazes towards this colour and lingers"),
], "A calm deep-blue night over the house: sparse stars twinkle softly, each at its own pace, "
   "while the sky drifts slowly between blue and indigo. Every few seconds a shooting star "
   "streaks across the top of the house, over a gable apex and down the slope, with a bright "
   "head and a fading tail; now and then two come together. Target 'all' (the whole house).",
   group="Scenes")
def starry_night(t, ctx, P, st):
    frame, idx = _target(ctx)
    if not idx:
        return frame
    _sn_setup(ctx, st, P)
    clock = ctx.clock
    seed = P["seed"]
    if st.get("seed") != seed or "rng" not in st:
        st["seed"], st["rng"] = seed, random.Random(seed * 7919 + 17)
    rng = st["rng"]

    # ---- sky
    sky, sky2, lv = P["sky"], P["sky2"], P["sky_level"]
    dr = P["drift"] * clock
    for i, nx, ny in st["sky"]:
        m = noise2(nx + dr * 0.045, ny + dr * 0.011, seed + 7)
        w = lv * (0.78 + 0.22 * m)
        frame[i] = ((sky[0] + (sky2[0] - sky[0]) * m) * w, (sky[1] + (sky2[1] - sky[1]) * m) * w,
                    (sky[2] + (sky2[2] - sky[2]) * m) * w)

    # ---- stars
    cols = P["star_colors"] or [WHITE]
    nc = len(cols)
    gw = P.get("glint_color", WHITE)
    depth, sp, slv = P["twinkle"], P["twinkle_speed"], P["star_level"]
    for i, (rate, ph, base, pick) in st["stars"].items():
        w = noise2(clock * rate * sp + ph, i * 1.618, seed + 11)
        w = _smooth(w * 1.25 - 0.1)
        b = base * (1.0 - depth + depth * w)
        # a rare sharp glitter; now and then one blazes white and lingers (sparkle.glint_star)
        g, _, hot = glint_star(i, clock, 0.025, 0.06, 0.45, seed + 3, 1)
        b = min(1.0, b + g * (0.9 if hot else 0.6)) * slv
        ci = 0 if pick < 0.6 or nc == 1 else 1 + int((pick - 0.6) / 0.4 * (nc - 1)) % (nc - 1)
        c = cols[ci]
        if hot and g > 0.05:
            c = (c[0] + (gw[0] - c[0]) * g, c[1] + (gw[1] - c[1]) * g, c[2] + (gw[2] - c[2]) * g)
        s = frame[i]
        k = 1.0 - min(1.0, b * 1.3)                                 # the star outshines the sky behind it
        frame[i] = (s[0] * k + c[0] * b, s[1] * k + c[1] * b, s[2] * k + c[2] * b)

    # ---- shooting stars: scheduling
    every = P["shooting_every"]
    last = st.get("last")
    if last is None or clock < last - 1e-3 or clock > last + 30.0:   # start, rewind or a long stall
        st["meteors"] = []
        st["next"] = clock + (min(3.0, every * 0.35) if every > 0 else 0.0)
    st["last"] = clock
    if every > 0:
        nxt = st.get("next")
        if nxt is None or nxt > clock + every * 1.5 + 3.0:          # the interval was shortened
            nxt = st["next"] = clock + min(3.0, every * 0.35)
        if clock >= nxt:
            m = _sn_spawn(st, rng, P, clock)
            if m is not None and rng.random() < P["doubles"]:
                _sn_spawn(st, rng, P, clock, 0.25 + rng.random() * 0.45, avoid=m["apex"])
            nxt += every * (0.6 + 0.8 * rng.random())
            if nxt <= clock:
                nxt = clock + every * (0.6 + 0.8 * rng.random())
            st["next"] = nxt

    # ---- shooting stars: render
    if st["meteors"]:
        hc, tc, tail = P["shooting_color"], P["tail_color"], P["tail"]
        keep = []
        for m in st["meteors"]:
            if m["k"] < 0:
                if _sn_diag(frame, st, m, clock, hc, tc, tail):
                    keep.append(m)
                continue
            if m["k"] >= len(st["tracks"]):
                continue
            pth = st["tracks"][m["k"]][0]
            age = clock - m["t0"]
            x = age * m["v"]                            # how far the head has flown
            if x > m["len"] + tail + 2.0:
                continue
            keep.append(m)
            if age <= 0:
                continue
            d, ln, mb = m["dir"], m["len"], m["b"]
            sh = m["s0"] + d * x
            e_head = _sn_env(x, ln) * mb
            lo, hi = (sh - tail, sh + SN_HEAD_W) if d > 0 else (sh - SN_HEAD_W, sh + tail)
            S, order = pth.s, pth.order
            j0 = max(0, bisect.bisect_left(S, lo))
            j1 = min(len(S), bisect.bisect_right(S, hi))
            for j in range(j0, j1):
                dd = d * (sh - S[j])                    # distance behind the head (negative: ahead)
                if dd > x:                              # before the meteor's starting point: never lit
                    continue
                if dd < 0:
                    w = e_head * (1.0 + dd / SN_HEAD_W) ** 2
                    c = (hc[0] * w, hc[1] * w, hc[2] * w)
                else:
                    wh = e_head * math.exp(-dd / 0.8)
                    u = dd / tail
                    wt = _sn_env(x - dd, ln) * mb * (1.0 - u) * 0.9
                    tcol = lerp(hc, tc, min(1.0, u))
                    c = (hc[0] * wh + tcol[0] * wt, hc[1] * wh + tcol[1] * wt, hc[2] * wh + tcol[2] * wt)
                i = order[j]
                a = frame[i]
                k = 1.0 - 0.5 * min(1.0, max(c) * 1.5)    # the streak cuts through the sky behind it
                frame[i] = (max(a[0] * k, c[0]), max(a[1] * k, c[1]), max(a[2] * k, c[2]))
        st["meteors"] = keep[-SN_MAX_METEORS:]
    return _clamp(frame, idx)


def _sn_diag(frame, st, m, clock, hc, tc, tail) -> bool:
    """A shooting star streaking diagonally down across the zigzag rows: every zigzag bulb
    near the line behind the head lights, so the streak reads across several rows.
    Returns False once it has burnt out."""
    age = clock - m["t0"]
    x = age * m["v"]
    ln, mb = m["len"], m["b"]
    if x > ln + tail + 2.0:
        return False
    if age <= 0:
        return True
    ux, uy = m["ux"], m["uy"]
    hx, hy = m["x0"] + ux * x, m["y0"] + uy * x
    e_head = _sn_env(x, ln) * mb
    for i, px_, py_ in st["zz"]:
        rx, ry = px_ - hx, py_ - hy
        dd = -(rx * ux + ry * uy)                   # distance behind the head (negative: ahead)
        if dd < -SN_HEAD_W or dd > tail or dd > x:
            continue
        perp = abs(rx * uy - ry * ux)
        if perp >= 0.85:
            continue
        g = min(1.0, 1.6 * (1.0 - perp / 0.85))
        if dd < 0:
            w = e_head * (1.0 + dd / SN_HEAD_W) ** 2 * g
            c = (hc[0] * w, hc[1] * w, hc[2] * w)
        else:
            wh = e_head * math.exp(-dd / 0.8) * g
            u = dd / tail
            wt = _sn_env(x - dd, ln) * mb * (1.0 - u) * 0.9 * g
            tcol = lerp(hc, tc, min(1.0, u))
            c = (hc[0] * wh + tcol[0] * wt, hc[1] * wh + tcol[1] * wt, hc[2] * wh + tcol[2] * wt)
        a = frame[i]
        k = 1.0 - 0.6 * min(1.0, max(c) * 1.5)
        frame[i] = (max(a[0] * k, c[0]), max(a[1] * k, c[1]), max(a[2] * k, c[2]))
    return True


# ====================================================================== gift wrap

# ====================================================================== advent calendar
