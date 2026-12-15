import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "windows"))

import cv2
import numpy as np

from reel_vision import ReelDetector


def synthetic_frame(marker_x: int = 540, progress: float = 0.55) -> np.ndarray:
    """Synthetic screenshot-like BGRA frame for deterministic detector tests."""
    frame = np.full((320, 1280, 4), (130, 130, 130, 255), dtype=np.uint8)
    # Dark reel rail and white player-control slider.
    cv2.rectangle(frame, (80, 160), (1200, 186), (22, 24, 28, 255), -1)
    cv2.rectangle(frame, (390, 161), (660, 185), (238, 238, 238, 255), -1)
    # Narrow desaturated vertical fish marker attached to the track.
    cv2.rectangle(frame, (marker_x - 3, 92), (marker_x + 3, 171), (118, 135, 150, 255), -1)
    # Separate progress rail below the reel track.
    cv2.rectangle(frame, (260, 220), (1080, 227), (25, 25, 28, 255), -1)
    fill_end = 260 + int(820 * progress)
    if fill_end > 260:
        cv2.rectangle(frame, (260, 220), (fill_end, 227), (230, 230, 230, 255), -1)
    return frame


class ReelVisionTests(unittest.TestCase):
    def test_detects_rail_control_and_marker(self):
        det = ReelDetector().detect(synthetic_frame())
        self.assertIsNotNone(det)
        self.assertIsNotNone(det.fish_x)
        self.assertGreater(det.width, 100)
        self.assertGreater(det.marker_confidence, 0.2)
        self.assertGreater(det.track_right - det.track_left, 800)

    def test_marker_tracks_left_and_right(self):
        detector = ReelDetector()
        left = detector.detect(synthetic_frame(marker_x=420))
        right = detector.detect(synthetic_frame(marker_x=850))
        self.assertIsNotNone(left)
        self.assertIsNotNone(right)
        self.assertIsNotNone(left.fish_x)
        self.assertIsNotNone(right.fish_x)
        self.assertLess(left.fish_x, right.fish_x)

    def test_progress_is_separate_from_control_width(self):
        low = ReelDetector().detect(synthetic_frame(progress=0.15))
        high = ReelDetector().detect(synthetic_frame(progress=0.85))
        self.assertIsNotNone(low)
        self.assertIsNotNone(high)
        self.assertIsNotNone(low.progress)
        self.assertIsNotNone(high.progress)
        self.assertLess(low.progress, high.progress)
        self.assertAlmostEqual(low.width, high.width, delta=2)

    def test_progress_meter_is_tracked_separately(self):
        low = ReelDetector().detect(synthetic_frame(progress=0.15))
        high = ReelDetector().detect(synthetic_frame(progress=0.85))
        self.assertIsNotNone(low)
        self.assertIsNotNone(high)
        self.assertIsNotNone(low.progress)
        self.assertIsNotNone(high.progress)
        self.assertLess(low.progress, high.progress)
        self.assertAlmostEqual(low.width, high.width, delta=2)

    def test_empty_frame_is_not_a_detection(self):
        blank = np.full((320, 1280, 4), (120, 120, 120, 255), dtype=np.uint8)
        self.assertIsNone(ReelDetector().detect(blank))


if __name__ == "__main__":
    unittest.main()
