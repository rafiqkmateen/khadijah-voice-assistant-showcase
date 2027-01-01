"""Running the portfolio script as a worker process, and making sure the debug Chrome is up."""

import asyncio
import logging
import os
import subprocess
import sys
import time

import settings
from services import chrome_debug
from appstate import market_cache
from settings import (
    MARKET_CACHE_MAX_ENTRIES,
    MARKET_CACHE_SECONDS,
    MARKET_AUTO_START_DEBUG_CHROME,
    MARKET_DEBUG_WAIT_SECONDS,
    MARKET_TIMEOUT_SECONDS,
    PROJECT_ROOT,
    WEBULL_CARD_SCRIPT,
)
from util.logutil import warn_once

log = logging.getLogger("assistant")


class MarketRun:
    """The worker process of one portfolio check and whether the check was cancelled; shared between the awaiting
    coroutine and the worker thread."""

    def __init__(self):
        self.proc = None
        self.cancelled = False


def kill_process_tree(proc):
    """Kill the script and any children it started."""
    if proc is None or proc.poll() is not None:
        return
    try:
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as e:
        warn_once(log, "taskkill of the market script", e)
    try:
        proc.kill()
    except OSError:
        pass  # already gone


def _browser_note():
    """Blocking. Have the debug Chrome running for a report; "" when it is, else the reason.

    It is started only when MARKET_AUTO_START_DEBUG_CHROME allows it. The caller holds
    chrome_debug.in_use().
    """
    if not MARKET_AUTO_START_DEBUG_CHROME:
        chrome_debug.wait_while_closing()  # one that is closing still has its port open
        if not chrome_debug.port_open():
            return ("The hidden browser isn't running, and starting it is switched off in the "
                    "settings.")
    return chrome_debug.why_not(chrome_debug.ensure_running(MARKET_DEBUG_WAIT_SECONDS))


async def market_debug_chrome_ready(send_line):
    """Have the debug Chrome running before a report: None when it is.

    Otherwise the reason is the last line said, and the log status is returned. Holds
    chrome_debug.in_use() and waits out an idle close that is under way, so Chrome is never closed
    under this check. A close or a switch that has not ended by then counts as a Chrome that could
    not be started: nothing is started, and the old one is not used. Cancellation just propagates.
    With settings.MARKET_PAGE_READ off no report needs it: None at once, and Chrome is not touched.
    """
    if not settings.MARKET_PAGE_READ:
        return None
    with chrome_debug.in_use():
        await asyncio.to_thread(chrome_debug.wait_while_closing)
        if chrome_debug.closing():
            await send_line(chrome_debug.why_not("failed"))
            return "debug-chrome-start-failed"
        if (MARKET_AUTO_START_DEBUG_CHROME and chrome_debug.find_chrome()
                and not await asyncio.to_thread(chrome_debug.port_open)):
            await send_line("I'm starting the hidden browser.")
        note = await asyncio.to_thread(_browser_note)
        if note:
            await send_line(note)
            return "no-browser"
        return None


def market_script_for(account):
    """Which script answers a given account. stock/crypto -> real read-only Webull API (no
    browser, no debug Chrome). ibkr and the combined 'all'/None check -> the existing
    Playwright script, which reads a page (07-OCT-26). A tool's own accounts are in market/card_runs.py.
    With settings.MARKET_PAGE_READ off, 'all'/None is the Webull script too, and any other account is None."""
    if not settings.MARKET_PAGE_READ:
        return WEBULL_CARD_SCRIPT if (account or "all") in ("stock", "crypto", "all") else None
    return WEBULL_CARD_SCRIPT if account in ("stock", "crypto") else settings.MARKET_SCRIPT


def missing_script_note(script):
    """The plain note for a portfolio script that is not installed (it names the file, relative to the install folder),
    or "" when it is there. None is an account no script answers (market_script_for)."""
    if script is None:
        return "That account is not read here."
    if os.path.isfile(script):
        return ""
    try:
        where = os.path.relpath(script, PROJECT_ROOT)
    except ValueError:  # another drive: the file name alone
        where = os.path.basename(script)
    return f"The portfolio script {where} is not installed."


def run_market_script(timeframe, run, account=None, fresh=False):
    """Worker thread. Returns (stdout, exit) where exit is the return code, 'timeout' or 'error'.
    account (stock, crypto or ibkr) limits the script to that one account; None checks every broker.
    The IBKR script needs the debug Chrome: see run_script_with_browser(), whose "no-browser" can
    come back too. The Webull script uses no browser and asks for none.
    With settings.MARKET_PAGE_READ off only the Webull script runs, and it always reads live figures,
    so fresh changes nothing."""
    script = market_script_for(account)
    if not settings.MARKET_PAGE_READ:
        if script is None:
            return "", "error"
        cmd = [sys.executable, script, timeframe, "--account", account or "all"]
        return run_script(cmd, run, MARKET_TIMEOUT_SECONDS)
    cmd = [sys.executable, script, timeframe] + (["--account", account] if account else [])
    if fresh and script == settings.MARKET_SCRIPT:  # the IBKR script only: skip its saved report (a spoken "refresh")
        cmd.append("--fresh")
    if script == settings.MARKET_SCRIPT:
        return run_script_with_browser(cmd, run)
    return run_script(cmd, run, MARKET_TIMEOUT_SECONDS)


def run_script_with_browser(cmd, run, timeout=MARKET_TIMEOUT_SECONDS):
    """Worker thread. run_script() for a script that attaches to the debug Chrome from its process.

    Chrome is asked for again, because it may have gone since the check, and held for as long as
    the script runs. Without it the script is not started: (the reason, "no-browser").
    """
    with chrome_debug.in_use():
        note = _browser_note()
        return (note, "no-browser") if note else run_script(cmd, run, timeout)


def run_script(cmd, run, timeout=MARKET_TIMEOUT_SECONDS):
    """Start the script, record its process on run, and wait for it up to timeout seconds."""
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW,
            # ASSISTANT_PROJECT_ROOT lets claude_market_query.py (in the market folder) import webull_card_report
            # from the install folder for its own combined "all" check, and tells a tool's card script where the install is.
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "ASSISTANT_PROJECT_ROOT": PROJECT_ROOT},
        )
    except OSError as e:
        log.warning("%s could not be started (%s: %s)", os.path.basename(cmd[1]), type(e).__name__, e)
        return "", "error"
    run.proc = proc
    if run.cancelled:  # cancelled while the process was starting
        kill_process_tree(proc)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_process_tree(proc)
        proc.communicate()
        return "", "timeout"
    # A nonzero exit used to vanish with nothing on the card but "didn't work": stderr, where an unhandled
    # exception's traceback actually lands, was captured and thrown away. It is logged here (truncated) so the
    # real cause shows up in the server log instead of being invisible.
    if proc.returncode != 0 and err:
        log.warning("%s exited %s:\n%s", os.path.basename(cmd[1]), proc.returncode, err[-4000:])
    return out or "", proc.returncode


def report_reusable(cached, now):
    """Tell whether a saved (made_at, html) report may be shown again.

    It must be there, young enough, and have no part marked "data unavailable".
    """
    return (bool(cached) and now - cached[0] < MARKET_CACHE_SECONDS
            and "data unavailable" not in cached[1])


def cache_market_report(key, html):
    """Keep a good report for MARKET_CACHE_SECONDS; the oldest entry goes first when the cache is full."""
    market_cache[key] = (time.time(), html)
    while len(market_cache) > MARKET_CACHE_MAX_ENTRIES:
        market_cache.pop(next(iter(market_cache)))
