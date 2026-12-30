"""Install a found Python security fix safely, or put every saved version back (CL-051).

The package list is saved first, every dependent is checked, and the packages and her own
tests are checked after the install. An install that a real stop cut off is put back at her
next start (CL-125).
"""

import logging
import os
import re
import subprocess
import sys
from datetime import datetime
from importlib import metadata

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

import settings
from services import patch_notice, patch_versions
from util.jsonfile import read_json, write_json

log = logging.getLogger("assistant.patch_check")

PIP_TIMEOUT_SECONDS = 600


def run_pip(args):
    """Run one pip command in this program's own environment: (exit code, its output). Tests
    replace this."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip", *args],
            capture_output=True,
            text=True,
            timeout=PIP_TIMEOUT_SECONDS,
        )
    except Exception as e:
        return 1, f"pip could not run ({type(e).__name__})"
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


SMOKE_CODE = "import uvicorn, server, app"  # the app's own modules, as a fresh start imports them


def smoke_check():
    """Judge an update on a copy that ships no tests: (passed, the last line it printed).

    pip check has already passed; here the updated packages must let the app's own modules
    import cleanly in a fresh process. Importing app.py and server.py starts nothing.
    """
    try:
        proc = subprocess.run(
            [sys.executable, "-c", SMOKE_CODE],
            cwd=settings.PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=settings.PATCH_TEST_TIMEOUT_SECONDS,
        )
    except Exception as e:
        return False, f"the smoke check could not run ({type(e).__name__})"
    if proc.returncode == 0:
        return True, "the app's own modules import cleanly"
    lines = [ln for ln in (proc.stderr or proc.stdout or "").splitlines() if ln.strip()]
    return False, (lines[-1] if lines else "the app's own modules did not import")


def run_tests():
    """Judge an update: the whole test suite when the copy has one, else a smoke check
    (a packaged copy ships no tests, so pytest would refuse every update)."""
    if not os.path.isdir(os.path.join(settings.PROJECT_ROOT, "tests")):
        return smoke_check()
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"],
            cwd=settings.PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=settings.PATCH_TEST_TIMEOUT_SECONDS,
        )
    except Exception as e:
        return False, f"the tests could not run ({type(e).__name__})"
    lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip()]
    return proc.returncode == 0, (lines[-1] if lines else "no test output")


def installed_requirements():
    """Every requirement every installed package states: [(package name, Requirement)]. Tests
    replace this."""
    found = []
    for dist in metadata.distributions():
        name = dist.metadata["Name"] or "?"
        for text in dist.requires or []:
            try:
                found.append((name, Requirement(text)))
            except Exception:  # a requirement line pip itself could not read is not ours to judge
                continue
    return found


def _closes(candidate, fixes):
    """True when `candidate` closes a hole whose fixed versions are `fixes`: it is at or past that
    hole's fix on its own release line (major.minor), or past every fix the hole has. 2.0.3 does
    not close a hole fixed in 1.26.19 and 2.0.7."""
    if not fixes or candidate < fixes[0]:
        return False
    if candidate >= fixes[-1]:
        return True
    below = [f for f in fixes if f <= candidate]
    return below[-1].release[:2] == candidate.release[:2]


def choose_target(installed, fixes_by_vuln):
    """The smallest published fix newer than the one installed that closes every known hole, or
    None when there is none. A package stays on its own line (1.26 not 2.0) unless only a newer
    line closes every hole (CL-125)."""
    current = patch_versions.parse_version(installed)
    if current is None or not fixes_by_vuln:
        return None
    holes = [
        sorted(v for v in (patch_versions.parse_version(x) for x in fixes) if v is not None)
        for fixes in fixes_by_vuln
    ]
    candidates = sorted({v for fixes in holes for v in fixes if v > current})
    for candidate in candidates:
        if all(_closes(candidate, fixes) for fixes in holes):
            return str(candidate)
    return None


def dependent_conflicts(targets, requirements):
    """{package: why} for each target that an installed package forbids at that version. `targets`
    is {name: version}."""
    wanted = {canonicalize_name(n): (n, v) for n, v in targets.items()}
    conflicts = {}
    for dependent, req in requirements:
        key = canonicalize_name(req.name)
        if key not in wanted:
            continue
        if req.marker is not None and not req.marker.evaluate({"extra": ""}):
            continue
        name, version = wanted[key]
        if not req.specifier.contains(version, prereleases=True):
            conflicts.setdefault(name, f"{dependent} needs {name} {req.specifier}, not {version}")
    return conflicts


def _constraint_lines(frozen, target_names):
    """The saved package list as pins for every package except the ones being updated (pip
    constraints allow only name==version)."""
    skip = {canonicalize_name(n) for n in target_names}
    keep = []
    for line in frozen.splitlines():
        if "==" not in line or line.startswith("-") or " @ " in line:
            continue
        if canonicalize_name(line.split("==")[0].strip()) not in skip:
            keep.append(line.strip())
    return "\n".join(keep) + "\n"


# the browser the backup web search opens
PLAYWRIGHT_INSTALL = ["-m", "playwright", "install", "chromium"]


def playwright_browser():
    """After the playwright package changed: download the Chromium build it needs (Setup did this
    for the version it installed). Never raises; returns one plain line for the log."""
    try:
        proc = subprocess.run(
            [sys.executable, *PLAYWRIGHT_INSTALL],
            capture_output=True,
            text=True,
            timeout=PIP_TIMEOUT_SECONDS,
        )
        preload = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "util", "no-ipv6.js"
        )
        # IPv6 first, then give up: try IPv4 only
        if proc.returncode != 0 and os.path.isfile(preload):
            require = '--require "' + preload.replace(os.sep, "/") + '"'
            node = " ".join(x for x in (os.environ.get("NODE_OPTIONS", ""), require) if x)
            proc = subprocess.run(
                [sys.executable, *PLAYWRIGHT_INSTALL],
                capture_output=True,
                text=True,
                timeout=PIP_TIMEOUT_SECONDS,
                env={**os.environ, "NODE_OPTIONS": node},
            )
    except Exception as e:
        line = f"the web search's browser could not be downloaded ({type(e).__name__})"
    else:
        line = (
            "the web search's browser is ready"
            if proc.returncode == 0
            else "the web search's browser could not be downloaded"
        )
    print(f"  Updates: {line}", flush=True)
    return line


def apply_python_updates(findings):
    """Install the fixes for `findings`, safely. Saves the package list first, checks every
    dependent, installs, checks the packages against each other, runs her tests, and puts every
    saved version back if anything fails. {"updated": [{"name", "old", "new"}], "blocked":
    [{"name", "reason"}], "rolled_back", "rollback_failed", "tests_passed", "detail"}"""
    result = {
        "updated": [],
        "blocked": [],
        "rolled_back": False,
        "rollback_failed": False,
        "tests_passed": None,
        "detail": "",
    }
    if not findings:
        return result
    code, frozen = run_pip(["freeze", "--all"])
    if code != 0:
        result["detail"] = "I could not save the package list, so I changed nothing."
        return result
    os.makedirs(settings.PATCH_SNAPSHOT_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    snapshot = os.path.join(settings.PATCH_SNAPSHOT_DIR, f"packages-{stamp}.txt")
    write_saved_list(snapshot, frozen)

    targets, old = {}, {}
    for item in findings:
        name = item.get("name", "?")
        target = choose_target(item.get("installed"), item.get("fixes_by_vuln") or [])
        if target is None:
            result["blocked"].append(
                {"name": name, "reason": "no fixed version is published that is newer than yours"}
            )
        else:
            targets[name], old[name] = target, item.get("installed")
    for name, why in dependent_conflicts(targets, installed_requirements()).items():
        result["blocked"].append({"name": name, "reason": why})
        targets.pop(name, None)
    if not targets:
        return result

    constraints = os.path.join(settings.PATCH_SNAPSHOT_DIR, f"constraints-{stamp}.txt")
    with open(constraints, "w", encoding="utf-8", newline="") as f:
        f.write(_constraint_lines(frozen, targets))
    specs = [f"{n}=={v}" for n, v in targets.items()]
    code, out = run_pip(["install", "--dry-run", "-c", constraints, *specs])
    # the fix needs another package to change, or cannot be resolved: install nothing
    if code != 0:
        for name in targets:
            result["blocked"].append(
                {"name": name, "reason": "pip could not fit it with the other installed packages"}
            )
        return result

    # an environment already at odds with itself must not blame the update
    baseline_ok = run_pip(["check"])[0] == 0
    # CL-125: a real stop from here on is put back at her next start
    _write_install_marker(snapshot)
    try:  # CL-125: an error raised partway is a failure too, and is put back like one
        code, out = run_pip(["install", "-c", constraints, *specs])
        healthy = code == 0
        if healthy:
            healthy = run_pip(["check"])[0] == 0 or not baseline_ok
            if healthy:
                passed, last_line = run_tests()
                result["tests_passed"] = passed
                result["detail"] = last_line
                healthy = passed
    except Exception as e:
        log.warning("the update failed partway; putting the saved versions back", exc_info=True)
        result["detail"] = f"the update failed partway ({type(e).__name__})"
        healthy = False
    if healthy:
        _drop_install_marker()
        result["updated"] = [{"name": n, "old": old[n], "new": v} for n, v in targets.items()]
        # a new playwright wants its own browser build
        if any(n.lower() == "playwright" for n in targets):
            result["browser"] = playwright_browser()
        return result

    problem = saved_list_problem(snapshot)
    if problem:  # never act on such a list: it would uninstall every package it does not pin
        result["detail"] = (
            f"the saved package list {problem}, so nothing was put back ({snapshot})"
        )
        result["rollback_failed"] = True
    elif put_back_python(frozen, snapshot) and (run_pip(["check"])[0] == 0 or not baseline_ok):
        _drop_install_marker()
        result["rolled_back"] = True
    else:  # the marker stays, so her next start tries the put-back again
        result["rollback_failed"] = True
    return result


SAVED_LIST_END = "# end of saved list: {} packages"  # a comment line: pip install -r skips it
_SAVED_LIST_END_PATTERN = re.compile(r"^# end of saved list: (\d+) packages$")


def write_saved_list(path, frozen):
    """Write the package list in one safe step (a temp file renamed into place), closed by a line
    that says how many packages it holds, so a list cut short can be told from a whole one
    (CL-125)."""
    lines = [ln.strip() for ln in frozen.splitlines() if ln.strip() and not ln.startswith("#")]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(lines + [SAVED_LIST_END.format(len(lines))]) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read_saved_list(path):
    """The saved list's text when it is whole (its closing line is there and its count matches),
    else None."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, TypeError, ValueError):
        return None
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    end = _SAVED_LIST_END_PATTERN.match(lines[-1]) if lines else None
    if end is None:
        return None
    packages = [ln for ln in lines[:-1] if not ln.startswith("#")]
    # a list of no packages would make a put-back uninstall every package there is
    if not packages:
        return None
    return text if len(packages) == int(end.group(1)) else None


def saved_list_problem(path):
    """Say why a put-back must not use the saved list at `path`, or give None when it is safe to
    use.

    A list that is not whole, or that pins no package version, would make a put-back uninstall
    every package it leaves out, so either one is refused untouched."""
    text = read_saved_list(path)
    if text is None:
        return "is not whole"
    if not _pins(text):
        return "pins no package version"
    return None


def install_marker_path():
    """The "install under way" marker: present from just before pip installs until it is done or
    put back."""
    return os.path.join(settings.PATCH_SNAPSHOT_DIR, "install-under-way.json")


def _write_install_marker(snapshot):
    write_json(
        install_marker_path(),
        {"snapshot": snapshot, "at": datetime.now().isoformat(timespec="seconds")},
    )


def _drop_install_marker():
    try:
        os.remove(install_marker_path())
    except FileNotFoundError:
        pass


def put_back_stopped_install():
    """At her start: an install that a real stop (STOP, restart, power cut) cut off left its
    marker, so put the saved package list back and keep a notice. None when no install was under
    way. {"rolled_back", "rollback_failed", "detail"}."""
    path = install_marker_path()
    if not os.path.exists(path):
        return None
    damaged = object()
    marker = read_json(path, damaged)
    snapshot = marker.get("snapshot") if isinstance(marker, dict) else None
    frozen = read_saved_list(snapshot) if isinstance(snapshot, str) else None
    problem = saved_list_problem(snapshot) if isinstance(snapshot, str) else None
    # the marker itself cannot be read: say so, change nothing, keep it
    if not isinstance(snapshot, str):
        ok = False
        result = {
            "rolled_back": False,
            "rollback_failed": True,
            "detail": f"the marker is damaged ({path})",
        }
        spoken = (
            "A security update was stopped partway and its record is damaged, so I "
            "changed nothing. Please look at it."
        )
    elif problem:  # never act on such a list: it would uninstall every package it does not pin
        ok = False
        result = {
            "rolled_back": False,
            "rollback_failed": True,
            "detail": f"the saved list {problem} ({snapshot})",
        }
        spoken = (
            f"A security update was stopped partway and the saved list {problem}, so I "
            "changed nothing. "
            "Please look."
        )
    else:
        ok = put_back_python(frozen, snapshot)
        result = {
            "rolled_back": ok,
            "rollback_failed": not ok,
            "detail": f"saved list: {snapshot}",
        }
        if ok:
            spoken = (
                "A security update was stopped partway, so I put the saved package versions back."
            )
        else:
            spoken = (
                "A security update was stopped partway and I could not put the saved "
                "versions back. Please look at it."
            )
    if ok:
        _drop_install_marker()
    patch_notice.save_notice({"spoken": spoken, "detail": f"Stopped update. {result['detail']}"})
    patch_notice.record_update({"stopped_install": result}, None)
    return result


def _pins(frozen):
    """{canonical name: version} for every name==version line of a pip freeze."""
    pins = {}
    for line in frozen.splitlines():
        if "==" in line and not line.startswith("-") and " @ " not in line:
            name, version = line.split("==", 1)
            pins[canonicalize_name(name.strip())] = version.strip()
    return pins


def put_back_python(frozen, snapshot):
    """Put every saved version back and remove any package the update brought in (CL-125: nothing
    half-installed is left). True only when the package list matches the saved one again. A saved
    list that is not whole is refused untouched."""
    if saved_list_problem(snapshot):
        return False
    try:
        if run_pip(["install", "--no-deps", "-r", snapshot])[0] != 0:
            return False
        code, now = run_pip(["freeze", "--all"])
        if code != 0:
            return False
        saved = _pins(frozen)
        extra = sorted(set(_pins(now)) - set(saved))
        if extra:
            if run_pip(["uninstall", "-y", *extra])[0] != 0:
                return False
            code, now = run_pip(["freeze", "--all"])
            if code != 0:
                return False
        return _pins(now) == saved
    except Exception:
        log.warning("putting the saved package versions back failed", exc_info=True)
        return False
