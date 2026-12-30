"""The Gemini Usage card: the Gemini app's plan limits from Google's page, and her own calls.

Requirements: docs/project/ai-section-spec.md (G3 to G8). The routes are in routes/hud.py. It
works as the Claude Usage card does (services/usage.py): gemini_usage_scrape.py, run by
request_gemini_scrape only when the card opens on numbers more than USAGE_STALE_SECONDS old,
writes gemini-limits.json; the menu's flag reads that file only and never starts a read. The
reader runs as its own program and holds the shared debug Chrome for its whole run, the wait for
the person's own Google sign-in included. The browser is hidden: when Google asks for a sign-in,
the reader ends and runs once more in a window on the person's screen, and the card says so. When
the script is not installed, the card says that and nothing starts.
"""

import asyncio
import logging
import os
import sys
import time
from types import SimpleNamespace

import settings
from services import chrome_debug, robot_check
from services.processes import kill_tree
from services.usage import ago_text, reset_time_text, since_text, time_text
from util import usage_tracker
from util.asynctasks import task_done
from util.jsonfile import read_json, write_json
from util.logutil import warn_once

log = logging.getLogger("assistant.gemini_usage")

LIMITS_FILE = settings.GEMINI_LIMITS_FILE
LIMITS_STALE_SECONDS = 2 * 3600  # older numbers are shown marked " (OLD)"
LIMIT_FLAG_PERCENT = 90  # the node is marked at or above this, as Claude Usage is
USAGE_STALE_SECONDS = 300  # the card asks for a new read on numbers older than this
SCRAPE_MIN_GAP = 300  # no new read starts within this long of the last start, even when it failed
SIGN_IN_WAIT_SECONDS = 300  # the reader's wait for your Google sign-in (gemini_usage_scrape.py)
SCRAPE_TIMEOUT = SIGN_IN_WAIT_SECONDS + 150  # one run; never cut off during the sign-in wait
# What the card says about a sign-in the reader could not wait for itself.
OPENING_NOTE = "Google asks you to sign in. The browser window is opening on your screen."
NOT_OPENED_NOTE = ("Google asks you to sign in, but the browser could not be opened on your "
                   "screen, so nothing was read.")
NOT_FINISHED_NOTE = "The sign-in was not finished, so nothing was read."

# the one read that may run, and when the last one started
_scrape = SimpleNamespace(task=None, last_start=0.0)


def _script():
    """The reader's path, read from settings each time (a test or a hand edit may move it)."""
    return settings.GEMINI_USAGE_SCRAPE_SCRIPT


OFF_NOTE = "Reading Google's usage page is switched off."


def missing_scrape_note():
    """The card's plain note when the reader script is not installed, or "" when it is."""
    script = _script()
    if os.path.isfile(script):
        return ""
    rel = os.path.relpath(script, settings.PROJECT_ROOT)
    return f"The Gemini usage reader {rel} is not installed, so Google's page is not read."


def _window(part):
    """Percent used and reset time of one saved window; a number not given is None."""
    part = part if isinstance(part, dict) else {}
    pct = part.get("used_percentage")
    pct = pct if isinstance(pct, (int, float)) and not isinstance(pct, bool) else None
    at = part.get("resets_at")
    resets = reset_time_text(at) if isinstance(at, (int, float)) else part.get("resets_text") or None
    return pct, resets


def _own():
    """Her own Gemini calls since the split day (usage_tracker), or None when unavailable."""
    try:
        split = (usage_tracker.stats() or {}).get("split") or {}
    except (OSError, ValueError, TypeError, AttributeError) as e:
        warn_once(log, "reading her Gemini calls", e)
        return None
    gemini = split.get("gemini")
    if not isinstance(gemini, dict):
        return None
    return {
        "turns": int(gemini.get("turns") or 0),
        "input_tokens": int(gemini.get("input_tokens") or 0),
        "output_tokens": int(gemini.get("output_tokens") or 0),
        "usd": float(gemini.get("usd") or 0.0),
        "since_label": f"since {since_text(split.get('since'))}",
    }


def _build():
    """The card's answer from the saved file, with no read started."""
    data = read_json(LIMITS_FILE, None)
    data = data if isinstance(data, dict) else {}
    epoch = data.get("updated_epoch")
    epoch = epoch if isinstance(epoch, (int, float)) and epoch > 0 else None
    age_seconds = max(0, int(time.time() - epoch)) if epoch else None
    session_pct, session_resets = _window(data.get("five_hour"))
    week_pct, week_resets = _window(data.get("seven_day"))
    problem = data.get("last_problem")
    why = str((problem.get("why") if isinstance(problem, dict) else "") or "")
    if "SignInNeeded" in why:  # the reader's own words, until the server has saved better ones
        why = OPENING_NOTE
    own = _own()
    return {
        "ok": True,
        "snapshot": {
            "session_pct": session_pct,
            "session_resets": session_resets,
            "week_pct": week_pct,
            "week_resets": week_resets,
        },
        "stale": " (OLD)" if (age_seconds or 0) > LIMITS_STALE_SECONDS else "",
        "age": f"Updated {time_text(epoch)} ({ago_text(age_seconds)})." if epoch else "Never read.",
        "age_seconds": age_seconds,
        "why": why,
        "own": own,
        "own_note": "" if own else usage_tracker.UNREAD_NOTE,
    }


def _limit_flag():
    """Which plan limits are at LIMIT_FLAG_PERCENT or more in the saved file.

    A limit whose reset time has passed no longer counts: the saved number describes a window
    that is over.
    """
    data = read_json(LIMITS_FILE, None)
    data = data if isinstance(data, dict) else {}
    now = time.time()
    hot, top = [], None
    for key, name in (("five_hour", "session"), ("seven_day", "week")):
        part = data.get(key) if isinstance(data.get(key), dict) else {}
        pct, reset = part.get("used_percentage"), part.get("resets_at")
        over = isinstance(reset, (int, float)) and reset < now
        if isinstance(pct, (int, float)) and pct >= LIMIT_FLAG_PERCENT and not over:
            hot.append(name)
            top = int(pct) if top is None else max(top, int(pct))
    return {"ok": True, "hot": hot, "pct": top}


async def gemini_limit_flag_answer():
    """The /api/gemini-limit-flag answer. It reads the saved file only and never starts a read."""
    try:
        return await asyncio.to_thread(_limit_flag)
    except (OSError, ValueError, TypeError, AttributeError) as e:
        warn_once(log, "gemini limit flag", e)
        return {"ok": False, "hot": []}


async def gemini_usage_answer():
    """The /api/gemini-usage answer: the saved numbers, and a new read when they are old (G4)."""
    try:
        result = await asyncio.to_thread(_build)
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as e:
        warn_once(log, "gemini usage", e)
        return {"ok": False, "note": f"Gemini usage unavailable ({type(e).__name__})."}
    missing = missing_scrape_note()
    if missing:  # no reader: show what was saved before, say why nothing is read, start nothing
        result["why"] = result["why"] or missing
        return result
    if not settings.GEMINI_PAGE_READ:  # switched off in settings: start nothing
        result["why"] = OFF_NOTE
        return result
    age = result.get("age_seconds")
    if (age is None or age >= USAGE_STALE_SECONDS) and request_gemini_scrape():
        result["refreshing"] = True
    return result


def _saved():
    """The saved file's data; empty when there is none."""
    data = read_json(LIMITS_FILE, None)
    return data if isinstance(data, dict) else {}


def _say_why(why):
    """Save why nothing was read, for the card; the old numbers stay."""
    try:
        write_json(LIMITS_FILE, {**_saved(), "last_problem": {"why": why, "epoch": time.time()}})
    except OSError as e:
        warn_once(log, "saving why Google's page was not read", e)


async def _scrape_once():
    """Read Google's page; when it asks for a sign-in, once more in a window on his screen."""
    shown = []  # for each run, whether it was in that window

    async def one_run():
        shown.append(chrome_debug.may_use_shown())
        if await _run_reader(shown[-1]):
            # At once: the reader saved words for programmers, and the card shows what is saved.
            await asyncio.to_thread(_say_why, OPENING_NOTE)
            robot_check.person_needed("Google")

    state = SimpleNamespace(running=False, last_run=0.0)  # request_gemini_scrape() has its own
    try:
        await robot_check.read_with_person(one_run, state, tell=False)
    finally:
        # Still there: no read has ended after it with an answer or a reason of its own.
        problem = _saved().get("last_problem")
        if isinstance(problem, dict) and problem.get("why") == OPENING_NOTE:
            _say_why(NOT_FINISHED_NOTE if any(shown) else NOT_OPENED_NOTE)


async def _run_reader(on_screen):
    """One run of gemini_usage_scrape.py as its own program, holding the debug Chrome.

    `on_screen`: the run may use the window on the person's screen. True when the reader says, in
    a line anywhere in its output, that Google asks for a sign-in.
    """
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    env["ASSISTANT_PROJECT_ROOT"] = settings.PROJECT_ROOT
    if on_screen:
        env[chrome_debug.SHOWN_ENV] = "1"
    script = _script()
    proc = None
    # the idle close leaves Chrome alone until the read, the sign-in wait included, is over
    with chrome_debug.in_use():
        try:
            await asyncio.to_thread(chrome_debug.ensure_running)
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                script,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=os.path.dirname(script),
                env=env,
            )
            out, _ = await asyncio.wait_for(proc.communicate(), SCRAPE_TIMEOUT)
            lines = (out or b"").decode("utf-8", "replace").strip().splitlines() or [""]
            print(f"[Gemini Usage] read exit {proc.returncode}: {lines[-1][:80]}", flush=True)
            return any(line.strip() == robot_check.SIGN_IN_MARK for line in lines)
        except asyncio.TimeoutError:
            print(f"[Gemini Usage] read hung for {SCRAPE_TIMEOUT} s; stopped", flush=True)
            if proc is not None:
                await asyncio.to_thread(kill_tree, proc.pid)
        except asyncio.CancelledError:
            if proc is not None and proc.returncode is None:
                kill_tree(proc.pid)
            raise
        except OSError as e:  # script or interpreter not startable
            warn_once(log, "gemini usage read", e)
    return False


def running_read():
    """The task of the read that runs now, or None. The app's stop cancels it."""
    task = _scrape.task
    return task if task is not None and not task.done() else None


def request_gemini_scrape():
    """True while a read runs or has just been started for the card; False when none may start."""
    if running_read():
        return True
    if not settings.GEMINI_PAGE_READ or missing_scrape_note():
        return False
    if time.time() - _scrape.last_start < SCRAPE_MIN_GAP:
        return False
    _scrape.last_start = time.time()
    task = asyncio.create_task(_scrape_once(), name="gemini-usage-read")
    task.add_done_callback(task_done)
    _scrape.task = task
    return True
