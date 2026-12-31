"""
config.py — Hardware constants, settings store & persistence
=============================================================
All mode names, the settings dict ``_S``, and the thread-safe gs/ss helpers
live here.  No GUI imports; safe to import from any module.
"""

import json
import os
import sys
import threading

# ── Hardware ─────────────────────────────────────────────────────────────────
MAC_ADDR   = "BE:37:63:00:0C:80"
WRITE_UUID = "0000fff3-0000-1000-8000-00805f9b34fb"

if getattr(sys, "frozen", False):
    _BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    _BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SETTINGS_PATH = os.path.join(_BASE_DIR, "avls_settings.json")
DEFAULTS_PATH = os.path.join(_BASE_DIR, "avls_defaults.json")

# ── Mode identifiers ──────────────────────────────────────────────────────────
M_SYNC    = "screen_sync"
M_MUSIC   = "music_sync"
M_SOLID   = "solid"
M_BREATHE = "breathing"
M_WAVE    = "wave"
M_CANDLE  = "candle"

MODE_LABEL = {
    M_SYNC:    "Screen Sync",
    M_MUSIC:   "Music Sync",
    M_SOLID:   "Solid Color",
    M_BREATHE: "Breathing",
    M_WAVE:    "Color Wave",
    M_CANDLE:  "Candlelight",
}

EFFECT_MODES = [M_SOLID, M_BREATHE, M_WAVE, M_CANDLE]
LED_MODES    = [M_SYNC, M_MUSIC] + EFFECT_MODES

# ── Thread lock ───────────────────────────────────────────────────────────────
_lock = threading.Lock()

# ── Default settings ──────────────────────────────────────────────────────────
# FIX: removed duplicate keys that existed in v3.5 (_S had sample_region,
#      black_thresh, smoothing, sc_correction, gamma defined twice).
_S: dict = {
    "mac_address":     MAC_ADDR,
    "mode":            M_SOLID,
    "strip_on":        True,
    "color":           [0, 255, 140],
    "brightness":      75,
    "speed":           50,

    # White Balance
    "wb_r":            1.00,
    "wb_g":            0.57,
    "wb_b":            0.49,

    # Color Temperature
    "ct_k":            6500,
    "ct_r":            1.00,
    "ct_g":            1.00,
    "ct_b":            1.00,

    # Screen Sync
    "sample_region":   0.50,
    "black_thresh":    15,
    "smoothing":       0.30,
    "sc_correction":   [1.0, 1.0, 0.85],
    "gamma":           2.2,
    "sc_low_latency":  False,

    # Music Sync
    "music_mode":      "spectrum",
    "music_sens":      75,
    "music_color":     [0, 180, 255],
    "album_art_enabled":           False,
    "selected_audio_device":       -1,
    "selected_audio_device_type":  "",

    # Effects
    "wave_colors":     [[255, 0, 80], [0, 180, 255], [255, 160, 0]],
    "breathe_rainbow": False,

    # Color history
    "color_history":   [],
    "auto_trigger":    False,
    "auto_restore":    True,
    "auto_vlc":        True,
    "auto_spotify":    True,

    # Custom app triggers  [{process, mode, label}]
    "custom_triggers": [],

    # Startup
    "startup_with_windows": False,
    "start_minimized":      True,
    "close_to_tray":        True,   # minimize to tray on window close
    "onboarding_done":      False,

    # WiZ Bulb (Philips A60 LAN sync)
    "wiz_enabled":          False,
    "wiz_ip":               "",

    # Schedule / Night mode
    "schedule_enabled":     False,
    "schedule_night_start": "22:00",
    "schedule_night_end":   "07:00",
    "night_brightness":     15,
    "night_mode":           M_SOLID,
    "night_color":          [255, 50, 0],

    # Scenes
    "scenes": {
        "Chill":  {"mode": M_BREATHE, "color": [0, 255, 140],  "brightness": 50,  "speed": 25},
        "Party":  {"mode": M_BREATHE, "color": [255, 0, 80],   "brightness": 100, "speed": 80},
        "Focus":  {"mode": M_SOLID,   "color": [255, 200, 80], "brightness": 65,  "speed": 50},
        "Cinema": {"mode": M_SYNC,    "color": [0, 0, 0],      "brightness": 35,  "speed": 50},
        "Night":  {"mode": M_SOLID,   "color": [255, 40, 0],   "brightness": 8,   "speed": 50},
    },
}


# ── Thread-safe accessors ─────────────────────────────────────────────────────

def gs(key):
    """Get setting (thread-safe)."""
    with _lock:
        return _S[key]


_persist_timer: threading.Timer | None = None
_persist_timer_lock = threading.Lock()


def persist_debounced(delay: float = 0.5) -> None:
    """Schedule a disk write after *delay* seconds, cancelling any pending write."""
    global _persist_timer
    with _persist_timer_lock:
        if _persist_timer is not None:
            _persist_timer.cancel()
        _persist_timer = threading.Timer(delay, _persist)
        _persist_timer.daemon = True
        _persist_timer.start()


def ss(key, val, save: bool = True):
    """Set setting (thread-safe) and persist immediately or debounced."""
    with _lock:
        _S[key] = val
    if save:
        _persist()
    else:
        persist_debounced()


def _persist():
    """Write current settings to JSON on disk (best-effort)."""
    try:
        with open(SETTINGS_PATH, "w") as f:
            json.dump(_S, f, indent=2)
    except Exception:
        pass


def save_as_defaults() -> bool:
    """Save current settings as the user's persistent defaults."""
    try:
        with _lock:
            snap = dict(_S)
        with open(DEFAULTS_PATH, "w") as f:
            json.dump(snap, f, indent=2)
        _persist()
        return True
    except Exception:
        return False


def load_settings():
    """Merge user defaults and saved settings from disk into ``_S`` at startup."""
    for path in (DEFAULTS_PATH, SETTINGS_PATH):
        try:
            if os.path.exists(path):
                with open(path) as f:
                    data = json.load(f)
                with _lock:
                    _S.update(data)
        except Exception:
            pass
    # Migrate removed modes if present in older settings files
    with _lock:
        if _S.get("mode") == "rainbow":
            _S["mode"] = M_BREATHE
            _S["breathe_rainbow"] = True
        elif _S.get("mode") not in LED_MODES:
            _S["mode"] = M_SOLID
        _S.pop("strobe_rainbow", None)
