# Audio-Visual-LED-Sync (v4.5) 🎨✨

> **Sync your RGB LED strip to music, screen content, and dynamic effects with real-time responsiveness.**

Transform any compatible Bluetooth Low Energy (BLE) RGB LED strip into an immersive audio-visual display. Control brightness, speed, and colour in real time with a sleek Windows desktop app featuring an in-app BLE strip scanner, global hotkeys, presets, and low-latency syncing algorithms.

---

## ✨ Features

- **🔍 In-App BLE Strip Scanner** — Scan for nearby LED strips directly in **Settings → Hardware Configuration** with auto-recognition for multiple strip types and one-click connect.
- **🎼 Screen Sync** — Matches your LED strip to the dominant colours on your screen (standard smoothed + low-latency modes).
- **🎶 Music Sync (Prism Engine)** — Reacts to system audio via WASAPI loopback with beat detection, spectral analysis, BPM phase rotation, and Spotify album-art colour extraction.
- **🎨 Effects** — Solid Color, Breathing (with optional Rainbow Cycle toggle), Color Wave, and Candlelight.
- **⚡ Advanced Controls** — White balance tuning, colour temperature (Kelvin), custom presets, and **Make Default** to persist your preferred configuration across restarts.
- **💡 Philips A60 WiZ Bulb Sync** — Optional local UDP sync (port `38899`, zero cloud) with auto-discovery, dedicated white LED handling, and automatic save/restore of the bulb's previous state when toggled. Google Home and the WiZ app keep working normally.
- **🎬 Automation** — Auto-trigger modes based on running apps (VLC, Spotify, or custom processes), night schedules, and **Start minimized on boot** (enabled by default).
- **⌨️ Global Hotkeys & System Tray** — Control your lights and WiZ sync without opening the app window.

### Global Hotkeys

| Hotkey | Action |
| :--- | :--- |
| `Ctrl+Alt+G` | Toggle strip on/off |
| `Ctrl+Alt+M` | Open control panel |
| `Ctrl+Alt+→` | Cycle to next mode |
| `Ctrl+Alt+↑` / `↓` | Brightness +10 % / −10 % |
| `Ctrl+Alt+V` | Paste clipboard hex colour |
| `Ctrl+Alt+B` | Toggle WiZ bulb sync on/off (restores previous bulb state) |

---

## 🎯 Compatibility

Works on **Windows 10 / 11** with BLE RGB LED strips including:
- **ELK-BLEDOM / Lotus Lantern / Gesto**
- **Triones / HappyLight**
- **MagicHome / LEDnet**
- **Generic BLE LED strips**

---

## 📦 Installation & Running from Source

**Requirements:**
- Python 3.10+
- A Windows PC with Bluetooth

**Steps:**
1. Clone the repository:
   ```bash
   git clone https://github.com/shauryakr2006/Audio-Visual-LED-Sync.git
   cd Audio-Visual-LED-Sync
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the app:
   ```bash
   python app/main.pyw
   ```

---

## 🚀 Quick Start

1. Launch the app (`python app/main.pyw` or `Audio-Visual-LED-Sync.exe`).
2. Open **Settings ⚙** in the sidebar.
3. Click **Scan for Strips** under **Hardware Configuration**, then click **Connect** on your LED strip (or paste its MAC address manually).
4. Select a mode from the sidebar (Screen Sync, Music Sync, Solid Color, Breathing, etc.).
5. Adjust **Brightness**, **Speed**, and **Colour** using the footer controls, and optionally click **Make Default** in Settings to save your setup as the app default.

---

## 🛠️ Building the Standalone `.exe`

Double-click `build.bat` (or run `.\build.bat` in PowerShell).  
This automatically installs `pyinstaller` / `pillow` if needed and outputs `Audio-Visual-LED-Sync.exe` directly into the root folder.

---

## 🐛 Troubleshooting

- **Strip won't connect:** Ensure Bluetooth is on, the strip is powered, and the correct device is selected in **Settings → Hardware Configuration**.
- **Music Sync is silent:** Install the recommended audio backend by running `pip install pyaudiowpatch` and restart the app.
- **Colours look wrong:** Adjust **White Balance** or **Colour Temperature** in Settings.
