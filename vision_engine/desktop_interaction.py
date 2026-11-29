"""Pure state, 3D orbital layout, and pointer logic for AirTouch's launcher."""

from dataclasses import dataclass
from enum import Enum
import math
import time

from vision_engine.virtual_interface import CursorSmoother


class InteractionMode(str, Enum):
    MONITORING = "MONITORING"
    DESKTOP_MODE = "DESKTOP_MODE"
    LAUNCHER_VISIBLE = "LAUNCHER_VISIBLE"
    APP_HOVER = "APP_HOVER"
    APP_LAUNCHING = "APP_LAUNCHING"
    CLOSING = "CLOSING"


@dataclass(frozen=True)
class LauncherApp:
    tile_id: str
    label: str
    command: str
    fallback_glyph: str
    accent: tuple


DEFAULT_APPS = (
    LauncherApp("antigravity", "Antigravity", "OPEN_ANTIGRAVITY", "AG", (56, 189, 248)),
    LauncherApp("vscode", "VS Code", "OPEN_VSCODE", "</>", (37, 150, 255)),
    LauncherApp("chrome", "Google Chrome", "OPEN_CHROME", "CR", (72, 160, 255)),
    LauncherApp("telegram", "Telegram", "OPEN_TELEGRAM", "TG", (42, 171, 238)),
    LauncherApp("psiphon", "Psiphon VPN", "OPEN_PSIPHON", "VPN", (244, 92, 92)),
    LauncherApp("pycharm", "PyCharm", "OPEN_PYCHARM", "PC", (45, 212, 191)),
    LauncherApp("explorer", "File Explorer", "OPEN_EXPLORER", "DIR", (251, 191, 36)),
    LauncherApp("edge", "Microsoft Edge", "OPEN_EDGE", "ED", (34, 211, 238)),
    LauncherApp("calculator", "Calculator", "OPEN_CALCULATOR", "CAL", (99, 230, 170)),
    LauncherApp("settings", "Settings", "OPEN_SETTINGS", "CFG", (148, 163, 184)),
)


def compute_arc_tile_layout(
    screen_width,
    screen_height,
    tile_width=None,
    tile_height=None,
    apps=DEFAULT_APPS,
    orbit_angle=0.0,
):
    """Place apps on a zero-overlap 3D tilted orbital carousel ring."""
    width = max(320, int(screen_width))
    height = max(240, int(screen_height))

    tile_w = (
        int(tile_width)
        if tile_width is not None
        else max(106, min(138, int(width * 0.078)))
    )
    tile_h = (
        int(tile_height)
        if tile_height is not None
        else max(112, min(144, int(height * 0.135)))
    )

    center_x = width / 2.0
    center_y = height * 0.50 + min(24.0, height * 0.025)
    rx = min(width * 0.37, max(tile_w * 3.5, 470.0))
    ry = min(height * 0.32, max(tile_h * 1.92, 225.0))

    count = max(1, len(apps))
    rects = {}
    depths = {}
    for idx, app in enumerate(apps):
        theta = float(orbit_angle) + (2.0 * math.pi * idx / count)
        cx = center_x + rx * math.sin(theta)
        cy = center_y - ry * math.cos(theta)
        # Depth in [0.0 (top/rear), 1.0 (bottom/front)]
        depth = 0.5 * (1.0 - math.cos(theta))
        rects[app.tile_id] = (
            int(round(cx - tile_w / 2)),
            int(round(cy - tile_h / 2)),
            int(round(cx + tile_w / 2)),
            int(round(cy + tile_h / 2)),
        )
        depths[app.tile_id] = depth
    return rects, depths


def compute_arc_tile_rects(
    screen_width,
    screen_height,
    tile_width=None,
    tile_height=None,
    apps=DEFAULT_APPS,
    orbit_angle=0.0,
):
    """Return only tile bounding rects for hit-testing and masks."""
    rects, _ = compute_arc_tile_layout(
        screen_width,
        screen_height,
        tile_width=tile_width,
        tile_height=tile_height,
        apps=apps,
        orbit_angle=orbit_angle,
    )
    return rects


def map_normalized_to_screen(x, y, screen_width, screen_height, mirrored=True):
    """Map a normalized index-tip point to physical desktop pixels."""
    if x is None or y is None:
        return None
    nx = max(0.0, min(1.0, float(x)))
    ny = max(0.0, min(1.0, float(y)))
    if not mirrored:
        nx = 1.0 - nx
    return (
        int(round(nx * max(0, int(screen_width) - 1))),
        int(round(ny * max(0, int(screen_height) - 1))),
    )


class DesktopInteractionStateMachine:
    """Coordinate gestures, 3D orbital rotation, hover feedback, and click-to-launch."""

    ROTATION_DEADZONE_RAD = 0.16
    ROTATION_GAIN = 2.6
    MAX_ORBIT_SPEED_RAD_S = 2.1

    def __init__(
        self,
        screen_size,
        cooldown_seconds=1.8,
        dwell_seconds=0.5,
        cursor_smoother=None,
        apps=DEFAULT_APPS,
    ):
        self.screen_width, self.screen_height = map(int, screen_size)
        self.cooldown_seconds = max(0.0, float(cooldown_seconds))
        self.dwell_seconds = max(0.0, float(dwell_seconds))
        self.apps = {app.tile_id: app for app in apps}
        self._apps_ordered = tuple(apps)
        self.orbit_angle = 0.0
        self._last_orbit_at = None
        self.tile_rects = compute_arc_tile_rects(
            self.screen_width,
            self.screen_height,
            apps=self._apps_ordered,
            orbit_angle=self.orbit_angle,
        )
        self.cursor_smoother = cursor_smoother or CursorSmoother(
            alpha=0.55,
            deadzone_px=1.0,
            adaptive=True,
            min_alpha=0.30,
            max_alpha=0.90,
            low_speed_px=6.0,
            high_speed_px=55.0,
        )
        self.mode = InteractionMode.MONITORING
        self.cursor_xy = None
        self.hovered_app = None
        self.hover_started_at = None
        self.dwell_ready = False
        self.last_launch_at = -1e9
        self.selected_app = None

    @property
    def launcher_visible(self):
        return self.mode in (
            InteractionMode.LAUNCHER_VISIBLE,
            InteractionMode.APP_HOVER,
        )

    def _clear_pointer(self):
        self.cursor_xy = None
        self.hovered_app = None
        self.hover_started_at = None
        self.dwell_ready = False
        self.cursor_smoother.reset()

    def _update_orbit_from_roll(self, hand_roll_rad, now):
        if hand_roll_rad is None:
            self._last_orbit_at = now
            return
        if self._last_orbit_at is None:
            self._last_orbit_at = now
            return

        dt = max(0.0, min(0.15, now - self._last_orbit_at))
        self._last_orbit_at = now

        roll = float(hand_roll_rad)
        if abs(roll) < self.ROTATION_DEADZONE_RAD or dt <= 0.0:
            return

        signed = 1.0 if roll > 0 else -1.0
        magnitude = min(
            self.MAX_ORBIT_SPEED_RAD_S,
            (abs(roll) - self.ROTATION_DEADZONE_RAD) * self.ROTATION_GAIN,
        )
        self.orbit_angle = (self.orbit_angle + signed * magnitude * dt) % (2.0 * math.pi)
        self.tile_rects = compute_arc_tile_rects(
            self.screen_width,
            self.screen_height,
            apps=self._apps_ordered,
            orbit_angle=self.orbit_angle,
        )

    def hit_test(self, point):
        if point is None:
            return None
        px, py = point
        # Check front-most cards first so hit testing matches visual Z-order
        _, depths = compute_arc_tile_layout(
            self.screen_width,
            self.screen_height,
            apps=self._apps_ordered,
            orbit_angle=self.orbit_angle,
        )
        ordered = sorted(
            self.tile_rects.items(),
            key=lambda item: depths.get(item[0], 0.5),
            reverse=True,
        )
        for tile_id, (x1, y1, x2, y2) in ordered:
            if x1 <= px <= x2 and y1 <= py <= y2:
                return tile_id
        return None

    def _update_pointer(self, pointer_norm, now, track_hover=True):
        if pointer_norm is None:
            self._clear_pointer()
            if self.mode == InteractionMode.APP_HOVER:
                self.mode = InteractionMode.LAUNCHER_VISIBLE
            return [], None
        raw = map_normalized_to_screen(
            pointer_norm[0], pointer_norm[1], self.screen_width, self.screen_height
        )
        self.cursor_xy = self.cursor_smoother.update(raw)
        if not track_hover:
            self.hovered_app = None
            self.hover_started_at = None
            self.dwell_ready = False
            return [], None

        target = self.hit_test(self.cursor_xy)
        if target != self.hovered_app:
            self.hovered_app = target
            self.hover_started_at = now if target else None
            self.dwell_ready = target is not None and self.dwell_seconds <= 0.0
        elif target is not None and self.hover_started_at is not None:
            self.dwell_ready = now - self.hover_started_at >= self.dwell_seconds
        self.mode = (
            InteractionMode.APP_HOVER
            if self.hovered_app is not None
            else InteractionMode.LAUNCHER_VISIBLE
        )
        return [], None

    def process_frame(
        self,
        gesture,
        pointer_norm=None,
        tracking_available=True,
        now=None,
        hand_roll_rad=None,
    ):
        """Process one stabilized camera result and return UI/action requests."""
        now = time.monotonic() if now is None else float(now)
        gesture = gesture.strip().upper() if isinstance(gesture, str) else "UNKNOWN"
        actions = []
        selected = None

        if self.mode == InteractionMode.CLOSING:
            return self._result(actions, selected)

        if not tracking_available:
            self._clear_pointer()
            self._last_orbit_at = None
            if self.mode == InteractionMode.APP_HOVER:
                self.mode = InteractionMode.LAUNCHER_VISIBLE
            return self._result(actions, selected)

        if gesture == "TWO_HANDS_OPEN_PALM":
            self.close()
            return self._result(["EXIT_APP"], selected)

        if self.mode == InteractionMode.APP_LAUNCHING:
            return self._result(actions, selected)

        if gesture == "FIST":
            if self.mode != InteractionMode.DESKTOP_MODE:
                actions.extend(("HIDE_LAUNCHER", "HIDE_PREVIEW", "FOCUS_DESKTOP"))
                self.mode = InteractionMode.DESKTOP_MODE
            self._clear_pointer()
            self._last_orbit_at = None
            return self._result(actions, selected)

        if gesture == "OPEN_PALM":
            if not self.launcher_visible:
                actions.extend(("HIDE_PREVIEW", "SHOW_DESKTOP", "SHOW_LAUNCHER"))
                self.last_launch_at = -1e9
                self._last_orbit_at = now
            else:
                self._update_orbit_from_roll(hand_roll_rad, now)
            self.mode = InteractionMode.LAUNCHER_VISIBLE
            self._clear_pointer()
            return self._result(actions, selected)

        if gesture == "POINTING":
            self._last_orbit_at = None
            if self.launcher_visible or self.mode == InteractionMode.DESKTOP_MODE:
                actions, selected = self._update_pointer(
                    pointer_norm,
                    now,
                    track_hover=self.launcher_visible,
                )
            return self._result(actions, selected)

        if gesture in ("THUMBS_UP", "INDEX_CURL", "PINCH", "PEACE"):
            # Anchor cursor at its last pointed coordinate while clicking so
            # raising the middle finger or transitioning fingers never drags off target.
            self._last_orbit_at = None
            return self._result(actions, selected)

        # UNKNOWN and all unassigned gestures clear stale pointer coordinates.
        self._last_orbit_at = None
        self._clear_pointer()
        if self.mode == InteractionMode.APP_HOVER:
            self.mode = InteractionMode.LAUNCHER_VISIBLE
        return self._result(actions, selected)

    def select_tile_click(self, tile_id, now=None):
        """Handle a real mouse click inside a tile's shaped input region."""
        now = time.monotonic() if now is None else float(now)
        if not self.launcher_visible or tile_id not in self.apps:
            return self._result([], None)
        actions, selected = self._begin_launch(tile_id, now)
        return self._result(actions, selected)

    def _begin_launch(self, tile_id, now):
        if now - self.last_launch_at < self.cooldown_seconds:
            return [], None
        app = self.apps[tile_id]
        self.selected_app = app.tile_id
        self.last_launch_at = now
        self.mode = InteractionMode.APP_LAUNCHING
        self._clear_pointer()
        return ["HIDE_LAUNCHER", "LAUNCH_APP"], app

    def launch_completed(self, succeeded):
        """Keep camera monitoring after launch; reopen the dock only on failure."""
        if self.mode != InteractionMode.APP_LAUNCHING:
            return []
        if succeeded:
            self.mode = InteractionMode.DESKTOP_MODE
            self._clear_pointer()
            return []
        self.mode = InteractionMode.LAUNCHER_VISIBLE
        self.selected_app = None
        return ["SHOW_LAUNCHER"]

    def close(self):
        self.mode = InteractionMode.CLOSING
        self._clear_pointer()

    def _result(self, actions, selected):
        return {
            "mode": self.mode.value,
            "actions": actions,
            "cursor_xy": self.cursor_xy,
            "hovered_app": self.hovered_app,
            "dwell_ready": self.dwell_ready,
            "selected_app": selected,
            "orbit_angle": self.orbit_angle,
        }
