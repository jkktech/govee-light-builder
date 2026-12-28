"""My house (the House page): where each light hangs on the real house, in 3D.

You draw the lines of lights on the 3D house and then fix single lights: move, add, delete. The list is in
strand order: the first light is the one next to the control box.

Units are 15 inches: x to the right as seen from the street, y up, z away from the street.

Config: cfg.data["house"][mac] = [light, ...], each {"p": [x, y, z]} and, when they apply,
  "new": True               the first light of a line (the cable ran on to another roof before it)
  "k": "peak" | "corner" | "none"   what you said this light is, over what its place says

The house file (house_model.json beside the config, so updates never touch it; loaded on the page) is the
house itself, drawn from its photos: {"faces": [{"p": [[x, y, z], ...], "c": colour name, "uv": [[u, v], ...]
(optional: its place on the photo)}], "photo": picture, "tiles": {colour name: picture},
"edges": [[p, q], ...] the straight runs of roof edge a light can hang from,
"lines": [[p, q, ...], ...] where lights most likely run, "peaks": [{"name", "at": [x, y, z]}, ...]}.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from .config import write_json

SIDE = 0.45          # how much of a side's depth the flat picture shows, so its lights don't pile up on one spot
ZONES = {"peak": "Peak lights", "corner": "Corners", "slope": "Gable slopes", "eave": "Flat eaves", "side": "Sides", "porch": "Porch lights"}
KINDS = ("peak", "corner", "none")
MAX_LIGHTS = 2000
PLAN = "plan"        # lights placed before any light box is set up; they move to the first boxes that are


def lights(cfg, mac: str) -> list[dict]:
    h = cfg.data.get("house")
    v = h.get(mac) if isinstance(h, dict) else None
    return v if isinstance(v, list) else []


def lines(ls: list[dict]) -> list[list[int]]:
    """The strand's lights (their places in the list), line by line."""
    out: list[list[int]] = []
    for j, x in enumerate(ls):
        if not out or x.get("new"):
            out.append([])
        out[-1].append(j)
    return out


def _dir(a, b) -> tuple[float, float, float]:
    d = [v - u for u, v in zip(a, b)]
    n = math.hypot(*d) or 1.0
    return d[0] / n, d[1] / n, d[2] / n


def parts(ls: list[dict]) -> list[set]:
    """What each light is, from where it hangs: "peak" (the two either side of a point), "corner", and
    "slope", "eave" or "side" for the edge it is on. A light's own "k" wins."""
    out: list[set] = [set() for _ in ls]
    for run in lines(ls):
        P = [ls[j]["p"] for j in run]
        n, y = len(P), [p[1] for p in P]
        D = [_dir(a, b) for a, b in zip(P, P[1:])]
        for i in range(n):
            near = D[max(0, i - 1):i + 1] or [(1.0, 0.0, 0.0)]
            dy, dz = (max(abs(d[k]) for d in near) for k in (1, 2))
            out[run[i]].add("slope" if dy > 0.25 else "side" if dz > 0.7 else "eave")
        tops: set[int] = set()
        for m in range(1, n - 1):
            if y[m] < y[m - 1] or y[m] <= y[m + 1] or y[m] - min(y[m - 1], y[m + 1]) < 0.2:
                continue
            lo, hi = m - 1, m + 1
            if abs(y[lo] - y[hi]) < 0.15:                 # it hangs right at the point
                tops |= {m}
            else:
                pair = {m, lo if y[lo] > y[hi] else hi}
                a, b = min(pair) - 1, max(pair) + 1
                if (a < 0 or y[a] < y[m] - 0.25) and (b >= n or y[b] < y[m] - 0.25):
                    tops |= pair
        bend = [0.0] * n
        for i in range(1, n - 1):
            c = sum(u * v for u, v in zip(D[i - 1], D[i]))
            bend[i] = math.degrees(math.acos(max(-1.0, min(1.0, c))))
        turns = {i for i in range(1, n - 1) if bend[i] > 20 and not {i - 1, i, i + 1} & tops
                 and bend[i] >= bend[i - 1] and bend[i] > bend[i + 1]}
        for i in range(n):
            k = ls[run[i]].get("k") or ("peak" if i in tops else "corner" if i in turns else "none")
            if k != "none":
                out[run[i]].add(k)
    return out


def bulbs_in(r) -> list[int]:
    return [k for k in range(r.count) if k not in r.hidden]


def parts_of(r, ls: list[dict]) -> list[set]:
    """parts(), and a light that is a run by itself (a porch light, one bulb in a lantern) is just that."""
    return [{"porch"} for _ in ls] if r.count == 1 else parts(ls)


def names(cfg, ls: list[dict]) -> list[str]:
    """A name for each line: the peak of the house it runs over, or Line 2."""
    peaks, out = model(cfg).get("peaks") or [], []
    for i, run in enumerate(lines(ls)):
        best = min(((math.dist(p["at"], ls[j]["p"]), p["name"]) for p in peaks for j in run), default=(9.0, ""))
        name = best[1] if best[0] < 1.6 and best[1] not in out else f"Line {i + 1}"
        out.append(name)
    return out


def flat(ls: list[dict], bulbs: list[int]) -> dict:
    """The street view the 2D effects draw on: x and y as they are, a side's depth shown a little outward.
    -> {physical bulb: (x, y)}; bulbs past the last light wait on its spot."""
    xy = []
    for run in lines(ls):
        P = [ls[j]["p"] for j in run]
        mid, z0 = (min(p[0] for p in P) + max(p[0] for p in P)) / 2, min(p[2] for p in P)
        xy += [(x + (-SIDE if x < mid else SIDE) * (z - z0), y) for x, y, z in P]
    return {k: xy[min(j, len(xy) - 1)] for j, k in enumerate(bulbs)}


def knots(xy: dict) -> list[list[float]]:
    """Only the lights where the line bends (layout.py draws straight lines between)."""
    ks = sorted(xy)
    out = []
    for a, k, c in zip([None] + ks[:-1], ks, ks[1:] + [None]):
        if a is not None and c is not None:
            f = (k - a) / (c - a)
            if all(abs(xy[a][i] + f * (xy[c][i] - xy[a][i]) - xy[k][i]) < 1e-6 for i in (0, 1)):
                continue
        out.append([k, round(xy[k][0], 4), round(xy[k][1], 4)])
    return out


def zones(cfg, layout) -> list[dict]:
    """The parts as named zones, so any layer can play on just the peaks, the corners, one line..."""
    groups: dict[str, list] = {}
    taken = {r.name for r in layout.runs} | {"all"}
    for r in layout.runs:
        ls, bulbs = lights(cfg, r.mac), bulbs_in(r)
        ps = parts_of(r, ls)
        for j, k in enumerate(bulbs[:len(ls)]):
            for p in ps[j]:
                groups.setdefault(ZONES[p], []).append((r.mac, k))
        for name, run in zip(names(cfg, ls), lines(ls)) if r.count > 1 else ():
            while name in taken:
                name += " 2"
            taken.add(name)
            groups.setdefault(name, []).extend((r.mac, bulbs[j]) for j in run if j < len(bulbs))
    return [{"name": n, "house": True, "parts": [{"run": mac, "from": k, "to": k} for mac, k in v]}
            for n, v in groups.items() if v]


def set_lights(cfg, layout, mac: str, ls: list) -> None:
    """Keep a strand's lights as the page has them. Call with cfg.lock held."""
    r = layout.run(mac)
    if (r is None or r.mac != mac) and not (mac == PLAN and not strands(layout)):
        raise ValueError("that box isn't in the show")
    if not isinstance(ls, list) or len(ls) > MAX_LIGHTS:
        raise ValueError("that isn't a list of lights")
    out = []
    for x in ls:
        p = [round(float(v), 3) for v in x["p"]]
        if len(p) != 3 or not all(math.isfinite(v) and abs(v) <= 500 for v in p):
            raise ValueError("that place is off the map")
        if x.get("k") not in (None, *KINDS):
            raise ValueError("a light is a peak, a corner or neither")
        out.append({"p": p, **({"new": True} if x.get("new") else {}), **({"k": x["k"]} if x.get("k") else {}),
                    **({"inj": True} if x.get("inj") else {})})
    cfg.data.setdefault("house", {})[mac] = out
    cfg.save()


def model_path(cfg) -> Path:
    return Path(cfg.path).parent / "house_model.json"


def model(cfg) -> dict:
    p = model_path(cfg)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_model(cfg, m: dict) -> None:
    """Keep a house file, once every part of it is what the page expects."""
    def nums(v, n):
        return (isinstance(v, list) and len(v) == n and
                all(isinstance(x, (int, float)) and math.isfinite(x) and abs(x) <= 1000 for x in v))

    def picture(v):
        return isinstance(v, str) and v.startswith(("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,"))
    faces, peaks, tiles, edges, lines = (
        m.get(k) or d for k, d in (("faces", []), ("peaks", []), ("tiles", {}), ("edges", []), ("lines", [])))
    try:
        ok = (0 < len(faces) <= 5000 and len(peaks) <= 50 and len(edges) <= 200 and len(lines) <= 50 and len(tiles) <= 20
              and all(isinstance(f["c"], str) and 3 <= len(f["p"]) <= 50 and all(nums(q, 3) for q in f["p"])
                      and ("uv" not in f or len(f["uv"]) == len(f["p"]) and all(nums(q, 2) for q in f["uv"])) for f in faces)
              and all(isinstance(p["name"], str) and nums(p["at"], 3) for p in peaks)
              and all(len(e) == 2 and nums(e[0], 3) and nums(e[1], 3) for e in edges)
              and all(1 < len(n) <= 100 and all(nums(q, 3) for q in n) for n in lines)
              and all(picture(v) for v in tiles.values())
              and (not m.get("photo") or picture(m["photo"])))
    except (KeyError, TypeError, AttributeError):
        ok = False
    if not ok:
        raise ValueError("that isn't a house file")
    write_json(model_path(cfg), {"faces": faces, "peaks": peaks, "tiles": tiles, "edges": edges, "lines": lines,
                                 "photo": m.get("photo"), "moved": bool(m.get("moved"))},
               separators=(",", ":"))


def save_edges(cfg, edges, lines) -> None:
    """The eave lines as you moved them, kept in the house file."""
    m = model(cfg)
    if not m:
        raise ValueError("load your 3D house first")
    save_model(cfg, {**m, "edges": edges, "lines": lines, "moved": True})


def strands(layout) -> list:
    return [r for r in layout.runs if r.count > 1 and r.mac != PLAN]


def hand_over(cfg, layout) -> list:
    """A light box is here now: the lights placed before it are its own, as many as it has bulbs, then the next box's.
    Parts made by hand go along. -> the runs that got lights. Call with cfg.lock held, and save."""
    boxes, ls = [r for r in strands(layout) if not lights(cfg, r.mac)], lights(cfg, PLAN)
    if not ls or not boxes:
        return []
    new = [(r.mac, k) for r in boxes for k in bulbs_in(r)]       # the plan's lights in order -> each one's box and bulb
    for z in cfg.data.get("zones") or []:
        if isinstance(z, dict) and z.get("mine"):
            z["parts"] = [{"run": new[p["from"]][0], "from": new[p["from"]][1], "to": new[p["from"]][1]} if p.get("run") == PLAN else p
                          for p in z.get("parts") or [] if p.get("run") != PLAN or p["from"] < len(new)]
    for i, r in enumerate(boxes):
        n = len(ls) if r is boxes[-1] else len(bulbs_in(r))
        cfg.data["house"][r.mac], ls = ls[:n], ls[n:]
    del cfg.data["house"][PLAN]
    return [r for r in boxes if lights(cfg, r.mac)]


def view(cfg, layout) -> dict:
    out = []
    for r in layout.runs:
        ls = lights(cfg, r.mac)
        out.append({"mac": r.mac, "name": r.name, "bulbs": bulbs_in(r), "lights": ls, "names": names(cfg, ls),
                    "parts": [sorted(p) for p in parts_of(r, ls)], "lamp": r.count == 1, "plan": r.mac == PLAN,
                    "cloud": bool((cfg.devices.get(r.mac, {}).get("cloud") or {}).get("enabled"))})
    if not strands(layout) and not any(r["plan"] for r in out):      # nothing placed yet
        ls = lights(cfg, PLAN)
        out.append({"mac": PLAN, "name": "Your lights", "bulbs": [], "lights": ls, "names": names(cfg, ls),
                    "parts": [sorted(p) for p in parts(ls)], "lamp": False, "cloud": False, "plan": True})
    at = {r["mac"]: {k: j for j, k in enumerate(r["bulbs"])} for r in out}
    return {"runs": out, "pixels": [[p.mac, at[p.mac][p.local]] for p in layout.pixels],
            "model": model_path(cfg).exists(), "used": any(isinstance(z, dict) and z.get("house") for z in cfg.data.get("zones") or [])}
