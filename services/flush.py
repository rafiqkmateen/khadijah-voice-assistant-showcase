"""Flush System Resources: list what would close, then close it on the owner's go, and report the memory freed.

What this does and does not do: the work is `scripts/powershell/flush_resources.ps1`, a copy of the Desktop
script with a list-only mode. This module never closes anything itself. It refuses while a page read is in progress,
hands the script every process id that must be left alone (her server and its children, her Chrome window's tree,
every Claude process), asks for the list first and the go second, and lets Windows ask the owner for Administrator
rights for the run, waiting up to five minutes for his answer (R-FLU-01 to R-FLU-07, Developer Guide 13.10). While a
run goes the script writes a progress file after each step, and `progress_sync` turns it into ticks for the card; the
end of a run becomes a result panel that is kept with the last run (R-FLU-13 to R-FLU-15).
`explain` asks the AI what one listed program is, by its name alone (R-FLU-16 to R-FLU-18)."""

import json
import logging
from datetime import datetime
import os
import re
import subprocess
import tempfile
import threading
import time

import psutil

from appstate import rea_state
from services import chrome_debug, go_pending, haiku
import settings
from util.jsonfile import read_json, write_json

log = logging.getLogger("assistant.flush")

SCRIPT = os.path.join(settings.PROJECT_ROOT, "scripts", "powershell", "flush_resources.ps1")
PROGRAMS_FILE = os.path.join(settings.PROJECT_ROOT, "conf", "flush-programs.txt")
DEFAULT_PROGRAMS = (
    "ArmouryCrate", "ArmourySocketServer", "Steam", "EpicGamesLauncher", "Origin",
    "Battle.net", "Discord", "Spotify", "Cortana", "OneDrive",
)  # fmt: skip
NEVER_CLOSE = {
    "claude",
    "python",
    "pythonw",
    "node",
    "powershell",
    "pwsh",
    "cmd",
    "explorer",
    "chrome",
    "msedge",
    "cowork-svc",
}  # the script keeps the same list ($neverClose), so neither side alone can close these
SAFE_NAME = re.compile(r"[\w .()-]+")  # no wildcard, comma or quote: one name matches one program
HELPER_ID = re.compile(r"\d+:\d+")  # a browser helper the scan listed: process id and start time
BROWSERS = ("chrome.exe", "msedge.exe")
ARM_SECONDS = 600  # a go counts this long after the list was shown
ADMIN_WAIT_SECONDS = 300  # how long the Windows prompt waits for the owner
RUN_GRACE_SECONDS = (
    120  # after a Yes in time, how long a started run may take to send its answer back
)
QUESTION = "Say go and I will close them. Windows will ask for permission, and you press Yes."
LAST_FILE = os.path.join(
    settings.DATA_DIR, "flush-last.json"
)  # the last run, kept so the card can show it (R-FLU-10)
CAVEAT = (
    "Trimming frees memory right now, but it is taken back as you use your programs. "
    "Browsers also start new helpers within seconds, so a list made after a flush can show some again. "
    "That is normal."
)  # R-FLU-09
EXPLAIN_SYSTEM = (
    "You are given the name of a Windows program and nothing else. In at most three short "
    "sentences of plain text, say what a program of this name usually is and what stops working "
    "when it is closed. If you do not know the name, say so and do not guess. You have not seen "
    "the program itself, so never call it safe."
)  # R-FLU-17: the same text for every program
EXPLAIN_MAX_TOKENS = 200
NOT_LISTED = "That program is not on the current list. Open the card again."

_lock = threading.Lock()
_state = {
    "armed_at": 0.0, "programs": [], "shown": (), "helpers": (), "program_ids": (), "protect": [],
    "progress_file": None, "running": False, "progress_data": None, "last_partial": None,
}  # fmt: skip
_page_chrome = {}  # the top process of each Chrome seen showing her page: id -> start time
STEP_ORDER = (
    ("programs", "Close the listed programs"),
    ("helpers", "Close browser helpers"),
    ("dns", "Clear the name lookup cache"),
    ("trim", "Trim the memory held by other programs"),
)  # R-FLU-13: the same four steps the card lists before Go


def reset_for_tests():
    """Forget the list that was shown, so one test never sees another's."""
    with _lock:
        _state.update(
            armed_at=0.0, programs=[], shown=(), helpers=(), program_ids=(), protect=[],
            progress_file=None, running=False, progress_data=None, last_partial=None,
        )  # fmt: skip
        _page_chrome.clear()
    go_pending.reset_for_tests()


def program_list():
    """The programs it may close: the editable file, or the built-in list, minus anything that must never close."""
    names = []
    try:
        with open(PROGRAMS_FILE, encoding="utf-8") as handle:
            names = [ln.strip() for ln in handle if ln.strip() and not ln.lstrip().startswith("#")]
    except OSError:
        names = list(DEFAULT_PROGRAMS)
    return [name for name in names if _safe_name(name)]


def _safe_name(name):
    """True for a name that matches exactly one program and is not one that must never close."""
    return bool(SAFE_NAME.fullmatch(name)) and name.lower().removesuffix(".exe") not in NEVER_CLOSE


def _processes():
    """Every running process as a small dict: pid, parent, name, command line and start time."""
    found = []
    for proc in psutil.process_iter(["pid", "ppid", "name", "cmdline", "create_time"]):
        try:
            info = proc.info
            found.append(
                {
                    "pid": info["pid"],
                    "ppid": info["ppid"],
                    "name": info["name"] or "",
                    "cmdline": " ".join(info["cmdline"] or []),
                    "create_time": info.get("create_time"),
                }
            )
        except psutil.Error:
            continue
    return found


def _port_clients():
    """The process ids holding a connection to her server's port (the browser showing her page)."""
    try:
        conns = psutil.net_connections(kind="tcp")
    except (psutil.Error, OSError):
        return set()
    return {
        c.pid for c in conns if c.pid and c.raddr and c.raddr.port == settings.SERVER_PORT
    }  # fmt: skip


def _browser_roots(procs, pids):
    """For each id that is a browser process, the top browser process of its instance."""
    by_pid = {p["pid"]: p for p in procs}
    roots = set()
    for pid in pids:
        proc = by_pid.get(pid)
        if not proc or proc["name"].lower() not in BROWSERS:
            continue
        seen = {pid}
        while True:
            parent = by_pid.get(proc["ppid"])
            if not parent or parent["name"].lower() not in BROWSERS or parent["pid"] in seen:
                break
            proc = parent
            seen.add(proc["pid"])
        roots.add(proc["pid"])
    return roots


def compute_protected_pids():
    """The ids never closed: this server and its children, both her Chrome trees, every Claude process.

    Her Chrome trees are the page-reading Chrome (by its debug port) and every browser instance with
    a connection to her server's port (the window showing her page), whole. A Chrome once seen showing
    her page stays protected while it reconnects, as long as its top process (same id and start
    time) still runs. Every headless browser (a Claude session's or a tool's, never his) is kept whole.
    """
    procs = _processes()
    children = {}
    for proc in procs:
        children.setdefault(proc["ppid"], []).append(proc["pid"])
    roots = {os.getpid()}
    roots |= {
        p["pid"] for p in procs if f"--remote-debugging-port={chrome_debug.PORT}" in p["cmdline"]
    }
    roots |= {p["pid"] for p in procs if p["name"].lower() in ("claude.exe", "cowork-svc.exe")}
    # Claude Code run on node
    roots |= {
        p["pid"] for p in procs
        if p["name"].lower() == "node.exe" and "claude" in p["cmdline"].lower()
    }  # fmt: skip
    roots |= _browser_roots(
        procs,
        {
            p["pid"]
            for p in procs
            if p["name"].lower() in BROWSERS and "--headless" in p["cmdline"]
        },
    )
    roots |= _page_chrome_roots(procs, _browser_roots(procs, _port_clients()))
    protected, stack = _ancestors(procs), list(roots)
    while stack:
        pid = stack.pop()
        if pid in protected:
            continue
        protected.add(pid)
        stack.extend(children.get(pid, []))
    return protected


def _page_chrome_roots(procs, seen_now):
    """Give the Chrome showing the assistant's page now, plus any seen before whose top process still runs (same start)."""
    by_pid = {p["pid"]: p for p in procs}
    with _lock:
        for pid in seen_now:
            _page_chrome[pid] = by_pid[pid].get("create_time")
        for pid, started in list(_page_chrome.items()):
            if pid not in by_pid or by_pid[pid].get("create_time") != started:
                del _page_chrome[pid]  # gone, or its id now belongs to another process
        return set(_page_chrome)


def _ancestors(procs):
    """The chain above this server (her start window and its parents), kept without their other children."""
    parent = {p["pid"]: p["ppid"] for p in procs}
    found, pid = set(), parent.get(os.getpid())
    while pid and pid not in found and pid in parent:
        found.add(pid)
        pid = parent[pid]
    return found


def protected_pids():
    """The protected ids, read fresh each time because processes come and go."""
    return compute_protected_pids()


def read_in_progress():
    """True while the debug Chrome is busy with a page read or a teardown is running."""
    return chrome_debug.busy() or bool(rea_state.running)


def wait_for_result(poll, sleep, clock, timeout=ADMIN_WAIT_SECONDS):
    """Call poll() until it returns something other than None, or give up after `timeout` seconds with None."""
    started = clock()
    while True:
        got = poll()
        if got is not None:
            return got
        if clock() - started >= timeout:
            return None
        sleep(2)


def _read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def script_args(
    mode, out_file, programs, protect, progress=None, deadline=None, helpers=(), program_ids=()
):
    """Give the script's arguments, one list item each. Refuse any name, helper id or program id not exact."""
    unsafe = [name for name in programs if not _safe_name(name)]
    unsafe += [hid for hid in (*helpers, *program_ids) if not HELPER_ID.fullmatch(hid)]
    if unsafe:
        raise ValueError(f"refusing unsafe program names or helper ids: {unsafe!r}")
    args = [
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", SCRIPT, "-Mode", mode, "-OutFile", out_file,
        "-Programs", ",".join(programs), "-ProtectPids", ",".join(str(pid) for pid in sorted(protect)),
    ]  # fmt: skip
    if progress:
        args += ["-ProgressFile", progress]
    if deadline:
        args += ["-Deadline", str(int(deadline))]
    if mode == "run":
        args += ["-HelperIds", ",".join(helpers), "-ProgramIds", ",".join(program_ids)]
    return args


def launcher_command(args, elevate=True):
    """The PowerShell line that starts the script, elevated through Windows' own prompt.

    Start-Process joins an -ArgumentList array with spaces and no quotes, which splits a name like
    "Adobe Desktop Service", so the arguments go as one line quoted the Windows way. A refused prompt
    ends this launcher with exit code 1. `elevate=False` is for the tests only.
    """
    line = subprocess.list2cmdline(args).replace("'", "''")
    how = "-Verb RunAs -WindowStyle Hidden" if elevate else "-Wait -NoNewWindow"
    return f"try {{ Start-Process powershell {how} -ArgumentList '{line}' -ErrorAction Stop }} catch {{ exit 1 }}"


def _run_script(mode, programs, protect, helpers=(), program_ids=()):
    """Run the script: a scan directly, a run elevated through Windows' own prompt. Return its JSON answer.

    A Yes pressed before the deadline starts a run even in the last seconds, so she then waits up to
    RUN_GRACE_SECONDS more for its answer. A Yes with no answer back is "no_result", not "no_answer"."""
    handle, out_file = tempfile.mkstemp(prefix="flush_", suffix=".json")
    os.close(handle)
    os.remove(out_file)
    try:
        return _answer_from_script(out_file, mode, programs, protect, helpers, program_ids)
    finally:  # read or not, the answer file is not left in Temp
        try:
            os.remove(out_file)
        except OSError:
            pass  # the script wrote none


def _answer_from_script(out_file, mode, programs, protect, helpers, program_ids):
    """Start the script, which writes its answer to `out_file`, and return that answer."""
    run = mode == "run"
    deadline = time.time() + ADMIN_WAIT_SECONDS if run else None
    progress = progress_file() if run else None
    args = script_args(mode, out_file, programs, protect, progress, deadline, helpers, program_ids)
    if mode == "scan":
        subprocess.run(["powershell", *args], capture_output=True, timeout=90, check=False)
        return _read_json(out_file) or {
            "mode": "scan",
            "programs": [],
            "helpers": {"count": 0, "mb": 0},
        }
    launcher = subprocess.Popen(
        ["powershell", "-NoProfile", "-Command", launcher_command(args)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
    )  # fmt: skip

    yes_at = []  # when the launcher was first seen ended cleanly: Yes was pressed by then

    def poll():
        answer = _read_json(out_file)
        if answer is not None:
            return answer
        code = launcher.poll()
        if code not in (None, 0):
            return {"mode": "run", "status": "declined"}
        if code == 0 and not yes_at:
            yes_at.append(time.time())
        return None

    def poll_answer():
        return _read_json(out_file)

    answer = wait_for_result(poll, time.sleep, time.time, timeout=ADMIN_WAIT_SECONDS)
    if answer is None and yes_at:  # a run started: give it time to finish and answer
        answer = wait_for_result(poll_answer, time.sleep, time.time, timeout=RUN_GRACE_SECONDS)
    if answer is not None:
        return answer
    if yes_at and yes_at[0] <= deadline:
        return {"mode": "run", "status": "no_result"}
    try:
        launcher.kill()  # a Yes after this is still stopped by the script's -Deadline
    except OSError:
        pass
    return {"mode": "run", "status": "no_answer"}


_default_runner = _run_script


def _megabytes(value):
    return f"{value:,.0f}"


def progress_file():
    """Where the running script writes its progress, or None when no run is going (the tests write here too)."""
    with _lock:
        return _state["progress_file"]


def _step_detail(key, data):
    """What one finished step did, in a plain sentence."""
    if key == "programs":
        closed = [f"{c['name']} ({c['count']})" for c in data.get("closed", [])]
        return (
            "Closed " + ", ".join(closed) + "."
            if closed
            else "None of the listed programs were running."
        )
    if key == "helpers":
        count = data.get("helpers_closed", 0)
        return (
            f"Closed {count} browser helpers."
            if count
            else "There were no browser helpers to close."
        )
    if key == "dns":
        return "Cleared the name lookup cache."
    count = data.get("trimmed")
    return (
        f"Trimmed the memory of {count} other programs."
        if count
        else "Trimmed the memory held by other programs."
    )


def _steps_view(data):
    """The four steps with a state each: done (with what it did), working (the next one), or later."""
    finished = "free_mb_after" in data
    done_keys = {key for key, _ in STEP_ORDER} if finished else set(data.get("steps_done") or [])
    view, working = [], False
    for key, label in STEP_ORDER:
        if key in done_keys:
            view.append(
                {"key": key, "label": label, "state": "done", "detail": _step_detail(key, data)}
            )
        elif not working:
            working = True
            view.append({"key": key, "label": label, "state": "working", "detail": ""})
        else:
            view.append({"key": key, "label": label, "state": "later", "detail": ""})
    return view


def build_result(done):
    """The result panel for a finished run: a plain line, each step, and the memory before, after and gained (R-FLU-14)."""
    before, after = done.get("free_mb_before", 0), done.get("free_mb_after", 0)
    gained = round(after - before, 1)
    if gained > 0:
        headline = f"It worked. About {_megabytes(gained)} MB more memory is free."
    else:
        headline = "It finished. Free memory did not go up, so Windows may have used it already."
    return {
        "headline": headline, "steps": _steps_view({**done, "free_mb_after": after}),
        "free_before_mb": before, "free_after_mb": after, "gained_mb": gained,
    }  # fmt: skip


def progress_sync():
    """Where a run is now, for the card to tick off while it goes: idle, waiting for Yes, running, or finished (R-FLU-13)."""
    with _lock:
        path, running, kept = _state["progress_file"], _state["running"], _state["progress_data"]
    data = _read_json(path) if path and os.path.exists(path) else None
    with _lock:
        if data is not None and running:
            _state["last_partial"] = (
                data  # a half-written file reads as nothing: keep the last good one
            )
        elif data is None and running:
            data = _state["last_partial"]
    if data is None:
        data = kept
    if data is None:
        if running:
            return {
                "ok": True, "state": "waiting", "steps": _steps_view({}),
                "line": "Waiting for you to press Yes on the Windows prompt.",
            }  # fmt: skip
        return {"ok": True, "state": "idle", "steps": [], "line": ""}
    if "free_mb_after" in data:
        return {"ok": True, "state": "finished", "steps": _steps_view(data), "line": "Done."}
    return {
        "ok": True,
        "state": "running",
        "steps": _steps_view(data),
        "line": "Working on it now.",
    }


def build_steps(shown, helpers):
    """The plain steps a run takes, for the card (R-FLU-08)."""
    count, mb = helpers.get("count", 0), helpers.get("mb", 0)
    named = ", ".join(f"{p['name']} ({p['count']})" for p in shown)
    words = {
        "helpers": f"Close {count} browser helpers that are not windows, about {_megabytes(mb)} MB. Your windows, the network, sound and extension helpers, and the Chrome showing the assistant's page are left alone.",
        "programs": f"Close these programs if they are running: {named}." if named else "Close the listed programs if they are running (none are now).",
        "dns": "Clear the name lookup cache (DNS).",
        "trim": "Trim the memory held by your other open programs. The assistant's server, the Chrome showing its page, its page-reading Chrome and every Claude process are skipped.",
    }  # fmt: skip
    return [words[key] for key, _ in STEP_ORDER]  # the order a run takes them


def last_run():
    """The last run's record (time, report, memory before and after), or None when none was kept."""
    data = read_json(LAST_FILE, None)
    return data if isinstance(data, dict) else None


def _save_last_run(done):
    """Keep the run for the card and put one line in her log (R-FLU-10)."""
    log.info("Flush run: %s", report_line(done))
    record = {
        "when": datetime.now().isoformat(timespec="seconds"),
        "report": report_line(done),
        "free_before_mb": done.get("free_mb_before", 0),
        "free_after_mb": done.get("free_mb_after", 0),
        "result": build_result(done),
    }
    try:
        write_json(LAST_FILE, record)
    except OSError:
        # the programs are already closed: he still gets the report (R725)
        log.warning("the flush record could not be saved", exc_info=True)
        unsaved = " I could not save this run's record."
        record["report"] += unsaved
        record["result"]["headline"] += unsaved
    return record


def _free_now():
    """Free memory right now in MB, the same measure the script reads (what Windows has available)."""
    return round(psutil.virtual_memory().available / 1048576, 1)


def free_check_sync(free_now=None):
    """How much of the memory a flush freed has come back, from the last run (R-FLU-11)."""
    last = last_run()
    if not last:
        return {"ok": False, "note": "No flush has run yet, so there is nothing to compare."}
    now = (free_now or _free_now)()
    before, after = last["free_before_mb"], last["free_after_mb"]
    back = round(max(0.0, after - now), 1)
    line = (
        f"Free memory now: {_megabytes(now)} MB. Before the flush: {_megabytes(before)} MB. "
        f"Right after: {_megabytes(after)} MB. "
        + (
            f"About {_megabytes(back)} MB has come back."
            if back
            else "None of it has come back yet."
        )
    )
    return {
        "ok": True, "now_mb": now, "before_mb": before, "after_mb": after,
        "kept_mb": round(now - before, 1), "came_back_mb": back, "line": line, "when": last["when"],
        "report": last.get("report", ""), "result": last.get("result"),
    }  # fmt: skip


def scan_sync(runner=None):
    """List what a run would close and how much memory that frees. Closes nothing."""
    if read_in_progress():
        return {"ok": False, "note": "A page read is in progress. Try again when it is done."}
    programs, protect = program_list(), sorted(protected_pids())
    found = (runner or _default_runner)("scan", programs, protect)
    shown = [
        p for p in found.get("programs", []) if p.get("name") in programs and _safe_name(p["name"])
    ]
    found_helpers = found.get("helpers") or {}
    ids = tuple(
        hid for hid in found_helpers.get("ids") or []
        if isinstance(hid, str) and HELPER_ID.fullmatch(hid) and int(hid.split(":")[0]) not in protect
    )  # fmt: skip
    helpers = {"count": len(ids), "mb": found_helpers.get("mb", 0) if ids else 0}
    total = sum(p.get("mb", 0) for p in shown) + helpers["mb"]
    names = [p["name"] for p in shown]
    program_ids = tuple(
        pid for p in shown for pid in p.get("ids") or []
        if isinstance(pid, str) and HELPER_ID.fullmatch(pid) and int(pid.split(":")[0]) not in protect
    )  # fmt: skip  # each shown copy by id and start time: a copy started after this list is not closed
    armed = bool(names or ids)  # nothing to close: no go waits, so a later "go" does nothing
    with _lock:
        _state.update(
            armed_at=time.time() if armed else 0.0, programs=list(names), shown=tuple(names),
            helpers=ids, program_ids=program_ids, protect=protect,
        )  # fmt: skip
    if armed:
        go_pending.arm("flush")
    else:
        go_pending.disarm("flush")
    return {
        "ok": True, "armed": armed, "programs": shown, "helpers": helpers, "total_mb": total,
        "free_mb": found.get("free_mb_before"), "question": QUESTION,
        "steps": build_steps(shown, helpers), "caveat": CAVEAT, "last_run": last_run(),
    }  # fmt: skip


async def explain(name):
    """Ask the AI what one program on the shown list is, by its name and nothing else (R-FLU-17).

    This closes nothing and leaves a waiting go as it was. The lock is free while the AI thinks."""
    with _lock:
        listed = isinstance(name, str) and name in _state["shown"]
    if not listed:
        return {"ok": False, "note": NOT_LISTED}
    answer, note = await haiku.ask_small(EXPLAIN_SYSTEM, name, EXPLAIN_MAX_TOKENS)
    return {"ok": False, "note": note} if note else {"ok": True, "answer": answer}


def run_sync(go, runner=None):
    """Close what the last list showed, but only after a list and a go. Report what closed.

    The go claims the list in the same step that checks it, so a quick double press starts one run."""
    if read_in_progress():
        return {"ok": False, "note": "A page read is in progress. Try again when it is done."}
    with _lock:
        armed = _state["armed_at"] > 0 and time.time() - _state["armed_at"] <= ARM_SECONDS
        if _state["running"]:
            return {"ok": False, "note": "A flush is already running."}
        if not armed:
            return {"ok": False, "note": "I have not listed anything to close yet. List first."}
        if go is not True:
            return {"ok": False, "note": "I need your go before I close anything."}
        programs, protect = list(_state["programs"]), list(_state["protect"])
        shown, helpers = _state.get("shown", ()), _state.get("helpers", ())
        program_ids = _state.get("program_ids", ())
        _state.update(armed_at=0.0, running=True, progress_data=None, last_partial=None)
    go_pending.disarm("flush")
    try:
        return _run_claimed(runner, programs, protect, shown, helpers, program_ids)
    finally:
        with _lock:
            _state["running"] = False


def _run_claimed(runner, programs, protect, shown, helpers, program_ids):
    """Do the run itself, once run_sync has claimed the list."""
    allowed = set(program_list())
    if any(name not in shown or name not in allowed for name in programs):
        log.warning(
            "flush run refused: close list %r is not what the list showed %r", programs, shown
        )
        return {
            "ok": False,
            "note": "The list changed since I showed it, so nothing was closed. List again.",
        }
    protect = sorted(set(protect) | set(protected_pids()))
    helpers = [hid for hid in helpers if int(hid.split(":")[0]) not in protect]
    program_ids = [pid for pid in program_ids if int(pid.split(":")[0]) not in protect]
    handle, path = tempfile.mkstemp(prefix="flush_progress_", suffix=".json")
    os.close(handle)
    os.remove(path)
    with _lock:
        _state["progress_file"] = path
    try:
        done = (runner or _default_runner)(
            "run", programs, protect, helpers, program_ids=program_ids
        )
    finally:
        with _lock:
            _state["running"] = False  # the run is over: the card's progress reads it as finished
    status = done.get("status")
    with _lock:
        _state["progress_data"] = done if "free_mb_after" in done else None
    try:
        os.remove(path)
    except OSError:
        pass
    if status in ("no_answer", "declined"):
        why = "You pressed No" if status == "declined" else "You did not press Yes in time"
        return {"ok": False, "note": f"{why}, so nothing was closed."}
    if status == "no_result":
        return {
            "ok": False,
            "note": "You pressed Yes, but the run sent no answer back, so I cannot say what was closed.",
        }
    last = _save_last_run(done)
    return {
        "ok": True,
        "report": last["report"],
        "last_run": last,
        **done,
        "result": last["result"],
    }


def list_line(result):
    """The spoken and card sentence for a list result."""
    names = [f"{p['name']} ({p['count']})" for p in result["programs"]]
    helpers = result.get("helpers", {}).get("count", 0)
    if helpers:
        names.append(f"{helpers} browser helpers")
    if not names:
        return "Nothing on the list is running, so there is nothing to close."
    return (
        f"I would close {', '.join(names)}, about {_megabytes(result['total_mb'])} MB. {QUESTION}"
    )


def report_line(done):
    """The spoken and card sentence for a finished run: what closed, and the memory before and after."""
    parts = [f"{c['name']} ({c['count']})" for c in done.get("closed", [])]
    if done.get("helpers_closed"):
        parts.append(f"{done['helpers_closed']} browser helpers")
    closed = ", ".join(parts) if parts else "nothing"
    before, after = done.get("free_mb_before", 0), done.get("free_mb_after", 0)
    return f"Closed {closed}. Free memory went from {_megabytes(before)} MB to {_megabytes(after)} MB."
