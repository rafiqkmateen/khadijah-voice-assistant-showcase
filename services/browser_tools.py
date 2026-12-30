"""Browser tools: the backup web search (DuckDuckGo in a visible Chromium), reading the page it opens, and
opening an https address in the person's own browser. The first search provider, Tavily, is actions/search.py."""

import asyncio
import contextlib
import re
import subprocess
from urllib.parse import quote_plus

import playwright.async_api as pw_api

PAGE_TEXT_CHARS = 3000  # how much of the opened page is kept
RESULT_WAIT_MS = 10000  # how long the results get to be drawn by the page's own script
SETTLE_MS = 3000  # after the click, so the opened page can finish drawing
SEARCH_TIMEOUT_MS = 15000

# Reads the main text of the page the click opened: the first of these places that holds more than 100 characters,
# else the whole body.
READ_PAGE_SCRIPT = """
() => {
    for (const where of ['main', 'article', '[role="main"]', '.content', '#content']) {
        const found = document.querySelector(where);
        if (found && found.innerText.trim().length > 100) return found.innerText.trim();
    }
    return (document.body && document.body.innerText || '').trim();
}
"""

# One Chromium for the whole app: the playwright driver, the browser and its context are made together on first use
# and again after the person closes the window. The lock keeps two searches that start together from launching two.
_state = {"driver": None, "browser": None, "context": None}
_launch_lock = asyncio.Lock()

# Windows only: finds the newest Chromium or Chrome window and asks Windows to put it in front.
_FRONT_SCRIPT = r"""
$window = Get-Process -Name chromium, chrome -ErrorAction SilentlyContinue |
    Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -Last 1
if ($window) {
    Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class Front { [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr handle); }'
    [Front]::SetForegroundWindow($window.MainWindowHandle) | Out-Null
}
"""


def _raise_chromium_window():
    """Put the visible Chromium in front of the other windows; a failure only means it stays where it was."""
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", _FRONT_SCRIPT], capture_output=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        pass


def _safe_text(text_data):
    """Drop invalid characters from scraped text before it is parsed."""
    return str(text_data or "").encode("utf-8", errors="ignore").decode("utf-8")


SPORTS_SITES = ["espn.com", "statmuse.com"]  # editable: domains added to every sports schedule search
SPORTS_SCHEDULE_RE = re.compile(
    r"\b(schedule|fixtures?|game|games|match(?:es)?|score|scores|kick-?off|tip-?off)\b|"
    r"\b(nba|nfl|mlb|nhl|mls|ufc|premier league|champions league|f1|formula 1)\b",
    re.I,
)
NON_SPORTS_PLACEHOLDERS = (
    "app store",
    "cdc",
    "milestones",
    "developmental guidelines",
)  # editable: lines containing these are dropped


def format_search_query(query: str) -> str:
    """Sports schedule queries get explicit target domains appended (site:espn.com OR site:statmuse.com)."""
    query = str(query or "").strip()
    if SPORTS_SCHEDULE_RE.search(query) and "site:" not in query.lower():
        query += " (" + " OR ".join(f"site:{d}" for d in SPORTS_SITES) + ")"
    return query


def filter_non_sports(text: str) -> str:
    """Delete every line containing a non-sports placeholder string."""
    kept = [ln for ln in str(text or "").splitlines() if not any(p in ln.lower() for p in NON_SPORTS_PLACEHOLDERS)]
    return "\n".join(kept).strip()


async def _context():
    """The one browser context, launching Chromium first when there is none or the window was closed."""
    async with _launch_lock:
        browser = _state["browser"]
        if browser is None or not browser.is_connected():
            if _state["driver"] is None:
                _state["driver"] = await pw_api.async_playwright().start()
            fresh = await _state["driver"].chromium.launch(headless=False, args=["--start-maximized"])
            try:
                _state["context"] = await fresh.new_context(no_viewport=True)  # the browser's own identity
            except BaseException:  # also a cancellation: close the half-made browser, then let the error go on
                with contextlib.suppress(Exception):
                    await fresh.close()
                raise
            _state["browser"] = fresh  # kept only once its context exists, so a later call never reuses half of one
        return _state["context"]


async def close():
    """Stop Playwright cleanly; called when the server shuts down."""
    try:
        if _state["browser"] is not None:
            await _state["browser"].close()
        if _state["driver"] is not None:
            await _state["driver"].stop()
    except Exception:  # a browser that is already half gone must not stop the rest of the shutdown
        pass
    _state.update(driver=None, browser=None, context=None)


async def read_first_result(query: str) -> dict:
    """Search DuckDuckGo in the visible browser, open the first result and read it.

    Returns {"title", "url", "content"} for a page read, the same with "No results" when the search found nothing,
    or {"error", "url"} when something failed."""
    context = await _context()
    page = await context.new_page()
    try:
        sports = bool(SPORTS_SCHEDULE_RE.search(query))
        results_url = f"https://duckduckgo.com/?q={quote_plus(format_search_query(query))}"
        await page.goto(results_url, timeout=SEARCH_TIMEOUT_MS, wait_until="domcontentloaded")
        await asyncio.to_thread(_raise_chromium_window)

        top = page.locator('[data-testid="result-title-a"]').first
        with contextlib.suppress(pw_api.Error):
            await top.wait_for(timeout=RESULT_WAIT_MS)
        if await top.count() == 0:
            return {"title": "No results", "url": results_url, "content": "No results found."}
        await top.click()
        await page.wait_for_timeout(SETTLE_MS)
        text = _safe_text(await page.evaluate(READ_PAGE_SCRIPT))
        if sports:
            text = filter_non_sports(text)
        return {"title": _safe_text(await page.title()), "url": page.url, "content": text[:PAGE_TEXT_CHARS]}
    except Exception as e:  # a search that fails is reported to the caller, which falls back or apologises
        print(f"  DuckDuckGo search error: {type(e).__name__}: {str(e)[:200]}", flush=True)
        failure = {"error": str(e), "url": query}
        return failure
    finally:
        with contextlib.suppress(pw_api.Error):
            await page.close()  # no tab is left open per search


async def open_url(url: str):
    """Open an https address in the person's default browser without waiting for it."""
    if not url.startswith("https://"):
        return {"success": False, "error": "https only", "url": url}
    # webbrowser.open says a browser could not be started by returning False, not by raising
    # opened outside the server's tree, so Stop or Restart never closes the browser
    # (R-INS-79); False still means no browser could be started
    from util import detached

    opened = await asyncio.to_thread(detached.open_url, url)
    return {"success": bool(opened), "url": url}
