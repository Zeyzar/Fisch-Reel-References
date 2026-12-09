from __future__ import annotations
import ctypes, logging, sys, time
from datetime import datetime
from pathlib import Path
import cv2, mss, numpy as np, win32gui
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap, QPainter, QPen, QColor
from PySide6.QtWidgets import QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QComboBox, QCheckBox, QMessageBox

ROOT = Path(__file__).resolve().parent
DEBUG = ROOT / "debug"
DEBUG.mkdir(exist_ok=True)
logging.basicConfig(filename=ROOT / "vision-monitor.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

def visible_windows():
    result = []
    def visit(hwnd, _):
        title = win32gui.GetWindowText(hwnd).strip()
        if win32gui.IsWindowVisible(hwnd) and title:
            result.append((title, hwnd))
    win32gui.EnumWindows(visit, None)
    return result

class Overlay(QWidget):
    def __init__(self):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.status = "VISION MONITOR"
        self.show()
        hwnd = int(self.winId())
        user32 = ctypes.windll.user32
        ex = user32.GetWindowLongW(hwnd, -20)
        user32.SetWindowLongW(hwnd, -20, ex | 0x00080000 | 0x00000020 | 0x00000080)
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(30, 220, 130, 225), 2))
        p.drawRect(2, 2, max(0, self.width()-4), max(0, self.height()-4))
        p.setPen(QPen(QColor(30, 220, 130, 230), 1))
        p.setBrush(QColor(10, 20, 30, 175))
        p.drawRoundedRect(10, 10, 190, 28, 6, 6)
        p.setPen(QColor(245, 255, 250))
        p.drawText(18, 29, self.status)

class Monitor(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Fisch Vision Monitor — Local")
        self.resize(1000, 700)
        self.sct = mss.mss()
        self.target = None
        self.last_frame = None
        self.count = 0
        self.last_fps = time.monotonic()
        self.fps = 0.0
        self.last_error_save = 0.0
        self.overlay = Overlay()
        self.windows = []
        self.selector = QComboBox()
        self.refresh = QPushButton("Refresh windows")
        self.select = QPushButton("Use selected window")
        self.overlay_check = QCheckBox("Overlay enabled")
        self.overlay_check.setChecked(True)
        self.debug_check = QCheckBox("Debug screenshots enabled")
        self.debug_check.setChecked(True)
        self.image = QLabel("Select Roblox/Fisch window, then start monitoring.")
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setMinimumSize(640, 360)
        self.image.setStyleSheet("background:#101827;color:#dbeafe;border-radius:8px;")
        self.metrics = QLabel("Capture: — FPS | Window: —")
        self.status = QLabel("Idle — processing stays on this PC.")
        self.start = QPushButton("Start monitoring")
        self.stop = QPushButton("Stop")
        self.save = QPushButton("Save debug screenshot")
        self.stop.setEnabled(False)
        self.save.setEnabled(False)
        top = QHBoxLayout()
        top.addWidget(self.selector, 1); top.addWidget(self.refresh); top.addWidget(self.select)
        opts = QHBoxLayout()
        opts.addWidget(self.overlay_check); opts.addWidget(self.debug_check); opts.addStretch(1)
        buttons = QHBoxLayout()
        buttons.addWidget(self.start); buttons.addWidget(self.stop); buttons.addWidget(self.save)
        layout = QVBoxLayout(self)
        layout.addLayout(top); layout.addLayout(opts); layout.addWidget(self.image, 1)
        layout.addWidget(self.metrics); layout.addWidget(self.status); layout.addLayout(buttons)
        self.refresh.clicked.connect(self.refresh_windows)
        self.select.clicked.connect(self.select_window)
        self.start.clicked.connect(self.start_capture)
        self.stop.clicked.connect(self.stop_capture)
        self.save.clicked.connect(lambda: self.write_debug("manual"))
        self.overlay_check.toggled.connect(lambda on: self.overlay.setVisible(on and self.timer.isActive()))
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.capture)
        self.refresh_windows()
    def refresh_windows(self):
        self.windows = visible_windows()
        self.selector.clear()
        for title, hwnd in self.windows:
            self.selector.addItem(title[:90], hwnd)
        self.status.setText(f"Found {len(self.windows)} visible windows.")
    def select_window(self):
        hwnd = self.selector.currentData()
        if not hwnd:
            QMessageBox.warning(self, "No window", "Choose a visible window first.")
            return
        self.target = int(hwnd)
        self.status.setText("Selected: " + self.selector.currentText())
    def start_capture(self):
        if not self.target or not win32gui.IsWindow(self.target):
            self.select_window()
        if not self.target:
            return
        self.count = 0
        self.last_fps = time.monotonic()
        self.timer.start()
        self.start.setEnabled(False); self.stop.setEnabled(True); self.save.setEnabled(True)
        self.status.setText("Monitoring locally. No screenshots are uploaded.")
    def stop_capture(self):
        self.timer.stop()
        self.start.setEnabled(True); self.stop.setEnabled(False)
        self.overlay.hide()
        self.status.setText("Stopped.")
    def capture_rect(self):
        if not self.target or not win32gui.IsWindow(self.target) or win32gui.IsIconic(self.target):
            return None
        l, t, r, b = win32gui.GetWindowRect(self.target)
        if r-l < 160 or b-t < 120:
            return None
        return l, t, r-l, b-t
    def capture(self):
        rect = self.capture_rect()
        if not rect:
            self.status.setText("Window unavailable/minimized — capture paused.")
            self.overlay.hide()
            return
        l, t, w, h = rect
        try:
            raw = np.asarray(self.sct.grab({"left":l, "top":t, "width":w, "height":h}))
            frame = cv2.cvtColor(raw, cv2.COLOR_BGRA2RGB)
            if frame.size == 0:
                raise RuntimeError("Empty capture frame")
            self.last_frame = frame
            fh, fw = frame.shape[:2]
            scale = min(960/fw, 540/fh, 1.0)
            preview = cv2.resize(frame, (int(fw*scale), int(fh*scale)), interpolation=cv2.INTER_AREA) if scale < 1 else frame
            ph, pw = preview.shape[:2]
            qimg = QImage(preview.data, pw, ph, preview.strides[0], QImage.Format.Format_RGB888).copy()
            self.image.setPixmap(QPixmap.fromImage(qimg).scaled(self.image.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            self.count += 1
            now = time.monotonic()
            if now-self.last_fps >= 1:
                self.fps = self.count/(now-self.last_fps)
                self.count = 0; self.last_fps = now
            title = win32gui.GetWindowText(self.target)[:40]
            self.metrics.setText(f"Capture: {self.fps:.1f}/30 FPS | Frame: {fw}×{fh} | {title}")
            if self.overlay_check.isChecked():
                self.overlay.setGeometry(l, t, w, h)
                self.overlay.status = f"CAPTURE {self.fps:.0f} FPS"
                self.overlay.show(); self.overlay.raise_()
            self.status.setText("Preview and overlay share the same capture frame.")
        except Exception as exc:
            logging.exception("Capture failed")
            self.status.setText(f"Capture error: {exc}")
            self.overlay.hide()
            now = time.monotonic()
            if self.debug_check.isChecked() and self.last_frame is not None and now-self.last_error_save > 3:
                self.last_error_save = now
                self.write_debug("capture-error")
    def write_debug(self, prefix):
        if self.last_frame is None:
            self.status.setText("No frame available to save yet.")
            return
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path = DEBUG / f"{prefix}-{stamp}.png"
        if cv2.imwrite(str(path), cv2.cvtColor(self.last_frame, cv2.COLOR_RGB2BGR)):
            self.status.setText("Saved debug screenshot: " + path.name)
    def closeEvent(self, event):
        self.timer.stop()
        self.overlay.hide()
        self.sct.close()
        event.accept()

def main():
    if sys.platform != "win32":
        raise SystemExit("Windows only.")
    app = QApplication(sys.argv)
    window = Monitor()
    window.show()
    return app.exec()

if __name__ == "__main__":
    raise SystemExit(main())
