"""Read the screens of this Windows computer so Setup need not ask a person to type them.

detect_screens() returns one dict per screen: label ("Screen 1", ...), inches (diagonal, or None
when Windows does not report a believable physical size), width_px and height_px (real pixels),
and scale (the Windows display scale as a number: 1.0 for 100 percent, 1.25 for 125 percent).
The primary screen comes first, then the others from left to right.

A physical size is given to a screen by the monitor's identity, never by its place in a list:
the monitor's interface name (EnumDisplayDevicesW) must match the size's WMI InstanceName.
Only one monitor with one size may pair without an identity; otherwise inches is None.

Standard library only, import-safe on any OS. Every Windows call sits behind a small private
function (_read_monitors, _read_physical_sizes) so tests can replace it. detect_screens never
raises: when nothing can be read (not Windows, any error, a timeout) it returns an empty list.
"""

import json
import re
import subprocess
import sys

INCHES_RANGE = (5.0, 120.0)
SCALE_RANGE = (0.5, 4.0)
POWERSHELL_TIMEOUT = 8
_WMI_COMMAND = (
    "Get-CimInstance -Namespace root\\wmi -ClassName WmiMonitorBasicDisplayParams"
    " | Select-Object MaxHorizontalImageSize,MaxVerticalImageSize,InstanceName"
    " | ConvertTo-Json -Compress"
)
# a TV may report its picture shape (16 by 9 cm) instead of its size: never a size
_SHAPE_NOT_SIZE = {(16.0, 9.0), (9.0, 16.0), (16.0, 10.0), (10.0, 16.0)}
_MDT_EFFECTIVE_DPI = 0
_MONITORINFOF_PRIMARY = 1
_EDD_GET_DEVICE_INTERFACE_NAME = 1
_DISPLAY_DEVICE_ACTIVE = 0x1
_MAX_MONITORS_PER_DISPLAY = 16


def _default_run(command, timeout):
    """Run a command and return its standard output as text.

    Raises on a missing program, a timeout or a failing exit code; detect_screens catches that.
    """
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    done = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
        creationflags=flags,
    )
    return done.stdout


def _clamp(value, low, high):
    """Return value limited to the range low..high."""
    return max(low, min(high, value))


def _diagonal_inches(width_cm, height_cm):
    """Return the screen diagonal in inches, or None when it is missing or unbelievable.

    The sizes are the physical width and height in centimetres that the monitor reports.
    """
    try:
        width = float(width_cm)
        height = float(height_cm)
    except (TypeError, ValueError):
        return None
    if width <= 0 or height <= 0 or (width, height) in _SHAPE_NOT_SIZE:
        return None
    inches = round(((width**2 + height**2) ** 0.5) / 2.54, 1)
    if not INCHES_RANGE[0] <= inches <= INCHES_RANGE[1]:
        return None
    return inches


def _parse_wmi_sizes(text):
    """Turn the PowerShell JSON into (width_cm, height_cm, instance_name), one per monitor.

    PowerShell prints a single object for one monitor and a list for several; both are read.
    An entry that is not an object becomes (None, None, None); a missing name is None.
    """
    data = json.loads(text)
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []
    sizes = []
    for entry in data:
        if not isinstance(entry, dict):
            sizes.append((None, None, None))
            continue
        name = entry.get("InstanceName")
        sizes.append((entry.get("MaxHorizontalImageSize"), entry.get("MaxVerticalImageSize"),
                      name if isinstance(name, str) else None))
    return sizes


def _interface_key(device_id):
    r"""Return a monitor's identity from its interface name, or None.

    \\?\DISPLAY#HW#INST#{guid} gives DISPLAY\HW\INST (upper case).
    """
    parts = str(device_id or "").split("#")
    if len(parts) < 4 or not parts[0].upper().endswith("DISPLAY"):
        return None
    hardware, instance = parts[1].strip(), parts[2].strip()
    if not hardware or not instance:
        return None
    return f"DISPLAY\\{hardware}\\{instance}".upper()


def _instance_key(instance_name):
    r"""Return a monitor's identity from its WMI InstanceName, or None.

    DISPLAY\HW\INST_0 gives DISPLAY\HW\INST (upper case, the trailing _N left out).
    """
    parts = str(instance_name or "").strip().split("\\")
    if len(parts) != 3 or parts[0].upper() != "DISPLAY" or not parts[1]:
        return None
    instance = re.sub(r"_\d+$", "", parts[2])
    if not instance:
        return None
    return f"DISPLAY\\{parts[1]}\\{instance}".upper()


def _pair_sizes(monitors, sizes):
    """Return one (width_cm, height_cm) per monitor, matched by identity, never by position.

    Exactly one monitor and exactly one size pair when neither identity is known, or both
    match; otherwise a monitor gets the size whose identity is its own, when exactly one size
    carries that identity and no other monitor shares it. Every other monitor gets (None, None).
    """
    unknown = (None, None)
    keys = [_interface_key(m.get("device_id")) for m in monitors]
    size_keys = [_instance_key(s[2] if len(s) > 2 else None) for s in sizes]
    if len(monitors) == 1 and len(sizes) == 1:
        if keys[0] and size_keys[0] and keys[0] != size_keys[0]:
            return [unknown]
        return [tuple(sizes[0][:2])]
    paired = []
    for key in keys:
        found = [s for s, k in zip(sizes, size_keys) if key and k == key]
        if key and keys.count(key) == 1 and len(found) == 1:
            paired.append(tuple(found[0][:2]))
        else:
            paired.append(unknown)
    return paired


def _read_physical_sizes(run):
    """Ask Windows (through PowerShell and WMI) for each monitor's physical size in cm.

    Returns a list of (width_cm, height_cm, instance_name), or [] when it cannot be read.
    """
    try:
        command = ["powershell", "-NoProfile", "-Command", _WMI_COMMAND]
        text = run(command, POWERSHELL_TIMEOUT)
        if not text or not str(text).strip():
            return []
        return _parse_wmi_sizes(str(text).strip())
    except Exception:
        return []


def _read_monitors():
    """Read every monitor from Windows with ctypes.

    Returns a list of dicts: left, top, width, height (real pixels), scale (float), primary
    (bool) and device_id (the monitor's interface name, or None when it cannot be told).
    Raises on any failure or on another operating system; detect_screens catches that.
    """
    if sys.platform != "win32":
        raise OSError("not Windows")
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass

    class MonitorInfo(ctypes.Structure):
        """MONITORINFOEXW: the monitor's rectangles, flags and display name (szDevice)."""

        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
            ("szDevice", wintypes.WCHAR * 32),
        ]

    handles = []
    callback_type = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(wintypes.RECT),
        wintypes.LPARAM,
    )

    def collect(handle, _hdc, _rect, _data):
        handles.append(handle)
        return True

    callback = callback_type(collect)
    user32.EnumDisplayMonitors.argtypes = [
        wintypes.HDC,
        ctypes.POINTER(wintypes.RECT),
        callback_type,
        wintypes.LPARAM,
    ]
    if not user32.EnumDisplayMonitors(None, None, callback, 0):
        raise OSError("EnumDisplayMonitors failed")

    monitors = []
    for handle in handles:
        info = MonitorInfo()
        info.cbSize = ctypes.sizeof(MonitorInfo)
        user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MonitorInfo)]
        if not user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            continue
        rect = info.rcMonitor
        scale = 1.0
        try:
            dpi_x = ctypes.c_uint()
            dpi_y = ctypes.c_uint()
            result = ctypes.windll.shcore.GetDpiForMonitor(
                handle, _MDT_EFFECTIVE_DPI, ctypes.byref(dpi_x), ctypes.byref(dpi_y)
            )
            if result == 0 and dpi_x.value:
                scale = dpi_x.value / 96.0
        except Exception:
            scale = 1.0
        monitors.append(
            {
                "left": int(rect.left),
                "top": int(rect.top),
                "width": int(rect.right - rect.left),
                "height": int(rect.bottom - rect.top),
                "scale": scale,
                "primary": bool(info.dwFlags & _MONITORINFOF_PRIMARY),
                "device_id": _monitor_interface(user32, info.szDevice),
            }
        )
    return monitors


def _monitor_interface(user32, display_name):
    """Return the interface name of the one active monitor on a display, or None.

    EnumDisplayDevicesW lists the monitors on the display (szDevice); the name is taken only
    when exactly one of them is active, so a mirrored display gives None. Never raises.
    """
    try:
        import ctypes
        from ctypes import wintypes

        class DisplayDevice(ctypes.Structure):
            """DISPLAY_DEVICEW."""

            _fields_ = [
                ("cb", wintypes.DWORD),
                ("DeviceName", wintypes.WCHAR * 32),
                ("DeviceString", wintypes.WCHAR * 128),
                ("StateFlags", wintypes.DWORD),
                ("DeviceID", wintypes.WCHAR * 128),
                ("DeviceKey", wintypes.WCHAR * 128),
            ]

        user32.EnumDisplayDevicesW.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DisplayDevice), wintypes.DWORD]
        user32.EnumDisplayDevicesW.restype = wintypes.BOOL
        active = []
        for number in range(_MAX_MONITORS_PER_DISPLAY):
            device = DisplayDevice()
            device.cb = ctypes.sizeof(DisplayDevice)
            if not user32.EnumDisplayDevicesW(str(display_name), number, ctypes.byref(device),
                                              _EDD_GET_DEVICE_INTERFACE_NAME):
                break
            if device.StateFlags & _DISPLAY_DEVICE_ACTIVE:
                active.append(device.DeviceID)
        return active[0] if len(active) == 1 and active[0] else None
    except Exception:  # boundary: no identity only means no size is paired by it
        return None


def _order(monitors):
    """Put the primary screen first, then the rest from left to right (then top to bottom)."""
    primary = [m for m in monitors if m.get("primary")][:1]
    rest = [m for m in monitors if not any(m is p for p in primary)]
    return primary + sorted(rest, key=lambda m: (m.get("left", 0), m.get("top", 0)))


def detect_screens(run=None):
    """Return the screens of this computer as a list of dicts, or [] when none can be read.

    Each dict is {"label": "Screen 1", "inches": float or None, "width_px": int,
    "height_px": int, "scale": float}. The optional run is a function run(command, timeout)
    returning the command's output text; tests pass one so PowerShell is never started.
    """
    try:
        monitors = [m for m in _order(_read_monitors()) if m["width"] > 0 and m["height"] > 0]
        if not monitors:
            return []
        sizes = _pair_sizes(monitors, _read_physical_sizes(run or _default_run))
        screens = []
        for number, (monitor, (width_cm, height_cm)) in enumerate(zip(monitors, sizes), 1):
            scale = _clamp(round(float(monitor["scale"]), 2), *SCALE_RANGE)
            screens.append(
                {
                    "label": f"Screen {number}",
                    "inches": _diagonal_inches(width_cm, height_cm),
                    "width_px": int(monitor["width"]),
                    "height_px": int(monitor["height"]),
                    "scale": scale,
                }
            )
        return screens
    except Exception:
        return []


def describe(screens):
    """Return one plain English line for the screens, for example "Screen 1: 1920 by 1080, 125%".

    The inches part is left out for a screen whose size is unknown. Screens are joined with
    a semicolon; an empty list gives "No screens found".
    """
    parts = []
    for screen in screens or []:
        text = (
            f"{screen['label']}: {screen['width_px']} by {screen['height_px']}, "
            f"{round(screen['scale'] * 100)}%"
        )
        if screen.get("inches") is not None:
            text += f", {screen['inches']:g} inches"
        parts.append(text)
    return "; ".join(parts) if parts else "No screens found"
