import unittest

from vision_engine.index_curl_click import IndexCurlClickDetector


def _states(index=False, middle=False, ring=False, pinky=False):
    return {
        "index": index,
        "middle": middle,
        "ring": ring,
        "pinky": pinky,
        "thumb": False,
    }


def _geom(ext_score=0.9, norm_reach=1.4):
    return {"index": {"extension_score": ext_score, "normalized_reach": norm_reach}}


class TestIndexCurlClickDetector(unittest.TestCase):
    def setUp(self):
        self.detector = IndexCurlClickDetector(
            cooldown_seconds=0.4,
            max_curl_window_seconds=1.5,
            min_curl_frames=2,
        )

    def test_requires_pointing_before_half_curl_click(self):
        # Half-curl without prior straight POINTING must not click
        r1 = self.detector.update(_states(index=False), _geom(0.32, 0.72), now=1.0)
        r2 = self.detector.update(_states(index=False), _geom(0.30, 0.70), now=1.05)
        self.assertFalse(r1["click_triggered"])
        self.assertFalse(r2["click_triggered"])

    def test_half_curl_after_pointing_emits_exactly_one_click(self):
        self.detector.update(_states(index=True), _geom(0.92, 1.45), now=1.0)
        c1 = self.detector.update(_states(index=False), _geom(0.34, 0.72), now=1.10)
        self.assertFalse(c1["click_triggered"])
        c2 = self.detector.update(_states(index=False), _geom(0.30, 0.68), now=1.14)
        self.assertTrue(c2["click_triggered"])
        self.assertTrue(c2["press_active"])

        # Holding the curl must NOT click again
        held = self.detector.update(_states(index=False), _geom(0.28, 0.66), now=1.60)
        self.assertFalse(held["click_triggered"])
        self.assertTrue(held["press_active"])

        # Straightening re-arms; second curl after cooldown clicks again
        rel = self.detector.update(_states(index=True), _geom(0.90, 1.42), now=1.70)
        self.assertFalse(rel["press_active"])
        self.detector.update(_states(index=False), _geom(0.32, 0.70), now=1.75)
        c3 = self.detector.update(_states(index=False), _geom(0.30, 0.68), now=1.80)
        self.assertTrue(c3["click_triggered"])

    def test_brief_1_frame_flicker_and_tight_fist_do_not_click(self):
        self.detector.update(_states(index=True), _geom(0.90, 1.40), now=1.0)
        # 1-frame flicker followed by straight pointing
        self.assertFalse(
            self.detector.update(_states(index=False), _geom(0.35, 0.75), now=1.05)["click_triggered"]
        )
        self.detector.update(_states(index=True), _geom(0.90, 1.40), now=1.10)

        # Tight closed fist (extension_score < 0.15, low reach) cancels without clicking
        self.assertFalse(
            self.detector.update(_states(index=False), _geom(0.05, 0.20), now=1.15)["click_triggered"]
        )
        self.assertFalse(self.detector._armed)

    def test_tracking_loss_or_other_fingers_open_cancels_curl(self):
        self.detector.update(_states(index=True), _geom(0.90, 1.40), now=1.0)
        self.detector.update(None, None, tracking_available=False, now=1.05)
        self.assertFalse(self.detector._armed)

        self.detector.update(_states(index=True), _geom(0.90, 1.40), now=2.0)
        # Opening middle finger (PEACE) cancels index-curl click
        res = self.detector.update(_states(index=True, middle=True), _geom(0.90, 1.40), now=2.05)
        self.assertFalse(res["click_triggered"])
        self.assertFalse(self.detector._armed)


if __name__ == "__main__":
    unittest.main()
