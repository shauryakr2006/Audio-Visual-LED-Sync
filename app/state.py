"""
state.py — Shared runtime globals
==================================
Centralises every mutable singleton that multiple modules need to read *and*
write.  Import this module anywhere; never assign to these names with
  from state import _app       ← wrong (creates a local binding)
Always use:
  import state
  state._app = ...             ← correct (mutates the module attribute)
"""

from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gui import GestoBridge  # only for type hints, never at runtime

# The Tkinter root window (set in main.py after GestoBridge() is created)
_app: "GestoBridge | None" = None

# Set False to signal all threads to exit cleanly
_running: bool = True

# True while BLE is connected
_ble_ok: bool = False

# Callback invoked by the BLE engine to report connection state changes
# Signature: (status: str) -> None   where status in {"connected","disconnected"}
_status_cb = None

# ── Live Digital Twin & Diagnostics telemetry ─────────────────────────────────
_live_rgb: tuple[int, int, int] = (0, 0, 0)
_ble_latency_ms: float = 0.0
_pkt_rate: float = 0.0
_pkt_drops: int = 0
_pkt_times: list[float] = []
_flash_test_req: bool = False
_reconnect_req: bool = False


def set_live_rgb(r: float, g: float, b: float) -> None:
    """Update the current virtual LED preview colour (0–255 per channel)."""
    global _live_rgb
    _live_rgb = (
        max(0, min(255, int(r))),
        max(0, min(255, int(g))),
        max(0, min(255, int(b))),
    )


def record_ble_write(latency_ms: float, ok: bool) -> None:
    """Record a GATT write timing/result for the header diagnostics pill."""
    import time
    global _ble_latency_ms, _pkt_rate, _pkt_drops
    now = time.monotonic()
    if ok:
        _ble_latency_ms = 0.3 * latency_ms + 0.7 * _ble_latency_ms if _ble_latency_ms else latency_ms
        _pkt_times.append(now)
        cutoff = now - 1.0
        while _pkt_times and _pkt_times[0] < cutoff:
            _pkt_times.pop(0)
        _pkt_rate = float(len(_pkt_times))
    else:
        _pkt_drops += 1

