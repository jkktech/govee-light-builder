"""The beat on the master tempo (tap tempo): what beat-timed looks keep time with."""
from __future__ import annotations

import math

NO_BEAT = 99.0                       # an age meaning "there hasn't been one"


def tempo_beat(clock: float, bpm: float, beats: float | None = None) -> tuple[float, float]:
    """(phase, beat_age) on the master tempo."""
    bpm = max(20.0, float(bpm or 120.0))
    b = clock * bpm / 60.0 if beats is None else beats
    ph = b % 1.0
    return ph, ph * 60.0 / bpm


def env(beat_age: float, decay: float) -> float:
    """A beat's flash: 1 on the beat, falling away exponentially."""
    if beat_age >= NO_BEAT:
        return 0.0
    return math.exp(-max(0.0, beat_age) / max(0.01, decay))


def pulse(ctx, decay: float = 0.25, beats: float | None = None) -> dict:
    """The beat for this frame: {"beat": 0..1 flash, "level" (a gentle kick-drum envelope),
    "beat_age", "phase", "count": whole beats so far or None}.

    beats: the layer's beat count (ctx.beats), integrated over tempo changes so it never
    jumps; effects that step on each beat should count changes of ``count``."""
    ph, age = tempo_beat(ctx.clock, getattr(ctx, "bpm", 120.0), beats)
    return {"beat": env(age, decay), "level": 0.45 + 0.35 * env(age, 0.35), "beat_age": age, "phase": ph,
            "count": None if beats is None else math.floor(beats)}
