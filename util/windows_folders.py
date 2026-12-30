"""Where Windows keeps this person's Desktop and Start menu programs, a moved folder included.

Used by the DRS Companion opener and by Setup's Companion step. It imports no other project file,
so the settings helpers can load it by its path.
"""

import os

_FOLDER_IDS = {  # FOLDERID_Desktop and FOLDERID_Programs
    "Desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
    "Programs": "{A77F5D77-2E2B-44C3-A6A2-ABA601054A51}",
}


def windows_folder(name):
    """Return the folder Windows reports for name ("Desktop" or "Programs"), or None."""
    if os.name != "nt" or name not in _FOLDER_IDS:
        return None
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD),
                    ("d4", ctypes.c_ubyte * 8)]

    guid = GUID()
    ctypes.oledll.ole32.CLSIDFromString(_FOLDER_IDS[name], ctypes.byref(guid))
    out = ctypes.c_wchar_p()
    ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(out))
    try:
        return out.value or None
    finally:
        ctypes.windll.ole32.CoTaskMemFree(out)


def desktop_dir(known_folder=None):
    r"""Return the Desktop Windows reports, else ~\Desktop."""
    return _reported("Desktop", known_folder) or os.path.join(os.path.expanduser("~"), "Desktop")


def programs_dir(known_folder=None):
    """Return the Start menu's Programs folder Windows reports, else its usual place."""
    return _reported("Programs", known_folder) or os.path.join(
        os.environ.get("APPDATA", os.path.expanduser("~")), "Microsoft", "Windows",
        "Start Menu", "Programs")


def _reported(name, known_folder):
    try:
        return (known_folder or windows_folder)(name) or None
    except OSError:
        return None
