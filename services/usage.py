"""The Claude usage card (claude.ai limits scraped into claude-limits.json, plus this app's own API spend) and the live
log-tail cards. The routes are in routes/hud.py.
Plan limits, credits and monthly spend are LIVE: claude_usage_scrape.py (started by request_usage_scrape when the card
opens on an old snapshot) writes claude-limits.json. The script lives in the install's tools folder
(settings.USAGE_SCRAPE_SCRIPT); when it is not there, the card says so in plain words and nothing is started."""

import asyncio
import logging
import os
import re
import sys
import time
from datetime import datetime

from services import chrome_debug
from appstate import usage_scrape
from util import clock_style, usage_tracker
from services.processes import kill_tree
import settings
from settings import LIMITS_FILE, PROJECT_ROOT, USAGE_SCRAPE_SCRIPT
from util.asynctasks import task_done
from util.jsonfile import read_json
from util.logutil import warn_once

log = logging.getLogger("assistant.usage")

LIMITS_STALE_SECONDS = 2 * 3600
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
LIMIT_FLAG_PERCENT = 90  # the Claude Usage node is marked on Home and in its section at or above this, for the session or the week


def time_text(epoch):
    """The time of day of a saved moment, on the chosen clock."""
    return clock_style.clock(datetime.fromtimestamp(epoch), strip_zero=True)


def reset_time_text(epoch):
    """Local reset time in military time: '0600' when it is today, 'Sun 1200' for a later day."""
    try:
        t = datetime.fromtimestamp(float(epoch))
    except (TypeError, ValueError, OSError):
        return None
    clock = clock_style.clock(t, strip_zero=True)
    return clock if t.date() == datetime.now().date() else t.strftime("%a ") + clock


def ago_text(seconds):
    """How long ago, in words: 'just now', '5 min ago', '2 h ago'."""
    if seconds < 60:
        return "just now"
    if seconds < 5400:
        return "%d min ago" % (seconds // 60)
    return "%d h ago" % (seconds // 3600)


def tail_lines(path, n=20, max_bytes=65536):
    """The last n lines of a text file, read from the end so a large log is never loaded whole. None if unreadable."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - max_bytes))
            data = f.read()
    except OSError:
        return None
    lines = data.decode("utf-8", errors="replace").splitlines()
    if size > max_bytes and lines:
        lines = lines[1:]  # the first line may have been cut in half
    return lines[-n:]


def since_text(day):
    """'Nov 25, 2026' for '2026-11-25' (the split day of the saved usage), or the text as it is."""
    try:
        d = datetime.strptime(str(day), "%Y-%m-%d")
    except ValueError:
        return str(day)
    return f"{d:%b} {d.day}, {d.year}"


def _split():
    """usage_tracker's split (Claude and Gemini apart since its day), or None if unavailable."""
    try:
        split = (usage_tracker.stats() or {}).get("split")
        return split if isinstance(split, dict) else None
    except (OSError, ValueError, TypeError, AttributeError) as e:
        warn_once(log, "reading the API spend", e)
        return None


def _api_spend():
    """(usd, turns) of Claude alone since the split day, measured locally by usage_tracker.

    None if unavailable. Moved here from knowledge_galaxy.py when the galaxy pipeline was deleted
    (review row 6, #34). Since the AI section job (spec G10) it counts Claude only: the older
    total, Claude and Gemini together, is _api_before().
    """
    claude = (_split() or {}).get("claude") or {}
    if claude.get("usd") is None:
        return None
    try:
        return float(claude["usd"]), int(claude.get("turns") or 0)
    except (ValueError, TypeError) as e:
        warn_once(log, "reading the API spend", e)
        return None


def _api_before(split):
    """The total saved before the split day (Claude and Gemini together), or None."""
    before = (split or {}).get("before")
    if not isinstance(before, dict) or before.get("usd") is None:
        return None
    label = f"Before {since_text(split.get('since'))}, Claude and Gemini together"
    return {"usd": float(before["usd"]), "turns": int(before.get("turns") or 0), "label": label}


def missing_scrape_note():
    """The card's plain note when the usage reader script is not installed, or "" when it is."""
    if os.path.isfile(USAGE_SCRAPE_SCRIPT):
        return ""
    rel = os.path.relpath(USAGE_SCRAPE_SCRIPT, PROJECT_ROOT)
    return f"The usage reader {rel} is not installed, so there is no usage data to show."


def _build_usage():
    split = _split()
    api = _api_spend()
    data = read_json(LIMITS_FILE, None)
    if not data:
        return {"ok": False, "note": "No usage data yet - the scraper has not run successfully."}
    epoch = data.get("updated_epoch") or 0
    age_seconds = max(0, int(time.time() - epoch)) if epoch else None
    stale = " (OLD)" if (age_seconds is not None and age_seconds > LIMITS_STALE_SECONDS) else ""
    five = data.get("five_hour") or {}
    week = data.get("seven_day") or {}
    fable = data.get("fable") or {}
    snapshot = {
        "session_pct": five.get("used_percentage"),
        "session_resets": reset_time_text(five.get("resets_at")) if five.get("resets_at") else None,
        "week_pct": week.get("used_percentage"),
        "week_resets": reset_time_text(week.get("resets_at")) if week.get("resets_at") else None,
        "fable_pct": fable.get("used_percentage"),
        "fable_resets": reset_time_text(fable.get("resets_at")) if fable.get("resets_at") else None,
        "pace_warning": data.get("pace_warning"),
        "limit_resets_text": data.get("limit_resets_text"),
        "cloud_credit": data.get("cloud_credit") or {},
        "usage_credits_remaining": data.get("usage_credits_remaining"),
        "monthly_spend": data.get("monthly_spend") or {},
        "product_usage": data.get("product_usage") or {},
    }
    age_text = ("Updated %s (%s)." % (time_text(epoch), ago_text(age_seconds))) if epoch else "Never updated."
    return {
        "ok": True,
        "snapshot": snapshot,
        "stale": stale,
        "age": age_text,
        "age_seconds": age_seconds,
        "api": {"usd": api[0], "turns": api[1]} if api else None,
        "api_since_label": f"since {since_text(split['since'])}" if split else "",
        "api_before": _api_before(split),
    }


def _limit_flag():
    """Which plan limits (session, week) are at LIMIT_FLAG_PERCENT or more in the saved snapshot. A limit whose reset time has
    passed no longer counts: the saved number describes a window that is over."""
    data = read_json(LIMITS_FILE, None) or {}
    now = time.time()
    hot = []
    top = None  # the highest percentage among the limits that count, shown beside Claude in the menu
    for key, name in (("five_hour", "session"), ("seven_day", "week")):
        part = data.get(key) or {}
        pct = part.get("used_percentage")
        reset = part.get("resets_at")
        if isinstance(pct, (int, float)) and pct >= LIMIT_FLAG_PERCENT and not (isinstance(reset, (int, float)) and reset < now):
            hot.append(name)
            top = int(pct) if top is None else max(top, int(pct))
    return {"ok": True, "hot": hot, "pct": top}


async def claude_limit_flag_answer():
    """The /api/claude-limit-flag answer. It reads the saved snapshot only and never starts a scrape."""
    try:
        return await asyncio.to_thread(_limit_flag)
    except (OSError, ValueError, TypeError, AttributeError) as e:
        warn_once(log, "claude limit flag", e)
        return {"ok": False, "hot": []}


async def claude_usage_answer():
    """The /api/claude-usage answer: the saved snapshot, and a fresh scrape asked for when it is old."""
    try:
        result = await asyncio.to_thread(_build_usage)
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as e:
        warn_once(log, "claude usage snapshot", e)
        return {"ok": False, "note": f"Usage unavailable ({type(e).__name__})."}
    missing = missing_scrape_note()
    if missing:  # no script: show what was saved before, if anything, and start nothing
        return result if result.get("ok") else {"ok": False, "note": missing}
    # Review row 11: claude.ai is scraped only when this card asks for data and the saved numbers are old, never in the background.
    age = result.get("age_seconds")
    if (age is None or age >= USAGE_STALE_SECONDS) and request_usage_scrape():
        result["refreshing"] = True
        if not result.get("ok"):
            result["note"] = "No usage data yet - fetching it from claude.ai now..."
    return result


USAGE_SCRAPE_TIMEOUT = 150  # seconds; one run waits up to ~45 s for the page, then reads it
USAGE_STALE_SECONDS = 300  # the card shows the saved snapshot; one older than this triggers a fresh scrape
USAGE_SCRAPE_MIN_GAP = 300  # no new scrape starts within this long of the last start, even when the last one failed


async def _usage_scrape_once():
    """One run of claude_usage_scrape.py. Since review row 11 this is no longer an hourly loop: the Claude Usage card
    asks for a run (through /api/claude-usage) when it opens on an old snapshot, so nothing is scraped while the card
    stays closed. It runs with this server's own interpreter, is killed if it hangs, and its exit code is logged
    (finding 26)."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "ASSISTANT_PROJECT_ROOT": PROJECT_ROOT}
    proc = None
    # Held for the whole run: the script attaches to the shared Chrome from its own process, so the idle close
    # (chrome_debug.py) must leave Chrome alone until it has finished.
    with chrome_debug.in_use():
        try:
            # The debug Chrome is started here (a child of this server), not by the script, so killing a hung script
            # can never take the shared Chrome down with it (review finding 24).
            await asyncio.to_thread(chrome_debug.ensure_running)
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                USAGE_SCRAPE_SCRIPT,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=os.path.dirname(USAGE_SCRAPE_SCRIPT),
                env=env,
            )
            out, _ = await asyncio.wait_for(proc.communicate(), USAGE_SCRAPE_TIMEOUT)
            last = (out or b"").decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
            print(f"[Claude Usage] scrape exit {proc.returncode}: {last[0][:80]}", flush=True)
        except asyncio.TimeoutError:
            print(f"[Claude Usage] scrape hung for {USAGE_SCRAPE_TIMEOUT} s; killed", flush=True)
            if proc is not None:
                await asyncio.to_thread(kill_tree, proc.pid)
        except asyncio.CancelledError:
            if proc is not None and proc.returncode is None:
                kill_tree(proc.pid)
            raise
        except OSError as e:  # script or interpreter not startable; anything else is a bug and _task_done logs it
            warn_once(log, "usage scrape", e)


def request_usage_scrape():
    """True while a scrape is running or has just been started for the card; False when none may start yet."""
    task = usage_scrape.task
    if task is not None and not task.done():
        return True
    if missing_scrape_note():  # the script is not installed: there is nothing to start
        return False
    if time.time() - usage_scrape.last_start < USAGE_SCRAPE_MIN_GAP:
        return False
    usage_scrape.last_start = time.time()
    task = asyncio.create_task(_usage_scrape_once(), name="usage-scrape")
    task.add_done_callback(task_done)
    usage_scrape.task = task
    return True


async def assistant_log_answer():
    lines = await asyncio.to_thread(tail_lines, settings.ASSISTANT_LOG, 20)
    if lines is None:
        return {"ok": False, "note": f"{settings.ASSISTANT_NAME} server log not found yet."}
    clean = [ANSI_RE.sub("", ln) for ln in lines]
    return {"ok": True, "lines": clean}
