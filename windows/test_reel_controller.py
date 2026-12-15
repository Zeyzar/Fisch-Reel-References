from __future__ import annotations

import unittest

from reel_controller import ReelSteeringController, ControllerConfig


class ReelSteeringTests(unittest.TestCase):
    def test_right_then_left_with_hysteresis(self):
        c = ReelSteeringController()
        first = c.update(0.82, 0.20, 0.44, 0.95, 1.00)
        self.assertIs(first, True)
        # Switch interval prevents immediate reverse on a single noisy frame.
        second = c.update(0.16, 0.20, 0.44, 0.95, 1.02)
        self.assertIsNone(second)
        third = c.update(0.12, 0.20, 0.44, 0.95, 1.08)
        self.assertIs(third, False)

    def test_bad_confidence_never_changes_input(self):
        c = ReelSteeringController()
        self.assertIsNone(c.update(0.9, 0.2, 0.4, 0.1, 1.0))
        self.assertFalse(c.hold)

    def test_invalid_geometry_is_rejected(self):
        c = ReelSteeringController()
        self.assertIsNone(c.update(0.5, 0.8, 0.2, 0.99, 1.0))
        self.assertIsNone(c.last_fish_x)

    def test_release_after_target_lost(self):
        c = ReelSteeringController(ControllerConfig(lost_release_seconds=0.30))
        c.update(0.8, 0.2, 0.45, 0.95, 1.0)
        self.assertFalse(c.should_release_lost(1.20))
        self.assertTrue(c.should_release_lost(1.31))

    def test_reset_clears_velocity_and_hold(self):
        c = ReelSteeringController()
        c.update(0.8, 0.2, 0.45, 0.95, 1.0)
        c.update(0.9, 0.2, 0.45, 0.95, 1.1)
        c.reset()
        self.assertEqual(c.velocity, 0.0)
        self.assertFalse(c.hold)
        self.assertIsNone(c.last_fish_x)


if __name__ == "__main__":
    unittest.main(verbosity=2)
