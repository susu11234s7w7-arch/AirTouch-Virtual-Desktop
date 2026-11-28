import unittest

from vision_engine.gesture_stabilizer import GESTURE_STABILIZATION, GestureStabilizer
from vision_engine.hand_orientation import HandOrientationDetector


def hand_with_palm_order(index_on_left=True):
    landmarks = [{"x": 0.5, "y": 0.5, "z": 0.0} for _ in range(21)]
    landmarks[0] = {"x": 0.5, "y": 0.8, "z": 0.0}
    landmarks[5] = {
        "x": 0.4 if index_on_left else 0.6,
        "y": 0.5,
        "z": 0.0,
    }
    landmarks[17] = {
        "x": 0.6 if index_on_left else 0.4,
        "y": 0.5,
        "z": 0.0,
    }
    return landmarks


class TestHandOrientationDetector(unittest.TestCase):
    def test_immediate_open_palm_to_back_flip_is_detected(self):
        detector = HandOrientationDetector(min_palm_frames=3, arm_window_seconds=2.0)
        front = hand_with_palm_order(True)
        back = hand_with_palm_order(False)

        for t in (1.0, 1.05, 1.10):
            self.assertEqual(detector.update(front, "OPEN_PALM", now=t), "OPEN_PALM")

        self.assertEqual(
            detector.update(back, "OPEN_PALM", now=1.25), "BACK_OF_HAND"
        )

    def test_back_of_hand_without_prior_open_palm_never_exits(self):
        detector = HandOrientationDetector(min_palm_frames=3, arm_window_seconds=2.0)
        back = hand_with_palm_order(False)
        for t in (1.0, 1.1, 1.2, 1.3):
            self.assertEqual(detector.update(back, "POINTING", now=t), "POINTING")
            self.assertEqual(detector.update(back, "FIST", now=t + 0.02), "FIST")
            self.assertEqual(detector.update(back, "UNKNOWN", now=t + 0.04), "UNKNOWN")

    def test_switching_to_other_gesture_or_losing_hand_disarms_exit(self):
        detector = HandOrientationDetector(min_palm_frames=3, arm_window_seconds=2.0)
        front = hand_with_palm_order(True)
        back = hand_with_palm_order(False)

        # Arm via OPEN_PALM
        for t in (1.0, 1.05, 1.10):
            detector.update(front, "OPEN_PALM", now=t)

        # Switching to POINTING immediately disarms; showing back afterward must NOT exit
        self.assertEqual(detector.update(front, "POINTING", now=1.15), "POINTING")
        self.assertEqual(detector.update(back, "OPEN_PALM", now=1.20), "OPEN_PALM")
        self.assertEqual(detector.update(back, "POINTING", now=1.25), "POINTING")

        # Re-arm via OPEN_PALM, then lose tracking -> disarmed
        for t in (2.0, 2.05, 2.10):
            detector.update(front, "OPEN_PALM", now=t)
        self.assertEqual(detector.update(None, "UNKNOWN", now=2.15), "UNKNOWN")
        self.assertEqual(detector.update(back, "OPEN_PALM", now=2.20), "OPEN_PALM")

    def test_arm_window_expires_if_user_does_not_flip_promptly(self):
        detector = HandOrientationDetector(min_palm_frames=3, arm_window_seconds=1.5)
        front = hand_with_palm_order(True)
        back = hand_with_palm_order(False)

        for t in (1.0, 1.05, 1.10):
            detector.update(front, "OPEN_PALM", now=t)

        # Too late (1.10 + 1.6 > 1.5s arm window) -> must NOT trigger BACK_OF_HAND
        self.assertEqual(detector.update(back, "OPEN_PALM", now=2.75), "OPEN_PALM")

    def test_orientation_is_independent_of_left_or_right_hand(self):
        for palm_order in (True, False):
            with self.subTest(palm_order=palm_order):
                detector = HandOrientationDetector(min_palm_frames=3, arm_window_seconds=2.0)
                front = hand_with_palm_order(palm_order)
                back = hand_with_palm_order(not palm_order)
                for t in (1.0, 1.05, 1.10):
                    detector.update(front, "OPEN_PALM", now=t)
                self.assertEqual(
                    detector.update(back, "OPEN_PALM", now=1.20), "BACK_OF_HAND"
                )
                # Pointing while flipped must disarm, not exit
                self.assertEqual(
                    detector.update(back, "POINTING", now=1.25), "POINTING"
                )

    def test_back_of_hand_exit_requires_stabilization(self):
        detector = HandOrientationDetector(min_palm_frames=3, arm_window_seconds=2.0)
        front = hand_with_palm_order(True)
        back = hand_with_palm_order(False)
        for t in (0.7, 0.8, 0.9):
            detector.update(front, "OPEN_PALM", now=t)

        stabilizer = GestureStabilizer(GESTURE_STABILIZATION)
        outputs = [
            stabilizer.update(
                detector.update(back, "OPEN_PALM", now=now),
                now,
            )
            for now in (1.0, 1.1, 1.2, 1.3, 1.4)
        ]
        self.assertEqual(outputs[-1]["stable_gesture"], "BACK_OF_HAND")

    def test_thumb_tucked_back_of_open_hand_still_completes_flip(self):
        detector = HandOrientationDetector(min_palm_frames=3, arm_window_seconds=2.0)
        front = hand_with_palm_order(True)
        back = hand_with_palm_order(False)
        for t in (1.0, 1.05, 1.10):
            detector.update(front, "OPEN_PALM", now=t)

        four_up = {
            "index": True,
            "middle": True,
            "ring": True,
            "pinky": True,
            "thumb": False,
        }
        self.assertEqual(
            detector.update(back, "UNKNOWN", finger_states=four_up, now=1.20),
            "BACK_OF_HAND",
        )

    def test_unconfident_sideways_hand_does_not_trigger_exit(self):
        detector = HandOrientationDetector(min_palm_frames=3, arm_window_seconds=2.0)
        landmarks = hand_with_palm_order(True)
        for t in (1.0, 1.05, 1.10):
            detector.update(landmarks, "OPEN_PALM", now=t)
        landmarks[5] = {"x": 0.5, "y": 0.6, "z": 0.0}
        landmarks[17] = {"x": 0.5, "y": 0.4, "z": 0.0}
        self.assertEqual(detector.update(landmarks, "OPEN_PALM", now=1.20), "OPEN_PALM")


if __name__ == "__main__":
    unittest.main()
