"""Tasks.md, calendar items and the month agenda, pushed to the page."""

import asyncio
import calendar
import logging
import os
import threading
import time
from collections import deque
from datetime import datetime

from fastapi import WebSocket

from appstate import background_tasks, calendar_cache
import appstate
from util.errors import WS_GONE
from services.calendar_agenda import calendar_timezone, get_calendar_agenda
from settings import HIDE_TASKS
import settings
from util.action_marks import without_action_marks, without_equals_runs
from util.jsonfile import write_atomic
from util.logutil import warn_once

log = logging.getLogger("assistant")

CALENDAR_PREFIX = "\U0001f4c5"  # every calendar row in TASKS_INFO starts with this mark

# Held for the whole read, change and write of Tasks.md, so a spoken edit and a page edit at the same moment never lose
# a task. Every Tasks.md write in this process takes it (the Tasks screen's tick too, through tick_task_sync).
TASKS_FILE_LOCK = threading.Lock()


def get_tasks_sync():
    """Read available tasks (unchecked '- [ ]' lines) from Tasks.md (sync)."""
    if HIDE_TASKS or not settings.TASKS_DIR:
        return []
    try:
        tasks_path = os.path.join(settings.TASKS_DIR, "Tasks.md")
        with TASKS_FILE_LOCK:  # never read while a write is moving its new file into place
            with open(tasks_path, encoding="utf-8") as f:
                lines = f.readlines()
        return [
            ln.strip().replace("- [ ]", "").strip()
            for ln in lines
            if ln.strip().startswith("- [ ]")
        ]
    except (
        OSError,
        UnicodeDecodeError,
    ) as e:  # was a bare except: (also swallowed Ctrl+C); say why the list is empty
        warn_once(log, "reading Tasks.md", e)
        return []


TASK_MAX_CHARS = 400  # the longest task the Add box, an edit or a spoken change will write


def clean_task_text(text):
    """Stray spaces collapsed, cut at TASK_MAX_CHARS. Empty when nothing is left."""
    return " ".join(str(text or "").split())[:TASK_MAX_CHARS]


_added_ids = deque(maxlen=200)  # ids of the last Adds written, so an Add sent again is not written twice


def add_task_sync(text, new_id=None):
    """Appends `- [ ] text` to Tasks.md (the file's own line endings kept, written whole through a temp file). `text` is
    already cleaned by clean_task_text. The Add box and the spoken add both write through here. The tasks folder is created
    when it does not exist yet. The read and the write happen under TASKS_FILE_LOCK. An Add with a `new_id` that was
    written before writes nothing."""
    os.makedirs(settings.TASKS_DIR, exist_ok=True)  # a first task works on a fresh install
    path = os.path.join(settings.TASKS_DIR, "Tasks.md")
    line = b"- [ ] " + text.encode("utf-8")
    with TASKS_FILE_LOCK:
        if new_id is not None and new_id in _added_ids:
            return
        try:
            with open(path, "rb") as f:
                data = f.read()
        except FileNotFoundError:
            data = b""
        eol = b"\r\n" if b"\r\n" in data else b"\n"
        if data and not data.endswith(b"\n"):
            data += eol
        write_atomic(path, data + line + eol, "wb")
        if new_id is not None:
            _added_ids.append(new_id)  # only once it is written: an Add that failed may be sent again


def _open_text(line):
    """The text of an open `- [ ]` line, or None for any other line."""
    s = line.strip()
    return s.replace("- [ ]", "").strip() if s.startswith("- [ ]") else None


def _eol(line):
    return "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")


def _rewrite(change, must_exist=True):
    """Reads Tasks.md whole (line endings untouched), lets `change(lines)` alter the list, and writes it back through a
    temp file of its own in one move, all under TASKS_FILE_LOCK. `change` returns None when there is nothing to write;
    its result is returned."""
    path = os.path.join(settings.TASKS_DIR, "Tasks.md")
    with TASKS_FILE_LOCK:
        try:
            with open(path, "r", encoding="utf-8", newline="") as f:
                lines = f.readlines()
        except FileNotFoundError:
            if must_exist:
                raise
            lines = []
        result = change(lines)
        if result is None:
            return None
        write_atomic(path, "".join(lines), "w", encoding="utf-8", newline="")
    return result


def edit_task_sync(old, new):
    """Replaces the text of the first open task whose text is `old`; its box, indentation and line ending stay. True, or None
    when no open task has that text."""

    def change(lines):
        for i, line in enumerate(lines):
            if _open_text(line) == old:
                at = line.index("- [ ]") + 5
                lines[i] = line[:at] + " " + new + _eol(line)
                return True
        return None

    return _rewrite(change)


def tick_task_sync(text):
    """Ticks the first open task whose text is `text` (`- [ ]` becomes `- [x]`, line ending kept). True, or None when no
    open task has that text. The same locked write as the other task changes; the Tasks screen's tick route uses it."""

    def change(lines):
        for i, line in enumerate(lines):
            if _open_text(line) == text:
                lines[i] = line.replace("- [ ]", "- [x]", 1)
                return True
        return None

    return _rewrite(change)


_deleted_indent = {}  # task text -> the indentation its line had, so an undo puts a sub-task back indented


def delete_task_sync(text):
    """Removes the first open task whose text is `text`. Returns the line number it had (so an undo can put it back in
    place), or None when no open task has that text."""

    def change(lines):
        for i, line in enumerate(lines):
            if _open_text(line) == text:
                _deleted_indent[text] = line[: line.index("- [ ]")]
                del lines[i]
                return i
        return None

    return _rewrite(change)


def restore_task_sync(text, index):
    """Puts `- [ ] text` back at line `index` (or at the end when the file has become shorter)."""

    def change(lines):
        eol = "\r\n" if any(ln.endswith("\r\n") for ln in lines) else "\n"
        at = max(0, min(int(index), len(lines)))
        if at > 0 and not lines[at - 1].endswith("\n"):
            lines[at - 1] += eol
        lines.insert(at, _deleted_indent.pop(text, "") + "- [ ] " + text + eol)
        return True

    return _rewrite(change, must_exist=False)


def _calendar_labels(events, horizon):
    """Up to 6 different '<calendar emoji> date (time): summary' lines for the events that start before `horizon` (epoch
    seconds), in the order given."""
    items = []
    for e in events:
        if e.get("_sort_key", 0) > horizon:
            continue
        label = (
            "\U0001f4c5 "
            + str(e.get("date_str", ""))
            + " ("
            + str(e.get("time_str", ""))
            + "): "
            + " ".join(str(e.get("summary", "")).split())
        )
        # A title may be a stranger's invitation, and she reads these lines with every question: no
        # hidden command and no false end line. The title was also put on one line above, because a
        # part of it on a line of its own could look like one of her rules. His own tasks are not
        # cleaned: a task is found by its exact words.
        label = without_action_marks(without_equals_runs(label))
        if label not in items:
            items.append(label)
        if len(items) >= 6:
            break
    return items


def calendar_task_items():
    """Calendar events due within 7 days (max 6), read from the cache only. No network."""
    try:
        events = list(calendar_cache.events)
    except (AttributeError, TypeError) as e:
        warn_once(log, "calendar cache read", e)
        return []
    return _calendar_labels(events, time.time() + 7 * 86400)


def refresh_tasks():
    """Re-read Tasks.md and add calendar items from the cache, so edits show up without restarting."""
    appstate.TASKS_INFO = list(get_tasks_sync())
    for t in calendar_task_items():
        if t not in appstate.TASKS_INFO:
            appstate.TASKS_INFO.append(t)
    return appstate.TASKS_INFO


def refresh_data():
    """Refresh tasks. Weather is no longer fetched here: local_digest is the single weather source."""
    refresh_tasks()
    print(f"[{settings.ASSISTANT_NAME}] Tasks: {len(appstate.TASKS_INFO)} loaded", flush=True)


def get_month_agenda():
    """Agenda = rest of this calendar month. Task items = calendar events in the next 7 days (max 6)."""
    tz = calendar_timezone(
        settings.config
    )  # the calendar's own zone, so the month ends where its events do
    now = datetime.now(tz)
    last_day = calendar.monthrange(now.year, now.month)[1]
    month_end = datetime(now.year, now.month, last_day, 23, 59, 59, tzinfo=tz).timestamp()
    days_left = last_day - now.day + 1
    data = get_calendar_agenda(days=max(days_left, 8))
    events = data.get("events", [])
    agenda = [e for e in events if e.get("_sort_key", 0) <= month_end]
    return agenda, _calendar_labels(events, now.timestamp() + 7 * 86400)


async def send_tasks(ws: WebSocket):
    """Push your tasks plus calendar items due within 7 days, then the Agenda (rest of this month)."""
    tasks = list(refresh_tasks())
    agenda = []
    try:
        agenda, cal_items = await asyncio.to_thread(get_month_agenda)
        for t in cal_items:
            if t not in tasks:
                tasks.append(t)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as e:
        warn_once(log, "calendar agenda", e)
        print(f"[Calendar] Agenda error: {e}", flush=True)
    await ws.send_json({"type": "tasks", "tasks": tasks})
    await ws.send_json({"type": "agenda", "events": agenda})


async def _send_tasks_quietly(ws: WebSocket):
    try:
        await send_tasks(ws)
    except WS_GONE as e:  # the page may already be gone; nothing to do about it
        print(f"  Tasks push skipped: {type(e).__name__}", flush=True)


def push_tasks(ws: WebSocket):
    """Review #19: the tasks/agenda refresh runs as its own task, so a slow or dead calendar feed
    (2 tries x 10 s per URL) never sits between the reply and `done`."""
    t = asyncio.create_task(_send_tasks_quietly(ws))
    background_tasks.add(t)
    t.add_done_callback(background_tasks.discard)
