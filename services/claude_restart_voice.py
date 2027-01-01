"""Spoken Restart Claude: "restart Claude" asks the question, and a bare "go" afterwards runs it.

Only a "go" that follows the question within claude_restart.ARM_SECONDS is ours; at any other time "go" is not
handled here, so ordinary speech can never start a restart. The address (her name) may lead the command, built
lazily the same way services/rea_voice.py does, because the name is only known after settings.load()."""

import re

from services import claude_restart, go_pending
from voice.commands import COMMAND_TAIL, address_pattern, command_lead

_RESTART = r"restart\s+(?:the\s+)?claude(?:\s+(?:app|application|desktop))?"
_GO = re.compile(r"^\s*(?:yes[,\s]+)?(?:go(?:\s+ahead)?|do\s+it)\s*[.!?]*\s*$", re.I)
_compiled = {"address": None, "restart": None}


def restart_pattern():
    """The words that ask for a restart of Claude, with or without her name in front."""
    address = address_pattern()
    if _compiled["address"] != address:
        # The pattern first: another thread that sees the new address must find its pattern there.
        _compiled["restart"] = re.compile(command_lead(address) + _RESTART + COMMAND_TAIL, re.I)
        _compiled["address"] = address
    return _compiled["restart"]


def reply(user_text, now=None):
    """The spoken line for a Restart Claude command, or None when the words are not one."""
    if not user_text or len(user_text.split()) > 12:
        return None
    text = " ".join(user_text.replace("’", "'").split())
    if restart_pattern().match(text):
        return claude_restart.ask(now)["question"]
    if _GO.match(text) and claude_restart.is_armed(now) and go_pending.latest(now) == "restart":
        done = claude_restart.confirm(now)
        if done.get("started"):
            line = "Closing Claude now. It opens again by itself. If not, open it from the Start menu."
            return f"{done['note']} {line}" if done["note"] else line
        return done.get("message") or claude_restart.QUESTION
    return None
