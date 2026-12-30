r"""Health check, every 2 days: runs every check, shows anything broken at session start.

Change list CL-120. Every second day a Windows task runs every check of ``check_all.py`` and the
document check, one by one, and keeps the results in ``logs\health\last.json``. At the next
Claude Code session start a "SessionStart" hook reads that file: anything broken, a run that
did not finish, no run in the last 3 days, or a file that cannot be read is handed to Claude
to show the owner; when all passed nothing is shown. A failed check is first run again (a failed
test by its own name), and what now passes is dropped, so a failure shows until it is fixed
and not after. Khadijah does not need to be running. The
hook always ends without error, so it can never break a session.

    health_check.py run        run every check now and write the results
    health_check.py run-if-due run them only if the last run began 36 or more hours ago (the task)
    health_check.py report     the SessionStart hook: print what is broken, or nothing
    health_check.py list       print the checks it runs
    health_check.py install    add the SessionStart hook and the every-second-day Windows task
    health_check.py uninstall  take both out again
"""

import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts" / "python"
RESULTS_DIR = ROOT / "logs" / "health"
SETTINGS_FILE = ROOT / ".claude" / "settings.local.json"
SETTINGS_BACKUP_SUFFIX = ".before-health-check"
TASK_NAME = "Khadijah health check"
# its name before 2026-11-15; install and uninstall remove it too
OLD_TASK_NAMES = ("Khadijah weekly health check",)
TASK_TIME, TASK_EVERY_DAYS = "12:00", 1  # woken daily: a daily task catches up a missed day
# run-if-due skips a run that began less than this long ago. 36, not 48: a catch-up run that
# starts up to 12 hours after noon must still be due at noon two days later (audit, 2026-11-22)
DUE_AFTER = timedelta(hours=36)
STALE_AFTER = timedelta(days=3)  # the task runs every 2 days; one more day of slack
STILL_RUNNING = timedelta(minutes=150)  # the task stops itself after 2 hours
CHECK_TIMEOUT = 45 * 60  # seconds one check may take before it counts as hung
NAMES_SHOWN = 10
RECHECK_BUDGET = 50  # seconds in all that session start may spend looking at failed checks again
MAX_RECHECK_NAMES = 20  # more failed tests than this are not looked at again one by one
_SAVE_TRIES, _SAVE_PAUSE = 40, 0.25  # up to 10 seconds for a reader to let go of the file
_MISSING = object()
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_DOCS_WITHOUT_RESULTS_FILE = (
    "import sys; from pathlib import Path; sys.path.insert(0, {scripts!r}); import check_docs; "
    "f = check_docs.run(Path({root!r})); print('\\n'.join(f) or 'No disagreements.'); "
    "sys.exit(1 if f else 0)"
)


def checks(results_dir=RESULTS_DIR):
    """Return every check as (name, command): those of ``check_all.py``, then the document check.

    The test run also writes a report of each test, so the names of failed tests can be kept.
    Style runs without its cache and the document check without its results file, so the only
    files written are in the results folder.
    """
    if str(SCRIPTS) not in sys.path:  # run with -I, Python does not look beside the script
        sys.path.insert(0, str(SCRIPTS))
    keep, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # -I ignores the setting
    try:
        import check_all
    finally:
        sys.dont_write_bytecode = keep

    found = []
    for name, command in check_all.CHECKS:
        command = console_python(list(command))
        if name == "tests":
            command.append(f"--junitxml={Path(results_dir) / 'pytest.xml'}")
        if name == "style":
            command.append("--no-cache")
        found.append((name, command))
    docs = _DOCS_WITHOUT_RESULTS_FILE.format(scripts=str(SCRIPTS), root=str(ROOT))
    found.append(("documents", console_python([sys.executable, "-c", docs])))
    return found


def console_python(command):
    """Run a check under python.exe, not pythonw.exe.

    The scheduled task starts the windowless pythonw. Under it, every program a check starts would
    open its own window; under python.exe started with no window, they share a hidden one.
    """
    if command and Path(command[0]).name.lower() == "pythonw.exe":
        return [str(Path(command[0]).with_name("python.exe")), *command[1:]]
    return command


def failed_tests(xml_path):
    """Return the names of the failed tests in a test report; none if it is missing or damaged."""
    try:
        tree = ET.parse(xml_path)
    except (OSError, ET.ParseError):
        return []
    names = []
    for case in tree.iter("testcase"):
        if case.find("failure") is not None or case.find("error") is not None:
            names.append(f"{case.get('classname', '')}.{case.get('name', '')}".strip("."))
    return names


def _save(results_dir, data):
    """Write the results file whole, so a reader never sees half of it.

    Windows refuses the swap while another program (the session-start hook, a virus scan) has
    the file open, so it tries again for a while; if it never gets through, the run goes on.
    """
    path = Path(results_dir) / "last.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    for _ in range(_SAVE_TRIES):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            time.sleep(_SAVE_PAUSE)


def _stop_tree(proc):
    """Stop a check and every program it started."""
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_NO_WINDOW,
        )
    proc.kill()
    proc.wait()


def _run_one(command, timeout):
    """Run one check; return its exit code and a note (stopped, could not start) or none."""
    try:
        proc = subprocess.Popen(
            command,
            cwd=ROOT,
            env=child_env(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_NO_WINDOW,
        )
    except OSError as exc:
        return -1, [f"could not start: {exc}"]
    try:
        return proc.wait(timeout=timeout), []
    except subprocess.TimeoutExpired:
        _stop_tree(proc)
        span = f"{timeout // 60} minutes" if timeout >= 60 else f"{timeout} second"
        return -1, [f"stopped after {span}" + ("s" if 1 < timeout < 60 else "")]


def child_env():
    """Return the environment for each check: no compiled-file caches written in the project."""
    return {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def run(check_list, results_dir=RESULTS_DIR, timeout=CHECK_TIMEOUT):
    """Run each check from the project folder, keep the results, and return them.

    ``check_list`` is the list of checks, or a function that makes it; if making it fails,
    that is recorded as a failed check. The file says "not finished" until the last check is
    done, and names the check running, so a run that dies is seen. A check that takes longer
    than ``timeout`` seconds is stopped and counts as failed.
    """
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "started": datetime.now().isoformat(timespec="seconds"),
        "finished": False,
        "running": "",
        "planned": [],
        "checks": [],
    }
    _save(results_dir, data)
    try:
        check_list = check_list() if callable(check_list) else check_list
    except Exception as exc:  # noqa: BLE001  recorded, so it is shown at session start
        check_list = []
        data["planned"] = ["setting up the checks"]
        data["checks"].append(
            {"name": "setting up the checks", "passed": False, "failed_tests": [repr(exc)]}
        )
    else:
        data["planned"] = [name for name, _ in check_list]
    xml = results_dir / "pytest.xml"
    for name, command in check_list:
        data["running"] = name
        _save(results_dir, data)
        if name == "tests":
            xml.unlink(missing_ok=True)  # never read an old report again
        code, note = _run_one(command, timeout)
        names = []
        if name == "tests":
            names = failed_tests(xml)
            xml.unlink(missing_ok=True)
        data["checks"].append({"name": name, "passed": code == 0, "failed_tests": note + names})
    data["running"] = ""
    data["finished"] = True
    _save(results_dir, data)
    return data


def _is_due(results_dir, now):
    """Say whether a run is due: none yet, unreadable, in the future, or 36 or more hours old.

    The task wakes daily (a daily Windows task catches up a missed day; an every-second-day one
    did not on 2026-11-21) and this keeps the real runs to every second day. A run still going
    began under 36 hours ago, so a second one never starts beside it.
    """
    try:
        data = json.loads((Path(results_dir) / "last.json").read_text(encoding="utf-8"))
        started = datetime.fromisoformat(data["started"])
        if started.tzinfo is not None:
            started = started.astimezone().replace(tzinfo=None)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        return True
    if started > now:
        return True
    return now - started >= DUE_AFTER


def _when(started):
    """Write a start time as the date and military time, such as 2026-11-15 0300."""
    return started.strftime("%Y-%m-%d %H%M")


def _valid(data):
    """Say whether the results have exactly the shape a run writes."""
    if not isinstance(data, dict) or not isinstance(data.get("started"), str):
        return False
    if not isinstance(data.get("finished"), bool) or not isinstance(data.get("checks"), list):
        return False
    running, planned = data.get("running"), data.get("planned")
    if not isinstance(running, str) or not isinstance(planned, list):
        return False
    for check in data["checks"]:
        if not isinstance(check, dict) or not isinstance(check.get("name"), str):
            return False
        if not check["name"] or not isinstance(check.get("passed"), bool):
            return False
        names = check.get("failed_tests", [])
        if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
            return False
        if check["passed"] and names:
            return False
    if data["finished"]:  # a finished run did every check it planned, and is running nothing
        done = [c["name"] for c in data["checks"]]
        return bool(done) and done == planned and not running
    return True


def _broken_text(checks_done):
    """Return the broken checks with up to ``NAMES_SHOWN`` failed test names each, or ""."""
    parts = []
    for check in checks_done:
        if check["passed"]:
            continue
        names = check.get("failed_tests") or []
        part = check["name"]
        if names:
            more = len(names) - NAMES_SHOWN
            part += " (" + ", ".join(names[:NAMES_SHOWN])
            part += f", and {more} more)" if more > 0 else ")"
        parts.append(part)
    return "; ".join(parts)


def report_text(data, now, path=RESULTS_DIR / "last.json"):
    """Return the plain message for the owner, or "" when every check passed in the last 3 days."""
    if data is None:
        return "The health check has not run yet."
    unreadable = f"The health check's results cannot be read ({path})."
    if not _valid(data):
        return unreadable
    try:
        started = datetime.fromisoformat(data["started"])
    except ValueError:
        return unreadable
    if started.tzinfo is not None:
        started = started.astimezone().replace(tzinfo=None)
    if started > now + timedelta(days=1):
        return unreadable
    broken = _broken_text(data["checks"])
    if not data["finished"]:
        if now - started < STILL_RUNNING:
            return (
                f"The health check is running and has found these broken: {broken}."
                if broken
                else ""
            )
        text = f"The health check started {_when(started)} did not finish"
        if data.get("running"):
            text += f"; it stopped in the {data['running']} check"
        return text + (f". Broken before it stopped: {broken}." if broken else ".")
    if now - started > STALE_AFTER:
        return f"The health check has not run since {_when(started)}."
    if not broken:
        return ""
    return f"The health check on {_when(started)} found these broken: {broken}."


def node_id(name):
    """Turn a failed test's report name into the name pytest runs it by, or None if unknown."""
    head, bracket, params = name.partition("[")
    parts = head.split(".")
    for i in range(1, len(parts)):
        if Path(ROOT, *parts[:i]).with_suffix(".py").is_file():
            return (
                "/".join(parts[:i])
                + ".py"
                + "".join("::" + p for p in parts[i:])
                + bracket
                + params
            )
    return None


def _look_again(check, results_dir, rerun, timeout):
    """Run a failed check again; return it as it is now (passed, or with the tests still failing).

    Only what failed is run: the failed tests by name, or a failed style or document check whole.
    Anything it cannot run again, or cannot name, is left as it was, so it is still shown.
    """
    names = check.get("failed_tests") or []
    if check["name"] == "tests":
        ids = [node_id(n) for n in names]
        if not names or len(names) > MAX_RECHECK_NAMES or None in ids:
            return check
        xml = Path(results_dir) / "recheck.xml"
        xml.unlink(missing_ok=True)
        command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
        code, note = rerun(console_python(command + [f"--junitxml={xml}", *ids]), timeout)
        failing = failed_tests(xml)
        xml.unlink(missing_ok=True)
        if code == 0 and not note:
            return {**check, "passed": True, "failed_tests": []}
        still = [n for n in names if n in failing]
        return {**check, "failed_tests": still or names}
    command = dict(checks(results_dir)).get(check["name"])
    if command is None:
        return check
    code, note = rerun(command, timeout)
    if code == 0 and not note:
        return {**check, "passed": True, "failed_tests": []}
    return check


def _look_again_at_failures(data, results_dir, rerun):
    """Run again each failed check of a finished run and keep what is fixed out of the results.

    A failure that is fixed is not shown again; one that is not fixed is. The results file is
    updated, so the same fix is not looked at twice. The whole look takes at most RECHECK_BUDGET
    seconds; what it has not reached, and anything that goes wrong here, stays shown.
    """
    changed = False
    deadline = time.monotonic() + RECHECK_BUDGET
    for i, check in enumerate(data["checks"]):
        if check["passed"]:
            continue
        left = int(deadline - time.monotonic())
        if left < 1:
            break  # out of time: what is left is shown as it was
        try:
            now = _look_again(check, results_dir, rerun, left)
        except Exception:  # noqa: BLE001  not looked at again, so it is still shown
            continue
        if now != check:
            data["checks"][i] = now
            changed = True
    if changed:
        try:
            _save(results_dir, data)
        except OSError:
            pass
    return data


def _report(stdout, results_dir, now, rerun=_run_one):
    """Print the SessionStart hook's answer: the message for the owner, or nothing. Never fails."""
    path = Path(results_dir) / "last.json"
    try:
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
            if data is None and path.exists():
                data = "damaged"  # a file holding null is not a missing file
        except (OSError, ValueError):
            data = "damaged"
        if isinstance(data, dict) and _valid(data) and data["finished"]:
            data = _look_again_at_failures(data, results_dir, rerun)
        text = report_text(data, now or datetime.now(), path)
    except Exception:  # noqa: BLE001  shown, never hidden, and the session goes on
        text = f"The health check's results cannot be read ({path})."
    if text:
        try:
            context = f"Show the owner this at the start of the session, in plain words: {text}"
            out = {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": context,
                }
            }
            stdout.write(json.dumps(out))
        except Exception:  # noqa: BLE001  the hook must never break a session
            pass
    return 0


def _ps_quote(text):
    """Quote text for PowerShell in single quotes."""
    return "'" + str(text).replace("'", "''") + "'"


def _pythonw():
    """Return the windowless Python beside this one."""
    return Path(sys.executable).with_name("pythonw.exe")


def task_script():
    """Return the PowerShell that adds the task, every 2 days (replaces an older copy)."""
    script = Path(__file__).resolve()
    return _remove_task_ps(OLD_TASK_NAMES) + (
        f"$a = New-ScheduledTaskAction -Execute {_ps_quote(_pythonw())}"
        f" -Argument {_ps_quote(f'-I "{script}" run-if-due')}"
        f" -WorkingDirectory {_ps_quote(ROOT)}; "
        f"$t = New-ScheduledTaskTrigger -Daily -DaysInterval {TASK_EVERY_DAYS} -At {TASK_TIME}; "
        # local time with no offset, so summer time does not move the run an hour later
        f"$t.StartBoundary = (Get-Date '{TASK_TIME}').ToString('s'); "
        "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries"
        " -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2); "
        f"Register-ScheduledTask -TaskName {_ps_quote(TASK_NAME)} -Action $a -Trigger $t"
        " -Settings $s -Force | Out-Null"
    )


def _remove_task_ps(names):
    """Return PowerShell that removes each named task if present; a failed removal stops it."""
    out = ""
    for task in names:
        name = _ps_quote(task)
        out += (
            f"if (Get-ScheduledTask -TaskName {name} -ErrorAction SilentlyContinue)"
            f" {{ Unregister-ScheduledTask -TaskName {name} -Confirm:$false -ErrorAction Stop }}; "
        )
    return out


def untask_script():
    """Return the PowerShell that takes the task out, under either name; fine if already gone."""
    # a failed removal stops the script before "exit 0", so it fails loudly
    return _remove_task_ps((TASK_NAME, *OLD_TASK_NAMES)) + "exit 0"


def start_script():
    """Return the PowerShell that starts the task once now, so results are there at once."""
    return f"Start-ScheduledTask -TaskName {_ps_quote(TASK_NAME)}"


def _powershell(script):
    """Run a line of PowerShell and fail loudly if it fails."""
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", script], check=True)


def _hook_command():
    """Return the shell line Claude Code runs at session start."""
    return f'"{Path(sys.executable).as_posix()}" -I "{Path(__file__).resolve().as_posix()}" report'


def _is_ours(hook):
    """Say whether one hook entry runs this very script (not another file of the same name)."""
    if not isinstance(hook, dict):
        return False
    return Path(__file__).resolve().as_posix().lower() in str(hook.get("command", "")).lower()


def _new_settings(settings, add):
    """Return the settings with this hook added or removed, and whether anything changed.

    Only groups that hold this hook are touched; every other group is kept exactly as it is.
    """
    hooks = settings.get("hooks", {})
    if not isinstance(hooks, dict) or not isinstance(hooks.get("SessionStart", []), list):
        raise ValueError("its hooks are not in the expected shape")
    groups, changed = [], False
    for group in hooks.get("SessionStart", []):
        inner = group.get("hooks") if isinstance(group, dict) else None
        if isinstance(inner, list) and any(_is_ours(h) for h in inner):
            changed = True
            kept = [h for h in inner if not _is_ours(h)]
            if kept:
                groups.append({**group, "hooks": kept})
        else:
            groups.append(group)
    if add:
        # "startup" only: the message is not repeated after a compact, a resume or a clear
        groups.append(
            {"matcher": "startup", "hooks": [{"type": "command", "command": _hook_command()}]}
        )
        changed = True
    if changed:
        hooks = settings.setdefault("hooks", hooks)
        if groups:
            hooks["SessionStart"] = groups
        else:
            hooks.pop("SessionStart", None)
    return settings, changed


def _edit_settings(settings_file, add):
    """Add or remove the SessionStart hook; the first change keeps an exact copy of the file.

    A settings file that cannot be read raises ValueError with a plain reason, before any change.
    """
    path = Path(settings_file)
    if not path.exists() and not add:
        return
    try:
        settings = json.loads(path.read_bytes().decode("utf-8-sig")) if path.exists() else {}
    except (UnicodeDecodeError, ValueError):
        raise ValueError(f"{path} cannot be read as settings; nothing changed") from None
    if not isinstance(settings, dict):
        raise ValueError(f"{path} is not a settings object; nothing changed")
    try:
        settings, changed = _new_settings(settings, add)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}; nothing changed") from None
    if not changed:
        return
    new = json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
    backup = path.with_name(path.name + SETTINGS_BACKUP_SUFFIX)
    if path.exists() and not backup.exists():
        backup.write_bytes(path.read_bytes())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")


def main(
    argv, stdout=None, results_dir=None, now=None, settings_file=None, shell=None, rerun=None
):
    """Run one command (run, report, list, install, uninstall); return the exit code."""
    results_dir = results_dir or RESULTS_DIR
    stdout = stdout or sys.stdout
    command = argv[0] if argv else "report"
    if command == "run":
        data = run(lambda: checks(results_dir), results_dir)
        return 0 if all(c["passed"] for c in data["checks"]) else 1
    if command == "run-if-due":
        if not _is_due(results_dir, now or datetime.now()):
            return 0
        data = run(lambda: checks(results_dir), results_dir)
        return 0 if all(c["passed"] for c in data["checks"]) else 1
    if command == "report":
        return _report(stdout, results_dir, now, rerun or _run_one)
    if command == "list":
        for name, check in checks(results_dir):
            stdout.write(f"{name}: {' '.join(check)}\n")
        return 0
    if command in ("install", "uninstall"):
        shell = shell or _powershell
        settings_file = settings_file or SETTINGS_FILE
        if command == "install":
            if shell is _powershell and not _pythonw().exists():
                print(f"No windowless Python at {_pythonw()}; nothing changed.", file=sys.stderr)
                return 1
            try:
                _edit_settings(settings_file, True)  # first, so a bad settings file stops it all
            except ValueError as exc:
                print(str(exc), file=sys.stderr)
                return 1
            shell(task_script())
            shell(start_script())  # a first run now, so results are there at once
        else:
            shell(untask_script())
            _edit_settings(settings_file, False)
        print(f"{command}ed: the scheduled task and the session-start hook")
        return 0
    print("Commands: run, run-if-due, report, list, install, uninstall", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
