"""Network Doctor's saved device list for the card's Devices tab, and its Trust and Rescan buttons.

Network Doctor writes `devices-last.json` in its results folder (its own look every 30 minutes,
its page's Rescan, or `devices --json`). The card reads that file as untrusted: a missing,
broken or oversized file gives a plain note, never an error. Rescan runs `devices --json` only.
Trust runs `known add` for an address already in the saved list, with a filtered name, then
`devices --json`. The program is always given a list of arguments, never a shell line
(merge-mapper requirements 24 to 31)."""

import json
import logging
import os
import subprocess
from datetime import datetime, timezone

from services import network_doctor_tool
from services.network_doctor_history import results_dir

log = logging.getLogger("assistant.network_doctor_devices")

DEVICES_FILE = "devices-last.json"
MAX_BYTES = 256 * 1024  # a list larger than this is refused unread
MAX_DEVICES = 512
STALE_SECONDS = 7200  # older than 2 hours: shown with its time, never blinks
SKEW_SECONDS = 300  # a list up to 5 minutes "ahead" of the clock is still fresh
NAME_MAX = 40
DEVICES_ARGS = ["devices", "--json"]
KNOWN_ADD = ["known", "add"]
NAME_MARKS = " .'-"  # besides letters and digits, the only marks a name keeps

NO_TOOL = "Network Doctor is not installed here, so there is no device list."
NO_LIST = "No saved device list yet. Network Doctor saves one every 30 minutes."
BAD_LIST = "The saved device list could not be read."
BIG_LIST = "The saved device list is too large to show."
NOT_IN_LIST = "That device is not in the saved list, so it was not trusted."
OLD_LIST = "The saved device list is over 2 hours old, so nothing was trusted. Press Rescan first."
NOT_SAVED = "Network Doctor could not mark that device as known."
NO_NEW_LIST = "Network Doctor could not look at the network just now; this is the last saved list."
NOT_RUN = "Network Doctor could not run. Try again in a moment."


def _find_tool():
    """The program's path, looked up at call time (services.network_doctor.find_tool)."""
    from services import network_doctor  # here, not at the top: network_doctor imports this file

    return network_doctor.find_tool()


def _now(now=None):
    """The moment to judge freshness by, always with its time zone."""
    return now if now is not None else datetime.now(timezone.utc)


def parse_time(text):
    """An aware datetime from the list's RFC 3339 time (a final Z allowed), or None."""
    if not isinstance(text, str) or not text.strip():
        return None
    text = text.strip()
    if text[-1] in "Zz":
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else None


def clean_name(text):
    """Keep letters, digits, space and .'- only, at most NAME_MAX characters."""
    if not isinstance(text, str):
        return ""
    kept = "".join(c for c in text if c.isalpha() or c.isdigit() or c in NAME_MARKS)
    return kept[:NAME_MAX].strip()


def _cut(value):
    """A shown text value: text only, at most NAME_MAX characters."""
    return value[:NAME_MAX] if isinstance(value, str) else ""


def _mac_key(text):
    """A hardware address for comparing: upper case, colons."""
    return text.strip().upper().replace("-", ":") if isinstance(text, str) else ""


def _note(note):
    """A plain note in place of a list; nothing blinks."""
    return {"ok": False, "note": note, "alert": False, "red_count": 0}


def _checked_words(moment):
    """The list's time in plain words, in this computer's time: "13 Dec 21:27"."""
    local = moment.astimezone()
    return f"{local.day} {local.strftime('%b %H:%M')}"


def _device(raw):
    """One device as the card shows it, with its texts cut to NAME_MAX."""
    shown = {
        "name": _cut(raw.get("name")),
        "maker": _cut(raw.get("maker")),
        "ip": _cut(raw.get("ip")),
        "mac": _cut(raw.get("mac")),
        "known": raw.get("known") is True,
        "red": raw.get("red") is True,
    }
    if isinstance(raw.get("label"), str):
        shown["label"] = _cut(raw["label"])
    if raw.get("state") in ("mine", "not-mine", "ignored"):
        shown["state"] = raw["state"]
    for flag in ("this_computer", "router"):
        if raw.get(flag) is True:
            shown[flag] = True
    return shown


def _shape(data, now):
    """The card's answer from the list's parsed JSON, or a note when it is not a good list."""
    if not isinstance(data, dict):
        return _note(BAD_LIST)
    devices = data.get("devices")
    if not isinstance(devices, list):
        return _note(BAD_LIST)
    if len(devices) > MAX_DEVICES:
        return _note(BIG_LIST)
    if not all(isinstance(d, dict) for d in devices):
        return _note(BAD_LIST)
    red = data.get("red_count")
    if isinstance(red, bool) or not isinstance(red, int) or not 0 <= red <= len(devices):
        return _note(BAD_LIST)
    moment = parse_time(data.get("time"))
    age = (now - moment).total_seconds() if moment is not None else None
    fresh = age is not None and -SKEW_SECONDS <= age <= STALE_SECONDS
    page = data.get("router_page")
    return {
        "ok": True,
        "fresh": fresh,
        "alert": fresh and red > 0,
        "time": data["time"] if moment is not None else "",
        "checked": _checked_words(moment) if moment is not None else "unknown",
        "red_count": red,
        "warn_new_devices": data.get("warn_new_devices") is True,
        "router_page": page if isinstance(page, str) and len(page) <= 200 else "",
        "devices": [_device(d) for d in devices],
    }


def read_saved(tool=None, now=None):
    """Read the saved list from the results folder; a plain note when it cannot. Never raises."""
    now = _now(now)
    try:
        tool = tool if tool is not None else _find_tool()
        path = os.path.join(results_dir(tool), DEVICES_FILE)
        with open(path, "rb") as handle:
            raw = handle.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return _note(NO_LIST)
    except OSError as e:
        log.warning("saved device list not read: %s", e)
        return _note(BAD_LIST)
    if len(raw) > MAX_BYTES:
        return _note(BIG_LIST)
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError, RecursionError):  # deep nesting too (audit 2)
        return _note(BAD_LIST)
    try:
        return _shape(data, now)
    except (TypeError, ValueError, OverflowError, OSError) as e:  # OSError: a pre-1970 time
        log.warning("saved device list not shaped: %s", e)
        return _note(BAD_LIST)


def _run(runner, tool, args):
    """Run one command; its exit code and {}, or None and what to tell the card when the program
    would not start."""
    try:
        code, _ = (runner or network_doctor_tool.run_tool)(tool, args)
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("Network Doctor did not run: %s", e)
        if network_doctor_tool.was_blocked(e):
            return None, {"note": network_doctor_tool.BLOCKED_NOTE, "blocked": True}
        return None, {"note": NOT_RUN}
    return code, {}


def _look(tool, runner, now):
    """Run `devices --json` and answer with the new list, or the last saved one and a note.

    Exit 1 means no new saved answer (the look failed or the file was not written), never
    "nothing red": the saved list stays the answer."""
    code, failed = _run(runner, tool, DEVICES_ARGS)
    if code == 0:
        answer = read_saved(tool, now=now)
        answer["new"] = True
        return answer
    answer = read_saved(tool, now=now)
    answer["new"] = False
    if failed:
        answer.update(failed)
    elif answer.get("ok"):
        answer["note"] = NO_NEW_LIST
    return answer


def rescan(runner=None, now=None):
    """Rescan: run `devices --json` only, and give the list it saved."""
    tool = _find_tool()
    if not tool:
        return dict(_note(NO_TOOL), new=False)
    return _look(tool, runner, _now(now))


def trust(mac, name, runner=None, now=None):
    """Trust one device in the saved list: `known add` with its address and a filtered name.

    Anything not in the saved list, or a list over 2 hours old, is refused and nothing runs.
    Then the list is looked at
    again, so the blink clears at once."""
    now = _now(now)
    tool = _find_tool()
    if not tool:
        return dict(_note(NO_TOOL), refused=True)
    key = _mac_key(mac)
    saved = read_saved(tool, now=now)
    match = None
    if key and saved.get("ok"):
        match = next((d["mac"] for d in saved["devices"]
                      if d["mac"] and _mac_key(d["mac"]) == key), None)  # fmt: skip
    if match is None:
        return dict(_note(NOT_IN_LIST), refused=True)
    if not saved.get("fresh"):  # an old list may name a device that left (audit 5)
        return dict(_note(OLD_LIST), refused=True)
    args = [*KNOWN_ADD, match]
    cleaned = clean_name(name)
    if cleaned:
        args.append(cleaned)
    code, failed = _run(runner, tool, args)
    if code != 0:
        return {**_note(NOT_SAVED), **failed}
    return _look(tool, runner, now)
