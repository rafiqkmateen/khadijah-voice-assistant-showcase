"""Network Doctor fixes: run one of the tool's six small fixes, only when the owner presses its button on the card.

She never runs a fix on her own or from a spoken request: the only caller is the card's route, one fix at a time
(R-NDR-23 to R-NDR-26). Windows asks for permission itself when a fix needs it; she never raises her own rights."""

import json
import logging
import subprocess

from services import network_doctor, network_doctor_tool
from services.network_doctor_offers import FIX_NAMES

log = logging.getLogger("assistant.network_doctor")

ACTIONS = ("apply", "undo")
# Clearing the saved list, a new address and switching the adapter off and on leave nothing to put back (R-NDR-34).
NO_UNDO = ("name-cache", "renew-address", "reset-adapter")
TIMEOUT_SECONDS = 180  # Windows may wait for his answer to its permission prompt


def _fail(note, **extra):
    """A plain note and no change claimed."""
    return {"ok": False, "note": note, **extra}


def _last_json(text):
    """The tool's one JSON line as a dict, or None when it is missing or not one."""
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    try:
        data = json.loads(lines[-1]) if lines else None
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _plain(text):
    """The tool's words for a refusal, without its leading "refused: name." label."""
    text = text.strip() if isinstance(text, str) else ""
    if text.startswith("refused: ") and ". " in text:
        text = text.split(". ", 1)[1]
    return text


def _words(data, key):
    """A text field of the tool's answer, or an empty string."""
    value = data.get(key)
    return value.strip() if isinstance(value, str) else ""


def run_fix(action, name, runner=None):
    """Run one fix for one press and give the card what happened. Never raises."""
    if action not in ACTIONS or name not in FIX_NAMES:
        return {"ok": False, "refused": True, "note": "That is not a fix the assistant can run."}
    tool = network_doctor.find_tool()
    if not tool:
        return _fail("Network Doctor is not installed here, so there is no fix to run.")
    if not network_doctor.try_begin():  # one shared busy flag: a check or one fix at a time
        return _fail("Network Doctor is busy. Give it a moment.", busy=True)
    args = (
        ["fix", "apply", name, "--yes", "--json"]
        if action == "apply"
        else ["fix", "undo", name, "--json"]
    )
    try:
        _code, out = (runner or network_doctor_tool.run_tool)(tool, args, timeout=TIMEOUT_SECONDS)
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("Network Doctor fix did not run: %s", e)
        if getattr(e, "winerror", None) in network_doctor.WINDOWS_BLOCKED:
            return _fail(network_doctor.BLOCKED_NOTE, blocked=True)
        return _fail("The fix could not run. Check the setting before you try again.")
    finally:
        network_doctor.end()  # let go of the shared busy flag
    data = _last_json(out)
    if data is None:
        return _fail(
            "The fix gave an answer the assistant could not read. Check the setting before you try again."
        )
    done = data.get("applied") if action == "apply" else data.get("undone")
    if data.get("ok") is not True or done is not True:
        return _fail(
            _plain(data.get("error")) or "The fix did not run. Nothing was changed.", name=name
        )
    result = {"ok": True, "action": action, "name": name, "title": _words(data, "title")}
    if action == "apply":
        result.update(
            before=_words(data, "before"),
            after=_words(data, "after"),
            can_undo=name not in NO_UNDO,
        )
    return result
