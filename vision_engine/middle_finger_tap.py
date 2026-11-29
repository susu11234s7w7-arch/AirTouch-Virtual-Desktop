"""One-shot left-click detector for a middle-finger lift while pointing."""

import time


class MiddleFingerTapDetector:
    """Click once on POINTING -> PEACE; require POINTING again to re-arm."""

    def __init__(self, cooldown_seconds=0.60, min_confirm_frames=2):
        self.cooldown_seconds = max(0.0, float(cooldown_seconds))
        self.min_confirm_frames = max(1, int(min_confirm_frames))
        self._last_click_at = -1e9
        self.reset()

    def reset(self):
        self._armed = False
        self._peace_streak = 0
        self._press_active = False

    def _result(self, click_triggered=False):
        return {
            "click_triggered": bool(click_triggered),
            "press_active": bool(self._press_active),
            "armed": bool(self._armed),
        }

    def update(self, gesture, tracking_available=True, now=None):
        now = time.monotonic() if now is None else float(now)
        if not tracking_available:
            self.reset()
            return self._result(False)

        gesture = gesture.strip().upper() if isinstance(gesture, str) else "UNKNOWN"

        if gesture == "POINTING":
            self._armed = True
            self._peace_streak = 0
            self._press_active = False
            return self._result(False)

        if gesture == "PEACE":
            self._press_active = True
            if not self._armed:
                return self._result(False)

            self._peace_streak += 1
            if self._peace_streak < self.min_confirm_frames:
                return self._result(False)

            # Consume each lift even when it falls inside the click cooldown.
            self._armed = False
            self._peace_streak = 0
            if now - self._last_click_at >= self.cooldown_seconds:
                self._last_click_at = now
                return self._result(True)
            return self._result(False)

        self._peace_streak = 0
        self._press_active = False
        if gesture != "UNKNOWN":
            self._armed = False
        return self._result(False)
