import asyncio
import os
import re
import sys
import json
from datetime import datetime, timedelta
from playwright import async_api

# The server (services\usage.py) sets ASSISTANT_PROJECT_ROOT; a hand run falls back to the project root two levels up
# from this file (this script lives in the install's services folder, directly under the project root).
_project_root = os.environ.get("ASSISTANT_PROJECT_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)
import settings
from services import chrome_debug     # the one debug-Chrome definition (port, profile, flags) -- review row 8c, finding 24

async_playwright = async_api.async_playwright
SETTLE_MS = 3000  # the usage page is given this long to draw its figures
SHORT_SETTLE_MS = 2000  # and this long after opening a sub-section
LIMITS_FILE = settings.LIMITS_FILE  # single source of truth for the path (services\usage.py reads the same file), not a second copy of it
USAGE_URL = "https://claude.ai/new#settings/usage"
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
          "december"]  # fmt: skip
# One "Resets ..." time as the page writes it: "5:00 PM", "Thu 3:00 PM", "5pm", "Nov 20 at 5pm", "Nov 20, 5:00 PM",
# "Thu, Nov 20 at 5pm", "Nov 20, 2026 at 5pm", "today at 5pm", "tomorrow 9:00 AM".
# Groups: a weekday, month, "today" or "tomorrow"; a month after a weekday; the day of the month; the year; the hour,
# the minutes, and a or p.
RESET_TIME = (r"(?:(?!at\b)([A-Za-z]+)\.?,?\s+)?(?:(?!at\b)([A-Za-z]+)\.?\s+)?(?:(\d{1,2})(?:st|nd|rd|th)?,?\s+)?"
              r"(?:(\d{4}),?\s+)?(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*([AP])\.?M\b\.?")


def _named(word, names):
    """The index of the name in `names` that `word` writes out or shortens to three letters or more ("Thurs", "Sept"),
    or None: "Nova" is not November and "Thunder" is not Thursday."""
    word = (word or "").lower()
    if len(word) < 3:
        return None
    return next((i for i, name in enumerate(names) if name.startswith(word)), None)


def parse_reset(raw, now):
    """Return the reset time in `raw` as epoch seconds, the next such time after `now`, or None when it cannot be read.
    A date ("Nov 20 at 5pm", with or without its weekday) is the nearest such date not more than a day past: this
    year's, last year's just after New Year, or next year's; a date with its year is that date. "today" and "tomorrow"
    are those days. A time already past today is given as it is (the window it ends is over)."""
    if not raw:
        return None
    raw = raw.strip()
    m = re.fullmatch(RESET_TIME, raw, re.I)
    if not m:
        return None
    first, second, date, year, hh, mm, ap = m.groups()
    hh = int(hh); mm = int(mm or 0)
    if hh > 12 or mm > 59:
        return None
    if ap.upper() == "P" and hh != 12:
        hh += 12
    if ap.upper() == "A" and hh == 12:
        hh = 0
    if date:
        if second is not None and _named(first, WEEKDAYS) is None:
            return None  # two words before the date: a weekday, then the month
        month = _named(second or first, MONTHS)
        if month is None:
            return None
        years = [int(year)] if year else [now.year - 1, now.year, now.year + 1]
        candidate = None
        for y in years:
            try:
                when = datetime(y, month + 1, int(date), hh, mm)
            except ValueError:  # no such date ("Feb 30", or Feb 29 in a year without one)
                continue
            if year or when >= now - timedelta(days=1):
                candidate = when
                break
        if candidate is None:
            return None
    elif year or second:
        return None  # a year, or a second word, with no date
    elif first and first.lower() in ("today", "tomorrow"):
        days = 1 if first.lower() == "tomorrow" else 0
        candidate = (now + timedelta(days=days)).replace(hour=hh, minute=mm, second=0, microsecond=0)
    elif first:
        target = _named(first, WEEKDAYS)
        if target is None:
            return None
        delta = (target - now.weekday()) % 7
        candidate = (now + timedelta(days=delta)).replace(hour=hh, minute=mm, second=0, microsecond=0)
        if delta == 0 and candidate <= now:
            candidate += timedelta(days=7)
    else:
        candidate = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if candidate <= now:
            candidate += timedelta(days=1)
    return int(candidate.timestamp())


def extract_pct_block(label, body_text):
    """Find `label`'s own reset time (if any) and used-percentage, scoped so it cannot bleed into the other section.
    The search window stops at the other known label: when "Current session" is at 0% the page has no "Resets" line
    for it ("Starts with your first message"), and an unscoped search ran on into "This week" and returned its values,
    so both windows read the same. A percentage with no "Resets" line is accepted; the reset time is then None."""
    idx = body_text.lower().find(label.lower())
    if idx == -1:
        return None, None
    window = body_text[idx:]
    for other in ("Current session", "This week", "Fable this week"):
        if other.lower() != label.lower():
            cut = window.lower().find(other.lower(), len(label))
            if cut != -1:
                window = window[:cut]
    m = re.search(r"Resets\s+(?:at\s+)?(" + RESET_TIME + r").*?(\d{1,3})%\s*used", window, re.S | re.I)
    if m:
        return m.group(1).strip(), int(m.groups()[-1])
    m2 = re.search(r"(\d{1,3})%\s*used", window, re.S | re.I)   # no reset line yet (e.g. "Starts with your first message")
    if m2:
        return None, int(m2.group(1))
    return None, None


def safe_search(pattern, text, group=1, flags=re.S | re.I):
    m = re.search(pattern, text, flags)
    return m.group(group).strip() if m else None


def safe_float(s):
    if s is None:
        return None
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


async def scrape_once():
    log = []
    # The server normally has the debug Chrome up already. If not, it is started here, detached, and never closed
    # (a market check may be attached to it).
    chrome_state = await asyncio.to_thread(chrome_debug.ensure_running)
    if chrome_state not in ("running", "started"):
        log.append(f"Debug Chrome unavailable ({chrome_state}) - skipping this cycle.")
        return False, log
    page = None
    try:
        async with async_playwright() as p:
            browser = await chrome_debug.connect(p)
            log.append("Connected to the debug Chrome (" + ("already running" if chrome_state == "running" else "just started") + ").")

            context = browser.contexts[0] if browser.contexts else await browser.new_context()
            page = await context.new_page()
            await page.goto(USAGE_URL, timeout=45000)
            await page.wait_for_timeout(SETTLE_MS)

            body_text = await page.evaluate("() => document.body.innerText")

            if "Sign in" in body_text and "Continue with" in body_text:
                log.append("NOT logged in - skipping this cycle, leaving claude-limits.json untouched.")
                await page.close()
                return False, log

            try:
                await page.get_by_role("button", name="Refresh").click(timeout=4000)
                await page.wait_for_timeout(SHORT_SETTLE_MS)
                body_text = await page.evaluate("() => document.body.innerText")
                log.append("Clicked Refresh and re-read the page.")
            except Exception:
                log.append("Refresh button not found/clickable - using the page as loaded.")

            meter_values = await page.evaluate("""
                () => Array.from(document.querySelectorAll('[role="meter"]')).map(m =>
                    m.getAttribute('aria-valuenow') || m.getAttribute('value') || null)
            """)

            now = datetime.now()

            session_reset_raw, session_pct = extract_pct_block("Current session", body_text)
            week_reset_raw, week_pct = extract_pct_block("This week", body_text)
            fable_reset_raw, fable_pct = extract_pct_block("Fable this week", body_text)  # its own weekly limit; absent = None

            pace_warning = safe_search(r"(Heads up\..+?)(?:Upgrade plan|Current session)", body_text)
            limit_resets_text = safe_search(r"Limit resets\s*(.+?)\s*Cloud session credits", body_text)

            cloud_left = safe_float(safe_search(r"\$([\d,.]+)\s+of\s+\$[\d,.]+\s+left", body_text))
            cloud_total = safe_float(safe_search(r"\$[\d,.]+\s+of\s+\$([\d,.]+)\s+left", body_text))
            cloud_expires_raw = safe_search(r"Expires\s+([^\n|]+?)\s*\$", body_text)

            credits_remaining = safe_float(safe_search(r"Usage credits\b.*?\$([\d,.]+)", body_text))
            monthly_spent = safe_float(safe_search(r"\$([\d,.]+)\s+this month", body_text))
            spend_limit_text = safe_search(r"this month\s*·\s*(.+?)(?=\s*Auto-reload|\n|$)", body_text)
            auto_reload = "Auto-reload on" in body_text

            # The four product meters are always the LAST four on the page; counting from the front broke when the page
            # gained a meter (the Fable row), so they are taken from the end.
            product_labels = ["claude_code_pct", "chats_pct", "cowork_pct", "other_pct"]
            product_meters = meter_values[-4:] if len(meter_values) >= 4 else []
            meter_map = {}
            for name, raw_value in zip(product_labels, product_meters):
                try:
                    meter_map[name] = float(raw_value) if raw_value not in (None, "") else None
                except ValueError:
                    meter_map[name] = None

            await page.close()

            if session_pct is None and week_pct is None:
                log.append("Could not find usage numbers on the page - skipping this cycle.")
                return False, log

            session_epoch = parse_reset(session_reset_raw, now)
            week_epoch = parse_reset(week_reset_raw, now)
            fable_epoch = parse_reset(fable_reset_raw, now)
            # NOTE: cloud credit expiry includes a month/day (e.g. "November 5"), which this
            # parser cannot convert correctly - only the raw text is kept, deliberately no epoch.

            payload = {
                "updated": now.strftime("%Y-%m-%dT%H:%M:%S"),
                "updated_epoch": int(now.timestamp()),
                "five_hour": {"used_percentage": session_pct, "resets_at": session_epoch},
                "seven_day": {"used_percentage": week_pct, "resets_at": week_epoch},
                "fable": {"used_percentage": fable_pct, "resets_at": fable_epoch},
                "pace_warning": pace_warning,
                "limit_resets_text": limit_resets_text,
                "cloud_credit": {
                    "left": cloud_left,
                    "total": cloud_total,
                    "expires_text": cloud_expires_raw,
                },
                "usage_credits_remaining": credits_remaining,
                "monthly_spend": {
                    "spent": monthly_spent,
                    "limit_text": spend_limit_text,
                    "auto_reload": auto_reload,
                },
                "product_usage": {
                    "claude_code_pct": meter_map.get("claude_code_pct"),
                    "chats_pct": meter_map.get("chats_pct"),
                    "cowork_pct": meter_map.get("cowork_pct"),
                    "other_pct": meter_map.get("other_pct"),
                },
                "claude_code_version": "web-scrape",
            }
            tmp = LIMITS_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=1)
            os.replace(tmp, LIMITS_FILE)
            log.append("Wrote claude-limits.json with full snapshot.")
            log.append(json.dumps(payload, indent=1))
            return True, log
    finally:
        if page is not None:     # an error between new_page() and the explicit close must not leave the tab open
            try:
                await page.close()
            except Exception as e:
                log.append(f"page.close() failed during cleanup ({type(e).__name__}: {e})")


if __name__ == "__main__":
    ok, log = asyncio.run(scrape_once())
    print("\n".join(log))
    print("SUCCESS" if ok else "FAILED/SKIPPED")
