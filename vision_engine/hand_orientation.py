"""Detect an immediate OPEN_PALM -> back-of-hand flip for clean app shutdown."""

import math
import time


def _xy(point):
    if isinstance(point, dict):
        return float(point["x"]), float(point["y"])
    return float(point.x), float(point.y)


class HandOrientationDetector:
    """Require a fresh OPEN_PALM immediately followed by flipping to the hand's back.

    The exit sequence arms only after a sustained OPEN_PALM pose and expires
    quickly if the user switches to any other active gesture, loses tracking,
    or waits beyond the flip window without turning the open hand around.
    """

    MIN_ORIENTATION_MAGNITUDE = 0.18
    DISARM_GESTURES = frozenset({"FIST", "POINTING", "PEACE", "PINCH", "THUMBS_UP"})

    def __init__(
        self,
        min_palm_frames=3,
        arm_window_seconds=2.0,
        flip_hold_timeout_seconds=1.5,
    ):
        self.min_palm_frames = max(1, int(min_palm_frames))
        self.arm_window_seconds = float(arm_window_seconds)
        self.flip_hold_timeout_seconds = float(flip_hold_timeout_seconds)
        self.reset()

    def reset(self):
        self._palm_streak = 0
        self._palm_sign = None
        self.armed_sign = None
        self.armed_at = None
        self._flip_started_at = None

    @classmethod
    def orientation_score(cls, landmarks):
        if landmarks is None or len(landmarks) != 21:
            return None
        wrist = _xy(landmarks[0])
        index_mcp = _xy(landmarks[5])
        pinky_mcp = _xy(landmarks[17])
        index_vector = (index_mcp[0] - wrist[0], index_mcp[1] - wrist[1])
        pinky_vector = (pinky_mcp[0] - wrist[0], pinky_mcp[1] - wrist[1])
        denominator = math.hypot(*index_vector) * math.hypot(*pinky_vector)
        if denominator <= 1e-9:
            return None
        cross = (
            index_vector[0] * pinky_vector[1]
            - index_vector[1] * pinky_vector[0]
        ) / denominator
        if abs(cross) < cls.MIN_ORIENTATION_MAGNITUDE:
            return None
        return cross

    @staticmethod
    def _is_open_hand(gesture, finger_states):
        if gesture == "OPEN_PALM":
            return True
        if isinstance(finger_states, dict) and gesture == "UNKNOWN":
            return all(
                bool(finger_states.get(name, False))
                for name in ("index", "middle", "ring", "pinky")
            )
        return False

    def update(self, landmarks, gesture, finger_states=None, now=None):
        """Return BACK_OF_HAND only on an immediate flip after OPEN_PALM."""
        now = time.monotonic() if now is None else float(now)
        gesture = gesture.strip().upper() if isinstance(gesture, str) else "UNKNOWN"

        if landmarks is None or len(landmarks) != 21:
            self.reset()
            return gesture

        if gesture in self.DISARM_GESTURES:
            self.reset()
            return gesture

        score = self.orientation_score(landmarks)
        if score is None:
            if (
                self.armed_at is not None
                and (now - self.armed_at) > self.arm_window_seconds
            ):
                self.reset()
            return gesture

        sign = 1 if score > 0 else -1
        open_hand = self._is_open_hand(gesture, finger_states)

        # Already inside an active back-of-hand hold
        if self._flip_started_at is not None:
            if (
                open_hand
                and sign != self.armed_sign
                and (now - self._flip_started_at) <= self.flip_hold_timeout_seconds
            ):
                return "BACK_OF_HAND"
            self.reset()
            # Allow starting a fresh palm reference if open palm returned
            if gesture == "OPEN_PALM":
                self._palm_sign = sign
                self._palm_streak = 1
                if self._palm_streak >= self.min_palm_frames:
                    self.armed_sign = sign
                    self.armed_at = now
            return gesture

        # Armed from a recent OPEN_PALM: check for immediate flip to back of open hand
        if self.armed_sign is not None:
            if (now - self.armed_at) > self.arm_window_seconds:
                self.reset()
            elif sign != self.armed_sign:
                if open_hand:
                    self._flip_started_at = now
                    return "BACK_OF_HAND"
                return gesture
            else:
                if gesture == "OPEN_PALM":
                    self.armed_at = now
                return gesture

        # Disarmed: require consecutive OPEN_PALM frames before arming exit flip
        if gesture == "OPEN_PALM":
            if sign == self._palm_sign:
                self._palm_streak += 1
            else:
                self._palm_sign = sign
                self._palm_streak = 1

            if self._palm_streak >= self.min_palm_frames:
                self.armed_sign = sign
                self.armed_at = now
        else:
            self._palm_streak = 0
            self._palm_sign = None

        return gesture
