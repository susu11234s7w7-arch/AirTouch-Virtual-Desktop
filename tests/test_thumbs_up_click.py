import unittest

from vision_engine.thumbs_up_click import ThumbsUpClickDetector


class TestThumbsUpClickDetector(unittest.TestCase):
    def setUp(self):
        self.detector = ThumbsUpClickDetector(
            cooldown_seconds=0.5,
            min_confirm_frames=2,
            release_frames=2,
        )

    def test_requires_two_frames_and_fires_once_per_raise(self):
        self.assertFalse(self.detector.update("POINTING", now=1.0)["click_triggered"])
        first = self.detector.update("THUMBS_UP", now=1.10)
        self.assertFalse(first["click_triggered"])
        self.assertTrue(first["press_active"])

        second = self.detector.update("THUMBS_UP", now=1.15)
        self.assertTrue(second["click_triggered"])
        self.assertTrue(second["locked"])

        # Holding THUMBS_UP does not repeat clicks
        held = self.detector.update("THUMBS_UP", now=2.0)
        self.assertFalse(held["click_triggered"])

    def test_one_frame_unknown_flicker_does_not_unlock_or_double_click(self):
        self.detector.update("THUMBS_UP", now=1.0)
        self.assertTrue(self.detector.update("THUMBS_UP", now=1.05)["click_triggered"])

        # Single UNKNOWN frame while holding thumb up keeps lock intact
        flicker = self.detector.update("UNKNOWN", now=1.10)
        self.assertFalse(flicker["click_triggered"])
        self.assertTrue(self.detector._was_thumbs_up)

        # Returning to THUMBS_UP must not fire a second click
        resumed = self.detector.update("THUMBS_UP", now=1.15)
        self.assertFalse(resumed["click_triggered"])

    def test_releasing_to_pointing_rearms_after_cooldown(self):
        self.detector.update("THUMBS_UP", now=1.0)
        self.assertTrue(self.detector.update("THUMBS_UP", now=1.05)["click_triggered"])

        # Returning to POINTING immediately unlocks
        rel = self.detector.update("POINTING", now=1.20)
        self.assertFalse(rel["locked"])

        # Raising THUMBS_UP again after cooldown triggers a second click
        self.detector.update("THUMBS_UP", now=1.70)
        self.assertTrue(self.detector.update("THUMBS_UP", now=1.75)["click_triggered"])

    def test_tracking_loss_resets_detector(self):
        self.detector.update("THUMBS_UP", now=1.0)
        self.detector.update("UNKNOWN", tracking_available=False, now=1.10)
        self.assertFalse(self.detector._was_thumbs_up)
        self.assertFalse(self.detector._press_active)


if __name__ == "__main__":
    unittest.main()
