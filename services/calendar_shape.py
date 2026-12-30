"""One shape for a calendar event, whichever source it came from (an iCal feed or the Google Calendar API), so the Tasks list,
the month grid and the Agenda list read events the same way. The day and the time are written in this PC's own style
(util/clock_style.py): the 24-hour clock or the 12-hour one, the month first or the day first."""

from util import clock_style


def shape(calendar_name, summary, start_dt, end_dt, all_day, **extra):
    """start_dt and end_dt are aware datetimes in the calendar's own zone. For an all-day event end_dt is the last second of its
    last day (the rule the iCal feeds have always used). `extra` carries what only some sources know (id, editable, location...)."""
    ev = {
        "calendar": calendar_name,
        "summary": summary,
        "start_iso": start_dt.isoformat(),
        "_sort_key": start_dt.timestamp(),
        "_end_key": end_dt.timestamp(),
        "all_day": all_day,
        "date_str": clock_style.short_day(start_dt),
        "time_str": "All day" if all_day else clock_style.clock(start_dt),
        "start_date": start_dt.strftime("%Y-%m-%d"),
        "end_date": end_dt.strftime("%Y-%m-%d"),
        "start_time": "" if all_day else start_dt.strftime("%H:%M"),
        "end_time": "" if all_day else end_dt.strftime("%H:%M"),
        "editable": False,
    }
    ev.update(extra)
    return ev
