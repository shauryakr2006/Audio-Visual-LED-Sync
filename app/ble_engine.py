"""
ble_engine.py — BLE connection loop & mode dispatcher
======================================================
Manages the persistent BleakClient connection with exponential-backoff retry,
dispatches to per-mode tick functions, and starts/stops the audio engine
whenever the mode changes to/from Music Sync.
"""

from __future__ import annotations

import asyncio

from bleak import BleakClient, BleakError, BleakScanner

import state
from audio_engine import start_audio, stop_audio, tick_music
from config import (M_MUSIC, M_SYNC, gs,
                    M_BREATHE, M_CANDLE, M_SOLID, M_WAVE)
from effects import tick_breathe, tick_candle, tick_solid, tick_wave
from screen_sync import close_mss, init_mss, tick_sync

# ── Strip auto-recognition ────────────────────────────────────────────────────
_STRIP_PROFILES = [
    ("ELK-BLEDOM / Gesto",    ["elk", "bledom", "melk", "gesto", "lotus"], ["0000fff0-0000-1000-8000-00805f9b34fb"]),
    ("Triones / HappyLight",  ["triones", "qhm", "happylight"],            ["0000ffd0-0000-1000-8000-00805f9b34fb", "0000ffd5-0000-1000-8000-00805f9b34fb"]),
    ("MagicHome / LEDnet",    ["lednet", "ledble", "zengge", "flux"],      ["0000ffe5-0000-1000-8000-00805f9b34fb", "0000ff00-0000-1000-8000-00805f9b34fb"]),
    ("Generic BLE LED Strip", ["led", "strip", "rgb", "light", "lamp", "clk", "bj_led", "sp10", "sp11"], []),
]


def classify_strip(name: str, service_uuids: list[str]) -> str | None:
    """Return a human-readable strip type if the BLE device looks like an LED strip, else None."""
    lname = (name or "").lower()
    luuids = {u.lower() for u in (service_uuids or [])}
    for label, keywords, uuids in _STRIP_PROFILES:
        if any(u in luuids for u in uuids) or any(k in lname for k in keywords):
            return label
    return None


async def _scan_async(timeout: float = 6.0) -> list[dict]:
    devices = await BleakScanner.discover(timeout=timeout, return_adv=True)
    found = []
    for _addr, (device, adv) in devices.items():
        name = device.name or "Unknown Device"
        uuids = list(adv.service_uuids or [])
        strip_type = classify_strip(name, uuids)
        if strip_type:
            found.append({
                "name": name,
                "address": device.address,
                "rssi": adv.rssi if adv.rssi is not None else -100,
                "type": strip_type,
            })
    found.sort(key=lambda d: d["rssi"], reverse=True)
    return found


def scan_led_strips(timeout: float = 6.0) -> list[dict]:
    """Synchronously scan for compatible BLE LED strips (safe to call from a worker thread)."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_scan_async(timeout=timeout))
    finally:
        loop.close()


# ── Mode → tick function map ──────────────────────────────────────────────────
_TICKS = {
    M_SOLID:   tick_solid,
    M_BREATHE: tick_breathe,
    M_WAVE:    tick_wave,
    M_CANDLE:  tick_candle,
    M_MUSIC:   tick_music,
    M_SYNC:    tick_sync,
}


async def _ble_engine():
    state._ble_ok = False
    init_mss()
    retry     = 2.0
    prev_mode = None

    while state._running:
        target_mac = gs("mac_address")
        try:
            async with BleakClient(target_mac, timeout=12.0) as client:
                state._ble_ok = True
                retry         = 2.0
                if state._status_cb:
                    state._status_cb("connected")

                while state._running and client.is_connected and gs("mac_address") == target_mac:
                    mode = gs("mode")

                    # Start/stop audio on mode transitions
                    if mode != prev_mode:
                        if prev_mode == M_MUSIC:
                            stop_audio()
                        if mode == M_MUSIC:
                            start_audio()
                        prev_mode = mode

                    if not gs("strip_on"):
                        from effects import _write
                        await _write(client, 0, 0, 0)
                        await asyncio.sleep(0.10)
                        continue

                    await _TICKS.get(mode, tick_solid)(client)

        except Exception:
            pass   # BleakError, OSError, etc. — retry below

        state._ble_ok = False
        if state._status_cb:
            state._status_cb("disconnected")
        if state._running:
            await asyncio.sleep(retry)
            retry = min(retry * 1.5, 30.0)

    stop_audio()
    close_mss()


def ble_thread_main():
    """Entry point for the BLE daemon thread."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(_ble_engine())
