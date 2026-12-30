"""Spoken calendar questions: which dates the person means, a live read of them, and the text the spoken summary is made from.

"What is my schedule for next month?" reaches chat.py as [ACTION:CALENDAR]. Python decides the dates, from the person's own words first
and from the model's plain-English span second: the model is never told today's date, so it never works one out. Read-only:
nothing here creates, changes or deletes an event."""

import calendar
import re
from datetime import date, datetime, timedelta

import settings
from services import calendar_agenda
from util import clock_style
from util.action_marks import without_action_marks
from util.config_loader import load_config

MAX_DAYS_AHEAD = 366  # the furthest date looked up: a year from today
MAX_LISTED = 120  # events written into the summary text; a longer list is cut there and says so

NUMBER_WORDS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5,
    "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
_MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
_SEP = r"(?:to|through|thru|until|-)"

ISO_RANGE = re.compile(rf"(\d{{4}}-\d{{2}}-\d{{2}})\s*{_SEP}\s*(\d{{4}}-\d{{2}}-\d{{2}})")
ISO_ONE = re.compile(r"\d{4}-\d{2}-\d{2}")
MONTH_DAY = re.compile(
    rf"\b({_MONTH})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*{_SEP}\s*(?:({_MONTH})\s+)?(\d{{1,2}})(?:st|nd|rd|th)?)?(?:\s+(\d{{4}}))?\b"
)
ROLLING = re.compile(rf"\b(?:(the)\s+)?(?:next|coming|following)\s+(?:(\d+|{'|'.join(NUMBER_WORDS)})\s+)?(days?|weeks?|months?)\b")
BARE_MONTH = re.compile(rf"\b({_MONTH})(?:\s+(\d{{4}}))?\b")
MONTH_BEFORE = re.compile(r"\b(?:in|for|during|of|throughout|all\s+of)\s+$")  # what may stand just before a bare month word
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAY_OF_MONTH = re.compile(r"\b\d{1,2}(?:st|nd|rd|th)\b|\bthe\s+\d{1,2}\b")  # "the 9th": a weekday word with it is not enough to answer
WEEKDAY = re.compile(r"\b(?:(this|next|on)\s+)?(" + "|".join(WEEKDAYS) + r")\b")


def _month_span(year, month):
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _add_months(d, n):
    m = d.month - 1 + n
    year, month = d.year + m // 12, m % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def _monday(d):
    return d - timedelta(days=d.weekday())


def _clean(text):
    t = (text or "").lower().replace("–", "-").replace("—", "-")
    t = re.sub(r"\b(?:a\s+)?couple(?:\s+of)?\b", "2", t)
    t = re.sub(r"\bfew\b", "3", t)
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s-]", " ", t)).strip()


def _month_day_span(m, year):
    """(first, last) for a "November 10 to 20" match, read in the given year."""
    month, day = MONTHS[m.group(1)], int(m.group(2))
    first = date(year, month, day)
    if not m.group(4):
        return first, first
    end_month = MONTHS[m.group(3)] if m.group(3) else month
    last = date(year, end_month, int(m.group(4)))
    if last < first:  # "December 28 to January 3", or "28 to 3" meaning the next month
        last = date(year + 1, end_month, int(m.group(4))) if m.group(3) else date(*_add_months(first, 1).timetuple()[:2], int(m.group(4)))
    return first, last


def parse_range(text, today):
    """(first, last) dates for the span the words name, or None. Plain English only: "next month", "the next 3 months",
    "this week", "December", "November 10 to 20", "2026-11-03 to 2026-12-03". Not clipped to today or to the one-year limit."""
    t = _clean(text)
    if not t:
        return None
    try:
        m = ISO_RANGE.search(t)
        if m:
            return date.fromisoformat(m.group(1)), date.fromisoformat(m.group(2))
        m = ISO_ONE.search(t)
        if m:
            d = date.fromisoformat(m.group(0))
            return d, d
        m = MONTH_DAY.search(t)
        if m:
            if m.group(5):
                return _month_day_span(m, int(m.group(5)))
            for year in (today.year - 1, today.year, today.year + 1, today.year + 2):
                # The first year whose span has not ended: a range still running stays (also one that crosses New Year),
                # a date already over means the next year. +2 reaches the next 29 February.
                try:
                    first, last = _month_day_span(m, year)
                except ValueError:
                    continue
                if last >= today:
                    return first, last
            return None
        m = ROLLING.search(t)
        if m:
            the, n, unit = m.group(1), m.group(2), m.group(3).rstrip("s")
            if n is None and not the and unit != "day":  # "next week", "next month": the calendar week or month
                if unit == "week":
                    first = _monday(today) + timedelta(days=7)
                    return first, first + timedelta(days=6)
                return _next_month(today)
            if n is None and unit == "day" and not the:
                return None
            count = int(n) if n and n.isdigit() else NUMBER_WORDS.get(n, 1)
            if count < 1:
                return None
            if unit == "day":
                return today, today + timedelta(days=count - 1)
            if unit == "week":
                return today, today + timedelta(days=7 * count - 1)
            return today, _add_months(today, count) - timedelta(days=1)
        if "next weekend" in t:
            sat = _monday(today) + timedelta(days=12)
            return sat, sat + timedelta(days=1)
        if "this weekend" in t:
            sat = _monday(today) + timedelta(days=5)
            return max(sat, today), sat + timedelta(days=1)
        if "this week" in t:
            return today, _monday(today) + timedelta(days=6)
        if "this month" in t or "rest of the month" in t:
            return today, _month_span(today.year, today.month)[1]
        if "next year" in t:
            return date(today.year + 1, 1, 1), date(today.year + 1, 12, 31)
        if "this year" in t or "rest of the year" in t:
            return today, date(today.year, 12, 31)
        if "day after tomorrow" in t:
            d = today + timedelta(days=2)
            return d, d
        if "tomorrow" in t:
            d = today + timedelta(days=1)
            return d, d
        if "today" in t or "tonight" in t:
            return today, today
        for m in BARE_MONTH.finditer(t):
            # A bare month word counts after in/for/during/of, with a year, or alone: April or June may be a person's name.
            if not (m.group(2) or t == m.group(1) or MONTH_BEFORE.search(t[: m.start()])):
                continue
            month = MONTHS[m.group(1)]
            if m.group(2):
                return _month_span(int(m.group(2)), month)
            if month == today.month:
                return today, _month_span(today.year, month)[1]
            return _month_span(today.year if month > today.month else today.year + 1, month)
        m = WEEKDAY.search(t)
        if m and not DAY_OF_MONTH.search(t):  # "Friday", "this Friday": the coming one, today included; "next Friday": next week's
            idx = WEEKDAYS.index(m.group(2))
            d = _monday(today) + timedelta(days=7 + idx) if m.group(1) == "next" else today + timedelta(days=(idx - today.weekday()) % 7)
            return d, d
    except (ValueError, KeyError, OverflowError):
        return None
    return None


def _next_month(today):
    return _month_span(*_year_month(_add_months(date(today.year, today.month, 1), 1)))


def _year_month(d):
    return d.year, d.month


def resolve(user_text, payload, today):
    """(first, last, cut, problem). The dates to read, taken from the person's own words first and the model's span second, with the
    start pulled forward to today and the end back to the one-year limit (cut is True then). problem is "unclear" when no dates
    were found, "past" when everything named is before today and "far" when it all lies beyond the limit; otherwise it is ''."""
    found = parse_range(user_text, today) or parse_range(payload, today)
    if found is None:
        return None, None, False, "unclear"
    first, last = found
    if first > last:  # a range given backwards
        first, last = last, first
    limit = today + timedelta(days=MAX_DAYS_AHEAD)
    if last < today:
        return None, None, False, "past"
    if first > limit:
        return None, None, False, "far"
    cut = last > limit
    return max(first, today), min(last, limit), cut, ""


def _day(d, today):
    return clock_style.long_day(d, with_year=d.year != today.year)


def event_line(ev, today):
    """One event as the answer lists it: its day, its time in words, its title and its place."""
    day = datetime.strptime(ev["start_date"], "%Y-%m-%d").date()
    shown = str(ev.get("time_str", ""))
    if ev.get("all_day"):
        when = "all day"
    elif (len(shown) == 4 and shown.isdigit()) or clock_style.is_twelve(shown):
        when = "at " + clock_style.spoken_time(shown)  # words: the model never converts digits
    else:
        when = shown
    title = " ".join(str(ev.get("summary", "")).split())[:120]
    out = f"- {_day(day, today)}, {when}: {title}"
    place = " ".join(str(ev.get("location", "")).split())[:80]
    if place:
        out += f" (at {place})"
    if ev.get("all_day") and ev.get("end_date") and ev["end_date"] != ev["start_date"]:
        out += f" (until {ev['end_date']})"
    # Title and place come from outside, such as a stranger's invitation: no hidden command in them
    # may reach her. The finished line is cleaned, so nothing added above can complete half a mark.
    return without_action_marks(out)


def _to():
    """', sir' when a form of address is set, and nothing when it is empty (an installed copy may have none)."""
    addr = getattr(settings, "USER_ADDRESS", "")
    return f", {addr}" if addr else ""


def run(user_text, payload):
    """(ok, text). When ok, text is the event list the spoken summary is written from; when not, one plain line for the person."""
    to = _to()
    try:
        cfg = load_config()
    except RuntimeError:
        return False, f"I can't read the calendar settings right now{to}."
    if not calendar_agenda.sources_configured(cfg):
        return False, f"No calendar is connected yet{to}."
    today = datetime.now(calendar_agenda.calendar_timezone(cfg)).date()
    first, last, cut, problem = resolve(user_text, payload, today)
    if problem == "unclear":
        return False, f"I couldn't tell which dates you meant{to}. Try next month, or the next three months."
    if problem == "past":
        return False, f"I only look ahead from today{to}."
    if problem == "far":
        return False, f"I can look up to a year ahead{to}, and that is further out."
    events, info = calendar_agenda.get_events_between(first, last)
    if info.get("google") == "error" and not events:
        return False, f"I can't reach your Google Calendar right now{to}."
    lines = [
        f"Today is {_day(today, today)}.",
        f"Calendar events from {_day(first, today)} through {_day(last, today)}: {len(events)} found.",
    ]
    if cut:
        lines.append(f"(Dates beyond {_day(last, today)} were asked for; a year ahead is the furthest, so those were not read.)")
    for ev in events[:MAX_LISTED]:
        try:
            lines.append(event_line(ev, today))
        except (KeyError, ValueError):
            continue  # one unreadable event never costs the person the rest of the list
    if len(events) > MAX_LISTED:
        lines.append(f"(The list is cut after {MAX_LISTED} of {len(events)} events.)")
    if not events:
        lines.append("There are no events in that time.")
    return True, "\n".join(lines)
