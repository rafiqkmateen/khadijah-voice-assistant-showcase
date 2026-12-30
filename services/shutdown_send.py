r"""The WhatsApp copy of the shutdown notice (R-SDN-04, CL-341). This laptop only.

scripts\python\shutdown_notice.py leaves each notice in data\shutdown-notice.json, which only it
writes. A few minutes after her start this sends each notice not yet sent the way the morning
brief goes (the invite link first, else the briefing number), with a request id made from the
notice's id so a retry is never sent twice, and records it in data\shutdown-sent.json, which only
this module writes. A notice stays until the bridge answers 200; failed tries wait longer each
time. With nothing pending, or with SHUTDOWN_NOTICE_WHATSAPP or WhatsApp off, it does nothing.
"""

import asyncio
import json
import logging
import os
import re
import time

import settings
from services.whatsapp import post_send
from util.logutil import warn_once

log = logging.getLogger("assistant.shutdown_send")

NOTICE_FILE = os.path.join(settings.DATA_DIR, "shutdown-notice.json")
SENT_FILE = os.path.join(settings.DATA_DIR, "shutdown-sent.json")
FIRST_WAIT = 180  # seconds after her start: the sign-in notice task runs a minute after sign-in
RETRY_FIRST, RETRY_MOST = 300, 3600
KEEP_SENT = 50
_done = set()  # (sent file, id) sent in this run, kept even when saving fails
HEADING = "*Laptop stopped without warning*"


def _pending(path):
    """The notices the script left, as [{id, text}]; none when the file is missing or bad."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as e:
        warn_once(log, "reading the shutdown notice file", e)
        return []
    items = data.get("pending") if isinstance(data, dict) else None
    return [p for p in items or [] if isinstance(p, dict)
            and isinstance(p.get("id"), str) and isinstance(p.get("text"), str)]


def _sent(path):
    """The ids already sent. A file that cannot be read raises, so nothing is sent twice."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    ids = data.get("sent") if isinstance(data, dict) else None
    if not isinstance(ids, list):
        raise ValueError("shutdown-sent.json has the wrong shape")
    return [i for i in ids if isinstance(i, str)]


def _write_sent(path, ids):
    """Write the sent list through a temporary file and a rename."""
    tmp = f"{path}.tmp"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"sent": ids[-KEEP_SENT:]}, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    for attempt in range(5):  # the script reading it at that moment makes the rename fail
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.2)


async def _send_round(notice_path, sent_path):
    """Send what is pending; return (sent now, still waiting)."""
    if not getattr(settings, "SHUTDOWN_NOTICE_WHATSAPP", False):
        return 0, 0
    cfg = settings.config
    if not cfg.get("whatsapp_enabled"):
        return 0, 0
    pending = _pending(notice_path)
    if not pending:
        return 0, 0
    try:
        sent = _sent(sent_path)
    except (OSError, ValueError) as e:
        warn_once(log, "reading shutdown-sent.json", e)
        return 0, 0
    unsaved = [p["id"] for p in pending
               if (str(sent_path), p["id"]) in _done and p["id"] not in sent]
    if unsaved:  # sent earlier, but the list could not be saved then
        sent.extend(unsaved)
        _write_sent(sent_path, sent)
    todo = [p for p in pending if p["id"] not in sent]
    invite = str(cfg.get("whatsapp_briefing_invite") or "").strip()
    number = re.sub(r"\D", "", str(cfg.get("whatsapp_briefing_number") or ""))
    if not todo or (not invite and not number):
        return 0, 0
    count = 0
    for item in todo:
        status, _ = await post_send(f"{HEADING}\n{item['text']}", number=number,
                                    invite=invite or None, request_id=f"shutdown-{item['id']}")
        if status != 200:
            log.info("Shutdown notice not sent yet (%s); it is kept for the next try", status)
            break
        _done.add((str(sent_path), item["id"]))
        sent.append(item["id"])
        _write_sent(sent_path, sent)
        count += 1
    return count, len(todo) - count


async def send_pending(notice_path=NOTICE_FILE, sent_path=SENT_FILE):
    """Send each pending notice not yet sent, once; return how many were sent now."""
    return (await _send_round(notice_path, sent_path))[0]


async def shutdown_send_loop():
    """Wait for her start to settle, then send; retry with longer waits until none is left."""
    await asyncio.sleep(FIRST_WAIT)
    wait = RETRY_FIRST
    while True:
        try:
            _, left = await _send_round(NOTICE_FILE, SENT_FILE)
        except Exception as e:  # boundary: a fault here must not stop her
            warn_once(log, "shutdown notice send", e)
            left = 1
        if not left:
            return
        await asyncio.sleep(wait)
        wait = min(wait * 2, RETRY_MOST)
