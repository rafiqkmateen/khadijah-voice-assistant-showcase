"""Morning brief: the local news digest as a WhatsApp text, once a day at 7:00 local time
(catch-up until 11:00)."""

import asyncio
import logging
import math
import os
import re
import secrets
import time
from datetime import datetime, timedelta

from services.calendar_agenda import calendar_timezone, get_events_between, sources_configured
from services.cartagena_digest import get_digest_data, NO_FESTIVALS
import features
import settings
from services.notes import recent_captures
from services.tasks import get_tasks_sync
from services.whatsapp import post_send
from settings import BRIEFING_STATE, WA_MAX_CHARS
from util.config_loader import load_config
from util.jsonfile import read_json, write_json

log = logging.getLogger("assistant.briefing")

BRIEFING_HOUR = 7
BRIEFING_CATCHUP_UNTIL_HOUR = 11
BRIEFING_RETRY_SECONDS = 60
BRIEFING_RETRIES = 15
NEWS_TRIES = 5  # so many tries for the local news; then the brief goes without it


BULLET_MAX_CHARS = (
    270  # about six lines on a phone; a bullet longer than this is cut at a whole word
)
SAME_STORY_OVERLAP = (
    0.5  # a headline sharing this much of its words with one already shown is the same story
)
BRIEF_EVENTS = 5  # today's calendar events shown; the rest are counted
BRIEF_TASKS = 5  # open tasks shown; the rest are counted
BRIEF_NOTES = 2  # voice notes shown
BRIEF_NOTE_DAYS = 7  # a voice note older than this is not shown
NOTE_MAX_CHARS = 140


def _cut(text, limit):
    """text shortened to `limit` characters at a whole word, with ... when something was left off."""
    text = str(text or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 3].rsplit(" ", 1)[0].rstrip(" ,;:-") + "..."


def _distinct(items, count):
    """The first `count` items, skipping a headline that tells the same story as one already kept (outlets
    write the same event differently, which read as a repeated line)."""
    kept, kept_words = [], []
    for item in items:
        words = set(re.findall(r"[a-z\u00e0-\u00ff]{4,}", str(item).lower()))
        if any(
            words and k and len(words & k) / min(len(words), len(k)) >= SAME_STORY_OVERLAP
            for k in kept_words
        ):
            continue
        kept.append(item)
        kept_words.append(words)
        if len(kept) == count:
            break
    return kept


def gather_mine():
    """The owner's own side of the brief: today's calendar events, open tasks and the newest voice notes. A key is
    left out when that source cannot be read (never "nothing today" for a calendar that did not answer), and one
    failing source never takes the others or the brief down."""
    mine = {}
    try:
        cfg = load_config()
        if sources_configured(cfg):
            today = datetime.now(calendar_timezone(cfg)).date()
            events, info = get_events_between(today, today)
            if info.get("google") != "error":
                mine["events"] = [e for e in events if e["_end_key"] >= time.time()]
    except Exception:  # boundary: a calendar failure must not cost him the brief
        log.warning("briefing: calendar not read", exc_info=True)
    # get_tasks_sync() answers [] for an unreadable file too, so the section needs the file to exist to say "none open"
    if (
        settings.TASKS_DIR
        and not settings.HIDE_TASKS
        and os.path.isfile(os.path.join(settings.TASKS_DIR, "Tasks.md"))
    ):
        mine["tasks"] = get_tasks_sync()
    try:
        mine["notes"] = recent_captures(BRIEF_NOTE_DAYS, BRIEF_NOTES)
    except Exception:  # boundary: same
        log.warning("briefing: notes not read", exc_info=True)
    return mine


def _since(prev_date, today):
    """'yesterday' or 'Oct 28': the day the earlier rate was read."""
    try:
        day = datetime.strptime(prev_date, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return "the last reading"
    return "yesterday" if (today - day).days == 1 else day.strftime("%b %d")


def _move(prev, cur):
    """The day's move as the rate line shows it: whole units from 100 up, else two significant figures; "" when the
    shown rate did not change, or by too little to show. A reading that is not a finite number raises ValueError."""
    if not (math.isfinite(prev) and math.isfinite(cur)):
        raise ValueError("a rate that is not a finite number")
    if cur >= 100:
        step = round(cur - prev)
        return f"{abs(step):,}" if step else ""
    if f"{cur:.4g}" == f"{prev:.4g}":
        return ""
    step = float(f"{abs(cur - prev):.2g}")
    shown = f"{step:.8f}".rstrip("0").rstrip(".")
    return "" if shown == "0" else shown


def _dollar_line(data, today):
    """'1 USD = 3,950 COP, up 12 since yesterday. News outlook for the dollar: up', or None without a rate. The move is
    read from the card's own daily history (rate_history), so it is the same number the card's trend line draws."""
    rates = data.get("rates")
    if not rates:
        return None
    head, _, tail = rates.partition(". ")
    hist = data.get("rate_history") or []
    try:
        prev, cur = float(hist[-2]["rate"]), float(hist[-1]["rate"])
        move = _move(prev, cur)
        since = _since(hist[-2].get("date"), today)
        head += (
            f", unchanged since {since}"
            if not move
            else f", {'up' if cur > prev else 'down'} {move} since {since}"
        )
    except (IndexError, KeyError, TypeError, ValueError, AttributeError, OverflowError):
        pass  # one reading only (a new history file): the rate alone
    return head + (f". {tail}" if tail else "")


def _mine_lines(mine):
    """The brief's personal sections; a source that is missing from `mine` gets no section."""
    lines = []
    events = mine.get("events")
    if events is not None:
        lines.append("*Today on your calendar*")
        shown = [
            f"- {e['time_str']}: {_cut(e['summary'], BULLET_MAX_CHARS)}"
            for e in events[:BRIEF_EVENTS]
        ]
        lines += shown or ["- nothing scheduled"]
        if len(events) > BRIEF_EVENTS:
            lines.append(f"- and {len(events) - BRIEF_EVENTS} more")
        lines.append("")
    tasks = mine.get("tasks")
    if tasks is not None:
        lines.append("*Open tasks*")
        lines += [f"- {_cut(t, BULLET_MAX_CHARS)}" for t in tasks[:BRIEF_TASKS]] or ["- none open"]
        if len(tasks) > BRIEF_TASKS:
            lines.append(f"- and {len(tasks) - BRIEF_TASKS} more")
        lines.append("")
    notes = mine.get("notes") or []
    if notes:
        lines.append("*Your recent notes*")
        lines += [f"- {_cut(body or title, NOTE_MAX_CHARS)}" for title, body in notes]
        lines.append("")
    return lines


def _city_word():
    """config.json "location" "city" and a space, for the brief's title; "" when no city is set."""
    city = features.location().get("city")
    return f"{city} " if city else ""


def no_data_note():
    """Said when the digest has nothing, in the brief and by the test send: names the city when one is set."""
    return f"No {_city_word() or 'local '}data right now."


def format_briefing(data, now=None, mine=None):
    """Plain WhatsApp text (*bold* headers) from get_digest_data() and gather_mine(); kept under
    WA_MAX_CHARS. Without data the local half is one line that says so, never "none today".

    30-OCT-26 rework: the brief now has a personal half -- today's calendar, open tasks and recent voice notes -- and the
    exchange rate line is back. The local side is still "something happened" only: a genuine alert (water/power cut,
    road/infrastructure emergency, storm/hurricane warning, curfew, major safety notice) and real upcoming
    festivals/events, and never the weather: a storm shows only as a newspaper's headline (CL-396). The full
    depth (the news, the rate's trend line) stays on the on-demand Local News card."""
    now = now or datetime.now()
    lines = [f"*WhatsApp {_city_word()}Morning Brief*", now.strftime("%A, %B %d, %Y"), ""]
    lines += _mine_lines(mine or {})
    if not data:
        return "\n".join([*lines, no_data_note()])[:WA_MAX_CHARS]
    alerts = data.get("alerts") or []
    lines.append("*Local alerts*")
    lines += [f"- {_cut(h, BULLET_MAX_CHARS)}" for h in _distinct(alerts, 3)] or ["- none today"]
    lines.append("")
    dollar = _dollar_line(data, now.date())
    if dollar:
        head = data["rates"].partition(". ")[0]
        pesos = head.startswith("1 USD = ") and head.endswith(" COP")
        lines += ["*Dollar to peso*" if pesos else "*Exchange rate*", f"- {dollar}", ""]
    festivals = data.get("festivals") or [NO_FESTIVALS]
    lines.append("*Festivals & events*")
    lines += [f"- {_cut(f, BULLET_MAX_CHARS)}" for f in _distinct(festivals, 2)]
    text = "\n".join(lines).strip()
    return text[:WA_MAX_CHARS]


MAY_HAVE_GONE = "may have gone"  # the bridge could not say whether WhatsApp took it
NEVER_SENT_ERRORS = (
    "ConnectError",
    "ConnectTimeout",
    "PoolTimeout",
)  # the request never reached the bridge


def _outcome(status, body):
    """True when the bridge sent it, False when it surely did not, MAY_HAVE_GONE when that cannot be known.

    The bridge forgets a request id whose send failed, so a retry after a send that timed out inside WhatsApp, or
    after an answer that never came back, could deliver the brief twice (R-WA-11). Only a sure "not sent" is retried.
    """
    if status == 200:
        return True
    if status is None:
        return False if body in NEVER_SENT_ERRORS else MAY_HAVE_GONE
    if status == 502 or (status == 504 and "sendMessage" in str(body)):
        return MAY_HAVE_GONE
    return False


send_outcome = _outcome  # the one rule for what may be sent again; the patch warning uses it too


async def _send_to_owner(text, request_id=None):
    """Group invite link first ("whatsapp_briefing_invite"), else the configured number.

    Returns None when no place is set, else what _outcome() says.
    """
    cfg = settings.config
    invite = str(cfg.get("whatsapp_briefing_invite") or "").strip()
    number = re.sub(r"\D", "", str(cfg.get("whatsapp_briefing_number") or ""))
    if not invite and not number:
        print(
            "  Briefing: set whatsapp_briefing_invite (or whatsapp_briefing_number) in config.json.",
            flush=True,
        )
        return None
    status, body = await post_send(
        text, number=number, invite=invite or None, request_id=request_id
    )
    return _outcome(status, body)


async def _send_briefing():
    request_id = secrets.token_hex(8)  # one id per briefing, reused across retries
    mine = await asyncio.to_thread(
        gather_mine
    )  # read once: the retries are for the bridge and the local news data
    for attempt in range(BRIEFING_RETRIES):
        data = await asyncio.to_thread(get_digest_data)
        if data or (attempt >= NEWS_TRIES - 1 and _mine_lines(mine)):
            ok = await _send_to_owner(format_briefing(data, mine=mine), request_id)
            if ok is None:
                return False
            if ok == MAY_HAVE_GONE:
                print(
                    "  Morning briefing may have gone; not tried again so it cannot arrive twice.",
                    flush=True,
                )
                return False
            if ok:
                print("  Morning briefing sent.", flush=True)
                return True
        await asyncio.sleep(BRIEFING_RETRY_SECONDS)
    print("  Morning briefing not sent: bridge not ready or no data.", flush=True)
    return False


TEST_COOLDOWN_SECONDS = (
    60  # a second test inside this long is refused, so a double click cannot send twice
)
_last_test = 0.0


async def send_test_briefing():
    """One brief now, for a check by hand (POST /wa/briefing/test): the real text under a "(test send)" line, one
    attempt, no retries, and BRIEFING_STATE untouched so the 7 AM brief still goes. {"sent": bool, "why": str}."""
    global _last_test
    if not settings.config.get("whatsapp_enabled"):
        return {"sent": False, "why": "WhatsApp is switched off."}
    if time.time() - _last_test < TEST_COOLDOWN_SECONDS:
        return {"sent": False, "why": "A test went out less than a minute ago."}
    _last_test = (
        time.time()
    )  # noted before the first await, so a double click cannot start a second test
    try:
        data = await asyncio.to_thread(get_digest_data)
        mine = await asyncio.to_thread(gather_mine)
        if not data and not _mine_lines(mine):
            _last_test = 0.0  # nothing was sent: a retry may go at once
            return {"sent": False, "why": no_data_note()}
        title, day, rest = format_briefing(data, mine=mine).split("\n", 2)
        text = "\n".join([title, day, "(test send)", rest])[:WA_MAX_CHARS]
        ok = await _send_to_owner(text, secrets.token_hex(8))
    except Exception:  # boundary: a test must answer with a reason, never a bare 500
        log.warning("briefing test send failed", exc_info=True)
        return {"sent": False, "why": "The test failed; the server window has the reason."}
    if ok is None:
        return {"sent": False, "why": "No briefing number or invite is set in config.json."}
    if ok == MAY_HAVE_GONE:
        return {"sent": False, "why": "WhatsApp did not confirm it in time; it may still arrive."}
    return {
        "sent": bool(ok),
        "why": "" if ok else "The bridge did not take it (not paired or not ready).",
    }


async def briefing_loop():
    """Send the day's brief once, from 7:00 until 11:00. The day is held in memory as well as in BRIEFING_STATE, so a
    state file that cannot be written or read cannot make the loop send the brief a second time."""
    tried = None  # the day this run already tried; set only once _send_briefing has finished, sent or not
    while True:
        try:
            now = datetime.now()
            today = now.strftime("%Y-%m-%d")
            state = read_json(BRIEFING_STATE, {})
            # valid JSON that is not an object ("[1, 2]") says no day, as a broken file does
            sent = state.get("last_attempt") if isinstance(state, dict) else None
            due = now.replace(hour=BRIEFING_HOUR, minute=0, second=0, microsecond=0)
            if today not in (sent, tried) and due <= now < now.replace(
                hour=BRIEFING_CATCHUP_UNTIL_HOUR, minute=0, second=0, microsecond=0
            ):
                if settings.config.get("whatsapp_enabled"):
                    await _send_briefing()
                tried = today
                try:
                    write_json(BRIEFING_STATE, {"last_attempt": today})
                except OSError:
                    log.warning(
                        "briefing: the day could not be written down; it is held in memory",
                        exc_info=True,
                    )
                continue
            nxt = due if now < due else due + timedelta(days=1)
            delay = max(30, min(3600, (nxt - now).total_seconds()))
        except Exception:
            # Review finding 27: one failed read or send used to end this task for good (no 7 AM briefing ever again).
            log.warning("briefing loop error; trying again in 5 minutes", exc_info=True)
            delay = 300
        await asyncio.sleep(delay)
