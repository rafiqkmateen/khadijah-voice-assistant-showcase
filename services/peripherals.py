"""Bluetooth batteries (13-OCT-26; CL-357, 2026-12-07: every connected device, read every 30 s).

Reads Windows' device manager directly (cfgmgr32, read-only) a little after the server starts and
then every BATTERY_POLL_SECONDS, and again when the person asks about the batteries or the system
status. Each CONNECTED Bluetooth device that reports a level is handed to /api/health
(services/health.py) as `batteries`, and those at BATTERY_LOW_PERCENT or below also as
`low_batteries`. The page shows every one on the readout (#sysB) and the low ones around her. A
failed read lists nothing, never an old number. A device that reports no level is skipped.
"""

import asyncio
import ctypes
import logging
import re
import uuid
from ctypes import wintypes

from util.logutil import warn_once

log = logging.getLogger("assistant.peripherals")

BATTERY_LOW_PERCENT = 20  # this level or lower is low
START_DELAY_SECONDS = 20  # let the server finish starting before Windows is asked anything
BATTERY_POLL_SECONDS = 30

_ENUMERATORS = ("BTHENUM", "BTHLE", "BTHLEDEVICE", "BTHHFENUM")
_DEVICE_NODE = re.compile(r"^(?:BTHENUM|BTHLE)\\DEV_([0-9A-F]{12})(?![0-9A-F])")
_GROUPS = re.compile(r"\{[^}]*\}")  # a GUID may hold 12 hex digits that are no address
_CR_SUCCESS, _CR_BUFFER_SMALL = 0, 0x1A
_LIST_FLAGS = 0x1 | 0x100  # CM_GETIDLIST_FILTER_ENUMERATOR | CM_GETIDLIST_FILTER_PRESENT

# devices: [{"name", "level"}] from the last read; logged: the list last written to the log
_state = {"read": False, "devices": [], "logged": None}


def _is_level(level):
    return type(level) is int and 0 <= level <= 100  # noqa: E721 (bool is not a level)


def connected_levels(rows):
    """rows of (instance_id, name, level or None, connected or None) -> [{"name", "level"}].

    A device node (BTHENUM or BTHLE, second segment DEV_<address>) is listed only while it is
    connected, under its own name. Its level may sit on any node whose id holds its address once
    every {...} group is removed (a headset's hands-free node, an LE battery-service node). A
    repeated address or name keeps the lowest level. Sorted by name.
    """
    names = {}  # address -> name of a connected device node
    for instance_id, name, _level, connected in rows:
        found = _DEVICE_NODE.match(str(instance_id or "").upper())
        name = str(name or "").strip()
        if found and connected is True and name:
            names.setdefault(found.group(1), name)
    levels = {}
    for instance_id, _name, level, _connected in rows:
        if not _is_level(level):
            continue
        plain = _GROUPS.sub("", str(instance_id or "").upper())
        for address in names:
            if address in plain:
                levels[address] = min(level, levels.get(address, 100))
    best = {}
    for address, level in levels.items():
        best[names[address]] = min(level, best.get(names[address], 100))
    return [{"name": n, "level": best[n]} for n in sorted(best, key=lambda n: (n.casefold(), n))]


class _Key(ctypes.Structure):
    _fields_ = [("fmtid", ctypes.c_byte * 16), ("pid", wintypes.ULONG)]


def _key(guid, pid):
    return _Key((ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(guid).bytes_le), pid)


_BATTERY = ("104EA319-6EE2-4701-BD47-8DDBF425BBE5", 2)
_CONNECTED = ("83DA6326-97A6-4088-9453-A1923F573B29", 15)  # DEVPKEY_Device_IsConnected
_FRIENDLY_NAME = ("A45C254E-DF1C-4EFD-8020-67D146A850E0", 14)
_DESCRIPTION = ("A45C254E-DF1C-4EFD-8020-67D146A850E0", 2)


def _ids(cfg, enumerator):
    size = wintypes.ULONG()
    rc = cfg.CM_Get_Device_ID_List_SizeW(ctypes.byref(size), enumerator, _LIST_FLAGS)
    if rc != _CR_SUCCESS:  # a kind with no device here gives success and an empty list
        raise OSError(f"CM_Get_Device_ID_List_SizeW({enumerator}) returned {rc:#x}")
    buf = ctypes.create_unicode_buffer(max(size.value, 1))
    rc = cfg.CM_Get_Device_ID_ListW(enumerator, buf, size, _LIST_FLAGS)
    if rc != _CR_SUCCESS:
        raise OSError(f"CM_Get_Device_ID_ListW({enumerator}) returned {rc:#x}")
    return [s for s in buf[: size.value].split("\0") if s]


def _prop(cfg, node, key):
    """The property's bytes, or None when the node does not carry it."""
    kind, size = wintypes.ULONG(), wintypes.ULONG(512)
    for _ in range(2):
        buf = (ctypes.c_ubyte * size.value)()
        rc = cfg.CM_Get_DevNode_PropertyW(
            node, ctypes.byref(key), ctypes.byref(kind), buf, ctypes.byref(size), 0
        )
        if rc == _CR_SUCCESS:
            return bytes(buf[: size.value])
        if rc != _CR_BUFFER_SMALL:
            return None
    return None


def _text(data):
    return data.decode("utf-16-le", "replace").split("\0")[0].strip() if data else ""


def _read_windows():
    """Ask Windows, read-only, for every present Bluetooth node; the connected devices' levels.

    A failed Windows call raises OSError."""
    if not hasattr(ctypes, "WinDLL"):
        raise OSError("no cfgmgr32 off Windows")
    cfg = ctypes.WinDLL("cfgmgr32")
    keys = {name: _key(*k) for name, k in (
        ("battery", _BATTERY), ("connected", _CONNECTED),
        ("name", _FRIENDLY_NAME), ("description", _DESCRIPTION),
    )}
    rows = []
    for enumerator in _ENUMERATORS:
        for instance_id in _ids(cfg, enumerator):
            node = wintypes.DWORD()
            if cfg.CM_Locate_DevNodeW(ctypes.byref(node), instance_id, 0) != _CR_SUCCESS:
                continue  # gone between the list and the look
            battery = _prop(cfg, node, keys["battery"])
            connected = _prop(cfg, node, keys["connected"])
            name = _text(_prop(cfg, node, keys["name"])) or _text(
                _prop(cfg, node, keys["description"])
            )
            level = int.from_bytes(battery, "little") if battery else None
            rows.append((instance_id, name, level, (connected[0] != 0) if connected else None))
    return connected_levels(rows)


async def battery_check():
    """Read a little after start-up, then every BATTERY_POLL_SECONDS until cancelled.

    A failed read never ends it."""
    await asyncio.sleep(START_DELAY_SECONDS)
    while True:
        await _read_once()
        await asyncio.sleep(BATTERY_POLL_SECONDS)


async def _read_once():
    """Read the levels. Never raises: a failed read lists nothing and counts as not read."""
    state = _state
    try:
        devices = await asyncio.to_thread(_read_windows)
    except Exception as e:  # boundary: any fault is a failed read, never the loop's end
        warn_once(log, "Bluetooth battery read", e)
        state["read"], state["devices"], state["logged"] = False, [], None
        return
    state["devices"], state["read"] = list(devices), True
    text = ", ".join(f"{d['name']} {d['level']}%" for d in devices) or "none with a level"
    if text != state.get("logged"):
        state["logged"] = text
        log.info("Bluetooth batteries: %s", text)


async def read_now():
    """Read the levels again, for a spoken question about them."""
    await _read_once()


def batteries_read():
    """True only when the latest read finished; a failed or pending one is never 'none low'."""
    return bool(_state.get("read"))


def connected_batteries():
    """Every connected device with a level from the last read: [{"name", "level"}], by name."""
    return list(_state["devices"]) if _state.get("read") else []


def low_batteries():
    """The devices at or below BATTERY_LOW_PERCENT, lowest first: [{"name", "level"}]."""
    low = (d for d in connected_batteries() if d["level"] <= BATTERY_LOW_PERCENT)
    return sorted(low, key=lambda d: d["level"])
