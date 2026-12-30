"""Windows calls only: start a program on a named desktop, and read whose windows a desktop holds.

Also: whether this program runs as administrator, on which such a start depends; and whether a
program's window is the one in front, or bringing it there.

A Windows desktop here is a separate surface for windows, not the wallpaper and icons. One that is
never switched to is never on screen, so nothing on it can be seen or take the keyboard.
"""

import ctypes
import subprocess
import threading
from ctypes import wintypes
from typing import NamedTuple

HIS_DESKTOP = "Default"  # Windows' own name for the desktop the person works on
NOT_OURS = {"default", "winlogon", "screensaver"}  # Windows' own desktops; names ignore case
FULL_ACCESS = 0x10000000  # GENERIC_ALL: programs must be able to make windows on it
READ_AND_LIST = 0x0001 | 0x0040  # DESKTOP_READOBJECTS and DESKTOP_ENUMERATE
NO_MONITOR_IS_NONE = 0  # MONITOR_DEFAULTTONULL: do not offer the nearest monitor instead
FILE_NOT_FOUND = 2  # Windows' error for a desktop that does not exist
WINDOW_GONE = 1400  # Windows' error for a window that has closed
SHOW_AGAIN = 9  # SW_RESTORE: a minimised window goes back to its place


class StartupInfo(ctypes.Structure):
    """STARTUPINFOW: how a new program starts; only its size and its desktop are filled in."""

    _fields_ = [
        ("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR),
        ("lpTitle", wintypes.LPWSTR), ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
        ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD),
        ("dwXCountChars", wintypes.DWORD), ("dwYCountChars", wintypes.DWORD),
        ("dwFillAttribute", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
        ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD),
        ("lpReserved2", wintypes.LPVOID), ("hStdInput", wintypes.HANDLE),
        ("hStdOutput", wintypes.HANDLE), ("hStdError", wintypes.HANDLE),
    ]


class ProcessInformation(ctypes.Structure):
    """PROCESS_INFORMATION: what Windows says about the program it started."""

    _fields_ = [
        ("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
        ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD),
    ]


class LastInputInfo(ctypes.Structure):
    """LASTINPUTINFO: Windows' tick counter when a key or the mouse was last used."""

    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class Window(NamedTuple):
    """One visible top-level window: its process, and whether any of it is on a monitor."""

    pid: int
    on_a_monitor: bool


# Own library objects, so the types set here are not shared with other files. Every call has its
# types: without them Python would cut a 64-bit handle to 32 bits.
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_shell32 = ctypes.WinDLL("shell32")
_EachWindow = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

_user32.CreateDesktopW.restype = wintypes.HANDLE
_user32.CreateDesktopW.argtypes = [
    wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
    wintypes.LPVOID]
_user32.OpenDesktopW.restype = wintypes.HANDLE
_user32.OpenDesktopW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_user32.CloseDesktop.restype = wintypes.BOOL
_user32.CloseDesktop.argtypes = [wintypes.HANDLE]
_user32.EnumDesktopWindows.restype = wintypes.BOOL
_user32.EnumDesktopWindows.argtypes = [wintypes.HANDLE, _EachWindow, wintypes.LPARAM]
_user32.GetWindowThreadProcessId.restype = wintypes.DWORD
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user32.IsWindowVisible.restype = wintypes.BOOL
_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.MonitorFromWindow.restype = wintypes.HANDLE
_user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.GetForegroundWindow.argtypes = []
_user32.GetLastInputInfo.restype = wintypes.BOOL
_user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LastInputInfo)]
_user32.IsIconic.restype = wintypes.BOOL
_user32.IsIconic.argtypes = [wintypes.HWND]
_user32.ShowWindow.restype = wintypes.BOOL
_user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.SetForegroundWindow.restype = wintypes.BOOL
_user32.SetForegroundWindow.argtypes = [wintypes.HWND]
_kernel32.GetTickCount.restype = wintypes.DWORD
_kernel32.GetTickCount.argtypes = []
_kernel32.CreateProcessW.restype = wintypes.BOOL
_kernel32.CreateProcessW.argtypes = [
    wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.LPVOID, wintypes.LPVOID, wintypes.BOOL,
    wintypes.DWORD, wintypes.LPVOID, wintypes.LPCWSTR, ctypes.POINTER(StartupInfo),
    ctypes.POINTER(ProcessInformation)]
_kernel32.CloseHandle.restype = wintypes.BOOL
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_shell32.IsUserAnAdmin.restype = wintypes.BOOL
_shell32.IsUserAnAdmin.argtypes = []

# The desktops this program has made, by lower-case name. A desktop goes away when its last handle
# closes, and a new program needs a moment to attach to it, so these stay open for our lifetime.
_kept = {}
_kept_lock = threading.Lock()  # starts can come from several threads at once


def _ask(call, *args):
    """Return the call's answer. A 0 can mean "no" or "could not read": the second raises."""
    ctypes.set_last_error(0)  # a call that works may leave an old error number behind
    answer = call(*args)
    error = 0 if answer else ctypes.get_last_error()
    if error:
        raise ctypes.WinError(error)
    return answer


def is_administrator():
    """Return True when this program runs with administrator rights."""
    return bool(_shell32.IsUserAnAdmin())


def _keep_desktop(name):
    """Make the desktop, or open it when it is there, and hold it open."""
    with _kept_lock:
        if name.lower() not in _kept:
            # No security settings, so no program started later can inherit the handle.
            handle = _user32.CreateDesktopW(name, None, None, 0, FULL_ACCESS, None)
            if not handle:
                raise ctypes.WinError(ctypes.get_last_error())
            _kept[name.lower()] = handle


def start(name, command):
    """Start `command` (a list, the program's full path first) on desktop `name`, detached.

    Returns the process id. ValueError for a name that is empty, holds a backslash or a zero
    character (Windows would stop reading there), or is one of Windows' own desktops; OSError,
    with Windows' error number, when the desktop or the program cannot be started. It never tries
    another desktop instead.

    The caller must live until the program has attached to the desktop, which is a moment after
    this returns. For the debug Chrome, chrome_debug.wait_for_port() covers that.
    """
    if not name or "\\" in name or "\0" in name or name.lower() in NOT_OURS:
        raise ValueError(f"not a name for a hidden desktop: {name!r}")
    _keep_desktop(name)
    startup = StartupInfo(cb=ctypes.sizeof(StartupInfo), lpDesktop="WinSta0\\" + name)
    started = ProcessInformation()
    # Windows may write into the command line, so it gets a buffer of its own.
    line = ctypes.create_unicode_buffer(subprocess.list2cmdline(command))
    if not _kernel32.CreateProcessW(
            command[0], line, None, None, False,
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
            None, None, ctypes.byref(startup), ctypes.byref(started)):
        raise ctypes.WinError(ctypes.get_last_error())
    _kernel32.CloseHandle(started.hThread)
    _kernel32.CloseHandle(started.hProcess)
    return started.dwProcessId


def _read_window(handle, pids):
    """Return the Window, or None when it is another program's, invisible or already closed."""
    owner = wintypes.DWORD()
    try:
        _ask(_user32.GetWindowThreadProcessId, handle, ctypes.byref(owner))
        if owner.value not in pids or not _ask(_user32.IsWindowVisible, handle):
            return None
        # Windows is asked, not the window's position: a minimised window has a stand-in position,
        # and this answers for the place it goes back to.
        monitor = _ask(_user32.MonitorFromWindow, handle, NO_MONITOR_IS_NONE)
    except OSError as error:
        if error.winerror == WINDOW_GONE:
            return None
        raise
    return Window(owner.value, bool(monitor))


def windows(pids, name=HIS_DESKTOP):
    """Return a Window for each visible top-level window of processes `pids` on desktop `name`.

    A desktop that does not exist has none. OSError when Windows cannot be read; the person's own
    desktop always exists, so there a missing one is an error too.
    """
    return [window for _, window in _with_handles(pids, name)]


def _with_handles(pids, name):
    """Return windows()'s answer as (Windows' handle, Window) pairs, the one on top first."""
    ctypes.set_last_error(0)
    # By name, never "the current one": that would be the desktop of whoever calls this.
    desktop = _user32.OpenDesktopW(name, 0, False, READ_AND_LIST)
    if not desktop:
        error = ctypes.get_last_error()
        if error == FILE_NOT_FOUND and name.lower() != HIS_DESKTOP.lower():
            return []
        raise ctypes.WinError(error)
    try:
        handles = []

        @_EachWindow
        def collect(handle, _):
            handles.append(handle)
            return True

        _ask(_user32.EnumDesktopWindows, desktop, collect, 0)  # 0 and no error: an empty desktop
        # Read while the desktop is open: once it is closed every window looks invisible.
        found = [(handle, _read_window(handle, pids)) for handle in handles]
    finally:
        _user32.CloseDesktop(desktop)
    return [(handle, window) for handle, window in found if window]


def in_front(pids, within):
    """Return True when the window in front is one of processes `pids`, and somebody is there.

    That is: a key or the mouse was used less than `within` seconds ago. Without processes
    Windows is not asked. OSError when it does not say when that last was.
    """
    handle = _user32.GetForegroundWindow() if pids else None
    if not handle:  # none is an answer too: the screen is locked, or the front is changing
        return False
    owner = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
    if owner.value not in pids:
        return False
    last = LastInputInfo(cbSize=ctypes.sizeof(LastInputInfo))
    if not _user32.GetLastInputInfo(ctypes.byref(last)):
        raise ctypes.WinError(ctypes.get_last_error())
    # Milliseconds in 32 bits: the counter starts again every 49.7 days, and so does this.
    unused = (_kernel32.GetTickCount() - last.dwTime) & 0xFFFFFFFF
    return unused < within * 1000


def bring_to_front(pids):
    """Bring the top window that processes `pids` have on the person's desktop to the front.

    A minimised one is opened again. Windows may refuse it to a program he is not using at that
    moment; nothing is said then. OSError when Windows cannot be read.
    """
    for handle, window in _with_handles(pids, HIS_DESKTOP):
        if window.on_a_monitor:
            if _user32.IsIconic(handle):
                _user32.ShowWindow(handle, SHOW_AGAIN)
            _user32.SetForegroundWindow(handle)
            return
