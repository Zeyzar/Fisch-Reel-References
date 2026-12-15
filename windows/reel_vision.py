from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np


@dataclass
class Detection:
    """One screen-only observation of the Fisch reeling HUD.

    Coordinates are local to the captured frame. zone_left/zone_right now
    describe the actual bright player-control slider, not the green fish area.
    """
    fish_x: Optional[float]
    zone_left: float
    zone_right: float
    confidence: float
    track_left: float = 0.0
    track_right: float = 0.0
    track_top: float = 0.0
    track_bottom: float = 0.0
    progress: Optional[float] = None
    marker_confidence: float = 0.0

    @property
    def center(self) -> float:
        return (self.zone_left + self.zone_right) / 2.0

    @property
    def width(self) -> float:
        return max(1.0, self.zone_right - self.zone_left)


class ReelDetector:
    """Conservative detector for the dark reel rail, white player slider,
    vertical fish marker, and the separate progress meter.

    This intentionally returns no marker when the visual evidence is weak.
    It never guesses rod Control/Resilience values from screen dimensions.
    """

    def __init__(self) -> None:
        self.last_track: Optional[tuple[int, int, int, int]] = None

    @staticmethod
    def _largest_contour(mask: np.ndarray, predicate):
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        candidates = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if predicate(x, y, w, h, contour):
                candidates.append((cv2.contourArea(contour), x, y, w, h))
        return max(candidates, default=None, key=lambda item: item[0])

    def _find_track(self, gray: np.ndarray):
        h, w = gray.shape
        roi = gray.copy()
        roi[:int(h * 0.18), :] = 255
        roi[int(h * 0.90):, :] = 255
        dark = cv2.inRange(roi, 0, 88)
        kx = max(25, int(w * 0.025))
        closed = cv2.morphologyEx(
            dark, cv2.MORPH_CLOSE,
            cv2.getStructuringElement(cv2.MORPH_RECT, (kx, 3))
        )

        def valid(x, y, cw, ch, _):
            return (
                cw >= max(260, int(w * 0.24))
                and 9 <= ch <= 46
                and int(h * 0.18) <= y <= int(h * 0.84)
                and cw / max(1, ch) >= 10
            )

        item = self._largest_contour(closed, valid)
        if item is None:
            return None
        _, x, y, cw, ch = item
        return x, y, x + cw, y + ch

    def _find_control(self, gray: np.ndarray, track):
        x0, y0, x1, y1 = track
        roi = gray[y0:y1, x0:x1]
        if roi.size == 0:
            return None
        bright = cv2.inRange(roi, 168, 255)
        bright = cv2.morphologyEx(
            bright, cv2.MORPH_CLOSE,
            cv2.getStructuringElement(cv2.MORPH_RECT, (15, 3))
        )
        tw = x1 - x0
        th = y1 - y0

        def valid(x, y, cw, ch, contour):
            return (
                cw >= max(12, int(tw * 0.025))
                and cw <= int(tw * 0.92)
                and ch >= max(4, int(th * 0.38))
                and ch <= int(th * 1.8)
                and cv2.contourArea(contour) >= max(18, tw * th * 0.012)
            )

        item = self._largest_contour(bright, valid)
        if item is None:
            return None
        _, bx, by, bw, bh = item
        return x0 + bx, x0 + bx + bw

    def _find_marker(self, gray: np.ndarray, hsv: np.ndarray, track):
        x0, y0, x1, _ = track
        h, _ = gray.shape
        top = max(0, y0 - min(115, int(h * 0.42)))
        # Stop at the top edge of the rail; otherwise the dark rail itself
        # can merge with the pointer into one false connected component.
        bottom = min(h, y0 + 2)
        search = gray[top:bottom, x0:x1]
        hsv_roi = hsv[top:bottom, x0:x1]
        if search.size == 0:
            return None, 0.0

        color_mask = cv2.inRange(
            hsv_roi,
            np.array([72, 18, 48], dtype=np.uint8),
            np.array([138, 235, 238], dtype=np.uint8),
        )
        # Detect a narrow vertical stem by local contrast, not by selecting all
        # gray pixels in the game scene.
        local_background = cv2.blur(search, (11, 1))
        local_contrast = cv2.absdiff(search, local_background)
        contrast_mask = cv2.inRange(local_contrast, 8, 255)
        combined = cv2.bitwise_or(color_mask, contrast_mask)
        combined = cv2.morphologyEx(
            combined, cv2.MORPH_OPEN,
            cv2.getStructuringElement(cv2.MORPH_RECT, (1, 13))
        )
        combined = cv2.morphologyEx(
            combined, cv2.MORPH_CLOSE,
            cv2.getStructuringElement(cv2.MORPH_RECT, (3, 7))
        )
        contours, _ = cv2.findContours(combined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        candidates = []
        for contour in contours:
            bx, by, bw, bh = cv2.boundingRect(contour)
            reaches_rail = (top + by + bh) >= (y0 - 8)
            if not (2 <= bw <= 22 and 14 <= bh <= min(112, int(h * 0.45)) and reaches_rail):
                continue
            if bh / max(1, bw) < 1.6:
                continue
            center_x = x0 + bx + bw / 2.0
            if not (x0 + 4 <= center_x <= x1 - 4):
                continue
            score = min(1.0, 0.25 + (bh / max(1, bw)) * 0.035)
            candidates.append((score, center_x))
        if not candidates:
            return None, 0.0
        score, center_x = max(candidates, key=lambda item: item[0])
        return float(center_x), float(score)

    def _find_progress(self, gray: np.ndarray, track) -> Optional[float]:
        _, _, x1, y1 = track
        h, w = gray.shape
        top, bottom = min(h, y1 + 3), min(h, y1 + 55)
        if bottom - top < 4:
            return None
        roi = gray[top:bottom, :]
        significant = ((roi < 96) | (roi > 158)).astype(np.uint8)
        row_scores = np.count_nonzero(significant, axis=1)
        min_run = max(140, int((x1 - track[0]) * 0.20))
        active_rows = np.where(row_scores >= min_run)[0]
        if active_rows.size == 0:
            return None
        groups = []
        start = prev = int(active_rows[0])
        for raw in active_rows[1:]:
            value = int(raw)
            if value > prev + 1:
                groups.append((start, prev))
                start = value
            prev = value
        groups.append((start, prev))
        groups = [g for g in groups if 2 <= (g[1] - g[0] + 1) <= 12]
        if not groups:
            return None
        gy0, gy1 = max(groups, key=lambda g: int(row_scores[g[0]:g[1] + 1].sum()))
        band = roi[gy0:gy1 + 1, :]
        active_cols = np.count_nonzero((band < 96) | (band > 158), axis=0)
        cols = np.where(active_cols >= max(1, int(band.shape[0] * 0.45)))[0]
        if cols.size < min_run:
            return None
        # Use the whole detected active run, not just the dark unfilled tail.
        px0, px1 = int(cols[0]), int(cols[-1])
        samples = band[:, px0:px1 + 1]
        bright_fraction = np.count_nonzero(samples > 158) / float(samples.size)
        return float(np.clip(bright_fraction, 0.0, 1.0))

    def detect(self, bgra: np.ndarray) -> Optional[Detection]:
        if bgra is None or not isinstance(bgra, np.ndarray) or bgra.size == 0:
            return None
        if bgra.ndim != 3 or bgra.shape[2] not in (3, 4):
            return None
        bgr = cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR) if bgra.shape[2] == 4 else bgra
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        h, w = gray.shape
        if w < 360 or h < 90:
            return None

        track = self._find_track(gray)
        if track is None:
            self.last_track = None
            return None
        control = self._find_control(gray, track)
        if control is None:
            self.last_track = track
            return None

        fish_x, marker_confidence = self._find_marker(gray, hsv, track)
        progress = self._find_progress(gray, track)
        x0, y0, x1, y1 = track
        # Confidence describes rail + control segmentation. Marker confidence
        # is separate so the caller can apply its own conservative threshold.
        rail_ratio = (x1 - x0) / float(w)
        control_ratio = (control[1] - control[0]) / max(1.0, float(x1 - x0))
        confidence = float(np.clip(
            0.55 + 0.22 * min(1.0, rail_ratio / 0.5)
            + 0.18 * min(1.0, control_ratio / 0.25),
            0.0, 0.99
        ))
        self.last_track = track
        return Detection(
            fish_x=fish_x,
            zone_left=float(control[0]),
            zone_right=float(control[1]),
            confidence=confidence,
            track_left=float(x0),
            track_right=float(x1),
            track_top=float(y0),
            track_bottom=float(y1),
            progress=progress,
            marker_confidence=marker_confidence,
        )
