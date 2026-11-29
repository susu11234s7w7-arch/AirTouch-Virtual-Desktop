"""Inject native Windows touch contacts for the air-touch interface."""

import ctypes
import os


class _POINT(ctypes.Structure):
    _fields_ = (("x", ctypes.c_int32), ("y", ctypes.c_int32))


class _RECT(ctypes.Structure):
    _fields_ = (
        ("left", ctypes.c_int32),
        ("top", ctypes.c_int32),
        ("right", ctypes.c_int32),
        ("bottom", ctypes.c_int32),
    )


class _POINTER_INFO(ctypes.Structure):
    _fields_ = (
        ("pointerType", ctypes.c_uint32),
        ("pointerId", ctypes.c_uint32),
        ("frameId", ctypes.c_uint32),
        ("pointerFlags", ctypes.c_uint32),
        ("sourceDevice", ctypes.c_void_p),
        ("hwndTarget", ctypes.c_void_p),
        ("ptPixelLocation", _POINT),
        ("ptHimetricLocation", _POINT),
        ("ptPixelLocationRaw", _POINT),
        ("ptHimetricLocationRaw", _POINT),
        ("dwTime", ctypes.c_uint32),
        ("historyCount", ctypes.c_uint32),
        ("InputData", ctypes.c_int32),
        ("dwKeyStates", ctypes.c_uint32),
        ("PerformanceCount", ctypes.c_uint64),
        ("ButtonChangeType", ctypes.c_int32),
    )


class _POINTER_TOUCH_INFO(ctypes.Structure):
    _fields_ = (
        ("pointerInfo", _POINTER_INFO),
        ("touchFlags", ctypes.c_uint32),
        ("touchMask", ctypes.c_uint32),
        ("rcContact", _RECT),
        ("rcContactRaw", _RECT),
        ("orientation", ctypes.c_uint32),
        ("pressure", ctypes.c_uint32),
    )


class WindowsTouchInjector:
    """Send single-contact touch taps through the Windows pointer input API."""

    PT_TOUCH = 2
    TOUCH_FEEDBACK_DEFAULT = 0x1
    TOUCH_MASK_CONTACTAREA = 0x1
    TOUCH_MASK_PRESSURE = 0x4

    POINTER_FLAG_INRANGE = 0x00000002
    POINTER_FLAG_INCONTACT = 0x00000004
    POINTER_FLAG_DOWN = 0x00010000
    POINTER_FLAG_UP = 0x00040000

    def __init__(self, contact_radius=5, user32=None, platform_name=None):
        self.contact_radius = max(1, int(contact_radius))
        self.available = False
        self.error = None
        self._user32 = None
        self._active_point = None

        active_os = os.name if platform_name is None else platform_name
        if active_os != "nt" and user32 is None:
            self.error = "Windows touch injection is available only on Windows"
            return

        try:
            self._user32 = (
                user32
                if user32 is not None
                else ctypes.WinDLL("user32", use_last_error=True)
            )
            self._user32.InitializeTouchInjection.argtypes = (
                ctypes.c_uint32,
                ctypes.c_uint32,
            )
            self._user32.InitializeTouchInjection.restype = ctypes.c_int
            self._user32.InjectTouchInput.argtypes = (
                ctypes.c_uint32,
                ctypes.POINTER(_POINTER_TOUCH_INFO),
            )
            self._user32.InjectTouchInput.restype = ctypes.c_int
            initialized = self._user32.InitializeTouchInjection(
                1, self.TOUCH_FEEDBACK_DEFAULT
            )
            if not initialized:
                self.error = self._last_error("InitializeTouchInjection")
                return
            self.available = True
        except (AttributeError, OSError) as exc:
            self.error = f"Could not initialize Windows touch input: {exc}"

    @staticmethod
    def _last_error(operation):
        error_code = ctypes.get_last_error()
        if error_code:
            return f"{operation} failed with Windows error {error_code}"
        return f"{operation} failed"

    def _make_contact(self, point, flags):
        x, y = int(point[0]), int(point[1])
        radius = self.contact_radius
        contact = _RECT(x - radius, y - radius, x + radius, y + radius)
        return _POINTER_TOUCH_INFO(
            pointerInfo=_POINTER_INFO(
                pointerType=self.PT_TOUCH,
                pointerId=1,
                frameId=0,
                pointerFlags=flags,
                sourceDevice=None,
                hwndTarget=None,
                ptPixelLocation=_POINT(x, y),
                ptHimetricLocation=_POINT(0, 0),
                ptPixelLocationRaw=_POINT(x, y),
                ptHimetricLocationRaw=_POINT(0, 0),
                dwTime=0,
                historyCount=1,
                InputData=0,
                dwKeyStates=0,
                PerformanceCount=0,
                ButtonChangeType=0,
            ),
            touchFlags=0,
            touchMask=self.TOUCH_MASK_CONTACTAREA | self.TOUCH_MASK_PRESSURE,
            rcContact=contact,
            rcContactRaw=contact,
            orientation=0,
            pressure=512,
        )

    def _inject(self, contact):
        contacts = (_POINTER_TOUCH_INFO * 1)(contact)
        if not self._user32.InjectTouchInput(1, contacts):
            self.error = self._last_error("InjectTouchInput")
            return False
        self.error = None
        return True

    def tap(self, point):
        """Send one native touch down/up pair at an absolute screen pixel."""
        if not self.available or point is None:
            return False
        if self._active_point is not None and not self.release():
            return False

        x, y = int(point[0]), int(point[1])
        self._active_point = (x, y)
        down_flags = (
            self.POINTER_FLAG_INRANGE
            | self.POINTER_FLAG_INCONTACT
            | self.POINTER_FLAG_DOWN
        )
        if not self._inject(self._make_contact((x, y), down_flags)):
            self._active_point = None
            return False
        return self.release()

    def release(self):
        """Release any active touch contact without leaving stuck state."""
        if self._active_point is None:
            return True
        point = self._active_point
        self._active_point = None
        if not self.available or self._user32 is None:
            return False
        contact = self._make_contact(point, self.POINTER_FLAG_UP)
        return self._inject(contact)
