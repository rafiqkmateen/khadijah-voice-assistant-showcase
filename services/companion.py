"""Open DRS Companion, its own app for editing drone footage in DaVinci Resolve Studio.

The assistant only starts Companion's shortcut; Companion then runs on its own. The Desktop
shortcut is looked for on the Desktop Windows reports (a Desktop moved to OneDrive included),
then Companion's Start menu shortcut. It is started through `cmd /c start`, so it is not this
server's child: the master off switch ends this server's children and must never close
Companion. Where Windows keeps those two folders is asked in util/windows_folders.py, which
Setup's own Companion step asks too.
"""

import asyncio
import logging
import os
import subprocess

from util import windows_folders
from util.logutil import warn_once

log = logging.getLogger(__name__)

SHORTCUT_NAME = "DRS Companion.lnk"
START_MENU_GROUP = "DRS Companion"  # DefaultGroupName in Companion's own setup script
NOTE_NO_SHORTCUT = ("The DRS Companion shortcut was not found on the Desktop. Open Settings, "
                    "keep DRS Companion ticked and press Save.")
NOTE_NO_START = "DRS Companion could not be started. Open it from its Desktop shortcut."


def shortcut_path(known_folder=None):
    r"""Return <the Desktop Windows reports>\DRS Companion.lnk, else under ~\Desktop."""
    return os.path.join(windows_folders.desktop_dir(known_folder), SHORTCUT_NAME)


def start_menu_path(known_folder=None):
    """Return Companion's Start menu shortcut, under the Programs folder Windows reports."""
    return os.path.join(windows_folders.programs_dir(known_folder), START_MENU_GROUP,
                        SHORTCUT_NAME)


def open_sync():
    """Start the first shortcut found. Return {ok: True}, or {ok: False, note: <plain words>}."""
    shortcut = next((p for p in (shortcut_path(), start_menu_path()) if os.path.isfile(p)), None)
    if shortcut is None:
        return {"ok": False, "note": NOTE_NO_SHORTCUT}
    try:
        subprocess.Popen(
            ["cmd", "/c", "start", "", shortcut],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as e:
        warn_once(log, "companion launch", e)
        return {"ok": False, "note": NOTE_NO_START}
    return {"ok": True}


async def open_app():
    """Run open_sync off the event loop."""
    return await asyncio.to_thread(open_sync)
