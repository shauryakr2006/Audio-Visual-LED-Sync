"""
wiz_sync.py — Local UDP sync for Philips A60 WiZ Connected bulbs
================================================================
Talks directly to WiZ bulbs on UDP port 38899 (no cloud, no extra deps)
so Google Home / WiZ app remain fully functional alongside local sync.
"""

from __future__ import annotations

import json
import socket
import threading
import time

from config import gs

WIZ_PORT = 38899
_MIN_INTERVAL = 0.11  # ~9 Hz cap to avoid flooding ESP Wi-Fi buffers

_lock = threading.Lock()
_sock: socket.socket | None = None
_last_pkt: tuple[int, int, int, int] | None = None
_last_t: float = 0.0
_saved_pilot: dict | None = None


def _get_sock() -> socket.socket:
    global _sock
    if _sock is None:
        _sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    return _sock


def _clean_pilot(res: dict) -> dict | None:
    """Build a valid setPilot params dict from a getPilot result."""
    if not isinstance(res, dict):
        return None
    if not res.get("state", False):
        return {"state": False}
    params: dict = {"state": True}
    if "dimming" in res and res["dimming"]:
        params["dimming"] = max(10, min(100, int(res["dimming"])))
    if res.get("sceneId", 0) > 0:
        params["sceneId"] = int(res["sceneId"])
        if res.get("speed", 0) > 0:
            params["speed"] = int(res["speed"])
        return params
    if res.get("temp", 0) > 0:
        params["temp"] = int(res["temp"])
        return params
    has_ch = False
    for ch in ("r", "g", "b", "c", "w"):
        val = int(res.get(ch, 0) or 0)
        if val > 0:
            params[ch] = min(255, val)
            has_ch = True
    return params if has_ch else {"state": True}


def _fetch_pilot(ip: str, timeout: float = 0.5) -> dict | None:
    """Query current bulb state via getPilot so we can restore it later."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(timeout)
        for _ in range(2):
            try:
                sock.sendto(b'{"method":"getPilot","params":{}}', (ip, WIZ_PORT))
                data, _ = sock.recvfrom(2048)
                res = json.loads(data.decode("utf-8")).get("result")
                pilot = _clean_pilot(res)
                if pilot:
                    return pilot
            except socket.timeout:
                continue
        return None
    except Exception:
        return None
    finally:
        sock.close()


def set_enabled(enable: bool) -> bool:
    """Enable or disable WiZ sync, saving/restoring the bulb's previous state."""
    global _saved_pilot, _last_pkt, _last_t
    from config import ss

    ip = str(gs("wiz_ip") or "").strip()
    if enable:
        if not gs("wiz_enabled"):
            _saved_pilot = _fetch_pilot(ip) if ip else None
            with _lock:
                _last_pkt = None
                _last_t = 0.0
        ss("wiz_enabled", True)
    else:
        ss("wiz_enabled", False)
        with _lock:
            pilot, _saved_pilot = _saved_pilot, None
            _last_pkt = None
        if pilot and ip:
            payload = json.dumps({"method": "setPilot", "params": pilot}).encode("utf-8")
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                sock.settimeout(0.4)
                for _ in range(2):
                    sock.sendto(payload, (ip, WIZ_PORT))
                    try:
                        sock.recvfrom(1024)
                        break
                    except socket.timeout:
                        continue
            except OSError:
                pass
            finally:
                sock.close()
    return bool(gs("wiz_enabled"))


def _rgb_to_pilot(r8: int, g8: int, b8: int) -> dict:
    """Convert 0-255 dimmed RGB into a WiZ setPilot params dict."""
    mx = max(r8, g8, b8)
    if mx <= 0:
        return {"state": False}
    mn = min(r8, g8, b8)
    dimming = max(10, min(100, round(mx / 255.0 * 100)))
    # Near-white colors use the bulb's dedicated white LEDs instead of RGB
    if (mx - mn) / mx < 0.08:
        ct_k = max(2200, min(6500, int(gs("ct_k"))))
        return {"state": True, "temp": ct_k, "dimming": dimming}
    # Normalize to full chroma and pass brightness via WiZ dimming (10..100)
    scale = 255.0 / mx
    return {
        "state": True,
        "r": min(255, round(r8 * scale)),
        "g": min(255, round(g8 * scale)),
        "b": min(255, round(b8 * scale)),
        "dimming": dimming,
    }


def send_rgb(r8: int, g8: int, b8: int) -> None:
    """Throttled non-blocking UDP update to the configured WiZ bulb."""
    global _last_pkt, _last_t
    ip = str(gs("wiz_ip") or "").strip()
    if not ip:
        return

    params = _rgb_to_pilot(r8, g8, b8)
    pkt = (
        (0, 0, 0, 0)
        if not params["state"]
        else (
            params.get("temp", -1),
            params.get("r", 0),
            params.get("g", 0),
            params.get("b", 0),
            params["dimming"],
        )
    )
    now = time.monotonic()

    with _lock:
        if not gs("wiz_enabled"):
            return
        if pkt == _last_pkt and (now - _last_t) < 1.0:
            return
        if pkt != _last_pkt and (now - _last_t) < _MIN_INTERVAL:
            return
        _last_pkt = pkt
        _last_t = now
        payload = json.dumps({"method": "setPilot", "params": params}).encode("utf-8")
        try:
            _get_sock().sendto(payload, (ip, WIZ_PORT))
        except OSError:
            pass


def discover(timeout: float = 1.5) -> list[dict]:
    """Broadcast getSystemConfig on UDP 38899 and return responding WiZ bulbs."""
    found: dict[str, dict] = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(0.3)
        sock.sendto(b'{"method":"getSystemConfig","params":{}}', ("255.255.255.255", WIZ_PORT))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                data, addr = sock.recvfrom(2048)
            except socket.timeout:
                continue
            ip = addr[0]
            if ip in found:
                continue
            try:
                res = json.loads(data.decode("utf-8")).get("result", {})
                found[ip] = {"ip": ip, "mac": res.get("mac", "")}
            except Exception:
                found[ip] = {"ip": ip, "mac": ""}
    finally:
        sock.close()
    return list(found.values())
