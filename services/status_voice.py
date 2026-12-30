"""Spoken status of her own parts (R-CMD-14): "system status" gives every part, and "is your
WhatsApp bridge up" (or server, voice, debug Chrome, Bluetooth batteries) gives that part.

Answered from the live health check at the time asked, with no model call. The check's own words
are said as they are, so "Turned off in settings." is never turned into "up". The address (her
name) may lead the question, built lazily the same way services/claude_restart_voice.py does,
because the name is only known after settings.load(). The batteries line gives every connected
device's level, the low ones first (CL-357)."""

import logging
import re

from services import health, peripherals
from util.logutil import warn_once
from voice.commands import COMMAND_TAIL, address_pattern, command_lead

log = logging.getLogger("assistant.status_voice")

MAX_WORDS = 16
_FULL = (
    r"(?:(?:give|tell)\s+me\s+(?:a\s+|your\s+|the\s+)?|what(?:'s|\s+is)\s+(?:your\s+|the\s+)?"
    r"|check\s+(?:your\s+|the\s+)?)?"
    r"(?:your\s+)?system\s+status(?:\s+report)?"
)
_GREETING = r"^\s*(?:hey|hi)[,\s]+"  # "hey <her name>, ..." only when her name follows
_PARTS = {
    "whatsapp": r"(?:whats\s*app|what(?:'s|\s+is)\s+that)\s+bridge",
    "server": r"server",
    "voice": r"voice",
    "chrome": r"debug\s+chrome",
    "batteries": r"bluetooth\s+batter(?:y|ies)",
}
_PART = r"(?P<part>" + "|".join(f"(?P<{k}>{v})" for k, v in _PARTS.items()) + r")"
_STATE = r"(?:up(?:\s+and\s+running)?|running|ready|connected|working|online|low)"
_WHOSE = (  # "my" and "any" only before the two parts that cannot be mistaken for another one
    r"(?:(?:your|the)\s+|(?:my|any)\s+(?=bluetooth|whats\s*app|what(?:'s|\s+is)\s+that))?"
)
_STILL = r"(?:still\s+)?"
_ONE = (
    r"(?:(?:is|are)\s+" + _WHOSE + _PART + r"\s+" + _STILL + _STATE
    + r"|tell\s+me\s+(?:if|whether)\s+" + _WHOSE + _PART.replace("?P<", "?P<t_")
    + r"\s+(?:is|are)\s+" + _STILL + _STATE + r")"
)
_compiled = {"address": None, "full": None, "one": None, "greeting": None}


def _patterns():
    address = address_pattern()
    if _compiled["address"] != address:
        lead = command_lead(address)
        _compiled["address"] = address
        _compiled["full"] = re.compile(lead + _FULL + COMMAND_TAIL, re.I)
        _compiled["one"] = re.compile(lead + _ONE + COMMAND_TAIL, re.I)
        _compiled["greeting"] = re.compile(_GREETING + r"(?=" + address + r")", re.I)
    return _compiled["full"], _compiled["one"], _compiled["greeting"]


def _which(text):
    """'all', one part id, or None when the words are not a status question about her parts."""
    full, one, greeting = _patterns()
    text = greeting.sub("", text, count=1)
    if full.match(text):
        return "all"
    found = one.match(text)
    if not found:
        return None
    return next(k for k in _PARTS if found.group(k) or found.group("t_" + k))


def _sentence(text):
    text = str(text or "").strip()
    return text if text.endswith((".", "!", "?")) else text + "."


def _part_line(snap, pid):
    """The check's own words for one part, or None when the check does not list it."""
    found = next((p for p in snap.get("parts") or [] if p and p.get("id") == pid), None)
    if not found:
        return None
    return f"{found.get('label') or pid}: {_sentence(found.get('detail'))}"


def _voice_line(snap):
    ready = snap.get("voice_ready")
    if ready is None:
        return None
    return "Voice: ready." if ready else "Voice: not ready."


def _battery_line(snap):
    if not peripherals.batteries_read():
        return "Bluetooth batteries: not read just now, so I can't say whether any are low."
    every = [d for d in snap.get("batteries") or [] if d and d.get("name")]
    low = [d for d in snap.get("low_batteries") or [] if d and d.get("name")]
    if not every and not low:
        return "Bluetooth batteries: no connected device reports a level."
    if not low:
        return f"Bluetooth batteries, none low: {_levels(every)}."
    low_names = {d["name"] for d in low}
    rest = [d for d in every if d["name"] not in low_names]
    line = f"Bluetooth batteries low: {_levels(low)}."
    return f"{line} Not low: {_levels(rest)}." if rest else line


def _levels(devices):
    return ", ".join(f"{d['name']} at {d['level']} percent" for d in devices)


def _answer(snap, which):
    if which == "all":
        lines = [
            _part_line(snap, "server"),
            _part_line(snap, "whatsapp"),
            _voice_line(snap),
            _part_line(snap, "chrome"),  # left out when debug Chrome is not used
            _battery_line(snap),
        ]
        return " ".join(line for line in lines if line)
    if which == "voice":
        return _voice_line(snap) or "Voice: no local voice in use, so there is nothing to check."
    if which == "batteries":
        return _battery_line(snap)
    if which == "chrome":
        return _part_line(snap, "chrome") or "Debug Chrome: not in use on this setup."
    return _part_line(snap, which) or f"{which.capitalize()}: not in the health check."


async def reply(user_text):
    """The spoken status line, or None when the words are not a status question about her parts."""
    if not user_text or len(user_text.split()) > MAX_WORDS:
        return None
    text = " ".join(user_text.replace("’", "'").split())
    which = _which(text)
    if which is None:
        return None
    try:
        if which in ("all", "batteries"):
            await peripherals.read_now()  # a current reading, not the start-up one
        snap = await health.snapshot()
    except Exception as e:  # boundary: a failed check is said aloud, never guessed at
        warn_once(log, "spoken status check", e)
        return "I couldn't run the health check just now, so I have no status to give."
    return _answer(snap, which)
