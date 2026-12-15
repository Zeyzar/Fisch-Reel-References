import unittest

from windows.reel_safety import (
    NEEDS_CONFIRMATION,
    requires_catch_confirmation,
    should_recast,
)


class ReelSafetyTests(unittest.TestCase):
    def test_short_disappearance_does_not_request_confirmation(self):
        self.assertFalse(requires_catch_confirmation(0.5, 1.25))

    def test_long_disappearance_requests_confirmation(self):
        self.assertTrue(requires_catch_confirmation(1.25, 1.25))

    def test_reel_state_never_recasts_automatically(self):
        self.assertFalse(should_recast("REEL", True))
        self.assertFalse(should_recast(NEEDS_CONFIRMATION, False))

    def test_manual_confirmation_allows_recast(self):
        self.assertTrue(should_recast(NEEDS_CONFIRMATION, True))

    def test_invalid_threshold_is_rejected(self):
        with self.assertRaises(ValueError):
            requires_catch_confirmation(1.0, 0.0)


if __name__ == "__main__":
    unittest.main()
