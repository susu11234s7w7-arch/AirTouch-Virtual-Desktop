"""One-shot left-click detector triggered by raising the thumb (THUMBS_UP)."""

import time


class ThumbsUpClickDetector:
    """Emit one click when the user raises their thumb with other fingers folded.

    Includes frame confirmation, hold lock (one-shot), and flicker tolerance so
    holding THUMBS_UP never emits repeated clicks.
    """

    def __init__(
        self,
        cooldown_seconds=0.60,
        min_confirm_frames=2,
        release_frames=2,
    ):
        self.cooldown_seconds = max(0.0, float(cooldown_seconds))
        self.min_confirm_frames = max(1, int(min_confirm_frames))
        self.release_frames = max(1, int(release_frames))

        self._thumbs_streak = 0
        self._release_streak = 0
        self._was_thumbs_up = False
        self._press_active = False
        self._last_click_at = -1e9

    def reset(self):
        self._thumbs_streak = 0
        self._release_streak = 0
        self._was_thumbs_up = False
        self._press_active = False

    def _result(self, click_triggered=False):
        return {
            "click_triggered": bool(click_triggered),
            "press_active": bool(self._press_active),
            "locked": bool(self._was_thumbs_up),
        }

    def update(self, gesture, tracking_available=True, now=None):
        now = time.monotonic() if now is None else float(now)
        if not tracking_available:
            self.reset()
            return self._result(False)

        gesture = gesture.strip().upper() if isinstance(gesture, str) else "UNKNOWN"

        if gesture == "THUMBS_UP":
            self._release_streak = 0
            self._press_active = True
            if self._was_thumbs_up:
                return self._result(False)

            self._thumbs_streak += 1
            if self._thumbs_streak >= self.min_confirm_frames:
                self._was_thumbs_up = True
                if (now - self._last_click_at) >= self.cooldown_seconds:
                    self._last_click_at = now
                    return self._result(True)
            return self._result(False)

        self._thumbs_streak = 0
        if self._was_thumbs_up or self._press_active:
            self._release_streak += 1
            immediate_release = gesture in ("POINTING", "OPEN_PALM", "FIST", "PEACE")
            if immediate_release or self._release_streak >= self.release_frames:
                self._was_thumbs_up = False
                self._press_active = False
                self._release_streak = 0

        return self._result(False)
