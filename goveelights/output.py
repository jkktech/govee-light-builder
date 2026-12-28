"""Output layer. Effects never see this: the engine hands each output a frame
per run (physical bulb order, ints 0..255), and the output delivers it.

Another kind of light: implement Output and route its runs to it with MultiOutput.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Protocol, Sequence

from . import colororder, house
from . import protocol as p
from .lan import GoveeLan
from .streamer import Streamer

log = logging.getLogger(__name__)
REALTIME_REFRESH_S = 60.0   # re-assert realtime this often: under the ~90 s session some boxes give
RGB = tuple[int, int, int]


class Output(Protocol):
    def start(self) -> None: ...
    def send_frame(self, run_id: str, pixels: Sequence[RGB]) -> None: ...
    def stop(self) -> None: ...


class GoveeRazerOutput:
    """Per-pixel frames over the undocumented `razer` LAN command.

    Identical frames are not resent every tick (saves Wi-Fi airtime), but are
    refreshed every `refresh_s` so a lost UDP packet or a dropped realtime
    session self-heals."""

    def __init__(self, lan: GoveeLan, devices: dict[str, dict], refresh_s: float = 1.0,
                 streamers: dict[str, Streamer] | None = None):
        self.lan = lan
        self.devices = devices       # mac -> config entry (ip, rgbw)
        self.refresh_s = refresh_s
        self.streamers = streamers if streamers is not None else {}
        self._last: dict[str, tuple] = {}
        self._last_t: dict[str, float] = {}
        self._retry_at: dict[str, float] = {}    # mac -> when to retry a failed enable
        self.hand_back = False                   # True: released boxes stay on, for the Govee app (its own scene shows)
        self._retrying: set[str] = set()
        self.retry_s = 15.0
        # Bumped by stop(): an enable already running (retry thread) from an earlier
        # session must not put a released box back in realtime.
        self.gen = 0
        self.release_retry_s = 3.0               # 0 = no second disable pass
        self._bad: set[str] = set()              # boxes whose frames the protocol rejects
        self.health = None                       # outhealth.OutputHealth (the controller sets it)

    def _streamer(self, mac: str) -> Streamer:
        s = self.streamers.get(mac)
        if s is None:
            s = self.streamers[mac] = Streamer(self.lan, self.devices[mac]["ip"])
        s.ip = self.devices[mac]["ip"]
        return s

    def start(self, force: bool = False):
        """Put every box in realtime mode. force=True re-sends the enable even if we
        think a box is already in realtime: the Govee app may have taken it back."""
        self.gen += 1                            # cancels a pending second release pass
        self.hand_back = False
        for mac in list(self.devices):
            try:
                s = self._streamer(mac)
                s.stop_anim()
                if force or not s.realtime:
                    s.enable()
                s.set_keepalive(REALTIME_REFRESH_S)
                self._retry_at.pop(mac, None)
            except OSError as e:
                # One unreachable box (Wi-Fi drop, stale IP) must not keep the others dark,
                # or make going live fail; send_frame retries its enable in the background.
                log.warning("enable %s failed: %s (will retry)", self.devices.get(mac, {}).get("name", mac), e)
                self._retry_at[mac] = time.monotonic() + self.retry_s
        self._last.clear()                       # resend every frame

    def active(self, gen: int) -> bool:
        return self.gen == gen

    def _retry_enable(self, mac: str, gen: int | None = None):
        gen = self.gen if gen is None else gen
        try:
            if not self._streamer(mac).enable(wanted=lambda: self.gen == gen):
                return                           # lights released meanwhile
            self._retry_at.pop(mac, None)
            self._last.pop(mac, None)            # resend the current frame
            log.info("enable %s succeeded on retry", mac)
        except OSError as e:
            log.debug("enable %s retry failed: %s", mac, e)
            if self.gen == gen:
                self._retry_at[mac] = time.monotonic() + self.retry_s
        finally:
            self._retrying.discard(mac)

    def _prepare(self, run_id: str, pixels: Sequence[RGB]):
        """Everything before the UDP send: the box's colour order (colororder.py, the very
        last step, after calibration), the unchanged-frame check, a pending enable retry,
        and the razer packet. Returns (pixels, packet) to send, or None."""
        if run_id == house.PLAN:                 # lights placed before their box: nothing to send to
            return None
        pixels = colororder.apply(colororder.of(self.devices.get(run_id)), pixels)
        key = tuple(pixels)
        now = time.monotonic()
        due = self._retry_at.get(run_id)
        if due is not None and now >= due and run_id not in self._retrying:
            self._retrying.add(run_id)           # enable sleeps ~1.3 s: keep it off the render thread
            threading.Thread(target=self._retry_enable, args=(run_id, self.gen), daemon=True).start()
        if self._last.get(run_id) == key and now - self._last_t.get(run_id, 0) < self.refresh_s:
            if self.health is not None:
                self.health.skipped(run_id)
            return None
        self._last[run_id], self._last_t[run_id] = key, now
        try:
            # RGB only: tested on H805A, 4-byte RGBW frames are read as RGB triplets
            return pixels, p.razer_frame_packet(pixels, False)
        except ValueError as e:
            # e.g. a pixel_count the razer frame cannot carry: keep the other boxes going
            if run_id not in self._bad:
                self._bad.add(run_id)
                log.error("frame for %s rejected: %s", self.devices.get(run_id, {}).get("name", run_id), e)
            if self.health is not None:
                self.health.rejected(run_id, str(e))
            return None

    def _deliver(self, run_id: str, pixels, packet: bytes):
        s = self._streamer(run_id)
        try:
            if hasattr(s, "send_raw"):
                s.send_raw(packet)               # the packet send_frame would build, built ahead
            else:
                s.send_frame(pixels, gradient=False)
            s.frame = pixels                     # the realtime re-assert resends this current frame
            self._bad.discard(run_id)
            if self.health is not None:
                self.health.sent(run_id)
        except OSError as e:
            log.warning("send to %s failed: %s", run_id, e)
            if self.health is not None:
                self.health.error(run_id, getattr(e, "strerror", None) or str(e))
        except ValueError as e:
            if run_id not in self._bad:
                self._bad.add(run_id)
                log.error("frame for %s rejected: %s", self.devices.get(run_id, {}).get("name", run_id), e)
            if self.health is not None:
                self.health.rejected(run_id, str(e))

    def send_frame(self, run_id: str, pixels: Sequence[RGB]):
        ready = self._prepare(run_id, pixels)
        if ready is not None:
            self._deliver(run_id, *ready)

    def send_frames(self, frames: dict) -> None:
        """One tick's frames for every box: every packet is built first, then they go out
        back to back, so all the boxes get the frame within a fraction of a millisecond
        of each other (coordinated effects land together)."""
        ready = []
        for run_id, pixels in frames.items():
            r = self._prepare(run_id, pixels)
            if r is not None:
                ready.append((run_id, r))
        for run_id, (pixels, packet) in ready:
            self._deliver(run_id, pixels, packet)

    def stop(self):
        self.gen += 1
        self._retry_at.clear()
        self._release()
        self._last.clear()
        if self.release_retry_s > 0:
            # Release is fire-and-forget UDP: send it again shortly in case those
            # packets were lost, unless the lights were taken again meanwhile.
            gen = self.gen
            t = threading.Timer(self.release_retry_s, lambda: self.gen == gen and self._release(again=True))
            t.daemon = True
            t.start()

    def _release(self, again: bool = False):
        for mac in list(self.devices):
            try:
                s = self._streamer(mac)
                if again and (s.realtime or getattr(s, "anim", None) is not None):
                    continue                     # someone (diagnostics) has taken it since
                # Taking a box switches it on (Streamer.enable), so letting go must switch it off:
                # only leaving realtime puts its last Govee scene back, lit.
                if not self.hand_back:
                    s.lan.send(s.ip, p.turn_msg(False))
                s.disable()
                if not self.hand_back:
                    s.lan.send(s.ip, p.turn_msg(False))      # some boxes ignore it while in realtime
            except OSError as e:
                log.warning("disable %s failed: %s", mac, e)


class LanBulbOutput:
    """Single bulbs (H6008) that listen on the home network: they know the plain commands
    (on/off, brightness, one colour), not the realtime frames."""
    # shortcut: 10 changes a second is a guess, raise or lower it once a real bulb has been watched
    MIN_GAP_S = 0.1
    REFRESH_S = 5.0                              # a lost packet, or a bulb switched off and on at the wall

    def __init__(self, lan: GoveeLan, devices: dict[str, dict]):
        self.lan, self.devices, self.health, self.lit = lan, devices, None, False
        self._last: dict[str, tuple] = {}        # run id -> (when, colour, brightness)

    def start(self, force: bool = False):
        self.lit = True
        self._last.clear()                       # the first frame switches it on

    def send_frame(self, run_id: str, pixels: Sequence[RGB]):
        ip, now = self.devices[run_id].get("ip"), time.monotonic()
        t, was, was_bri = self._last.get(run_id, (-1e9, None, None))
        if not ip or not pixels or now - t < self.MIN_GAP_S:
            return
        px = colororder.apply(colororder.of(self.devices[run_id]), pixels)[0]
        top = max(px)
        rgb, bri = (tuple(round(v * 255 / top) for v in px), max(1, round(top / 2.55))) if top >= 3 else (None, 0)
        fresh = now - t >= self.REFRESH_S
        msgs = []
        if fresh or (rgb is None) != (was is None):
            msgs.append(p.turn_msg(rgb is not None))
        if rgb and (fresh or bri != was_bri):
            msgs.append(p.brightness_msg(bri))
        if rgb and (fresh or rgb != was):
            msgs.append(p.colorwc_msg(rgb))
        if not msgs:
            return
        self._last[run_id] = (now, rgb, bri)
        self._send(run_id, msgs)

    def _send(self, run_id: str, msgs: list[dict]):
        try:
            for m in msgs:
                self.lan.send(self.devices[run_id]["ip"], m)
            if self.health is not None:
                self.health.sent(run_id)
        except OSError as e:
            log.warning("send to %s failed: %s", run_id, e)
            if self.health is not None:
                self.health.error(run_id, getattr(e, "strerror", None) or str(e))

    def stop(self):
        self.lit = False
        self._off()
        t = threading.Timer(1.0, lambda: self.lit or self._off())      # once more: UDP packets get lost
        t.daemon = True
        t.start()

    def _off(self):
        for run_id, d in self.devices.items():
            if d.get("ip"):
                self._send(run_id, [p.turn_msg(False)])


class MemoryOutput:
    """Keeps the latest frame per run (tests, preview)."""

    def __init__(self):
        self.frames: dict[str, list[RGB]] = {}
        self.count = 0
        self.started = False

    def start(self):
        self.started = True

    def send_frame(self, run_id, pixels):
        self.frames[run_id] = list(pixels)
        self.count += 1

    def stop(self):
        self.started = False


class MultiOutput:
    """Routes each run to the output that drives it (Govee boxes, the Govee cloud)."""

    def __init__(self, govee: GoveeRazerOutput, others: dict[str, object] | None = None):
        self.govee = govee
        self.others = others or {}         # run id -> output
        self.devices = govee.devices       # self-healing and IP checks concern the Govee boxes

    def _all(self):
        yield self.govee
        seen = set()
        for o in self.others.values():
            if id(o) not in seen:
                seen.add(id(o))
                yield o

    def start(self, force: bool = False):
        for o in self._all():                  # one failing output must not stop the others
            try:
                try:
                    o.start(force=force)
                except TypeError:
                    o.start()
            except OSError as e:
                log.warning("output start failed: %s", e)

    def send_frame(self, run_id, pixels):
        (self.others.get(run_id) or self.govee).send_frame(run_id, pixels)

    def send_frames(self, frames: dict):
        """The Govee boxes' frames go out together (GoveeRazerOutput.send_frames)."""
        mine = {k: v for k, v in frames.items() if k not in self.others}
        if mine:
            many = getattr(self.govee, "send_frames", None)
            if many is not None:
                many(mine)
            else:
                for k, v in mine.items():
                    self.govee.send_frame(k, v)
        for k, v in frames.items():
            if k in self.others:
                self.others[k].send_frame(k, v)

    def stop(self):
        for o in self._all():
            try:
                o.stop()
            except OSError as e:
                log.warning("output stop failed: %s", e)

    def _streamer(self, mac):
        return self.govee._streamer(mac)

    @property
    def _last(self):
        return self.govee._last
