"""Modulators (LFOs) that drive any numeric effect/FX parameter.

Spec stored with a layer: "mod": {"<param>": {"shape": "sine", "rate": 0.2,
"depth": 0.5, "phase": 0, "sync": false, "beats": 4}}
  shape  sine | triangle | saw | square | random (smooth) | step (sample & hold)
  rate   cycles per second (when not synced)
  sync   follow the master tempo; one cycle = `beats` beats
  depth  -1..1, fraction of half the parameter's range (negative inverts)

A layer's "mod" may also hold "_opacity": the layer's How strong (opacity, 0..1) moves the
same way (scene.Layer), e.g. a layer that breathes in and out.
"""
from __future__ import annotations

import math

from .color import hash01, noise2

SHAPES = ["sine", "triangle", "saw", "square", "random", "step"]


SPECIALS = ("_opacity",)      # moving settings that aren't an effect's own: the layer's "How strong"
NUMBERS = ("rate", "depth", "phase", "beats")
FLAGS = ("sync", "enabled")
# how far each number may go: far past anything Create offers, and small enough that
# clock x rate + phase stays a finite number on every frame (a huge rate would otherwise
# overflow and fail 20 times a second instead of being refused when it is saved)
LIMITS = {"rate": (-100.0, 100.0, "cycles a second"), "depth": (-100.0, 100.0, ""),
          "phase": (-1e6, 1e6, "cycles"), "beats": (0.0, 1e4, "beats")}


def _num_ok(v) -> bool:
    if isinstance(v, bool):
        return False
    try:
        return math.isfinite(float(v))
    except (TypeError, ValueError, OverflowError):
        return False


def check(mods, where: str = "") -> None:
    """A layer's (or extra's) "mod" specs: ValueError, in plain words, for anything that
    would fail while the lights play: a source other than the LFO, a shape that isn't one, a number that isn't a
    number or is too big to keep working (LIMITS), a switch that isn't on or off. Checked
    once when a scene is read (and so when it is saved), never per frame."""
    if not mods:
        return
    if not isinstance(mods, dict):
        raise ValueError(f"{where}moving settings must be an object")
    for name, spec in mods.items():
        if not isinstance(name, str) or not name:
            raise ValueError(f"{where}a moving setting has no name")
        if name.startswith("_") and name not in SPECIALS:
            raise ValueError(f"{where}{name!r} isn't a setting that can move; use one of the effect's "
                             f"settings or {', '.join(SPECIALS)}")
        label = "How strong" if name == "_opacity" else repr(name)
        if not isinstance(spec, dict):
            raise ValueError(f"{where}the moving setting for {label} must be an object")
        src = spec.get("source", "lfo")
        if src != "lfo":
            raise ValueError(f"{where}{label} follows {src!r}, which this version can't do")
        shape = spec.get("shape", "sine")
        if shape not in SHAPES:
            raise ValueError(f"{where}{label} moves in a {shape!r} shape, which isn't one; "
                             f"use one of: {', '.join(SHAPES)}")
        for k in NUMBERS:
            if k in spec and not _num_ok(spec[k]):
                raise ValueError(f"{where}{label}: {k} must be a number (it is {spec[k]!r})")
            if k in spec:
                lo, hi, unit = LIMITS[k]
                if not lo <= float(spec[k]) <= hi:
                    raise ValueError(f"{where}{label}: {k} must be between {lo:g} and {hi:g}"
                                     f"{' ' + unit if unit else ''} (it is {spec[k]!r})")
        for k in FLAGS:
            if k in spec and not isinstance(spec[k], (bool, int)):
                raise ValueError(f"{where}{label}: {k} must be true or false (it is {spec[k]!r})")


def wave(shape: str, ph: float, seed: int = 0) -> float:
    """Bipolar wave value in -1..1 for phase `ph` in cycles."""
    f = ph % 1.0
    if shape == "triangle":
        return 1 - 4 * abs(f - 0.5)
    if shape == "saw":
        return 2 * f - 1
    if shape == "square":
        return 1.0 if f < 0.5 else -1.0
    if shape == "random":
        return noise2(ph, 0.5, seed + 17) * 2 - 1
    if shape == "step":
        return hash01(math.floor(ph), seed + 29) * 2 - 1
    return math.sin(2 * math.pi * ph)


def apply(spec: dict, base: float, lo: float | None, hi: float | None, clock: float,
          bpm: float = 120.0, seed: int = 0, is_int: bool = False, beats: float | None = None) -> float:
    """beats: the layer's beat count (integrated over tempo changes, so a tempo change
    never makes a synced LFO jump); None works it out from clock and bpm."""
    if not spec or spec.get("enabled") is False:
        return base
    if spec.get("sync"):
        b = clock * (bpm / 60.0) if beats is None else beats
        cycles = b / max(0.125, float(spec.get("beats", 4)))
    else:
        cycles = clock * float(spec.get("rate", 0.2))
    cycles += float(spec.get("phase", 0))
    half = (hi - lo) / 2 if lo is not None and hi is not None else (abs(base) or 1.0)
    v = base + float(spec.get("depth", 0.5)) * half * wave(spec.get("shape", "sine"), cycles, seed)
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return round(v) if is_int else v
