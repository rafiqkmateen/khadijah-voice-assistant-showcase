"""Restart Claude: ask for the owner's go, run the existing script, and check that Claude is open again.

What this does and does not do: it never closes anything itself. It starts the script of the installed Restart Claude
tool, or, when that is not on this computer or cannot be trusted, the app's own copy of it
(`scripts/powershell/restart_claude.ps1`, an exact copy of the Restart Claude project's script, which is where it is
changed). That script closes only the Claude desktop app's own processes (see select_app_pids) and opens the app again
through a helper that is not a child of the script. Her own server, WhatsApp bridge and Chrome window, Terminal shells,
a Claude Code typed into a Terminal shell and any other program are not touched. Nothing is started until a question was asked and answered with go within
ARM_SECONDS, and a second go straight after runs nothing more (R-CLR-01 to R-CLR-07, Developer Guide 13.10).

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
SCRIPT = os.path.join(  # the app's own copy, for when the tool itself is not installed
    settings.PROJECT_ROOT, "scripts", "powershell", "restart_claude.ps1"
)
CHECK_SECONDS = 10  # the version check takes under a second; longer than this counts as no answer
# The check only parses the file with PowerShell's own parser: it never loads or runs it, because a
# version before 1.0.0 closed Claude as soon as it was loaded.
CHECK_VARIABLE = "RESTART_CLAUDE_TO_CHECK"
VERSION_COMMAND = [
    "powershell",
    "-NoProfile",
    "-NonInteractive",
    "-Command",
    f"""$ErrorActionPreference = 'Stop'
$errors = $null
$file = [System.Management.Automation.Language.Parser]::ParseFile(
    $env:{CHECK_VARIABLE}, [ref]$null, [ref]$errors)
if ($errors.Count) {{ [Console]::Out.Write('damaged'); exit }}
$runs = $false
$bodies = @()
foreach ($part in $file.EndBlock.Statements) {{
    if ($part -isnot [System.Management.Automation.Language.FunctionDefinitionAst]) {{ $runs = $true }}
    elseif ($part.Name -eq 'Get-RestartClaudeVersion') {{ $bodies += $part.Body.EndBlock }}
}}
if (-not $runs) {{ [Console]::Out.Write('incomplete'); exit }}
if ($bodies.Count -eq 1 -and $bodies[0].Statements.Count -eq 1) {{
    $only = $bodies[0].Statements[0].PipelineElements
    if ($only.Count -eq 1 -and
        $only[0].Expression -is [System.Management.Automation.Language.StringConstantExpressionAst]) {{
        [Console]::Out.Write('version ' + $only[0].Expression.Value); exit
    }}
}}
[Console]::Out.Write('no version')""",
]
CHECK_REASONS = {  # what the check answers when there is no version, in plain words
    "damaged": "it is damaged",
    "incomplete": "a part of it is missing",
    "no version": "it does not say which version it is",
    "": "it could not be read",
}
SCRIPT_LOG = os.path.join(settings.PROJECT_ROOT, "logs", "claude_restart_script.log")  # what the script says
CLOSING = "Closing Claude. It opens again by itself."
QUESTION = "This closes every Claude window, including any that is working. Say go."
APP_PACKAGE = "pzs8sxrjxfjjc"  # the publisher part of the Claude desktop app's package name
_APP_FOLDER = re.compile(r"\\windowsapps\\claude_.*_" + APP_PACKAGE + r"\\", re.I)
_BUNDLED_CODE = re.compile(r"\\claude-data\\claude_" + APP_PACKAGE + r"\\claude-code\\", re.I)

_lock = threading.Lock()
_state = {"armed_at": 0.0, "last_start": 0.0, "status": "idle", "message": "", "note": "", "before": [], "main": []}


def reset_for_tests():
    """Forget everything, so one test never sees another's state."""
    with _lock:
        _state.update(armed_at=0.0, last_start=0.0, status="idle", message="", note="", before=[], main=[])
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


def installed_script(local_app_data=None):
    """Give the path the Restart Claude setup puts its script at; "" when there is no such folder."""
    base = local_app_data if local_app_data is not None else os.environ.get("LOCALAPPDATA", "")
    return os.path.join(base, "Programs", "Restart Claude", "restart_claude.ps1") if base else ""


def script_here(local_app_data=None):
    """Say whether there is a script to run, the installed tool's or the app's own copy."""
    return os.path.isfile(SCRIPT) or os.path.isfile(installed_script(local_app_data))


def _installed_version(path):
    """Read the version of an installed script without running it: (version, "") or ("", why not).

    Older or newer than the app's own copy is fine. Before 1.0.0 is not: see VERSION_COMMAND."""
    try:
        done = subprocess.run(
            VERSION_COMMAND,
            env={**os.environ, CHECK_VARIABLE: path},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            encoding="utf-8",
            errors="replace",
            timeout=CHECK_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "", "checking it took too long"
    except (OSError, subprocess.SubprocessError) as fault:
        log.warning("The installed Restart Claude could not be checked: %s", fault)
        return "", "it could not be checked"
    answer = done.stdout.strip()
    version = re.fullmatch(r"version ([1-9][0-9]*\.[0-9]+\.[0-9]+)", answer)
    if version:
        return version.group(1), ""
    return "", CHECK_REASONS.get(answer, "its version is not one I can trust")


def _choose_script():
    """Pick the script to run: (path, what it is for the log, a remark for the owner or "").

    The installed tool comes first. The path is "" when there is nothing that can be run."""
    path, reason = installed_script(), ""
    if os.path.isfile(path):
        version, reason = _installed_version(path)
        if version:
            return path, f"the installed tool, version {version}", ""
    untrusted = f"The installed Restart Claude could not be trusted ({reason}), " if reason else ""
    if os.path.isfile(SCRIPT):
        return SCRIPT, "the app's own copy", untrusted and untrusted + "so I used my own copy."
    if untrusted:
        return "", "", untrusted + "and my own copy is missing."
    return "", "", "There is no Restart Claude script on this computer."


def _after_note(note, message):
    """Put the remark, when there is one, in front of a message."""
    return f"{note} {message}" if note else message


def _not_started(note, message):
    """Let go of the run that did not start, so the next go works at once, and say so."""
    message = _after_note(note, message)
    with _lock:
        _state.update(last_start=0.0, status="idle", message=message, note="")
    log.warning("Claude restart did not start: %s", message)
    return {"ok": False, "message": message, "note": note}


def confirm(now=None):
    """Run the restart if a question is waiting; otherwise ask again. A repeat inside REPEAT_SECONDS runs nothing.

    The run is claimed first, under the lock, so two calls at once can never start it twice."""
    now = _now(now)
    with _lock:
        waiting = _state["armed_at"] > 0 and now - _state["armed_at"] <= ARM_SECONDS
        running = bool(_state["last_start"]) and now - _state["last_start"] < REPEAT_SECONDS
        _state["armed_at"] = 0.0
        if waiting and not running:
            _state.update(last_start=now, status="restarting", message=CLOSING, note="")
    if waiting:
        go_pending.disarm("restart")
    if running:
        return {"ok": True, "already": True, "message": "Claude is already restarting."}
    if not waiting:
        return {**ask(now), "note": "No question was waiting, so I asked it."}
    note = ""
    try:
        path, which, note = _choose_script()
        if not path:
            return _not_started(note, "Nothing was closed.")
        rows = _claude_rows()  # noted before the start, so the check cannot miss the close
        before, main = _marks(rows, select_app_pids(rows)), _marks(rows, select_app_main_pids(rows))
        message = _after_note(note, CLOSING)
        with _lock:
            _state.update(status="restarting", message=message, note=note, before=before, main=main)
        log.info("Claude restart runs %s: %s. %s", which, path, note)
        _start(path)
    except (OSError, subprocess.SubprocessError, psutil.Error) as fault:
        log.warning("Claude restart fault: %s", fault)
        return _not_started(note, "The restart could not start, so nothing was closed.")
    _watch_in_background()
    return {"ok": True, "started": True, "message": message, "note": note}


def status():
    """What the last restart is doing now, for the card to show."""
    with _lock:
        return {"ok": True, "status": _state["status"], "message": _state["message"]}


def _start(path):
    """Start the chosen script on its own, outside this server's process tree, with no window of its own.

    The script's output is saved to SCRIPT_LOG: the close step runs with no window, and a failure there used to vanish."""
    # Not DETACHED_PROCESS: with it PowerShell ran nothing (checked 2026-11-09). Her server is not Claude's child.
    flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    os.makedirs(os.path.dirname(SCRIPT_LOG), exist_ok=True)
    with open(SCRIPT_LOG, "a", encoding="utf-8") as out:
        out.write(time.strftime("--- %Y-%m-%d %H%M%S: restart started, ") + path + chr(10))
        out.flush()
        subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path],
            creationflags=flags,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.STDOUT,
            close_fds=True,
        )


def _reused_parent_id(parent, child):
    """True when the process holding the child's parent id started after the child, so it did not start it.

    The same moment, or a start time that is missing, is not called reused (the script's Test-ReusedParentId)."""
    born, child_born = parent.get("create_time"), child.get("create_time")
    return bool(born and child_born and born > child_born)


def select_app_pids(procs):
    """The ids of the Claude desktop app's own processes (read only).

    The rows are every process, with pid, ppid, name, exe and create_time, so a parent can be looked up.
    Picked: claude.exe run from the app's package folder; a leftover claude.exe run from the app's bundled Claude Code
    folder whose parent has gone (no process has that id, or the id was reused); and any claude.exe started by one
    already picked. Not picked: a claude.exe started by anything else, such as Claude Code typed into a Terminal
    shell, another program's claude.exe, or one whose path cannot be read. The script's Select-ClaudeAppProcess is the
    same rule; tests/test_claude_restart_audit.py runs both on one set of rows."""
    by_id = {p["pid"]: p for p in procs}
    named = [p for p in procs if (p.get("name") or "").lower() == "claude.exe"]
    picked = set()
    for proc in named:
        exe, parent = proc.get("exe") or "", by_id.get(proc.get("ppid"))
        leftover = _BUNDLED_CODE.search(exe) and (parent is None or _reused_parent_id(parent, proc))
        if _APP_FOLDER.search(exe) or leftover:
            picked.add(proc["pid"])
    added = True
    while added:
        added = False
        for proc in named:
            if proc["pid"] in picked or proc.get("ppid") not in picked:
                continue
            if not _reused_parent_id(by_id[proc["ppid"]], proc):
                picked.add(proc["pid"])
                added = True
    return sorted(picked)


def select_app_main_pids(procs):
    """Give the ids of the app's main process: an app-folder claude.exe whose parent is not one too."""
    app = {
        p["pid"]: p
        for p in procs
        if (p.get("name") or "").lower() == "claude.exe" and _APP_FOLDER.search(p.get("exe") or "")
    }
    return sorted(
        pid for pid, p in app.items() if p.get("ppid") not in app or _reused_parent_id(app[p["ppid"]], p)
    )


def _claude_rows():
    """Read every running process as a row of pid, ppid, name, exe and create_time (read only)."""
    rows = []
    for proc in psutil.process_iter(["pid", "ppid", "name", "exe", "create_time"]):
        try:
            rows.append(dict(proc.info, pid=proc.pid))
        except psutil.Error:
            continue
    return rows


def _marks(rows, pids):
    """Give these processes as (id, start time): an id alone can be given to a new process straight after."""
    return [(p["pid"], p.get("create_time")) for p in rows if p["pid"] in pids]


def check_back(get_pids, sleep, clock, timeout=BACK_TIMEOUT_SECONDS, before=None, main_pids=None):
    """"back", "not_back" or "not_closed" for a restart, from the app's processes before it and as it goes.

    Closed means the app's main process from before is gone (`main_pids`; None, not known, means every process from
    before; empty means the app was not running, so nothing has to go), so one slow helper or session lingering does not count; back means new ones are there after that. When
    the main process is still there at the end, Claude was never closed, which is not the same as failing to reopen."""
    started = clock()
    before = set(get_pids() if before is None else before)
    must_go = before if main_pids is None else set(main_pids) & before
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


def _lingering_or_open(before):
    """Give the marks from before that are still there, and the app's main process when it is open.

    A session whose Terminal shell went with the app is a leftover from then on: new to the rule, but not the app
    open again, so a new mark counts only when it is the app's own main process."""
    rows = _claude_rows()
    lingering = set(_marks(rows, select_app_pids(rows))) & set(before)
    return lingering | set(_marks(rows, select_app_main_pids(rows)))


def watch():
    """Wait for Claude to close and come back, then keep the result for the card and the log."""
    with _lock:
        before, main, note = list(_state["before"]), list(_state["main"]), _state["note"]
        run = _state["last_start"]
    result = check_back(lambda: _lingering_or_open(before), time.sleep, time.time, before=before, main_pids=main)
    messages = {
        "back": "Claude is open again.",
        "not_back": "Claude closed but did not open again within a minute.",
        "not_closed": f"Claude was not closed, so it did not restart. What the script said is in {SCRIPT_LOG}.",
    }
    if not main:  # the app was not running (at most a leftover session was), so it did not close
        messages["not_back"] = "Claude was not running, and it did not open within a minute."
    with _lock:
        if _state["last_start"] != run:  # a newer run has begun: what the card shows is that one's
            log.info("Claude restart result: %s, of an earlier run", result)
            return
        _state["status"], _state["message"] = result, _after_note(note, messages[result])
    log.info("Claude restart result: %s at %s", result, time.strftime("%H%M on %Y-%m-%d"))


def _watch_in_background():
    threading.Thread(target=watch, name="claude-restart-watch", daemon=True).start()
