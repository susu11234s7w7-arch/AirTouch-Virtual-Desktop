# Live Camera and Floating Launcher Validation

Automated tests cover the state machine, Qt overlay shape, pinch calibration, cursor mapping, and mocked app launchers. Real camera and desktop behavior must be checked on the target Windows desktop.

## Run the application

From the project root in PowerShell:

```powershell
.\.venv-overlay\Scripts\python.exe -m pip install -r .\requirements.txt
.\.venv-overlay\Scripts\python.exe .\main.py
```

The initial Qt window is the mirrored camera preview. Camera capture and MediaPipe run on a dedicated worker and continue after the preview is hidden. The launcher is a separate transparent, frameless, always-on-top PySide6 window; it is not drawn into the camera image. Its window region covers the five app cards and Exit UI, while transparent gaps pass input to the desktop.

## Gesture checks

1. Confirm the camera preview appears and `results/airtouch_sessions/session_*.csv` records `CAMERA_INITIALIZED`.
2. Hold `FIST`. Confirm the preview and launcher hide, the state becomes `DESKTOP_MODE`, and later tracking events continue. Confirm there is no `MINIMIZE_ALL`/Win+D event.
3. Hold `OPEN_PALM`. Confirm the camera preview stays hidden and the translucent topmost app arc appears over the desktop.
4. Use POINTING and confirm the glowing yellow touch target is visible both on and outside the app cards. Verify each card highlights without launching.
5. While pointing at one card, raise the middle finger briefly and lower it. Confirm one Windows touch tap selects the app. Hold PEACE and verify it does not send another tap.
6. After an app opens, point at a normal window control such as its close button and repeat the middle-finger lift/lower. Confirm the control receives touch input. Calibrated PINCH remains an alternate touch tap.
7. Verify a held PEACE pose, UNKNOWN, and tracking loss never issue touch input; on loss the touch target hides and stale coordinates cannot be touched.
8. Move and rotate one hand, including turning its back toward the camera. Confirm this never exits AirTouch. Hold both open palms in view for one second and confirm the app exits and releases the camera.
9. Use **Exit UI** or the system-tray menu as explicit shutdown fallbacks.
10. Test Chrome, VS Code, Explorer, Edge, and Settings on the Windows installation. A missing app must be reported as `NOT TESTED` rather than counted as success.

The saved empirical PINCH calibration file is loaded by the camera worker and is not changed at runtime. Its one-shot signal remains an alternate touch-tap path. The middle-finger tap has its own short lift/lower state machine and cooldown. Windows receives `InjectTouchInput` contact down/up events; the hand-tracking marker is only a visual aiming aid.

## Diagnostic mode

`tools/live_camera_diagnostic.py` is retained as a legacy telemetry utility; production interaction runs through `main.py` and the PySide6 worker/overlay path. `tools/benchmark.py` measures the vision path.
