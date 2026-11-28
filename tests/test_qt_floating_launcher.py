import os
import unittest
from unittest.mock import MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

from main import execute_windows_command
from vision_engine.desktop_interaction import DEFAULT_APPS, compute_arc_tile_rects
from vision_engine.qt_floating_launcher import (
    AirCursorWindow,
    CameraPreviewWindow,
    FloatingLauncherWindow,
)


class TestQtFloatingLauncher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = FloatingLauncherWindow(QRect(0, 0, 1920, 1080))

    def tearDown(self):
        self.window.close()
        self.app.processEvents()

    def test_frameless_topmost_transparent_shape_has_only_tile_and_exit_regions(self):
        flags = self.window.windowFlags()
        self.assertTrue(flags & Qt.WindowType.FramelessWindowHint)
        self.assertTrue(flags & Qt.WindowType.WindowStaysOnTopHint)
        self.assertTrue(
            self.window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        )
        self.assertEqual(len(self.window.tile_rects), len(DEFAULT_APPS))
        self.assertGreaterEqual(len(self.window.tile_rects), 10)
        for required in ("antigravity", "telegram", "psiphon", "pycharm", "chrome", "vscode"):
            self.assertIn(required, self.window.tile_rects)
        self.assertFalse(self.window.mask().contains(QPoint(20, 20)))
        chrome = self.window.tile_rects["chrome"]
        self.assertTrue(
            self.window.mask().contains(
                QPoint((chrome[0] + chrome[2]) // 2, (chrome[1] + chrome[3]) // 2)
            )
        )
        self.assertTrue(self.window.mask().contains(self.window.exit_rect.center()))

    def test_arc_tile_rects_do_not_overlap_on_laptop_or_desktop_screens(self):
        for w, h in ((1280, 720), (1366, 768), (1920, 1080)):
            for deg in (0, 60, 180):
                rects = compute_arc_tile_rects(w, h, orbit_angle=deg * 3.14159265 / 180.0)
                qrects = [QRect(x1, y1, x2 - x1, y2 - y1) for x1, y1, x2, y2 in rects.values()]
                for i in range(len(qrects)):
                    for j in range(i + 1, len(qrects)):
                        self.assertFalse(
                            qrects[i].intersects(qrects[j]),
                            f"Overlap on {w}x{h} angle={deg}: {qrects[i]} vs {qrects[j]}",
                        )

    def test_orbit_rotation_updates_tile_positions_and_renders(self):
        before = dict(self.window.tile_rects)
        self.window.show()
        self.window.set_orbit_angle(0.75)
        self.window.repaint()
        self.assertNotEqual(self.window.tile_rects, before)

    def test_mouse_click_selects_the_tile_and_exit_ui(self):
        selected = []
        exited = []
        self.window.appSelected.connect(selected.append)
        self.window.exitRequested.connect(lambda: exited.append(True))
        self.window.show()
        self.app.processEvents()

        for tile_id in ("chrome", "antigravity", "telegram", "psiphon"):
            bounds = self.window.tile_rects[tile_id]
            pt = QPoint((bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2)
            QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, pos=pt)
        self.assertEqual(selected, ["chrome", "antigravity", "telegram", "psiphon"])

        exit_point = self.window.exit_rect.center()
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, pos=exit_point)
        self.assertEqual(exited, [True])

    def test_3d_pop_out_animation_and_hover_lift_render_cleanly(self):
        self.window.show_animated()
        self.assertTrue(self.window.isVisible())
        self.assertEqual(self.window._open_progress, 0.0)
        self.window.set_air_state("antigravity", dwell_ready=True)
        for val in (0.35, 0.75, 1.0):
            self.window._on_pop_value(val)
            self.window._tick_hover_animations()
            self.window.repaint()
        self.assertGreater(self.window._hover_levels["antigravity"], 0.0)

    def test_execute_windows_command_supports_new_apps(self):
        mock_exec = MagicMock()
        mock_exec.open_antigravity.return_value = "OPEN_ANTIGRAVITY executed"
        mock_exec.open_telegram.return_value = "OPEN_TELEGRAM executed"
        mock_exec.open_psiphon.return_value = "OPEN_PSIPHON executed"
        mock_exec.open_pycharm.return_value = "OPEN_PYCHARM executed"

        self.assertEqual(
            execute_windows_command(mock_exec, "OPEN_ANTIGRAVITY"),
            "OPEN_ANTIGRAVITY executed",
        )
        self.assertEqual(
            execute_windows_command(mock_exec, "OPEN_TELEGRAM"),
            "OPEN_TELEGRAM executed",
        )
        self.assertEqual(
            execute_windows_command(mock_exec, "OPEN_PSIPHON"),
            "OPEN_PSIPHON executed",
        )
        self.assertEqual(
            execute_windows_command(mock_exec, "OPEN_PYCHARM"),
            "OPEN_PYCHARM executed",
        )

    def test_air_cursor_is_visible_outside_tiles_and_click_through(self):
        cursor = AirCursorWindow(QRect(0, 0, 1920, 1080))
        flags = cursor.windowFlags()
        self.assertTrue(flags & Qt.WindowType.FramelessWindowHint)
        self.assertTrue(flags & Qt.WindowType.WindowStaysOnTopHint)
        self.assertTrue(flags & Qt.WindowType.WindowTransparentForInput)
        self.assertTrue(
            cursor.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        )

        cursor.set_cursor_position((80, 90))
        self.app.processEvents()
        self.assertTrue(cursor.isVisible())
        self.assertEqual(cursor.cursor_local, QPoint(80, 90))
        self.assertTrue(cursor.mask().isEmpty())

        cursor.hide_cursor()
        self.app.processEvents()
        self.assertFalse(cursor.isVisible())
        self.assertIsNone(cursor.cursor_local)
        cursor.close()

    def test_closing_preview_hides_only_its_window(self):
        preview = CameraPreviewWindow()
        preview.show()
        self.app.processEvents()
        preview.close()
        self.app.processEvents()
        self.assertFalse(preview.isVisible())
        self.assertTrue(self.app.closingDown() is False)
        preview.deleteLater()


if __name__ == "__main__":
    unittest.main()
