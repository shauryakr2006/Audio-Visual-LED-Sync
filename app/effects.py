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
from color_utils import clip255
from config import WRITE_UUID, gs


# ── Shared write helper ───────────────────────────────────────────────────────
_last_pkt: tuple[int, int, int] | None = None
_last_pkt_t: float = 0.0


async def _write(client, r: float, g: float, b: float):
    """Update live preview, apply WB + CT gains, and send ELK-BLEDOM command."""
    global _last_pkt, _last_pkt_t
    state.set_live_rgb(r, g, b)
    r8 = clip255(r * gs("wb_r") * gs("ct_r"))
    g8 = clip255(g * gs("wb_g") * gs("ct_g"))
    b8 = clip255(b * gs("wb_b") * gs("ct_b"))
    pkt = (r8, g8, b8)
    now = time.monotonic()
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


def _dim(r: float, g: float, b: float, pct: float) -> tuple[float, float, float]:
    f = pct / 100.0
    return r * f, g * f, b * f


# ── Effect ticks ──────────────────────────────────────────────────────────────

async def tick_solid(client):
    await _write(client, *_dim(*gs("color"), gs("brightness")))
    await asyncio.sleep(0.10)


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
