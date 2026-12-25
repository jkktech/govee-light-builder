"""Looks made for the house as it was laid out on the House page (house.py).

    trickle       drops start at the top of each roof, run down the slopes light by light,
                  along the eaves and sides, and fall onto the roof below.
    house_colors  a colour for each part: peaks, corners, slopes, flat eaves, sides.
    peak_burst    fireworks that go off at the roof's own peaks.
    lights_out    a countdown: the lights go out from the eaves up to the peaks.

trickle needs only the lights' positions, so it plays on any mapped house.
"""
from __future__ import annotations

import math
import time

from ..color import hash01
from ..effects import Param, frame_effect
from ..house import ZONES

NEAR = 2.5            # neighbours on the strand further apart than this are on different roofs
LEVEL = 0.05
MAX_DT = 0.25
MAX_DROPS = 400


def links(px, idx) -> dict[int, list[int]]:
    """Each light's neighbours along the strand that hang right next to it."""
    out = {i: [] for i in idx}
    for a, b in zip(idx, idx[1:]):
        p, q = px[a], px[b]
        if b == a + 1 and p.mac == q.mac and math.hypot(p.x - q.x, p.y - q.y) <= NEAR:
            out[a].append(b)
            out[b].append(a)
    return out


def tops(px, near) -> list[list[int]]:
    """Level stretches with nothing higher next to them (a peak's two lights, a flat roof)."""
    out, seen = [], set()
    for i in near:
        if i in seen:
            continue
        group, todo, top = [], [i], True
        seen.add(i)
        while todo:
            a = todo.pop()
            group.append(a)
            for b in near[a]:
                if px[b].y > px[a].y + LEVEL:
                    top = False
                elif b not in seen and px[b].y >= px[a].y - LEVEL:
                    seen.add(b)
                    todo.append(b)
        if top:
            out.append(group)
    return out


def route(px, near, start: int, seed: int) -> list[tuple[float, int]]:
    """Where a drop from `start` goes: [(how far it has come, light)]."""
    at, out, seen, k = 0.0, [(0.0, start)], {start}, start
    while True:
        nxt = [b for b in near[k] if b not in seen and px[b].y <= px[k].y + LEVEL]
        low = [b for b in nxt if px[b].y < px[k].y - LEVEL]
        if low or nxt:
            n = (low or nxt)[int(hash01(seed, k) * len(low or nxt)) % len(low or nxt)]
            at += 1.0
        else:                                    # the end of this roof: onto the first light below
            under = [b for b in near if b not in seen and px[b].y < px[k].y - 0.6 and abs(px[b].x - px[k].x) <= NEAR]
            if not under:
                return out
            n = max(under, key=lambda b: (round(px[b].y, 1), -abs(px[b].x - px[k].x)))
            at += max(1.0, (px[k].y - px[n].y) / 2)      # falling is twice as quick as running
        seen.add(n)
        out.append((at, n))
        k = n


@frame_effect("trickle", "Rain down the roof", [
    Param("colors", "colors", ["#2f7dff", "#7fc4ff", "#ffffff"], help="drop colours"),
    Param("background", "color", "#000208"),
    Param("rate", "number", 5, "Drops per second", 0.2, 30, 0.2),
    Param("speed", "number", 9, "Speed (bulbs/s)", 1, 40, 0.5),
    Param("tail", "number", 4, "Tail (bulbs)", 0.5, 25, 0.5),
    Param("start", "choice", "every roof", "Starts at", options=["every roof", "the very top"]),
    Param("seed", "int", 1, "Variation", 0, 999, 1),
], "Raindrops start at the top of the house, run down both sides of each peak light by light, along the "
   "eaves and down the sides, and drop onto the roof below.", group="Weather")
def trickle(t, ctx, P, state):
    L, idx = ctx.layout, sorted(ctx.idx)
    frame = [P["background"]] * L.n
    if not idx:
        return frame
    px, sig = L.pixels, (id(L), hash(tuple(idx)), P["start"])
    if state.get("sig") != sig:
        near = links(px, idx)
        tp = tops(px, near)
        tp = [g for g in tp if near[g[0]]] or tp            # rain lands on a lone porch light, it doesn't start there
        if P["start"] == "the very top":
            hi = max(px[g[0]].y for g in tp)
            tp = [g for g in tp if px[g[0]].y >= hi - 0.6]
        state.clear()
        state.update(sig=sig, near=near, tops=tp, drops=[], due=0.0, n=0)
        dt = 4.0                                 # already raining on the first frame
    else:
        dt = min(MAX_DT, max(0.0, ctx.dt))
    drops, tail, speed = state["drops"], P["tail"], P["speed"]
    for d in drops:
        d[0] += dt * speed
    state["due"] += dt * P["rate"]
    while state["due"] >= 1.0:
        state["due"] -= 1.0
        state["n"] += 1
        s = P["seed"] * 7919 + state["n"]
        g = state["tops"][int(hash01(s, 1) * len(state["tops"])) % len(state["tops"])]
        i = g[int(hash01(s, 2) * len(g)) % len(g)]
        drops.append([state["due"] / P["rate"] * speed, route(px, state["near"], i, s), hash01(s, 3)])
    state["drops"] = drops = [d for d in drops if d[0] < d[1][-1][0] + 5 * tail][-MAX_DROPS:]
    cols = P["colors"] or [(1.0, 1.0, 1.0)]
    for pos, path, h in drops:
        col = cols[int(h * len(cols)) % len(cols)]
        for at, i in path:
            back = pos - at
            if back < -1.0:
                break
            b = 1.0 + back if back < 0 else math.exp(-back / tail)       # slides in, then fades behind
            if b > 0.02:
                a = frame[i]
                frame[i] = tuple(max(a[c], col[c] * b) for c in range(3))
    return frame


@frame_effect("house_colors", "Colour each part", [
    Param("peaks", "color", "#ff0000", "Peak lights"),
    Param("corners", "color", "#00ff20", "Corners"),
    Param("slopes", "color", "#ffb060", "Gable slopes"),
    Param("eaves", "color", "#ffb060", "Flat eaves"),
    Param("sides", "color", "#ffb060", "Sides"),
    Param("porch", "color", "#ffb060", "Porch lights"),
], "One colour for the peak lights, one for the corners, and one each for the slopes, the flat eaves, the "
   "sides and the porch lights. Put the lights on your house first, on the House page.", group="Paint & countdown")
def house_colors(t, ctx, P, state):
    frame = [P["eaves"]] * ctx.layout.n
    for part, p in (("side", "sides"), ("slope", "slopes"), ("corner", "corners"), ("peak", "peaks"), ("porch", "porch")):
        for i in ctx.layout.zones.get(ZONES[part], ()):
            frame[i] = P[p]
    return frame


@frame_effect("peak_burst", "Bursts from the peaks", [
    Param("colors", "colors", ["#ff2010", "#ffffff", "#2050ff", "#ffb020", "#20ff60"], help="one colour a burst, in turn"),
    Param("every", "number", 0.8, "Seconds between bursts", 0.2, 10, 0.1),
    Param("speed", "number", 14, "How fast it spreads", 3, 60, 1),
    Param("reach", "number", 1.0, "How far it goes", 0.2, 2, 0.05, help="1: right across the house"),
    Param("embers", "number", 0.6, "Embers left behind", 0, 1, 0.05),
    Param("from", "choice", "peaks in turn", "Bursts from", options=["peaks in turn", "every peak at once"]),
    Param("seed", "int", 1, "Variation", 0, 999, 1),
], "Fireworks that go off at the peaks of your own roof: a ring of light shoots down both sides and out across the "
   "house, and leaves embers that crackle out.", group="Party")
def peak_burst(t, ctx, P, state):
    L, idx = ctx.layout, sorted(ctx.idx)
    frame = [(0.0, 0.0, 0.0)] * L.n
    if not idx:
        return frame
    px, sig = L.pixels, (id(L), hash(tuple(idx)))
    if state.get("sig") != sig:
        near = links(px, idx)
        tp = [g for g in tops(px, near) if near[g[0]]] or [idx]
        hi, lo = max(px[g[0]].y for g in tp), min(px[i].y for i in idx)
        tp = [g for g in tp if px[g[0]].y > lo + 0.5 * (hi - lo)] or tp                   # real peaks, not the ends of a low eave
        mid = [(sum(px[i].x for i in g) / len(g), sum(px[i].y for i in g) / len(g)) for g in tp]
        state.update(sig=sig, far=[[math.dist((px[i].x, px[i].y), m) for i in idx] for m in mid],
                     wide=max(1.0, max(px[i].x for i in idx) - min(px[i].x for i in idx)))
    far, every, speed = state["far"], P["every"], P["speed"]
    span = state["wide"] * 0.6 * P["reach"]
    cols, life = P["colors"] or [(1.0, 1.0, 1.0)], span / speed + 1.6
    n = int(t / every)
    for k in range(max(0, n - int(life / every)), n + 1):
        age, col = t - k * every, cols[k % len(cols)]
        srcs = range(len(far)) if P["from"] == "every peak at once" else [(k + int(hash01(P["seed"], k // len(far)) * len(far))) % len(far)]
        ring = age * speed
        for s in srcs:
            for j, i in enumerate(idx):
                d = far[s][j]
                if d > span or d > ring + 3:
                    continue
                b = math.exp(-((d - ring) / 1.3) ** 2) * (1 - 0.6 * d / span)
                if d < 2.2:                                                       # the flash itself
                    b = max(b, math.exp(-age * 6))
                back = age - d / speed
                if back > 0 and P["embers"] > 0:
                    b = max(b, P["embers"] * math.exp(-back * 2.2) * (0.35 + 0.65 * hash01(i * 31 + k, int(t * 14))))
                if b > 0.02:
                    a = frame[i]
                    frame[i] = tuple(max(a[c], col[c] * b) for c in range(3))
    return frame


@frame_effect("lights_out", "Lights go out, then zero", [
    Param("target", "number", 0, "Target time (unix seconds; 0 = demo loop)"),
    Param("seconds", "int", 10, "Count the last (s)", 3, 600, 1),
    Param("colors", "colors", ["#ffd000", "#ff8000"], help="the lights that are still on, from the peaks down"),
], "A countdown: the lights go out one after the other, from the ends of the eaves up to the peaks, with a beat every "
   "second. The last ones at the top go out at zero, then a white flash.", group="Paint & countdown")
def lights_out(t, ctx, P, state):
    L, idx = ctx.layout, ctx.idx
    frame = [(0.0, 0.0, 0.0)] * L.n
    if not idx:
        return frame
    px, sig, secs = L.pixels, (id(L), hash(tuple(sorted(idx)))), P["seconds"]
    if state.get("sig") != sig:
        mid = (min(px[i].x for i in idx) + max(px[i].x for i in idx)) / 2
        state.update(sig=sig, order=sorted(idx, key=lambda i: (-round(px[i].y, 1), abs(px[i].x - mid))))
    left = P["target"] - time.time() if P["target"] else secs - t % (secs + 2)
    if left <= 0:
        b = max(0.0, 1 + left / 0.7)
        for i in idx:
            frame[i] = (b, b, b)
        return frame
    order, cols = state["order"], P["colors"] or [(1.0, 1.0, 1.0)]
    on = len(order) * min(1.0, left / secs)
    beat = 0.45 + 0.55 * math.exp(-4 * ((-left) % 1.0))
    for r, i in enumerate(order):
        if r < on:
            f = r / max(1, len(order) - 1) * (len(cols) - 1)
            a, b = cols[int(f)], cols[min(len(cols) - 1, int(f) + 1)]
            last = r + 1.5 > on and left < secs                                   # the next to go: white for a moment
            frame[i] = (1.0, 1.0, 1.0) if last else tuple((a[c] + (b[c] - a[c]) * (f % 1)) * beat for c in range(3))
    return frame
