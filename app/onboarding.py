"""
onboarding.py — First-run setup wizard for Audio-Visual-LED-Sync
=================================================================
Guides new users through:
  1. BLE LED Strip discovery & Flash Test
  2. Audio loopback verification
  3. Quick-start summary & global hotkeys
"""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk

import audio_engine
import state
from ble_engine import scan_led_strips
from color_utils import WIN_ACCENT, apply_dark_titlebar
from config import gs, ss

C = dict(
    bg     = "#0a0a0a",
    panel  = "#111111",
    panel2 = "#181818",
    panel3 = "#222222",
    accent = WIN_ACCENT,
    acc2   = "#ff3c6e",
    acc3   = "#7b61ff",
    text   = "#e4e4e4",
    dim    = "#6e6e6e",
    border = "#242424",
)


class OnboardingWizard(tk.Toplevel):
    """3-step modal setup wizard launched on first run or from Settings."""

    def __init__(self, parent, on_mac_selected=None):
        super().__init__(parent)
        self._on_mac_selected = on_mac_selected
        self._step = 0
        self._found_strips: list[dict] = []

        self.title("Welcome — Audio-Visual-LED-Sync Setup")
        self.configure(bg=C["bg"])
        self.geometry("540x430")
        self.resizable(False, False)
        apply_dark_titlebar(self)

        # Header
        hdr = tk.Frame(self, bg=C["panel"], height=54)
        hdr.pack(fill=tk.X)
        hdr.pack_propagate(False)
        tk.Label(hdr, text="AV-LED", font=("Segoe UI", 13, "bold"),
                 bg=C["panel"], fg=C["accent"]).pack(side=tk.LEFT, padx=(20, 2))
        tk.Label(hdr, text="SETUP WIZARD", font=("Segoe UI", 13, "bold"),
                 bg=C["panel"], fg=C["text"]).pack(side=tk.LEFT)
        self._step_lbl = tk.Label(hdr, text="Step 1 of 3", font=("Consolas", 9),
                                  bg=C["panel"], fg=C["dim"])
        self._step_lbl.pack(side=tk.RIGHT, padx=20)
        tk.Frame(self, bg=C["border"], height=1).pack(fill=tk.X)

        # Content container
        self._body = tk.Frame(self, bg=C["bg"])
        self._body.pack(fill=tk.BOTH, expand=True, padx=24, pady=18)

        # Footer navigation
        tk.Frame(self, bg=C["border"], height=1).pack(fill=tk.X)
        ftr = tk.Frame(self, bg=C["panel"], height=52)
        ftr.pack(fill=tk.X)
        ftr.pack_propagate(False)

        self._skip_btn = tk.Label(
            ftr, text=" Skip Setup ", font=("Segoe UI", 9),
            bg=C["panel"], fg=C["dim"], cursor="hand2", padx=10, pady=5,
        )
        self._skip_btn.pack(side=tk.LEFT, padx=16)
        self._skip_btn.bind("<Button-1>", lambda _e: self._finish())

        self._next_btn = tk.Label(
            ftr, text=" Next  → ", font=("Segoe UI", 9, "bold"),
            bg=C["accent"], fg="#000000", cursor="hand2", padx=14, pady=6,
        )
        self._next_btn.pack(side=tk.RIGHT, padx=18, pady=10)
        self._next_btn.bind("<Button-1>", lambda _e: self._go_next())

        self._back_btn = tk.Label(
            ftr, text=" ← Back ", font=("Segoe UI", 9),
            bg=C["panel3"], fg=C["text"], cursor="hand2", padx=12, pady=6,
        )
        self._back_btn.pack(side=tk.RIGHT, padx=6, pady=10)
        self._back_btn.bind("<Button-1>", lambda _e: self._go_back())

        self._render_step()
        self.transient(parent)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._finish)

    # ── Navigation ────────────────────────────────────────────────────────────
    def _go_next(self):
        if self._step < 2:
            self._step += 1
            self._render_step()
        else:
            self._finish()

    def _go_back(self):
        if self._step > 0:
            self._step -= 1
            self._render_step()

    def _finish(self):
        ss("onboarding_done", True)
        self.destroy()

    def _clear_body(self):
        for w in self._body.winfo_children():
            w.destroy()

    def _render_step(self):
        self._clear_body()
        self._step_lbl.config(text=f"Step {self._step + 1} of 3")
        self._back_btn.config(
            fg=C["text"] if self._step > 0 else C["dim"],
            bg=C["panel3"] if self._step > 0 else C["panel2"],
        )
        self._next_btn.config(text=" Finish ✓ " if self._step == 2 else " Next  → ")

        if self._step == 0:
            self._render_ble_step()
        elif self._step == 1:
            self._render_audio_step()
        else:
            self._render_ready_step()

    # ── Step 1: BLE Strip Discovery ───────────────────────────────────────────
    def _render_ble_step(self):
        tk.Label(self._body, text="1. Connect Your BLE LED Strip",
                 font=("Segoe UI", 12, "bold"), bg=C["bg"], fg=C["text"]).pack(anchor=tk.W)
        tk.Label(
            self._body,
            text="Scan for nearby ELK-BLEDOM, Triones, or MagicHome BLE strips.\n"
                 "No strip handy? You can skip and use the live Digital Twin preview.",
            font=("Segoe UI", 9), bg=C["bg"], fg=C["dim"], justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(4, 10))

        ctrl = tk.Frame(self._body, bg=C["bg"])
        ctrl.pack(fill=tk.X, pady=(0, 8))

        self._scan_btn = tk.Label(
            ctrl, text=" 🔍 Scan for Strips ", font=("Segoe UI", 9, "bold"),
            bg=C["panel3"], fg=C["accent"], cursor="hand2", padx=10, pady=5,
        )
        self._scan_btn.pack(side=tk.LEFT)
        self._scan_btn.bind("<Button-1>", lambda _e: self._start_scan())

        self._flash_btn = tk.Label(
            ctrl, text=" ⚡ Flash Test ", font=("Segoe UI", 9, "bold"),
            bg=C["panel3"], fg=C["acc3"], cursor="hand2", padx=10, pady=5,
        )
        self._flash_btn.pack(side=tk.LEFT, padx=(8, 0))
        self._flash_btn.bind("<Button-1>", lambda _e: self._flash_test())

        self._ble_msg = tk.Label(
            ctrl, text=f"Current: {gs('mac_address')}",
            font=("Consolas", 8), bg=C["bg"], fg=C["dim"],
        )
        self._ble_msg.pack(side=tk.RIGHT)

        self._list_frame = tk.Frame(self._body, bg=C["panel2"],
                                    highlightthickness=1, highlightbackground=C["border"])
        self._list_frame.pack(fill=tk.BOTH, expand=True)
        self._render_scan_results()

    def _render_scan_results(self):
        for w in self._list_frame.winfo_children():
            w.destroy()
        if not self._found_strips:
            tk.Label(
                self._list_frame,
                text="Click 'Scan for Strips' above to discover nearby Bluetooth LED controllers.",
                font=("Segoe UI", 9), bg=C["panel2"], fg=C["dim"],
            ).pack(expand=True)
            return

        cur = gs("mac_address").upper()
        for dev in self._found_strips[:5]:
            addr = dev["address"]
            row = tk.Frame(self._list_frame, bg=C["panel2"])
            row.pack(fill=tk.X, padx=8, pady=4)
            is_cur = (addr.upper() == cur)
            tk.Label(row, text=f"{dev['name']}  ({dev['type']})",
                     font=("Segoe UI", 9, "bold"), bg=C["panel2"],
                     fg=C["accent"] if is_cur else C["text"]).pack(side=tk.LEFT)
            tk.Label(row, text=f"{addr}  {dev['rssi']} dBm",
                     font=("Consolas", 8), bg=C["panel2"], fg=C["dim"]).pack(side=tk.LEFT, padx=10)
            btn = tk.Label(
                row,
                text=" Selected ✓ " if is_cur else " Select ",
                font=("Consolas", 8, "bold"),
                bg=C["accent"] if is_cur else C["panel3"],
                fg="#000" if is_cur else C["text"],
                cursor="hand2", padx=8, pady=3,
            )
            btn.pack(side=tk.RIGHT)
            btn.bind("<Button-1>", lambda _e, a=addr: self._select_strip(a))

    def _start_scan(self):
        self._scan_btn.config(text=" Scanning… ", fg=C["dim"])
        self._ble_msg.config(text="Scanning BLE (6s)…")

        def _worker():
            try:
                found = scan_led_strips(timeout=6.0)
            except Exception:
                found = []
            self.after(0, lambda: self._on_scan_done(found))

        threading.Thread(target=_worker, daemon=True, name="OnboardScan").start()

    def _on_scan_done(self, found: list[dict]):
        if not self.winfo_exists():
            return
        self._found_strips = found
        self._scan_btn.config(text=" 🔍 Scan for Strips ", fg=C["accent"])
        self._ble_msg.config(text=f"Found {len(found)} strip(s)")
        self._render_scan_results()

    def _select_strip(self, addr: str):
        ss("mac_address", addr)
        if self._on_mac_selected:
            self._on_mac_selected(addr)
        self._ble_msg.config(text=f"Selected: {addr}")
        self._render_scan_results()

    def _flash_test(self):
        if state._ble_ok:
            state._flash_test_req = True
            self._ble_msg.config(text="Flashing strip…")
        else:
            self._ble_msg.config(text="Not connected yet — connecting…")

    # ── Step 2: Audio Loopback Verification ───────────────────────────────────
    def _render_audio_step(self):
        tk.Label(self._body, text="2. System Audio Loopback",
                 font=("Segoe UI", 12, "bold"), bg=C["bg"], fg=C["text"]).pack(anchor=tk.W)
        tk.Label(
            self._body,
            text="Music Sync (Prism Engine) captures your Windows audio output in real time.",
            font=("Segoe UI", 9), bg=C["bg"], fg=C["dim"],
        ).pack(anchor=tk.W, pady=(4, 12))

        card = tk.Frame(self._body, bg=C["panel2"], padx=14, pady=12,
                        highlightthickness=1, highlightbackground=C["border"])
        card.pack(fill=tk.X, pady=4)

        info = audio_engine.get_audio_status()
        be = "pyaudiowpatch (WASAPI)" if audio_engine._PAW_OK else (
            "sounddevice (fallback)" if audio_engine._SD_OK else "None installed"
        )
        tk.Label(card, text=f"Audio Backend:   {be}", font=("Consolas", 9),
                 bg=C["panel2"], fg=C["accent"] if audio_engine._PAW_OK else C["text"]).pack(anchor=tk.W)
        tk.Label(card, text=f"Capture Status:  {info['status']}  {info['device']}",
                 font=("Consolas", 9), bg=C["panel2"], fg=C["dim"]).pack(anchor=tk.W, pady=(4, 0))

        tk.Label(
            self._body,
            text="Tip: Play music or a YouTube video and switch to 'Music Sync' to see\n"
                 "the 6-band FFT spectrum & beat pulse react live.",
            font=("Segoe UI", 9), bg=C["bg"], fg=C["dim"], justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(14, 0))

    # ── Step 3: Ready & Hotkeys ───────────────────────────────────────────────
    def _render_ready_step(self):
        tk.Label(self._body, text="3. You're Ready to Sync!",
                 font=("Segoe UI", 12, "bold"), bg=C["bg"], fg=C["accent"]).pack(anchor=tk.W)
        tk.Label(
            self._body,
            text="Use global hotkeys anytime—even while gaming or in full-screen:",
            font=("Segoe UI", 9), bg=C["bg"], fg=C["dim"],
        ).pack(anchor=tk.W, pady=(4, 12))

        card = tk.Frame(self._body, bg=C["panel2"], padx=14, pady=12,
                        highlightthickness=1, highlightbackground=C["border"])
        card.pack(fill=tk.X)
        shortcuts = [
            ("Ctrl + Alt + G",     "Toggle LED strip ON / OFF"),
            ("Ctrl + Alt + Right", "Cycle through modes"),
            ("Ctrl + Alt + Up/Dn", "Adjust brightness ±10%"),
            ("Ctrl + Alt + M",     "Jump to Music Sync"),
            ("Ctrl + Alt + V",     "Jump to Screen Sync"),
        ]
        for keys, desc in shortcuts:
            r = tk.Frame(card, bg=C["panel2"])
            r.pack(fill=tk.X, pady=3)
            tk.Label(r, text=keys, font=("Consolas", 9, "bold"),
                     bg=C["panel2"], fg=C["acc3"], width=22, anchor=tk.W).pack(side=tk.LEFT)
            tk.Label(r, text=desc, font=("Segoe UI", 9),
                     bg=C["panel2"], fg=C["text"]).pack(side=tk.LEFT)
