"""Spoken Flush System Resources: "flush system resources" lists, and a bare "go" afterwards runs it.

A "go" is ours only when the flush question is the most recent one waiting (services/go_pending.py), so ordinary
speech never closes anything. The name patterns are built lazily like services/rea_voice.py does, because her name
is only known after settings.load()."""

import asyncio
import re

from services import flush, go_pending
from voice.commands import COMMAND_TAIL, address_pattern, command_lead

_FLUSH = r"flush\s+(?:the\s+)?(?:system(?:\s+resources)?|resources|memory)"
_GO = re.compile(r"^\s*(?:yes[,\s]+)?(?:go(?:\s+ahead)?|do\s+it)\s*[.!?]*\s*$", re.I)
_compiled = {"address": None, "flush": None}


def flush_pattern():
    """The words that ask for a flush, with or without her name in front."""
    address = address_pattern()
    if _compiled["address"] != address:
        _compiled["address"] = address
        _compiled["flush"] = re.compile(command_lead(address) + _FLUSH + COMMAND_TAIL, re.I)
    return _compiled["flush"]


async def reply(user_text, send, now=None):
    """Handle a Flush command: speak through `send`, return True when the words were ours."""
    if not user_text or len(user_text.split()) > 12:
        return False
    text = " ".join(user_text.replace("’", "'").split())
    if flush_pattern().match(text):
        result = await asyncio.to_thread(flush.scan_sync)
        await send(flush.list_line(result) if result["ok"] else result["note"])
        if result["ok"] and result.get("armed"):
            go_pending.arm("flush", now)  # nothing to close leaves no go waiting
        return True
    if _GO.match(text) and go_pending.latest(now) == "flush":
        await send("Windows will ask for permission now. Press Yes on the screen.")
        result = await asyncio.to_thread(flush.run_sync, True)
        await send(result["report"] if result["ok"] else result["note"])
        return True
    return False
