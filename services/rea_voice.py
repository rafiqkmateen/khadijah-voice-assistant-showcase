"""Spoken Reverse Engineer: triggers, target parsing, and the async job (mirrors market/intent.py + market/voice.py,
the established pattern for a long-running, non-blocking voice job).

Unlike the live project, this install's assistant name is configurable (settings.ASSISTANT_NAME, from config.json),
so voice/commands.py builds its "<name>, ..." lead pattern lazily instead of as a fixed module constant. This file
follows the same idiom (_compiled/_patterns() below) rather than importing a constant that doesn't exist here, and
rebuilds its own patterns only when the configured name actually changes."""

import asyncio
import contextlib
import re
import time

from fastapi import WebSocket

from appstate import conversations, rea_state
from services import chrome_debug
from services import rea_tool
from services.notes import save_teardown
from services.rea import current_debug_tab_url, teardown
from services.replies import send_reply
import settings
from voice.commands import COMMAND_TAIL, address_pattern, command_lead

_REA_VERB = r"(?:tear\s+down|break\s+down|reverse\s+engineer)"
_REA_STACK_VERB = r"what(?:'s|\s+is)\s+(?:the\s+)?(?:tech\s+stack|stack|built\s+with)(?:\s+(?:on|behind|for))?"
_REA_CURRENT = r"(?:this\s+(?:page|site|url)|what(?:'s|\s+is)\s+open(?:\s+right\s+now)?)"
_REA_REDO = r"(?:(?:run|do|try)\s+(?:that|it)\s+again|redo\s+(?:the\s+)?teardown)"


def _compile(address):
    """Every Reverse Engineer pattern that may start with the address. Built when first needed -- the name is
    only known after settings.load() -- and again if the configured assistant name changes."""
    lead = command_lead(address)
    return {
        "redo": re.compile(lead + _REA_REDO + COMMAND_TAIL, re.I),
        "current": re.compile(lead + _REA_VERB + r"\s+" + _REA_CURRENT + COMMAND_TAIL, re.I),
        "stack": re.compile(lead + _REA_STACK_VERB + r"\s+(.+)" + COMMAND_TAIL, re.I),
        "target": re.compile(lead + _REA_VERB + r"\s+(.+)" + COMMAND_TAIL, re.I),
    }


_compiled = {"address": None, "patterns": None}


def _patterns():
    address = address_pattern()
    if _compiled["address"] != address:
        _compiled["address"], _compiled["patterns"] = address, _compile(address)
    return _compiled["patterns"]


def process_rea_intent(user_input, is_user_spoken=False):
    """Returns None (not a Reverse Engineer command), {"action": "speak", "text": ...} (she
    has to ask which site or program is meant), {"action": "redo"},
    {"action": "program", "name": ...} or {"action": "run", "target": <url or None>,
    "scope": "full" or "stack"}. target is None only for "tear down this page", which means the
    current debug-Chrome tab, not a spoken name.
    services/rea_tool.py decides what is an address."""
    if not is_user_spoken or not user_input or len(user_input.split()) > 30:
        return None
    normalized = " ".join(user_input.replace("’", "'").split())
    cmd = _patterns()
    if cmd["redo"].match(normalized):
        return {"action": "redo"}
    if cmd["current"].match(normalized):
        return {"action": "run", "target": None, "scope": "full"}
    m = cmd["stack"].match(normalized)
    if m:
        kind, named = rea_tool.spoken_target(m.group(1), site_only=True)
        if kind == "web":
            return {"action": "run", "target": named, "scope": "stack"}
        # "what is Stack Overflow" is ordinary talk; "what's the stack on ..." is for her
        # and so is "what's the stack for ...", unless an address follows that she cannot open
        asks = r"\b(?:on|behind|for)\s*$" if kind == "ask" else r"\b(?:on|behind)\s*$"
        if re.search(asks, normalized[:m.start(1)], re.I):
            return {"action": "speak", "text": rea_tool.ASK_WHICH}
    m = cmd["target"].match(normalized)
    if m:
        kind, named = rea_tool.spoken_target(m.group(1))
        if kind == "program":
            return {"action": "program", "name": named}
        if kind == "web":
            return {"action": "run", "target": named, "scope": "full"}
        return {"action": "speak", "text": rea_tool.ASK_WHICH}
    return None


def _record_pair(session_id, user_text, line):
    for role, text in (("user", user_text), ("assistant", line)):
        conversations[session_id].append({"role": role, "content": text})


def not_running_line():
    """Spoken for "tear down this page" when no browser is open."""
    return f"No browser window is open on your screen{settings.address_tail()}."


def tearing_down_line(target):
    """Spoken as a teardown starts; the page read takes about half a minute."""
    return f"Tearing down {target}. Give me about thirty seconds{settings.address_tail()}."


async def rea_program_by_voice(session_id, user_text, ws, name):
    """Reads a program or app by name with the real tool and speaks the short result. Same guards as a website."""

    async def send_line(spoken):
        await send_reply(ws, None, spoken)
        _record_pair(session_id, user_text, spoken)

    rea_state.named_url = ""  # "run that again" never opens a page named before the program
    if rea_state.running:
        return await send_line("Still reading the last one.")
    if time.time() - rea_state.last_run < settings.REA_MIN_INTERVAL_SECONDS:
        return await send_line("Please give me a moment before the next one.")
    rea_state.running = True
    try:
        rea_state.last_run = time.time()
        minutes = settings.REA_TOOL_TIMEOUT_SECONDS // 60  # the one limit all of a read's steps share
        await send_line(f"Reading {rea_tool.plain_line(name)}. A program read can take "
                        f"up to {minutes} minutes{settings.address_tail()}.")
        result = await asyncio.to_thread(rea_tool.read_program, name)
    finally:
        rea_state.running = False
    if not result.get("ok"):
        return await send_line(result.get("note") or "The read did not work.")
    return await send_line(result["summary_line"])


async def rea_by_voice(session_id: str, user_text: str, ws: WebSocket, reply_id=None, target=None, scope="full"):
    """Runs a Reverse Engineer teardown and speaks the result. target=None means "whatever is open in the debug
    Chrome right now" (set by process_rea_intent's "current" action), resolved here rather than by the caller so
    the running-flag guard below covers that lookup too. Only that read may use the window he
    opened himself; a named site is read in the hidden browser.

    The two lines that address the person end with config.json's optional "user_address" (settings.address_tail()),
    so they read "..., sir." for the owner and plainly for an install that sets none."""

    async def send_line(spoken):
        await send_reply(ws, reply_id, spoken)

    # before the refusals below: "run that again" means the page named last, also when it was not read
    rea_state.named_url = target  # None is "this page", until its address is looked up below
    if rea_state.running:
        line = "Still tearing down the last one."
        await send_line(line)
        _record_pair(session_id, user_text, line)
        return
    now = time.time()
    if now - rea_state.last_run < settings.REA_MIN_INTERVAL_SECONDS:
        line = "Please give me a moment before the next one."
        await send_line(line)
        _record_pair(session_id, user_text, line)
        return

    rea_state.running = True
    this_page = target is None
    may_use_his = chrome_debug.on_screen_read() if this_page else contextlib.nullcontext()
    try:
        with may_use_his, chrome_debug.in_use():
            await asyncio.to_thread(chrome_debug.wait_while_closing)
            status = await asyncio.to_thread(chrome_debug.ensure_running)
            if status not in ("running", "started"):
                line = (not_running_line() if this_page and status != chrome_debug.TAKEN
                        else chrome_debug.why_not(status))
                await send_line(line)
                _record_pair(session_id, user_text, line)
                return
            if this_page:
                target = await current_debug_tab_url()
                if not target:
                    line = "Nothing is open in the debug Chrome to tear down."
                    await send_line(line)
                    _record_pair(session_id, user_text, line)
                    return
                if rea_state.named_url is None:  # nothing else was named meanwhile
                    rea_state.named_url = target
            rea_state.last_run = time.time()
            await send_line(tearing_down_line(rea_tool.plain_line(target, 2000)))
            result = await teardown(target, scope=scope)
    finally:
        rea_state.running = False

    if not result.get("ok"):
        line = result.get("note") or "The teardown didn't work."
        await send_line(line)
        _record_pair(session_id, user_text, line)
        return

    rea_state.last_url = result["url"]
    rea_state.last_cleaned = result.get("cleaned", False)
    rea_state.last_result = result
    try:
        title = save_teardown(result["url"], result["report_markdown"])
        saved_line = f" Saved as {title}."
    except OSError as e:
        print(f"  Reverse Engineer save error: {e}", flush=True)
        saved_line = " I couldn't save the note, though."

    spoken = result["stack_line"] if scope == "stack" else result["summary_line"]
    line = f"{spoken}{saved_line}"
    await send_line(line)
    _record_pair(session_id, user_text, line)
    await ws.send_json({"type": "rea_report", "stack": result["stack"], "rebuild_recipe": result["rebuild_recipe"],
                         "caveats": result["caveats"], "url": result["url"]})
