# AirTouch Virtual Desktop

AirTouch is a Windows hand-gesture controller built with OpenCV, MediaPipe, and PySide6. The dedicated camera worker runs independently at high frame rates while the desktop launcher and air cursor track smoothly over Windows.

## Camera preview and 3D desktop overlay

- **Camera preview:** A separate Qt window shows the mirrored camera image and tracked hand landmarks during monitoring, and disables preview rendering when hidden so desktop mouse tracking runs smoothly without stutter.
- **3D Navy Orbital Desktop Launcher:** A separate PySide6 frameless, translucent, always-on-top deep-navy programming-HUD overlay. Opening your palm (`OPEN_PALM`) reveals the clean Windows desktop (`SHOW_DESKTOP`) and pops the 10 app cards out in 3D space. Rotating/tilting your open hand smoothly orbits the 3D carousel ring so you can bring any app forward.
- **Smooth Air Cursor:** A separate full-screen transparent, click-through layer shows a glowing yellow cursor anywhere on the desktop while `POINTING` is stable, powered by velocity-adaptive EMA smoothing (`CursorSmoother`) for jitter-free aiming and rapid movement.

## Gesture controls

| Gesture | Action |
| --- | --- |
| `OPEN_PALM` | Hide preview, reveal Windows desktop, and pop out the 3D navy app launcher |
| Rotate / tilt `OPEN_PALM` left or right | Revolve / orbit the 10 3D app cards around the ring |
| `POINTING` | Move the smooth touch target marker and elevate hovered app cards in 3D |
| Raise middle finger while pointing (`PEACE`) | Send one native Windows touch tap at the target (with Win32 left-click fallback if blocked). Return to `POINTING` to arm the next tap; holding it does not repeat taps. |
| Calibrated `PINCH` while pointing | Also sends one native Windows touch tap (or left-click fallback) at the current target |
| Stable physical mouse click | Select the clicked app tile as a fallback |
| `FIST` | Hide the preview and launcher, then enter desktop mode; camera tracking continues |
| Raise thumb (`THUMBS_UP`) | Keep the cursor anchored; does not click |
| Hold `PEACE` | Touch target stays anchored; no repeated taps |
| `UNKNOWN` or tracking loss | Hide the touch target, cancel hover feedback, and block touch input |
| Hold **BOTH open palms** in view for 1 second | Exit AirTouch and release the camera (`TWO_HANDS_OPEN_PALM`); moving or turning one hand cannot trigger exit |

The deep-navy 3D orbital launcher contains **Antigravity**, **VS Code**, **Google Chrome**, **Telegram**, **Psiphon VPN**, **PyCharm**, **File Explorer**, **Microsoft Edge**, **Calculator**, and **Windows Settings**. A successful launch hides the launcher and leaves the camera worker active. Exit UI is available on the launcher and in the system tray.

## Install and run (PowerShell)

From the project root:

```powershell
.\.venv-overlay\Scripts\python.exe -m pip install -r .\requirements.txt
.\.venv-overlay\Scripts\python.exe .\main.py
```

## Tests

```powershell
.\.venv-overlay\Scripts\python.exe -m unittest discover -s .\tests -v
```

## Project layout

```text
vision_engine/
  air_mouse.py                   Native Win32 cursor movement and click injection
  touch_input.py                 Native Windows touch injection for air taps
  middle_finger_tap.py           POINTING -> PEACE middle-finger one-shot tap detector
  camera_worker.py               Single-owner camera/MediaPipe QThread worker
  desktop_interaction.py         3D orbital layout, state machine, and rotation logic
  qt_floating_launcher.py        Deep-navy 3D pop-out launcher, air cursor, and preview
  index_curl_click.py            Index finger half-curl one-shot click detector
  gesture_stabilizer.py          Debounce stable gesture events
  hand_orientation.py            Legacy orientation detector, not used for application exit
  gesture_classifier.py          Scale-invariant gesture & half-curl classifier
  gesture_recognition.py         MediaPipe landmark adapter
  hand_tracker.py                MediaPipe video pipeline with fast inference scaling
  pinch_calibrator.py            Calibrated pinch hysteresis and cooldown
  virtual_interface.py           Adaptive CursorSmoother and in-frame dock utilities
main.py                          Qt application shell and desktop interaction wiring
tools/                           Live diagnostic HUD and benchmark suite
windows_command_executor.py      Windows desktop reveal & approved application launcher
tests/                           Automated gesture, click, orbit, and overlay tests
```
