"""Restart Claude: ask for the owner's go, run the existing script, and check that Claude is open again.

What this does and does not do: it never closes anything itself. It starts `scripts/powershell/restart_claude.ps1`
(the same script the Desktop shortcut uses), which closes only the Claude desktop app's own processes (claude.exe
from the app's package folder and the claude.exe processes it started, see select_app_pids) and opens the app again
through a helper that is not a child of the script. Her own server, WhatsApp bridge and Chrome window, Terminal shells,
a Claude Code typed into a Terminal shell and any other program are not touched. Nothing is started until a question was asked and answered with go within
ARM_SECONDS, and a second go straight after runs nothing more (R-CLR-01 to R-CLR-04, Developer Guide 13.10).

After the start, a background thread watches for Claude to disappear and come back, and writes one log line with
the result, so a later session can read what happened even though the restart ends the session that asked for it."""

import logging
import os
import re
import subprocess
import threading
import time

import psutil

from services import go_pending
import settings

log = logging.getLogger("assistant.claude_restart")

ARM_SECONDS = 60  # a go counts only this long after the question
REPEAT_SECONDS = 30  # a second request this soon after a start runs nothing
BACK_TIMEOUT_SECONDS = 60  # Claude must be open again within this long
SCRIPT = os.path.join(settings.PROJECT_ROOT, "scripts", "powershell", "restart_claude.ps1")
SCRIPT_LOG = os.path.join(settings.PROJECT_ROOT, "logs", "claude_restart_script.log")  # what the script says
QUESTION = "This closes every Claude window, including any that is working. Say go."
APP_PACKAGE = "pzs8sxrjxfjjc"  # the publisher part of the Claude desktop app's package name
_APP_FOLDER = re.compile(r"\\windowsapps\\claude_[^\\]*_" + APP_PACKAGE + r"\\", re.I)

_lock = threading.Lock()
_state = {"armed_at": 0.0, "last_start": 0.0, "status": "idle", "message": "", "before": [], "main": []}


def reset_for_tests():
    """Forget everything, so one test never sees another's state."""
    with _lock:
        _state.update(armed_at=0.0, last_start=0.0, status="idle", message="", before=[], main=[])
    go_pending.reset_for_tests()


def _now(now):
    return time.time() if now is None else now


def is_armed(now=None):
    """True while a question is waiting for its go."""
    with _lock:
        return _state["armed_at"] > 0 and _now(now) - _state["armed_at"] <= ARM_SECONDS


def ask(now=None):
    """Arm the go and return the question. Closes nothing."""
    with _lock:
        _state["armed_at"] = _now(now)
    go_pending.arm("restart", now)
    return {"ok": True, "asked": True, "question": QUESTION}


def confirm(now=None):
    """Run the restart if a question is waiting; otherwise ask again. A repeat inside REPEAT_SECONDS runs nothing."""
    now = _now(now)
    with _lock:
        armed = _state["armed_at"] > 0 and now - _state["armed_at"] <= ARM_SECONDS
        if not armed:
            _state["armed_at"] = now
            return {"ok": True, "asked": True, "question": QUESTION, "note": "No question was waiting, so I asked it."}
        if _state["last_start"] and now - _state["last_start"] < REPEAT_SECONDS:
            _state["armed_at"] = 0.0
            return {"ok": True, "already": True, "message": "Claude is already restarting."}
        _state["armed_at"] = 0.0
        _state["last_start"] = now
        go_pending.disarm("restart")
        _state["status"] = "restarting"
        _state["message"] = "Closing Claude. It opens again by itself."
    before = claude_pids()  # noted before the start, so the check cannot miss the close
    main = select_app_main_pids(_claude_rows())
    with _lock:
        _state["before"], _state["main"] = before, main
    _start()
    _watch_in_background()
    return {"ok": True, "started": True, "message": _state["message"]}


def status():
    """What the last restart is doing now, for the card to show."""
    with _lock:
        return {"ok": True, "status": _state["status"], "message": _state["message"]}


def _start():
    """Start the existing script on its own, outside this server's process tree, with no window of its own.

    The script's output is saved to SCRIPT_LOG: the close step runs with no window, and a failure there used to vanish."""
    # Not DETACHED_PROCESS: with it PowerShell ran nothing (checked 2026-11-09). Her server is not Claude's child.
    flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    os.makedirs(os.path.dirname(SCRIPT_LOG), exist_ok=True)
    with open(SCRIPT_LOG, "a", encoding="utf-8") as out:
        out.write(time.strftime("--- %Y-%m-%d %H%M%S: restart started" + chr(10)))
        out.flush()
        subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", SCRIPT],
            creationflags=flags,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.STDOUT,
            close_fds=True,
        )


def select_app_pids(procs):
    """The ids of the Claude desktop app's own processes, from rows of pid, ppid, name and exe (read only).

    Picked: claude.exe run from the app's package folder, and any claude.exe started by one already picked (the app's
    own Claude Code sessions). Not picked: a claude.exe started by anything else, such as Claude Code typed into a
    Terminal shell, another program's claude.exe, or one whose path cannot be read. The script uses the same rule."""
    named = [p for p in procs if (p.get("name") or "").lower() == "claude.exe"]
    picked = {p["pid"] for p in named if _APP_FOLDER.search(p.get("exe") or "")}
    added = True
    while added:
        added = False
        for proc in named:
            if proc["pid"] not in picked and proc.get("ppid") in picked:
                picked.add(proc["pid"])
                added = True
    return sorted(picked)


def select_app_main_pids(procs):
    """Give the ids of the app's main process: an app-folder claude.exe whose parent is not one too."""
    app = {
        p["pid"]
        for p in procs
        if (p.get("name") or "").lower() == "claude.exe" and _APP_FOLDER.search(p.get("exe") or "")
    }
    return sorted(p["pid"] for p in procs if p["pid"] in app and p.get("ppid") not in app)


def _claude_rows():
    """Read every running process as a row of pid, ppid, name and exe (read only)."""
    rows = []
    for proc in psutil.process_iter(["pid", "ppid", "name", "exe"]):
        try:
            rows.append(dict(proc.info, pid=proc.pid))
        except psutil.Error:
            continue
    return rows


def claude_pids():
    """Give the ids of the Claude desktop app's running processes (read only)."""
    return select_app_pids(_claude_rows())


def check_back(get_pids, sleep, clock, timeout=BACK_TIMEOUT_SECONDS, before=None, main_pids=None):
    """"back", "not_back" or "not_closed" for a restart, from the app's processes before it and as it goes.

    Closed means the app's main process from before is gone (`main_pids`; with none known, every process from
    before), so one slow helper or session lingering does not count; back means new ones are there after that. When
    the main process is still there at the end, Claude was never closed, which is not the same as failing to reopen."""
    started = clock()
    before = set(get_pids() if before is None else before)
    must_go = (set(main_pids or ()) & before) or before
    closed = False
    while True:
        now = set(get_pids())
        if not now & must_go:
            closed = True
            if now - before:
                return "back"
        if clock() - started >= timeout:
            return "not_back" if closed else "not_closed"
        sleep(2)


def watch():
    """Wait for Claude to close and come back, then keep the result for the card and the log."""
    with _lock:
        before, main = list(_state["before"]), list(_state["main"])
    result = check_back(claude_pids, time.sleep, time.time, before=before, main_pids=main)
    messages = {
        "back": "Claude is open again.",
        "not_back": "Claude closed but did not open again within a minute.",
        "not_closed": f"Claude was not closed, so it did not restart. What the script said is in {SCRIPT_LOG}.",
    }
    if not before:  # nothing was running, so nothing closed
        messages["not_back"] = "Claude was not running, and it did not open within a minute."
    with _lock:
        _state["status"], _state["message"] = result, messages[result]
    log.info("Claude restart result: %s at %s", result, time.strftime("%H%M on %Y-%m-%d"))


def _watch_in_background():
    threading.Thread(target=watch, name="claude-restart-watch", daemon=True).start()
