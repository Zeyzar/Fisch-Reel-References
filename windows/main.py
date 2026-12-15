from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
from typing import Optional

import cv2
import mss
import numpy as np
import tkinter as tk
from tkinter import ttk
from pynput import keyboard, mouse

APP_DIR = Path(__file__).resolve().parent
LOG_PATH = APP_DIR / "fisch_precision_v1.log"
DEBUG_DIR = APP_DIR / "debug"
logging.basicConfig(filename=LOG_PATH, level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")

CAST_HOLD_SECONDS = 0.35  # quicker cast tap; verify cast power in-game
MIN_CONTROL_CONFIDENCE = 0.14  # accept weaker but plausible marker reads  # uncertain marker reads must never drive the reel
FRAME_DELAY_SECONDS = 0.025
MARKER_LOST_RELEASE_SECONDS = 1.10  # tolerate brief marker flicker without dropping input
REEL_END_SECONDS = 1.25  # absence triggers manual catch verification, never an automatic recast
RECAST_PAUSE_SECONDS = 0.45
DEBUG_SAVE_INTERVAL_SECONDS = 3.0
MAX_PREDICTION_SECONDS = 0.065

from passive_tracker import PinionNoteTracker
from reel_safety import requires_catch_confirmation, should_recast

AUTO_PROFILE = {"control": None, "resilience": None, "verified": False}


@dataclass
class Detection:
    fish_x: Optional[float]
    zone_left: float
    zone_right: float
    confidence: float

    @property
    def center(self) -> float:
        return (self.zone_left + self.zone_right) / 2.0

    @property
    def width(self) -> float:
        return self.zone_right - self.zone_left


class ReelDetector:
    """Detect reel zone and fish marker from ordinary desktop screen pixels."""

    @staticmethod
    def runs(indices: np.ndarray) -> list[tuple[int, int]]:
        if len(indices) == 0:
            return []
        result: list[tuple[int, int]] = []
        start = previous = int(indices[0])
        for raw in indices[1:]:
            value = int(raw)
            if value > previous + 1:
                result.append((start, previous))
                start = value
            previous = value
        result.append((start, previous))
        return result

    def detect(self, bgra: np.ndarray) -> Optional[Detection]:
        if bgra is None or bgra.size == 0:
            return None
        bgr = cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        h, w = hsv.shape[:2]
        if w < 300 or h < 45:
            return None

        # Fisch lighting changes between daytime/nighttime. Keep hue constrained,
        # but lower saturation/value floors so shaded daytime UI remains detectable.
        broad = cv2.inRange(hsv, np.array([30, 38, 38], np.uint8),
                            np.array([116, 255, 255], np.uint8))
        broad = cv2.medianBlur(broad, 3)
        row_counts = np.count_nonzero(broad, axis=1)
        max_row = int(row_counts.max())
        if max_row < max(8, int(w * 0.012)):
            return None

        candidate_rows = np.where(row_counts >= max(6, int(max_row * 0.42)))[0]
        bands = [r for r in self.runs(candidate_rows)
                 if 5 <= (r[1] - r[0] + 1) <= min(56, int(h * 0.65))]
        if not bands:
            return None
        y0, y1 = max(bands, key=lambda r: int(row_counts[r[0]:r[1] + 1].sum()))
        band_h = y1 - y0 + 1

        band = broad[y0:y1 + 1, :]
        col_counts = np.count_nonzero(band, axis=0).astype(np.float32)
        smoothed = np.convolve(col_counts, np.ones(9, np.float32) / 9.0, mode="same")
        active = np.where(smoothed >= max(2.5, band_h * 0.28))[0]
        zones = [r for r in self.runs(active)
                 if max(10, int(w * 0.012)) <= (r[1] - r[0] + 1) <= int(w * 0.98)]
        if not zones:
            return None
        zx0, zx1 = max(zones, key=lambda r: r[1] - r[0] + 1)
        if zx1 <= zx0:
            return None

        # The fish marker can become dimmer under different world lighting.
        marker = cv2.inRange(hsv, np.array([66, 58, 58], np.uint8),
                             np.array([116, 255, 255], np.uint8))
        scores = np.zeros(w, np.float32)
        for outside in (marker[:y0, :], marker[y1 + 1:, :]):
            if outside.shape[0] >= 5:
                kh = min(11, outside.shape[0])
                if kh % 2 == 0:
                    kh -= 1
                opened = cv2.morphologyEx(outside, cv2.MORPH_OPEN,
                                          np.ones((max(3, kh), 1), np.uint8))
                scores += np.count_nonzero(opened, axis=0).astype(np.float32)

        pad = max(5, int(w * 0.02))
        scores[:pad] = 0
        scores[w - pad:] = 0
        zone_confidence = min(
            1.0,
            0.55 * float(np.mean(smoothed[zx0:zx1 + 1])) / max(1.0, band_h) + 0.25
        )
        if float(scores.max()) < 2.0:
            return Detection(None, float(zx0), float(zx1), zone_confidence)
        scores = np.convolve(scores, np.array([0.18, 0.64, 0.18], np.float32), mode="same")
        fish_x = int(np.argmax(scores))
        peak = float(scores[fish_x])
        peak_cols = np.where(scores >= peak * 0.45)[0]
        peak_runs = [r for r in self.runs(peak_cols) if r[0] <= fish_x <= r[1]]
        if not peak_runs or peak_runs[0][1] - peak_runs[0][0] + 1 > 14:
            return Detection(None, float(zx0), float(zx1), zone_confidence)

        confidence = min(1.0, 0.55 * float(np.mean(smoothed[zx0:zx1 + 1])) / max(1.0, band_h)
                         + 0.45 * peak / 18.0)
        if confidence < 0.09:
            return Detection(None, float(zx0), float(zx1), zone_confidence)
        return Detection(float(fish_x), float(zx0), float(zx1), confidence)


class FischAutoApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Fisch Reel Precision • v0.1.0")
        self.root.minsize(460, 560)
        # Compact, resizable panel for common laptop displays.
        self.root.geometry("500x610")
        self.root.minsize(460, 560)
        self.root.resizable(True, True)
        self.theme = {
            "bg": "#F4F1E7", "panel": "#E7EBDD", "panel2": "#D8E2D2",
            "fg": "#183B2B", "muted": "#607567", "accent": "#245B3F",
            "accent_active": "#347653", "danger_bg": "#F2DEDA", "danger_fg": "#8C302A",
        }
        self.root.configure(bg=self.theme["bg"])
        self.root.update_idletasks()
        # Keep the full control panel on-screen on typical Windows displays.
        screen_h = self.root.winfo_screenheight()
        if screen_h >= 650:
            self.root.geometry("500x610")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.detector = ReelDetector()
        self.mode_var = tk.StringVar(value="Normal Reel")
        self.current_profile = dict(AUTO_PROFILE)
        self.detected_control_class = "TRACK BELUM TERDETEKSI"
        self.mouse = mouse.Controller()
        self.input_lock = threading.RLock()
        self.active_profile = dict(self.current_profile)
        self.selected_mode = self.mode_var.get()
        self.events: queue.Queue[str] = queue.Queue()
        self.messages: queue.Queue[tuple[str, str]] = queue.Queue()
        self.stop_event = threading.Event()
        self.confirm_catch_event = threading.Event()
        self.note_hit_event = threading.Event()
        self.note_miss_event = threading.Event()
        self.worker: Optional[threading.Thread] = None
        self.running = False
        self.paused = False
        self.cast_count = 0
        self.reel_count = 0
        self.button_down = False
        self.phase = "IDLE"

        self.listener = keyboard.GlobalHotKeys({
            "<f5>": lambda: self.events.put("note-miss"),
            "<f6>": lambda: self.events.put("confirm-catch"),
            "<f7>": lambda: self.events.put("note-hit"),
            "<f8>": lambda: self.events.put("pause"),
            "<f9>": lambda: self.events.put("stop"),
        })
        self.listener.start()
        self.build_ui()
        self.root.after(100, self.poll)

    def build_ui(self) -> None:
        t = self.theme
        tk.Label(self.root, text="ZEBO FISCH", font=("Segoe UI", 20, "bold"),
                 bg=t["bg"], fg=t["accent"]).pack(pady=(18, 0))
        tk.Label(self.root, text="REEL ASSISTANT  •  SCREEN-BASED",
                 font=("Segoe UI", 9, "bold"), bg=t["bg"], fg=t["muted"]).pack(pady=(3, 14))
        panel = tk.Frame(self.root, bg=t["panel"], highlightthickness=1, highlightbackground="#2b4652")
        panel.pack(fill="x", padx=22, pady=(0, 12))
        tk.Label(panel, text="CONTROL BAR", font=("Segoe UI", 9, "bold"),
                 bg=t["panel"], fg=t["muted"]).pack(pady=(12, 2))
        self.detect_label = tk.Label(panel, text="TRACK BELUM TERDETEKSI", font=("Segoe UI", 16, "bold"),
                                     bg=t["panel"], fg=t["accent"])
        self.detect_label.pack(pady=(0, 3))
        self.profile_note = tk.Label(panel, text="AUTO TRACKING • fokus kontrol sedang & besar",
                                     font=("Segoe UI", 8), bg=t["panel"], fg=t["muted"])
        self.profile_note.pack(pady=(0, 12))
        mode_row = tk.Frame(self.root, bg=t["bg"])
        mode_row.pack(fill="x", padx=22, pady=(0, 9))
        tk.Label(mode_row, text="MODE", font=("Segoe UI", 10, "bold"),
                 bg=t["bg"], fg=t["fg"]).pack(side="left")
        self.mode_box = ttk.Combobox(mode_row, textvariable=self.mode_var, state="readonly", width=28,
                                     values=["Normal Reel", "Pinion Aria (Experimental)", "Oppressor (Basic Reel Only)"])
        self.mode_box.pack(side="right")
        self.status = tk.Label(self.root, text="SIAP — buka Fisch dan equip rod dulu",
                               font=("Segoe UI", 10, "bold"), bg=t["panel2"], fg=t["fg"],
                               relief="flat", padx=10, pady=12, wraplength=420)
        self.status.pack(fill="x", padx=22, pady=(0, 12))
        self.start_btn = tk.Button(self.root, text="START • CAST + REEL", font=("Segoe UI", 10, "bold"),
                                   bg=t["accent"], fg="#F4F1E7", activebackground=t["accent_active"],
                                   activeforeground="#F4F1E7", relief="flat", height=1, command=self.start)
        self.start_btn.pack(fill="x", padx=22, pady=3)
        self.pause_btn = tk.Button(self.root, text="PAUSE / RESUME (F8)", font=("Segoe UI", 9, "bold"),
                                   bg=t["panel2"], fg=t["fg"], activebackground="#C4D1C2",
                                   activeforeground=t["fg"], relief="flat", height=1,
                                   command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(fill="x", padx=22, pady=3)
        self.stop_btn = tk.Button(self.root, text="EMERGENCY STOP (F9)", font=("Segoe UI", 9, "bold"),
                                  bg=t["danger_bg"], fg=t["danger_fg"], activebackground="#633039",
                                  activeforeground=t["danger_fg"], relief="flat", height=1,
                                  command=self.stop, state="disabled")
        self.stop_btn.pack(fill="x", padx=22, pady=3)
        self.confirm_btn = tk.Button(self.root, text="CONFIRM CATCH & CONTINUE (F6)",
                                     font=("Segoe UI", 8, "bold"), bg=t["panel2"], fg=t["fg"],
                                     activebackground="#C4D1C2", relief="flat", height=1,
                                     command=self.confirm_catch, state="disabled")
        self.confirm_btn.pack(fill="x", padx=22, pady=3)
        stats = tk.Frame(self.root, bg=t["bg"])
        stats.pack(fill="x", padx=24, pady=(10, 2))
        self.cast_label = tk.Label(stats, text="Cast: 0", font=("Segoe UI", 10, "bold"), bg=t["bg"], fg=t["fg"])
        self.cast_label.pack(side="left")
        self.reel_label = tk.Label(stats, text="Catch confirmed: 0", font=("Segoe UI", 9, "bold"), bg=t["bg"], fg=t["fg"])
        self.reel_label.pack(side="right")
        tk.Label(self.root, text="F5 = note miss • F6 = confirm catch • F7 = note hit",
                 font=("Segoe UI", 8), bg=t["bg"], fg=t["muted"]).pack(pady=(7, 2))
        tk.Label(self.root, text="F8 = pause/resume • F9 = emergency stop • shake: manual",
                 font=("Segoe UI", 8), bg=t["bg"], fg=t["muted"]).pack(pady=(0, 2))
        tk.Label(self.root, text="Compact • resizable • screen-based",
                 font=("Segoe UI", 8), bg=t["bg"], fg=t["muted"]).pack(pady=(0, 6))

    def set_status(self, text: str, color: str = "#334155") -> None:
        self.messages.put((text, color))

    def start(self) -> None:
        # Do not clear the shared stop event while an older worker is still exiting.
        if self.running or (self.worker is not None and self.worker.is_alive()):
            self.set_status("Worker sebelumnya masih berhenti; tunggu sebentar.", "#a16207")
            return
        self.stop_event.clear()
        self.confirm_catch_event.clear()
        self.note_hit_event.clear()
        self.note_miss_event.clear()
        self.confirm_btn.config(state="disabled")
        self.active_profile = dict(self.current_profile)
        self.selected_mode = self.mode_var.get()
        self.running = True
        self.paused = False
        self.phase = "COUNTDOWN"
        self.start_btn.config(state="disabled")
        self.mode_box.config(state="disabled")
        self.pause_btn.config(state="normal", text="JEDA (F8)")
        self.stop_btn.config(state="normal")
        self.set_status("Pindah ke jendela Roblox dalam 3 detik…", "#1d4ed8")
        self.root.iconify()
        self.worker = threading.Thread(target=self.worker_loop, daemon=True)
        self.worker.start()

    def toggle_pause(self) -> None:
        if not self.running:
            return
        self.paused = not self.paused
        if self.paused:
            self._release()
            self.pause_btn.config(text="LANJUT (F8)")
            self.set_status("DIJEDA — tekan F8 atau tombol LANJUT", "#a16207")
        else:
            self.pause_btn.config(text="JEDA (F8)")
            self.set_status("Dilanjutkan — menunggu fase berikutnya", "#15803d")

    def stop(self) -> None:
        if not self.running and (self.worker is None or not self.worker.is_alive()):
            self._release()
            return
        # Keep Start disabled until the worker's finally block has completed.
        self.stop_event.set()
        self.paused = False
        self._release()
        self.start_btn.config(state="disabled")
        self.mode_box.config(state="disabled")
        self.pause_btn.config(state="disabled")
        self.stop_btn.config(state="disabled")
        self.set_status("Menghentikan worker… input mouse dilepas.", "#991b1b")

    def confirm_catch(self) -> None:
        if not self.running:
            return
        self.confirm_catch_event.set()
        self.confirm_btn.config(state="disabled")
        try:
            self.root.iconify()
        except Exception:
            pass

    def _save_debug_frame(self, frame: np.ndarray, label: str) -> None:
        try:
            DEBUG_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            path = DEBUG_DIR / f"{stamp}-{label}.png"
            bgr = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
            cv2.imwrite(str(path), bgr)
            logging.info("debug_frame=%s phase=%s", path.name, self.phase)
        except Exception:
            logging.exception("Could not save debug frame")

    def _release(self) -> None:
        with self.input_lock:
            if self.button_down:
                try:
                    self.mouse.release(mouse.Button.left)
                except Exception:
                    logging.exception("Mouse release failed")
                self.button_down = False

    def _set_hold(self, hold: bool) -> None:
        with self.input_lock:
            # A stop/pause request must never be followed by a fresh press.
            if hold and (self.stop_event.is_set() or self.paused):
                return
            if hold and not self.button_down:
                self.mouse.press(mouse.Button.left)
                self.button_down = True
            elif not hold and self.button_down:
                self.mouse.release(mouse.Button.left)
                self.button_down = False

    def _cast(self, monitor: dict) -> bool:
        try:
            self._release()
            with self.input_lock:
                if self.stop_event.is_set() or self.paused:
                    return False
                self.mouse.position = (monitor["left"] + monitor["width"] // 2,
                                       monitor["top"] + monitor["height"] // 2)
                self.mouse.press(mouse.Button.left)
                self.button_down = True
            if self.stop_event.wait(CAST_HOLD_SECONDS):
                self._release()
                return False
            self._release()
            self.cast_count += 1
            self.messages.put((f"CAST #{self.cast_count} — menunggu ikan…", "#1d4ed8"))
            return True
        except Exception:
            logging.exception("Cast input failed")
            self._release()
            self.set_status("Input mouse gagal. Pastikan Roblox terbuka dan fokus.", "#991b1b")
            return False

    def _control_reel(self, det: Detection, width: int, now: float,
                      last_target: Optional[float], last_time: Optional[float],
                      velocity: float, last_switch: float) -> tuple[Optional[float], Optional[float], float, float]:
        # This prototype does not yet identify the white control rectangle
        # independently. Avoid interpreting the green track width as rod Control
        # or Resilience; keep steering conservative until calibrated screenshots exist.
        if det.fish_x is None:
            return last_target, last_time, velocity, last_switch

        if last_target is not None and last_time is not None:
            dt = max(0.008, min(0.20, now - last_time))
            raw = (det.fish_x - last_target) / dt
            raw = max(-1600.0, min(1600.0, raw))
            velocity = 0.68 * velocity + 0.32 * raw

        lead_seconds = min(MAX_PREDICTION_SECONDS, 0.055)
        predicted = max(0.0, min(float(width - 1), det.fish_x + velocity * lead_seconds))
        error = predicted - det.center
        deadband = max(2.0, min(4.5, float(width) * 0.003))
        if error > deadband:
            desired = True
        elif error < -deadband:
            desired = False
        else:
            desired = self.button_down

        min_switch_interval = 0.045
        if desired != self.button_down and now - last_switch >= min_switch_interval:
            self._set_hold(desired)
            last_switch = now
        return det.fish_x, now, velocity, last_switch

    def worker_loop(self) -> None:
        try:
            for remaining in (3, 2, 1):
                if self.stop_event.wait(1.0):
                    return
                self.set_status(f"Mulai dalam {remaining - 1}… pindah ke Roblox sekarang", "#1d4ed8")

            with mss.mss() as sct:
                note_tracker = PinionNoteTracker()
                if len(sct.monitors) <= 1:
                    raise RuntimeError("Monitor desktop tidak ditemukan")
                mon = sct.monitors[1]
                screen_w, screen_h = int(mon["width"]), int(mon["height"])
                cap_top = int(screen_h * 0.60)
                cap_bottom = int(screen_h * 0.94)
                capture = {"left": mon["left"], "top": mon["top"] + cap_top,
                           "width": screen_w, "height": max(80, cap_bottom - cap_top)}
                full_capture = {"left": mon["left"], "top": mon["top"], "width": screen_w, "height": screen_h}

                state = "CAST"
                state_since = time.monotonic()
                last_target: Optional[float] = None
                last_time: Optional[float] = None
                velocity = 0.0
                last_seen: Optional[float] = None
                last_marker_seen: Optional[float] = None
                last_switch = 0.0
                last_target_kind = "fish"
                last_ui = 0.0
                last_detail = ""
                consecutive_capture_errors = 0
                last_debug_saved = 0.0

                while not self.stop_event.is_set():
                    if self.paused:
                        self._release()
                        time.sleep(0.06)
                        continue

                    now = time.monotonic()
                    if state == "CAST":
                        self.phase = "CAST"
                        if not self._cast(mon):
                            break
                        state = "WAIT_BITE"
                        state_since = time.monotonic()
                        last_seen = None
                        last_marker_seen = None
                        last_target = None
                        last_time = None
                        velocity = 0.0
                        continue

                    try:
                        frame = np.array(sct.grab(capture))
                        det = self.detector.detect(frame)
                        selected_mode = self.selected_mode
                        note_x = None
                        if selected_mode == "Pinion Aria (Experimental)" and state == "REEL":
                            note_frame = np.array(sct.grab(full_capture))
                            note_x = note_tracker.update(note_frame)
                            if self.note_hit_event.is_set():
                                confirmed = note_tracker.confirm_hit()
                                self.note_hit_event.clear()
                                self.set_status(
                                    "PINION NOTE HIT confirmed manually" if confirmed
                                    else "PINION NOTE HIT not confirmed: no recent note cue",
                                    "#15803d" if confirmed else "#a16207")
                            if self.note_miss_event.is_set():
                                note_tracker.confirm_miss()
                                self.note_miss_event.clear()
                                self.set_status("PINION NOTE MISS — note streak reset", "#a16207")
                        consecutive_capture_errors = 0
                    except Exception as capture_error:
                        consecutive_capture_errors += 1
                        logging.exception("Temporary screen capture/detection error (%s/10)",
                                          consecutive_capture_errors)
                        self._release()
                        self.set_status(
                            f"CAPTURE TERGANGGU ({consecutive_capture_errors}/10) — mencoba pulih…",
                            "#a16207")
                        if consecutive_capture_errors >= 10:
                            raise RuntimeError(f"Screen capture gagal 10 kali: {capture_error}") from capture_error
                        if self.stop_event.wait(0.25):
                            break
                        continue
                    now = time.monotonic()

                    if state == "WAIT_BITE":
                        self.phase = "WAIT_BITE"
                        if det is not None:
                            state = "REEL"
                            state_since = now
                            last_seen = now
                            last_marker_seen = now if det.fish_x is not None else None
                            last_switch = 0.0
                            last_target = None
                            last_time = None
                            velocity = 0.0
                            self.set_status("REEL TERDETEKSI — mengikuti indikator ikan", "#15803d")
                            continue
                        if now - last_ui >= 2.0:
                            self.set_status(f"MENUNGGU BITE — {int(now - state_since)} detik", "#1d4ed8")
                            last_ui = now

                    elif state == "REEL":
                        self.phase = "REEL"
                        if det is not None:
                            last_seen = now
                            if det.fish_x is not None and det.confidence >= MIN_CONTROL_CONFIDENCE:
                                last_marker_seen = now
                                target_det = det
                                target_kind = "fish"
                                if selected_mode == "Pinion Aria (Experimental)":
                                    if note_x is not None:
                                        target_kind = "note"
                                        target_det = Detection(float(note_x), det.zone_left, det.zone_right,
                                                               min(1.0, max(det.confidence, 0.35)))
                                    elif note_tracker.resonance:
                                        target_kind = "resonance_idle"
                                        self._release()
                                        target_det = Detection(det.center, det.zone_left, det.zone_right,
                                                               det.confidence)
                                        if now - last_ui >= 0.5:
                                            self.set_status("PINION RESONANCE • ikan mengikuti bar; menunggu note berikutnya",
                                                            "#7c3aed")
                                            last_ui = now
                                if target_kind != last_target_kind:
                                    last_target = None
                                    last_time = None
                                    velocity = 0.0
                                    last_target_kind = target_kind
                                if target_kind != "resonance_idle":
                                    last_target, last_time, velocity, last_switch = self._control_reel(
                                        target_det, screen_w, now, last_target, last_time, velocity, last_switch)
                                if now - last_ui >= 0.22:
                                    direction = "HOLD →" if self.button_down else "RELEASE ←"
                                    if selected_mode == "Pinion Aria (Experimental)":
                                        target_label = (f"NOTE PRIORITY • {note_tracker.success_count}/7"
                                                        if note_x is not None else "FISH PRIORITY")
                                        if note_tracker.resonance:
                                            target_label = "RESONANCE • NOTE PRIORITY"
                                        detail = f"PINION • {target_label} • {direction}"
                                    elif selected_mode == "Oppressor (Basic Reel Only)":
                                        detail = f"OPPRESSOR • basic fish tracking only; passive not automated • {direction}"
                                    else:
                                        detail = f"REEL AKTIF • {direction} • confidence {det.confidence:.2f}"
                                    if detail != last_detail:
                                        self.set_status(detail, "#15803d")
                                        last_detail = detail
                                    last_ui = now
                            else:
                                # Keep the last stable input during short, low-confidence reads.
                                # Release only after the marker has genuinely been absent for the grace period.
                                if det.fish_x is not None and det.confidence < MIN_CONTROL_CONFIDENCE:
                                    if now - last_ui >= 0.8:
                                        self.set_status(
                                            f"DETEKSI LEMAH • {det.confidence:.2f} — mempertahankan input terakhir sebentar",
                                            "#a16207")
                                        last_ui = now
                                if last_marker_seen is not None and now - last_marker_seen >= MARKER_LOST_RELEASE_SECONDS:
                                    self._release()
                                if now - last_ui >= 1.0:
                                    self.set_status("REEL terlihat; marker belum stabil, mempertahankan tracking", "#a16207")
                                    last_ui = now
                        elif det is None:
                            if now - last_debug_saved >= DEBUG_SAVE_INTERVAL_SECONDS:
                                self._save_debug_frame(frame, "reel-zone-missing")
                                last_debug_saved = now
                            if last_seen is not None and requires_catch_confirmation(now - last_seen, REEL_END_SECONDS):
                                self._release()
                                state = "NEEDS_CONFIRMATION"
                                self.phase = state
                                state_since = now
                                self.confirm_catch_event.clear()
                                logging.warning("reel_zone_missing -> NEEDS_CONFIRMATION")
                                self.messages.put(("__NEEDS_CONFIRMATION__", ""))
                            elif last_marker_seen is not None and now - last_marker_seen >= MARKER_LOST_RELEASE_SECONDS:
                                self._release()

                    elif state == "NEEDS_CONFIRMATION":
                        self.phase = "NEEDS_CONFIRMATION"
                        self._release()
                        if should_recast(state, self.confirm_catch_event.is_set()):
                            self.confirm_catch_event.clear()
                            self.reel_count += 1
                            self.messages.put(("__REEL_COUNT__", ""))
                            logging.info("catch manually confirmed; confirmed_catches=%s", self.reel_count)
                            state = "RECAST_WAIT"
                            state_since = now
                            last_seen = None
                            last_marker_seen = None

                    elif state == "RECAST_WAIT":
                        self.phase = "RECAST_WAIT"
                        if now - state_since >= RECAST_PAUSE_SECONDS:
                            state = "CAST"

                    elapsed = time.monotonic() - now
                    time.sleep(max(0.005, FRAME_DELAY_SECONDS - elapsed))

        except Exception as exc:
            logging.exception("Worker failed: %s", exc)
            self.set_status(f"ERROR: {exc}", "#991b1b")
        finally:
            self._release()
            self.running = False
            self.paused = False
            self.messages.put(("__FINISH__", ""))

    def finish_worker(self) -> None:
        self.running = False
        self.paused = False
        self.phase = "IDLE"
        self.confirm_btn.config(state="disabled")
        self.start_btn.config(state="normal")
        self.mode_box.config(state="readonly")
        self.pause_btn.config(state="disabled", text="JEDA / LANJUT (F8)")
        self.stop_btn.config(state="disabled")
        self.root.deiconify()
        self.root.lift()
        self.status.config(text="SELESAI / DIHENTIKAN — siap mulai lagi", fg="#a16207")

    def poll(self) -> None:
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            if event == "pause":
                self.toggle_pause()
            elif event == "stop":
                self.stop()
            elif event == "confirm-catch":
                self.confirm_catch()
            elif event == "note-hit":
                self.note_hit_event.set()
            elif event == "note-miss":
                self.note_miss_event.set()
        while True:
            try:
                msg, color = self.messages.get_nowait()
            except queue.Empty:
                break
            if msg == "__REEL_COUNT__":
                self.reel_label.config(text=f"Catch confirmed: {self.reel_count}")
            elif msg == "__NEEDS_CONFIRMATION__":
                self.confirm_btn.config(state="normal")
                self.root.deiconify()
                self.root.lift()
                self.status.config(
                    text="REEL AREA HILANG — verifikasi hasil di game, lalu tekan F6 untuk lanjut.",
                    fg="#a16207")
            elif msg == "__FINISH__":
                self.finish_worker()
            else:
                self.status.config(text=msg, fg=color)
                if msg.startswith("CONTROL "):
                    self.detect_label.config(text=msg.split("•")[0].strip(), fg=self.theme["accent"])
        self.cast_label.config(text=f"Cast: {self.cast_count}")
        self.root.after(100, self.poll)

    def close(self) -> None:
        self.stop_event.set()
        self._release()
        try:
            self.listener.stop()
        except Exception:
            pass
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    FischAutoApp().run()
