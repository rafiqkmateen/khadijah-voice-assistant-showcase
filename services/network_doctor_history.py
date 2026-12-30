"""Network Doctor history: the weekly speed record and the alerts, read from the tool's own files.

The tool writes `weekly.csv` (one row per weekly check) and, when its alerts file setting is on, `alerts.log` (one
line per alert: time, kind and message, split by tabs) into its results folder. She only reads them: she never
writes them and never needs the tool to run, so a missing file gives a plain message and nothing breaks
(R-NDR-14 to R-NDR-16, CL-099)."""

import csv
import io
import json
import os
from datetime import datetime, timezone

WEEKLY_FILE = "weekly.csv"
ALERTS_FILE = "alerts.log"
INSTALLED_MARKER = "installed.marker"  # the tool's setup program writes it beside the program
CHOICES_FILE = "choices.json"  # the setup program writes it beside the program: which parts the person chose
WEEKS_SHOWN = 8
ALERTS_SHOWN = 10
READ_LIMIT = 256 * 1024  # bytes read from the end of a file; the newest lines are the ones shown
KIND_WORDS = {
    "drop": "Connection drop",
    "slow": "Slow speed",
    "new_device": "New device",
}  # the tool's alert kinds, in plain words
NO_WEEKLY = "No weekly record yet. Network Doctor saves one each time its weekly check runs."
NO_ALERTS = (
    "Alerts are not saved. Switch on the alerts file in Network Doctor to see them here."
)  # the file exists only after that setting is on
EMPTY_WEEKLY = "The weekly record is empty so far."
EMPTY_ALERTS = "No alerts so far."
NO_RECENT_ALERTS = "No alerts in the last minute."
RECENT_SECONDS = 60  # the card lists only alerts written this close to the check, either way (R-NDR-30, CL-255)
BAD_WEEKLY = "The weekly record could not be read."
BAD_ALERTS = "The alerts file could not be read."


def results_dir(tool=None):
    """The tool's results folder: the NETDOCTOR_DIR setting, else the shared folder of an installed copy, else the user's."""
    named = os.environ.get("NETDOCTOR_DIR", "").strip()
    if named:
        return named
    shared = os.environ.get("ProgramData", "")
    if tool and shared and os.path.isfile(os.path.join(os.path.dirname(tool), INSTALLED_MARKER)):
        return os.path.join(shared, "NetworkDoctor")
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    return os.path.join(base, "NetworkDoctor")


def _read_tail(path):
    """The end of a file as text, or None when it is not there or cannot be opened."""
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - READ_LIMIT))
            return handle.read().decode("utf-8", errors="replace")
    except OSError:
        return None


def _when(text, pattern):
    """A time written by the tool (RFC 3339) shown in the page's style, or None when it is not one."""
    try:
        return datetime.fromisoformat(text.strip()).strftime(pattern)
    except ValueError:
        return None


def _number(text):
    """A whole number from a cell, or None."""
    try:
        return round(float(text))
    except ValueError:
        return None


def _weekly(folder):
    """The last weekly checks, oldest first, or the state and plain note when there are none."""
    text = _read_tail(os.path.join(folder, WEEKLY_FILE))
    if text is None:
        return {"state": "missing", "rows": [], "note": NO_WEEKLY}
    if not text.strip():
        return {"state": "empty", "rows": [], "note": EMPTY_WEEKLY}
    rows = []
    try:
        for cells in csv.reader(io.StringIO(text)):
            when = _when(cells[0], "%Y-%m-%d") if len(cells) >= 5 else None
            numbers = [_number(c) for c in cells[1:4]] if when else []
            if when and None not in numbers:
                rows.append(dict(zip(("down_mbps", "up_mbps", "ping_ms"), numbers)) | {"when": when})
    except csv.Error:
        rows = []
    if not rows:
        return {"state": "unreadable", "rows": [], "note": BAD_WEEKLY}
    return {"state": "ok", "rows": rows[-WEEKS_SHOWN:], "note": ""}


def _recent(text, now):
    """True when a time written by the tool is within RECENT_SECONDS of the check's moment, either way (R-NDR-30).

    A time with no zone, or one that cannot be read, is never recent, so its alert is never shown."""
    try:
        written = datetime.fromisoformat(text.strip())
        return abs((written - now).total_seconds()) <= RECENT_SECONDS
    except (ValueError, TypeError):
        return False


def _alerts(folder, now):
    """The alerts from the last minute of the check, newest first, or the state and plain note when there are none."""
    text = _read_tail(os.path.join(folder, ALERTS_FILE))
    if text is None:
        return {"state": "missing", "items": [], "note": NO_ALERTS}
    if not text.strip():
        return {"state": "empty", "items": [], "note": EMPTY_ALERTS}
    items = []
    readable = False
    for line in text.splitlines():
        parts = line.split("\t", 2)
        when = _when(parts[0], "%Y-%m-%d %H%M") if len(parts) == 3 else None
        if when:
            readable = True
            if not _recent(parts[0], now):
                continue
            kind = parts[1].strip()
            items.append(
                {"when": when, "kind": KIND_WORDS.get(kind, kind.replace("_", " ").capitalize()), "message": parts[2].strip()}
            )
    if not readable:
        return {"state": "unreadable", "items": [], "note": BAD_ALERTS}
    return {"state": "ok", "items": items[::-1][:ALERTS_SHOWN], "note": "" if items else NO_RECENT_ALERTS}


def read_choices(tool):
    """The parts the person chose at install, from the file the setup program writes beside the tool, or None.

    None means no file, a damaged one, or a tool with no folder: the choices are then not known."""
    folder = os.path.dirname(tool) if tool else ""
    if not folder:
        return None
    try:
        with open(os.path.join(folder, CHOICES_FILE), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return {"scheduled": data.get("scheduled") is True, "proactive": data.get("proactive") is True}


def read_history(tool=None, now=None):
    """The weekly record and the alerts for the card, only for the parts the person chose. Never raises; never writes.

    With the setup program's choices file the card follows it exactly: a part that was not chosen gives None, and
    the card draws nothing for it. With no file (a copy put in place by hand) a part is shown only when its own
    results file exists. The alerts are only those written within a minute of `now`, the check's moment (a
    datetime with a zone; the current time when not given)."""
    if now is None or now.tzinfo is None:
        now = datetime.now(timezone.utc) if now is None else now.astimezone()
    folder = results_dir(tool)
    chosen = read_choices(tool)
    if chosen is None:
        chosen = {
            "scheduled": os.path.isfile(os.path.join(folder, WEEKLY_FILE)),
            "proactive": os.path.isfile(os.path.join(folder, ALERTS_FILE)),
        }
        known = False
    else:
        known = True
    return {
        "weekly": _weekly(folder) if chosen["scheduled"] else None,
        "alerts": _alerts(folder, now) if chosen["proactive"] else None,
        "chosen": {**chosen, "known": known},
    }
