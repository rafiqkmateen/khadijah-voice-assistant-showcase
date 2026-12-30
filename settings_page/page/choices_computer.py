"""What this computer tells the page: Windows' own settings and the screens it reports.

found_screens and found_about ask Windows; catalog_screens names the screens against the saved
ones; sent_screens checks the person's corrections and screens_now works out what to save. A
stand-in for the screen reader goes on first_run.screen_detect (looked up when called) or on
found_screens in this file, which every use of it here reads.
"""

import os

import first_run
import personal_path

from .choices_catalog import SCREEN_KEYS, SCREENS_MAX


def _one_screen(entry):
    """Check one sent screen; a size Windows did not give (inches null) is left out."""
    if isinstance(entry, dict) and entry.get("inches") is None:
        screen = first_run.screen_entry(dict(entry, inches=first_run.SCREEN_INCHES[0]))
        screen.pop("inches")
        return screen
    return first_run.screen_entry(entry)


def sent_screens(raw, problems):
    """Return the person's screen corrections, checked as the typed question checks them."""
    if raw is None or raw == []:
        return []
    if not isinstance(raw, list) or len(raw) > SCREENS_MAX:
        problems.append(f"The screens must be a list of {SCREENS_MAX} screens at most.")
        return []
    out = []
    for entry in raw:
        try:
            out.append(_one_screen(entry))
        except first_run.BadAnswer as problem:
            problems.append(f"Screens: {problem}")
    names = [first_run.screen_key(s["label"]) for s in out]
    if len(names) != len(set(names)):
        problems.append("Screens: two screens have the same name. Give each its own.")
    return out


def _windows_value(name):
    """Return one of the person's regional settings from the registry (OSError when none)."""
    import winreg

    sub = r"Control Panel\International"
    if name == "Languages":
        sub += r"\User Profile"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, sub) as key:
        return winreg.QueryValueEx(key, name)[0]


def _windows_full_name():
    """Return the full name of the signed-in Windows account ("" when it has none)."""
    import ctypes
    from ctypes import wintypes

    size = wintypes.ULONG(0)
    secur32 = ctypes.WinDLL("secur32")
    secur32.GetUserNameExW(3, None, ctypes.byref(size))  # 3: the display name
    if size.value:
        buf = ctypes.create_unicode_buffer(size.value)
        if secur32.GetUserNameExW(3, buf, ctypes.byref(size)):
            return buf.value

    class Info(ctypes.Structure):  # USER_INFO_10: a local account's own full name
        _fields_ = [(n, wintypes.LPWSTR) for n in ("name", "comment", "note", "full_name")]

    netapi = ctypes.WinDLL("netapi32")
    info = ctypes.POINTER(Info)()
    if netapi.NetUserGetInfo(None, os.environ.get("USERNAME", ""), 10, ctypes.byref(info)):
        return ""
    try:
        return info.contents.full_name or ""
    finally:
        netapi.NetApiBufferFree(info)


def _windows_language(tag):
    """Return a language tag's English name ("en-US" gives "English")."""
    import ctypes

    buf = ctypes.create_unicode_buffer(80)
    got = ctypes.WinDLL("kernel32").GetLocaleInfoEx(tag, 0x1001, buf, 80)
    return buf.value if got else ""


def found_about(full_name=_windows_full_name, read=_windows_value, language=_windows_language):
    """Return what Windows already knows about the person: you, units, clock, langs.

    Each is left out when Windows does not say or cannot be asked. The page shows them to be
    confirmed; nothing is saved until the person finishes (R-INS-44).
    """

    def ask(fn, *args):
        try:
            return fn(*args)
        except Exception:  # boundary: a Windows call that fails leaves the box to the person
            return None

    found = {}
    words = str(ask(full_name) or "").split()
    if words:
        found["you"] = words[0].strip(",")[:40]
    units = {"0": "metric", "1": "imperial"}.get(str(ask(read, "iMeasure")))
    if units:
        found["units"] = units
    pattern = str(ask(read, "sShortTime") or "")
    if "h" in pattern.lower():
        found["clock"] = "24-hour" if "H" in pattern else "12-hour"
    names = [ask(language, tag) for tag in ask(read, "Languages") or []]
    names = list(dict.fromkeys(n for n in names if n))
    if names:
        found["langs"] = ", ".join(names)[:80]
    return found


def found_screens():
    """Return the screens this computer reports, in the catalog's shape ([] when none).

    first_run.screen_detect is looked up when called, so a stand-in put there is the one used.
    """
    finder = first_run.screen_detect
    if finder is None:
        return []
    try:
        found = finder.detect_screens()
    except Exception:  # boundary: a screen reader that fails leaves the screens to the person
        return []
    return [{k: s.get(k) for k in SCREEN_KEYS} for s in found or [] if isinstance(s, dict)]


def catalog_screens(folder, found=None):
    """Return the found screens as the page offers them: named against the saved screens.

    Each found screen is matched to a saved one as first_run's naming does with Enter for
    every name (the saved name, and the saved size when Windows gave none), so the page
    sending them back unchanged keeps what was saved. `found` defaults to found_screens().
    """
    found = found_screens() if found is None else [dict(s) for s in found]
    if not found:
        return []
    try:
        saved = first_run.load_json(personal_path.settings_path(folder),
                                {}).get("screens")
    except (OSError, ValueError, AttributeError):
        saved = None
    saved = [e for e in saved or [] if isinstance(e, dict)]
    named = first_run.name_found_screens(found, saved, lambda prompt="": "", lambda *a: None)
    return [{k: s.get(k) for k in SCREEN_KEYS} for s in named[:len(found)]]


def screens_now(sent, saved):
    """Return the screens to save, or None to leave the saved ones as they are.

    The person's corrections win for the screens they name; else the found screens are named
    against the saved ones as the typed question does, with Enter for every name. Saved
    screens not plugged in now are always kept.
    """
    saved = [e for e in saved or [] if isinstance(e, dict)]
    if sent:
        unused = list(saved)
        for screen in sent:  # the saved screen each correction is (same pixels) gives way
            same = first_run.match_saved_screen(screen, unused)
            if same:
                unused.remove(same)
        named = {first_run.screen_key(s["label"]) for s in sent}
        return [dict(s) for s in sent] + [e for e in unused
                                          if first_run.screen_key(e.get("label")) not in named]
    found = found_screens()
    if not found:
        return None
    return first_run.name_found_screens(found, saved, lambda prompt="": "", lambda *a: None)
