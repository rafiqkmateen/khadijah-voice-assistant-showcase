"""Read the Gemini app's plan limits from Google's usage page, in her hidden Chrome.

Requirements: docs/project/ai-section-spec.md (G3, G5, G6). services/gemini_usage.py runs this
file as its own program when the Gemini Usage card opens on old numbers; nothing else imports it,
and the installer leaves it out.

The order of one read:
1. Google's robots file is fetched. If it cannot be fetched, or it disallows the usage page,
   nothing is read.
2. The usage page is opened in a tab of her Chrome.
3. If Google shows another address (its sign-in page, an "are you human" check, or the app), the
   tab goes to Google's sign-in page. A hidden browser has no window for you: the read ends
   there and tells the server, which opens one on screen and starts this file once more. In that
   window you sign in to Google yourself; she waits up to SIGN_IN_WAIT_SECONDS, looking only at
   the address. The server closes the window after the read.
4. Only on the usage page itself, and only when the robots file allows it, is the text read.

She never types, fills, clicks into a form or keeps a password: your sign-in is yours, in
Google's own page. The result goes to gemini-limits.json. A read that reads nothing keeps the
old numbers and says why.
"""

import asyncio
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

# The server (services/gemini_usage.py) sets ASSISTANT_PROJECT_ROOT; a hand run falls back to the
# project root two levels up from this file (it lives in the services folder).
_project_root = os.environ.get("ASSISTANT_PROJECT_ROOT") or os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)
import settings  # noqa: E402  (after the project root is on the path)
from services.claude_usage_scrape import parse_reset  # noqa: E402
from util.jsonfile import read_json, write_json  # noqa: E402

LIMITS_FILE = settings.GEMINI_LIMITS_FILE
USAGE_URL = "https://gemini.google.com/usage"
ROBOTS_URL = "https://gemini.google.com/robots.txt"
SIGN_IN_URL = "https://accounts.google.com/ServiceLogin?continue=" + urllib.parse.quote(
    USAGE_URL, safe=""
)
SIGN_IN_WAIT_SECONDS = 300  # five minutes for you to sign in, in her window on screen
POLL_SECONDS = 2
PAGE_TIMEOUT_MS = 45000
SETTLE_MS = 3000  # Google may move to another address a moment after a page loads
# The page's text, read once its numbers are drawn (at most about 10 s of waiting, in the page).
# The page itself gives nothing once its address is no longer a usage page.
BODY_TEXT = (
    "async () => { const here = () => /^\\/(u\\/\\d+\\/)?usage\\/?$/.test(location.pathname);"
    " for (let i = 0; i < 20 && here() && !/\\d\\s*%/.test(document.body.innerText); i++)"
    " await new Promise(r => setTimeout(r, 500));"
    " return here() ? document.body.innerText : ''; }"
)

WHY_ROBOTS_MISSING = "Google's robots file could not be read, so the usage page was not read."
WHY_ROBOTS = (
    "Google's robots file does not allow a program to read the usage page, so nothing was read."
)
WHY_SIGN_IN = "Google asked you to sign in, so nothing was read."
WHY_HUMAN = 'Google asked whether you are a person ("are you human"), so nothing was read.'
WHY_OTHER = "Google showed another page instead of the usage page, so nothing was read."
WHY_TIMEOUT = "The five minutes for your Google sign-in ran out, so nothing was read."
WHY_NO_NUMBERS = "The numbers were not found on Google's usage page."


# ------------------------------------------------------------------ the robots file


def _rules_for_everyone(robots_text):
    """The (allow, pattern) rules of every "User-agent: *" group, in the file's order."""
    rules, agents, in_rules = [], [], False
    for raw in robots_text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if in_rules:  # a new group starts
                agents, in_rules = [], False
            agents.append(value)
        elif key in ("allow", "disallow"):
            in_rules = True
            if "*" in agents and value:  # an empty Disallow allows everything: no rule
                rules.append((key == "allow", value))
    return rules


def _rule_matches(pattern, path):
    """True when a robots rule matches the start of the path ("*" any run, a final "$" the end)."""
    end = pattern.endswith("$")
    body = pattern[:-1] if end else pattern
    regex = ".*".join(re.escape(piece) for piece in body.split("*"))
    return re.match(regex + ("$" if end else ""), path) is not None


def robots_allows(robots_text, url):
    """True when the robots file lets a program read the address.

    The "User-agent: *" rules count; the longest matching rule wins and Allow wins a tie. A robots
    file that could not be fetched (None) allows nothing.
    """
    if robots_text is None:
        return False
    parts = urllib.parse.urlsplit(url)
    path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
    best = None  # (length, allow)
    for allow, pattern in _rules_for_everyone(robots_text):
        if _rule_matches(pattern, path):
            score = (len(pattern), allow)
            best = score if best is None or score > best else best
    return True if best is None else best[1]


def fetch_robots():
    """Google's robots file as text, or None when it cannot be fetched."""
    try:
        with urllib.request.urlopen(ROBOTS_URL, timeout=15) as reply:
            return reply.read(200_000).decode("utf-8", "replace")
    except (urllib.error.URLError, OSError, ValueError):
        return None


# ------------------------------------------------------------------ the address


def is_usage_page(url):
    """True only for Google's usage page: https, gemini.google.com, /usage or /u/<n>/usage."""
    try:
        parts = urllib.parse.urlsplit(str(url or ""))
        port = parts.port
    except ValueError:
        return False
    if parts.scheme != "https" or parts.hostname != "gemini.google.com" or port is not None:
        return False
    if parts.username is not None or parts.password is not None:
        return False
    return re.fullmatch(r"/(?:u/\d+/)?usage/?", parts.path) is not None


def _why_not_usage(url):
    """Why an address that is not the usage page was not read."""
    host = urllib.parse.urlsplit(str(url or "")).hostname or ""
    path = urllib.parse.urlsplit(str(url or "")).path
    if host == "accounts.google.com":
        return WHY_SIGN_IN
    if path.startswith("/sorry"):
        return WHY_HUMAN
    return WHY_OTHER


# ------------------------------------------------------------------ the page's words


_PERCENT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%\s*(used|left|remaining|available)", re.I)
_RESETS = re.compile(r"\bresets?\b[ \t:]*(?:at|on|in)?[ \t]*([^\n]{1,40})", re.I)
_IN_TIME = re.compile(r"(\d+)\s*(h(?:ours?|rs?)?|m(?:inutes?|ins?)?)\b", re.I)
# The two headings as Google's page writes them (seen 2026-11-25), each on a line of its own, so
# a chat title that holds the same words is never taken for one.
_FIVE_HOUR = re.compile(r"^[ \t]*current usage[ \t]*$", re.I | re.M)
_WEEK = re.compile(r"^[ \t]*weekly limit[ \t]*$", re.I | re.M)


def _window_text(text, label, other):
    """The part of the text from the first `label` up to the next `other` label, or ""."""
    m = label.search(text)
    if not m:
        return ""
    rest = text[m.end():]
    cut = other.search(rest)
    return rest[: cut.start()] if cut else rest


def _reset_epoch(words, now):
    """Epoch seconds for "in 2 hours 15 minutes"; None for any other wording (kept as text)."""
    if not re.match(r"in\b", words.strip(), re.I):
        return None
    found = _IN_TIME.findall(words)
    if not found:
        return None
    minutes = sum(int(n) * (60 if unit[0].lower() == "h" else 1) for n, unit in found)
    return int((now + timedelta(minutes=minutes)).timestamp())


def _one_window(part, now):
    """Percent used and reset time from one window's words; what is not found is None."""
    out = {"used_percentage": None, "resets_at": None, "resets_text": None}
    m = _PERCENT.search(part)
    if m:
        value = float(m.group(1))
        if m.group(2).lower() != "used":
            value = 100 - value
        if 0 <= value <= 100:
            out["used_percentage"] = int(round(value))
    r = _RESETS.search(part)
    if r:
        said = r.group(0).strip()
        words = said[len(re.match(r"resets?", said, re.I).group(0)):].strip()
        out["resets_text"] = re.sub(r"^at\s+", "", words)
        out["resets_at"] = _reset_epoch(words, now) or parse_reset(words, now)
    return out


def parse_limits(text, now):
    """The two plan limits from the usage page's text: the current (5-hour) one and the weekly one.

    Each is {"used_percentage", "resets_at", "resets_text"}; a number the page does not give is
    None, never 0. Written from the usual meaning of such a page; it is to be checked against the
    real page after the first sign-in.
    """
    text = str(text or "")
    return {
        "five_hour": _one_window(_window_text(text, _FIVE_HOUR, _WEEK), now),
        "seven_day": _one_window(_window_text(text, _WEEK, _FIVE_HOUR), now),
    }


# ------------------------------------------------------------------ one read


async def read_page(page, robots_text, now):
    """(payload, "") from a usage page that is already open, or (None, why).

    Nothing is read from any other address, nor when the robots file disallows the page.
    """
    url = page.url
    if not is_usage_page(url):
        return None, _why_not_usage(url)
    if not robots_allows(robots_text, url):
        return None, WHY_ROBOTS_MISSING if robots_text is None else WHY_ROBOTS
    text = str(await page.evaluate(BODY_TEXT) or "")
    if not is_usage_page(page.url):  # it moved while being read: the words are not used
        return None, _why_not_usage(page.url)
    if re.search(r"are you (a )?human|unusual traffic|not a robot", text, re.I):
        return None, WHY_HUMAN
    if re.search(r"\bsign in\b", text, re.I) and not re.search(r"\d\s*%", text):
        return None, WHY_SIGN_IN
    limits = parse_limits(text, now)
    five, week = limits.get("five_hour") or {}, limits.get("seven_day") or {}
    if five.get("used_percentage") is None and week.get("used_percentage") is None:
        return None, WHY_NO_NUMBERS
    return {"five_hour": five, "seven_day": week}, ""


async def read_with_sign_in(page, robots_text, now, show_window, hide_window,
                            wait_seconds=SIGN_IN_WAIT_SECONDS, poll_seconds=POLL_SECONDS):
    """The whole read on a ready tab: robots, the page, your sign-in if Google asks, the text.

    show_window(page) and hide_window(page) are async; hide_window is called whenever show_window
    was, also on a timeout, an error or a cancel.
    """
    if robots_text is None:
        return None, WHY_ROBOTS_MISSING
    if not robots_allows(robots_text, USAGE_URL):
        return None, WHY_ROBOTS
    await page.goto(USAGE_URL, timeout=PAGE_TIMEOUT_MS)
    await page.wait_for_timeout(SETTLE_MS)
    if not is_usage_page(page.url):
        shown = False
        try:
            await page.goto(SIGN_IN_URL, timeout=PAGE_TIMEOUT_MS)
            shown = True
            await show_window(page)
            loop = asyncio.get_running_loop()
            deadline = loop.time() + wait_seconds
            while not is_usage_page(page.url):  # only the address is looked at while you sign in
                if loop.time() >= deadline:
                    return None, WHY_TIMEOUT
                await asyncio.sleep(poll_seconds)
        finally:
            if shown:
                await hide_window(page)
        await page.wait_for_timeout(SETTLE_MS)
    return await read_page(page, robots_text, now)


def write_result(payload, why, now, path):
    """Save one read: numbers with the time of the read, or (None) the old numbers and why."""
    old = read_json(path, None)
    old = old if isinstance(old, dict) else {}
    if payload is not None:
        data = {k: v for k, v in payload.items() if k != "last_problem"}
        data["updated_epoch"] = now.timestamp()
        data["updated"] = now.strftime("%Y-%m-%dT%H:%M:%S")
    else:
        data = {k: v for k, v in old.items() if k != "last_problem"}
        data["last_problem"] = {"why": str(why or WHY_OTHER), "epoch": now.timestamp()}
    write_json(path, data, indent=1)


async def scrape_once():
    """One read in her real Chrome. Returns (ok, log lines)."""
    log = []
    robots_text = await asyncio.to_thread(fetch_robots)
    if robots_text is None or not robots_allows(robots_text, USAGE_URL):
        why = WHY_ROBOTS_MISSING if robots_text is None else WHY_ROBOTS
        write_result(None, why, datetime.now(), LIMITS_FILE)
        return False, [why]
    from playwright import async_api

    from services import chrome_debug, robot_check

    state = await asyncio.to_thread(chrome_debug.ensure_running)
    if state not in ("running", "started"):
        why = f"The browser could not be used ({state}), so nothing was read."
        write_result(None, why, datetime.now(), LIMITS_FILE)
        return False, [why]

    async def show(tab):
        await robot_check._move(tab, True)
        await tab.bring_to_front()

    async def hide(tab):
        await robot_check._move(tab, False)

    page = None
    try:
        async with async_api.async_playwright() as p:
            browser = await chrome_debug.connect(p)
            context = browser.contexts[0] if browser.contexts else await browser.new_context()
            page = await context.new_page()
            try:
                payload, why = await read_with_sign_in(
                    page, robots_text, datetime.now(), show, hide
                )
            except Exception as exc:  # a page that would not load, or SignInNeeded
                payload = None
                why = f"The read stopped ({type(exc).__name__}), so nothing was read."
            write_result(payload, why, datetime.now(), LIMITS_FILE)
            log.append(why or "Wrote gemini-limits.json.")
            return payload is not None, log
    finally:
        if page is not None:  # her own tab only
            try:
                await page.close()
            except Exception as exc:
                log.append(f"Closing the tab failed ({type(exc).__name__}).")


if __name__ == "__main__":
    ok, lines = asyncio.run(scrape_once())
    print("\n".join(lines))
    print("SUCCESS" if ok else "FAILED/SKIPPED")
