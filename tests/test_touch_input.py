import unittest
from unittest.mock import MagicMock

from main import dispatch_air_tap
from vision_engine.touch_input import WindowsTouchInjector


class TestWindowsTouchInjector(unittest.TestCase):
    def test_non_windows_platform_reports_unavailable(self):
        injector = WindowsTouchInjector(platform_name="posix")
        self.assertFalse(injector.available)
        self.assertIn("Windows", injector.error)
        self.assertFalse(injector.tap((100, 200)))

    def test_initialization_failure_reports_error(self):
        user32 = MagicMock()
        user32.InitializeTouchInjection.return_value = 0

        injector = WindowsTouchInjector(user32=user32, platform_name="nt")

        self.assertFalse(injector.available)
        self.assertIn("InitializeTouchInjection failed", injector.error)
        self.assertFalse(injector.tap((100, 200)))

    def test_tap_sends_down_then_up_with_matching_coordinates(self):
        injected = []

        def fake_inject(count, contacts):
            contact = contacts[0]
            injected.append(
                (
                    count,
                    contact.pointerInfo.pointerType,
                    contact.pointerInfo.pointerFlags,
                    contact.pointerInfo.ptPixelLocation.x,
                    contact.pointerInfo.ptPixelLocation.y,
                )
            )
            return 1

        user32 = MagicMock()
        user32.InitializeTouchInjection.return_value = 1
        user32.InjectTouchInput.side_effect = fake_inject

        injector = WindowsTouchInjector(user32=user32, platform_name="nt")
        self.assertTrue(injector.available)
        self.assertTrue(injector.tap((640, 360)))

        expected_down = (
            WindowsTouchInjector.POINTER_FLAG_INRANGE
            | WindowsTouchInjector.POINTER_FLAG_INCONTACT
            | WindowsTouchInjector.POINTER_FLAG_DOWN
        )
        self.assertEqual(
            injected,
            [
                (1, WindowsTouchInjector.PT_TOUCH, expected_down, 640, 360),
                (1, WindowsTouchInjector.PT_TOUCH, WindowsTouchInjector.POINTER_FLAG_UP, 640, 360),
            ],
        )
        self.assertIsNone(injector._active_point)
        self.assertIsNone(injector.error)

    def test_failed_release_does_not_wedge_subsequent_taps(self):
        results = iter([1, 0, 1, 1])
        user32 = MagicMock()
        user32.InitializeTouchInjection.return_value = 1
        user32.InjectTouchInput.side_effect = lambda _count, _contacts: next(results)

        injector = WindowsTouchInjector(user32=user32, platform_name="nt")
        self.assertFalse(injector.tap((200, 200)))
        self.assertIsNone(injector._active_point)

        # Next tap can recover and succeed cleanly
        self.assertTrue(injector.tap((300, 300)))
        self.assertIsNone(injector.error)

    def test_dispatch_air_tap_uses_touch_first_and_falls_back_to_mouse(self):
        touch_ok = MagicMock()
        touch_ok.tap.return_value = True
        move_fn = MagicMock()
        click_fn = MagicMock(return_value=True)

        direct = dispatch_air_tap(
            touch_ok,
            (400, 200),
            screen_origin=(100, 50),
            dpi_scale=1.25,
            move_cursor_fn=move_fn,
            click_fn=click_fn,
        )
        self.assertEqual(direct["method"], "touch")
        self.assertTrue(direct["sent"])
        self.assertEqual(direct["touch_point"], (625, 312))
        move_fn.assert_not_called()
        click_fn.assert_not_called()

        touch_blocked = MagicMock()
        touch_blocked.tap.return_value = False
        fallback = dispatch_air_tap(
            touch_blocked,
            (400, 200),
            screen_origin=(100, 50),
            dpi_scale=1.25,
            move_cursor_fn=move_fn,
            click_fn=click_fn,
        )
        self.assertEqual(fallback["method"], "mouse_fallback")
        self.assertTrue(fallback["sent"])
        self.assertFalse(fallback["touch_sent"])
        self.assertTrue(fallback["mouse_fallback"])
        move_fn.assert_called_once_with((400, 200), screen_origin=(100, 50))
        click_fn.assert_called_once()


if __name__ == "__main__":
    unittest.main()
