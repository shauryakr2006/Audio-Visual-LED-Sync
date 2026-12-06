# Audio-Visual-LED-Sync — Project Context

> **Status:** Codebase analysed (v3.6.x). Ready for feature planning & development.  
> **Target Platform:** Windows 10 / 11 (Python 3.10+)  
> **Hardware Target:** Single-colour RGB LED strips using the ELK-BLEDOM / Lotus Lantern / Triones / Gesto BLE protocol.

---

## 1. Overview

**Audio-Visual-LED-Sync** (internally `GestoBridge`) is a Windows desktop application that controls an ELK-BLEDOM Bluetooth Low Energy (BLE) RGB LED strip in real time. It supports Screen Sync (Ambilight), Music Sync ("Prism Engine" via WASAPI loopback), solid colours, dynamic effects, global hotkeys, system tray integration, process-based auto-triggers, night schedules, and album-art colour extraction.

---

## 2. Tech Stack & Dependencies

Defined in `requirements.txt`:
- **BLE:** `bleak>=0.21.1` (WinRT backend on Windows)
- **Screen Capture:** `mss>=9.0.1`
- **Audio Loopback:** `pyaudiowpatch>=0.2.12` (primary), `sounddevice>=0.4.6` (fallback)
- **DSP / Math:** `numpy>=1.26.0`
- **GUI & Tray:** `tkinter` (stdlib), `pystray>=0.19.5`, `Pillow>=10.0.0`
- **Process Monitoring:** `psutil>=5.9.0` (optional, required for Auto-Trigger)
- **Packaging:** `pyinstaller` (used by `app/build_exe.py`)

---

## 3. Architecture & Threading Model

Entry point: `app/main.pyw`

The application runs 5 concurrent execution contexts:
1. **Main Thread (`Tk`)**: Runs `GestoBridge` (`app/gui.py`), the Tkinter control panel.
2. **BLE Daemon Thread (`BLE`)**: Runs an `asyncio` event loop (`app/ble_engine.py`) managing `BleakClient` with exponential-backoff reconnect (2s → 30s) and dispatching per-mode tick functions.
3. **Background Loop Thread (`BgLoop`)**: Runs `bg_loop()` (`app/auto_trigger.py`) on a 3-second tick for process auto-triggers (VLC, Spotify, custom), night-mode scheduling, and album-art polling.
4. **Hotkey Daemon Thread (`HotKey`)**: Runs `hotkey_thread()` (`app/hotkeys.py`) using Win32 `RegisterHotKey` + `PeekMessageW` for 6 global hotkeys (`Ctrl+Alt+G/M/Right/Up/Down/V`).
5. **System Tray Thread (`Tray`)**: `pystray.Icon.run_detached()` (`app/tray.py`), started *after* `state._app` is assigned so callbacks don't race.

Cross-thread communication:
- Shared runtime state lives in `app/state.py` (`_app`, `_running`, `_ble_ok`, `_status_cb`).
- Persistent settings live in `app/config.py` (`_S` dict guarded by `threading.Lock`, accessed via `gs(key)` / `ss(key, val)` and saved to `app/avls_settings.json`).
- Background threads marshal GUI updates onto the Tk main thread via `state._app.after(0, ...)`.

---

## 4. Module Breakdown

| File | Lines | Responsibility |
| :--- | :---: | :--- |
| `MacAddFinder.py` | 58 | Standalone CLI scanner using `BleakScanner` to find compatible ELK-BLEDOM/Gesto/Triones MAC addresses. |
| `app/main.pyw` | 66 | Boots settings, colour temp, daemon threads, Tk window, and system tray; handles clean shutdown. |
| `app/config.py` | 156 | Hardware constants (`MAC_ADDR`, `WRITE_UUID`), mode IDs/labels, default `_S` settings dict, thread-safe `gs`/`ss`, JSON persistence (`avls_settings.json`). |
| `app/state.py` | 29 | Mutable runtime globals (`_app`, `_running`, `_ble_ok`, `_status_cb`). |
| `app/ble_engine.py` | 86 | Persistent `BleakClient` loop, mode-change audio start/stop, and `_TICKS` dispatcher. |
| `app/color_utils.py` | 110 | 9-byte ELK-BLEDOM command builder (`make_cmd`), `clip255`, `dim`, Kelvin-to-RGB gains (`kelvin_to_gains`), Windows DWM accent detection (`get_win_accent`), color history (`push_color_history`). |
| `app/effects.py` | 106 | Shared `_write` helper (applies `wb_*` and `ct_*` gains) and async tick functions: `tick_solid`, `tick_breathe`, `tick_rainbow`, `tick_strobe`, `tick_wave`, `tick_candle`. |
| `app/screen_sync.py` | 123 | `mss` monitor-1 capture, saturation×brightness weighted average, standard path (smoothing + correction + gamma) vs. low-latency path (~16 ms). |
| `app/audio_engine.py` | 665 | "Prism Engine" WASAPI loopback capture (`pyaudiowpatch` / `sounddevice`), spectral/beat analysis, and `tick_music`. |
| `app/album_art.py` | 124 | Reads Spotify window title via Win32 `EnumWindows`, queries iTunes Search API, downloads art, extracts dominant vivid hue (`extract_dominant_hue`). |
| `app/auto_trigger.py` | 202 | 3s background loop for VLC/Spotify/custom process triggers, midnight-spanning night schedule, and Windows startup registry helpers. |
| `app/hotkeys.py` | 108 | Win32 `RegisterHotKey` listener for 6 global shortcuts. |
| `app/tray.py` | 115 | `pystray` icon, mode submenu, toggle, open, and clean quit sequence. |
| `app/gui.py` | 1313 | `GestoBridge` Tkinter UI (dark theme, sidebar modes, footer sliders/ON-OFF, settings, scenes, etc.). |
| `app/build_exe.py` | 178 | Generates `.ico` and runs PyInstaller (`--onefile --windowed`) with hidden imports. |

---

## 5. Hardware Protocol

- **Service UUID (discovery):** `0000fff0-0000-1000-8000-00805f9b34fb`
- **Write Characteristic UUID:** `0000fff3-0000-1000-8000-00805f9b34fb`
- **Command Format (9 bytes, `response=False`):**
  `[0x7e, 0x00, 0x05, 0x03, R, G, B, 0x00, 0xef]`
- **Color Pipeline:** Raw RGB → Brightness scaling → White Balance (`wb_r`, `wb_g`, `wb_b`) → Color Temperature (`ct_r`, `ct_g`, `ct_b`) → `clip255` → GATT write.

---

## 6. Build & Run

- **Run from source:** `python app/main.pyw` (note: `README.md` currently says `python app/main.py`).
- **Find MAC address:** `python MacAddFinder.py`
- **Build `.exe`:** `python app/build_exe.py`
