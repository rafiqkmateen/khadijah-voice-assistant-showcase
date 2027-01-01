"""Google Calendar through a service account: list, create, change and delete events on the calendar the person shared with it.

The key is in the Windows credential store, in pieces (util.config_loader, put there by scripts/python/set_key.py; never a file
in the project, never printed or logged). The scope is the narrowest
one that can write events. Nothing here is started in the background: the Calendar screen asks, one call at a time.
Every function is blocking, so callers run it through asyncio.to_thread."""

import json
import logging
import re
import threading
from datetime import datetime, timedelta
from urllib.parse import quote, unquote

import features
from services.calendar_shape import shape
from util import config_loader
from util.config_loader import load_config
from util.tool_ticks import tool_on

log = logging.getLogger("assistant.gcal")

KEY_NAME = "google_service_account"  # the credential store's name for the key (config_loader.BIG_SECRETS)
API = "https://www.googleapis.com/calendar/v3"
SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
TIMEOUT_SECONDS = 15
MAX_PAGES = 8  # 250 events a page: a month never needs more
TITLE_MAX = 200
LOCATION_MAX = 200
DESCRIPTION_MAX = 2000
YEAR_MIN, YEAR_MAX = 2000, 2100


class CalendarError(Exception):
    """Google, the key or the network said no. `status` is Google's HTTP status, or 0 when it is not set up here; `note` is a
    plain line safe to show on the screen (it never carries Google's own text, the key or an address)."""

    def __init__(self, status, note):
        super().__init__(note)
        self.status = status
        self.note = note


class CalendarInputError(ValueError):
    """What was typed into the event form cannot be saved; str(error) says what to fix."""


def _ticked():
    """False while Setup's Calendar tick is off: no account is asked; nothing saved is cleared."""
    return tool_on("calendar", features.saved_config())


def configured():
    """True when the Google key is saved and Calendar is ticked; it does not say the key works."""
    return _ticked() and bool(config_loader.read_big_secret(KEY_NAME))


_lock = threading.Lock()
_session = None  # one signed-in session; it refreshes its own token
_cal_id = None  # the calendar chosen on first use


def _get_session():
    global _session
    with _lock:
        if _session is None:
            try:
                from google.auth.transport.requests import AuthorizedSession
                from google.oauth2 import service_account
            except ImportError:
                raise CalendarError(0, "The Google sign-in package (google-auth) is not installed.") from None
            try:
                info = json.loads(config_loader.read_big_secret(KEY_NAME))
                creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
            except (OSError, ValueError, KeyError, TypeError):
                raise CalendarError(0, "The Google key could not be read.") from None
            _session = AuthorizedSession(creds)
        return _session


def _note_for(status):
    if status == 403:
        return "Google says this calendar is not shared with the assistant for changes."
    if status in (404, 410):
        return "That event is no longer on the calendar."
    if status == 409:
        return "That event is already on the calendar."
    if status == 400:
        return "Google did not accept that event."
    if status == 401:
        return "Google did not accept the assistant's key."
    if status == 429:
        return "Google asked for a pause. Try again in a minute."
    return "Google Calendar answered with an error."


def _request(method, path, params=None, body=None):
    """One call to the Calendar API. Returns the parsed answer, or None for 204 No Content."""
    if not _ticked():
        raise CalendarError(0, "Calendar is turned off in Settings.")
    session = _get_session()
    from google.auth.exceptions import GoogleAuthError

    try:
        r = session.request(method, API + path, params=params, json=body, timeout=TIMEOUT_SECONDS)
    except GoogleAuthError:
        raise CalendarError(401, _note_for(401)) from None
    except OSError:  # requests' own errors (timeout, no connection) are OSError subclasses
        raise CalendarError(503, "Google Calendar could not be reached.") from None
    if r.status_code == 204:
        return None
    if r.status_code >= 400:
        log.warning("Google Calendar %s answered %s", method, r.status_code)
        raise CalendarError(r.status_code, _note_for(r.status_code))
    try:
        return r.json()
    except ValueError:
        raise CalendarError(502, "Google Calendar sent an answer that could not be read.") from None


# ---- which calendar ----

_FEED_ID = re.compile(r"/calendar/ical/([^/]+)/")


def feed_calendar_id(url):
    """The calendar id inside a private iCal feed address, or None. It lets the agenda skip the feed of the calendar that is
    already read through the API, so no event shows twice."""
    m = _FEED_ID.search(str(url or ""))
    return unquote(m.group(1)) if m else None


def _candidates(cfg):
    own = str(cfg.get("google_calendar_id") or "").strip()
    if own:
        return [own]
    ids = []
    for url in cfg.get("google_calendar_urls") or []:
        cid = feed_calendar_id(url)
        if cid and "#" not in cid and cid not in ids:  # holiday and birthday calendars carry a # and are never written to
            ids.append(cid)
    return ids


def calendar_id():
    """The calendar events are read from and written to: `google_calendar_id` in config.json when set, else the first calendar in
    `google_calendar_urls` that the assistant's Google account can see."""
    global _cal_id
    if _cal_id:
        return _cal_id
    if not configured():
        raise CalendarError(0, "Google Calendar is not connected.")
    try:
        cfg = load_config()
    except RuntimeError:
        raise CalendarError(0, "config.json could not be read.") from None
    candidates = _candidates(cfg)
    if not candidates:
        raise CalendarError(0, "No calendar to use: add google_calendar_id to config.json.")
    last = None
    for cid in candidates:
        try:
            _request("GET", f"/calendars/{quote(cid, safe='')}/events", params={"maxResults": 1})
        except CalendarError as e:
            last = e
            if e.status in (403, 404):
                continue  # not shared with the assistant's Google account: try the next one
            raise
        _cal_id = cid
        return cid
    raise last


# ---- reading ----


def _shape_item(item, calendar_name, tz, extra=False):
    """One Google event as the page's event shape, or None for a cancelled or unreadable one. An event of an extra calendar
    (`extra`) is read only (no id, so nothing can be changed through it) and, when Google sends no title (a free/busy
    calendar), reads "Busy"."""
    if item.get("status") == "cancelled":
        return None
    start, end = item.get("start") or {}, item.get("end") or {}
    try:
        if "date" in start:
            first = datetime.strptime(start["date"], "%Y-%m-%d").replace(tzinfo=tz)
            after = datetime.strptime(end.get("date") or start["date"], "%Y-%m-%d").replace(tzinfo=tz)  # Google's end is exclusive
            last = after - timedelta(days=1) if after > first else first
            start_dt, end_dt, all_day = first, last.replace(hour=23, minute=59, second=59), True
        else:
            start_dt = datetime.fromisoformat(start["dateTime"]).astimezone(tz)
            end_dt = datetime.fromisoformat(end.get("dateTime") or start["dateTime"]).astimezone(tz)
            all_day = False
    except (KeyError, ValueError, TypeError):
        return None
    return shape(
        calendar_name,
        str(item.get("summary") or ("Busy" if extra else "(no title)")),
        start_dt,
        end_dt,
        all_day,
        id="" if extra else str(item.get("id") or ""),
        editable=bool(item.get("id")) and not extra,
        location=str(item.get("location") or ""),
        description=str(item.get("description") or ""),
        recurring=bool(item.get("recurringEventId")),
        _uid=str(item.get("iCalUID") or ""),  # only used to show one event once when two calendars hold it
    )


def _read_calendar(cid, tz, start, end, extra_name=None):
    """(events, the calendar's name) for one calendar. `extra_name` is None for the writable calendar; for an extra calendar it is
    the name set in config.json ("" when none), which then labels its events, else Google's own name, else the id."""
    params = {
        "timeMin": start.isoformat(),
        "timeMax": end.isoformat(),
        "singleEvents": "true",
        "orderBy": "startTime",
        "maxResults": 250,
    }
    extra = extra_name is not None
    events, name = [], extra_name or "Calendar"
    for _ in range(MAX_PAGES):
        data = _request("GET", f"/calendars/{quote(cid, safe='')}/events", params=params) or {}
        name = extra_name or str(data.get("summary") or (cid if extra else name))
        for item in data.get("items") or []:
            ev = _shape_item(item, name, tz, extra)
            if ev:
                events.append(ev)
        token = data.get("nextPageToken")
        if not token:
            break
        params["pageToken"] = token
    return events, name


def list_events(tz, start, end):
    """(events, calendar name) for the events that touch [start, end] (aware datetimes), repeating events expanded."""
    return _read_calendar(calendar_id(), tz, start, end)


def extra_calendars(cfg, skip=""):
    """[(calendar id, name or "")] from `google_calendar_extras` in config.json: his other Google calendars, read only. Each entry
    is an id, or {"id": ..., "name": ...}. Blanks, repeats and `skip` (the writable calendar) are left out."""
    raw = cfg.get("google_calendar_extras")
    out, seen = [], {skip}
    for entry in raw if isinstance(raw, list) else []:
        cid, name = (entry.get("id"), entry.get("name")) if isinstance(entry, dict) else (entry, "")
        cid = str(cid or "").strip()
        if cid and cid not in seen:
            seen.add(cid)
            out.append((cid, str(name or "").strip()))
    return out


def list_extra_events(cfg, tz, start, end, known=()):
    """(events, failed) for his extra calendars (named in the config `cfg` the caller already loaded): every event that touches
    [start, end], and the labels of the calendars that could not be read (one failing never takes the others away). Only GET
    calls go to them. `known` is the writable calendar's events: an event held on both is shown once, as the writable copy."""
    try:
        main_id = calendar_id()
    except CalendarError:
        main_id = ""
    seen = {(e.get("_uid"), e["start_iso"]) for e in known if e.get("_uid")}
    events, failed = [], []
    for cid, name in extra_calendars(cfg, skip=main_id):
        try:
            found, _label = _read_calendar(cid, tz, start, end, extra_name=name)
        except CalendarError as exc:
            log.warning("Extra calendar could not be read (%s)", exc.status)
            failed.append(name or cid)
            continue
        for ev in found:
            key = (ev.get("_uid"), ev["start_iso"])
            if ev.get("_uid") and key in seen:
                continue
            seen.add(key)
            events.append(ev)
    return events, failed


def extra_ids(cfg):
    """The ids of his extra calendars, so a feed of one of them is not read twice."""
    return {cid for cid, _name in extra_calendars(cfg)}


# ---- writing ----


def _single_line(value, limit, what):
    text = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", str(value or ""))).strip()
    if len(text) > limit:
        raise CalendarInputError(f"The {what} is too long (the limit is {limit} characters).")
    return text


def _multi_line(value, limit, what):
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(value or "").replace("\r\n", "\n").replace("\r", "\n")).strip()
    if len(text) > limit:
        raise CalendarInputError(f"The {what} is too long (the limit is {limit} characters).")
    return text


def _date(value, what):
    try:
        d = datetime.strptime(str(value or ""), "%Y-%m-%d")
    except ValueError:
        raise CalendarInputError(f"Pick the {what} date.") from None
    if not YEAR_MIN <= d.year <= YEAR_MAX:
        raise CalendarInputError(f"The {what} date is out of range.")
    return d


def _time(value, what):
    try:
        return datetime.strptime(str(value or ""), "%H:%M")
    except ValueError:
        raise CalendarInputError(f"Pick the {what} time.") from None


def parse_fields(body):
    """The event form, checked and cleaned: {title, all_day, start (date or datetime), end, location, description}, with naive
    datetimes in the calendar's zone. Raises CalendarInputError with a line for the form."""
    title = _single_line(body.get("title"), TITLE_MAX, "title")
    if not title:
        raise CalendarInputError("Give the event a title.")
    all_day = body.get("all_day") is True
    first = _date(body.get("start_date"), "start")
    last = _date(body.get("end_date") or body.get("start_date"), "end")
    if all_day:
        if last < first:
            raise CalendarInputError("The end date is before the start date.")
        start, end = first, last
    else:
        t0, t1 = _time(body.get("start_time"), "start"), _time(body.get("end_time"), "end")
        start = datetime.combine(first.date(), t0.time())
        end = datetime.combine(last.date(), t1.time())
        if end <= start:
            raise CalendarInputError("The end must be after the start.")
    return {
        "title": title,
        "all_day": all_day,
        "start": start,
        "end": end,
        "location": _single_line(body.get("location"), LOCATION_MAX, "location"),
        "description": _multi_line(body.get("description"), DESCRIPTION_MAX, "description"),
    }


def _google_body(fields, tz, patch):
    """The request body. A change (patch) names the fields it clears with null, so an all-day event can become a timed one."""
    zone = getattr(tz, "key", None)  # the zone's name; None for the computer's own offset (features.timezone_info), which has no name
    if fields["all_day"]:
        start = {"date": fields["start"].strftime("%Y-%m-%d")}
        end = {"date": (fields["end"] + timedelta(days=1)).strftime("%Y-%m-%d")}  # Google's all-day end is exclusive
        if patch:
            for part in (start, end):
                part["dateTime"] = None
                part["timeZone"] = None
    else:
        if zone:
            start = {"dateTime": fields["start"].isoformat(), "timeZone": zone}
            end = {"dateTime": fields["end"].isoformat(), "timeZone": zone}
        else:  # no zone name: send the time with its offset instead, so it is never read as UTC
            start = {"dateTime": fields["start"].replace(tzinfo=tz).isoformat()}
            end = {"dateTime": fields["end"].replace(tzinfo=tz).isoformat()}
        if patch:
            start["date"] = None
            end["date"] = None
    body = {"summary": fields["title"], "start": start, "end": end}
    if patch:
        body["location"] = fields["location"] or None
        body["description"] = fields["description"] or None
    else:
        if fields["location"]:
            body["location"] = fields["location"]
        if fields["description"]:
            body["description"] = fields["description"]
    return body


_EVENT_ID = re.compile(r"^[A-Za-z0-9_@.\-]{1,1024}$")


def _event_path(event_id):
    known = isinstance(event_id, str) and _EVENT_ID.fullmatch(event_id)
    if not known or not event_id.strip("."):
        raise CalendarInputError("That event cannot be changed.")
    return f"/calendars/{quote(calendar_id(), safe='')}/events/{quote(event_id, safe='')}"


_NEW_ID = re.compile(r"[0-9a-f]{32}")  # an id made by the page; Google takes small letters a to v and digits


def create_event(tz, body):
    """Adds one event. With the page's own `new_id` Google can tell the same event sent twice and answers 409; nothing is
    changed here then, as this may be the older of the two: the page decides."""
    fields = parse_fields(body)
    new_id = body.get("new_id")
    if new_id is not None and not (isinstance(new_id, str) and _NEW_ID.fullmatch(new_id)):
        raise CalendarInputError("That event cannot be added.")
    cid = calendar_id()
    event = _google_body(fields, tz, False)
    if new_id is not None:
        event["id"] = new_id
    data = _request("POST", f"/calendars/{quote(cid, safe='')}/events", body=event) or {}
    if data.get("status") == "cancelled":  # the id of a deleted event: nothing stands on the calendar, so it is no yes
        raise CalendarError(409, _note_for(409))
    return _shape_item(data, "Calendar", tz)


READ_REFUSED = "Google says this calendar is not shared with the assistant."


def read_event(tz, event_id):
    """Read one event by its id, in the shape of the month's events. A cancelled one is gone."""
    try:
        data = _request("GET", _event_path(event_id)) or {}
    except CalendarInputError:  # its own line is about a change, as that of a 403 is
        raise CalendarInputError("That event could not be read.") from None
    except CalendarError as e:
        raise CalendarError(e.status, READ_REFUSED if e.status == 403 else e.note) from None
    if data.get("status") == "cancelled":  # Google still sends a deleted event
        raise CalendarError(404, _note_for(404))
    event = _shape_item(data, "Calendar", tz)
    if event is None:
        raise CalendarError(502, "Google Calendar sent an answer that could not be read.")
    return event


def update_event(tz, event_id, body):
    fields = parse_fields(body)
    data = _request("PATCH", _event_path(event_id), body=_google_body(fields, tz, True)) or {}
    if data.get("status") == "cancelled":  # deleted elsewhere: Google may still answer yes, with the deleted event
        raise CalendarError(404, _note_for(404))
    return _shape_item(data, "Calendar", tz)


def delete_event(event_id):
    _request("DELETE", _event_path(event_id))
