"""Network Doctor: run its one read-only check and hand the card the parts it shows.

Network Doctor is the owner's own standalone network checker. She never depends on it: when it is missing the card says
so. The check runs only `check --json`, which reads the connection and changes nothing (R-NDR-01 to R-NDR-08,
Developer Guide 13.10). The one thing that changes a setting is a fix he presses a button for, run by
network_doctor_fix.py (R-NDR-23). The tool's exit codes 10 to 14 mean it found a fault, not that it failed."""

import json
import logging
import os
import shutil
import subprocess
import threading
from datetime import datetime, timezone

import settings
from services import network_doctor_devices, network_doctor_tool
from services.network_doctor_history import read_history
from services.network_doctor_offers import clean_offers, clean_undos
from services.network_doctor_verdict import judge, whole_count

log = logging.getLogger("assistant.network_doctor")

TOOL_FILE = os.path.join(
    settings.PROJECT_ROOT, "conf", "network-doctor.txt"
)  # optional: one line, the tool's path
INSTALLED_TOOL = os.path.join(
    os.environ.get("ProgramFiles", r"C:\Program Files"), "Network Doctor", "netdoctor.exe"
)  # where the Network Doctor setup program puts it (R-NDR-09)
CHECK_ARGS = ["check", "--json"]  # the only command she runs
FINDING_CODES = {
    0,
    10,
    11,
    12,
    13,
    14,
}  # healthy, or a fault the tool named (14 is a sign-in page); anything else is a failed run

_lock = threading.Lock()
_busy = False


def reset_for_tests():
    """Let go of the busy flag, so one test never sees another's."""
    global _busy
    with _lock:
        _busy = False


def try_begin():
    """Take the busy flag; False when a check is already running."""
    global _busy
    with _lock:
        if _busy:
            return False
        _busy = True
        return True


def end():
    """Let go of the busy flag."""
    global _busy
    with _lock:
        _busy = False


def find_tool():
    """The tool's path: the one in conf/network-doctor.txt, else the installed copy, else one on the PATH (R-NDR-09)."""
    try:
        with open(TOOL_FILE, encoding="utf-8") as handle:
            named = handle.readline().strip()
        if named and os.path.isfile(named):
            return named
    except OSError:
        pass
    for found in (INSTALLED_TOOL, shutil.which("netdoctor")):
        if found and os.path.isfile(found):
            return found
    return None


# Windows refuses to start the program: 4551 is Smart App Control or another application control policy, 1260 is a
# group policy. Trying again never helps, so the card says what happened instead of "try again" (the owner, 17-NOV-26).
WINDOWS_BLOCKED = {4551, 1260}
BLOCKED_NOTE = (
    "Windows blocked Network Doctor's program file, so the check did not run. "
    "Windows refuses programs it does not recognize, and this one is free and not signed. "
    "To use it, turn Smart App Control off in Windows Security. "
    "Trying again will not help."
)


def _fail(note, **extra):
    """A plain note and no readings."""
    return {"ok": False, "note": note, **extra}


def red_count(data):
    """The devices the tool marks red (new, not trusted and not ignored); 0 when it says none.

    The tool already leaves out the router and every device marked mine or ignored."""
    value = data.get("red_count")
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def devices_watch(data):
    """Whether the count can be trusted: "old" (no red_count: older than 0.5.0), "off" (warnings
    about new devices turned off) or "on". Only "on" may say every device is known (audit 1)."""
    value = data.get("red_count")
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        return "old"
    return "off" if data.get("warn_new_devices") is False else "on"


TOOL_LINES = {  # which tool measured the speed, in plain words, keyed by the name the tool gives
    "Ookla Speedtest": "Measured with Ookla Speedtest.",
    "Cloudflare": "Measured with Cloudflare's speed test.",
}


def _seconds(value):
    """A whole number of seconds from the tool's answer, or 0 when it is missing or not a number."""
    return (
        int(value)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0
        else 0
    )


def age_words(seconds):
    """How old a reading is in plain words, the way the tool says it: "3 minutes ago"."""
    if seconds < 60:
        return "less than a minute ago"
    minutes = seconds // 60
    return "1 minute ago" if minutes == 1 else f"{minutes} minutes ago"


def speed_facts(data):
    """Whether the speed was measured, how old it is, and the tool's plain reason when it was not.

    Builds older than the field count as measured only when the down speed is above 0."""
    reading = data.get("reading") or {}
    down = reading.get("down_mbps")
    if isinstance(reading.get("speed_measured"), bool):
        measured = reading["speed_measured"]
    else:
        measured = isinstance(down, (int, float)) and down > 0
    age = _seconds(data.get("speed_age_seconds")) if measured else 0
    note = ""
    if not measured:
        notes = [str(n) for n in (data.get("notes") or []) if "speed" in str(n).lower()]
        note = " ".join(notes) or "The speed test did not run this time."
    tool = data.get("speed_tool") if isinstance(data.get("speed_tool"), str) else ""
    too_soon = ""
    if age:
        too_soon = next(
            (str(n) for n in (data.get("notes") or []) if "too soon" in str(n).lower()), ""
        )
    return {
        "speed_measured": measured,
        "speed_age_seconds": age,
        "speed_from": age_words(age) if age else "",
        "speed_retry_after_seconds": _seconds(data.get("speed_retry_after_seconds")),
        "speed_note": note,
        "speed_tool_line": TOOL_LINES.get(tool, "") if measured else "",
        "speed_too_soon_note": too_soon,
    }


def hidden_wifi(data, kind):
    """The tool's own words when Windows hides the Wi-Fi details, on Wi-Fi only; empty otherwise."""
    words = data.get("wifi_hidden")
    if kind != "wifi" or not isinstance(words, dict):
        return {"wifi_hidden_headline": "", "wifi_hidden_why": ""}
    headline, why = words.get("headline"), words.get("why")
    if not (isinstance(headline, str) and isinstance(why, str)):
        return {"wifi_hidden_headline": "", "wifi_hidden_why": ""}
    return {"wifi_hidden_headline": headline, "wifi_hidden_why": why}


NOTE_KEYS = ("sign_in", "clock", "vpn_hint")  # the tool's notes the card shows under the verdict (R-NDR-31)


def _text(value):
    """The value when it is text with words in it, else an empty string."""
    return value.strip() if isinstance(value, str) else ""


def exit_line(data):
    """One plain line about where the internet leaves from, in the tool's words, or "" when it names no place (ND-248)."""
    place = _text(data.get("exit_place"))
    return f"Your internet leaves from {place}." if place else ""


def tool_notes(data):
    """The tool's sign-in, clock and VPN notes, each a whole headline and reason in its own words; drop the rest."""
    notes = []
    for key in NOTE_KEYS:
        words = data.get(key)
        if not isinstance(words, dict):
            continue
        headline, why = _text(words.get("headline")), _text(words.get("why"))
        if headline and why:
            notes.append({"kind": key, "headline": headline, "why": why})
    return notes


def _mbps(value):
    """A speed from the tool's answer, or None when it is missing or not a number."""
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0
    return value if ok else None


def speed_recheck(data):
    """The tool's second speed test, when it ran one because the first number looked wrong (R-NDR-32).

    Gives None when it is absent or damaged. The second pair is kept only when that test finished, so an unfinished
    test is never shown as 0 Mbps."""
    raw = data.get("speed_recheck")
    if not isinstance(raw, dict) or not _text(raw.get("headline")):
        return None
    finished = raw.get("finished") is True
    second = (_mbps(raw.get("second_down")), _mbps(raw.get("second_up")))
    return {
        "headline": _text(raw.get("headline")),
        "why": _text(raw.get("why")),
        # The tool names who measured the first pair; older answers leave it out, so fall back to speed_tool.
        "first_tool": _text(raw.get("first_tool")) or _text(data.get("speed_tool")),
        "first_down": _mbps(raw.get("first_down")),
        "first_up": _mbps(raw.get("first_up")),
        "second_tool": _text(raw.get("tool")),
        "finished": finished and None not in second,
        "second_down": second[0] if finished else None,
        "second_up": second[1] if finished else None,
    }


def shape(data):
    """The parts of the tool's answer the card shows."""
    reading = data.get("reading") or {}
    finding = data.get("finding") or {}
    drops = data.get("drops") or {}
    speed = speed_facts(data)
    unknown_count = red_count(data)
    watch = devices_watch(data)
    fixes = clean_offers(data.get("fix_offers"))
    return {
        "ok": True,
        "kind": reading.get("kind", ""),
        "online": bool(reading.get("online")),
        "summary": finding.get("summary", ""),
        "check_first": finding.get("check_first", ""),
        "down_mbps": reading.get("down_mbps"),
        "up_mbps": reading.get("up_mbps"),
        "internet_ms": reading.get("internet_ms"),
        "router_ms": reading.get("router_ms"),
        "internet_loss_pct": reading.get("internet_loss_pct"),
        "router_loss_pct": reading.get("router_loss_pct"),
        "drop_count": whole_count(drops.get("count")),
        "brief_blips": whole_count(drops.get("brief_blips")),
        "drop_pattern": drops.get("pattern", ""),
        "unknown_device_count": unknown_count,
        "devices_watch": watch,
        "advice": list(data.get("bandwidth_advice") or []),
        "fixes": fixes,
        "undos": clean_undos(data.get("undos"), {f["name"] for f in fixes}),
        "notes": tool_notes(data),
        "exit_line": exit_line(data),
        "speed_recheck": speed_recheck(data),
        **speed,
        **hidden_wifi(data, reading.get("kind", "")),
        **judge(data, speed["speed_measured"], unknown_count, watch),
    }


def run_check(runner=None):
    """Run one check and give the card its answer, or a plain note saying why not. Never raises."""
    started = datetime.now(timezone.utc)  # the moment of the check, for the alerts of the last minute (R-NDR-30)
    tool = find_tool()
    if not tool:
        return _fail("Network Doctor is not installed here, so there is nothing to check with.")
    if not try_begin():
        return _fail("A network check is already running. Give it about half a minute.", busy=True)
    try:
        code, out = (runner or network_doctor_tool.run_tool)(tool, CHECK_ARGS)
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("Network Doctor did not run: %s", e)
        if getattr(e, "winerror", None) in WINDOWS_BLOCKED:
            return _fail(BLOCKED_NOTE, blocked=True)
        return _fail("Network Doctor could not run. Try again in a moment.")
    finally:
        end()
    if code not in FINDING_CODES:
        return _fail("Network Doctor stopped without an answer. Try again in a moment.")
    try:
        data = json.loads(out)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return _fail("Network Doctor gave an answer the assistant could not read.")
    answer = shape(data)
    if answer.get("ok"):
        answer["history"] = read_history(tool, now=started)  # read only; a missing file never breaks the check
        # the Devices tab: the tool's saved list, read only (merge-mapper requirement 24)
        answer["saved_devices"] = network_doctor_devices.read_saved(tool, now=started)
    return answer
