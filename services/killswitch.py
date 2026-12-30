"""Master off switch (the STOP button): stops everything this app started."""

import logging
import os
import re
import subprocess
import sys
import time

from services import chrome_debug
from services.processes import child_pids, kill_tree, listening_pids, shutting_down, window_pids
from services.wa_bridge import bridge_graceful_stop
from services.whatsapp import save_kept
from settings import (
    FACE_LIVE_PORT,
    PERSONAL_VOICE_PORT,
    PROJECT_ROOT,
    RESTART_DELAY_SECONDS,
    RESTART_SCRIPT_CANDIDATES,
    SERVER_PORT,
    WA_SIDECAR_PORT,
)
from util.logutil import warn_once
from util.usage_tracker import save_waiting

log = logging.getLogger("assistant.killswitch")

KILL_PORTS = (
    WA_SIDECAR_PORT,
    PERSONAL_VOICE_PORT,
    FACE_LIVE_PORT,
    chrome_debug.PORT,
)  # the WhatsApp bridge, the personal voice server, the live face and the hidden browser (this server is handled last)
# The console window opened by start-assistant.bat, found by its command line (never by title, never every cmd.exe): a
# cmd.exe started with /k whose command line names THIS install's server.py by its full path. Another app's server.py
# (the earlier app's, run beside this one) is a different path and never matches.
SERVER_WINDOW_PATTERN = r"/k\s.*" + re.escape(os.path.join(PROJECT_ROOT, "server.py"))
# The tripwire's console (CL-045), found the same way: a cmd.exe started with /k whose command line names THIS install's script.
WATCHER_SCRIPT = os.path.join(PROJECT_ROOT, "scripts", "powershell", "file_revert_watch.ps1")
WATCHER_WINDOW_PATTERN = r"/k\s.*" + re.escape(WATCHER_SCRIPT)


def start_script():
    """The path of start-assistant.bat, or "" when it is in none of the places settings.RESTART_SCRIPT_CANDIDATES names."""
    for path in RESTART_SCRIPT_CANDIDATES:
        if os.path.isfile(path):
            return path
    return ""


def schedule_start(script):
    """Hand the start script to a small program that waits RESTART_DELAY_SECONDS and then opens it, as a double-click does. It is
    started through `cmd /c start`, so it is not this server's child and the shutdown below does not end it."""
    code = f"import time,os;time.sleep({RESTART_DELAY_SECONDS});os.startfile(r'{script}')"
    exe = sys.executable
    if exe.lower().endswith("python.exe"):  # no console window for the waiting helper
        pyw = exe[:-10] + "pythonw.exe"
        exe = pyw if os.path.isfile(pyw) else exe
    subprocess.Popen(
        ["cmd", "/c", "start", "", exe, "-c", code],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def restart_channels():
    """Restart: the same shutdown as the master off switch, then the start script opens again a few seconds later. False (and
    nothing is stopped) when the start script cannot be found."""
    script = start_script()
    if not script:
        return False
    schedule_start(script)
    kill_channels()
    return True


def last_saves():
    """One more try, without any wait, for what a refused save left in memory: the WhatsApp
    languages and the AI costs.

    STOP and RESTART come here by kill_channels, Ctrl+C by the lifespan hook, and the health round
    every 15 seconds, so that little waits when she ends another way. It never holds up its caller.
    """
    for what, save in (  # each has a text of its own: warn_once tells an error once for each text
        ("the last save of the WhatsApp languages", lambda: save_kept(closing=True)),
        ("the last save of the AI costs", save_waiting),
    ):
        try:
            save()
        except Exception as e:  # boundary: whatever fails here, the rest is still ended
            warn_once(log, what, e)


def kill_channels():
    """Master off switch: stops everything this app started (WhatsApp bridge, Playwright browser,
    the personal voice server) and closes the server's console window. Any other terminal is left alone.

    So is a Chrome on the hidden browser's port that is another tool's for certain, by
    chrome_debug.whose(). Whatever cannot be told is ended.
    """
    shutting_down.set()  # before anything is ended: the watchdogs must not report that as a crash
    time.sleep(0.8)
    bridge_graceful_stop()  # STOP never reaches the lifespan hook, so ask the bridge to flush its session here
    last_saves()  # the bridge has ended: no new message comes in
    me = os.getpid()
    server_windows = window_pids(SERVER_WINDOW_PATTERN) - {me}
    watcher_windows = window_pids(WATCHER_WINDOW_PATTERN) - {me}
    for pid in child_pids(me):
        kill_tree(pid)
    for port in KILL_PORTS:
        for pid in listening_pids(port) - {me}:
            if port != chrome_debug.PORT or chrome_debug.whose(pid) != chrome_debug.ANOTHERS:
                kill_tree(pid)
    for pid in listening_pids(SERVER_PORT) - {me}:
        kill_tree(pid)
    time.sleep(0.5)
    for pid in watcher_windows:
        kill_tree(pid)
    for pid in server_windows:  # last: closing this window also ends this server
        kill_tree(pid)
    os._exit(0)
