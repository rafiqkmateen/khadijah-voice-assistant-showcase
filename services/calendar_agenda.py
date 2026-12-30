"""Google Calendar 7-Day Agenda: merges Google Calendar (read through the API when the assistant's Google key is in place, so each event
carries its id and can be changed) and the iCal feeds in config.json (google_calendar_urls), and his other Google calendars
(google_calendar_extras in config.json, read only) into one list, cached for 10 minutes
in appstate.calendar_cache. A feed of a calendar that is already read through the API is skipped, so nothing shows twice.
services/tasks.py reads that cache (no network) for the Tasks card; get_month_events() reads one month live for the Calendar screen."""

import http.client
import logging
import time
import urllib.request
from datetime import date, datetime, timedelta

import icalendar
import recurring_ical_events

import features
from appstate import calendar_cache
from services import google_calendar as gcal
from services.calendar_shape import shape
from util.config_loader import load_config
from util.logutil import warn_once
from util.tool_ticks import tool_on

log = logging.getLogger("assistant.calendar")

_CALENDAR_CACHE_TTL = 600  # 10 minutes in seconds
_CALENDAR_FAIL_HOLD = 60  # review #19: after a feed failure, serve the cache for 60 s instead of re-fetching


def calendar_timezone(cfg):
    """The calendar's zone: the person's time zone (features.timezone_info: config.json's top-level `timezone`, else
    location.timezone, else the computer's own)."""
    return features.timezone_info(cfg)


def invalidate_cache():
    """Forget the cached agenda, so the next read goes to Google and the feeds. Called after an event is created, changed or deleted."""
    calendar_cache.timestamp = 0
    calendar_cache.fail_until = 0.0
    calendar_cache.events = []  # the Tasks card builds its calendar lines from this list: an old one would keep a deleted event


def _feed_urls(cfg):
    """The saved iCal feed addresses; none while Setup's Calendar tick is off (they stay saved)."""
    if not tool_on("calendar", cfg):
        return []
    return [u for u in (cfg.get("google_calendar_urls") or []) if u and isinstance(u, str)]


def _feed_events(url, tz, start, end):
    """Every event of one iCal feed that touches [start, end], ended ones included. Raises on a network or parse problem."""
    req = urllib.request.Request(url, headers={"User-Agent": features.user_agent()})
    raw_ics = None
    for _attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw_ics = resp.read()
            break
        except (OSError, http.client.HTTPException, ValueError):
            if _attempt == 1:
                raise
            time.sleep(2)
    cal = icalendar.Calendar.from_ical(raw_ics)
    cal_name = str(cal.get("X-WR-CALNAME", "Calendar"))
    events = []
    for ev in recurring_ical_events.of(cal).between(start, end):
        summary = str(ev.get("SUMMARY", "Busy"))
        dtstart = ev.get("DTSTART").dt if ev.get("DTSTART") else None
        if not dtstart:
            continue
        dtend = ev.get("DTEND").dt if ev.get("DTEND") else dtstart

        if not isinstance(dtstart, datetime):
            start_dt = datetime(dtstart.year, dtstart.month, dtstart.day, 0, 0, tzinfo=tz)
            end_dt = datetime(dtend.year, dtend.month, dtend.day, 23, 59, 59, tzinfo=tz)
            if ev.get("DTEND") and datetime(dtend.year, dtend.month, dtend.day, tzinfo=tz) > start_dt:
                end_dt = end_dt - timedelta(days=1)  # Google's all-day DTEND is exclusive
            all_day = True
        else:
            start_dt = dtstart.astimezone(tz)
            end_dt = dtend.astimezone(tz)
            all_day = False
        events.append(shape(cal_name, summary, start_dt, end_dt, all_day))
    return events


def get_calendar_agenda(days=90):
    """{"events": [...]}: upcoming events across Google Calendar and the configured google_calendar_urls in a rolling `days`-day
    window, with the ones that already ended dropped. Cached for 10 minutes; a cached list covering fewer days than asked is
    not reused (the start-up warm-up asks for 8 days, the month agenda for up to 31)."""
    now_ts = time.time()
    fresh = now_ts - calendar_cache.timestamp < _CALENDAR_CACHE_TTL and calendar_cache.days >= days
    if fresh or now_ts < calendar_cache.fail_until:
        return {"events": calendar_cache.events}

    try:
        cfg = load_config()
    except RuntimeError as exc:
        warn_once(log, "calendar config", exc)
        return {"events": []}

    urls = _feed_urls(cfg)
    google_on = gcal.configured()
    if not urls and not google_on:
        return {"events": []}

    tz = calendar_timezone(cfg)
    now = datetime.now(tz)
    window_end = now + timedelta(days=days)

    all_events = []
    feed_failed = False
    skip_ids = set()  # calendars already read through the API
    if google_on:
        g_events = []
        try:
            g_events, _name = gcal.list_events(tz, now - timedelta(days=1), window_end)
            all_events.extend(e for e in g_events if e["_end_key"] >= now_ts)  # drop events that already ended
            skip_ids.add(gcal.calendar_id())
        except (gcal.CalendarError, RuntimeError) as exc:
            warn_once(log, "google calendar", exc)
            print(f"[Calendar] Google Calendar unavailable: {getattr(exc, 'note', type(exc).__name__)}", flush=True)
            feed_failed = True
        x_events, x_failed = gcal.list_extra_events(cfg, tz, now - timedelta(days=1), window_end, g_events)  # his other calendars, read only
        all_events.extend(e for e in x_events if e["_end_key"] >= now_ts)
        skip_ids |= gcal.extra_ids(cfg)
        for label in x_failed:
            print(f"[Calendar] Extra calendar could not be read: {label}", flush=True)
            feed_failed = True
    for url in urls:
        if gcal.feed_calendar_id(url) in skip_ids:
            continue
        try:
            all_events.extend(e for e in _feed_events(url, tz, now - timedelta(days=1), window_end) if e["_end_key"] >= now_ts)
        except Exception as e:  # boundary: one broken feed (network or malformed iCal) must never take the agenda down
            warn_once(log, "calendar feed", e)
            print(f"[Calendar] Error parsing feed: {e}", flush=True)
            feed_failed = True

    all_events.sort(key=lambda x: x.get("_sort_key", 0))

    if feed_failed:
        calendar_cache.fail_until = now_ts + _CALENDAR_FAIL_HOLD
        calendar_cache.events = all_events  # what did answer, so the hold (and the Tasks card) never serves an empty or frozen list
        return {"events": all_events}

    calendar_cache.timestamp = now_ts
    calendar_cache.days = days
    calendar_cache.events = all_events
    return {"events": all_events}


def sources_configured(cfg):
    """True when a calendar can be read at all: Calendar is ticked, and the Google Calendar account
    is set up or config.json lists an iCal feed."""
    return gcal.configured() or bool(_feed_urls(cfg))


def get_month_events(year, month):
    """(events, info) for one calendar month, read live (see get_events_between)."""
    first = date(year, month, 1)
    last = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return get_events_between(first, last)


def get_events_between(first, last):
    """(events, info) for the dates first to last inclusive (date objects), read live and not from the cache, past events
    included. info says whether Google Calendar answered: {"google": "ok" | "off" | "error", "calendar": the calendar's name,
    "note": a line for the screen}."""
    cfg = load_config()  # a RuntimeError here is the caller's to report
    tz = calendar_timezone(cfg)
    start = datetime(first.year, first.month, first.day, tzinfo=tz)
    after = last + timedelta(days=1)
    end = datetime(after.year, after.month, after.day, tzinfo=tz)
    info = {"google": "off", "calendar": "", "note": ""}
    events = []
    skip_ids = set()
    if gcal.configured():
        try:
            g_events, name = gcal.list_events(tz, start, end)
            events.extend(g_events)
            skip_ids.add(gcal.calendar_id())
            info.update(google="ok", calendar=name)
        except (gcal.CalendarError, RuntimeError) as exc:
            warn_once(log, "google calendar", exc)
            info.update(google="error", note=getattr(exc, "note", "Google Calendar could not be used."))
        x_events, x_failed = gcal.list_extra_events(cfg, tz, start, end, events)  # his other calendars, read only
        events.extend(x_events)
        skip_ids |= gcal.extra_ids(cfg)
        if x_failed:
            info["note"] = f"{info['note']} Could not read: {', '.join(x_failed)}.".strip()
    for url in _feed_urls(cfg):
        if gcal.feed_calendar_id(url) in skip_ids:
            continue
        try:
            events.extend(_feed_events(url, tz, start, end))
        except Exception as e:  # boundary: one broken feed (network or malformed iCal) must never take the month down
            warn_once(log, "calendar feed", e)
            print(f"[Calendar] Error parsing feed: {e}", flush=True)
    events.sort(key=lambda x: x.get("_sort_key", 0))
    return events, info
