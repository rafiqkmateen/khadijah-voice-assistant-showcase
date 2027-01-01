"""The Calendar screen's routes: one month of events, create, change and delete an event on Google
Calendar, and a brief on one event."""

import asyncio
import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from routes.schemas import CalBrief, CalDelete, CalEvent
from routes.security import same_origin_local
from services import event_brief
from services import google_calendar as gcal
from services.calendar_agenda import calendar_timezone, get_month_events, invalidate_cache
from services.tasks import get_month_agenda, refresh_tasks
from util.logutil import warn_once
import settings

log = logging.getLogger("assistant.calendar")
router = APIRouter()
# One change at a time, in the order they came: a change that the page gave up on still runs here, and would else land after the next one.
_one_at_a_time = asyncio.Lock()
# The status of a CalendarError -> the status of the answer; any other becomes 502.
_CODES = {404: 404, 410: 404, 403: 403, 409: 409, 0: 503, 429: 503, 503: 503}


def _no(status, note):
    return JSONResponse({"ok": False, "note": note}, status_code=status)


@router.get("/api/calendar/month")
async def calendar_month(request: Request):
    """One month of events (past ones too), read live: {ok, events, google, calendar, note}. `google` is "ok" when events can be
    created and changed, "off" when no Google key is set up, "error" when Google could not be reached."""
    if not same_origin_local(request):
        return Response(status_code=403)
    try:
        year = int(request.query_params.get("year", ""))
        month = int(request.query_params.get("month", ""))
    except ValueError:
        return _no(400, "year and month must be numbers")
    if not (gcal.YEAR_MIN <= year <= gcal.YEAR_MAX and 1 <= month <= 12):
        return _no(400, "year or month out of range")
    try:
        events, info = await asyncio.to_thread(get_month_events, year, month)
    except RuntimeError:
        return _no(500, "config.json could not be read")
    return {"ok": True, "events": events, **info}


async def _fresh_lists():
    """Forgets the cached agenda and reads it again, so the Tasks card and the Agenda see what Google says now. Returns {ok, tasks, agenda}."""
    invalidate_cache()
    tasks = list(refresh_tasks())
    agenda = None
    try:
        agenda, cal_items = await asyncio.to_thread(get_month_agenda)
        tasks.extend(t for t in cal_items if t not in tasks)  # the Tasks card shows the next 7 days of events too
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as e:
        warn_once(log, "calendar rebuild", e)
    return {"ok": True, "tasks": tasks, "agenda": agenda}


@router.post("/api/calendar/refresh")
async def calendar_refresh(request: Request):
    """The Calendar screen's refresh button: drops the cached agenda and reads Google again."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return await _fresh_lists()


async def _change(label, fn, *args):
    """Runs one blocking Google call. On success the cached agenda is forgotten and rebuilt, so the Tasks list sees the change, and
    the answer carries the fresh task list. On failure the answer carries a plain note for the form."""
    try:
        async with _one_at_a_time:
            await asyncio.to_thread(fn, *args)
    except gcal.CalendarInputError as e:
        return _no(400, str(e))
    except gcal.CalendarError as e:
        print(f"  Calendar event not {label}: status {e.status}", flush=True)
        return _no(_CODES.get(e.status, 502), e.note)
    except RuntimeError:
        return _no(500, "config.json could not be read")
    print(f"  Calendar event {label}", flush=True)
    return await _fresh_lists()


@router.post("/api/calendar/event")
async def calendar_create(request: Request, body: CalEvent):
    """Creates one event on Google Calendar from the form ({title, all_day, start_date, start_time, end_date, end_time, location, description}, and
    new_id, the page's own id for it)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return await _change("created", gcal.create_event, calendar_timezone(settings.config), body.model_dump())


@router.post("/api/calendar/event/update")
async def calendar_update(request: Request, body: CalEvent):
    """Changes the event named by `id` to what the form now says. A repeating event changes only the one occurrence."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return await _change("changed", gcal.update_event, calendar_timezone(settings.config), body.id, body.model_dump())


@router.post("/api/calendar/event/delete")
async def calendar_delete(request: Request, body: CalDelete):
    """Deletes the event named by `id`. A repeating event loses only that one occurrence."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return await _change("deleted", gcal.delete_event, body.id)


@router.post("/api/calendar/event/brief")
async def calendar_brief(request: Request, body: CalBrief):
    """Give a short text by the AI on the event named by `id`, with what was sent to the AI.

    It only reads, so it takes no lock and rebuilds no list."""
    if not same_origin_local(request):
        return Response(status_code=403)
    try:
        return await event_brief.brief(body.id)
    except gcal.CalendarInputError as e:
        return _no(400, str(e))
    except gcal.CalendarError as e:
        print(f"  Calendar event not read: status {e.status}", flush=True)
        return _no(_CODES.get(e.status, 502), e.note)
    except RuntimeError:
        return _no(500, "config.json could not be read")
