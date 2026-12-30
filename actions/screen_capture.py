"""
Screen Capture
Takes a screenshot of the monitors he approved and describes them via Claude Vision.
Which monitors is never decided here: chat.py asks him first and passes his answer in as `which`.
"""

import asyncio
import base64
import ctypes
import io
from ctypes import wintypes

from PIL import ImageGrab

from llm import MODELS
from llm.text import response_text

MAX_EDGE = 1568  # px on the long edge; the API shrinks anything larger anyway, so nothing readable is lost
JPEG_QUALITY = 80
SCREEN_KEY_ALL = "all"  # the choice for every monitor; any other choice is one monitor's key ("1", "2", ...)

# The names Windows gives a monitor it knows nothing about; they say nothing, so such a monitor is called "Monitor N".
_GENERIC_NAMES = {"", "generic pnp monitor", "generic non-pnp monitor", "generic monitor", "default monitor", "pnp monitor", "default"}
# Output technologies Windows reports for a panel built into the machine: internal, LVDS, embedded DisplayPort, embedded UDI.
_INTERNAL_TECHNOLOGIES = {0x80000000, 6, 11, 13}
_QDC_ONLY_ACTIVE_PATHS = 2


class _Luid(ctypes.Structure):
    _fields_ = [("low", ctypes.c_uint32), ("high", ctypes.c_int32)]


class _PathSource(ctypes.Structure):
    _fields_ = [("adapter", _Luid), ("id", ctypes.c_uint32), ("mode", ctypes.c_uint32), ("status", ctypes.c_uint32)]


class _PathTarget(ctypes.Structure):
    _fields_ = [
        ("adapter", _Luid),
        ("id", ctypes.c_uint32),
        ("mode", ctypes.c_uint32),
        ("technology", ctypes.c_uint32),
        ("rotation", ctypes.c_uint32),
        ("scaling", ctypes.c_uint32),
        ("rate_numerator", ctypes.c_uint32),
        ("rate_denominator", ctypes.c_uint32),
        ("scan_order", ctypes.c_uint32),
        ("available", ctypes.c_int32),
        ("status", ctypes.c_uint32),
    ]


class _Path(ctypes.Structure):
    _fields_ = [("source", _PathSource), ("target", _PathTarget), ("flags", ctypes.c_uint32)]


class _Mode(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_uint32), ("id", ctypes.c_uint32), ("adapter", _Luid), ("data", ctypes.c_ubyte * 48)]


class _Header(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_uint32), ("size", ctypes.c_uint32), ("adapter", _Luid), ("id", ctypes.c_uint32)]


class _SourceName(ctypes.Structure):
    _fields_ = [("header", _Header), ("device", ctypes.c_wchar * 32)]


class _TargetName(ctypes.Structure):
    _fields_ = [
        ("header", _Header),
        ("flags", ctypes.c_uint32),
        ("technology", ctypes.c_uint32),
        ("edid_maker", ctypes.c_uint16),
        ("edid_product", ctypes.c_uint16),
        ("connector", ctypes.c_uint32),
        ("friendly", ctypes.c_wchar * 64),
        ("path", ctypes.c_wchar * 128),
    ]


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint32),
        ("monitor", wintypes.RECT),
        ("work", wintypes.RECT),
        ("flags", ctypes.c_uint32),
        ("device", ctypes.c_wchar * 32),
    ]


def _clean_name(raw) -> str:
    """A monitor name as Windows reports it, plain and short; empty when it says nothing (Windows' stand-in names)."""
    text = "".join(c for c in str(raw) if c.isprintable() and ord(c) < 127)
    text = " ".join(text.split())[:40]
    return "" if text.lower() in _GENERIC_NAMES else text


def _monitor_rects() -> list[tuple[tuple[int, int, int, int], str]]:
    """Return ((left, top, right, bottom), Windows' device name) for every connected monitor, in virtual-desktop pixels."""
    user32 = ctypes.WinDLL("user32")  # its own handle: the argument types set here are not shared with other modules
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MonitorInfo)]
    # Per-monitor DPI awareness on this thread, so the rectangles match the pixels the grab returns.
    try:
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        previous = user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        previous = None

    found: list[tuple[tuple[int, int, int, int], str]] = []
    callback_type = ctypes.WINFUNCTYPE(
        ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM
    )

    def _collect(monitor, _dc, rect, _data):
        r = rect.contents
        info = _MonitorInfo()
        info.size = ctypes.sizeof(info)
        device = info.device.upper() if user32.GetMonitorInfoW(monitor, ctypes.byref(info)) else ""
        found.append(((r.left, r.top, r.right, r.bottom), device))
        return 1

    try:
        user32.EnumDisplayMonitors(None, None, callback_type(_collect), 0)
    finally:
        if previous:
            user32.SetThreadDpiAwarenessContext(previous)
    return found


def _display_names() -> dict[str, tuple[str, bool]]:
    """{Windows' device name: (the monitor's name, True when it is a panel built into the machine)}, from the display
    configuration Windows keeps. Empty when Windows will not say."""
    user32 = ctypes.WinDLL("user32")
    for _attempt in range(3):  # the display setup can change between asking for the sizes and the data: ask again
        path_count, mode_count = ctypes.c_uint32(), ctypes.c_uint32()
        if user32.GetDisplayConfigBufferSizes(_QDC_ONLY_ACTIVE_PATHS, ctypes.byref(path_count), ctypes.byref(mode_count)) != 0:
            return {}
        paths, modes = (_Path * path_count.value)(), (_Mode * mode_count.value)()
        result = user32.QueryDisplayConfig(_QDC_ONLY_ACTIVE_PATHS, ctypes.byref(path_count), paths, ctypes.byref(mode_count), modes, None)
        if result == 0:
            break
        if result != 122:  # ERROR_INSUFFICIENT_BUFFER is the only error worth asking again for
            return {}
    else:
        return {}
    names: dict[str, tuple[str, bool]] = {}
    for path in paths[: path_count.value]:
        source = _SourceName()
        source.header.kind, source.header.size = 1, ctypes.sizeof(source)
        source.header.adapter, source.header.id = path.source.adapter, path.source.id
        target = _TargetName()
        target.header.kind, target.header.size = 2, ctypes.sizeof(target)
        target.header.adapter, target.header.id = path.target.adapter, path.target.id
        if user32.DisplayConfigGetDeviceInfo(ctypes.byref(source)) != 0 or user32.DisplayConfigGetDeviceInfo(ctypes.byref(target)) != 0:
            continue
        names[source.device.upper()] = (_clean_name(target.friendly), target.technology in _INTERNAL_TECHNOLOGIES)
    return names


def _monitors() -> list[dict]:
    """Every monitor, left to right, as dicts: key ("1", "2", ...), label (names it in the description request), spoken
    (names it in the question), internal (a panel built into the machine), numbered (its name carries a number the person
    can say), number, and rect. The one built-in panel is the "Laptop screen"; any other is called what Windows calls it,
    or "Monitor N" when Windows gives no name. A single monitor has no name. Empty when they cannot be listed."""
    try:
        found = sorted(_monitor_rects(), key=lambda m: (m[0][0], m[0][1]))
    except Exception:
        return []
    if len(found) == 1:
        return [{"key": "1", "label": "", "spoken": "your screen", "internal": False, "numbered": False, "number": 1, "rect": found[0][0]}]
    try:
        known = _display_names()
    except Exception:
        known = {}
    monitors = []
    for position, (rect, device) in enumerate(found, start=1):
        name, internal = known.get(device, ("", False))
        label = "Laptop screen" if internal else name or f"Monitor {position}"
        monitors.append(
            {"key": str(position), "label": label, "internal": internal, "numbered": not (internal or name), "number": position, "rect": rect}
        )
    labels = [m["label"] for m in monitors]
    for monitor, label in zip(monitors, labels):  # two monitors with the same name get 1, 2 after it, left to right
        if labels.count(label) > 1:
            monitor["number"] = labels[: monitors.index(monitor) + 1].count(label)
            monitor["numbered"] = True
            monitor["label"] = f"{label} {monitor['number']}"
    if len({m["label"] for m in monitors}) < len(monitors):  # still not told apart: call the others by number
        for position, monitor in enumerate(monitors, start=1):
            if not monitor["internal"]:
                monitor["label"], monitor["number"], monitor["numbered"] = f"Monitor {position}", position, True
    for monitor in monitors:
        monitor["spoken"] = monitor["label"].lower() if monitor["internal"] else monitor["label"]
        if not monitor["label"].startswith("Monitor "):
            monitor["spoken"] = "the " + monitor["spoken"]
    return monitors


def screens() -> list[dict]:
    """The monitors the person can be asked about, left to right (see _monitors). Empty when they cannot be listed."""
    return _monitors()


def signature(monitors: list) -> tuple:
    """What identifies this set of monitors: their names and places. Changes when one is plugged in, removed or moved."""
    return tuple((m["label"], m["rect"]) for m in monitors)


def valid_choice(which) -> bool:
    """True when `which` is a choice that can be captured now: "all", or the key of a monitor that is connected."""
    return which == SCREEN_KEY_ALL or which in {m["key"] for m in _monitors()}


def capture_screens(which: str) -> list[tuple[str, bytes]]:
    """Capture the approved monitors ("all", or one monitor's key), each scaled so its long edge is at most MAX_EDGE.
    Returns (name, JPEG bytes) per monitor."""
    monitors = _monitors()
    if which != SCREEN_KEY_ALL and which not in {m["key"] for m in monitors}:
        raise ValueError(f"no screen approved: {which!r}")
    if not monitors:  # could not list them: the main monitor only
        chosen = [("", None)]
    else:
        chosen = [(m["label"], m["rect"]) for m in monitors if which == SCREEN_KEY_ALL or m["key"] == which]

    shots = []
    for name, rect in chosen:
        img = ImageGrab.grab() if rect is None else ImageGrab.grab(bbox=rect, all_screens=True)
        img = img.convert("RGB")
        img.thumbnail((MAX_EDGE, MAX_EDGE))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=JPEG_QUALITY)
        shots.append((name, buf.getvalue()))
    return shots


async def describe_screen(anthropic_client, model=None, which="all") -> str:
    """Capture the approved monitors and describe them using Claude Vision. The grab and encode run in a worker thread."""
    shots = await asyncio.to_thread(capture_screens, which)

    content = []
    for number, (name, jpeg_bytes) in enumerate(shots, start=1):
        if len(shots) > 1:
            content.append({"type": "text", "text": f"{name or f'Monitor {number}'}:"})
        content.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": base64.b64encode(jpeg_bytes).decode("utf-8"),
                },
            }
        )

    if len(shots) > 1:
        instruction = (
            f"These are screenshots of {len(shots)} monitors, each labeled. Briefly describe in English what is shown on "
            "each monitor. Maximum 3-4 sentences in total. Name the most important open programs and content, and say "
            "which monitor each is on. Use imperial units for any measurements (convert metric figures)."
        )
    else:
        instruction = (
            "Briefly describe in English what is shown on this screen. Maximum 2-3 sentences. Name the most important "
            "open programs and content. Use imperial units for any measurements (convert metric figures)."
        )
    content.append({"type": "text", "text": instruction})

    described = await anthropic_client.messages.create(
        model=model or MODELS["haiku"],
        max_tokens=400,
        messages=[{"role": "user", "content": content}],
    )
    return response_text(described)
