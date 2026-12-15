from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
import time

import cv2
import numpy as np


@dataclass
class NoteObservation:
    x: float
    y: float
    confidence: float


class PinionNoteTracker:
    """Experimental visual note tracker.

    Note disappearance is NOT treated as proof of a successful input. The
    tracker only reports a current visual candidate and confidence.
    """

    def __init__(self) -> None:
        self.last_note: Optional[NoteObservation] = None
        self.last_seen_at = 0.0
        self._lost_since: Optional[float] = None

    @property
    def resonance(self) -> bool:
        # No reliable visual evidence currently verifies Resonance completion.
        return False

    @property
    def success_count(self) -> int:
        # Kept for compatibility with the UI; intentionally never inferred.
        return 0

    def _candidates(self, bgra: np.ndarray) -> list[NoteObservation]:
        if bgra is None or bgra.size == 0:
            return []
        if bgra.ndim != 3 or bgra.shape[2] not in (3, 4):
            return []
        bgr = cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR) if bgra.shape[2] == 4 else bgra
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        h, w = hsv.shape[:2]
        mask = cv2.inRange(
            hsv,
            np.array([105, 55, 170], dtype=np.uint8),
            np.array([175, 255, 255], dtype=np.uint8),
        )
        mask[: int(h * 0.07), :] = 0
        mask[int(h * 0.82):, :] = 0
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        mask = cv2.dilate(mask, np.ones((2, 2), np.uint8), iterations=1)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        found: list[NoteObservation] = []
        for contour in contours:
            x, y, cw, ch = cv2.boundingRect(contour)
            area = cv2.contourArea(contour)
            if not (7 <= cw <= max(48, int(w * 0.07))):
                continue
            if not (11 <= ch <= max(66, int(h * 0.07))):
                continue
            if not (14 <= area <= 900):
                continue
            ratio = cw / max(1.0, float(ch))
            if not (0.18 <= ratio <= 1.35):
                continue
            roi = mask[y:y + ch, x:x + cw]
            fill = cv2.countNonZero(roi) / max(1.0, float(cw * ch))
            if fill < 0.10:
                continue
            found.append(NoteObservation(x + cw / 2.0, y + ch / 2.0, min(1.0, 0.45 + fill)))
        return found

    def update(self, bgra: np.ndarray) -> Optional[float]:
        now = time.monotonic()
        candidates = self._candidates(bgra)
        if not candidates:
            if self._lost_since is None:
                self._lost_since = now
            if now - self._lost_since >= 0.20:
                self.last_note = None
            return None

        if self.last_note is None:
            chosen = max(candidates, key=lambda item: item.confidence)
        else:
            chosen = min(
                candidates,
                key=lambda item: abs(item.x - self.last_note.x)
                + 0.35 * abs(item.y - self.last_note.y),
            )
        self.last_note = chosen
        self.last_seen_at = now
        self._lost_since = None
        return chosen.x
