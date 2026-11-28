"""One-shot left-click detector triggered by half-curling the pointing index finger."""

import time


class IndexCurlClickDetector:
    """Emit one click when a straight POINTING index finger curls halfway.

    Sequence:
      1. User points steadily with straight index finger (`POINTING`).
      2. Index bends into a half-curl (`INDEX_CURL` / extension_score < 0.50)
         while middle, ring, and pinky stay folded -> fires one click and keeps
         ``press_active=True`` so the cursor remains anchored on target.
      3. Must straighten back to ``POINTING`` before another click can fire.
    """

    def __init__(
        self,
        cooldown_seconds=0.45,
        max_curl_window_seconds=1.5,
        min_curl_frames=2,
        straight_enter_score=0.58,
        curl_enter_score=0.50,
        curl_min_reach=0.45,
        curl_min_straightness=0.50,
    ):
        self.cooldown_seconds = max(0.0, float(cooldown_seconds))
        self.max_curl_window_seconds = max(0.2, float(max_curl_window_seconds))
        self.min_curl_frames = max(1, int(min_curl_frames))
        self.straight_enter_score = float(straight_enter_score)
        self.curl_enter_score = float(curl_enter_score)
        self.curl_min_reach = float(curl_min_reach)
        self.curl_min_straightness = float(curl_min_straightness)

        self._armed = False
        self._pointing_at = -1e9
        self._curl_frames = 0
        self._press_active = False
        self._last_click_at = -1e9

    def reset(self):
        self._armed = False
        self._curl_frames = 0
        self._press_active = False

    def _result(self, click_triggered=False):
        return {
            "click_triggered": bool(click_triggered),
            "press_active": bool(self._press_active),
            "armed": bool(self._armed),
        }

    def update(
        self,
        finger_states,
        finger_geometry=None,
        tracking_available=True,
        now=None,
    ):
        now = time.monotonic() if now is None else float(now)
        if not tracking_available or not isinstance(finger_states, dict):
            self.reset()
            return self._result(False)

        other_folded = not any(
            bool(finger_states.get(name, False))
            for name in ("middle", "ring", "pinky")
        )
        if not other_folded:
            self.reset()
            return self._result(False)

        idx_geom = (finger_geometry or {}).get("index")
        if idx_geom is not None:
            ext_score = float(idx_geom.get("extension_score", 0.0))
            norm_reach = float(idx_geom.get("normalized_reach", 0.0))
            straightness = float(idx_geom.get("straightness", 0.70))
            is_straight_pointing = ext_score >= self.straight_enter_score
            is_half_curled = (
                ext_score < self.curl_enter_score
                and norm_reach >= self.curl_min_reach
                and straightness >= self.curl_min_straightness
            )
        else:
            idx_ext = bool(finger_states.get("index", False))
            is_straight_pointing = idx_ext
            is_half_curled = not idx_ext

        if is_straight_pointing:
            self._armed = True
            self._pointing_at = now
            self._curl_frames = 0
            self._press_active = False
            return self._result(False)

        if self._press_active:
            if not is_half_curled:
                self._press_active = False
            return self._result(False)

        if not self._armed or (now - self._pointing_at) > self.max_curl_window_seconds:
            self.reset()
            return self._result(False)

        if is_half_curled:
            self._curl_frames += 1
            if self._curl_frames >= self.min_curl_frames:
                self._armed = False
                self._curl_frames = 0
                self._press_active = True
                if (now - self._last_click_at) >= self.cooldown_seconds:
                    self._last_click_at = now
                    return self._result(True)
            return self._result(False)

        # Full tight fist / collapsed reach cancels pending curl click cleanly
        self.reset()
        return self._result(False)
