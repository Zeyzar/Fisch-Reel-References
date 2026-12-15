from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import mss
import numpy as np
import tkinter as tk
from tkinter import ttk
from pynput import keyboard, mouse

APP_DIR = Path(__file__).resolve().parent
LOG_PATH = APP_DIR / "fisch_multi_rod.log"
logging.basicConfig(filename=LOG_PATH, level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")

CAST_HOLD_SECONDS = 0.35  # quicker cast tap; verify cast power in-game
MIN_CONTROL_CONFIDENCE = 0.14  # accept weaker but plausible marker reads  # uncertain marker reads must never drive the reel
FRAME_DELAY_SECONDS = 0.025
MARKER_LOST_RELEASE_SECONDS = 0.42  # tolerate brief marker flicker without dropping input
REEL_END_SECONDS = 0.75  # missing UI only triggers manual verification; never auto-catch
RECAST_PAUSE_SECONDS = 0.15  # retained for compatibility; auto-recast is disabled
MAX_PREDICTION_SECONDS = 0.18

from passive_tracker import PinionNoteTracker

AUTO_PROFILE = {"control": None, "resilience": None, "verified": False}


from reel_vision import Detection, ReelDetector


class FischAutoApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Zebo Fisch • Reel Assistant")
        self.root.minsize(520, 650)
        # Resizable window with enough room for every control; no fixed-height clipping.
        self.root.geometry("560x700")
        self.root.minsize(520, 650)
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
        if screen_h >= 720:
            self.root.geometry("560x680")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.detector = ReelDetector()
        self.mode_var = tk.StringVar(value="Normal Reel")
        self.current_profile = dict(AUTO_PROFILE)
        self.detected_control_class = "MENUNGGU DETEKSI"
        self.mouse = mouse.Controller()
        self.input_lock = threading.RLock()
        self.active_profile = dict(self.current_profile)
        self.selected_mode = self.mode_var.get()
        self.events: queue.Queue[str] = queue.Queue()
        self.messages: queue.Queue[tuple[str, str]] = queue.Queue()
        self.stop_event = threading.Event()
        self.worker: Optional[threading.Thread] = None
        self.running = False
        self.paused = False
        self.cast_count = 0
        self.reel_count = 0
        self.confirm_event = threading.Event()
        self.diagnostic_var = tk.BooleanVar(value=False)
        self.diagnostic_mode = False
        self.button_down = False
        self.phase = "IDLE"

        self.listener = keyboard.GlobalHotKeys({
            "<f8>": lambda: self.events.put("pause"),
            "<f9>": lambda: self.events.put("stop"),
            "<f10>": lambda: self.events.put("confirm"),
        })
        self.listener.start()
        self.build_ui()
        self.root.after(100, self.poll)

    def build_ui(self) -> None:
        t = self.theme
        tk.Label(self.root, text="ZEBO FISCH", font=("Segoe UI", 17, "bold"),
                 bg=t["bg"], fg=t["accent"]).pack(pady=(10, 0))
        tk.Label(self.root, text="PRECISION REEL • WINDOWS", font=("Segoe UI", 8, "bold"),
                 bg=t["bg"], fg=t["muted"]).pack(pady=(2, 8))

        panel = tk.Frame(self.root, bg=t["panel"], highlightthickness=1,
                         highlightbackground="#9caf9c")
        panel.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(panel, text="REEL DETECTION", font=("Segoe UI", 8, "bold"),
                 bg=t["panel"], fg=t["muted"]).pack(pady=(7, 1))
        self.detect_label = tk.Label(panel, text="WAITING FOR FISH", font=("Segoe UI", 13, "bold"),
                                     bg=t["panel"], fg=t["accent"])
        self.detect_label.pack(pady=(0, 1))
        self.profile_note = tk.Label(panel, text="Control slider + fish marker are measured separately",
                                     font=("Segoe UI", 8), bg=t["panel"], fg=t["muted"])
        self.profile_note.pack(pady=(0, 7))

        mode_row = tk.Frame(self.root, bg=t["bg"])
        mode_row.pack(fill="x", padx=14, pady=(0, 6))
        tk.Label(mode_row, text="MODE", font=("Segoe UI", 9, "bold"),
                 bg=t["bg"], fg=t["fg"]).pack(side="left")
        self.mode_box = ttk.Combobox(
            mode_row, textvariable=self.mode_var, state="readonly", width=26,
            values=["Normal Reel", "Pinion Aria (Experimental)", "Oppressor (Basic Reel Only)"]
        )
        self.mode_box.pack(side="right")
        self.diagnostic_check = tk.Checkbutton(
            self.root, text="DIAGNOSTIC ONLY — capture & detect, no mouse input",
            variable=self.diagnostic_var, bg=t["bg"], fg=t["fg"],
            activebackground=t["bg"], selectcolor=t["panel2"],
            font=("Segoe UI", 8)
        )
        self.diagnostic_check.pack(anchor="w", padx=14, pady=(0, 6))

        self.status = tk.Label(self.root, text="Ready — cast manually in Fisch; this build will monitor the reel.",
                               font=("Segoe UI", 9, "bold"), bg=t["panel2"], fg=t["fg"],
                               relief="flat", padx=8, pady=8, wraplength=420)
        self.status.pack(fill="x", padx=14, pady=(0, 8))

        self.start_btn = tk.Button(
            self.root, text="START REEL MONITOR", font=("Segoe UI", 10, "bold"),
            bg=t["accent"], fg="#F4F1E7", activebackground=t["accent_active"],
            activeforeground="#F4F1E7", relief="flat", height=1, command=self.start
        )
        self.start_btn.pack(fill="x", padx=14, pady=2)

        controls = tk.Frame(self.root, bg=t["bg"])
        controls.pack(fill="x", padx=14, pady=2)
        self.pause_btn = tk.Button(
            controls, text="PAUSE (F8)", font=("Segoe UI", 8, "bold"),
            bg=t["panel2"], fg=t["fg"], relief="flat", height=1,
            command=self.toggle_pause, state="disabled"
        )
        self.pause_btn.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.stop_btn = tk.Button(
            controls, text="STOP (F9)", font=("Segoe UI", 8, "bold"),
            bg=t["danger_bg"], fg=t["danger_fg"], relief="flat", height=1,
            command=self.stop, state="disabled"
        )
        self.stop_btn.pack(side="left", fill="x", expand=True, padx=(3, 0))

        self.confirm_btn = tk.Button(
            self.root, text="CONFIRM CATCH → NEXT (F10)", font=("Segoe UI", 8, "bold"),
            bg="#D9E6D6", fg=t["accent"], relief="flat", height=1,
            command=self.confirm_next_cast, state="disabled"
        )
        self.confirm_btn.pack(fill="x", padx=14, pady=2)

        stats = tk.Frame(self.root, bg=t["bg"])
        stats.pack(fill="x", padx=16, pady=(7, 1))
        self.cast_label = tk.Label(stats, text="Manual casts: —", font=("Segoe UI", 8, "bold"),
                                   bg=t["bg"], fg=t["fg"])
        self.cast_label.pack(side="left")
        self.reel_label = tk.Label(stats, text="Confirmed catches: 0", font=("Segoe UI", 8, "bold"),
                                   bg=t["bg"], fg=t["fg"])
        self.reel_label.pack(side="right")
        tk.Label(self.root, text="Manual cast/shake • F8 pause • F9 stop • F10 confirm verified catch",
                 font=("Segoe UI", 8), bg=t["bg"], fg=t["muted"]).pack(pady=(5, 8))

    def set_status(self, text: str, color: str = "#334155") -> None:
        self.messages.put((text, color))

    def start(self) -> None:
        # Do not clear the shared stop event while an older worker is still exiting.
        if self.running or (self.worker is not None and self.worker.is_alive()):
            self.set_status("Worker sebelumnya masih berhenti; tunggu sebentar.", "#a16207")
            return
        self.stop_event.clear()
        self.confirm_event.clear()
        self.diagnostic_mode = bool(self.diagnostic_var.get())
        self.active_profile = dict(self.current_profile)
        self.selected_mode = self.mode_var.get()
        self.running = True
        self.paused = False
        self.phase = "COUNTDOWN"
        self.start_btn.config(state="disabled")
        self.mode_box.config(state="disabled")
        self.pause_btn.config(state="normal", text="JEDA (F8)")
        self.stop_btn.config(state="normal")
        self.set_status("Buka Fisch dan lakukan cast manual. Monitor mencari reel UI…", "#1d4ed8")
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

    def confirm_next_cast(self) -> None:
        if not self.running:
            return
        self.confirm_event.set()
        self.confirm_btn.config(state="disabled")
        self.root.iconify()
        self.set_status("Catch dikonfirmasi manual — menunggu cast berikutnya.", "#15803d")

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
            if hold and (self.stop_event.is_set() or self.paused or self.diagnostic_mode):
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
        if det.fish_x is None:
            return last_target, last_time, velocity, last_switch

        if last_target is not None and last_time is not None:
            dt = max(0.012, min(0.12, now - last_time))
            raw_velocity = (det.fish_x - last_target) / dt
            raw_velocity = max(-2200.0, min(2200.0, raw_velocity))
            velocity = 0.58 * velocity + 0.42 * raw_velocity

        # Use measured control-slider width only. Do not infer rod stats or
        # label a bar "small/medium/large" from unrelated screen geometry.
        lead_seconds = min(0.065, max(0.012, 0.000035 * abs(velocity)))
        predicted = max(0.0, min(float(width - 1), det.fish_x + velocity * lead_seconds))
        error = predicted - det.center
        hysteresis = max(2.5, min(8.0, det.width * 0.055))

        if error > hysteresis:
            desired = True   # hold: player slider moves right
        elif error < -hysteresis:
            desired = False  # release: player slider moves left
        else:
            desired = self.button_down

        # Edge recovery only when the marker is genuinely outside the measured
        # white slider, not near guessed edges of the whole green area.
        edge_margin = max(2.0, det.width * 0.035)
        if det.fish_x > det.zone_right - edge_margin:
            desired = True
        elif det.fish_x < det.zone_left + edge_margin:
            desired = False

        min_switch_interval = 0.032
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

                state = "WAIT_BITE"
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
                progress_full_frames = 0
                last_debug_dump = 0.0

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
                    if (det is None or det.fish_x is None) and (now - last_debug_dump >= 2.0):
                        try:
                            debug_dir = APP_DIR / "debug"
                            debug_dir.mkdir(parents=True, exist_ok=True)
                            stamp = time.strftime("%Y%m%d-%H%M%S")
                            cv2.imwrite(str(debug_dir / f"reel-{stamp}.jpg"), frame)
                            last_debug_dump = now
                        except Exception:
                            logging.exception("Debug screenshot save failed")

                    if state == "WAIT_BITE":
                        self.phase = "WAIT_BITE"
                        if det is not None and det.fish_x is not None and det.marker_confidence >= 0.18:
                            state = "REEL"
                            state_since = now
                            last_seen = now
                            last_marker_seen = now if det.fish_x is not None else None
                            last_switch = 0.0
                            last_target = None
                            last_time = None
                            velocity = 0.0
                            progress_full_frames = 0
                            self.set_status("REEL TERDEKSI — tracking white control slider + fish marker", "#15803d")
                            continue
                        if now - last_ui >= 2.0:
                            self.set_status(f"MENUNGGU BITE — {int(now - state_since)} detik", "#1d4ed8")
                            last_ui = now

                    elif state == "REEL":
                        self.phase = "REEL"
                        if det is not None:
                            last_seen = now
                            if det.progress is not None and det.progress >= 0.985:
                                progress_full_frames += 1
                            else:
                                progress_full_frames = 0
                            if (det.fish_x is not None and det.confidence >= MIN_CONTROL_CONFIDENCE
                                    and det.marker_confidence >= 0.18):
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
                                        detail = f"OPPRESSOR • basic reel tracking only • {direction}"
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
                        elif last_seen is not None and now - last_seen >= REEL_END_SECONDS:
                            self._release()
                            state = "NEEDS_CONFIRMATION"
                            state_since = now
                            last_seen = None
                            last_marker_seen = None
                            if progress_full_frames >= 2:
                                detail = "Progress pernah terlihat penuh; verifikasi hasil tangkapan sebelum lanjut."
                            else:
                                detail = "Reel UI hilang tanpa bukti catch penuh; hasil tidak diketahui."
                            self.set_status(detail + " Tekan CONFIRM CATCH / F10 hanya jika ikan benar-benar masuk inventory.", "#a16207")
                            self.messages.put(("__NEEDS_CONFIRMATION__", ""))
                        elif last_marker_seen is not None and now - last_marker_seen >= MARKER_LOST_RELEASE_SECONDS:
                            self._release()

                    elif state == "NEEDS_CONFIRMATION":
                        self.phase = "NEEDS_CONFIRMATION"
                        self._release()
                        if self.confirm_event.wait(0.05):
                            self.confirm_event.clear()
                            self.reel_count += 1
                            self.messages.put(("__REEL_COUNT__", ""))
                            self.messages.put(("__WAIT_BITE__", ""))
                            state = "WAIT_BITE"
                            state_since = now
                            last_seen = None
                            last_marker_seen = None
                            last_target = None
                            last_time = None
                            velocity = 0.0
                            progress_full_frames = 0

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
        self.start_btn.config(state="normal")
        self.mode_box.config(state="readonly")
        self.pause_btn.config(state="disabled", text="JEDA / LANJUT (F8)")
        self.stop_btn.config(state="disabled")
        self.confirm_btn.config(state="disabled")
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
            elif event == "confirm":
                self.confirm_next_cast()
        while True:
            try:
                msg, color = self.messages.get_nowait()
            except queue.Empty:
                break
            if msg == "__REEL_COUNT__":
                self.reel_label.config(text=f"Confirmed catches: {self.reel_count}")
            elif msg == "__NEEDS_CONFIRMATION__":
                self.confirm_btn.config(state="normal")
                self.root.deiconify()
                self.root.lift()
            elif msg == "__WAIT_BITE__":
                self.confirm_btn.config(state="disabled")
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
