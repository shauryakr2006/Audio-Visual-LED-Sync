"""
effects.py — LED effect tick functions
=======================================
Each async function runs once per BLE frame for its corresponding mode.
They share the same write helper so white-balance and colour-temperature
gains are applied uniformly before every BLE transmission.
"""

from __future__ import annotations

import asyncio
import colorsys
import math
import random
import time

import state
import wiz_sync
from color_utils import clip255
from config import WRITE_UUID, gs


# ── Shared write & crossfade helper ───────────────────────────────────────────
_last_pkt: tuple[int, int, int] | None = None
_last_pkt_t: float = 0.0

_last_raw_rgb: tuple[float, float, float] = (0.0, 0.0, 0.0)
_fade_from: tuple[float, float, float]    = (0.0, 0.0, 0.0)
_fade_start: float = 0.0
_fade_dur: float   = 0.0


def trigger_crossfade(duration: float = 0.32) -> None:
    """Start a smooth crossfade from the last output RGB over *duration* seconds."""
    global _fade_from, _fade_start, _fade_dur
    _fade_from  = _last_raw_rgb
    _fade_start = time.monotonic()
    _fade_dur   = max(0.0, duration)


def is_crossfading() -> bool:
    """Return True while a crossfade transition is in progress."""
    return _fade_dur > 0.0 and (time.monotonic() - _fade_start) < _fade_dur


async def write_rgb(client, r: float, g: float, b: float):
    """Apply crossfade, update live preview, apply WB+CT gains, and send BLE packet."""
    global _last_pkt, _last_pkt_t, _last_raw_rgb
    now = time.monotonic()
    if _fade_dur > 0.0:
        elapsed = now - _fade_start
        if elapsed < _fade_dur:
            t = elapsed / _fade_dur
            t = t * t * (3.0 - 2.0 * t)   # smoothstep
            r = _fade_from[0] + (r - _fade_from[0]) * t
            g = _fade_from[1] + (g - _fade_from[1]) * t
            b = _fade_from[2] + (b - _fade_from[2]) * t

    _last_raw_rgb = (r, g, b)
    state.set_live_rgb(r, g, b)
    # WiZ bulb uses its own calibrated diodes, so skip the strip's wb_* gains
    wiz_sync.send_rgb(
        clip255(r * gs("ct_r")),
        clip255(g * gs("ct_g")),
        clip255(b * gs("ct_b")),
    )
    r8 = clip255(r * gs("wb_r") * gs("ct_r"))
    g8 = clip255(g * gs("wb_g") * gs("ct_g"))
    b8 = clip255(b * gs("wb_b") * gs("ct_b"))
    pkt = (r8, g8, b8)
    if pkt == _last_pkt and (now - _last_pkt_t) < 1.0:
        return
    _last_pkt = pkt
    _last_pkt_t = now
    t0 = time.perf_counter()
    try:
        wrote = await client.write_gatt_char(
            WRITE_UUID,
            bytearray([0x7e, 0x00, 0x05, 0x03, r8, g8, b8, 0x00, 0xef]),
            response=False,
        )
        if wrote is not False:
            state.record_ble_write((time.perf_counter() - t0) * 1000.0, True)
    except Exception:
        state.record_ble_write(0.0, False)
        raise


_write = write_rgb


def _dim(r: float, g: float, b: float, pct: float) -> tuple[float, float, float]:
    f = pct / 100.0
    return r * f, g * f, b * f


# ── Effect ticks ──────────────────────────────────────────────────────────────

async def tick_solid(client):
    await _write(client, *_dim(*gs("color"), gs("brightness")))
    await asyncio.sleep(0.025 if is_crossfading() else 0.10)


async def tick_breathe(client):
    period = 0.5 + (1 - gs("speed") / 100) * 5.5
    t      = (time.monotonic() % period) / period
    lvl    = (math.sin(t * math.tau - math.pi / 2) + 1) / 2
    if gs("breathe_rainbow"):
        hue = (time.monotonic() / 12.0) % 1.0
        rgb = [x * 255 for x in colorsys.hsv_to_rgb(hue, 1.0, 1.0)]
    else:
        rgb = list(gs("color"))
    await _write(client, *_dim(*rgb, gs("brightness") * lvl))
    await asyncio.sleep(0.030)


async def tick_wave(client):
    wc = gs("wave_colors")
    n  = len(wc)
    if not n:
        await asyncio.sleep(0.05)
        return
    period  = 0.5 + (1 - gs("speed") / 100) * 9.5
    t       = (time.monotonic() % period) / period * n
    idx     = int(t) % n
    nxt     = (idx + 1) % n
    frac    = t - int(t)
    blended = [wc[idx][i] * (1 - frac) + wc[nxt][i] * frac for i in range(3)]
    await _write(client, *_dim(*blended, gs("brightness")))
    await asyncio.sleep(0.030)


async def tick_candle(client):
    hue = random.uniform(0.033, 0.095)
    flk = random.uniform(0.45, 1.00)
    rgb = [x * 255 for x in colorsys.hsv_to_rgb(hue, 0.93, flk)]
    await _write(client, *_dim(*rgb, gs("brightness")))
    await asyncio.sleep(0.05 + (1 - gs("speed") / 100) * 0.35)
