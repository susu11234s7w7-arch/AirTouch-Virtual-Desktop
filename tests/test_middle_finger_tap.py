import unittest

from vision_engine.middle_finger_tap import MiddleFingerTapDetector


class TestMiddleFingerTapDetector(unittest.TestCase):
    def setUp(self):
        self.detector = MiddleFingerTapDetector(
            cooldown_seconds=0.60,
            min_confirm_frames=2,
        )

    def test_pointing_to_peace_fires_once_per_lift(self):
        self.assertFalse(self.detector.update("POINTING", now=1.0)["click_triggered"])
        first = self.detector.update("PEACE", now=1.05)
        self.assertFalse(first["click_triggered"])
        self.assertTrue(first["press_active"])

        second = self.detector.update("PEACE", now=1.10)
        self.assertTrue(second["click_triggered"])
        self.assertFalse(second["armed"])

        # Holding PEACE never repeats clicks
        held = self.detector.update("PEACE", now=2.0)
        self.assertFalse(held["click_triggered"])

    def test_peace_without_prior_pointing_never_clicks(self):
        for t in (1.0, 1.05, 1.10, 1.15):
            res = self.detector.update("PEACE", now=t)
            self.assertFalse(res["click_triggered"])

    def test_cooldown_consumes_lift_and_pointing_rearms_next_tap(self):
        self.detector.update("POINTING", now=1.0)
        self.detector.update("PEACE", now=1.05)
        self.assertTrue(self.detector.update("PEACE", now=1.10)["click_triggered"])

        # Early re-lift inside 0.60s cooldown is consumed and does not trigger late
        self.detector.update("POINTING", now=1.20)
        self.detector.update("PEACE", now=1.25)
        self.assertFalse(self.detector.update("PEACE", now=1.30)["click_triggered"])
        self.assertFalse(self.detector.update("PEACE", now=2.00)["click_triggered"])

        # Fresh POINTING -> PEACE after cooldown succeeds
        self.detector.update("POINTING", now=2.10)
        self.detector.update("PEACE", now=2.15)
        self.assertTrue(self.detector.update("PEACE", now=2.20)["click_triggered"])

    def test_unknown_preserves_arm_and_tracking_loss_resets(self):
        self.detector.update("POINTING", now=1.0)
        unknown = self.detector.update("UNKNOWN", now=1.05)
        self.assertTrue(unknown["armed"])

        self.detector.update("UNKNOWN", tracking_available=False, now=1.10)
        self.assertFalse(self.detector._armed)
        self.assertFalse(self.detector._press_active)


if __name__ == "__main__":
    unittest.main()
