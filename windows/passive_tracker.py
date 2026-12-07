from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np


@dataclass
class NoteObservation:
    x: float
    y: float
    confidence: float


class PinionNoteTracker:
    """
    Experimental screen-pixel tracker for the bright music-note cue seen in
    the supplied Pinion Aria reference clip. This is heuristic detection,
    not a verified game-state API.
    """

    def __init__(self) -> None:
        self.last_note: Optional[NoteObservation] = None
        self.last_seen_at = 0.0
        self.last_frame_at = 0.0
        self.success_count = 0
        self._was_visible = False
        self._lost_since: Optional[float] = None

    @property
    def resonance(self) -> bool:
        return self.success_count >= 7

    def _candidates(self, bgra: np.ndarray) -> list[NoteObservation]:
        if bgra is None or bgra.size == 0:
            return []
        bgr = cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        h, w = hsv.shape[:2]

        # The reference clip shows a small, luminous cyan/lilac note glyph.
        # Keep the mask narrow enough to avoid most scenery and HUD elements.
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
            found.append(NoteObservation(x + cw / 2.0, y + ch / 2.0,
                                         min(1.0, 0.45 + fill)))
        return found

    def update(self, bgra: np.ndarray) -> Optional[float]:
        """
        Return the horizontal screen coordinate of the best note candidate.
        A note disappearance is counted as a possible success only after a
        short stable loss window. It is not proof that the game accepted it.
        """
        now = __import__("time").monotonic()
        candidates = self._candidates(bgra)
        chosen: Optional[NoteObservation] = None
        if candidates:
            if self.last_note is None:
                chosen = max(candidates, key=lambda item: item.confidence)
            else:
                chosen = min(
                    candidates,
                    key=lambda item: abs(item.x - self.last_note.x)
                    + 0.35 * abs(item.y - self.last_note.y),
                )

        if chosen is not None:
            if self._was_visible and self._lost_since is not None:
                if now - self._lost_since >= 0.20:
                    self.success_count = min(7, self.success_count + 1)
            self.last_note = chosen
            self.last_seen_at = now
            self._lost_since = None
            self._was_visible = True
            return chosen.x

        if self._was_visible:
            if self._lost_since is None:
                self._lost_since = now
            elif now - self._lost_since >= 0.20:
                self.success_count = min(7, self.success_count + 1)
                self._was_visible = False
                self.last_note = None
        return None
