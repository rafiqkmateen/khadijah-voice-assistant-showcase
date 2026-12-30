"""Adobe Premiere Pro, for now only opened (R-INS-17, the owner's word of 2026-11-25: "open only").

open_sync() finds Premiere Pro where Adobe installs it on Windows and starts it, unless it is
already running. Nothing in Premiere Pro is read, changed or closed. Like DaVinci Resolve Studio
(services/resolve.py), it is started through `cmd /c start`, so it is not this server's child and
the off switch never closes it with unsaved work.
"""

import asyncio
import glob
import logging
import os
import subprocess

from util.logutil import warn_once

log = logging.getLogger("assistant.premiere")

EXE_NAME = "Adobe Premiere Pro.exe"
NOTE_NO_EXE = "Adobe Premiere Pro is not installed on this computer, so nothing was opened."
NOTE_NO_START = "Adobe Premiere Pro would not start."


def _program_folders():
    """List the Program Files folders Windows names (64-bit first), each once."""
    seen = []
    for key in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        folder = os.environ.get(key, "")
        if folder and folder not in seen:
            seen.append(folder)
    return seen or [r"C:\Program Files"]


def find_exe():
    """Find the newest Adobe Premiere Pro.exe under Adobe's folders, or "" when there is none."""
    found = []
    for base in _program_folders():
        pattern = os.path.join(base, "Adobe", "Adobe Premiere Pro*", EXE_NAME)
        found += [p for p in glob.glob(pattern) if os.path.isfile(p)]
    return sorted(found)[-1] if found else ""


def _running():
    """Report whether Premiere Pro is a running process."""
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {EXE_NAME}", "/NH"],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except (OSError, subprocess.SubprocessError) as e:
        warn_once(log, "premiere process check", e)
        return False
    return EXE_NAME.lower() in out.lower()


def not_there():
    """Say why there is nothing to open (NOTE_NO_EXE), or "" when it is installed or running."""
    return "" if find_exe() or _running() else NOTE_NO_EXE


def open_sync():
    """Start Premiere Pro when it is not already running; never a second copy."""
    if _running():
        return {"ok": True, "launched": False, "note": "Adobe Premiere Pro is already open."}
    exe = find_exe()
    if not exe:
        return {"ok": False, "launched": False, "note": NOTE_NO_EXE}
    try:
        subprocess.Popen(
            ["cmd", "/c", "start", "", exe],
            cwd=os.path.dirname(exe),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as e:
        warn_once(log, "premiere launch", e)
        return {"ok": False, "launched": False, "note": NOTE_NO_START}
    return {"ok": True, "launched": True, "note": "Adobe Premiere Pro is opening."}


async def open_app():
    """Run open_sync() off the server's loop."""
    return await asyncio.to_thread(open_sync)
