"""How this PC writes times and dates, so the assistant's answers, the lists on screen and the
usage times all match it.

The clock is the one chosen at setup (config.json "time_style"): "24" writes times as four digits
with no colon and no AM or PM (1430; midnight 0000); "12" writes them on the 12-hour clock with AM
or PM (2:30 PM; midnight 12:00 AM). "system" (the Setup answer "computer") follows Windows' own
clock setting, read at each use, and keeps the 24-hour clock where Windows cannot be read. A
skipped Setup question saves "24"; no time_style at all also keeps the 24-hour clock. (The page's
WhatsApp times stay four digits whatever the choice.) The date order comes from Windows' own regional settings, read at each use, so a change in Windows shows at once.
An optional date_order key in config.json ("mdy", "dmy" or "ymd") overrides it; "system", or no
key, means Windows. (config.json is read once per start, so a change needs a restart.) Where
Windows cannot be read, the month comes first."""

import ctypes
import re
import sys
from typing import NamedTuple


LOCALE_ITIME = 0x23  # 0 = 12-hour clock, 1 = 24-hour clock
LOCALE_ILDATE = 0x22  # long date order: 0 = month day year, 1 = day month year, 2 = year month day
WINDOWS_ORDERS = {"0": "mdy", "1": "dmy", "2": "ymd"}
ORDERS = ("mdy", "dmy", "ymd")


def load_config():
    """config.json's settings (util/config_loader), imported at first use: the reply checker
    takes is_hour24 from here in a Python that has no key-store package."""
    from util import config_loader

    return config_loader.load_config()


class Style(NamedTuple):
    hour24: bool
    order: str  # "mdy", "dmy" or "ymd"


def _windows(lctype):
    """The string Windows holds for one regional setting of the signed-in user, or None when it cannot be read."""
    if sys.platform != "win32":
        return None
    try:
        buf = ctypes.create_unicode_buffer(16)
        if ctypes.windll.kernel32.GetLocaleInfoEx(None, lctype, buf, len(buf)):
            return buf.value
    except (OSError, AttributeError):
        pass
    return None


def is_hour24(cfg):
    """True for the 24-hour clock, False for the 12-hour one, from config.json "time_style":
    "12" gives the 12-hour clock and "24" the 24-hour one. "system" (the Setup answer
    "computer") follows Windows' own clock setting, read at each use: 12-hour when Windows
    uses one, 24-hour when it uses that or cannot be read. No setting, or one not understood,
    keeps the 24-hour clock; a skipped Setup question saves "24", so only a person who chose
    "computer" follows Windows. The page is told the same answer (services/city_template.py),
    so its clocks agree."""
    style = cfg.get("time_style", "24") if isinstance(cfg, dict) else "24"
    style = str(style).strip().lower()
    if style == "system":
        return _windows(LOCALE_ITIME) != "0"
    return style != "12"


def current():
    """The style in force now: config.json's settings when they name one, otherwise Windows."""
    try:
        cfg = load_config()
    except (RuntimeError, OSError, ValueError):  # no config, an unreadable one, or not JSON
        cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}
    o = str(cfg.get("date_order", "system")).strip().lower()
    order = o if o in ORDERS else WINDOWS_ORDERS.get(_windows(LOCALE_ILDATE), "mdy")
    return Style(is_hour24(cfg), order)


def clock(dt, strip_zero=False):
    """A time of day on the chosen clock: 24-hour as four digits, no colon, no AM or PM ('1430';
    midnight '0000'), or 12-hour with AM or PM ('2:30 PM'; midnight '12:00 AM').
    strip_zero is kept for old callers and changes nothing."""
    if current().hour24:
        return dt.strftime("%H%M")
    return f"{dt.hour % 12 or 12}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"


_ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen"
).split()
_TENS = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty"}
_MONTHS = (
    "January February March April May June July August September October November December"
).split()
_EVENT = re.compile(r"^\s*(?P<day>[^()]*?)\s*\((?P<time>[^)]*)\)\s*:?\s*(?P<what>.+?)\s*$")


def _number_words(n):
    """0 to 59 in words: 7 'seven', 54 'fifty-four'."""
    if n < 20:
        return _ONES[n]
    tens, ones = divmod(n, 10)
    return _TENS[tens] + (f"-{_ONES[ones]}" if ones else "")


_TWELVE = re.compile(r"(?i)^(1[0-2]|0?[1-9]):([0-5]\d)\s*([ap])\.?\s*m\.?$")


def is_twelve(text):
    """True for a time written on the 12-hour clock: '2:30 PM', '12:05 am'."""
    return bool(_TWELVE.match(str(text).strip()))


def spoken_time(digits):
    """A time as it is read aloud, on the chosen clock. On the 24-hour clock, four digits: 1254
    'twelve fifty-four', 0930 'oh nine thirty', 1400 'fourteen hundred', 0905 'oh nine oh five',
    0000 'zero hundred'. On the 12-hour clock (or for a time written like '2:30 PM'): 1430 'two
    thirty PM', 0905 'nine oh five AM', 1200 'twelve PM', 0000 'twelve AM'."""
    text = str(digits).strip()
    twelve = _TWELVE.match(text)
    if twelve:
        hour = int(twelve.group(1)) % 12 + (12 if twelve.group(3).lower() == "p" else 0)
        minute = int(twelve.group(2))
    else:
        hour, minute = int(text[:2]), int(text[2:])
    if twelve or not current().hour24:
        head = _ONES[hour % 12 or 12]
        half = "AM" if hour < 12 else "PM"
        if minute == 0:
            return f"{head} {half}"
        return f"{head} {'oh ' + _ONES[minute] if minute < 10 else _number_words(minute)} {half}"
    if hour == 0:
        head = "zero" if minute == 0 else "zero zero"
    elif hour < 10:
        head = f"oh {_ONES[hour]}"
    else:
        head = _number_words(hour)
    if minute == 0:
        return head + " hundred"
    return head + (" oh " + _ONES[minute] if minute < 10 else " " + _number_words(minute))


def _spoken_day(day):
    """'Saturday, 07 Nov' (or 'Saturday, Nov 07') as 'Saturday, November 7', in this PC's date order."""
    weekday = ""
    match = re.match(r"^([A-Za-z]+),\s*(.*)$", day)
    if match:
        weekday, day = match.group(1) + ", ", match.group(2)
    words = [w.lower() for w in re.findall(r"[A-Za-z]+", day) if len(w) >= 3]
    month = next((m for m in _MONTHS for w in words if m.lower().startswith(w)), "")
    number = re.search(r"\d{1,2}", day)
    if not month or not number:
        return (weekday + day).strip()
    n = str(int(number.group()))
    return weekday + (f"{month} {n}" if current().order != "dmy" else f"{n} {month}")  # year first drops to month first


def spoken_event(line):
    """A calendar line 'Saturday, 07 Nov (1254): Lenny' (or '(12:54 PM)' on the 12-hour clock) as
    words for the voice: 'Lenny, Saturday, November 7, at twelve fifty-four' ('at twelve fifty-four
    PM'). An all-day event has no time to say. A line in any other shape is returned unchanged."""
    match = _EVENT.match(line)
    if not match:
        return line
    when = _spoken_day(match.group("day"))
    clock_text = match.group("time").strip()
    four = re.fullmatch(r"\d{4}", clock_text)
    if (four and int(clock_text[:2]) < 24 and int(clock_text[2:]) < 60) or is_twelve(clock_text):
        when += ", at " + spoken_time(clock_text)
    return f"{match.group('what')}, {when}" if when else match.group("what")


def short_day(dt):
    """The day as the lists on screen show it: 'Wednesday, Nov 04' (month first, and year first, whose short form
    has no year) or 'Wednesday, 04 Nov' (day first)."""
    return dt.strftime("%A, %d %b") if current().order == "dmy" else dt.strftime("%A, %b %d")


def long_day(d, with_year=False):
    """The day written out: 'Wednesday, October 28', 'Wednesday, 28 October' or, year first, 'Wednesday, 2026 October 28'."""
    order = current().order
    if order == "dmy":
        return f"{d:%A}, {d.day} {d:%B}" + (f" {d.year}" if with_year else "")
    if order == "ymd":
        return f"{d:%A}, {d.year} {d:%B} {d.day}"
    return f"{d:%A}, {d:%B} {d.day}" + (f", {d.year}" if with_year else "")


def _user_name():
    """config.json "user_name" with its spaces tidied, or "" when none is saved or it cannot be read."""
    try:
        cfg = load_config()
    except (RuntimeError, OSError, ValueError):
        return ""
    name = cfg.get("user_name") if isinstance(cfg, dict) else None
    return " ".join(name.split()) if isinstance(name, str) else ""


def prompt_note():
    """A paragraph for the assistant's instructions: the chosen clock, and this PC's date order
    when it is not month first. On the 24-hour clock it names the person (config.json "user_name")
    when a name is saved."""
    style = current()
    if style.hour24:
        name = _user_name()
        parts = [
            (f"{name} wants military time everywhere. " if name else "")
            + "Write every time as four digits with no colon (1430; midnight 0000) and say it "
            'the way a 24-hour clock is read: 1430 as "fourteen thirty", 1400 as "fourteen hundred", 0905 as "oh nine oh five". '
            "Never add AM or PM and never convert a time to the 12-hour clock."
        ]
    else:
        parts = [
            "Write every time on the 12-hour clock with AM or PM (2:30 PM; midnight 12:00 AM) and"
            ' say it that way: 2:30 PM as "two thirty PM", 9:05 AM as "nine oh five AM", 12:00 PM'
            ' as "twelve PM". Never write a time on the 24-hour clock.'
        ]
    if style.order == "dmy":
        parts.append("Dates are written day first on this PC, for example 28 October. Say and write them in that order, never month first.")
    elif style.order == "ymd":
        parts.append("Dates are written year first on this PC, for example 2026 October 28. Say and write them in that order.")
    return " ".join(parts)
